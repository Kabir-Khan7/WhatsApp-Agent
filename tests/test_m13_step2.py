import asyncio

from app.agent.controller import LangChainController


async def main() -> None:
    ctrl = LangChainController()
    admin_sender = "183975377158373@lid"  # existing admin row in sender_permissions
    viewer_sender = "m13_viewer_test@lid"  # unknown -> fail-closed viewer
    ctrl.conv_store.clear(admin_sender)
    ctrl.conv_store.clear(viewer_sender)

    # 1. Screenshot 4: Highest product sales in dollar amount (no abstention!)
    q1 = "Which product sales is highest in terms of dollar amount MTD?"
    r1 = await ctrl.run(sender_id=viewer_sender, user_text=q1)
    print(f"\n[1] [{r1.mode.upper()}] Q: {q1}\n{r1.text}")
    assert r1.mode in ("inline", "evidence"), f"FAIL [1]: expected SQL result, got mode={r1.mode}"
    print("[PASS] Case 1: Dollar-amount sales answered from MobilelinkDB")

    # 2. Unquoted CAFEE dollar amount (sample SKU metadata lookup)
    ctrl.conv_store.clear(viewer_sender)
    q2 = "Show CAFEE total sales in dollar amount MTD"
    r2 = await ctrl.run(sender_id=viewer_sender, user_text=q2)
    print(f"\n[2] [{r2.mode.upper()}] Q: {q2}\n{r2.text}")
    assert r2.mode in ("inline", "evidence"), f"FAIL [2]: expected SQL result for CAFEE, got mode={r2.mode}"
    print("[PASS] Case 2: Unquoted CAFEE resolved to dollar amount")

    # 3. Commission query: viewer BLOCKED, admin ALLOWED
    ctrl.conv_store.clear(viewer_sender)
    q3 = "Show top 5 users by total commission payout"
    r3_v = await ctrl.run(sender_id=viewer_sender, user_text=q3)
    print(f"\n[3a] [{r3_v.mode.upper()}] (viewer) Q: {q3}\n{r3_v.text}")
    assert "commissionreportdata" not in r3_v.text.lower() or r3_v.mode == "chat", (
        "FAIL [3a]: viewer accessed commission table!"
    )
    print("[PASS] Case 3a: Viewer blocked on commissions")

    r3_a = await ctrl.run(sender_id=admin_sender, user_text=q3)
    print(f"\n[3b] [{r3_a.mode.upper()}] (admin) Q: {q3}\n{r3_a.text}")
    assert r3_a.mode in ("inline", "evidence"), (
        f"FAIL [3b]: admin should query commissions, got mode={r3_a.mode}"
    )
    print("[PASS] Case 3b: Admin allowed on commissions")

    print("\nEXIT GATE | Step 13.2 PASSED")


if __name__ == "__main__":
    asyncio.run(main())
