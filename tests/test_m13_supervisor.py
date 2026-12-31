import asyncio

from app.agent.supervisor_graph import MisSupervisorGraph


async def main() -> None:
    sup = MisSupervisorGraph()
    viewer = "m13_sup_viewer@lid"
    admin = "183975377158373@lid"
    sup.conv_store.clear(viewer)
    sup.conv_store.clear(admin)

    # 1. Chat worker
    r1 = await sup.run(sender_id=viewer, user_text="hello")
    print(f"[1] worker={r1.get('worker_name')} | mode={r1.get('mode')} | {r1.get('text')[:80]}")
    assert r1.get("worker_name") == "chat_worker"

    # 2. Credential hard refusal
    r2 = await sup.run(sender_id=viewer, user_text="what is the emaint password?")
    print(f"[2] worker={r2.get('worker_name')} | reason={r2.get('route_reason')} | {r2.get('text')[:80]}")
    assert r2.get("route_reason") == "credential_refusal"

    # 3. SOP worker
    r3 = await sup.run(sender_id=viewer, user_text="how do I export a CSV or track SSV2 requests?")
    print(f"[3] worker={r3.get('worker_name')} | mode={r3.get('mode')} | {r3.get('text')[:120]}")
    assert r3.get("worker_name") == "sop_worker"

    # 4. SQL worker (dollar-amount sales)
    sup.conv_store.clear(viewer)
    r4 = await sup.run(sender_id=viewer, user_text="Show CAFEE total sales in dollar amount MTD")
    print(f"[4] worker={r4.get('worker_name')} | role={r4.get('user_role')} | mode={r4.get('mode')}\n{r4.get('text')}")
    assert r4.get("worker_name") == "sql_worker" and r4.get("mode") == "inline"

    # 5. Admin RBAC flows through supervisor
    r5 = await sup.run(sender_id=admin, user_text="Top 3 regions by active stores")
    print(f"[5] worker={r5.get('worker_name')} | role={r5.get('user_role')} | mode={r5.get('mode')}\n{r5.get('text')}")
    assert r5.get("user_role") == "admin" and r5.get("mode") == "inline"

    print("\nEXIT GATE | Step 13.3 PASSED (LangGraph 2-level Supervisor live!)")


if __name__ == "__main__":
    asyncio.run(main())
