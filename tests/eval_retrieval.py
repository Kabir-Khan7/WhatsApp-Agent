from app.agent.schema_retriever import SchemaRetriever

EVAL_CASES = [
    ("gross profit by region and TM", "viewer", None, "dbo.GPStatus"),
    ("MTD VRR total rebate and chargeback", "viewer", None, "dbo.MTDVRR"),
    ("store accessory count variance", "viewer", None, "dbo.AccessoryCount"),
    ("check IMEI1 and SKU in store inventory", "viewer", None, "dbo.DU_InventoryListing"),
    ("selling price and AR cost for SKU", "viewer", None, "dbo.ProductPricing"),
    ("electricity utility bill due date and amount", "viewer", None, "dbo.UtilitiesBillingLog"),
    ("SSV2 open support requests by store", "viewer", None, "dbo.vw_SSV2_Requests"),
    ("customer complaint ticket status", "viewer", None, "dbo.Complaints"),
    ("employee name role store market hierarchy", "viewer", None, "dbo.VW_UserProfile"),
    ("store actual worked hours vs budget hours", "viewer", None, "dbo.StoreActualHours"),
    ("employee commission payouts this month", "lead", None, "dbo.CommissionReportData"),
    ("overtime requests pending approval", "lead", None, "dbo.OverTimeRequestNew"),
]

LEAD_ONLY_OBJECTS = {
    "dbo.CommissionReportData",
    "dbo.PersonalCommissions",
    "dbo.OverTimeRequestNew",
    "dbo.TimeCorrection",
    "dbo.EmpAttendance",
    "dbo.YTDPDR",
}


def main() -> None:
    retriever = SchemaRetriever()
    passed = 0
    for q, role, domains, expected in EVAL_CASES:
        hits = retriever.retrieve(q, user_role=role, domains=domains, limit=5)
        names = [h.object_name for h in hits]
        ok = expected in names
        if ok:
            passed += 1
        rank = names.index(expected) + 1 if ok else -1
        tag = "PASS" if ok else "FAIL"
        print(f"[{tag}] rank={rank:>2} | role={role:<6} | {q} -> {names[:3]}")

    recall = passed / len(EVAL_CASES) * 100
    print(f"\nRECALL@5     | {passed}/{len(EVAL_CASES)} ({recall:.1f}%)")

    # RBAC leak test: viewer MUST never receive lead-only tables
    leak_queries = [
        "show employee commission payouts and achieved amount",
        "list overtime requests and time corrections",
        "check employee missed punch attendance today",
        "show YTD PDR sales transactions",
    ]
    leaks = 0
    for q in leak_queries:
        hits = retriever.retrieve(q, user_role="viewer", limit=5)
        bad = [h.object_name for h in hits if h.object_name in LEAD_ONLY_OBJECTS]
        if bad:
            leaks += len(bad)
            print(f"[LEAK] {q} -> {bad}")
    print(f"RBAC LEAKS   | {leaks} (target=0)")
    print(f"EXIT GATE    | {'PASSED' if recall >= 90.0 and leaks == 0 else 'FAILED'}")


if __name__ == "__main__":
    main()
