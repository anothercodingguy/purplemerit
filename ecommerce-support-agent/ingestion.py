"""RAG document ingestion pipeline.

Loads policy .txt files, chunks them with overlap, embeds using
sentence-transformers (all-MiniLM-L6-v2), and stores in ChromaDB.

Chunking strategy:
    - Target ~300 words per chunk (~500 BPE tokens) to capture full policy
      clauses without splitting mid-rule.
    - 40-word overlap (~50 tokens) preserves context across chunk boundaries.
    - Chunks are extended to the nearest sentence boundary to avoid mid-sentence
      splits.
    - 300 words stays within the all-MiniLM-L6-v2 model's 256 word-piece limit,
      ensuring the embedding captures the full chunk semantics.
"""

import logging
import re
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent
POLICIES_DIR = PROJECT_ROOT / "policies"
VECTORSTORE_DIR = PROJECT_ROOT / "vectorstore" / "chroma_db"
COLLECTION_NAME = "ecommerce_policies"

CHUNK_SIZE_WORDS = 300
CHUNK_OVERLAP_WORDS = 40

# Regex for section headings in policy documents
SECTION_HEADING_RE = re.compile(
    r"^(?:Section\s+\d+[:\.]|#{1,3}\s+|\d+\.\s+[A-Z]).*$", re.MULTILINE
)


def load_policy_files(directory: Path) -> list[dict]:
    """Load all .txt files from the policies directory.

    Returns:
        List of dicts with keys: filename, title, content.
        Title is extracted from the first non-empty line of the file.
    """
    docs = []
    txt_files = sorted(directory.glob("*.txt"))
    if not txt_files:
        raise FileNotFoundError(f"No .txt files found in {directory}")

    for filepath in txt_files:
        try:
            content = filepath.read_text(encoding="utf-8")
            # Extract title from first non-empty line
            lines = content.strip().split("\n")
            title = lines[0].strip() if lines else filepath.stem
            # Clean the title prefix if present
            title = re.sub(r"^POLICY DOCUMENT:\s*", "", title).strip()
            docs.append(
                {
                    "filename": filepath.stem,
                    "title": title,
                    "content": content,
                }
            )
        except Exception as e:
            logger.warning("Failed to load %s: %s", filepath, e)

    logger.info("Loaded %d policy documents from %s", len(docs), directory)
    return docs


def find_section_heading(text: str, position: int) -> str:
    """Find the nearest section heading before a given character position.

    Walks backward through section heading matches to find the one that
    applies to the text at the given position.

    Returns:
        The heading text, or 'General' if no heading found.
    """
    best_heading = "General"
    for match in SECTION_HEADING_RE.finditer(text):
        if match.start() <= position:
            best_heading = match.group().strip()
        else:
            break
    return best_heading


def extend_to_sentence_boundary(words: list[str], end_idx: int, max_extend: int = 20) -> int:
    """Extend chunk end index to the nearest sentence-ending punctuation.

    Looks forward up to max_extend words from end_idx to find a word
    ending with '.', '!', or '?'.

    Returns:
        The adjusted end index (at most len(words)).
    """
    limit = min(end_idx + max_extend, len(words))
    for i in range(end_idx, limit):
        if words[i].rstrip().endswith((".", "!", "?")):
            return i + 1
    return end_idx


def chunk_document(doc: dict) -> list[dict]:
    """Split a document into overlapping word-based chunks.

    Each chunk contains approximately CHUNK_SIZE_WORDS words, extended to
    the nearest sentence boundary when possible.

    Returns:
        List of chunk dicts with: text, doc_title, chunk_id, section_heading.
    """
    words = doc["content"].split()
    chunks = []
    start = 0
    chunk_idx = 0

    while start < len(words):
        raw_end = min(start + CHUNK_SIZE_WORDS, len(words))
        end = extend_to_sentence_boundary(words, raw_end)
        end = min(end, len(words))

        chunk_text = " ".join(words[start:end])

        # Find character position of this chunk in the original text
        char_position = doc["content"].find(words[start]) if start < len(words) else 0
        section = find_section_heading(doc["content"], char_position)

        chunks.append(
            {
                "text": chunk_text,
                "doc_title": doc["title"],
                "chunk_id": f"{doc['filename']}_chunk_{chunk_idx}",
                "section_heading": section,
            }
        )

        # Advance by chunk size minus overlap
        start += CHUNK_SIZE_WORDS - CHUNK_OVERLAP_WORDS
        chunk_idx += 1

    return chunks


def build_vectorstore():
    """Main ingestion pipeline.

    1. Load all policy .txt files
    2. Chunk each document with overlap
    3. Embed all chunks with sentence-transformers all-MiniLM-L6-v2
    4. Store in ChromaDB with metadata (doc_title, chunk_id, section_heading)
    """
    # Load documents
    docs = load_policy_files(POLICIES_DIR)

    # Chunk all documents
    all_chunks = []
    for doc in docs:
        chunks = chunk_document(doc)
        all_chunks.extend(chunks)
        logger.info("  %s: %d chunks", doc["title"], len(chunks))
    logger.info("Total chunks: %d", len(all_chunks))

    # Embed with sentence-transformers
    logger.info("Loading embedding model (all-MiniLM-L6-v2)...")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    texts = [c["text"] for c in all_chunks]
    logger.info("Embedding %d chunks...", len(texts))
    embeddings = model.encode(texts, show_progress_bar=True, batch_size=64)

    # Store in ChromaDB
    VECTORSTORE_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(VECTORSTORE_DIR))

    # Clean re-index: delete existing collection if present
    existing = [c.name for c in client.list_collections()]
    if COLLECTION_NAME in existing:
        client.delete_collection(COLLECTION_NAME)
        logger.info("Deleted existing collection '%s'", COLLECTION_NAME)

    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    # Add all chunks in one batch
    collection.add(
        ids=[c["chunk_id"] for c in all_chunks],
        embeddings=embeddings.tolist(),
        documents=texts,
        metadatas=[
            {
                "doc_title": c["doc_title"],
                "chunk_id": c["chunk_id"],
                "section_heading": c["section_heading"],
            }
            for c in all_chunks
        ],
    )
    logger.info(
        "Stored %d chunks in ChromaDB at %s (collection: %s)",
        len(all_chunks),
        VECTORSTORE_DIR,
        COLLECTION_NAME,
    )
    return len(all_chunks)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    )
    count = build_vectorstore()
    print(f"\nIngestion complete. {count} chunks stored in vectorstore.")
