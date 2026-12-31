"""All settings are read in one place."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


@dataclass(frozen=True)
class Settings:
    database_url: str = ""
    google_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_model: str = "gemini-3.8-flash"
    ollama_url: str = ""
    ollama_model: str = "llama3:8b"
    embed_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    whisper_model: str = "small"
    session_limit: int = 20
    global_limit: int = 300
    max_pdf_mb: int = 15
    max_pdf_pages: int = 100
    max_docs_per_session: int = 5


def load_settings() -> Settings:
    # If a .env file exists, the AI provider values come ONLY from that file.
    # So an old PowerShell GOOGLE_API_KEY cannot silently keep Gemini enabled.
    # Without a .env file (Docker / Render) we read normal environment variables.
    file_values = dotenv_values(ENV_FILE) if ENV_FILE.exists() else None

    def general(name: str, default: str = "") -> str:
        value = os.getenv(name) or (file_values or {}).get(name) or default
        return value.strip()

    def provider(name: str) -> str:
        source = file_values if file_values is not None else os.environ
        return (source.get(name) or "").strip()

    d = Settings()
    return Settings(
        database_url=general("DATABASE_URL"),
        google_api_key=provider("GOOGLE_API_KEY"),
        gemini_model=general("GEMINI_MODEL", d.gemini_model),
        gemini_fallback_model=general("GEMINI_FALLBACK_MODEL", d.gemini_fallback_model),
        ollama_url=provider("OLLAMA_BASE_URL"),
        ollama_model=general("OLLAMA_MODEL", d.ollama_model),
        embed_model=general("EMBED_MODEL", d.embed_model),
        whisper_model=general("WHISPER_MODEL", d.whisper_model),
        session_limit=int(general("MAX_MSGS_PER_SESSION_PER_DAY", "20")),
        global_limit=int(general("MAX_MSGS_GLOBAL_PER_DAY", "300")),
        max_pdf_mb=int(general("MAX_PDF_MB", "15")),
        max_pdf_pages=int(general("MAX_PDF_PAGES", "100")),
        max_docs_per_session=int(general("MAX_DOCS_PER_SESSION", "5")),
    )
