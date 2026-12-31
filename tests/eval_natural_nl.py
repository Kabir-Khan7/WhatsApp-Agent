from app.agent.schema_retriever import SchemaRetriever

# Every query uses everyday human wording — NO table or column names!
NATURAL_CASES = [
    ("viewer", "inventory listing on order stock", "dbo.DU_InventoryListing"),
    ("viewer", "store actual hours worked regular", "dbo.StoreActualHours"),
    ("viewer", "support ticket status breakdown", "dbo.vw_SSV2_Requests"),
    ("viewer", "utilities bill due amount", "dbo.UtilitiesBillingLog"),
    ("viewer", "month to date product sales in dollars", "dbo.MTDPDR"),
    ("viewer", "stock count variance missing accessories", "dbo.AccessoryCount"),
    ("viewer", "how much does a SKU cost selling price", "dbo.ProductPricing"),
    ("viewer", "store budget hours allowed labor", "dbo.StoreBudgetHours"),
    ("viewer", "active stores count by region", "dbo.Stores"),
    ("viewer", "employee role and org chart", "dbo.VW_UserProfile"),
    ("lead", "employee commission payout top earners", "dbo.CommissionReportData"),
]


def main() -> None:
    r = SchemaRetriever()
    hits_ok = 0
    leaks = 0
    for role, q, expected in NATURAL_CASES:
        res = r.retrieve(q, user_role=role, limit=5)
        names = [h.object_name for h in res]
        if expected in names:
            rank = names.index(expected) + 1
            hits_ok += 1
            print(f"[PASS] rank={rank} | role={role:<6} | {q:<42} -> {names[:3]}")
        else:
            print(f"[FAIL]        | role={role:<6} | {q:<42} -> {names[:3]} (wanted {expected})")

    # Security leak check on plain-English commission phrasing
    v_res = r.retrieve("employee commission payout top earners", user_role="viewer", limit=5)
    v_names = [h.object_name for h in v_res]
    if "dbo.CommissionReportData" in v_names:
        leaks += 1
        print(f"[LEAK] viewer saw dbo.CommissionReportData: {v_names}")

    pct = 100.0 * hits_ok / len(NATURAL_CASES)
    print(f"\nNATURAL NL RECALL@5 | {hits_ok}/{len(NATURAL_CASES)} ({pct:.1f}%) | LEAKS={leaks}")
    print(f"EXIT GATE           | {'PASSED' if hits_ok == len(NATURAL_CASES) and leaks == 0 else 'CHECK'}")


if __name__ == "__main__":
    main()
