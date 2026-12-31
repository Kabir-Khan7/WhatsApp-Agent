from app.sql.executor import execute_readonly_sql

CHECKS = [
    (
        "CommissionReportData: non-null / numeric check",
        """
        SELECT
            COUNT(*) AS total_rows,
            SUM(CASE WHEN IsActive = 1 AND IsDeleted = 0 THEN 1 ELSE 0 END) AS active_rows,
            SUM(CASE WHEN Commission IS NOT NULL AND LTRIM(RTRIM(Commission)) <> '' THEN 1 ELSE 0 END) AS non_empty_comm,
            SUM(CASE WHEN TRY_CAST(Commission AS DECIMAL(18,2)) IS NOT NULL THEN 1 ELSE 0 END) AS numeric_comm,
            SUM(CASE WHEN TRY_CAST(REPLACE(REPLACE(Commission, '$', ''), ',', '') AS DECIMAL(18,2)) IS NOT NULL THEN 1 ELSE 0 END) AS cleaned_numeric_comm
        FROM dbo.CommissionReportData
        """,
    ),
    (
        "CommissionReportData: 5 sample non-empty Commission rows",
        """
        SELECT TOP 5 UserID, ReportID, Data, Achieved, Commission, IsActive, IsDeleted
        FROM dbo.CommissionReportData
        WHERE Commission IS NOT NULL AND LTRIM(RTRIM(Commission)) <> ''
        ORDER BY RecID DESC
        """,
    ),
    (
        "MTDPDR: top 10 Categories by Net Sales (to spot Discounts/Fees vs Products)",
        """
        SELECT TOP 10
            Category,
            COUNT(*) AS row_cnt,
            SUM(TRY_CAST([Net Sales] AS DECIMAL(18,2))) AS total_net_sales
        FROM dbo.MTDPDR
        WHERE Isactive = 1 AND IsDeleted = 0
        GROUP BY Category
        ORDER BY total_net_sales DESC
        """,
    ),
    (
        "MTDPDR: DDMSRPG & CAFEE exact Category",
        """
        SELECT [Product SKU], [Product Name], Category, COUNT(*) AS cnt,
               SUM(TRY_CAST([Net Sales] AS DECIMAL(18,2))) AS net_sales
        FROM dbo.MTDPDR
        WHERE Isactive = 1 AND IsDeleted = 0 AND [Product SKU] IN ('DDMSRPG', 'CAFEE')
        GROUP BY [Product SKU], [Product Name], Category
        """,
    ),
]


def main() -> None:
    for title, sql in CHECKS:
        print(f"\n=== {title} ===")
        res = execute_readonly_sql(sql, max_rows=20)
        if not res.ok:
            print(f"[ERROR] {res.error}")
            continue
        for row in res.rows:
            print(row)


if __name__ == "__main__":
    main()
