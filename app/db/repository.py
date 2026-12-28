import json
from typing import Any
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import AuditLog, ProcessedMessage, SenderPermission


async def claim_message(
    db: AsyncSession,
    message_id: str,
    group_id: str,
    sender_id: str = "",
) -> bool:
    """
    Atomically record message_id.
    Returns True if this is a NEW message; False if already processed (duplicate).
    """
    db.add(
        ProcessedMessage(
            message_id=message_id,
            group_id=group_id,
            sender_id=sender_id,
            status="processing",
        )
    )
    try:
        await db.commit()
        return True
    except IntegrityError:
        await db.rollback()
        return False


async def upsert_sender_permission(
    db: AsyncSession,
    sender_id: str,
    display_name: str,
    role: str,
    allowed_scopes: list[str],
    phone_e164: str = "",
    is_active: bool = True,
) -> None:
    existing = await db.get(SenderPermission, sender_id)
    scopes_str = json.dumps(allowed_scopes)
    if existing:
        existing.display_name = display_name
        existing.phone_e164 = phone_e164
        existing.role = role
        existing.allowed_scopes_json = scopes_str
        existing.is_active = is_active
    else:
        db.add(
            SenderPermission(
                sender_id=sender_id,
                display_name=display_name,
                phone_e164=phone_e164,
                role=role,
                allowed_scopes_json=scopes_str,
                is_active=is_active,
            )
        )
    await db.commit()


async def write_audit_log(
    db: AsyncSession,
    *,
    message_id: str,
    group_id: str = "",
    sender_id: str = "",
    raw_text: str = "",
    parsed_intent: str = "",
    params: dict[str, Any] | None = None,
    confidence: float | None = None,
    permission_decision: str = "",
    endpoint_called: str = "",
    http_status: int | None = None,
    row_count: int | None = None,
    response_mode: str = "",
    latency_ms: int | None = None,
    error_detail: str = "",
) -> None:
    db.add(
        AuditLog(
            message_id=message_id,
            group_id=group_id,
            sender_id=sender_id,
            raw_text=raw_text,
            parsed_intent=parsed_intent,
            params_json=json.dumps(params or {}),
            confidence=confidence,
            permission_decision=permission_decision,
            endpoint_called=endpoint_called,
            http_status=http_status,
            row_count=row_count,
            response_mode=response_mode,
            latency_ms=latency_ms,
            error_detail=error_detail,
        )
    )
    await db.commit()
