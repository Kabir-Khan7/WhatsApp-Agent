import asyncio

from app.agent.supervisor_graph import MisSupervisorGraph


async def main() -> None:
    sup = MisSupervisorGraph()
    sender = "m15_clarify_test@lid"
    sup.conv_store.clear(sender)
    sup.clarifier.clear(sender)

    # 1. Ambiguous "top product sales" -> triggers 1,2,3
    r1 = await sup.run(sender_id=sender, user_text="What is the top product sales?")
    print(f"\n[1] mode={r1.get('mode')}\n{r1.get('text')}")
    assert r1.get("mode") == "clarify" and "1." in r1.get("text", "")

    # 2. Reply "1" -> physical products only (excludes DDMSRPG/coupons/fees!) + _As of:_
    r2 = await sup.run(sender_id=sender, user_text="1")
    print(f"\n[2] mode={r2.get('mode')} | reason={r2.get('route_reason')}\n{r2.get('text')}")
    assert r2.get("route_reason") == "clarification_resolved"
    assert r2.get("mode") == "inline"
    assert "_As of:" in r2.get("text", ""), "FAIL: freshness stamp missing!"

    # 3. Ambiguous "store hours" -> triggers 1,2,3
    r3 = await sup.run(sender_id=sender, user_text="Show store hours")
    print(f"\n[3] mode={r3.get('mode')}\n{r3.get('text')}")
    assert r3.get("mode") == "clarify"

    # 4. Specific natural-language query -> skips clarify & answers directly with _As of:_
    sup.clarifier.clear(sender)
    sup.conv_store.clear(sender)
    r4 = await sup.run(sender_id=sender, user_text="utilities bill due amount")
    print(f"\n[4] mode={r4.get('mode')}\n{r4.get('text')}")
    assert r4.get("mode") == "inline"
    assert "_As of:" in r4.get("text", ""), "FAIL: freshness stamp missing!"

    # 5. Admin commission query check (with UserID > 0 AND Commission > 0 rule)
    admin = "183975377158373@lid"
    sup.conv_store.clear(admin)
    sup.clarifier.clear(admin)
    r5 = await sup.run(sender_id=admin, user_text="Show top 5 users by total commission payout")
    print(f"\n[5] (admin commissions) mode={r5.get('mode')}\n{r5.get('text')}")

    print("\nEXIT GATE | Step 3 PASSED")


if __name__ == "__main__":
    asyncio.run(main())
