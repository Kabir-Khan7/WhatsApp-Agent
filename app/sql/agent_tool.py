import re
from dataclasses import dataclass, field
from typing import Any, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.llm_factory import build_chat_model
from app.agent.schema_retriever import SchemaRetriever, format_schema_context
from app.formatting.analyzer import summarize_rows
from app.sql.executor import execute_readonly_sql
from app.sql.validator import SqlValidator

_CODE_FENCE_RE = re.compile(r"```(?:sql|tsql)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)

# Prefix-first static rules so Gemini 2.5 implicit caching stays hot across requests
_STATIC_SQL_SYSTEM_PROMPT = """You are an expert Microsoft SQL Server (T-SQL) analyst for MobilelinkDB.
Generate ONE safe, read-only T-SQL SELECT query that answers the user's question using ONLY the approved schema provided.

STRICT RULES:
1. Output ONLY the raw T-SQL query. No explanations, no markdown prose, no comments.
2. Output a single SELECT (or WITH ... SELECT) statement. Never use INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, EXEC, MERGE, or SELECT INTO.
3. Use ONLY tables and views listed in the provided schema. Always schema-qualify as dbo.<Name>.
4. Bracket-quote any column name containing spaces, hyphens, or # (e.g., [Invoice #], [Total Rebate], [Product SKU], [RQ4 Full Name]).
5. Some numeric-looking columns (such as [Total Rebate], [Total Cost], [AR Cost]) may be stored as text/varchar. Use TRY_CAST([Col] AS DECIMAL(18,2)) before SUM(), AVG(), or numeric comparisons.
6. Apply active filters (IsActive = 1 AND IsDeleted = 0) when those columns exist in the table.
7. Prefer concise aggregations (COUNT, GROUP BY, SUM) for summary/count questions, or SELECT TOP 50 for row listings.
8. Never guess column names not present in the provided schema.
9. If the provided schema does NOT contain a table or column that directly represents the user's requested metric (for example, do NOT substitute vendor rebates in VRR for employee commissions), DO NOT guess or substitute an unrelated table. Output ONLY: CANNOT_ANSWER: <short reason>
10. If the user input includes a QUOTED MESSAGE: or RECENT CONVERSATION: block, resolve short follow-up questions (such as "in dollar amount?", "by region?", "top 5?", or "for that product") using the table, SKU, product name, region, or entity mentioned in that context—do NOT reject them as incomplete or vague. If the referenced table truly lacks the requested column (for example, sales revenue vs. cost), state the specific table and missing column in CANNOT_ANSWER:.
"""


@dataclass
class SqlQueryOutcome:
    ok: bool
    question: str
    sql: str = ""
    tables_used: list[str] = field(default_factory=list)
    rows: list[dict[str, Any]] = field(default_factory=list)
    row_count: int = 0
    summary: dict[str, Any] = field(default_factory=dict)
    elapsed_ms: int = 0
    retries_used: int = 0
    error: str | None = None


def _extract_sql(raw_content: Any) -> str:
    if isinstance(raw_content, list):
        text = "\n".join(
            part.get("text", "") for part in raw_content if isinstance(part, dict)
        )
    else:
        text = str(raw_content or "")
    text = text.strip()
    m = _CODE_FENCE_RE.search(text)
    if m:
        text = m.group(1).strip()
    # Strip trailing semicolons to avoid accidental multi-statement edge cases
    return text.rstrip(";").strip()


class GuardedSqlPipeline:
    """Hybrid Qdrant -> LLM T-SQL -> sqlglot AST -> Read-Only pyodbc -> Analyzer."""

    def __init__(self, max_rows: int = 200, max_retries: int = 1) -> None:
        self.retriever = SchemaRetriever()
        self.validator = SqlValidator()
        self.max_rows = max_rows
        self.max_retries = max_retries

    async def ask(
        self,
        question: str,
        *,
        user_role: str = "viewer",
        domains: Sequence[str] | None = None,
    ) -> SqlQueryOutcome:
        hits = self.retriever.retrieve(
            question, user_role=user_role, domains=domains, limit=5
        )
        if not hits:
            return SqlQueryOutcome(
                ok=False,
                question=question,
                error="No approved tables or views matched this request for your role.",
            )

        schema_context = format_schema_context(hits)
        llm = build_chat_model()

        last_sql = ""
        last_error = ""
        retries_used = 0

        for attempt in range(self.max_retries + 1):
            if attempt == 0:
                user_prompt = (
                    f"APPROVED SCHEMA:\n{schema_context}\n\n"
                    f"USER QUESTION:\n{question}"
                )
            else:
                retries_used = attempt
                user_prompt = (
                    f"APPROVED SCHEMA:\n{schema_context}\n\n"
                    f"USER QUESTION:\n{question}\n\n"
                    f"YOUR PREVIOUS SQL FAILED:\n{last_sql}\n\n"
                    f"EXACT ERROR:\n{last_error}\n\n"
                    "Fix the query using ONLY columns and tables from the approved schema."
                )

            ai_msg = await llm.ainvoke(
                [
                    SystemMessage(content=_STATIC_SQL_SYSTEM_PROMPT),
                    HumanMessage(content=user_prompt),
                ]
            )
            candidate_sql = _extract_sql(getattr(ai_msg, "content", ""))
            if candidate_sql.upper().startswith("CANNOT_ANSWER"):
                reason = (
                    candidate_sql.split(":", 1)[1].strip()
                    if ":" in candidate_sql
                    else candidate_sql
                )
                return SqlQueryOutcome(
                    ok=False,
                    question=question,
                    retries_used=retries_used,
                    error=reason,
                )
            last_sql = candidate_sql

            val = self.validator.validate(
                candidate_sql, user_role=user_role, max_rows=self.max_rows
            )
            if not val.ok or not val.safe_sql:
                last_error = val.error or "SQL validation failed."
                continue

            exec_res = execute_readonly_sql(val.safe_sql, max_rows=self.max_rows)
            if not exec_res.ok:
                last_error = exec_res.error or "SQL execution failed."
                continue

            summary = summarize_rows("ad_hoc_sql", exec_res.rows) if exec_res.rows else {}
            return SqlQueryOutcome(
                ok=True,
                question=question,
                sql=val.safe_sql,
                tables_used=val.tables_used or [],
                rows=exec_res.rows,
                row_count=exec_res.row_count,
                summary=summary,
                elapsed_ms=exec_res.elapsed_ms,
                retries_used=retries_used,
            )

        return SqlQueryOutcome(
            ok=False,
            question=question,
            sql=last_sql,
            retries_used=retries_used,
            error=last_error,
        )
