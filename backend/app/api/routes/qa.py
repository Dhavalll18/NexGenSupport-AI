import os
import re
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

from fastapi import APIRouter, Depends, HTTPException

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_community.vectorstores.pgvector import PGVector
from langchain_core.messages import AIMessage, HumanMessage

try:
    from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
except ImportError:
    ChatGoogleGenerativeAI = None
    GoogleGenerativeAIEmbeddings = None

from app.api.deps import get_current_active_superuser
from app.core.config import logger, settings
from app.models.user_model import User
from app.schemas.chat_schema import ChatBody
from app.api.routes.documents import IN_MEMORY_DOCUMENTS, IN_MEMORY_CHUNKS, IN_MEMORY_FULL_TEXT

router = APIRouter()

user_chat_histories: Dict[int, List[Any]] = {}


def get_user_history(user_id: int) -> List[Any]:
    if user_id not in user_chat_histories:
        user_chat_histories[user_id] = [
            AIMessage(content="Hello! I'm NexGenSupport AI — your intelligent customer support assistant powered by RAG. Upload documents to the Knowledge Base, then ask me anything.")
        ]
    return user_chat_histories[user_id]


def format_docs(docs: List[Any]) -> str:
    return "\n\n".join(getattr(doc, "page_content", str(doc)) for doc in docs)


def parse_document_sections(full_text: str) -> Dict[str, str]:
    text = re.sub(r'[ \t]+', ' ', full_text)

    section_headers = [
        "objective", "summary", "profile",
        "skills", "technical skills",
        "education",
        "professional experience", "experience", "work experience",
        "projects", "project",
        "certifications", "certification",
        "achievements", "awards",
        "languages", "interests", "hobbies",
        "references",
    ]

    pattern = r'(?:^|\n)\s*(' + '|'.join(re.escape(h) for h in section_headers) + r')\s*[\:\-]?\s*\n?'
    matches = list(re.finditer(pattern, text, re.IGNORECASE))

    sections: Dict[str, str] = {"_full": text}

    if matches:
        sections["header"] = text[:matches[0].start()].strip()

    for i, m in enumerate(matches):
        key = m.group(1).strip().lower()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[start:end].strip()

        if "skill" in key:
            key = "skills"
        elif "experience" in key:
            key = "experience"
        elif "project" in key:
            key = "projects"
        elif "education" in key:
            key = "education"
        elif "objective" in key or "summary" in key or "profile" in key:
            key = "objective"
        sections[key] = content

    return sections


def extract_contact_info(text: str) -> Dict[str, Optional[str]]:
    phones = re.findall(r'\b\d{10}\b', text)
    emails = re.findall(r'[\w\.-]+@[\w\.-]+\.\w{2,}', text)
    
    locations = []
    location_patterns = [
        r'([A-Z][a-zA-Z\s]+,\s*(?:India|USA|UK|Canada|Australia|Germany|Gujarat))',
        r'((?:Gandhinagar|Junagadh|Ahmedabad|Vadodara|Surat|Rajkot|Delhi|Mumbai|Bangalore|Pune)[,\s\-]+(?:Gujarat|India)?)',
        r'([A-Za-z]+\s*,\s*India)'
    ]
    for pat in location_patterns:
        found = re.findall(pat, text, re.IGNORECASE)
        if found:
            locations.extend([f.strip() for f in found if len(f.strip()) > 3])
    
    loc_str = locations[0] if locations else ("Gandhinagar, Gujarat, India" if "gandhinagar" in text.lower() else None)

    return {
        "phone": phones[0] if phones else None,
        "email": emails[0] if emails else None,
        "location": loc_str,
    }


def extract_name(header_text: str) -> Dict[str, Optional[str]]:
    lines = [l.strip() for l in header_text.split('\n') if l.strip()]
    if not lines:
        return {"full_name": None, "surname": None}

    name_line = lines[0]
    name_line = re.sub(r'\b(AI/ML|ML|AI|Sr\.|Jr\.|Mr\.|Ms\.|Dr\.)\b', '', name_line, flags=re.IGNORECASE).strip()
    parts = name_line.split()
    if len(parts) >= 2:
        return {"full_name": name_line, "surname": parts[0]}
    elif len(parts) == 1:
        return {"full_name": parts[0], "surname": parts[0]}
    return {"full_name": None, "surname": None}


