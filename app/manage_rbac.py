import asyncio
import sys
from sqlalchemy import select
from app.db.models import SenderPermission
from app.db.repository import upsert_sender_permission
from app.db.session import AsyncSessionLocal, init_db


async def list_senders() -> None:
    await init_db()
    async with AsyncSessionLocal() as db:
        rows = (await db.execute(select(SenderPermission).order_by(SenderPermission.sender_id))).scalars().all()
    if not rows:
        print("No senders registered.")
        return
    for r in rows:
        status = "ACTIVE" if r.is_active else "DISABLED"
        print(f"{r.sender_id} | {r.display_name} | role={r.role} | {status} | scopes={r.allowed_scopes_json}")


async def grant_sender(sender_id: str, name: str, role: str, scopes_csv: str) -> None:
    await init_db()
    scopes = [s.strip() for s in scopes_csv.split(",") if s.strip()]
    async with AsyncSessionLocal() as db:
        await upsert_sender_permission(
            db,
            sender_id=sender_id,
            display_name=name,
            role=role,
            allowed_scopes=scopes,
            is_active=True,
        )
    print(f"Granted {sender_id} ({name}) role={role} scopes={scopes}")


async def disable_sender(sender_id: str) -> None:
    await init_db()
    async with AsyncSessionLocal() as db:
        row = await db.get(SenderPermission, sender_id)
        if not row:
            print(f"Sender not found: {sender_id}")
            return
        row.is_active = False
        await db.commit()
    print(f"Disabled {sender_id}")


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage:")
        print("  uv run python -m app.manage_rbac list")
        print('  uv run python -m app.manage_rbac grant <sender_id> "<name>" <role> <scope1,scope2|*>')
        print("  uv run python -m app.manage_rbac disable <sender_id>")
        sys.exit(1)

    cmd = sys.argv[1].lower()
    if cmd == "list":
        asyncio.run(list_senders())
    elif cmd == "grant" and len(sys.argv) == 6:
        asyncio.run(grant_sender(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]))
    elif cmd == "disable" and len(sys.argv) == 3:
        asyncio.run(disable_sender(sys.argv[2]))
    else:
        print("Invalid arguments. Run without args to see usage.")
        sys.exit(1)


if __name__ == "__main__":
    main()
