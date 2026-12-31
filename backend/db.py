"""PostgreSQL storage: chat messages, documents, chunks and usage."""
import time

import psycopg
from psycopg.types.json import Jsonb

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS messages (
        id BIGSERIAL PRIMARY KEY,
        session_id TEXT NOT NULL,
        role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
        content TEXT NOT NULL,
        model TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now())""",
    # These ALTERs upgrade the table created by the old version of the app.
    "ALTER TABLE messages ADD COLUMN IF NOT EXISTS document_id TEXT",
    "ALTER TABLE messages ADD COLUMN IF NOT EXISTS private BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE messages ADD COLUMN IF NOT EXISTS provider TEXT",
    "ALTER TABLE messages ADD COLUMN IF NOT EXISTS sources JSONB",
    "CREATE INDEX IF NOT EXISTS idx_messages_session ON messages (session_id, created_at)",
    """CREATE TABLE IF NOT EXISTS documents (
        id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL,
        filename TEXT NOT NULL,
        mode TEXT NOT NULL CHECK (mode IN ('cloud', 'local')),
        page_count INT NOT NULL,
        chunk_count INT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now())""",
    """CREATE TABLE IF NOT EXISTS chunks (
        id BIGSERIAL PRIMARY KEY,
        document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
        page INT NOT NULL,
        content TEXT NOT NULL,
        embedding REAL[] NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks (document_id, id)",
    # Separate from messages, so "Clear chat" cannot reset the daily limit.
    """CREATE TABLE IF NOT EXISTS usage_log (
        id BIGSERIAL PRIMARY KEY,
        session_id TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now())""",
]


class Database:
    def __init__(self, url: str):
        if not url:
            raise RuntimeError("DATABASE_URL is missing. Check your .env file.")
        self.url = url

    def _conn(self):
        # "with" commits on success and rolls back on error.
        # A busy laptop (local model running) or a sleeping cloud database can be
        # slow to accept a connection, so wait longer and try again.
        for attempt in range(3):
            try:
                return psycopg.connect(self.url, connect_timeout=20)
            except psycopg.OperationalError:
                if attempt == 2:
                    raise
                time.sleep(1 + attempt)

    def init(self):
        with self._conn() as c:
            # Lock so two processes starting together do not collide.
            c.execute("SELECT pg_advisory_xact_lock(727001)")
            for statement in SCHEMA:
                c.execute(statement)

    # ---------- messages ----------
    def save_exchange(self, session_id, document_id, question, answer,
                      model, provider, private, sources):
        sql = """INSERT INTO messages
                 (session_id, document_id, role, content, model, provider, private, sources)
                 VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"""
        with self._conn() as c:
            c.execute(sql, (session_id, document_id, "user", question,
                            None, None, private, None))
            c.execute(sql, (session_id, document_id, "assistant", answer,
                            model, provider, private, Jsonb(sources)))

    def load_messages(self, session_id, document_id=None, include_private=True):
        # IS NOT DISTINCT FROM also matches NULL (= general chat).
        query = """SELECT role, content, model, provider, sources, created_at FROM messages
                   WHERE session_id = %s AND document_id IS NOT DISTINCT FROM %s"""
        if not include_private:
            query += " AND NOT private"
        with self._conn() as c:
            rows = c.execute(query + " ORDER BY id", (session_id, document_id)).fetchall()
        keys = ("role", "content", "model", "provider", "sources", "time")
        return [dict(zip(keys, (*row[:-1], row[-1].isoformat()))) for row in rows]

    def clear_messages(self, session_id, document_id=None):
        with self._conn() as c:
            c.execute(
                "DELETE FROM messages WHERE session_id = %s "
                "AND document_id IS NOT DISTINCT FROM %s",
                (session_id, document_id),
            )

    # ---------- documents ----------
    def add_document(self, doc_id, session_id, filename, mode, page_count, chunks, vectors):
        with self._conn() as c:
            c.execute(
                "INSERT INTO documents (id, session_id, filename, mode, page_count, chunk_count) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (doc_id, session_id, filename, mode, page_count, len(chunks)),
            )
            with c.cursor() as cur:
                cur.executemany(
                    "INSERT INTO chunks (document_id, page, content, embedding) "
                    "VALUES (%s, %s, %s, %s)",
                    [(doc_id, ch["page"], ch["text"], vec) for ch, vec in zip(chunks, vectors)],
                )

    def list_documents(self, session_id):
        with self._conn() as c:
            rows = c.execute(
                "SELECT id, filename, mode, page_count, chunk_count FROM documents "
                "WHERE session_id = %s ORDER BY created_at",
                (session_id,),
            ).fetchall()
        keys = ("id", "filename", "mode", "page_count", "chunk_count")
        return [dict(zip(keys, row)) for row in rows]

    def get_document(self, session_id, doc_id):
        # session_id check: one user can never open another user's document.
        return next((d for d in self.list_documents(session_id) if d["id"] == doc_id), None)

    def load_chunks(self, doc_id):
        with self._conn() as c:
            rows = c.execute(
                "SELECT page, content, embedding FROM chunks WHERE document_id = %s ORDER BY id",
                (doc_id,),
            ).fetchall()
        return [{"page": p, "text": t, "embedding": e} for p, t, e in rows]

    def delete_document(self, session_id, doc_id):
        with self._conn() as c:
            c.execute("DELETE FROM messages WHERE session_id = %s AND document_id = %s",
                      (session_id, doc_id))
            c.execute("DELETE FROM documents WHERE session_id = %s AND id = %s",
                      (session_id, doc_id))

    # ---------- usage limits ----------
    def reserve_usage(self, session_id, session_limit, global_limit):
        """Count and insert in one locked transaction. Returns an id, or None if over limit."""
        with self._conn() as c:
            c.execute("SELECT pg_advisory_xact_lock(727002)")
            mine, total = c.execute(
                "SELECT count(*) FILTER (WHERE session_id = %s), count(*) FROM usage_log "
                "WHERE created_at > now() - interval '24 hours'",
                (session_id,),
            ).fetchone()
            if mine >= session_limit or total >= global_limit:
                return None
            return c.execute(
                "INSERT INTO usage_log (session_id) VALUES (%s) RETURNING id", (session_id,)
            ).fetchone()[0]

    def refund_usage(self, usage_id):
        with self._conn() as c:
            c.execute("DELETE FROM usage_log WHERE id = %s", (usage_id,))

    def used_today(self, session_id):
        with self._conn() as c:
            return c.execute(
                "SELECT count(*) FROM usage_log WHERE session_id = %s "
                "AND created_at > now() - interval '24 hours'",
                (session_id,),
            ).fetchone()[0]
