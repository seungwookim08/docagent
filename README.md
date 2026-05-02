# DocAgent 🤖📄

**AI-Native Document Intelligence Backend**

A FastAPI backend that ingests financial documents, enriches them with metadata, stores vector embeddings in Postgres/pgvector, and exposes **agent-optimized** API endpoints so LLM reasoning systems can autonomously navigate and query the data.

## Architecture

```
FastAPI Backend
├── /ingest     → Upload PDFs → Extract → Chunk → Embed → Store
├── /agent      → Agent-optimized search, SQL, schema introspection
└── /health     → K8s liveness/readiness probes

Postgres + pgvector
├── documents          → Document provenance & status
├── chunks             → Text chunks with vector embeddings
├── document_metadata  → Flexible EAV metadata (fund names, dates, amounts)
├── agent_sessions     → Tracked agent interactions
└── audit_logs         → Immutable compliance trail
```

## Stack

- **Python / FastAPI** — async-ready API framework
- **PostgreSQL + pgvector** — vector similarity search
- **SQLAlchemy 2.0** — ORM with pgvector integration
- **PyMuPDF** — fast PDF text extraction
- **Docker / Kubernetes** — containerized deployment
- **OpenAI / Mock** — pluggable embedding providers

## Quick Start

```bash
# Start Postgres + App
docker compose up -d

# Or run locally:
pip install -r requirements.txt
python create_sample_pdf.py  # Generate sample financial PDF
uvicorn app.main:app --reload --port 8000

# Upload a document
curl -X POST http://localhost:8000/ingest/upload \
  -F "file=@sample_docs/meridian_q3_2024_quarterly_report.pdf" \
  -F "doc_type=quarterly_report" \
  -F "source=Meridian Capital Partners"

# Agent: discover tools
curl http://localhost:8000/agent/tools | python -m json.tool

# Agent: semantic search
curl -X POST http://localhost:8000/agent/search \
  -H "Content-Type: application/json" \
  -d '{"query": "What was the fund NAV per share?", "top_k": 5}'

# Agent: introspect schema
curl http://localhost:8000/agent/schema | python -m json.tool

# Agent: run SQL
curl -X POST http://localhost:8000/agent/sql \
  -H "Content-Type: application/json" \
  -d '{"sql": "SELECT filename, doc_type, total_chunks FROM documents"}'
```

## Key Design Decisions

1. **Agent-First API**: The `/agent/tools` endpoint returns capabilities in OpenAI function-calling format — agents discover the API without hardcoded knowledge
2. **Audit Trail**: Every agent query is logged for financial compliance
3. **Self-Describing Schema**: Agents can introspect the DB schema to write informed SQL
4. **Metadata Enrichment**: Documents are enriched with extracted metadata (dates, fund names, amounts) for structured filtering alongside semantic search
5. **Sandboxed SQL**: Read-only, timeout-constrained, keyword-blocked queries for agent safety

## API Docs

Interactive documentation at `http://localhost:8000/docs` (Swagger UI)
