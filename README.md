# NexGenSupport AI

Document-grounded customer support workspace built with Next.js, Tailwind CSS, FastAPI, LangChain, Gemini and PostgreSQL/pgvector.

[Try public demo](https://nexgensupport-ai.vercel.app/) · [Interview walkthrough](INTERVIEW_GUIDE.md)

Choose **Try public demo**. The public workspace uses five fictional policies and real deterministic keyword retrieval. It does not access the administrator database, permit uploads, store chat history or call Gemini. The authenticated workspace has full Gemini and hybrid RAG capabilities.

## Live screenshots

Public fictional policy demo with real extracted evidence and an expanded source citation.

![NexGenSupport public demo](docs/screenshots/demo.jpg)

Dark mode

![NexGenSupport dark theme](docs/screenshots/dark.jpg)

## What works

- Administrator sign-in with a signed, expiring bearer token. No built-in password or anonymous admin.
- Upload PDF, DOCX, TXT and Markdown; limit 10 MB and up to 150 PDF pages. Text is split into overlapping chunks and stored persistently.
- PostgreSQL/pgvector mode generates Gemini embeddings and combines cosine similarity with indexed PostgreSQL full-text search using reciprocal rank fusion. Gemini receives the retrieved chunks, streams its response, and final text is accepted only when numbered citation references are in range; otherwise extracted evidence replaces the draft.
- Without PostgreSQL or unavailable embeddings, keyword retrieval works locally. Without Gemini, the API returns retrieved excerpts (not simulated AI).
- Responsive frosted-glass dashboard with persisted light/dark preference, document search, history, source previews and visible fallback status.
- Separate isolated public demo, process-local upload/chat/login limits, declared request-size guard and no-store API responses.
- SQLite is a local development option. It does not perform semantic vector search.

## Architecture

```mermaid
flowchart LR
  U[Next.js + Tailwind] --> A[FastAPI + JWT]
  A --> P[PDF/DOCX/text parsing]
  P --> C[LangChain chunking]
  C --> D[PostgreSQL + pgvector]
  C --> L[SQLite keyword mode]
  Q[Question] --> A
  A --> R[Hybrid / semantic / keyword retrieval]
  D --> R
  L --> R
  R --> G[Gemini or extracted evidence]
  G --> V[Citation validation and final answer]
  V --> U
  U --> E[Public demo endpoint]
  E --> F[Fictional policies only]
```

## Start locally

Use Python 3.11 or 3.12 and Node 20+.

```bash
git clone https://github.com/Dhavalll18/NexGenSupport-AI.git
cd NexGenSupport-AI/backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export ADMIN_EMAIL=admin
export ADMIN_PASSWORD='replace-with-your-own-long-password'
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
uvicorn app.main:app --reload --port 8000
```

On Windows use PowerShell environment variables and activate `.venv\Scripts\Activate.ps1`. In a second terminal:

```bash
cd NexGenSupport-AI/frontend
npm install
npm run dev
```

Open http://localhost:3000 and log in with the credentials set above. API docs: http://localhost:8000/api/v1/docs.

## Enable semantic RAG

Create a PostgreSQL database with pgvector installed and an account authorized to create the extension (or have an administrator create it once). Before starting the backend, set:

- `DATABASE_URL`: PostgreSQL connection string
- `GEMINI_API_KEY`: your own Google AI Studio API key, never committed
- `GEMINI_MODEL`: a generation model available to your account
- `GEMINI_EMBEDDING_MODEL`: embedding model, defaults to `gemini-embedding-001`

Upload documents **after** configuring embeddings. If embedding fails, uploads remain available for keyword retrieval and the API returns a warning. Re-upload once configuration is fixed. With Gemini configured, document chunks and questions may be sent to Google; use authorized non-confidential documents.

A local Docker Compose configuration is provided for PostgreSQL/pgvector. Set values in a local .env from the example and run `docker compose up --build`. Use the frontend on port 3000.

## Cloud deployment

The reference deployment uses a Render web service (root `backend`) and Supabase PostgreSQL with pgvector. Set `DATABASE_URL`, `ADMIN_EMAIL`, a unique `ADMIN_PASSWORD` of at least 12 characters, `JWT_SECRET` of at least 32 characters, and `GEMINI_API_KEY` in Render's environment. Never commit secret values. Use the start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

The Vercel project uses Next.js with root `frontend` and a server-side `BACKEND_URL` pointing to the Render service. The backend health endpoint is [here](https://nexgensupport-ai-backend.onrender.com/health). The frontend deployment is configured at [nexgensupport-ai.vercel.app](https://nexgensupport-ai.vercel.app/). Free hosting may have cold starts. Verify login, upload and grounded answers before demonstrating the application.

## API

| Method | Route |
|---|---|
| POST | /api/v1/login/access-token |
| POST | /api/v1/documents/upload |
| GET | /api/v1/documents |
| DELETE | /api/v1/documents/{id} |
| POST | /api/v1/qa/chat |
| POST | /api/v1/qa/stream |
| GET | /api/v1/demo |
| POST | /api/v1/demo/chat |
| GET / DELETE | /api/v1/qa/history |
| GET | /health |

## Verification

```bash
cd backend
python -m unittest discover -s tests -v
```

The local integration test covers authentication, upload, retrieval, source citations, persistent history and deletion. The optional PostgreSQL test uses deterministic simulated embeddings and a response stub to exercise the real database query: run it against a disposable pgvector database using `TEST_DATABASE_URL`. Live Gemini requires your credentials and is not tested by the automated test.

## Retrieval evaluation

Run `python -m evaluation.retrieval_eval` from `backend` to reproduce a ten-question synthetic benchmark (eight answerable and two unrelated queries). It reports recall@3, MRR@3, and no-match accuracy for the real **SQLite keyword retrieval** implementation. This is a small, hand-written fixture, not a measurement of Gemini correctness, production traffic or general RAG accuracy. CI separately runs PostgreSQL semantic/hybrid tests with deterministic test embeddings.

## Mobile testing

The Playwright suite exercises 375 px, 390 px and 1366 px layouts, persisted theme, public demo isolation and a real demo API answer. The test backend uses an isolated SQLite database and no Gemini key.

```bash
cd frontend
npm install
npm install --no-save --package-lock=false @playwright/test
npx playwright install chromium
npm run build
npx playwright test
```

## Scope

Single-administrator learning/portfolio project, not multi-tenant or production-hardened. The cloud hosts provide HTTPS. Process-local rate limiting is not a distributed gateway. Citation-number validation does not prove factual correctness; review the sources. A production service needs distributed rate limits, monitoring, role-based access, retention controls and backups. Scanned image-only PDFs require OCR before upload. Cloud deployment configuration is documented above; real Gemini behavior depends on API availability and quota.
