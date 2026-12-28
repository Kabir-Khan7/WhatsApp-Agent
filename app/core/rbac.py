import json
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import SenderPermission


async def check_permission(
    db: AsyncSession,
    sender_id: str,
    required_scope: str,
) -> tuple[bool, str]:
    """Fail-closed RBAC check. Supports exact scope or '*' admin wildcard."""
    result = await db.execute(
        select(SenderPermission).where(SenderPermission.sender_id == sender_id)
    )
    perm = result.scalar_one_or_none()
    if perm is None:
        return False, "sender_not_registered"
    if not perm.is_active:
        return False, "sender_inactive"

    try:
        scopes: list[str] = json.loads(perm.allowed_scopes_json or "[]")
    except json.JSONDecodeError:
        return False, "invalid_scopes_config"

    if "*" in scopes or required_scope in scopes:
        return True, f"allowed:{perm.role}"
    return False, f"missing_scope:{required_scope}"
