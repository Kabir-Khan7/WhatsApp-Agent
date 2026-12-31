from contextlib import closing
import json
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

DB_PATH = Path("data") / "mis_agent.db"
TTL_SECONDS = 10 * 60  # 10 minutes

_HOURS_RE = re.compile(r"\b(hours?|hrs?|labor)\b", re.IGNORECASE)
_HOURS_SPECIFIC_RE = re.compile(r"\b(actual|worked|regular|budget|budgeted|schedul\w*|shift|overtime|ot|correction|punch)\b", re.IGNORECASE)

_SALES_RE = re.compile(r"\b(sales?|revenue|top product|highest product|best selling)\b", re.IGNORECASE)
_SALES_SPECIFIC_PERIOD_RE = re.compile(r"\b(mtd|month[\s-]*to[\s-]*date|ytd|year[\s-]*to[\s-]*date|daily|today|yesterday|annual|yearly)\b", re.IGNORECASE)
_SALES_SPECIFIC_SCOPE_RE = re.compile(r"\b(physical|phone|device|accessor\w*|coupon|fee|cafee|lease|ddmsrpg|all line|sku)\b", re.IGNORECASE)
_SALES_SPECIFIC_METRIC_RE = re.compile(r"\b(unit|units|qty|quantity|dollar|dollars|\$|net sales|profit|margin)\b", re.IGNORECASE)

_STATUS_RE = re.compile(r"\b(status|tickets?|requests?|issues?)\b", re.IGNORECASE)
_STATUS_SPECIFIC_RE = re.compile(r"\b(ssv2|complaint\w*|helpdesk|hd\s*request|overtime|time\s*correction|inventory|utility|utilities|bill)\b", re.IGNORECASE)


@dataclass
class ClarificationPrompt:
    question: str
    options: list[tuple[str, str]]  # (label shown to user, resolved natural query)

    def render(self) -> str:
        lines = [self.question]
        for idx, (label, _) in enumerate(self.options, 1):
            lines.append(f"{idx}. {label}")
        lines.append("\nReply with a number (e.g., *1*) to continue.")
        return "\n".join(lines)


def detect_ambiguity(user_text: str) -> ClarificationPrompt | None:
    """Return a numbered 1/2/3 clarification prompt when a natural query is ambiguous."""
    q = (user_text or "").strip()
    if len(q) < 4:
        return None

    # 1. Ambiguous sales / top product (missing scope, metric, or period)
    if _SALES_RE.search(q):
        has_period = bool(_SALES_SPECIFIC_PERIOD_RE.search(q))
        has_scope = bool(_SALES_SPECIFIC_SCOPE_RE.search(q))
        has_metric = bool(_SALES_SPECIFIC_METRIC_RE.search(q))
        is_top_product = bool(re.search(r"\b(top|highest|best)\b", q, re.IGNORECASE) and "product" in q.lower())

        if is_top_product and not has_scope:
            period_word = "MTD" if not has_period else ""
            return ClarificationPrompt(
                question="Which product sales scope do you want?",
                options=[
                    (
                        "Physical products only (Phones & Accessories, dollar Net Sales, MTD)",
                        "Top 5 physical products (exclude Non-Revenue, COUPON, Other Fees, and Bill Pay categories) by Net Sales dollar amount MTD",
                    ),
                    (
                        "Phones/Devices only (dollar Net Sales, MTD)",
                        "Top 5 products in Category 'Stocked - Phone - DEVICE' by Net Sales dollar amount MTD",
                    ),
                    (
                        "All line items including coupons, fees & leases (dollar Net Sales, MTD)",
                        "Top 5 products across all categories by Net Sales dollar amount MTD",
                    ),
                    (
                        "Top products by unit Quantity sold (MTD)",
                        "Top 5 physical products (exclude Non-Revenue, COUPON, Other Fees, and Bill Pay) by total Quantity MTD",
                    ),
                ],
            )

        if not has_period and not has_metric and not has_scope:
            return ClarificationPrompt(
                question="Which sales view and period would you like?",
                options=[
                    ("Month-to-Date (MTD) Net Sales in dollars ($)", "Total Net Sales in dollars MTD"),
                    ("Month-to-Date (MTD) Net Profit in dollars ($)", "Total Net Profit in dollars MTD"),
                    ("Year-to-Date (YTD) Net Sales in dollars ($)", "Total Net Sales in dollars YTD"),
                    ("Daily sales report (latest snapshot Net Sales $)", "Total Net Sales in dollars from daily sales report PDR"),
                ],
            )

    # 2. Ambiguous store hours (actual vs budget vs scheduled)
    if _HOURS_RE.search(q) and not _HOURS_SPECIFIC_RE.search(q):
        return ClarificationPrompt(
            question="Which type of store hours do you want to check?",
            options=[
                ("Actual worked hours (Regular + OT)", "Total regular and OT hours from store actual hours"),
                ("Budgeted store hours", "Total budget hours from store budget hours"),
                ("Scheduled shift hours", "Total scheduled hours from store schedule hours"),
            ],
        )

    # 3. Ambiguous status / requests (SSV2 vs complaints vs helpdesk)
    if _STATUS_RE.search(q) and not _STATUS_SPECIFIC_RE.search(q):
        return ClarificationPrompt(
            question="Which ticket/request status would you like to check?",
            options=[
                ("SSV2 support requests by status", "Count SSV2 requests by StatusName"),
                ("Customer/store complaints by status", "Count customer complaints by StatusID"),
                ("Helpdesk request profiles by status", "Count HDRequestProfile records by StatusID"),
            ],
        )

    return None


class ClarificationStore:
    """SQLite store for pending 1/2/3 clarifications (WAL + busy_timeout)."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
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
                CREATE TABLE IF NOT EXISTS supervisor_clarifications (
                    sender_id TEXT PRIMARY KEY,
                    options_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            conn.commit()

    def save(self, sender_id: str, options: list[tuple[str, str]]) -> None:
        resolved = [opt[1] for opt in options]
        with closing(self._connect()) as conn:
            conn.execute(
                """
                INSERT INTO supervisor_clarifications (sender_id, options_json, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(sender_id) DO UPDATE SET
                    options_json = excluded.options_json,
                    created_at = excluded.created_at
                """,
                (sender_id, json.dumps(resolved), time.time()),
            )
            conn.commit()

    def pop_choice(self, sender_id: str, choice_text: str) -> str | None:
        s = (choice_text or "").strip()
        if not s.isdigit():
            return None
        idx = int(s) - 1
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT options_json, created_at FROM supervisor_clarifications WHERE sender_id = ?",
                (sender_id,),
            ).fetchone()
            if not row:
                return None
            options_json, created_at = row
            if (time.time() - float(created_at)) > TTL_SECONDS:
                conn.execute("DELETE FROM supervisor_clarifications WHERE sender_id = ?", (sender_id,))
                conn.commit()
                return None
            options = json.loads(options_json)
            if 0 <= idx < len(options):
                conn.execute("DELETE FROM supervisor_clarifications WHERE sender_id = ?", (sender_id,))
                conn.commit()
                return str(options[idx])
        return None

    def clear(self, sender_id: str) -> None:
        with closing(self._connect()) as conn:
            conn.execute("DELETE FROM supervisor_clarifications WHERE sender_id = ?", (sender_id,))
            conn.commit()
