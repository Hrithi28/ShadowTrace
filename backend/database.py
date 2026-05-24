"""
ShadowTrace Database — SQLite via aiosqlite.
All tables created on startup if not present.
"""

import aiosqlite
import asyncio
from pathlib import Path

DB_PATH = Path(__file__).parent / "shadowtrace.db"


async def get_db():
    """Dependency: yields an aiosqlite connection."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA foreign_keys=ON")
        yield db


async def init_db():
    """Create all tables on first run."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA foreign_keys=ON")

        # ── Users ──────────────────────────────────────────────────────────
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id          TEXT PRIMARY KEY,
                username    TEXT UNIQUE NOT NULL,
                email       TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role        TEXT NOT NULL DEFAULT 'user',
                created_at  REAL NOT NULL,
                last_login  REAL
            )
        """)

        # ── Sessions ───────────────────────────────────────────────────────
        await db.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id          TEXT PRIMARY KEY,
                user_id     TEXT NOT NULL REFERENCES users(id),
                thread_id   TEXT NOT NULL,
                agent       TEXT NOT NULL DEFAULT 'analyst',
                title       TEXT,
                created_at  REAL NOT NULL,
                updated_at  REAL NOT NULL,
                message_count INTEGER DEFAULT 0,
                total_tokens  INTEGER DEFAULT 0
            )
        """)

        # ── Messages ───────────────────────────────────────────────────────
        await db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id          TEXT PRIMARY KEY,
                session_id  TEXT NOT NULL REFERENCES sessions(id),
                role        TEXT NOT NULL,
                content     TEXT NOT NULL,
                block_type  TEXT DEFAULT 'text',
                tokens      INTEGER DEFAULT 0,
                created_at  REAL NOT NULL
            )
        """)

        # ── Executions ─────────────────────────────────────────────────────
        await db.execute("""
            CREATE TABLE IF NOT EXISTS executions (
                id           TEXT PRIMARY KEY,
                session_id   TEXT NOT NULL REFERENCES sessions(id),
                user_id      TEXT NOT NULL REFERENCES users(id),
                model        TEXT NOT NULL,
                temperature  REAL NOT NULL,
                max_tokens   INTEGER NOT NULL,
                system_prompt TEXT,
                input_tokens  INTEGER DEFAULT 0,
                output_tokens INTEGER DEFAULT 0,
                latency_ms    INTEGER,
                stop_reason   TEXT,
                status        TEXT DEFAULT 'pending',
                error         TEXT,
                created_at    REAL NOT NULL,
                finished_at   REAL
            )
        """)

        # ── Audit Log ──────────────────────────────────────────────────────
        await db.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                id           TEXT PRIMARY KEY,
                user_id      TEXT REFERENCES users(id),
                session_id   TEXT REFERENCES sessions(id),
                execution_id TEXT REFERENCES executions(id),
                action       TEXT NOT NULL,
                label        TEXT NOT NULL,
                detail       TEXT,
                severity     TEXT DEFAULT 'info',
                metadata     TEXT,
                ip_address   TEXT,
                created_at   REAL NOT NULL
            )
        """)

        # ── Tool Calls ─────────────────────────────────────────────────────
        await db.execute("""
            CREATE TABLE IF NOT EXISTS tool_calls (
                id           TEXT PRIMARY KEY,
                execution_id TEXT NOT NULL REFERENCES executions(id),
                tool_name    TEXT NOT NULL,
                tool_use_id  TEXT,
                input_json   TEXT,
                result_json  TEXT,
                status       TEXT DEFAULT 'pending',
                sandbox_blocked INTEGER DEFAULT 0,
                latency_ms   INTEGER,
                created_at   REAL NOT NULL,
                finished_at  REAL
            )
        """)

        # ── Sandbox Policies ───────────────────────────────────────────────
        await db.execute("""
            CREATE TABLE IF NOT EXISTS sandbox_policies (
                id           TEXT PRIMARY KEY,
                user_id      TEXT REFERENCES users(id),
                tool_name    TEXT NOT NULL,
                allowed      INTEGER DEFAULT 1,
                max_calls    INTEGER DEFAULT 100,
                require_approval INTEGER DEFAULT 0,
                created_at   REAL NOT NULL
            )
        """)

        # ── Tokens ────────────────────────────────────────────────────────
        await db.execute("""
            CREATE TABLE IF NOT EXISTS auth_tokens (
                token       TEXT PRIMARY KEY,
                user_id     TEXT NOT NULL REFERENCES users(id),
                created_at  REAL NOT NULL,
                expires_at  REAL NOT NULL,
                revoked     INTEGER DEFAULT 0
            )
        """)

        # ── Indexes ───────────────────────────────────────────────────────
        await db.execute("CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_audit_session ON audit_log(session_id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_log(created_at)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_exec_session ON executions(session_id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_msg_session ON messages(session_id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_tokens_user ON auth_tokens(user_id)")

        await db.commit()
        print("✓ All tables created / verified")
