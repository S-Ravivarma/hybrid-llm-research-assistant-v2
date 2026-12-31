"""Needs PostgreSQL. Set TEST_DATABASE_URL to an EMPTY test database.
AI models are replaced by fakes, so no API key or Ollama is needed."""
import io
import os
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from backend import rag
from backend.config import Settings
from backend.db import Database
from backend.llm import LLMRouter
from backend.main import create_app

URL = os.getenv("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")


def make_pdf(pages):
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    for text in pages:
        for i in range(0, len(text), 80):
            pdf.drawString(30, 800 - (i // 80) * 14, text[i:i + 80])
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


class FakeModel:
    def __init__(self, log, name, fail):
        self.log, self.name, self.fail = log, name, fail

    def invoke(self, messages):
        self.log.append((self.name, "\n".join(m.content for m in messages)))
        if self.name in self.fail:
            raise ConnectionError("down")
        return type("Reply", (), {"text": f"answer from {self.name}"})()


class FakeRouter(LLMRouter):
    def __init__(self, settings):
        super().__init__(settings)
        self.log, self.fail = [], set()

    def _gemini(self, model):
        return FakeModel(self.log, model, self.fail)

    def _ollama(self):
        return FakeModel(self.log, "ollama", self.fail)


class FakeEmbedder:
    def embed(self, texts):
        return [[float("zebra" in t.lower()), 1.0] for t in texts]


class FakeTranscriber:
    def transcribe(self, audio):
        return "hello"


@pytest.fixture
def env():
    with psycopg.connect(URL, autocommit=True) as c:
        c.execute("DROP TABLE IF EXISTS chunks, documents, messages, usage_log")
    settings = Settings(database_url=URL, google_api_key="k", ollama_url="http://x",
                        session_limit=5, global_limit=8, max_pdf_pages=10)
    router = FakeRouter(settings)
    app = create_app(settings, Database(URL), router, FakeEmbedder(), FakeTranscriber())
    with TestClient(app) as client:
        yield client, router


def upload(client, sid, mode, pages=("The zebra result is 42.",)):
    return client.post("/documents", data={"session_id": sid, "mode": mode},
                       files={"file": ("p.pdf", make_pdf(pages), "application/pdf")})


def ask(client, sid, question, **extra):
    return client.post("/chat", json={"session_id": sid, "question": question, **extra})


def new_sid():
    return str(uuid.uuid4())


@needs_db
def test_local_document_never_reaches_gemini(env):
    client, router = env
    sid = new_sid()
    doc = upload(client, sid, "local").json()
    # Even if the request says cloud, the document's saved mode wins.
    reply = ask(client, sid, "zebra?", mode="cloud", document_id=doc["id"])
    assert reply.json()["provider"] == "local"
    assert [name for name, _ in router.log] == ["ollama"]
    assert "zebra result is 42" in router.log[0][1]
    router.fail.add("ollama")
    router.log.clear()
    assert ask(client, sid, "again", document_id=doc["id"]).status_code == 503
    assert [name for name, _ in router.log] == ["ollama"]  # no cloud fallback


@needs_db
def test_local_general_history_is_hidden_from_cloud(env):
    client, router = env
    sid = new_sid()
    ask(client, sid, "SECRET-PLAN", mode="local")
    router.log.clear()
    ask(client, sid, "public question", mode="cloud")
    assert "SECRET-PLAN" not in router.log[0][1]


@needs_db
def test_document_history_is_separate_and_cited(env):
    client, router = env
    sid = new_sid()
    doc = upload(client, sid, "cloud").json()
    reply = ask(client, sid, "zebra?", document_id=doc["id"]).json()
    assert reply["sources"] == [{"page": 1}]
    assert client.get("/messages", params={"session_id": sid}).json() == []
    rows = client.get("/messages", params={"session_id": sid, "document_id": doc["id"]}).json()
    assert [r["role"] for r in rows] == ["user", "assistant"]


@needs_db
def test_cloud_fallback_order(env):
    client, router = env
    router.fail.update({"gemini-3.8-flash", "gemini-3.5-flash-lite"})
    reply = ask(client, new_sid(), "hi").json()
    assert reply["provider"] == "local" and len(reply["failed"]) == 2


@needs_db
def test_other_session_cannot_read_document(env):
    client, _ = env
    owner, stranger = new_sid(), new_sid()
    doc = upload(client, owner, "cloud").json()
    assert ask(client, stranger, "x", document_id=doc["id"]).status_code == 404
    assert client.delete(f"/documents/{doc['id']}", params={"session_id": stranger}).status_code == 404
    assert client.delete(f"/documents/{doc['id']}", params={"session_id": owner}).status_code == 200
    assert client.get("/documents", params={"session_id": owner}).json() == []


@needs_db
def test_limits_survive_clear_and_failures_are_refunded(env):
    client, router = env
    sid = new_sid()
    router.fail.add("ollama")
    assert ask(client, sid, "q", mode="local").status_code == 503
    assert client.get("/usage", params={"session_id": sid}).json()["used"] == 0
    router.fail.clear()
    for _ in range(5):
        assert ask(client, sid, "q").status_code == 200
    client.delete("/messages", params={"session_id": sid})
    assert ask(client, sid, "q").status_code == 429
    other = new_sid()
    assert [ask(client, other, "q").status_code for _ in range(4)] == [200, 200, 200, 429]


@needs_db
def test_answer_survives_a_failed_save(env, monkeypatch):
    client, _ = env

    def broken(*args):
        raise psycopg.OperationalError("down")

    monkeypatch.setattr(Database, "save_exchange", broken)
    reply = ask(client, new_sid(), "hi")
    assert reply.status_code == 200 and reply.json()["saved"] is False


@needs_db
def test_bad_input(env):
    client, _ = env
    sid = new_sid()
    bad = client.post("/documents", data={"session_id": sid, "mode": "cloud"},
                      files={"file": ("a.pdf", b"not a pdf", "application/pdf")})
    assert bad.status_code == 422
    assert upload(client, sid, "cloud", pages=("x",) * 11).status_code == 422
    assert upload(client, sid, "cloud", pages=("",)).status_code == 422
    assert upload(client, sid, "banana").status_code == 422
    assert ask(client, sid, "   ").status_code == 422
    assert ask(client, "not-a-uuid", "q").status_code == 422
    voice = client.post("/transcribe", files={"file": ("a.wav", b"x", "audio/wav")})
    assert voice.json() == {"text": "hello"}


@needs_db
def test_old_database_is_upgraded(env):
    with psycopg.connect(URL, autocommit=True) as c:
        c.execute("DROP TABLE messages")
        c.execute("CREATE TABLE messages (id BIGSERIAL PRIMARY KEY, session_id TEXT NOT NULL,"
                  "role TEXT NOT NULL, content TEXT NOT NULL, model TEXT,"
                  "created_at TIMESTAMPTZ NOT NULL DEFAULT now())")
        c.execute("INSERT INTO messages (session_id, role, content) VALUES ('s','user','old')")
    db = Database(URL)
    db.init()
    db.init()
    assert db.load_messages("s")[0]["content"] == "old"


def test_chunking_and_retrieval():
    chunks = rag.chunk_pages([(1, "word " * 1000), (2, "zebra " * 100)])
    assert all(len(c["text"]) <= rag.CHUNK_SIZE for c in chunks)
    for c in chunks:
        c["embedding"] = [float("zebra" in c["text"]), float("zebra" not in c["text"])]
    assert all(c["page"] == 2 for c in rag.select_chunks(chunks, [1, 0], 1000, False))
    spread = rag.select_chunks(chunks, [1, 0], 3000, True)
    assert spread[0] is chunks[0] and spread[-1] is chunks[-1]
