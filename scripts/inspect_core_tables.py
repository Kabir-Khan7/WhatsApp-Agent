import json
import re
from pathlib import Path

DATE_SUFFIX_RE = re.compile(r"(19|20)\d{6}$")

# Exact-ish target names (case-insensitive substring match against table name)
TARGET_NAMES = {
    # Org / Stores / Users / HR
    "stores", "markets", "regions", "areas", "users", "roles",
    "empattendance", "roleassignments", "storeactualhours", "storebudgethours",
    "storeschedulehours", "timecorrection", "timezone", "overtimerequestnew",
    # Sales / GP / PDR / VRR / KPI
    "gpstatus", "pdr", "pdrnew", "mtdpdr", "ytdpdr",
    "vrr", "vrrnew", "mtdvrr", "kpiadvocatebylocation", "kpireportempwise",
    "commissionreportdata", "commissiondetailreportdata", "personalcommissions",
    # Inventory / Accessories / Billing
    "accessorycount", "du_inventorylisting", "invorderdetail", "productpricing",
    "scannedimeis", "utilitiesbillinglog",
    # Support / HelpDesk / Complaints / Requests
    "helpdeskrequests", "hdrequestprofile", "complaints", "ml5request",
    "scfrequests", "lp_auditrequestdata",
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
    objs = load_objects(Path("data") / "schema_candidates.json")
    matched = []
    for o in objs:
        full = get_name(o)
        short = full.split(".")[-1].lower()
        if DATE_SUFFIX_RE.search(short):
            continue
        if short in TARGET_NAMES:
            matched.append(o)

    print(f"MATCHED CORE TABLES: {len(matched)}\n")
    for o in sorted(matched, key=lambda x: get_name(x).lower()):
        cols = get_col_names(o)
        preview = ", ".join(cols[:18])
        suffix = f" ... (+{len(cols) - 18} more)" if len(cols) > 18 else ""
        print(f"{get_name(o)} | rows={get_rows(o):,} | cols={len(cols)}")
        print(f"  [{preview}{suffix}]")


if __name__ == "__main__":
    main()
