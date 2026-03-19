# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

`notesearch` — RAG chatbot that answers questions about 8 semesters of college notes.
Stack: Anthropic Claude API + ChromaDB + sentence-transformers + Streamlit.

## Architecture

```
src/config.py          — all paths, constants, exclusion rules
src/ingest/
  file_scanner.py      — walk notes/, emit FileRecord
  pdf_parser.py        — PyMuPDF + Mathpix routing + cache
  code_parser.py       — .py, .java, .R, .sql, .pl, .Rmd
  doc_parser.py        — .docx via python-docx
  notebook_parser.py   — .ipynb via nbformat
  text_parser.py       — .txt, .md
  chunker.py           — per-type chunking strategies
  pipeline.py          — orchestrates incremental ingest
src/embeddings/
  embedder.py          — sentence-transformers, auto MPS on Apple Silicon
src/store/
  vector_store.py      — ChromaDB wrapper
src/retrieval/
  retriever.py         — embed query -> search -> dedup
src/chat/
  claude_client.py     — build prompt, stream Anthropic response
app.py                 — Streamlit UI
scripts/
  run_ingest.py        — python scripts/run_ingest.py [--force] [--dry-run]
  check_index.py       — inspect index counts per course
```

## Key Design Decisions

- **Embeddings**: `all-MiniLM-L6-v2` via sentence-transformers (local, free, MPS-accelerated)
- **PDF routing**: PyMuPDF for digital; Mathpix for scanned (< 50 chars/page heuristic)
- **Mathpix cache**: `data/cache/mathpix/{sha256}.json` to avoid re-paying per run
- **Incremental ingest**: `data/.index_state.json` tracks mtime per file; re-run is safe
- **PMC corpus**: CSMT183 excluded entirely from scan
- **Credential safety**: warns and skips files matching credential patterns

## Development Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run ingestion (incremental by default)
python scripts/run_ingest.py

# Dry run
python scripts/run_ingest.py --dry-run

# Force re-index everything
python scripts/run_ingest.py --force

# Inspect current index
python scripts/check_index.py

# Launch Streamlit UI
streamlit run app.py

# Docker
docker compose up
```

## Environment Variables (.env)

```
ANTHROPIC_API_KEY=sk-ant-...
MATHPIX_APP_ID=...      # optional, for handwritten PDFs
MATHPIX_APP_KEY=...     # optional, for handwritten PDFs
```
