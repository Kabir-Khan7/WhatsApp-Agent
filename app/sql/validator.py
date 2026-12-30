from dataclasses import dataclass
from pathlib import Path

import sqlglot
import yaml
from sqlglot import exp

from app.agent.schema_retriever import ROLE_HIERARCHY

CATALOG_PATH = Path("config") / "semantic_catalog.yaml"

BLOCKED_NODE_TYPES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.TruncateTable,
    exp.Merge,
    exp.Command,
    exp.Grant,
    exp.Revoke,
    exp.Into,
    exp.Commit,
    exp.Rollback,
    exp.Set,
    exp.Use,
)

BLOCKED_COLUMN_NAMES = {
    "password",
    "passwordhash",
    "office365password",
    "emaintpassword",
    "secretkey",
    "apikey",
    "api_key",
    "cardinfo",
    "cvv",
    "ssn",
    "salt",
}

BLOCKED_FUNC_PREFIXES = ("xp_", "sp_", "openrowset", "opendatasource", "openquery")


@dataclass
class ValidationResult:
    ok: bool
    safe_sql: str | None = None
    error: str | None = None
    tables_used: list[str] | None = None


class SqlValidator:
    """Deterministic sqlglot AST validator backed by semantic_catalog.yaml."""

    def __init__(self, catalog_path: Path = CATALOG_PATH) -> None:
        raw = yaml.safe_load(catalog_path.read_text(encoding="utf-8"))
        self.blocked_objects: set[str] = {
            self._normalize_table(t) for t in raw.get("blocked_objects", [])
        }
        self.allowed_objects: dict[str, str] = {}
        for item in raw.get("objects", []):
            name = self._normalize_table(item["object"])
            self.allowed_objects[name] = str(item.get("min_role", "viewer")).lower()

    @staticmethod
    def _normalize_table(name: str) -> str:
        cleaned = name.replace("[", "").replace("]", "").strip().lower()
        if "." not in cleaned:
            return f"dbo.{cleaned}"
        return cleaned

    def validate(
        self,
        sql: str,
        *,
        user_role: str = "viewer",
        max_rows: int = 200,
    ) -> ValidationResult:
        raw_sql = (sql or "").strip()
        if not raw_sql:
            return ValidationResult(ok=False, error="Empty SQL query.")

        try:
            statements = sqlglot.parse(raw_sql, read="tsql")
        except Exception as exc:
            return ValidationResult(ok=False, error=f"T-SQL syntax error: {exc}")

        statements = [s for s in statements if s is not None]
        if len(statements) != 1:
            return ValidationResult(
                ok=False,
                error=f"Exactly 1 statement allowed, got {len(statements)}.",
            )

        stmt = statements[0]
        if not isinstance(stmt, (exp.Select, exp.Union)):
            return ValidationResult(
                ok=False,
                error=f"Only SELECT queries are allowed, got {type(stmt).__name__}.",
            )

        for node in stmt.walk():
            if isinstance(node, BLOCKED_NODE_TYPES):
                return ValidationResult(
                    ok=False,
                    error=f"Forbidden SQL construct: {type(node).__name__}.",
                )
            if isinstance(node, exp.Anonymous):
                fn = node.name.lower()
                if fn.startswith(BLOCKED_FUNC_PREFIXES):
                    return ValidationResult(
                        ok=False,
                        error=f"Forbidden SQL function: {node.name}.",
                    )

        # Collect CTE aliases so they are not flagged as unknown tables
        cte_names = {
            cte.alias_or_name.lower()
            for cte in stmt.find_all(exp.CTE)
            if cte.alias_or_name
        }

        allowed_roles = set(ROLE_HIERARCHY.get(user_role.lower(), ["viewer"]))
        tables_used: list[str] = []

        for tbl in stmt.find_all(exp.Table):
            raw_name = tbl.name
            if not raw_name:
                continue
            if not tbl.db and raw_name.lower() in cte_names:
                continue

            full_name = (
                f"{tbl.db}.{raw_name}" if tbl.db else f"dbo.{raw_name}"
            )
            norm = self._normalize_table(full_name)

            if norm in self.blocked_objects:
                return ValidationResult(
                    ok=False,
                    error=f"Table is explicitly blocked for security: {norm}.",
                )
            if norm not in self.allowed_objects:
                return ValidationResult(
                    ok=False,
                    error=f"Table is not in approved catalog allowlist: {norm}.",
                )

            min_role = self.allowed_objects[norm]
            if min_role not in allowed_roles:
                return ValidationResult(
                    ok=False,
                    error=f"Role '{user_role}' cannot access '{norm}' (requires '{min_role}').",
                )
            if norm not in tables_used:
                tables_used.append(norm)

        if not tables_used:
            return ValidationResult(
                ok=False,
                error="Query must reference at least one approved table or view.",
            )

        for col in stmt.find_all(exp.Column):
            cname = col.name.replace("[", "").replace("]", "").strip().lower()
            if cname in BLOCKED_COLUMN_NAMES:
                return ValidationResult(
                    ok=False,
                    error=f"Sensitive column access is blocked: {col.name}.",
                )

        # Enforce TOP max_rows on outer SELECT
        if isinstance(stmt, exp.Select):
            existing_limit = stmt.args.get("limit")
            need_cap = True
            if isinstance(existing_limit, exp.Limit) and existing_limit.expression:
                try:
                    val = int(existing_limit.expression.this)
                    if 1 <= val <= max_rows:
                        need_cap = False
                except (ValueError, TypeError):
                    need_cap = True
            if need_cap:
                stmt = stmt.limit(max_rows)

        safe_sql = stmt.sql(dialect="tsql")
        return ValidationResult(ok=True, safe_sql=safe_sql, tables_used=tables_used)
