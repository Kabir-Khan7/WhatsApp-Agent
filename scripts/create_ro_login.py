import secrets
import string
from pathlib import Path

import pyodbc
import yaml

from app.sql.executor import _build_conn_str

CATALOG_PATH = Path("config") / "semantic_catalog.yaml"
RO_USER = "mis_agent_ro"


def gen_password(length: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#%^*_-="
    return "".join(secrets.choice(alphabet) for _ in range(length))


def main() -> None:
    catalog = yaml.safe_load(CATALOG_PATH.read_text(encoding="utf-8"))
    allowed = [item["object"] for item in catalog["objects"]]
    blocked = catalog.get("blocked_objects", [])
    ro_pwd = gen_password()

    # Connect using current admin login from .env with autocommit for DDL
    conn = pyodbc.connect(_build_conn_str(), timeout=10, autocommit=True)
    cur = conn.cursor()

    cur.execute("SELECT 1 FROM sys.server_principals WHERE name = ?", RO_USER)
    if cur.fetchone():
        cur.execute(f"ALTER LOGIN [{RO_USER}] WITH PASSWORD = '{ro_pwd}', CHECK_POLICY = ON")
        print(f"UPDATED LOGIN | {RO_USER}")
    else:
        cur.execute(f"CREATE LOGIN [{RO_USER}] WITH PASSWORD = '{ro_pwd}', CHECK_POLICY = ON")
        print(f"CREATED LOGIN | {RO_USER}")

    cur.execute("USE MobilelinkDB")
    cur.execute("SELECT 1 FROM sys.database_principals WHERE name = ?", RO_USER)
    if not cur.fetchone():
        cur.execute(f"CREATE USER [{RO_USER}] FOR LOGIN [{RO_USER}]")
        print(f"CREATED USER  | {RO_USER}")

    for obj in allowed:
        schema, name = obj.split(".", 1)
        cur.execute(f"GRANT SELECT ON [{schema}].[{name}] TO [{RO_USER}]")
    print(f"GRANTED       | SELECT on {len(allowed)} approved catalog objects")

    for obj in blocked:
        schema, name = obj.split(".", 1)
        cur.execute(f"DENY SELECT ON [{schema}].[{name}] TO [{RO_USER}]")
    print(f"DENIED        | SELECT on {len(blocked)} blocked objects")

    conn.close()
    print("\n=== UPDATE THESE 2 LINES IN .env (DO NOT SHARE) ===")
    print(f"MSSQL_USER={RO_USER}")
    print(f"MSSQL_PASSWORD={ro_pwd}")


if __name__ == "__main__":
    main()
