from app.agent.schema_retriever import SchemaRetriever
from app.db.permissions_store import PermissionsStore
from app.sql.validator import SqlValidator


def main() -> None:
    store = PermissionsStore()
    unknown_sender = "m12_test_unknown@lid"
    lead_sender = "m12_test_lead@lid"

    try:
        # 1. Fail-closed default
        assert store.get_role(unknown_sender) == "viewer", "Unknown sender must default to viewer"
        print("[PASS] Unknown sender defaults to 'viewer'")

        # 2. Promote test sender to lead
        store.set_role(lead_sender, "lead", display_name="Test Lead")
        assert store.get_role(lead_sender) == "lead", "Lead role did not persist"
        print("[PASS] Lead role persisted in SQLite")

        # 3. Verify Qdrant retrieval respects dynamic role
        retriever = SchemaRetriever()
        viewer_hits = retriever.retrieve(
            "employee commission payouts this month",
            user_role=store.get_role(unknown_sender),
            limit=5,
        )
        lead_hits = retriever.retrieve(
            "employee commission payouts this month",
            user_role=store.get_role(lead_sender),
            limit=5,
        )
        viewer_objs = [h.object_name for h in viewer_hits]
        lead_objs = [h.object_name for h in lead_hits]

        assert "dbo.CommissionReportData" not in viewer_objs, f"LEAK to viewer: {viewer_objs}"
        assert "dbo.CommissionReportData" in lead_objs, f"Lead missed commission table: {lead_objs}"
        print(f"[PASS] Qdrant RBAC | viewer={viewer_objs[:3]} | lead={lead_objs[:3]}")

        # 4. Verify SQL validator enforces dynamic role
        validator = SqlValidator()
        sql = "SELECT TOP 5 * FROM dbo.CommissionReportData"
        v_res = validator.validate(sql, user_role=store.get_role(unknown_sender))
        l_res = validator.validate(sql, user_role=store.get_role(lead_sender))
        assert not v_res.ok, "Viewer should be blocked on dbo.CommissionReportData"
        assert l_res.ok, f"Lead should be allowed on dbo.CommissionReportData: {l_res.error}"
        print("[PASS] SQL Validator RBAC | viewer=BLOCKED | lead=ALLOWED")
    finally:
        store.remove(lead_sender)
        store.remove(unknown_sender)

    print("\nEXIT GATE | Step 12.3a PASSED")


if __name__ == "__main__":
    main()
