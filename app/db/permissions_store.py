from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
from pathlib import Path

DB_PATH = Path("data") / "mis_agent.db"
SQL_ROLES = {"viewer", "lead", "admin"}
DEFAULT_ROLE = "viewer"


class PermissionsStore:
    """SQLite-backed reader/writer over the existing sender_permissions table."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    def get_role(self, sender_id: str) -> str:
        """Return effective SQL/Qdrant role (viewer | lead | admin). Fail-closed to viewer."""
        if not sender_id:
            return DEFAULT_ROLE
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT role FROM sender_permissions WHERE sender_id = ? AND is_active = 1",
                (sender_id.strip(),),
            ).fetchone()
        if not row or not row[0]:
            return DEFAULT_ROLE
        role = str(row[0]).strip().lower()
        return role if role in SQL_ROLES else DEFAULT_ROLE

    def set_role(
        self,
        sender_id: str,
        role: str,
        display_name: str = "",
        phone_e164: str = "",
        allowed_scopes: list[str] | None = None,
        is_active: bool = True,
    ) -> None:
        clean_role = role.strip().lower()
        if clean_role not in SQL_ROLES:
            raise ValueError(f"Invalid role {role!r}; expected one of {sorted(SQL_ROLES)}")
        scopes_json = json.dumps(allowed_scopes if allowed_scopes is not None else (["*"] if clean_role == "admin" else ["sales:read"]))
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")
        with closing(self._connect()) as conn:
            conn.execute(
                """
                INSERT INTO sender_permissions
                    (sender_id, display_name, phone_e164, role, allowed_scopes_json, is_active, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(sender_id) DO UPDATE SET
                    role = excluded.role,
                    display_name = COALESCE(NULLIF(excluded.display_name, ''), sender_permissions.display_name),
                    phone_e164 = COALESCE(NULLIF(excluded.phone_e164, ''), sender_permissions.phone_e164),
                    allowed_scopes_json = excluded.allowed_scopes_json,
                    is_active = excluded.is_active,
                    updated_at = excluded.updated_at
                """,
                (
                    sender_id.strip(),
                    display_name.strip(),
                    phone_e164.strip(),
                    clean_role,
                    scopes_json,
                    1 if is_active else 0,
                    now_str,
                ),
            )
            conn.commit()

    def remove(self, sender_id: str) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                "DELETE FROM sender_permissions WHERE sender_id = ?",
                (sender_id.strip(),),
            )
            conn.commit()

    def list_all(self) -> list[dict[str, str]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT sender_id, role, display_name, is_active FROM sender_permissions ORDER BY role, sender_id"
            ).fetchall()
        return [
            {
                "sender_id": r[0],
                "role": r[1],
                "display_name": r[2],
                "is_active": "1" if r[3] else "0",
            }
            for r in rows
        ]
