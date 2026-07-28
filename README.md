# NexGenSupport AI — AI-Powered Customer Support Platform

[![Python](https://img.shields.io/badge/Python-3.11-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110.0-009688.svg)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-15-black.svg)](https://nextjs.org/)
[![LangChain](https://img.shields.io/badge/LangChain-RAG-green.svg)](https://www.langchain.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-blue.svg)](https://github.com/pgvector/pgvector)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> **NexGenSupport AI** is an enterprise-grade AI customer support platform that enables companies to ingest internal manuals (PDF, DOCX, TXT, Markdown) into a vector database (PostgreSQL + `pgvector`) and deploy a source-grounded RAG (Retrieval-Augmented Generation) support assistant using FastAPI, LangChain, OpenAI, and Next.js.

---

## 🌟 Key Features

- **Multi-Format Document Processing**: Automated parsing and chunking for PDF, DOCX, TXT, and Markdown documents.
- **pgvector Vector Database**: Native PostgreSQL vector search (`pgvector`) storing 1536-dimensional embeddings.
- **Source-Grounded RAG Pipeline**: History-aware conversation retrieval using LangChain and GPT-4 Turbo, returning exact source citations and document snippets.
- **Real-Time Knowledge Base Management**: Web dashboard to upload, inspect ingestion status, monitor chunk counts, and manage company manuals.
- **OAuth2 & JWT Authentication**: Secure user authentication with password hashing (bcrypt) and access token enforcement.
- **Modern Dark UI**: Minimalist, high-contrast dark theme built with Next.js, React, and Tailwind CSS.

---

## 🏗 System Architecture

```
                                 ┌────────────────────────┐
                                 │   Next.js Frontend     │
                                 │ (React + Tailwind CSS) │
                                 └───────────┬────────────┘
                                             │ REST API (JWT)
                                             ▼
                                 ┌────────────────────────┐
                                 │    FastAPI Backend     │
                                 │   (Python 3.11/Async)  │
                                 └────┬──────────────┬────┘
                                      │              │
                    Document Uploads  │              │ RAG Queries
                                      ▼              ▼
┌──────────────────────┐    ┌──────────────────┐   ┌──────────────────────┐
│  Text Loaders &      │    │ PostgreSQL DB    │   │ LangChain RAG        │
│  Token Splitters     ├───►│ + pgvector       │◄──┤ Retriever +          │
└──────────────────────┘    └──────────────────┘   │ OpenAI GPT-4 Turbo   │
                                                   └──────────────────────┘
```

---

## 📂 Project Structure

```
NexGenSupport AI/
├── backend/                  # FastAPI Application
│   ├── app/
│   │   ├── api/              # API Endpoints & Router
│   │   │   ├── deps.py       # Session & OAuth2 Dependencies
│   │   │   ├── main.py       # APIRouter Mounts
│   │   │   └── routes/       # Auth, Document Ingestion, RAG Chat
│   │   ├── core/             # Configuration & Security (JWT, DB)
│   │   ├── crud/             # Database Operations (User CRUD)
│   │   ├── ingestion/        # Document Pipeline & Embedding Utils
│   │   ├── models/           # SQLModel Entities (User, DocumentRecord)
│   │   ├── schemas/          # Pydantic Request/Response Schemas
│   │   ├── init_db.py        # Database & pgvector Extension Initialization
│   │   └── main.py           # FastAPI Server Entrypoint
│   ├── pyproject.toml        # Poetry Dependency Definition
│   └── Dockerfile            # Container definition
├── frontend/                 # Next.js Application
│   ├── src/
│   │   ├── app/              # App Router Page Layouts
│   │   └── lib/              # API Client Library
│   ├── package.json
│   └── tailwind.config.ts
├── .env.example              # Environment Variable Template
├── LICENSE                   # MIT License
└── README.md
```

---

## 🚀 Quick Start Guide

### Prerequisites
- Python >= 3.11
- Node.js >= 18
- PostgreSQL database with `pgvector` extension enabled
- OpenAI API Key

### 1. Backend Setup

```bash
# Navigate to backend folder
cd backend

# Install dependencies via Poetry
poetry install

# Configure environment variables
cp ../.env.example .env

# Initialize database and superuser
python app/init_db.py

# Start FastAPI dev server
uvicorn app.main:app --reload --port 8000
```

FastAPI Documentation available at `http://localhost:8000/api/v1/docs`

### 2. Frontend Setup

```bash
# Navigate to frontend folder
cd frontend

# Install dependencies
npm install

# Start Next.js development server
npm run dev
```

Next.js App available at `http://localhost:3000`

---

## 🔌 API Endpoint Reference

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---------------|
| `POST` | `/api/v1/login/access-token` | OAuth2 User Token Login | No |
| `POST` | `/api/v1/documents/upload` | Upload & Embed PDF/DOCX/TXT/MD | Yes |
| `GET`  | `/api/v1/documents` | List Uploaded Documents | Yes |
| `DELETE` | `/api/v1/documents/{id}` | Delete Knowledge Base Document | Yes |
| `POST` | `/api/v1/qa/chat` | RAG Support Question with Citations | Yes |
| `GET`  | `/api/v1/qa/history` | Retrieve User Chat History | Yes |

---

## 📜 License

Distributed under the MIT License. See `LICENSE` for details.
