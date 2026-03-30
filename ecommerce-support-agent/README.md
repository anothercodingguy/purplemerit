# E-commerce Support Resolution Agent

A multi-agent RAG system that resolves customer support tickets using policy documents. Four specialized AI agents work in sequence — Triage, Policy Retrieval, Resolution Writing, and Compliance Checking — to produce accurate, policy-grounded responses.

## Architecture

```
Customer Ticket
       │
       ▼
┌──────────────┐
│ Triage Agent │ → Classifies issue type, confidence, priority
└──────┬───────┘
       ▼
┌──────────────┐
│  Retriever   │ → Queries ChromaDB for top-5 relevant policy chunks
└──────┬───────┘
       ▼
┌──────────────┐◄── Compliance feedback (max 2 retries)
│  Resolution  │
│    Writer    │ → Drafts resolution using ONLY retrieved evidence
└──────┬───────┘
       ▼
┌──────────────┐
│  Compliance  │ → Validates citations, blocks uncited claims
│    Agent     │
└──────┬───────┘
       │
  PASS? → Final JSON Output
  FAIL? → Retry (up to 2x) or Escalate
```

## Tech Stack

- **LLM**: Groq API — `llama-3.3-70b-versatile` (via OpenAI-compatible client)
- **Embeddings**: `sentence-transformers/all-MiniLM-L6-v2` (local, no API needed)
- **Vector Store**: ChromaDB (persisted locally)
- **Language**: Python 3.10+

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API key

Add your Groq API key to the `.env` file:

```
GROQ_API_KEY=your_actual_groq_api_key
```

Get a free key at [console.groq.com](https://console.groq.com).

### 3. Ingest policy documents

```bash
python ingestion.py
```

This loads 12 policy documents from `policies/`, chunks them, embeds with sentence-transformers, and stores in ChromaDB at `vectorstore/`. First run downloads the embedding model (~80MB).

### 4. Run a single ticket

```bash
python main.py
```

Processes a demo ticket and prints the full JSON output.

### 5. Run evaluation suite

```bash
python -m evaluation.run_eval
```

Runs all 20 test tickets through the pipeline and outputs:
- Per-ticket result table
- Citation coverage, compliance pass rate, and escalation accuracy
- 3 detailed example transcripts

## Folder Structure

```
ecommerce-support-agent/
├── policies/                  # 12 synthetic policy documents (~28k words)
│   ├── returns_policy.txt
│   ├── cancellation_policy.txt
│   ├── shipping_policy.txt
│   ├── promotions_policy.txt
│   ├── dispute_resolution_policy.txt
│   ├── marketplace_seller_policy.txt
│   ├── regional_compliance_policy.txt
│   ├── fraud_prevention_policy.txt
│   ├── perishables_policy.txt
│   ├── electronics_policy.txt
│   ├── apparel_hygiene_policy.txt
│   └── escalation_policy.txt
├── vectorstore/               # ChromaDB persisted index (auto-generated)
├── agents/
│   ├── triage_agent.py        # Classifies tickets
│   ├── retriever_agent.py     # Queries vector store
│   ├── resolution_writer.py   # Drafts resolutions with citations
│   └── compliance_agent.py    # Validates citation integrity
├── utils/
│   └── llm_client.py          # Shared Groq LLM client
├── evaluation/
│   ├── test_cases.py          # 20 synthetic test tickets
│   └── run_eval.py            # Evaluation runner + metrics
├── ingestion.py               # RAG document ingestion pipeline
├── main.py                    # Orchestration pipeline
├── .env                       # GROQ_API_KEY (not committed)
├── requirements.txt
├── README.md
└── writeup.md
```

## Key Design Decisions

- **No framework**: Custom 4-agent pipeline — simpler and more transparent than CrewAI/LangChain for this sequential workflow.
- **Evidence-only rule**: The Resolution Writer can ONLY cite retrieved policy chunks. No fabricated claims allowed.
- **Compliance retry loop**: If the Compliance Agent finds uncited claims, the Resolution Writer rewrites with feedback (up to 2 retries).
- **Escalation path**: If no policy covers the case, or if compliance fails after retries, the system outputs `"needs_escalation"` instead of guessing.
