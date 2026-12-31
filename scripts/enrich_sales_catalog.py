from pathlib import Path
import yaml

CATALOG_PATH = Path("config") / "semantic_catalog.yaml"

UPDATES = {
    "dbo.PDR": {
        "description": (
            "Daily Product Detail Report (sales transactions by store, employee, customer, SKU, category, "
            "quantity, cost, selling price, discounts, net sales revenue in dollars, and net profit). "
            "Sample SKUs: DEFBYOD (BYOD Device), CAFEE (Customer Assistance Fee)."
        ),
        "key_columns": [
            "RecID", "[Invoice #]", "[Invoiced By]", "[Invoiced At]", "[Sold By]", "[Tendered By]",
            "[Sold On]", "Customer", "[Product SKU]", "[Tracking #]", "[Sold As Used]", "[Contract #]",
            "[Product Name]", "Refund", "Quantity", "[Unit Cost]", "[Total Cost]", "[List Price]",
            "[Selling Price]", "[Original Price]", "[Adjusted Price]", "[Net Profit]", "[Carrier Price]",
            "[Net Sales]", "[Pricing Discounts]", "[Total Product Coupons]", "Region", "District",
            "Category", "[Location Type]", "EmpID", "Isactive", "IsDeleted", "LastupdatedOn", "RepTime",
        ],
        "notes": (
            "Use [Net Sales] or [Selling Price] for sales dollar amount/revenue; use [Net Profit] for profit; "
            "use [Total Cost] for cost. ALL numeric/money columns are nvarchar — ALWAYS wrap in "
            "TRY_CAST([Col] AS DECIMAL(18,2)). Filter Isactive = 1 AND IsDeleted = 0."
        ),
    },
    "dbo.MTDPDR": {
        "description": (
            "Month-to-Date Product Detail Report (MTD sales transactions by SKU, product name, store, "
            "quantity, cost, selling price, net sales dollar revenue, net profit, and MDR Amount). "
            "Sample SKU: CAFEE (Customer Assistance Fee, Net Sales=5, Total Cost=4.5, Net Profit=0.5)."
        ),
        "key_columns": [
            "RecID", "[Invoice #]", "[Invoiced By]", "[Invoiced At]", "[Sold By]", "[Tendered By]",
            "[Sold On]", "Customer", "[Product SKU]", "[Tracking #]", "[Product Name]", "Refund",
            "Quantity", "[Unit Cost]", "[Total Cost]", "[List Price]", "[Selling Price]",
            "[Original Price]", "[Adjusted Price]", "[Net Profit]", "[Carrier Price]", "[Net Sales]",
            "[Pricing Discounts]", "[Total Product Coupons]", "Region", "District", "Category",
            "[Location Type]", "EmpID", "Isactive", "IsDeleted", "LastupdatedOn", "RepTime", "[MDR Amount]",
        ],
        "notes": (
            "Preferred table for MTD product sales in units OR dollar amount. "
            "Use [Net Sales] for revenue/dollar sales, [Selling Price] for sale price, [Net Profit] for profit, "
            "[Total Cost] for cost. ALL numeric/money columns are nvarchar — ALWAYS use "
            "TRY_CAST([Col] AS DECIMAL(18,2)). Filter Isactive = 1 AND IsDeleted = 0."
        ),
    },
    "dbo.YTDPDR": {
        "description": (
            "Year-to-Date Product Detail Report (YTD sales transactions with quantity, cost, selling price, "
            "net sales dollar revenue, net profit, and InputDate). Sample SKU: MPD65L (Net Sales=14.99)."
        ),
        "key_columns": [
            "RecID", "[Invoice #]", "[Invoiced By]", "[Invoiced At]", "[Sold By]", "[Sold On]",
            "[Product SKU]", "[Product Name]", "Refund", "Quantity", "[Unit Cost]", "[Total Cost]",
            "[List Price]", "[Selling Price]", "[Net Profit]", "[Net Sales]", "[Pricing Discounts]",
            "Region", "District", "Category", "EmpID", "Isactive", "IsDeleted", "LastupdatedOn", "InputDate",
        ],
        "notes": (
            "Preferred table for YTD product sales in units or dollar amount. "
            "ALL money/quantity columns are nvarchar — wrap in TRY_CAST([Col] AS DECIMAL(18,2)). "
            "Filter Isactive = 1 AND IsDeleted = 0. InputDate is SQL date."
        ),
    },
    "dbo.VRR": {
        "description": (
            "Vendor Rebate Report (56 cols: device/plan rebates, chargebacks, balance, collected amount, "
            "rate plan, SOC codes, reconciled/flagged status, vendor info). Sample SKU: AASSNR000032 (Auto Pay Enrollment)."
        ),
        "key_columns": [
            "RecID", "[Invoice #]", "[Tracking #]", "Qty", "[Product SKU]", "[Product Name]",
            "[Unit Rebate]", "[Partial CB]", "[Total Rebate]", "Collected", "Balance", "[Tax Amount]",
            "[Carrier Price]", "[Related Product]", "[Related SKU]", "[Related Cost]", "[Related Price]",
            "[Rate Plan]", "[Term Code]", "[Sales Person]", "[Sold On]", "[Invoiced At]",
            "Flagged", "Reconciled", "Adjusted", "[Charge Back]", "[Charge Back Code]",
            "[SOC Code]", "Region", "District", "[Vendor Account Name]", "EmpID", "Isactive", "IsDeleted", "LastupdatedOn",
        ],
        "notes": (
            "ALL rebate/money/qty columns are nvarchar — wrap in TRY_CAST([Col] AS DECIMAL(18,2)). "
            "Filter Isactive = 1 AND IsDeleted = 0. Never substitute VRR rebates for employee commissions."
        ),
    },
    "dbo.MTDVRR": {
        "description": (
            "Month-to-Date Vendor Rebate Report (56 cols: MTD rebates, chargebacks, collected, balance, "
            "rate plans, Cricket Protect, SOC codes). Sample SKU: PRTLW (Cricket Protect, Rate Plan=60UNLPP1)."
        ),
        "key_columns": [
            "RecID", "[Invoice #]", "[Tracking #]", "Qty", "[Product SKU]", "[Product Name]",
            "[Unit Rebate]", "[Partial CB]", "[Total Rebate]", "Collected", "Balance", "[Tax Amount]",
            "[Carrier Price]", "[Related Product]", "[Related SKU]", "[Related Cost]", "[Related Price]",
            "[Rate Plan]", "[Term Code]", "[Sales Person]", "[Sold On]", "[Invoiced At]",
            "Flagged", "Reconciled", "Adjusted", "[Charge Back]", "[SOC Code]",
            "Region", "District", "[Vendor Account Name]", "EmpID", "Isactive", "IsDeleted", "LastupdatedOn",
        ],
        "notes": (
            "Preferred table for MTD vendor rebates and chargebacks. "
            "ALL rebate/money/qty columns are nvarchar — wrap in TRY_CAST([Col] AS DECIMAL(18,2)). "
            "Filter Isactive = 1 AND IsDeleted = 0. Never substitute MTDVRR rebates for employee commissions."
        ),
    },
    "dbo.GPStatus": {
        "description": (
            "Gross Profit (GP) and activation scorecard by store, Area, Region, Market, VP/AVP/SD/TM, and employee "
            "(GA/OPPS goals vs achieved, Accessories/SIMS/FEES GP, Spiff, BreakEven)."
        ),
        "key_columns": [
            "RecID", "[RQ4 Full Name]", "UID", "StoreID", "Area", "Region", "Market", "Location",
            "VP", "AVP", "SSD", "SD", "TM", "EmpID", "EmpName", "EmpDes",
            "[GA Achieved]", "[GA Goal]", "[OPPS Achieved]", "[Total OPPS Goal]",
            "[% of GA Achieved]", "[% of OPPS Achieved]",
            "[Adj Rebate GP (W/O SPIFF)]", "[Accessories GP]", "[Accessories Sales]",
            "[SIMS GP]", "[FEES GP]", "[Total Achieved GP Without Spiff]",
            "[Total Spiff]", "[Total Achieved GP With Spiff]", "[GP Acheived (%)]", "[Total GP Goal ($)]",
            "BreakEven", "[Acc Of Month Count]", "[Acc Of Month GP]", "Isactive", "IsDeleted", "LastupdatedOn",
        ],
        "notes": (
            "Most GP/goal/count columns are nvarchar — wrap in TRY_CAST([Col] AS DECIMAL(18,2)). "
            "NOTE exact DB typo: [GP Acheived (%)] (spelled Acheived, not Achieved). "
            "Filter Isactive = 1 AND IsDeleted = 0."
        ),
    },
    "dbo.KPIReportEmpWise": {
        "description": (
            "Employee-wise KPI scorecard (92 cols: activations, multiline %, accessory attach rate, "
            "Protect/Autopay attach rates, regular/OT/clocked hours, bill payments, Accessories GP, store/emp hierarchy)."
        ),
        "key_columns": [
            "RecID", "[RQ4 Full Name]", "StoreID", "Area", "Region", "MarketID", "Market", "TierDesc",
            "SD", "TM", "RSM", "EmpID", "EmpName", "EmpDes", "IsSalaried",
            "[Accessory Revenue Per Opportunity]", "[Accessory Attach Rate]",
            "[Protect Attach Rate (All-In)]", "[Autopay Enrollment Rate (ABP)]",
            "[Total Activation]", "[Multiline Activation]", "[Multiline Activation%]",
            "[Regular Hours]", "[OT Hours]", "[Clocked Hours]", "[Monthly Regular Hours]", "[Monthly OT Hours]",
            "[Accessories GP]", "[GA Achieved]", "[Accss Count]", "[OPPS Achieved]",
            "EmpIsActive", "EmpIsDeleted", "StoreIsActive", "StoreIsDeleted", "IsActive", "IsDeleted", "LastupdatedOn",
        ],
        "notes": (
            "Most numeric KPI and hours columns are nvarchar — wrap in TRY_CAST([Col] AS DECIMAL(18,2)). "
            "Filter IsActive = 1 AND IsDeleted = 0 (and EmpIsActive = 1 / StoreIsActive = 1 for active snapshots)."
        ),
    },
    "dbo.KPIAdvocatebyLocation": {
        "description": (
            "Advocate-level KPIs by store location (74 cols: single/multiline/BYOD/total activations, net adds, "
            "NPS, Protect/CPP/Gig/ILD/Hotspot attach rates, port-in/out, Accessory Revenue, Customer Assistance Fees)."
        ),
        "key_columns": [
            "RecID", "[Sales Code]", "Location", "[Advocate Name]", "[Global ID]",
            "[Single-Line Activations]", "[Multiline Activations]", "[BYOD Activations]",
            "[Total Activations]", "[Net Adds]", "[Protect Attach Rate]", "[Autopay Enrollment Rate]",
            "[Port In]", "[Port Out]", "[Accessory Revenue]", "[Accessory Revenue per Opportunity]",
            "[Bill Payments]", "[Total Customer Assistance Fees]", "EmpID", "Isactive", "IsDeleted", "LastupdatedOn",
        ],
        "notes": (
            "Numeric columns are nvarchar — wrap in TRY_CAST([Col] AS DECIMAL(18,2)). "
            "GOTCHA: EmpID can contain literal '#N/A' — filter EmpID <> '#N/A' before joining on EmpID. "
            "Filter Isactive = 1 AND IsDeleted = 0."
        ),
    },
    "dbo.CommissionReportData": {
        "description": (
            "RESTRICTED (lead/admin only) employee commission EAV table storing per-user report period rows "
            "(UserID, ReportID, AttributeID, Data period label, Achieved value, Commission amount, ReptimeFrom). "
            "Sample period: '1-31 Aug 2023'."
        ),
        "key_columns": [
            "RecID", "UserID", "ReportID", "AttributeID", "AttributeTypeID",
            "Data", "Achieved", "Commission", "ReptimeFrom", "RepTime",
            "IsActive", "IsDeleted", "LastUpdatedOn",
        ],
        "notes": (
            "EAV structure (NOT wide columns). Commission and Achieved are nvarchar and may be NULL — "
            "ALWAYS filter IsActive = 1 AND IsDeleted = 0 AND TRY_CAST(Commission AS DECIMAL(18,2)) IS NOT NULL. "
            "Join dbo.VW_UserProfile on UserID only with care (UserID is bigint here vs nvarchar in VW_UserProfile)."
        ),
    },
}


def main() -> None:
    data = yaml.safe_load(CATALOG_PATH.read_text(encoding="utf-8"))
    updated = []
    for key in ("objects", "tables", "catalog"):
        items = data.get(key)
        if isinstance(items, list):
            for entry in items:
                obj = entry.get("object")
                if obj in UPDATES:
                    entry.update(UPDATES[obj])
                    updated.append(obj)
    CATALOG_PATH.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=1000),
        encoding="utf-8",
    )
    print(f"[PASS] Enriched {len(updated)}/9 sales tables: {', '.join(updated)}")


if __name__ == "__main__":
    main()
