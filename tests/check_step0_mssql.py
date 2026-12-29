import pyodbc
from app.config import get_settings


def main() -> None:
    cfg = get_settings()
    if not cfg.mssql_server or not cfg.mssql_user:
        raise SystemExit("Set MSSQL_SERVER and MSSQL_USER in .env first.")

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

    conn_str = ";".join(parts)
    # readonly=True tells pyodbc/driver to prefer read-only access; timeout enforces fail-fast
    with pyodbc.connect(conn_str, readonly=True, timeout=cfg.mssql_query_timeout_seconds) as conn:
        conn.timeout = cfg.mssql_query_timeout_seconds
        cur = conn.cursor()

        cur.execute("SELECT DB_NAME(), SUSER_SNAME(), (SELECT COUNT(*) FROM sys.tables)")
        db_name, login_name, table_count = cur.fetchone()
        print(f"CONNECTED OK | db={db_name} | login={login_name} | sys.tables={table_count}")

        cur.execute("SELECT COUNT(*) FROM sys.views")
        view_count = cur.fetchone()[0]
        print(f"VIEWS OK     | sys.views={view_count}")

        # Verify we can see metadata cleanly (no row data read)
        cur.execute("SELECT TOP 5 TABLE_SCHEMA, TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME")
        sample = [f"{r[0]}.{r[1]}" for r in cur.fetchall()]
        print(f"SAMPLE TBLS  | {sample}")


if __name__ == "__main__":
    main()
