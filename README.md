# Hybrid LLM Research Assistant

FastAPI + Streamlit + PostgreSQL + LangChain. Research chat, PDF question answering (RAG),
a per-document choice between Gemini and a local Llama, and voice input/output.

```
Browser -> Streamlit (frontend/) -> FastAPI (backend/) -> Gemini or Ollama
                                        |-> PostgreSQL (chat, chunks, limits)
                                        |-> fastembed + faster-whisper (run locally)
```

## Run locally (Windows PowerShell)
Use Python 3.12. PostgreSQL must be running.

    py -3.12 -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env      # then edit .env
    ollama pull llama3:8b       # only for the local model
    python run.py               # open http://localhost:8501

The first PDF upload and the first voice message download models (internet needed, once).
To debug, use two terminals: `uvicorn backend.main:app --reload` and `streamlit run frontend/app.py`.
API docs: http://127.0.0.1:8000/docs

## Docker
    docker compose up --build

For Ollama on your PC set `OLLAMA_BASE_URL=http://host.docker.internal:11434` in `.env`.

## Deploy (Render + Neon)
Render > Web Service > Docker. Set `GOOGLE_API_KEY` and `DATABASE_URL`.
- Do not set `OLLAMA_BASE_URL` (no Ollama there), so only the Gemini option is shown.
- Embedding and Whisper models need much RAM. A small free instance will likely run out of
  memory on PDF upload or voice; use a larger instance.

## Privacy: what "Local" really means
- The PDF text goes only to your Ollama server; there is no Gemini fallback.
- Text chunks and chat are stored in `DATABASE_URL`. For confidential files use a
  PostgreSQL on your own machine, not a hosted one.
- `OLLAMA_BASE_URL` must point to a machine you control.
- Speech-to-text runs on the backend; voice output uses only offline browser voices.
- The session id in the URL works like a password: do not share the link.

## Tests
    pip install -r requirements-dev.txt
    $env:TEST_DATABASE_URL="postgresql://postgres:change_me@localhost:5432/test_db"
    python -m pytest
Use an EMPTY test database: the tests drop the tables.

## Limits
Text PDFs only (no OCR), up to 15 MB / 100 pages. For long documents the model sees selected
parts, so a "summary" is based on samples spread across the file.
No user login. Add one before storing real company documents on a public server.