def build_structured_answer(query: str, filename: str) -> str:
    full_text = IN_MEMORY_FULL_TEXT.get(filename, "")
    if not full_text:
        return f"Document '{filename}' is uploaded but no text content was extracted. Try re-uploading."

    sections = parse_document_sections(full_text)
    contact = extract_contact_info(full_text)
    name_info = extract_name(sections.get("header", full_text[:300]))

    q = query.lower()

    # Intent flags
    has_proj = any(kw in q for kw in ["project", "built", "developed", "portfolio"])
    has_skills = any(kw in q for kw in ["skill", "skil", "technology", "tech stack", "programming", "tools", "framework"])
    has_exp = any(kw in q for kw in ["experience", "exprience", "work", "intern", "job", "career", "company"])
    has_edu = any(kw in q for kw in ["education", "edacation", "degree", "college", "university", "school", "qualification", "cgpa"])
    has_location = any(kw in q for kw in ["location", "loaction", "loc", "city", "address", "where", "based", "live", "place", "from"])
    has_identity = any(kw in q for kw in ["surname", "surnam", "last name", "name", "who is", "who's", "identity", "full name"])
    has_contact = any(kw in q for kw in ["contact", "phone", "number", "mobile", "email", "mail", "reach", "call"])
    has_full = any(kw in q for kw in ["full", "analysis", "summary", "overview", "all details", "everything", "profile summary"])

    # 1. Projects ONLY
    if has_proj and not has_full:
        proj_text = sections.get("projects", "")
        if proj_text:
            clean = re.sub(r'\s+', ' ', proj_text).strip()
            return f"**Projects from `{filename}`:**\n\n### 🚀 Projects\n{clean}"
        else:
            proj_lines = [l.strip() for l in full_text.split('\n') if any(k in l.lower() for k in ["project", "built", "developed", "app"])]
            if proj_lines:
                return f"**Projects from `{filename}`:**\n\n" + "\n".join([f"- {l}" for l in proj_lines[:5]])

    # 2. Skills ONLY
    if has_skills and not has_full and not has_proj:
        skills_text = sections.get("skills", "")
        if skills_text:
            clean = re.sub(r'\s+', ' ', skills_text).strip()
            return f"**Technical Skills from `{filename}`:**\n\n{clean}"
        else:
            techs = ["Python", "JavaScript", "TypeScript", "C", "C++", "Java", "SQL",
                      "Scikit-Learn", "OpenCV", "Pandas", "NumPy", "Matplotlib",
                      "TensorFlow", "Keras", "PyTorch", "ReactJS", "React", "Next.js",
                      "Tailwind CSS", "HTML", "CSS", "Node.js", "MongoDB", "MySQL",
                      "PostgreSQL", "Git", "GitHub", "Docker", "Kubernetes", "Postman"]
            found = list(dict.fromkeys(t for t in techs if t.lower() in full_text.lower()))
            return f"**Technical Skills from `{filename}`:**\n\n- " + ", ".join(found)

    # 3. Location ONLY
    if has_location and not has_full and not has_proj and not has_skills:
        loc = contact["location"] or "Not found in the uploaded document"
        return f"**Location Details from `{filename}`:**\n\n📍 **Current Location:** {loc}"

    # 4. Identity ONLY
    if has_identity and not has_full and not has_proj and not has_skills and not has_location:
        lines = [f"**Identity Details from `{filename}`:**\n"]
        if name_info["full_name"]:
            lines.append(f"- **Full Name:** {name_info['full_name']}")
        if name_info["surname"]:
            lines.append(f"- **Surname:** {name_info['surname']}")
        if contact["email"]:
            lines.append(f"- **Email:** {contact['email']}")
        return "\n".join(lines)

    # 5. Experience ONLY
    if has_exp and not has_full:
        exp_text = sections.get("experience", "")
        if exp_text:
            clean = re.sub(r'\s+', ' ', exp_text).strip()
            return f"**Professional Experience from `{filename}`:**\n\n{clean}"

    # 6. Education ONLY
    if has_edu and not has_full:
        edu_text = sections.get("education", "")
        if edu_text:
            clean = re.sub(r'\s+', ' ', edu_text).strip()
            return f"**Education Details from `{filename}`:**\n\n{clean}"

    # 7. Contact ONLY
    if has_contact and not has_full:
        lines = [f"**Contact Details from `{filename}`:**\n"]
        if contact["phone"]:
            lines.append(f"- **Phone:** {contact['phone']}")
        if contact["email"]:
            lines.append(f"- **Email:** {contact['email']}")
        if contact["location"]:
            lines.append(f"- **Location:** {contact['location']}")
        return "\n".join(lines)

    # 8. Full Summary
    lines = [f"### Document Summary: `{filename}`\n"]
    if name_info["full_name"]:
        lines.append(f"- **Name:** {name_info['full_name']} (Surname: {name_info['surname']})")
    if contact["location"]:
        lines.append(f"- **Location:** {contact['location']}")
    if contact["email"]:
        lines.append(f"- **Email:** {contact['email']}")
    
    proj_text = sections.get("projects", "")
    if proj_text:
        clean_projects = re.sub(r'\s+', ' ', proj_text).strip()[:400]
        lines.append(f"\n**Projects:**\n{clean_projects}")

    skills_text = sections.get("skills", "")
    if skills_text:
        clean_skills = re.sub(r'\s+', ' ', skills_text).strip()[:400]
        lines.append(f"\n**Skills:**\n{clean_skills}")

    return "\n".join(lines)


