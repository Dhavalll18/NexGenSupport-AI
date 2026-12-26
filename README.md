# NexGenSupport AI | Document-Based Support Assistant

A Python/FastAPI prototype for turning uploaded knowledge-base documents into grounded customer-support answers. The project explores document ingestion, retrieval-augmented generation (RAG), LLM APIs and source citations.

## Capabilities

- Upload and parse PDF, DOCX, TXT and Markdown documents.
- Split text into chunks and retain source metadata.
- Optional Gemini or OpenAI LLM integration for context-based answers.
- Local structured text extraction when an LLM is unavailable.
- Source snippets, chat history and knowledge-base management.
- PostgreSQL/pgvector integration for embedding storage.

## Architecture

```mermaid
flowchart LR
    A[Documents] --> B[FastAPI upload]
    B --> C[Parsing + chunking]
    C --> D[In-memory knowledge base]
    C --> E[Optional pgvector storage]
    Q[Question] --> F[Context selection]
    D --> F
    F --> G[Gemini / OpenAI or local extraction]
    G --> H[Answer + source snippets]
```

**Current scope:** backend source is tracked here. The chat route uses in-memory document chunks; pgvector storage is present, but the chat route is not a fully persistent vector-retrieval pipeline. A separate frontend is not tracked in this repository. This is a portfolio prototype, not a production multi-tenant service.

## Stack

Python 3.11 · FastAPI · LangChain · PostgreSQL · pgvector · SQLModel · JWT · Gemini/OpenAI adapters

## Local setup

1. Clone the repository and install Python 3.11, Poetry and PostgreSQL with the pgvector extension.
2. Create a local database and configure environment variables in `backend/.env`. Never commit real credentials or API keys.
3. In the backend directory:

```bash
poetry install --no-root --only main
poetry run python -m app.init_db
poetry run uvicorn app.main:app --reload --port 8000
```

Environment settings: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASS`, `FIRST_SUPERUSER`, `FIRST_SUPERUSER_PASSWORD`, `SECRET_KEY_ACCESS_API`. Use strong, unique secrets. Optional LLM settings: `GEMINI_API_KEY` or `OPENAI_API_KEY`. The Gemini adapter requires a compatible `langchain-google-genai` package; model access depends on the configured provider.

API documentation: http://localhost:8000/api/v1/docs

| Method | Endpoint |
| --- | --- |
| POST | /api/v1/login/access-token |
| POST | /api/v1/documents/upload |
| GET | /api/v1/documents |
| DELETE | /api/v1/documents/{id} |
| POST | /api/v1/qa/chat |
| GET | /api/v1/qa/history |

## Code map

- `backend/app/api/routes/` — authentication, document management, chat.
- `backend/app/ingestion/` — ingestion and embedding helpers.
- `backend/app/core/` — configuration and token security.
- `backend/app/models/` and `schemas/` — data and API models.

## Roadmap

Improve retrieval evaluation and persistent document isolation, add automated tests, and publish a tracked, reproducible frontend. Do not use real confidential documents in this prototype.
