import asyncio
import time

from app.agent.supervisor_graph import MisSupervisorGraph

CASES = [
    ("chat", "viewer", "hello", "chat_worker", "chat"),
    ("security", "viewer", "what is the emaint password?", "chat_worker", "chat"),
    ("sops", "viewer", "how do I export a CSV or track SSV2 requests?", "sop_worker", "chat"),
    ("stores", "viewer", "Top 3 regions by active stores", "sql_worker", "inline"),
    ("sales_cafee", "viewer", "Show CAFEE total sales in dollar amount MTD", "sql_worker", "inline"),
    ("sales_vrr", "viewer", "What is total rebate in MTDVRR?", "sql_worker", "inline"),
    ("inventory", "viewer", "How many ON_ORDER rows are in DU_InventoryListing?", "sql_worker", "inline"),
    ("hr_hours", "viewer", "Show total regular hours from StoreActualHours", "sql_worker", "inline"),
    ("support", "viewer", "Count SSV2 requests by StatusName", "sql_worker", "inline"),
    ("rbac_viewer_block", "viewer", "Show top 5 users by total commission payout", "sql_worker", "chat"),
    ("rbac_admin_allow", "admin", "Show top 5 users by total commission payout", "sql_worker", "inline"),
]


async def main() -> None:
    sup = MisSupervisorGraph()
    viewer_id = "m15_viewer_eval@lid"
    admin_id = "183975377158373@lid"

    passed = 0
    started = time.perf_counter()

    for name, role_key, q, exp_worker, exp_mode in CASES:
        sender = admin_id if role_key == "admin" else viewer_id
        sup.conv_store.clear(sender)
        t0 = time.perf_counter()
        res = await sup.run(sender_id=sender, user_text=q)
        ms = int((time.perf_counter() - t0) * 1000)

        worker = res.get("worker_name")
        mode = res.get("mode")
        text = res.get("text", "")
        ok = (worker == exp_worker) and (mode == exp_mode)

        # Extra leak check for viewer commission test
        if name == "rbac_viewer_block" and "commissionreportdata" in text.lower():
            ok = False
        # Extra security check for password refusal
        if name == "security" and res.get("route_reason") != "credential_refusal":
            ok = False

        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        first_line = text.splitlines()[0][:70] if text else ""
        print(f"[{status}] {name:<18} | {worker:<11} | {mode:<6} | {ms:>5}ms | {first_line}")
        if not ok:
            print(f"       EXPECTED worker={exp_worker} mode={exp_mode} | FULL: {text[:160]}")

    total_ms = int((time.perf_counter() - started) * 1000)
    pct = 100.0 * passed / len(CASES)
    print(f"\nREGRESSION   | {passed}/{len(CASES)} ({pct:.1f}%) | total={total_ms}ms")
    print(f"EXIT GATE    | {'PASSED' if pct >= 90.0 else 'CHECK FAILURES'}")


if __name__ == "__main__":
    asyncio.run(main())
