"""RAG: PDF -> pages -> chunks -> embeddings -> pick the relevant chunks.

Embeddings are ALWAYS computed on this machine (fastembed), so indexing a PDF
never sends it to Google, in either mode.
"""
import io
import threading

import numpy as np
from pypdf import PdfReader

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
# How much document text goes into one prompt (in characters).
CONTEXT_BUDGET = {"cloud": 24000, "local": 8000}
OVERVIEW_WORDS = ("summar", "overview", "analy", "whole document", "entire", "main points",
                  "key findings", "methodology", "limitation")


class PdfError(ValueError):
    """A problem the user can understand and fix."""


def extract_pages(data: bytes, max_pages: int) -> list[tuple[int, str]]:
    if not data.startswith(b"%PDF"):
        raise PdfError("This file is not a PDF.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise PdfError("This PDF is password protected.")
        if len(reader.pages) > max_pages:
            raise PdfError(f"PDF has {len(reader.pages)} pages. The limit is {max_pages}.")
        pages = []
        for number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").replace("\x00", "")  # Postgres rejects NUL
            text = text.encode("utf-8", "ignore").decode("utf-8")
            text = " ".join(text.split())
            if text:
                pages.append((number, text))
    except PdfError:
        raise
    except Exception as error:
        raise PdfError("Could not read this PDF. The file may be damaged.") from error
    if not pages:
        raise PdfError("No text found. Scanned/image PDFs need OCR first.")
    return pages


def chunk_pages(pages) -> list[dict]:
    """Cut each page into overlapping pieces so a sentence is not lost at a border."""
    chunks = []
    for number, text in pages:
        start = 0
        while start < len(text):
            end = min(start + CHUNK_SIZE, len(text))
            if end < len(text):
                space = text.rfind(" ", start + CHUNK_SIZE // 2, end)
                if space != -1:
                    end = space
            chunks.append({"page": number, "text": text[start:end].strip()})
            if end >= len(text):
                break
            start = end - CHUNK_OVERLAP
    return chunks


class Embedder:
    def __init__(self, model_name: str):
        self.model_name = model_name
        self._model = None
        self._lock = threading.Lock()

    def embed(self, texts: list[str]) -> list[list[float]]:
        with self._lock:
            if self._model is None:  # loaded on first use (downloads once)
                from fastembed import TextEmbedding

                self._model = TextEmbedding(model_name=self.model_name)
            return [v.tolist() for v in self._model.embed(texts, batch_size=32)]


def is_overview_question(question: str) -> bool:
    q = question.lower()
    return any(word in q for word in OVERVIEW_WORDS)


def select_chunks(chunks, query_vector, budget: int, overview: bool) -> list[dict]:
    """Small document: send everything. Summary: spread over the document.
    Specific question: most similar chunks (cosine similarity)."""
    if sum(len(c["text"]) for c in chunks) <= budget:
        return list(chunks)
    count = max(1, budget // CHUNK_SIZE)
    if overview:
        picked = np.unique(np.linspace(0, len(chunks) - 1, count).round().astype(int))
    else:
        matrix = np.array([c["embedding"] for c in chunks], dtype=np.float32)
        query = np.array(query_vector, dtype=np.float32)
        norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query)
        scores = matrix @ query / np.where(norms == 0, 1, norms)
        picked = sorted(np.argsort(scores)[::-1][:count])  # keep reading order
    return [chunks[i] for i in picked]
