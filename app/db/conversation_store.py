from contextlib import closing
import sqlite3
import time
from pathlib import Path

DB_PATH = Path("data") / "mis_agent.db"
DEFAULT_TTL_SECONDS = 20 * 60  # 20 minutes
MAX_TURNS_PER_SENDER = 6


class ConversationStore:
    """Lightweight SQLite rolling conversation memory with per-sender TTL."""

    def __init__(self, db_path: Path = DB_PATH, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> None:
        self.db_path = db_path
        self.ttl_seconds = ttl_seconds
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    def _init_schema(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS conversation_state (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_conv_sender_time ON conversation_state (sender_id, created_at)"
            )
            conn.commit()

    def add_turn(self, sender_id: str, role: str, content: str) -> None:
        now = time.time()
        with closing(self._connect()) as conn:
            conn.execute(
                "INSERT INTO conversation_state (sender_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (sender_id, role, content.strip()[:1200], now),
            )
            conn.commit()

    def get_recent(self, sender_id: str, limit: int = MAX_TURNS_PER_SENDER) -> list[dict[str, str]]:
        cutoff = time.time() - self.ttl_seconds
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT role, content
                FROM conversation_state
                WHERE sender_id = ? AND created_at >= ?
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (sender_id, cutoff, limit),
            ).fetchall()

            # Only grab a write lock to prune when expired rows actually exist
            has_expired = conn.execute(
                "SELECT 1 FROM conversation_state WHERE sender_id = ? AND created_at < ? LIMIT 1",
                (sender_id, cutoff),
            ).fetchone()
            if has_expired:
                try:
                    conn.execute(
                        "DELETE FROM conversation_state WHERE sender_id = ? AND created_at < ?",
                        (sender_id, cutoff),
                    )
                    conn.commit()
                except sqlite3.OperationalError:
                    # Skip opportunistic prune if another writer is active
                    pass

        rows.reverse()
        return [{"role": r[0], "content": r[1]} for r in rows]

    def format_context(self, sender_id: str, limit: int = MAX_TURNS_PER_SENDER) -> str:
        turns = self.get_recent(sender_id, limit=limit)
        if not turns:
            return ""
        return "\n".join(f"{t['role'].upper()}: {t['content']}" for t in turns)

    def clear(self, sender_id: str) -> None:
        with closing(self._connect()) as conn:
            conn.execute("DELETE FROM conversation_state WHERE sender_id = ?", (sender_id,))
            conn.commit()
