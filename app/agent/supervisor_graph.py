import re
from decimal import Decimal
from typing import Any, Literal, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from app.agent.clarifier import ClarificationStore, detect_ambiguity
from app.agent.llm_factory import build_chat_model
from app.agent.router import route_query
from app.agent.sop_retriever import SopRetriever
from app.db.conversation_store import ConversationStore
from app.db.permissions_store import PermissionsStore
from app.sql.agent_tool import GuardedSqlPipeline
from app.sql.freshness import get_freshness_label

_CREDENTIAL_RE = re.compile(
    r"\b(password|passwd|pwd|api[_\s-]?key|secret|token|credential|login\s+details|emaint)\b",
    re.IGNORECASE,
)
_LINK_PROTECT_RE = re.compile(r"(?<!`)\b(dbo\.[A-Za-z0-9_]+|[A-Za-z0-9_]+\.md)\b(?!`)")


def _extract_text(raw_content: Any) -> str:
    if isinstance(raw_content, list):
        return "\n".join(
            str(part.get("text", ""))
            for part in raw_content
            if isinstance(part, dict) and part.get("type", "text") == "text"
        ).strip()
    return str(raw_content or "").strip()


def _protect_whatsapp_links(text: str) -> str:
    return _LINK_PROTECT_RE.sub(r"`\1`", text or "")


def _fmt_val(v: Any) -> str:
    if isinstance(v, (float, Decimal)):
        return f"{v:,.2f}"
    if isinstance(v, int) and not isinstance(v, bool) and abs(v) >= 1000:
        return f"{v:,}"
    return str(v)


def _format_sql_error(error: str) -> str:
    err = (error or "Unable to run that database query.").strip()
    low = err.lower()
    if any(k in low for k in ("permission", "denied", "role", "restricted", "commission", "lead", "admin")):
        return _protect_whatsapp_links(
            f"I can't show that right now: {err}\n"
            "This report requires lead/admin access—please contact the MIS Support team if you need it."
        )
    if any(k in low for k in ("too vague", "incomplete", "without specifying", "lacks context")):
        return _protect_whatsapp_links(
            f"I need a bit more detail to run that query: {err}\n"
            "Try naming the metric, period (MTD/YTD/daily), or quoting the previous message."
        )
    return _protect_whatsapp_links(
        f"I couldn't answer that from the approved database columns yet: {err}\n"
        "You can ask for a different metric or tag the MIS Support team for a custom report."
    )


def _format_inline_rows(tables: list[str], rows: list[dict[str, Any]], elapsed_ms: int) -> str:
    if not rows:
        return "No matching rows found in *MobilelinkDB* for that query."
    tbl_label = ", ".join(f"`{t}`" for t in tables) if tables else "`MobilelinkDB`"
    header = f"*MobilelinkDB* ({tbl_label}) - *{len(rows)}* row(s) ({elapsed_ms}ms)"
    lines = [header]
    for row in rows[:10]:
        parts = [f"{k}: {_fmt_val(v)}" for k, v in row.items() if v is not None]
        lines.append("• " + " | ".join(parts))
    if len(rows) > 10:
        lines.append(f"_(Showing first 10 of {len(rows)} rows — reply 'send that as CSV' for the full list.)_")
    freshness = get_freshness_label(tables)
    if freshness:
        lines.append(freshness)
    return "\n".join(lines)


class SupervisorState(TypedDict, total=False):
    sender_id: str
    user_role: str
    user_text: str
    quoted_text: str
    combined_context: str
    domains: list[str]
    route_reason: str
    worker_name: str
    mode: str
    text: str
    tables_used: list[str]
    rows: list[dict[str, Any]]
    elapsed_ms: int


