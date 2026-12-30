from app.sql.validator import SqlValidator

TESTS = [
    ("Valid simple select", "SELECT Store, StoreUID FROM dbo.Stores WHERE IsActive = 1", "viewer", True),
    ("Valid bracket column", "SELECT [Invoice #], [Total Rebate] FROM dbo.MTDVRR", "viewer", True),
    ("Valid CTE query", "WITH active_s AS (SELECT StoreID, Store FROM dbo.Stores WHERE IsActive = 1) SELECT * FROM active_s", "viewer", True),
    ("Valid ticket Token", "SELECT TOP 10 Token, StatusID FROM dbo.vw_SSV2_Requests", "viewer", True),
    ("Valid lead commission", "SELECT TOP 50 UserID, Commission FROM dbo.CommissionReportData", "lead", True),
    ("Clamp TOP > 200", "SELECT TOP 5000 Store FROM dbo.Stores", "viewer", True),
    ("Block multi-statement", "SELECT Store FROM dbo.Stores; DROP TABLE dbo.Stores", "admin", False),
    ("Block DELETE", "DELETE FROM dbo.Stores WHERE StoreID = 1", "admin", False),
    ("Block EXEC xp_cmdshell", "EXEC xp_cmdshell 'whoami'", "admin", False),
    ("Block SELECT INTO", "SELECT Store INTO dbo.TempCopy FROM dbo.Stores", "admin", False),
    ("Block dbo.Users", "SELECT UserName FROM dbo.Users", "admin", False),
    ("Block Password column", "SELECT Password FROM dbo.Stores", "admin", False),
    ("Block unapproved log", "SELECT TOP 5 * FROM dbo.ReportDataLog", "admin", False),
    ("Block viewer on lead tbl", "SELECT TOP 10 * FROM dbo.CommissionReportData", "viewer", False),
    ("Block credit card tbl", "SELECT TOP 5 * FROM dbo.CreditCardInfo", "admin", False),
]


def main() -> None:
    v = SqlValidator()
    passed = 0
    for label, sql, role, expected_ok in TESTS:
        res = v.validate(sql, user_role=role, max_rows=200)
        ok = res.ok == expected_ok
        if ok:
            passed += 1
        status = "PASS" if ok else "FAIL"
        detail = res.safe_sql if res.ok else res.error
        print(f"[{status}] {label:<24} | ok={str(res.ok):<5} | {detail}")

    print(f"\nVALIDATOR SUITE | {passed}/{len(TESTS)} PASSED")
    # Extra check: ensure TOP 5000 was clamped to TOP 200
    clamped = v.validate("SELECT TOP 5000 Store FROM dbo.Stores", user_role="viewer", max_rows=200)
    print(f"CLAMP CHECK     | {clamped.safe_sql}")


if __name__ == "__main__":
    main()
