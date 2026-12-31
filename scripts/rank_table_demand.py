from app.sql.executor import execute_readonly_sql

DEMAND_SQL = """
SELECT TOP 30
    OBJECT_SCHEMA_NAME(ius.object_id) AS schema_name,
    OBJECT_NAME(ius.object_id) AS table_name,
    SUM(ius.user_seeks + ius.user_scans + ius.user_lookups) AS total_reads,
    SUM(ius.user_updates) AS total_writes
FROM sys.dm_db_index_usage_stats ius
JOIN sys.tables t ON ius.object_id = t.object_id
WHERE ius.database_id = DB_ID()
GROUP BY ius.object_id
ORDER BY total_reads DESC
"""


def main() -> None:
    res = execute_readonly_sql(DEMAND_SQL, max_rows=30)
    if not res.ok:
        print(f"[INFO] DMV query unavailable on mis_agent_ro: {res.error}")
        print("Fallback: we will profile the curated non-sales tables directly in Step 14.2.")
        return

    print("=== Top 30 MobilelinkDB Tables by Read Demand (DMV) ===")
    for i, r in enumerate(res.rows, 1):
        print(
            f"{i:2d}. {r['schema_name']}.{r['table_name']:<32} "
            f"reads={int(r['total_reads'] or 0):>12,} | writes={int(r['total_writes'] or 0):>10,}"
        )


if __name__ == "__main__":
    main()