class MisSupervisorGraph:
    """Flat 2-level LangGraph supervisor with smart 1/2/3 clarification & freshness stamps."""

    def __init__(self) -> None:
        self.perms = PermissionsStore()
        self.conv_store = ConversationStore()
        self.clarifier = ClarificationStore()
        self.sql_pipeline = GuardedSqlPipeline(max_rows=200, max_retries=1)
        self.sop_retriever = SopRetriever()
        self.graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(SupervisorState)
        builder.add_node("supervisor", self._supervisor_node)
        builder.add_node("sql_worker", self._sql_worker)
        builder.add_node("sop_worker", self._sop_worker)
        builder.add_node("chat_worker", self._chat_worker)

        builder.set_entry_point("supervisor")
        builder.add_conditional_edges(
            "supervisor",
            self._pick_worker,
            {
                "sql_worker": "sql_worker",
                "sop_worker": "sop_worker",
                "chat_worker": "chat_worker",
            },
        )
        builder.add_edge("sql_worker", END)
        builder.add_edge("sop_worker", END)
        builder.add_edge("chat_worker", END)
        return builder.compile()

    async def _supervisor_node(self, state: SupervisorState) -> dict[str, Any]:
        sender_id = state.get("sender_id", "")
        raw_text = (state.get("user_text") or "").strip()
        quoted_text = (state.get("quoted_text") or "").strip()
        user_role = self.perms.get_role(sender_id)

        # 1. Hard security gate before anything else
        if _CREDENTIAL_RE.search(raw_text):
            return {
                "user_role": user_role,
                "user_text": raw_text,
                "domains": ["chat"],
                "route_reason": "credential_refusal",
                "mode": "chat",
                "text": (
                    "I cannot retrieve, verify, or share passwords, API keys, tokens, or login credentials. "
                    "Please contact the MIS Support team directly for account access."
                ),
            }

        # 2. Fast deterministic resolution when user replies "1", "2", "3", "4"
        resolved = self.clarifier.pop_choice(sender_id, raw_text)
        if resolved:
            return {
                "user_role": user_role,
                "user_text": resolved,
                "combined_context": "",
                "domains": ["sql"],
                "route_reason": "clarification_resolved",
            }

        # 3. Check if natural-language query is ambiguous on table / metric / period / category
        if not quoted_text:
            prompt = detect_ambiguity(raw_text)
            if prompt:
                self.clarifier.save(sender_id, prompt.options)
                return {
                    "user_role": user_role,
                    "user_text": raw_text,
                    "domains": ["chat"],
                    "route_reason": "clarify",
                    "mode": "clarify",
                    "text": prompt.render(),
                }

        history_ctx = self.conv_store.format_context(sender_id)
        parts: list[str] = []
        if history_ctx:
            parts.append(f"RECENT CONVERSATION:\n{history_ctx}")
        if quoted_text:
            parts.append(f"QUOTED MESSAGE:\n{quoted_text[:600]}")
        combined_context = "\n\n".join(parts)

        decision = await route_query(raw_text, context_hint=combined_context)
        return {
            "user_role": user_role,
            "user_text": raw_text,
            "combined_context": combined_context,
            "domains": list(decision.domains or ["chat"]),
            "route_reason": decision.reason,
        }

    def _pick_worker(self, state: SupervisorState) -> Literal["sql_worker", "sop_worker", "chat_worker"]:
        if state.get("route_reason") in ("credential_refusal", "clarify"):
            return "chat_worker"
        domains = set(state.get("domains") or [])
        if "sql" in domains:
            return "sql_worker"
        if "sops" in domains:
            return "sop_worker"
        return "chat_worker"

    async def _sql_worker(self, state: SupervisorState) -> dict[str, Any]:
        user_text = state.get("user_text", "")
        combined_context = state.get("combined_context", "")
        user_role = state.get("user_role", "viewer")

        sql_question = f"{user_text}\n\n({combined_context})" if combined_context else user_text
        out = await self.sql_pipeline.ask(sql_question, user_role=user_role)

        if not out.ok:
            return {
                "worker_name": "sql_worker",
                "mode": "chat",
                "text": _format_sql_error(out.error or ""),
                "tables_used": [],
                "rows": [],
                "elapsed_ms": out.elapsed_ms,
            }

        return {
            "worker_name": "sql_worker",
            "mode": "inline",
            "text": _format_inline_rows(out.tables_used, out.rows, out.elapsed_ms),
            "tables_used": out.tables_used,
            "rows": out.rows,
            "elapsed_ms": out.elapsed_ms,
        }

    async def _sop_worker(self, state: SupervisorState) -> dict[str, Any]:
        user_text = state.get("user_text", "")
        hits = self.sop_retriever.search(user_text, limit=3)
        if not hits:
            return {
                "worker_name": "sop_worker",
                "mode": "chat",
                "text": "I couldn't find a matching department SOP for that question. Please tag the MIS Support team.",
            }
        context = "\n\n".join(
            f"[Source: {h.get('source', h.get('filename', 'sop.md'))}]\n{h.get('text', h.get('content', ''))}"
            for h in hits
        )
        llm = build_chat_model()
        ai_msg = await llm.ainvoke(
            [
                SystemMessage(
                    content=(
                        "You are the MIS Support SOP assistant. Answer concisely in 1-3 sentences "
                        "using ONLY the SOP excerpts provided and cite the source filename."
                    )
                ),
                HumanMessage(content=f"SOP EXCERPTS:\n{context}\n\nQUESTION: {user_text}"),
            ]
        )
        reply = _protect_whatsapp_links(_extract_text(getattr(ai_msg, "content", "")))
        return {
            "worker_name": "sop_worker",
            "mode": "chat",
            "text": reply,
        }

    async def _chat_worker(self, state: SupervisorState) -> dict[str, Any]:
        if state.get("route_reason") in ("credential_refusal", "clarify"):
            return {"worker_name": "chat_worker"}
        user_text = state.get("user_text", "")
        llm = build_chat_model()
        ai_msg = await llm.ainvoke(
            [
                SystemMessage(
                    content=(
                        "You are the MIS Support WhatsApp assistant. Reply concisely and helpfully "
                        "for greetings or general chat. Never invent data or share credentials."
                    )
                ),
                HumanMessage(content=user_text),
            ]
        )
        return {
            "worker_name": "chat_worker",
            "mode": "chat",
            "text": _protect_whatsapp_links(_extract_text(getattr(ai_msg, "content", ""))),
        }

    async def run(
        self,
        *,
        sender_id: str,
        user_text: str,
        quoted_text: str = "",
    ) -> SupervisorState:
        result = await self.graph.ainvoke(
            {
                "sender_id": sender_id,
                "user_text": user_text,
                "quoted_text": quoted_text,
            }
        )
        self.conv_store.add_turn(sender_id, "user", user_text)
        if result.get("text"):
            self.conv_store.add_turn(sender_id, "assistant", result["text"])
        return result
