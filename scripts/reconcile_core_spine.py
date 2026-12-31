from app.sql.executor import execute_readonly_sql


QUERIES: list[tuple[str, str]] = [
    (
        "Active stores reconciliation matrix (Stores + Markets + Regions)",
        """
        SELECT
            COUNT(*) AS total_stores,
            SUM(CASE WHEN s.IsActive = 1 AND s.IsDeleted = 0 THEN 1 ELSE 0 END) AS s_active,
            SUM(CASE WHEN s.IsActive = 1 AND s.IsDeleted = 0 AND m.IsActive = 1 AND m.IsDeleted = 0 THEN 1 ELSE 0 END) AS sm_active,
            SUM(CASE WHEN s.IsActive = 1 AND s.IsDeleted = 0 AND m.IsActive = 1 AND m.IsDeleted = 0 AND m.IsTestMarket = 0 THEN 1 ELSE 0 END) AS sm_active_not_test,
            SUM(CASE WHEN s.IsActive = 1 AND s.IsDeleted = 0 AND m.IsActive = 1 AND m.IsDeleted = 0 AND m.IsTestMarket = 0 AND r.IsActive = 1 AND r.IsDeleted = 0 THEN 1 ELSE 0 END) AS smr_active_not_test,
            SUM(CASE WHEN s.IsActive = 1 AND s.IsDeleted = 0 AND (s.ClosedDate IS NULL OR LTRIM(RTRIM(s.ClosedDate)) = '') THEN 1 ELSE 0 END) AS s_active_no_closed_date
        FROM dbo.Stores s
        LEFT JOIN dbo.Markets m ON s.MarketID = m.MarketID
        LEFT JOIN dbo.Regions r ON m.RegionID = r.RegionID
        """,
    ),
    (
        "Breakdown by CompanyID & ClosedDate (active stores only)",
        """
        SELECT
            s.CompanyID,
            CASE WHEN s.ClosedDate IS NULL OR LTRIM(RTRIM(s.ClosedDate)) = '' THEN 'NO_CLOSE_DATE' ELSE 'HAS_CLOSE_DATE' END AS close_flag,
            ISNULL(m.IsTestMarket, -1) AS is_test_mkt,
            COUNT(*) AS store_count
        FROM dbo.Stores s
        LEFT JOIN dbo.Markets m ON s.MarketID = m.MarketID
        WHERE s.IsActive = 1 AND s.IsDeleted = 0
        GROUP BY
            s.CompanyID,
            CASE WHEN s.ClosedDate IS NULL OR LTRIM(RTRIM(s.ClosedDate)) = '' THEN 'NO_CLOSE_DATE' ELSE 'HAS_CLOSE_DATE' END,
            ISNULL(m.IsTestMarket, -1)
        ORDER BY store_count DESC
        """,
    ),
    (
        "Top 5 Regions: WITH vs WITHOUT IsTestMarket = 0",
        """
        SELECT TOP 5
            r.Region,
            SUM(CASE WHEN s.IsActive = 1 AND s.IsDeleted = 0 THEN 1 ELSE 0 END) AS active_all,
            SUM(CASE WHEN s.IsActive = 1 AND s.IsDeleted = 0 AND m.IsActive = 1 AND m.IsDeleted = 0 AND m.IsTestMarket = 0 AND r.IsActive = 1 AND r.IsDeleted = 0 THEN 1 ELSE 0 END) AS active_clean
        FROM dbo.Stores s
        JOIN dbo.Markets m ON s.MarketID = m.MarketID
        JOIN dbo.Regions r ON m.RegionID = r.RegionID
        GROUP BY r.Region
        ORDER BY active_all DESC
        """,
    ),
    (
        "dbo.VW_UserProfile columns",
        """
        SELECT COLUMN_NAME, DATA_TYPE
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = 'dbo' AND TABLE_NAME = 'VW_UserProfile'
        ORDER BY ORDINAL_POSITION
        """,
    ),
]


def main() -> None:
    for title, sql in QUERIES:
        print(f"\n=== {title} ===")
        res = execute_readonly_sql(sql, max_rows=200)
        if not res.ok:
            print(f"[ERROR] {res.error}")
            continue
        for row in res.rows:
            print(row)


if __name__ == "__main__":
    main()
