from app.sql.executor import execute_readonly_sql

OPS_OBJECTS = [
    # Inventory
    "DU_InventoryListing",
    "AccessoryCount",
    "ProductPricing",
    # HR & Store Hours
    "StoreActualHours",
    "StoreBudgetHours",
    "StoreScheduleHours",
    "OverTimeRequestNew",
    "TimeCorrection",
    # Support
    "vw_SSV2_Requests",
    "vw_SSV2_Statuses",
    "Complaints",
    "HDRequestProfile",
    # Utilities
    "UtilitiesBillingLog",
]


def main() -> None:
    for obj in OPS_OBJECTS:
        print(f"\n==================== dbo.{obj} ====================")
        col_sql = f"""
        SELECT COLUMN_NAME, DATA_TYPE
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = 'dbo' AND TABLE_NAME = '{obj}'
        ORDER BY ORDINAL_POSITION
        """
        col_res = execute_readonly_sql(col_sql, max_rows=200)
        if not col_res.ok:
            print(f"[ERROR cols] {col_res.error}")
            continue
        if not col_res.rows:
            print("[SKIP] Object not found or no visible columns")
            continue

        cols = [f"{r['COLUMN_NAME']} ({r['DATA_TYPE']})" for r in col_res.rows]
        print(f"Columns ({len(cols)}): {', '.join(cols)}")

        sample_res = execute_readonly_sql(f"SELECT TOP 1 * FROM dbo.{obj}", max_rows=1)
        if not sample_res.ok:
            print(f"[ERROR sample] {sample_res.error}")
            continue
        if sample_res.rows:
            sample = sample_res.rows[0]
            preview = {
                k: (str(v)[:40] + "…" if isinstance(v, str) and len(v) > 40 else v)
                for k, v in sample.items()
                if v is not None and str(v).strip() != ""
            }
            print(f"Sample row: {preview}")
        else:
            print("Sample row: [EMPTY]")


if __name__ == "__main__":
    main()
