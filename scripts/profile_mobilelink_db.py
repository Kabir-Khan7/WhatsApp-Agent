import json
import re
from pathlib import Path
from typing import Any

import pyodbc

from app.config import get_settings

OUTPUT_DIR = Path("data")

# Patterns for obvious backup, temp, test, or legacy snapshot tables
JUNK_NAME_RE = re.compile(
    r"(?:_bkp|_bak|backup|_old|_temp|_tmp|^tmp_|^temp_|_copy|copy\d*$|_test|^test_|^abc\d+$|_archive|_staging|_20[12]\d{1,5}$)",
    re.IGNORECASE,
)

# Column names to flag immediately for redaction / denylist
SENSITIVE_COL_RE = re.compile(
    r"(password|passwd|pwd|secret|token|api[_-]?key|ekey|ssn|cnic|social[_-]?sec|hash|salt|pin)",
    re.IGNORECASE,
)


def _connect_readonly() -> pyodbc.Connection:
    cfg = get_settings()
    server = f"{cfg.mssql_server},{cfg.mssql_port}" if cfg.mssql_port else cfg.mssql_server
    parts = [
        f"DRIVER={{{cfg.mssql_driver}}}",
        f"SERVER={server}",
        f"DATABASE={cfg.mssql_database}",
        f"UID={cfg.mssql_user}",
        f"PWD={{{cfg.mssql_password}}}",
        f"Encrypt={cfg.mssql_encrypt}",
        f"TrustServerCertificate={cfg.mssql_trust_server_cert}",
    ]
    if cfg.mssql_readonly_intent.strip().lower() in ("yes", "true", "1"):
        parts.append("ApplicationIntent=ReadOnly")
    conn = pyodbc.connect(";".join(parts), readonly=True, timeout=cfg.mssql_query_timeout_seconds)
    conn.timeout = max(cfg.mssql_query_timeout_seconds, 15)
    return conn


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with _connect_readonly() as conn:
        cur = conn.cursor()

        # 1. Tables + row counts + last modified date
        cur.execute(
            """
            SELECT
                s.name AS schema_name,
                t.name AS object_name,
                'table' AS object_type,
                SUM(p.rows) AS row_count,
                CONVERT(varchar(19), t.modify_date, 120) AS modify_date
            FROM sys.tables t
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            JOIN sys.partitions p ON t.object_id = p.object_id
            WHERE p.index_id IN (0, 1)
            GROUP BY s.name, t.name, t.modify_date
            """
        )
        objects: dict[str, dict[str, Any]] = {}
        for schema_name, obj_name, obj_type, row_count, modify_date in cur.fetchall():
            full_name = f"{schema_name}.{obj_name}"
            objects[full_name] = {
                "schema": schema_name,
                "name": obj_name,
                "full_name": full_name,
                "type": obj_type,
                "row_count": int(row_count or 0),
                "modify_date": modify_date,
                "columns": [],
                "sensitive_columns": [],
                "foreign_keys": [],
            }

        # 2. Views
        cur.execute(
            """
            SELECT
                s.name AS schema_name,
                v.name AS object_name,
                CONVERT(varchar(19), v.modify_date, 120) AS modify_date
            FROM sys.views v
            JOIN sys.schemas s ON v.schema_id = s.schema_id
            """
        )
        for schema_name, obj_name, modify_date in cur.fetchall():
            full_name = f"{schema_name}.{obj_name}"
            objects[full_name] = {
                "schema": schema_name,
                "name": obj_name,
                "full_name": full_name,
                "type": "view",
                "row_count": None,
                "modify_date": modify_date,
                "columns": [],
                "sensitive_columns": [],
                "foreign_keys": [],
            }

        # 3. Columns (for both tables and views)
        cur.execute(
            """
            SELECT
                s.name AS schema_name,
                o.name AS object_name,
                c.name AS col_name,
                ty.name AS data_type,
                c.is_nullable
            FROM sys.columns c
            JOIN sys.objects o ON c.object_id = o.object_id
            JOIN sys.schemas s ON o.schema_id = s.schema_id
            JOIN sys.types ty ON c.user_type_id = ty.user_type_id
            WHERE o.type IN ('U', 'V')
            ORDER BY s.name, o.name, c.column_id
            """
        )
        for schema_name, obj_name, col_name, data_type, is_nullable in cur.fetchall():
            full_name = f"{schema_name}.{obj_name}"
            entry = objects.get(full_name)
            if not entry:
                continue
            entry["columns"].append(
                {"name": col_name, "type": data_type, "nullable": bool(is_nullable)}
            )
            if SENSITIVE_COL_RE.search(col_name):
                entry["sensitive_columns"].append(col_name)

        # 4. Foreign keys
        cur.execute(
            """
            SELECT
                ps.name + '.' + pt.name AS parent_table,
                pc.name AS parent_column,
                rs.name + '.' + rt.name AS ref_table,
                rc.name AS ref_column
            FROM sys.foreign_key_columns fkc
            JOIN sys.tables pt ON fkc.parent_object_id = pt.object_id
            JOIN sys.schemas ps ON pt.schema_id = ps.schema_id
            JOIN sys.columns pc ON fkc.parent_object_id = pc.object_id AND fkc.parent_column_id = pc.column_id
            JOIN sys.tables rt ON fkc.referenced_object_id = rt.object_id
            JOIN sys.schemas rs ON rt.schema_id = rs.schema_id
            JOIN sys.columns rc ON fkc.referenced_object_id = rc.object_id AND fkc.referenced_column_id = rc.column_id
            """
        )
        for parent_table, parent_col, ref_table, ref_col in cur.fetchall():
            entry = objects.get(parent_table)
            if entry:
                entry["foreign_keys"].append(
                    {"column": parent_col, "references": f"{ref_table}.{ref_col}"}
                )

    all_items = sorted(objects.values(), key=lambda x: (x["type"] != "view", -(x["row_count"] or 0)))

    # Filter out empty tables and obvious backup/temp/junk tables
    candidates = []
    dropped_empty = 0
    dropped_junk = 0
    for item in all_items:
        if item["type"] == "view":
            candidates.append(item)
            continue
        if JUNK_NAME_RE.search(item["name"]):
            dropped_junk += 1
            continue
        if (item["row_count"] or 0) == 0:
            dropped_empty += 1
            continue
        candidates.append(item)

    raw_path = OUTPUT_DIR / "schema_raw.json"
    cand_path = OUTPUT_DIR / "schema_candidates.json"
    raw_path.write_text(json.dumps(all_items, indent=2), encoding="utf-8")
    cand_path.write_text(json.dumps(candidates, indent=2), encoding="utf-8")

    views = [x for x in candidates if x["type"] == "view"]
    tables = [x for x in candidates if x["type"] == "table"]
    flagged = sum(len(x["sensitive_columns"]) for x in candidates)

    print(f"SCANNED OK   | total_objects={len(all_items)} | views={len(views)} | tables={len(all_items) - len(views)}")
    print(f"PRUNED       | dropped_empty={dropped_empty} | dropped_junk={dropped_junk} | active_candidates={len(candidates)}")
    print(f"SECURITY     | flagged_sensitive_columns={flagged}")
    print(f"SAVED        | {raw_path} & {cand_path}")
    print("\n=== ALL EXISTING VIEWS ===")
    for v in views:
        print(f"  {v['full_name']} ({len(v['columns'])} cols)")
    print("\n=== TOP 25 ACTIVE TABLES BY ROW COUNT ===")
    for t in tables[:25]:
        print(f"  {t['full_name']} | rows={t['row_count']:,} | cols={len(t['columns'])} | modified={t['modify_date']}")


if __name__ == "__main__":
    main()
