import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from sqlalchemy import and_, select
from app.agent.controller import LangChainController
from app.config import get_settings
from app.core.rbac import check_permission
from app.db.models import PendingClarification
from app.db.repository import write_audit_log
from app.db.session import AsyncSessionLocal
from app.formatting.evidence import format_mis_result
from app.mis.client import MisApiClient
from app.mis.endpoints import get_endpoint

logger = logging.getLogger("app.core.pipeline")

CLARIFICATION_TTL_MINUTES = 5


@dataclass
class PipelineOutput:
    mode: str                 # "inline" | "evidence" | "clarify" | "escalate" | "denied" | "error" | "empty"
    text: str
    filename: str | None = None
    csv_base64: str | None = None
    mimetype: str = "text/csv"


async def _find_active_clarification(
    group_id: str,
    sender_id: str,
) -> PendingClarification | None:
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        stmt = (
            select(PendingClarification)
            .where(
                and_(
                    PendingClarification.group_id == group_id,
                    PendingClarification.sender_id == sender_id,
                    PendingClarification.resolved.is_(False),
                )
            )
            .order_by(PendingClarification.id.desc())
            .limit(1)
        )
        row = (await db.execute(stmt)).scalar_one_or_none()
        if not row:
            return None
        expires = row.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires < now:
            row.resolved = True
            await db.commit()
            return None
        return row


async def _resolve_clarification(pending_id: int) -> None:
    async with AsyncSessionLocal() as db:
        row = await db.get(PendingClarification, pending_id)
        if row:
            row.resolved = True
            await db.commit()


async def _save_clarification(
    group_id: str,
    sender_id: str,
    intent: str,
    missing_param: str,
    partial_params: dict[str, Any],
    options: list[str],
) -> None:
    expires = datetime.now(timezone.utc) + timedelta(minutes=CLARIFICATION_TTL_MINUTES)
    async with AsyncSessionLocal() as db:
        db.add(
            PendingClarification(
                group_id=group_id,
                sender_id=sender_id,
                intent=intent,
                missing_param=missing_param,
                partial_params_json=json.dumps(partial_params),
                options_json=json.dumps(options),
                resolved=False,
                expires_at=expires,
            )
        )
        await db.commit()


class QueryPipeline:
    """Thin bridge connecting frozen bedrock (DB/RBAC/Audit) to LangChainController."""

    def __init__(self) -> None:
        self.controller = LangChainController()
        self.mis = MisApiClient()

    async def process(
        self,
        *,
        message_id: str,
        group_id: str,
        sender_id: str,
        raw_text: str,
        clean_text: str,
    ) -> PipelineOutput:
        started = time.perf_counter()
        cfg = get_settings()

        intent = ""
        params: dict[str, Any] = {}
        perm_decision = ""
        endpoint_path = ""
        http_status: int | None = None
        row_count: int | None = None
        error_detail = ""
        output = PipelineOutput(mode="error", text="Unexpected error while processing your request.")

        try:
            # 1. Fast deterministic path when user replies with a number (e.g., "1", "3")
            stripped = clean_text.strip()
            if stripped.isdigit():
                pending = await _find_active_clarification(group_id, sender_id)
                if pending:
                    options: list[str] = json.loads(pending.options_json or "[]")
                    choice_idx = int(stripped) - 1
                    if 0 <= choice_idx < len(options):
                        await _resolve_clarification(pending.id)
                        endpoint = get_endpoint(pending.intent)
                        if endpoint:
                            intent = endpoint.name
                            endpoint_path = endpoint.path
                            params = json.loads(pending.partial_params_json or "{}")
                            params[pending.missing_param] = options[choice_idx]

                            async with AsyncSessionLocal() as db:
                                allowed, perm_decision = await check_permission(
                                    db, sender_id, endpoint.required_scope
                                )
                            if not allowed:
                                error_detail = perm_decision
                                output = PipelineOutput(
                                    mode="denied",
                                    text=f"You don't have permission to access *{endpoint.name}*.",
                                )
                                return output

                            api_res = await self.mis.fetch(endpoint, params)
                            http_status = api_res.status_code
                            row_count = len(api_res.rows)
                            error_detail = api_res.error
                            fmt = format_mis_result(api_res, params, inline_max_rows=cfg.inline_max_rows)
                            output = PipelineOutput(
                                mode=fmt.mode,
                                text=fmt.summary_text,
                                filename=fmt.filename,
                                csv_base64=fmt.csv_base64,
                                mimetype=fmt.mimetype,
                            )
                            return output

            # 2. Otherwise delegate orchestration to the LangChain control layer
            ctrl_res = await self.controller.run(sender_id=sender_id, user_text=clean_text)

            # Save TTL state if the controller requested a numbered clarification
            if ctrl_res.trace.missing_clarification:
                ep, missing_param, partial, opts = ctrl_res.trace.missing_clarification
                intent = ep.name
                endpoint_path = ep.path
                params = partial
                error_detail = f"missing_param:{missing_param}"
                if opts:
                    await _save_clarification(group_id, sender_id, ep.name, missing_param, partial, opts)
            elif ctrl_res.trace.calls:
                intent = ",".join(c["endpoint"] for c in ctrl_res.trace.calls)
                endpoint_path = ",".join(c["path"] for c in ctrl_res.trace.calls)
                params = {"calls": ctrl_res.trace.calls}
                perm_decision = ",".join(c["rbac"] for c in ctrl_res.trace.calls)
                row_count = sum(len(r.rows) for _, _, r in ctrl_res.trace.results)
                statuses = [r.status_code for _, _, r in ctrl_res.trace.results if r.status_code is not None]
                http_status = statuses[-1] if statuses else None
                error_detail = ctrl_res.trace.denied_reason

            output = PipelineOutput(
                mode=ctrl_res.mode,
                text=ctrl_res.text,
                filename=ctrl_res.filename,
                csv_base64=ctrl_res.csv_base64,
                mimetype=ctrl_res.mimetype,
            )
            return output

        finally:
            latency_ms = int((time.perf_counter() - started) * 1000)
            async with AsyncSessionLocal() as db:
                await write_audit_log(
                    db,
                    message_id=message_id,
                    group_id=group_id,
                    sender_id=sender_id,
                    raw_text=raw_text,
                    parsed_intent=intent,
                    params=params,
                    permission_decision=perm_decision,
                    endpoint_called=endpoint_path,
                    http_status=http_status,
                    row_count=row_count,
                    response_mode=output.mode,
                    latency_ms=latency_ms,
                    error_detail=error_detail,
                )
