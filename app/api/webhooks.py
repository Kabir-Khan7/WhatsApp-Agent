import asyncio
import logging
from typing import Any
from fastapi import APIRouter, BackgroundTasks, Request
from app.adapters.waha import WahaClient
from app.config import get_settings
from app.core.gates import MessageDeduplicator, evaluate_message, extract_sender_id
from app.core.pipeline import QueryPipeline, _find_active_clarification
from app.core.rate_limit import SlidingWindowRateLimiter
from app.db.repository import claim_message, write_audit_log
from app.db.session import AsyncSessionLocal

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
logger = logging.getLogger("app.webhooks")

settings = get_settings()
fast_dedup = MessageDeduplicator()
rate_limiter = SlidingWindowRateLimiter(
    per_sender_per_min=settings.rate_limit_per_sender_per_min,
    per_group_per_min=settings.rate_limit_group_per_min,
)
waha_client = WahaClient()
pipeline = QueryPipeline()


async def _send_safe_reply(group_id: str, text: str, reply_to: str) -> None:
    try:
        await waha_client.send_text_reply(group_id, text, reply_to=reply_to)
    except Exception:
        logger.exception("Failed to send WAHA text reply to group=%s", group_id)


async def _run_pipeline_and_reply(
    *,
    message_id: str,
    group_id: str,
    sender_id: str,
    raw_text: str,
    clean_text: str,
) -> None:
    cfg = get_settings()
    ack_sent = False

    async def _slow_ack() -> None:
        nonlocal ack_sent
        await asyncio.sleep(cfg.slow_ack_seconds)
        ack_sent = True
        await _send_safe_reply(group_id, "Checking MIS...", reply_to=message_id)

    ack_task = asyncio.create_task(_slow_ack())
    try:
        output = await pipeline.process(
            message_id=message_id,
            group_id=group_id,
            sender_id=sender_id,
            raw_text=raw_text,
            clean_text=clean_text,
        )
    finally:
        ack_task.cancel()

    logger.info(
        "pipeline_done mode=%s sender=%s ack_sent=%s file=%s",
        output.mode,
        sender_id,
        ack_sent,
        output.filename,
    )

    try:
        if output.mode == "evidence" and output.csv_base64 and output.filename:
            await waha_client.send_file_reply(
                chat_id=group_id,
                filename=output.filename,
                data_base64=output.csv_base64,
                caption=output.text,
                mimetype=output.mimetype,
                reply_to=message_id,
            )
        else:
            await waha_client.send_text_reply(group_id, output.text, reply_to=message_id)
    except Exception:
        logger.exception("Failed to deliver pipeline reply for message_id=%s", message_id)


@router.post("/waha")
async def receive_waha_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
) -> dict[str, str]:
    cfg = get_settings()
    payload: dict[str, Any] = await request.json()
    event = str(payload.get("event") or "unknown")
    data = payload.get("payload") or {}

    message_id = str(data.get("id") or "")
    group_id = str(data.get("from") or "")
    sender_id = extract_sender_id(data)
    raw_text = str(data.get("body") or "").strip()

    # 1. Persistent dedup across restarts
    if event == "message" and message_id:
        async with AsyncSessionLocal() as db:
            is_new = await claim_message(db, message_id, group_id, sender_id)
        if not is_new:
            logger.info("gate=False reason=duplicate_db id=%s", message_id)
            return {"status": "duplicate"}

    # 2. Allow bare numeric reply (e.g. "3") if sender has an active clarification
    is_followup_choice = False
    if (
        event == "message"
        and not data.get("fromMe")
        and group_id == cfg.allowed_group_id
        and raw_text.isdigit()
        and not data.get("hasMedia")
    ):
        pending = await _find_active_clarification(group_id, sender_id)
        if pending:
            is_followup_choice = True

    if is_followup_choice:
        clean_text = raw_text
        accepted = True
        reason = "clarification_reply"
        reply_notice = None
    else:
        result = evaluate_message(
            event=event,
            data=data,
            allowed_group_id=cfg.allowed_group_id,
            bot_mention_id=cfg.bot_mention_id,
            dedup=fast_dedup,
        )
        accepted = result.accepted
        reason = result.reason
        reply_notice = result.reply_notice
        clean_text = result.clean_text

    # 3. Rate limit accepted queries
    if accepted:
        allowed, rl_reason = rate_limiter.allow(group_id, sender_id)
        if not allowed:
            accepted = False
            reason = rl_reason
            reply_notice = "Too many requests right now. Please wait a minute and try again."
            async with AsyncSessionLocal() as db:
                await write_audit_log(
                    db,
                    message_id=message_id,
                    group_id=group_id,
                    sender_id=sender_id,
                    raw_text=raw_text,
                    response_mode="notice",
                    error_detail=rl_reason,
                )

    if reply_notice:
        background_tasks.add_task(_send_safe_reply, group_id, reply_notice, message_id)
        return {"status": reason}

    if accepted:
        background_tasks.add_task(
            _run_pipeline_and_reply,
            message_id=message_id,
            group_id=group_id,
            sender_id=sender_id,
            raw_text=raw_text,
            clean_text=clean_text,
        )
        return {"status": "queued"}

    logger.info("gate=False reason=%s group=%s", reason, group_id)
    return {"status": reason}
