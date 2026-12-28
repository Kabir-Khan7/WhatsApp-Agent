import logging
from dataclasses import dataclass
from datetime import date
from typing import Any
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from app.agent.tools import ToolExecutionTrace, build_mis_tools
from app.config import get_settings
from app.formatting.evidence import format_mis_result
from app.mis.client import MisApiClient

logger = logging.getLogger("app.agent.controller")


@dataclass
class ControllerResult:
    mode: str                 # "inline" | "evidence" | "clarify" | "escalate" | "denied" | "error" | "empty"
    text: str
    trace: ToolExecutionTrace
    filename: str | None = None
    csv_base64: str | None = None
    mimetype: str = "text/csv"


def _escalation_text(user_text: str, reason: str) -> str:
    cfg = get_settings()
    target = (
        f"@{cfg.human_escalation_phone_e164}"
        if cfg.human_escalation_phone_e164
        else "MIS Support team"
    )
    return (
        f"I couldn't map that request to an automated report ({reason}).\n"
        f"Tagging {target} to assist with:\n\"{user_text}\""
    )


class LangChainController:
    """Orchestrates MIS queries via LangChain tool calling over frozen bedrock services."""

    def __init__(self, max_steps: int = 3) -> None:
        self.max_steps = max_steps
        self.mis = MisApiClient()

    def _build_llm(self) -> ChatGoogleGenerativeAI:
        cfg = get_settings()
        return ChatGoogleGenerativeAI(
            model=cfg.gemini_model,
            google_api_key=cfg.gemini_api_key,
            temperature=0.0,
        )

    async def run(self, *, sender_id: str, user_text: str) -> ControllerResult:
        cfg = get_settings()
        trace = ToolExecutionTrace()

        if not cfg.gemini_api_key or "change-me" in cfg.gemini_api_key:
            return ControllerResult(
                mode="escalate",
                text=_escalation_text(user_text, "gemini_api_key_not_configured"),
                trace=trace,
            )

        tools = build_mis_tools(sender_id=sender_id, mis_client=self.mis, trace=trace)
        tool_map = {t.name: t for t in tools}
        llm_with_tools = self._build_llm().bind_tools(tools)

        today_str = date.today().isoformat()
        messages: list[Any] = [
            SystemMessage(
                content=(
                    f"You are the MIS Support Agent control layer (today is {today_str}).\n"
                    "Rules:\n"
                    "1. Use the provided read-only tools to answer every supported MIS question "
                    "(you may call multiple tools if the user asks a compound question).\n"
                    "2. NEVER invent or guess missing required parameter values — if a parameter "
                    "is missing, STILL call the tool leaving that parameter omitted so our system "
                    "can ask the user with numbered options.\n"
                    "3. Only answer directly from tool outputs; never make up numbers.\n"
                    "4. For WhatsApp replies, be concise, clear, and structured in plain English.\n"
                    "5. If the request is off-topic, greeting-only, or unsupported by any tool, "
                    "do NOT call a tool."
                )
            ),
            HumanMessage(content=user_text),
        ]

        ai_msg = None
        for _ in range(self.max_steps):
            ai_msg = await llm_with_tools.ainvoke(messages)
            messages.append(ai_msg)

            tool_calls = getattr(ai_msg, "tool_calls", None) or []
            if not tool_calls:
                break

            for tc in tool_calls:
                tool_name = tc.get("name", "")
                tool_args = tc.get("args", {}) or {}
                tool_id = tc.get("id", "")
                tool = tool_map.get(tool_name)
                if not tool:
                    messages.append(
                        ToolMessage(content=f"Unknown tool: {tool_name}", tool_call_id=tool_id)
                    )
                    continue
                output_str = await tool.ainvoke(tool_args)
                messages.append(ToolMessage(content=str(output_str), tool_call_id=tool_id))

            # Deterministic short-circuits (never let LLM override RBAC or clarifications)
            if trace.denied_reason:
                return ControllerResult(
                    mode="denied",
                    text=(
                        f"You don't have permission for that report (`{trace.denied_reason}`). "
                        "Please contact the MIS Support admin if you need access."
                    ),
                    trace=trace,
                )
            if trace.missing_clarification:
                ep, missing_param, _partial, options = trace.missing_clarification
                if options:
                    lines = [
                        f"Which *{missing_param}* do you need for *{ep.name}*? "
                        "Reply with a number:"
                    ]
                    for i, opt in enumerate(options, start=1):
                        lines.append(f"{i}. {opt}")
                    return ControllerResult(mode="clarify", text="\n".join(lines), trace=trace)
                return ControllerResult(
                    mode="clarify",
                    text=f"Please provide *{missing_param}* for *{ep.name}*.",
                    trace=trace,
                )

        # No tool called -> escalate unsupported/off-topic query
        if not trace.calls:
            return ControllerResult(
                mode="escalate",
                text=_escalation_text(user_text, "unsupported_query"),
                trace=trace,
            )

        # Format output deterministically when a single dataset needs CSV evidence
        for ep, params, api_res in trace.results:
            formatted = format_mis_result(api_res, params, inline_max_rows=cfg.inline_max_rows)
            if formatted.mode == "evidence":
                return ControllerResult(
                    mode="evidence",
                    text=formatted.summary_text,
                    trace=trace,
                    filename=formatted.filename,
                    csv_base64=formatted.csv_base64,
                    mimetype=formatted.mimetype,
                )

        # Otherwise use LangChain's synthesized answer (handles multi-tool compound queries!)
        final_text = str(ai_msg.content if ai_msg else "").strip()
        if isinstance(ai_msg.content, list):
            final_text = "\n".join(
                part.get("text", "") for part in ai_msg.content if isinstance(part, dict)
            ).strip()

        if not final_text and trace.results:
            ep, params, api_res = trace.results[0]
            formatted = format_mis_result(api_res, params, inline_max_rows=cfg.inline_max_rows)
            return ControllerResult(mode=formatted.mode, text=formatted.summary_text, trace=trace)

        return ControllerResult(mode="inline", text=final_text, trace=trace)
