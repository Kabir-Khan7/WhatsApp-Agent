from pathlib import Path
import yaml

CATALOG_PATH = Path("config") / "semantic_catalog.yaml"

UPDATED_NOTES = {
    "dbo.Stores": (
        "Canonical active store filter: IsActive = 1 AND IsDeleted = 0 "
        "(451 active of 731 total; all 451 have CompanyID = 1 and empty ClosedDate). "
        "Join dbo.Markets on MarketID and dbo.Regions via Markets.RegionID."
    ),
    "dbo.Markets": (
        "Filter IsActive = 1 AND IsDeleted = 0. "
        "GOTCHA: IsTestMarket only holds NULL (249 active stores) or 1 (202 active stores), never 0. "
        "Never write WHERE IsTestMarket = 0 (returns 0 rows). "
        "Only apply ISNULL(IsTestMarket, 0) = 0 if the user explicitly asks to exclude test markets; "
        "otherwise include all active markets (451 active stores total)."
    ),
    "dbo.VW_UserProfile": (
        "Preferred source for employee/staff/org-hierarchy lookups "
        "(569,252 user-to-store/market/region assignment rows). "
        "Always use COUNT(DISTINCT UserID) when counting unique employees or users. "
        "Never query dbo.Users."
    ),
}


def main() -> None:
    data = yaml.safe_load(CATALOG_PATH.read_text(encoding="utf-8"))
    updated = []
    for key in ("objects", "tables", "catalog"):
        items = data.get(key)
        if isinstance(items, list):
            for entry in items:
                obj = entry.get("object")
                if obj in UPDATED_NOTES:
                    entry["notes"] = UPDATED_NOTES[obj]
                    updated.append(obj)
    assert len(updated) == 3, f"Expected 3 updated entries, got {updated}"
    CATALOG_PATH.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=1000),
        encoding="utf-8",
    )
    print(f"[PASS] Updated notes for: {', '.join(updated)}")


if __name__ == "__main__":
    main()
