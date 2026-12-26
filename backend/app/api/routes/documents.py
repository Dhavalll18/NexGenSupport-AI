import os
import tempfile
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlmodel import select, Session
from datetime import datetime
from dotenv import load_dotenv

from app.api.deps import SessionDep, get_current_active_superuser
from app.core.config import settings, logger
from app.models.user_model import User
from app.models.document_model import DocumentRecord, DocumentOut, DocumentListOut

from langchain_community.document_loaders import PyPDFLoader, TextLoader

try:
    from langchain_community.document_loaders import Docx2txtLoader
except ImportError:
    Docx2txtLoader = None

try:
    from langchain_text_splitters import TokenTextSplitter
except ImportError:
    from langchain.text_splitter import TokenTextSplitter

from langchain_community.vectorstores.pgvector import PGVector
from langchain_openai import OpenAIEmbeddings

try:
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
except ImportError:
    GoogleGenerativeAIEmbeddings = None

router = APIRouter()

MAX_FILE_SIZE = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}

# In-memory stores for seamless offline / demo operation
IN_MEMORY_DOCUMENTS: List[DocumentRecord] = []
IN_MEMORY_CHUNKS: List[Any] = []
# Store FULL raw text per document for accurate extraction (key: filename)
IN_MEMORY_FULL_TEXT: Dict[str, str] = {}
next_doc_id = 1


def get_loader_for_file(file_path: str, extension: str):
    if extension == ".pdf":
        return PyPDFLoader(file_path)
    elif extension == ".docx":
        if Docx2txtLoader:
            try:
                return Docx2txtLoader(file_path)
            except Exception:
                pass
        return TextLoader(file_path, encoding="utf-8")
    elif extension == ".md" or extension == ".txt":
        return TextLoader(file_path, encoding="utf-8")
    else:
        return TextLoader(file_path, encoding="utf-8")


def get_embeddings_instance():
    load_dotenv()
    gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or settings.GEMINI_API_KEY or settings.GOOGLE_API_KEY
    if gemini_key and GoogleGenerativeAIEmbeddings and "placeholder" not in gemini_key and len(gemini_key) > 10:
        logger.info("Using Google Gemini Embeddings (Free Tier)")
        return GoogleGenerativeAIEmbeddings(model="models/embedding-001", google_api_key=gemini_key)

    openai_key = os.getenv("OPENAI_API_KEY") or settings.OPENAI_API_KEY or "sk-demo-key"
    return OpenAIEmbeddings(openai_api_key=openai_key)


@router.post("/upload", response_model=DocumentOut)
async def upload_document(
    file: UploadFile = File(...),
    session: SessionDep = None,
    current_user: User = Depends(get_current_active_superuser),
):
    global next_doc_id, IN_MEMORY_CHUNKS
    filename = file.filename or "file.txt"
    extension = os.path.splitext(filename)[1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{extension}'. Allowed: PDF, DOCX, TXT, MD"
        )

    content = await file.read(MAX_FILE_SIZE + 1)
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File exceeds 10 MB limit.")
    file_size = len(content)

    with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp_file:
        temp_file.write(content)
        temp_path = temp_file.name

    try:
        loader = get_loader_for_file(temp_path, extension)
        documents = loader.load()

        # Store the FULL raw text before chunking (critical for accurate extraction)
        full_raw_text = "\n\n".join([doc.page_content for doc in documents])
        IN_MEMORY_FULL_TEXT[filename] = full_raw_text
        logger.info(f"Stored full text for {filename}: {len(full_raw_text)} chars")

        text_splitter = TokenTextSplitter(chunk_size=1000, chunk_overlap=100)
        chunks = text_splitter.split_documents(documents)

        for chunk in chunks:
            chunk.metadata["source"] = filename
            chunk.metadata["file_type"] = extension

        # Store chunks in memory for instant retrieval
        IN_MEMORY_CHUNKS.extend(chunks)

        # Attempt vector insertion in PGVector if PostgreSQL database is running
        try:
            embeddings = get_embeddings_instance()
            PGVector.from_documents(
                embedding=embeddings,
                documents=chunks,
                collection_name="docs",
                connection_string=settings.SYNC_DATABASE_URI,
                pre_delete_collection=False
            )
        except Exception as embed_err:
            logger.warning("PostgreSQL/Vector database store skipped")

        doc_record = DocumentRecord(
            id=next_doc_id,
            filename=filename,
            file_type=extension,
            file_size=file_size,
            status="PROCESSED",
            chunk_count=len(chunks),
            created_at=datetime.utcnow()
        )
        next_doc_id += 1

        # Save to SQL database if connected, else fallback to in-memory list
        db_saved = False
        if session:
            try:
                session.add(doc_record)
                session.commit()
                session.refresh(doc_record)
                db_saved = True
            except Exception as db_err:
                logger.warning(f"Could not persist to SQL database: {db_err}")

        if not db_saved:
            IN_MEMORY_DOCUMENTS.insert(0, doc_record)

        logger.info(f"Successfully processed document {filename} ({len(chunks)} chunks)")
        return doc_record

    except Exception as e:
        logger.error(f"Failed to process uploaded file {filename}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process uploaded file."
        )
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@router.get("", response_model=DocumentListOut)
async def list_documents(
    session: SessionDep = None,
    current_user: User = Depends(get_current_active_superuser),
):
    if session:
        try:
            statement = select(DocumentRecord).order_by(DocumentRecord.created_at.desc())
            documents = session.exec(statement).all()
            if documents:
                return DocumentListOut(data=documents, count=len(documents))
        except Exception as e:
            logger.warning(f"Could not fetch from database: {e}")

    return DocumentListOut(data=IN_MEMORY_DOCUMENTS, count=len(IN_MEMORY_DOCUMENTS))


@router.delete("/{document_id}")
async def delete_document(
    document_id: int,
    session: SessionDep = None,
    current_user: User = Depends(get_current_active_superuser),
):
    global IN_MEMORY_DOCUMENTS, IN_MEMORY_CHUNKS
    deleted_doc = None

    if session:
        try:
            doc = session.get(DocumentRecord, document_id)
            if doc:
                deleted_doc = doc.filename
                session.delete(doc)
                session.commit()
        except Exception:
            pass

    for d in IN_MEMORY_DOCUMENTS:
        if d.id == document_id:
            deleted_doc = d.filename

    if deleted_doc:
        IN_MEMORY_CHUNKS[:] = [c for c in IN_MEMORY_CHUNKS if c.metadata.get("source") != deleted_doc]
        IN_MEMORY_FULL_TEXT.pop(deleted_doc, None)

    IN_MEMORY_DOCUMENTS = [d for d in IN_MEMORY_DOCUMENTS if d.id != document_id]
    return {"message": "Document deleted successfully"}
