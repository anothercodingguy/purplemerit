"""Policy Retriever Agent — queries the vector store for relevant policy chunks.

Uses the triage output plus the original ticket to generate an optimized
search query via the LLM, then retrieves the top-5 most relevant policy
chunks from ChromaDB using sentence-transformer embeddings.
"""

import json
import logging
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from utils.llm_client import chat_completion, parse_json_response

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
VECTORSTORE_DIR = PROJECT_ROOT / "vectorstore" / "chroma_db"
COLLECTION_NAME = "ecommerce_policies"
TOP_K = 5

# Module-level singletons to avoid reloading on every call
_embedding_model: SentenceTransformer | None = None
_collection = None

QUERY_GEN_SYSTEM_PROMPT = """\
You are a search query optimizer for an e-commerce policy knowledge base.
Given a customer support ticket and its triage classification, generate a
concise search query (1-3 sentences) that would best retrieve the most
relevant policy documents.

Focus on:
- Specific policy terms and conditions that apply
- Timeframes, eligibility criteria, and exception rules
- The exact type of issue (return, refund, cancellation, etc.)

Return ONLY valid JSON:
{"search_query": "your optimized query here"}
"""


def _get_embedding_model() -> SentenceTransformer:
    """Lazy-load and cache the embedding model."""
    global _embedding_model
    if _embedding_model is None:
        logger.info("Loading embedding model (all-MiniLM-L6-v2)...")
        _embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _embedding_model


def _get_collection():
    """Lazy-load and cache the ChromaDB collection."""
    global _collection
    if _collection is None:
        if not VECTORSTORE_DIR.exists():
            raise RuntimeError(
                f"Vectorstore not found at {VECTORSTORE_DIR}. "
                "Run 'python ingestion.py' first to build the index."
            )
        client = chromadb.PersistentClient(path=str(VECTORSTORE_DIR))
        try:
            _collection = client.get_collection(COLLECTION_NAME)
        except Exception:
            raise RuntimeError(
                f"Collection '{COLLECTION_NAME}' not found. "
                "Run 'python ingestion.py' first to build the index."
            )
    return _collection


def _generate_search_query(ticket: dict, triage_result: dict) -> str:
    """Use the LLM to generate an optimized search query from ticket + triage."""
    user_msg = (
        f"Ticket: {ticket['ticket_text']}\n\n"
        f"Classification: {triage_result.get('category', 'unknown')}\n"
        f"Reasoning: {triage_result.get('reasoning', '')}\n"
    )
    if ticket.get("order_context"):
        user_msg += f"\nOrder Context: {json.dumps(ticket['order_context'])}"

    messages = [
        {"role": "system", "content": QUERY_GEN_SYSTEM_PROMPT},
        {"role": "user", "content": user_msg},
    ]

    response = chat_completion(
        messages=messages,
        temperature=0.1,
        max_tokens=256,
        json_mode=True,
    )
    parsed = parse_json_response(response)
    return parsed.get("search_query", ticket["ticket_text"])


def retrieve(triage_result: dict, ticket: dict) -> dict:
    """Retrieve the top-K most relevant policy chunks for a ticket.

    Args:
        triage_result: Output from the triage agent.
        ticket: Original ticket dict with ticket_text and order_context.

    Returns:
        Dict with:
            query_used: The optimized search query.
            chunks: List of top-K chunk dicts, each with chunk_id, doc_title,
                section_heading, text, and relevance_score.
    """
    ticket_id = ticket.get("ticket_id", "N/A")
    logger.info("[%s] Running retriever agent...", ticket_id)

    # Step 1: Generate optimized query
    search_query = _generate_search_query(ticket, triage_result)
    logger.info("[%s] Generated search query: %s", ticket_id, search_query[:100])

    # Step 2: Embed the query
    model = _get_embedding_model()
    query_embedding = model.encode([search_query]).tolist()

    # Step 3: Query ChromaDB
    collection = _get_collection()
    results = collection.query(
        query_embeddings=query_embedding,
        n_results=TOP_K,
        include=["documents", "metadatas", "distances"],
    )

    # Step 4: Format results
    chunks = []
    if results and results["ids"] and results["ids"][0]:
        for i, chunk_id in enumerate(results["ids"][0]):
            distance = results["distances"][0][i] if results["distances"] else 0
            relevance_score = round(1.0 - distance, 4)  # cosine: lower distance = more similar
            chunks.append(
                {
                    "chunk_id": chunk_id,
                    "doc_title": results["metadatas"][0][i].get("doc_title", ""),
                    "section_heading": results["metadatas"][0][i].get("section_heading", ""),
                    "text": results["documents"][0][i],
                    "relevance_score": relevance_score,
                }
            )

    logger.info(
        "[%s] Retrieved %d chunks from: %s",
        ticket_id,
        len(chunks),
        ", ".join(set(c["doc_title"] for c in chunks)),
    )

    return {
        "query_used": search_query,
        "chunks": chunks,
    }
