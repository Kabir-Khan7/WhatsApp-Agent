import time
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pyodbc

from app.config import get_settings


@dataclass
class SqlExecutionResult:
    ok: bool
    sql: str
    columns: list[str] = field(default_factory=list)
    rows: list[dict[str, Any]] = field(default_factory=list)
    row_count: int = 0
    elapsed_ms: int = 0
    error: str | None = None


def _to_safe_value(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, bytes):
        return val.hex()
    if isinstance(val, str):
        return val.strip()
    return val


def _build_conn_str() -> str:
    cfg = get_settings()
    server = f"{cfg.mssql_server},{cfg.mssql_port}" if cfg.mssql_port else cfg.mssql_server
    parts = [
        f"DRIVER={{{cfg.mssql_driver}}}",
        f"SERVER={server}",
        f"DATABASE={cfg.mssql_database}",
        f"UID={cfg.mssql_user}",
        f"PWD={cfg.mssql_password}",
        f"Encrypt={'yes' if cfg.mssql_encrypt else 'no'}",
        f"TrustServerCertificate={'yes' if cfg.mssql_trust_server_cert else 'no'}",
    ]
    if cfg.mssql_readonly_intent:
        parts.append("ApplicationIntent=ReadOnly")
    return ";".join(parts) + ";"


def execute_readonly_sql(
    sql: str,
    *,
    max_rows: int = 200,
    timeout_seconds: int | None = None,
) -> SqlExecutionResult:
    """Execute a pre-validated SELECT query against MobilelinkDB in read-only mode."""
    cfg = get_settings()
    timeout_s = timeout_seconds or cfg.mssql_query_timeout_seconds or 8
    t0 = time.perf_counter()

    conn: pyodbc.Connection | None = None
    try:
        conn_str = _build_conn_str()
        conn = pyodbc.connect(conn_str, timeout=timeout_s, readonly=True)
        conn.timeout = timeout_s
        cursor = conn.cursor()
        cursor.execute(sql)

        col_names = [desc[0] for desc in (cursor.description or [])]
        raw_rows = cursor.fetchmany(max_rows)
        rows = [
            {col: _to_safe_value(val) for col, val in zip(col_names, r)}
            for r in raw_rows
        ]
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return SqlExecutionResult(
            ok=True,
            sql=sql,
            columns=col_names,
            rows=rows,
            row_count=len(rows),
            elapsed_ms=elapsed_ms,
        )
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return SqlExecutionResult(
            ok=False,
            sql=sql,
            elapsed_ms=elapsed_ms,
            error=str(exc),
        )
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
