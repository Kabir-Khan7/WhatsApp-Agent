import time
from datetime import datetime
from typing import Iterable

from app.sql.executor import execute_readonly_sql

_CACHE_TTL_SECONDS = 600  # 10 minutes
_cache: dict[str, tuple[float, str | None]] = {}

# Tables without a LastUpdatedOn column (skip silently)
_SKIP_TABLES = {"dbo.productpricing", "dbo.vw_ssv2_statuses", "dbo.vw_userprofile", "dbo.vw_ssv2_stores"}


def _fetch_max_date(table_name: str) -> str | None:
    clean = table_name.strip()
    if not clean.lower().startswith("dbo."):
        clean = f"dbo.{clean}"
    if clean.lower() in _SKIP_TABLES:
        return None

    sql = f"SELECT MAX(LastUpdatedOn) AS max_dt FROM {clean}"
    res = execute_readonly_sql(sql, max_rows=1)
    if not res.ok or not res.rows:
        return None
    val = res.rows[0].get("max_dt")
    if not val:
        return None
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d")
    return str(val)[:10]


def get_freshness_label(tables: Iterable[str]) -> str | None:
    """Return a concise 'As of: YYYY-MM-DD' label (or None if unavailable)."""
    now = time.time()
    dates: list[str] = []

    for tbl in tables:
        key = tbl.strip().lower()
        cached = _cache.get(key)
        if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
            dt_str = cached[1]
        else:
            dt_str = _fetch_max_date(tbl)
            _cache[key] = (now, dt_str)
        if dt_str:
            dates.append(dt_str)

    if not dates:
        return None
    # Show the oldest date when multiple tables are joined so freshness isn't overstated
    return f"_As of: {min(dates)}_"
