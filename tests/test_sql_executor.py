from app.sql.executor import execute_readonly_sql
from app.sql.validator import SqlValidator

QUERIES = [
    ("Active stores count", "SELECT COUNT(*) AS ActiveStores FROM dbo.Stores WHERE IsActive = 1 AND IsDeleted = 0"),
    ("Sample VW_UserProfile", "SELECT TOP 3 UserName, Role, Store, Market, Region FROM dbo.VW_UserProfile"),
    ("Sample MTDVRR bracket cols", "SELECT TOP 3 [Invoice #], [Product SKU], [Total Rebate] FROM dbo.MTDVRR"),
]


def main() -> None:
    validator = SqlValidator()
    for label, sql in QUERIES:
        v = validator.validate(sql, user_role="viewer", max_rows=200)
        assert v.ok and v.safe_sql, f"Validation failed for {label}: {v.error}"
        res = execute_readonly_sql(v.safe_sql, max_rows=200)
        print(f"[{'PASS' if res.ok else 'FAIL'}] {label} | rows={res.row_count} | {res.elapsed_ms}ms")
        if res.ok:
            print(f"  sample={res.rows[:2]}")
        else:
            print(f"  error={res.error}")


if __name__ == "__main__":
    main()
