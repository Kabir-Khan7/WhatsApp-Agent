from pathlib import Path
import yaml

CATALOG_PATH = Path("config") / "semantic_catalog.yaml"

NL_ENRICHMENTS = {
    "dbo.Stores": {
        "phrases": "active stores, store count, open stores, how many stores, regions, store list, locations, top regions",
    },
    "dbo.Markets": {
        "phrases": "markets, market list, test markets, active markets, market codes, region mapping",
    },
    "dbo.Regions": {
        "phrases": "regions, regional breakdown, area list, store count by region",
    },
    "dbo.VW_UserProfile": {
        "phrases": "employees, staff, headcount, who works at store, employee role, manager, org chart, user profile",
    },
    "dbo.MTDPDR": {
        "phrases": (
            "month to date sales, MTD sales, product sales, top selling product, highest sales, revenue, "
            "dollar amount, net sales, profit, CAFEE, customer assistance fee, phones sold, accessories sold"
        ),
        "notes": (
            "Preferred table for MTD product sales in units OR dollar amount. "
            "Use [Net Sales] for revenue/dollar sales, [Selling Price] for sale price, [Net Profit] for profit. "
            "ALL numeric/money columns are nvarchar — ALWAYS use TRY_CAST([Col] AS DECIMAL(18,2)). "
            "Filter Isactive = 1 AND IsDeleted = 0. "
            "CATEGORY RULE: Physical products are 'Stocked - Phone - DEVICE' and '>> Cellular Accessories >>'. "
            "Exclude Category LIKE 'Non-Revenue%' AND Category NOT LIKE '%COUPON%' AND Category NOT LIKE '%Other Fees%' "
            "AND Category NOT LIKE '%Bill Pay%' when asked strictly for physical product sales."
        ),
    },
    "dbo.PDR": {
        "phrases": "daily sales, sales report, product detail, invoice sales, transactions by day, daily revenue",
    },
    "dbo.YTDPDR": {
        "phrases": "year to date sales, YTD sales, annual sales, yearly revenue, total sales this year",
    },
    "dbo.MTDVRR": {
        "phrases": "MTD rebates, vendor rebates, chargebacks, carrier rebate, rebate balance, collected rebate",
    },
    "dbo.GPStatus": {
        "phrases": "gross profit, GP, GP goal, spiff, activations achieved, GA goal, break even, margin by region",
    },
    "dbo.DU_InventoryListing": {
        "phrases": "inventory listing, store inventory, stock on hand, on order stock, available devices, IMEI lookup, SKU stock, out of stock, phones in store",
    },
    "dbo.AccessoryCount": {
        "phrases": "accessory count, physical count, stock variance, missing accessories, count sheet, accessory audit",
    },
    "dbo.ProductPricing": {
        "phrases": "product price, selling price, AR cost, SKU cost, how much does SKU cost, price check",
    },
    "dbo.StoreActualHours": {
        "phrases": "store actual hours, actual worked hours, hours worked, regular hours, overtime hours, labor hours, missed punches",
    },
    "dbo.StoreBudgetHours": {
        "phrases": "budget hours, store budget hours, labor budget, allowed hours, budgeted labor",
    },
    "dbo.StoreScheduleHours": {
        "phrases": "scheduled hours, store schedule, shift hours, planned hours",
    },
    "dbo.OverTimeRequestNew": {
        "phrases": "overtime request, OT request, pending overtime, extra hours approval",
    },
    "dbo.TimeCorrection": {
        "phrases": "time correction, punch edit, missed clock in, clock out correction, timecard change",
    },
    "dbo.vw_SSV2_Requests": {
        "phrases": "support tickets, SSV2 requests, open requests, ticket status, status breakdown, helpdesk queue, pending tickets",
    },
    "dbo.vw_SSV2_Statuses": {
        "phrases": "ticket status names, status list, open vs closed status, approved declined status",
    },
    "dbo.Complaints": {
        "phrases": "complaints, customer complaints, store issue, reported issue, complaint status",
    },
    "dbo.UtilitiesBillingLog": {
        "phrases": "utilities bill, utility bills, electricity bill, electric bill, water bill, gas bill, due amount, unpaid bills, bill due date",
    },
    "dbo.CommissionReportData": {
        "phrases": "commission, commissions, commission payout, employee commission, top earners commission, bonus payout",
        "notes": (
            "RESTRICTED (lead/admin only) EAV table (NOT wide columns). "
            "Commission and Achieved are nvarchar — ALWAYS filter: "
            "IsActive = 1 AND IsDeleted = 0 AND UserID > 0 AND TRY_CAST(Commission AS DECIMAL(18,2)) > 0. "
            "Do NOT filter by GETDATE() unless the user specifies a date/period (use MAX/grouped periods). "
            "If joining dbo.VW_UserProfile, cast UserID: CAST(c.UserID AS NVARCHAR(50)) = p.UserID."
        ),
    },
}


def main() -> None:
    data = yaml.safe_load(CATALOG_PATH.read_text(encoding="utf-8"))
    count = 0
    for key in ("objects", "tables", "catalog"):
        items = data.get(key)
        if isinstance(items, list):
            for entry in items:
                obj = entry.get("object")
                if obj in NL_ENRICHMENTS:
                    patch = NL_ENRICHMENTS[obj]
                    if "notes" in patch:
                        entry["notes"] = patch["notes"]
                    if "phrases" in patch:
                        base_desc = str(entry.get("description") or "").split(" Common phrases:")[0].strip()
                        entry["description"] = f"{base_desc} Common phrases: {patch['phrases']}."
                    count += 1
    CATALOG_PATH.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=1000),
        encoding="utf-8",
    )
    print(f"[PASS] Added natural-language phrasing + verified rules to {count} objects")


if __name__ == "__main__":
    main()
