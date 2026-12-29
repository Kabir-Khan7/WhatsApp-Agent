import json
import re
from collections import defaultdict
from pathlib import Path

DATE_SUFFIX_RE = re.compile(r"(19|20)\d{6}$")
SENSITIVE_NAME_RE = re.compile(
    r"(pass|pwd|secret|token|key|ssn|salt|cred|hash|pin|cvv|card|routing|bank|iban)",
    re.IGNORECASE,
)

DOMAIN_KEYWORDS = {
    "stores": ("store", "location", "market", "district", "region", "site"),
    "users_hr": ("user", "emp", "employee", "staff", "hr", "role", "perm", "profile", "roster"),
    "sales_gp_kpi": ("gp", "pdr", "vrr", "kpi", "sale", "rev", "target", "mtd", "ytd", "gross"),
    "inventory": ("inv", "stock", "accessory", "acc", "sku", "device", "imei", "item", "product"),
    "billing_pay": ("bill", "pay", "autopay", "invoice", "utility", "fee", "comm"),
    "support_req": ("ssv2", "ticket", "req", "request", "issue", "case", "support", "chk", "check", "audit"),
    "hours": ("hour", "shift", "schedule", "attend", "time"),
}


def load_objects(path: Path) -> list[dict]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return raw
    for key in ("candidates", "objects", "tables", "items"):
        if isinstance(raw, dict) and isinstance(raw.get(key), list):
            return raw[key]
    return [v for v in raw.values() if isinstance(v, dict)]


def get_name(obj: dict) -> str:
    return obj.get("full_name") or obj.get("name") or obj.get("table_name") or "unknown"


def get_rows(obj: dict) -> int:
    return int(obj.get("row_count") or obj.get("rows") or 0)


def is_view(obj: dict) -> bool:
    t = str(obj.get("object_type") or obj.get("type") or "").upper()
    return "VIEW" in t


def get_col_names(obj: dict) -> list[str]:
    cols = obj.get("columns") or []
    out = []
    for c in cols:
        if isinstance(c, dict):
            out.append(c.get("name") or c.get("column_name") or "")
        else:
            out.append(str(c))
    return [c for c in out if c]


def main() -> None:
    path = Path("data") / "schema_candidates.json"
    objs = load_objects(path)
    print(f"LOADED       | objects={len(objs)}")

    # 1. Existing views + columns
    views = [o for o in objs if is_view(o)]
    print(f"\n=== ALL VIEWS ({len(views)}) ===")
    for v in sorted(views, key=get_name):
        cols = get_col_names(v)
        print(f"  {get_name(v)}: {cols}")

    # 2. Remaining date-stamped snapshot tables
    dated = [o for o in objs if not is_view(o) and DATE_SUFFIX_RE.search(get_name(o))]
    print(f"\n=== DATE-STAMPED TABLES STILL IN CANDIDATES ({len(dated)}) ===")
    for d in sorted(dated, key=get_rows, reverse=True)[:15]:
        print(f"  {get_name(d)} | rows={get_rows(d):,}")

    # 3. Flagged sensitive columns
    sens_hits: list[str] = []
    for o in objs:
        name = get_name(o)
        flagged = o.get("sensitive_columns") or o.get("flagged_sensitive")
        if isinstance(flagged, list) and flagged:
            for c in flagged:
                cname = c.get("name") if isinstance(c, dict) else str(c)
                sens_hits.append(f"{name}.{cname}")
        else:
            for cname in get_col_names(o):
                if SENSITIVE_NAME_RE.search(cname):
                    sens_hits.append(f"{name}.{cname}")
    print(f"\n=== SENSITIVE COLUMN HITS ({len(sens_hits)}, showing first 40) ===")
    for hit in sorted(set(sens_hits))[:40]:
        print(f"  {hit}")

    # 4. Non-dated, non-log candidate tables grouped by domain (top 10 per domain)
    by_domain: dict[str, list[dict]] = defaultdict(list)
    for o in objs:
        if is_view(o):
            continue
        name = get_name(o)
        if DATE_SUFFIX_RE.search(name):
            continue
        low = name.lower()
        for domain, kws in DOMAIN_KEYWORDS.items():
            if any(kw in low for kw in kws):
                by_domain[domain].append(o)
                break

    print("\n=== TOP CORE TABLES PER DOMAIN (NO DATE SUFFIXES) ===")
    for domain in DOMAIN_KEYWORDS:
        items = sorted(by_domain[domain], key=get_rows, reverse=True)[:10]
        print(f"\n[{domain}] ({len(by_domain[domain])} total)")
        for o in items:
            print(f"  {get_name(o)} | rows={get_rows(o):,} | cols={len(get_col_names(o))}")


if __name__ == "__main__":
    main()
