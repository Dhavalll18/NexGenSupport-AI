"""NexGenSupport API: authenticated, persistent, source-grounded support."""
import base64
import hashlib
import hmac
import json
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, File, Form, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.knowledge import GeminiProvider, KnowledgeStore, extract_text, split_text, valid_citations

MAX_UPLOAD = 10 * 1024 * 1024
bearer = HTTPBearer(auto_error=False)


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def create_app(store=None, provider=None, password=None, secret=None):
    store = store or KnowledgeStore()
    provider = provider or GeminiProvider()
    password = password or os.getenv("ADMIN_PASSWORD") or os.getenv("FIRST_SUPERUSER_PASSWORD")
    secret = secret or os.getenv("JWT_SECRET") or os.getenv("SECRET_KEY_ACCESS_API")

    @asynccontextmanager
    async def lifespan(app):
        if not password or len(password) < 12 or not secret or len(secret) < 32:
            raise RuntimeError("Set ADMIN_PASSWORD (12+ chars) and JWT_SECRET (32+ chars).")
        await run_in_threadpool(store.initialize)
        yield

    app = FastAPI(title="NexGenSupport AI", version="2.0.0", lifespan=lifespan, docs_url="/api/v1/docs", openapi_url="/api/v1/openapi.json")
    attempts = {}

    def sign(body):
        return b64(hmac.new(secret.encode(),body.encode(),hashlib.sha256).digest())

    def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        try:
            token = credentials.credentials if credentials else ""
            header, payload, signature = token.split(".")
            if header != b64(b'{"alg":"HS256","typ":"JWT"}') or not hmac.compare_digest(signature,sign(header+"."+payload)):
                raise ValueError()
            data = json.loads(base64.urlsafe_b64decode(payload+"="*((-len(payload))%4)))
            if data.get("sub") != "workspace-admin" or data["exp"] <= time.time():
                raise ValueError()
        except Exception:
            raise HTTPException(401,"Invalid or expired session",headers={"WWW-Authenticate":"Bearer"})
        return "workspace-admin"

    @app.get("/health")
    def health():
        return {"status":"ok","storage":"postgresql-pgvector" if store.postgres else "sqlite","gemini_configured":provider.available}

    @app.post("/api/v1/login/access-token")
    def login(username: str = Form(...), password_input: str = Form(..., alias="password")):
        # Shared single-admin workspace; rate limit failed attempts (per process).
        now = time.monotonic()
        attempts["fails"] = [t for t in attempts.get("fails",[]) if now-t<60]
        if len(attempts["fails"]) >= 8:
            raise HTTPException(429,"Too many attempts; try again shortly")
        if not hmac.compare_digest(username.encode(),(os.getenv("ADMIN_EMAIL") or os.getenv("FIRST_SUPERUSER") or "admin").encode()) or not hmac.compare_digest(password_input.encode(),password.encode()):
            attempts["fails"].append(now)
            raise HTTPException(401,"Invalid credentials")
        attempts["fails"] = []
        header = b64(b'{"alg":"HS256","typ":"JWT"}')
        payload = b64(json.dumps({"sub":"workspace-admin","exp":int(time.time())+3600},separators=(",",":")).encode())
        return {"access_token":header+"."+payload+"."+sign(header+"."+payload),"token_type":"bearer"}

    @app.post("/api/v1/documents/upload")
    async def upload(file: UploadFile = File(...), user=Depends(current_user)):
        name = os.path.basename(file.filename or "file").replace("\\","/").split("/")[-1][:180]
        data = await file.read(MAX_UPLOAD+1)
        if not data or len(data)>MAX_UPLOAD:
            raise HTTPException(413,"File must be between 1 byte and 10 MB")
        try:
            text = await run_in_threadpool(extract_text,name,data)
            chunks = await run_in_threadpool(split_text,text)
        except Exception:
            raise HTTPException(400,"Cannot parse this document. Use a readable PDF, DOCX, TXT or Markdown file.")
        vectors = None
        warning = None
        if store.postgres and provider.available:
            try:
                vectors = await run_in_threadpool(provider.embed,chunks)
                if len(vectors)!=len(chunks) or any(not v for v in vectors):
                    raise ValueError("Incomplete embeddings")
            except Exception:
                vectors = None
                warning = "Embedding failed; document stored for keyword retrieval. Re-upload after fixing Gemini configuration."
        result = await run_in_threadpool(store.add,name,len(data),chunks,vectors,provider.embedding_model if vectors else None)
        return {**result,"warning":warning}

    @app.get("/api/v1/documents")
    def list_documents(user=Depends(current_user)):
        return {"data":store.documents()}

    @app.delete("/api/v1/documents/{document_id}")
    def delete(document_id: str,user=Depends(current_user)):
        if not store.delete(document_id):
            raise HTTPException(404,"Document not found")
        return {"deleted":True}

    class Question(BaseModel):
        message: str = Field(min_length=2,max_length=2000)

    @app.post("/api/v1/qa/chat")
    def chat(body: Question,user=Depends(current_user)):
        question = body.message.strip()
        if len(question)<2:
            raise HTTPException(422,"Enter a question")
        vector = None
        if store.postgres and provider.available:
            try:
                vector = provider.embed([question],query=True)[0]
            except Exception:
                pass
        sources,retrieval = store.retrieve(question,vector,provider.embedding_model if vector else None)
        mode = "no_match"
        answer = "I couldn't find relevant information in the uploaded knowledge base."
        if sources:
            mode = "extractive"
            answer = "\n\n".join(f"[{i+1}] {row['text'][:700]}" for i,row in enumerate(sources[:3]))
            if provider.available:
                try:
                    generated = provider.answer(question,sources)
                    if generated and valid_citations(generated, len(sources)):
                        answer,mode = generated,"gemini"
                except Exception:
                    pass
        citations = [{"source":row["name"],"chunk":row["position"]+1,"snippet":row["text"][:400],"score":row["score"]} for row in sources]
        store.save_history(question,answer,mode,retrieval,citations)
        return {"data":answer,"citations":citations,"mode":mode,"retrieval":retrieval}

    @app.get("/api/v1/qa/history")
    def history(user=Depends(current_user)):
        return {"history":store.history()}

    @app.delete("/api/v1/qa/history")
    def clear_history(user=Depends(current_user)):
        store.clear_history()
        return {"cleared":True}

    return app


app = create_app()
