from collections import Counter
from typing import Any

# Which categorical columns to break down per endpoint (add GP report columns here later)
BREAKDOWN_COLUMNS: dict[str, tuple[str, ...]] = {
    "stores_lookup": ("Region", "TimeZone", "Tier", "HitStoreStatus", "OPSGroup"),
    "employees_lookup": ("Market", "Role", "TierName", "LevelUpRole"),
}


def summarize_rows(
    endpoint_name: str,
    rows: list[dict[str, Any]],
    top_n: int = 8,
) -> dict[str, Any]:
    """Build exact deterministic counts and breakdowns for the LLM and CSV captions."""
    total = len(rows)
    if total == 0:
        return {"total_rows": 0, "breakdowns": {}}

    cols = BREAKDOWN_COLUMNS.get(endpoint_name, ())
    breakdowns: dict[str, dict[str, int]] = {}
    for col in cols:
        counter = Counter(
            str(r.get(col)).strip()
            for r in rows
            if r.get(col) is not None and str(r.get(col)).strip() not in ("", "NA", "-")
        )
        if counter:
            breakdowns[col] = dict(counter.most_common(top_n))

    return {
        "total_rows": total,
        "breakdowns": breakdowns,
    }


def format_summary_lines(summary: dict[str, Any]) -> list[str]:
    """Render concise WhatsApp-ready breakdown lines for captions or replies."""
    breakdowns = summary.get("breakdowns") or {}
    lines: list[str] = []
    for col, counts in breakdowns.items():
        if len(counts) <= 1 and next(iter(counts.values()), 0) == summary.get("total_rows"):
            continue
        top = ", ".join(f"{k}: {v}" for k, v in list(counts.items())[:5])
        lines.append(f"• {col}: {top}")
    return lines
