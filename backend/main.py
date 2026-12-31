"""FastAPI backend. Run: uvicorn backend.main:app --port 8000"""
import logging
import os
import uuid
from contextlib import asynccontextmanager
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from . import rag
from .config import load_settings
from .db import Database
from .llm import DOCUMENT_PROMPT, GENERAL_PROMPT, AllProvidersFailed, LLMRouter
from .speech import Transcriber

# Tracing tools would upload prompts (including private documents). Keep them off.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HISTORY_WINDOW = 10
MAX_AUDIO_BYTES = 10 * 1024 * 1024


class ChatRequest(BaseModel):
    session_id: UUID
    question: str = Field(min_length=1, max_length=4000)
    mode: Literal["cloud", "local"] = "cloud"
    document_id: UUID | None = None


def create_app(settings=None, database=None, router=None, embedder=None, transcriber=None):
    """Tests pass fake objects here; normally everything is built from settings."""
    settings = settings or load_settings()
    router = router or LLMRouter(settings)
    embedder = embedder or rag.Embedder(settings.embed_model)
    transcriber = transcriber or Transcriber(settings.whisper_model)
    state = {"db": database}

    @asynccontextmanager
    async def lifespan(_app):
        state["db"] = state["db"] or Database(settings.database_url)
        state["db"].init()
        yield

    app = FastAPI(title="Hybrid LLM Research Assistant API", lifespan=lifespan)

    def document_or_404(session_id: str, document_id: str):
        doc = state["db"].get_document(session_id, document_id)
        if not doc:
            raise HTTPException(404, "Document not found.")
        return doc

    def require_mode(mode: str):
        if not router.available()[mode]:
            name = "GOOGLE_API_KEY" if mode == "cloud" else "OLLAMA_BASE_URL"
            # Cloud mode still works with Ollama only.
            if mode == "cloud" and router.available()["local"]:
                return
            raise HTTPException(400, f"{mode.title()} model is not configured. Set {name}.")

    @app.get("/health")
    def health():
        return {"status": "ok", "available": router.available(),
                "session_limit": settings.session_limit}

    @app.get("/usage")
    def usage(session_id: UUID):
        return {"used": state["db"].used_today(str(session_id)), "limit": settings.session_limit}

    @app.get("/messages")
    def messages(session_id: UUID, document_id: UUID | None = None):
        return state["db"].load_messages(str(session_id), str(document_id) if document_id else None)

    @app.delete("/messages")
    def clear(session_id: UUID, document_id: UUID | None = None):
        state["db"].clear_messages(str(session_id), str(document_id) if document_id else None)
        return {"ok": True}

    @app.get("/documents")
    def documents(session_id: UUID):
        return state["db"].list_documents(str(session_id))

    # Plain "def" (not async): FastAPI runs it in a thread, so slow work does not block.
    @app.post("/documents")
    def upload(session_id: UUID = Form(...), mode: Literal["cloud", "local"] = Form(...),
               file: UploadFile = File(...)):
        sid = str(session_id)
        require_mode(mode)
        if len(state["db"].list_documents(sid)) >= settings.max_docs_per_session:
            raise HTTPException(400, "Document limit reached. Delete an old document first.")
        limit = settings.max_pdf_mb * 1024 * 1024
        data = file.file.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, f"PDF is larger than {settings.max_pdf_mb} MB.")
        try:
            pages = rag.extract_pages(data, settings.max_pdf_pages)
        except rag.PdfError as error:
            raise HTTPException(422, str(error))
        chunks = rag.chunk_pages(pages)
        try:
            vectors = embedder.embed([c["text"] for c in chunks])
        except Exception as error:
            logger.warning("Embedding failed (%s)", type(error).__name__)
            raise HTTPException(503, "Could not load the embedding model. The first run "
                                     "needs internet to download it.")
        doc_id = str(uuid.uuid4())
        filename = (file.filename or "document.pdf")[:200]
        state["db"].add_document(doc_id, sid, filename, mode, len(pages), chunks, vectors)
        return state["db"].get_document(sid, doc_id)

    @app.delete("/documents/{document_id}")
    def delete_document(document_id: UUID, session_id: UUID):
        document_or_404(str(session_id), str(document_id))
        state["db"].delete_document(str(session_id), str(document_id))
        return {"ok": True}

    @app.post("/chat")
    def chat(request: ChatRequest):
        db = state["db"]
        sid = str(request.session_id)
        question = request.question.strip()
        if not question:
            raise HTTPException(422, "Question is empty.")

        doc_id = str(request.document_id) if request.document_id else None
        doc = document_or_404(sid, doc_id) if doc_id else None
        # For a document, the mode saved at upload time wins over the request.
        mode = doc["mode"] if doc else request.mode
        require_mode(mode)

        usage_id = db.reserve_usage(sid, settings.session_limit, settings.global_limit)
        if usage_id is None:
            raise HTTPException(429, "Daily demo limit reached. Please try again later.")

        try:
            system, sources = GENERAL_PROMPT, []
            if doc:
                chunks = db.load_chunks(doc_id)
                overview = rag.is_overview_question(question)
                vector = embedder.embed([question])[0]
                picked = rag.select_chunks(chunks, vector, rag.CONTEXT_BUDGET[mode], overview)
                system = DOCUMENT_PROMPT.format(
                    name=doc["filename"],
                    coverage="" if len(picked) == len(chunks) else
                    "You see only selected parts, not the whole document.",
                    excerpts="\n\n".join(f"[p. {c['page']}] {c['text']}" for c in picked),
                )
                sources = [{"page": p} for p in sorted({c["page"] for c in picked})]

            # Cloud calls never receive messages that were written in local mode.
            history = db.load_messages(sid, doc_id, include_private=(mode == "local"))
            history = history[-HISTORY_WINDOW:]
            if mode == "local":
                history = [{**m, "content": m["content"][:1500]} for m in history[-6:]]

            result = router.generate(mode, system, history, question)
        except AllProvidersFailed:
            db.refund_usage(usage_id)
            hint = ("Check that Ollama is running and the model is pulled."
                    if mode == "local" else "Check your Gemini API key or Ollama server.")
            raise HTTPException(503, f"The {mode} model is unavailable. {hint}")
        except Exception as error:
            db.refund_usage(usage_id)
            logger.error("Chat failed (%s)", type(error).__name__)
            raise HTTPException(500, "Something went wrong while answering.")

        # Saving is separate: if the database fails now, the answer is not thrown away.
        saved = True
        try:
            db.save_exchange(sid, doc_id, question, result["answer"], result["model"],
                             result["provider"], mode == "local", sources)
        except Exception as error:
            logger.error("Saving the chat failed (%s)", type(error).__name__)
            saved = False
        return {**result, "sources": sources, "saved": saved}

    @app.post("/transcribe")
    def transcribe(file: UploadFile = File(...)):
        audio = file.file.read(MAX_AUDIO_BYTES + 1)
        if len(audio) > MAX_AUDIO_BYTES:
            raise HTTPException(413, "Recording is too long.")
        try:
            text = transcriber.transcribe(audio)
        except Exception as error:
            logger.warning("Transcription failed (%s)", type(error).__name__)
            raise HTTPException(503, "Could not convert speech to text. The first run needs "
                                     "internet to download the Whisper model.")
        return {"text": text}

    return app


app = create_app()
