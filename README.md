# NexGenSupport AI

Document-grounded customer support workspace built with Next.js, Tailwind CSS, FastAPI, LangChain, Gemini and PostgreSQL/pgvector.

## What works

- Administrator sign-in with a signed, expiring bearer token. No built-in password or anonymous admin.
- Upload PDF, DOCX, TXT and Markdown; limit 10 MB and up to 150 PDF pages. Text is split into overlapping chunks and stored persistently.
- PostgreSQL/pgvector mode generates Gemini embeddings and performs cosine-similarity retrieval in the database. The selected chunks are sent to Gemini for a grounded response and numbered source references.
- Without PostgreSQL or unavailable embeddings, keyword retrieval works locally. Without Gemini, the API returns retrieved excerpts (not simulated AI).
- Responsive Next.js dashboard with document list/delete, questions, sources, chat history, loading states and visible errors.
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
  A --> R[Semantic or keyword retrieval]
  D --> R
  L --> R
  R --> G[Gemini or extracted evidence]
  G --> U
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
| GET / DELETE | /api/v1/qa/history |
| GET | /health |

## Verification

```bash
cd backend
python -m unittest discover -s tests -v
```

The local integration test covers authentication, upload, retrieval, source citations, persistent history and deletion. The optional PostgreSQL test uses deterministic simulated embeddings and a response stub to exercise the real database query: run it against a disposable pgvector database using `TEST_DATABASE_URL`. Live Gemini requires your credentials and is not tested by the automated test.

## Scope

Single-administrator learning/portfolio project, not multi-tenant or production-hardened. Before public deployment add TLS, rate limiting at the gateway, role-based access, retention controls and backups. Scanned image-only PDFs require OCR before upload. Cloud deployment configuration is documented above; real Gemini behavior depends on API availability and quota.
