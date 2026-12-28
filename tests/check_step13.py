import asyncio
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.rbac import check_permission
from app.db.repository import claim_message, upsert_sender_permission
from app.db.session import AsyncSessionLocal, init_db


async def main() -> None:
    await init_db()
    async with AsyncSessionLocal() as db:
        # 1. Persistent dedup check (first claim = True, second = False)
        first = await claim_message(db, "test_msg_step13_001", "120363324864601726@g.us", "183975377158373@lid")
        second = await claim_message(db, "test_msg_step13_001", "120363324864601726@g.us", "183975377158373@lid")
        print("DEDUP:", first, second)

        # 2. Seed your test sender as admin and check RBAC allow vs deny
        await upsert_sender_permission(
            db,
            sender_id="183975377158373@lid",
            display_name="Test Admin",
            role="admin",
            allowed_scopes=["*"],
        )
        print("ADMIN:", await check_permission(db, "183975377158373@lid", "sales:read"))
        print("UNKNOWN:", await check_permission(db, "999@lid", "sales:read"))

    # 3. Rate limiter check (limit = 2 per sender per min)
    limiter = SlidingWindowRateLimiter(per_sender_per_min=2, per_group_per_min=10)
    print("RATE:", [limiter.allow("g1", "u1") for _ in range(3)])


if __name__ == "__main__":
    asyncio.run(main())