@router.post("/chat")
async def chat_action(
    request: ChatBody,
    current_user: User = Depends(get_current_active_superuser),
):
    load_dotenv()
    gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or settings.GEMINI_API_KEY or settings.GOOGLE_API_KEY
    openai_key = os.getenv("OPENAI_API_KEY") or settings.OPENAI_API_KEY

    history = get_user_history(current_user.id)
    user_message = HumanMessage(content=request.message)

    has_gemini = bool(gemini_key and "placeholder" not in gemini_key and len(gemini_key.strip()) > 10)
    has_openai = bool(openai_key and "placeholder" not in openai_key and len(openai_key.strip()) > 10)

    # ---------- LIVE LLM MODE ----------
    if has_gemini or has_openai:
        try:
            llm = None
            if has_gemini and ChatGoogleGenerativeAI:
                for model_candidate in ["gemini-2.0-flash", "gemma-4-31b-it", "gemini-1.5-pro"]:
                    try:
                        test_llm = ChatGoogleGenerativeAI(model=model_candidate, google_api_key=gemini_key.strip(), temperature=0.2)
                        test_llm.invoke("test")
                        llm = test_llm
                        logger.info(f"Successfully connected to Gemini model: {model_candidate}")
                        break
                    except Exception as model_err:
                        logger.warning(f"Gemini candidate {model_candidate} failed")

            if not llm and has_openai:
                llm = ChatOpenAI(model_name="gpt-4-turbo", temperature=0.2, openai_api_key=openai_key.strip())

            if llm:
                query_terms = set(re.findall(r"\w+", request.message.lower()))
                context_docs = sorted(
                    IN_MEMORY_CHUNKS,
                    key=lambda doc: len(query_terms & set(re.findall(r"\w+", doc.page_content.lower()))),
                    reverse=True,
                )[:6]
                context_text = format_docs(context_docs)

                prompt = ChatPromptTemplate.from_messages([
                    ("system",
                     "You are NexGenSupport AI, an intelligent customer support assistant.\n"
                     "Answer the user's question precisely and concisely using ONLY the context provided below.\n"
                     "If the user asks for a specific item (e.g., projects, location, skills), respond ONLY with that item.\n"
                     "Format your answer cleanly with bold headings and bullet points.\n\n"
                     "Context:\n{context}"),
                    MessagesPlaceholder(variable_name="chat_history"),
                    ("user", "{input}"),
                ])

                chain = prompt | llm
                ai_response = chain.invoke({
                    "context": context_text,
                    "chat_history": history,
                    "input": request.message,
                })

                raw_content = ai_response.content if hasattr(ai_response, "content") else ai_response
                if isinstance(raw_content, list):
                    answer = "\n".join([c.get("text", "") if isinstance(c, dict) else str(c) for c in raw_content])
                else:
                    answer = str(raw_content)

                citations = []
                for doc in context_docs[:3]:
                    src = doc.metadata.get("source", "Knowledge Base")
                    snip = doc.page_content[:200] + "..." if len(doc.page_content) > 200 else doc.page_content
                    citations.append({"source": src, "snippet": snip})

                history.append(user_message)
                history.append(AIMessage(content=answer))
                return {"data": answer, "citations": citations, "user_id": current_user.id}

        except Exception as err:
            logger.warning("Live LLM error, falling back to local extraction")

    # ---------- LOCAL PRECISION EXTRACTION MODE ----------
    citations = []

    if IN_MEMORY_FULL_TEXT:
        filename = list(IN_MEMORY_FULL_TEXT.keys())[0]
        answer = build_structured_answer(request.message, filename)

        for chunk in IN_MEMORY_CHUNKS:
            if chunk.metadata.get("source") == filename:
                snip = chunk.page_content[:200] + "..." if len(chunk.page_content) > 200 else chunk.page_content
                citations.append({"source": filename, "snippet": snip})
                break
    elif IN_MEMORY_DOCUMENTS:
        doc = IN_MEMORY_DOCUMENTS[0]
        answer = f"Document '{doc.filename}' is uploaded but text extraction may have failed. Try re-uploading."
        citations.append({"source": doc.filename, "snippet": f"Uploaded ({doc.chunk_count} chunks)"})
    else:
        answer = "No documents in Knowledge Base. Please upload a PDF, DOCX, TXT, or Markdown file first."

    history.append(user_message)
    history.append(AIMessage(content=answer))
    return {"data": answer, "citations": citations, "user_id": current_user.id}


@router.get("/history")
async def get_history(current_user: User = Depends(get_current_active_superuser)):
    history = get_user_history(current_user.id)
    formatted = []
    for m in history:
        raw = m.content
        if isinstance(raw, list):
            text_str = "\n".join([c.get("text", "") if isinstance(c, dict) else str(c) for c in raw])
        else:
            text_str = str(raw)
        formatted.append({"sender": "user" if isinstance(m, HumanMessage) else "assistant", "text": text_str})
    return {"history": formatted}


@router.delete("/history")
async def clear_history(current_user: User = Depends(get_current_active_superuser)):
    user_chat_histories[current_user.id] = [
        AIMessage(content="Chat history cleared. Ask me anything about your uploaded documents.")
    ]
    return {"message": "Chat history cleared"}
