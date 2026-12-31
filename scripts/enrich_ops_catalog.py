from pathlib import Path
import yaml

CATALOG_PATH = Path("config") / "semantic_catalog.yaml"

OPS_UPDATES = {
    "dbo.DU_InventoryListing": {
        "description": (
            "Daily store inventory snapshot (27 cols: SKU, Product Name, IMEI1, IMEI2, ICCID, Quantity, "
            "Catalog Cost, AR Cost, Total Cost, Inventory Status, Vendor, UPC, Category, For Sale, EOL). "
            "Sample SKU: DEMK4131 (Inventory Status='ON_ORDER')."
        ),
        "key_columns": [
            "RecID", "UID", "Store", "Location", "SKU", "[Product Name]", "IMEI1", "IMEI2", "ICCID",
            "[Serial Type]", "Quantity", "[Catalog Cost]", "[AR Cost]", "[Total Cost]",
            "[Inventory Status]", "Vendor", "UPC", "[Product Category]", "[Product Sub Category]",
            "[For Sale]", "[Do Not Order]", "EOL", "Isactive", "IsDeleted", "LastupdatedOn",
        ],
        "notes": (
            "Quantity, [Catalog Cost], [AR Cost], and [Total Cost] are nvarchar — wrap in "
            "TRY_CAST([Col] AS DECIMAL(18,2)). IMEI1/IMEI2/ICCID may be literal 'NA'. "
            "Filter Isactive = 1 AND IsDeleted = 0."
        ),
    },
    "dbo.AccessoryCount": {
        "description": (
            "Store accessory physical count & variance sheets (45 cols: CountSheet, Market, Location, UID, "
            "ProductSKU, BarCode, Count, InStock, Variance, VarianceType, Status, Units, Total). "
            "Sample Status='RUNNING', VarianceType='Variance'."
        ),
        "key_columns": [
            "ID", "CountSheet", "Market", "Location", "UID", "StoreID", "Weeks", "ProductSKU", "BarCode",
            "ProductName", "Count", "InStock", "Variance", "VarianceType", "Status", "Units", "Total",
            "RemainingStock", "QtyAvailable", "IsActive", "IsDeleted", "LastUpdatedOn",
        ],
        "notes": (
            "Count, InStock, Variance, Units, and Total are nvarchar — wrap in "
            "TRY_CAST([Col] AS DECIMAL(18,2)). Filter IsActive = 1 AND IsDeleted = 0."
        ),
    },
    "dbo.ProductPricing": {
        "description": "SKU pricing lookup table (4 cols: RowLabels, SKU, AR_Cost, Selling_Price).",
        "key_columns": ["RowLabels", "SKU", "AR_Cost", "Selling_Price"],
        "notes": "Native decimal columns (AR_Cost, Selling_Price). No IsActive/IsDeleted columns.",
    },
    "dbo.StoreActualHours": {
        "description": "Actual worked store employee hours (Regular, OT, Other, PayPeriod, MissedPunches).",
        "key_columns": ["RecID", "BudgetCalendarID", "StoreID", "EmpID", "Regular", "OT", "Other", "PayPeriod", "MissedPunches", "IsActive", "IsDeleted", "LastUpdatedOn"],
        "notes": "Regular, OT, and Other are native float. Join dbo.StoreBudgetHours on StoreID + BudgetCalendarID. Filter IsActive = 1 AND IsDeleted = 0.",
    },
    "dbo.StoreBudgetHours": {
        "description": "Store budgeted hours by BudgetCalendarID and StoreID (BudgetHr).",
        "key_columns": ["RecID", "BudgetCalendarID", "StoreID", "BudgetHr", "IsActive", "IsDeleted", "LastUpdatedOn"],
        "notes": "BudgetHr is native float. Filter IsActive = 1 AND IsDeleted = 0.",
    },
    "dbo.StoreScheduleHours": {
        "description": "Store scheduled employee hours by StoreID, EmpID, BudgetCalendarID, and PayPeriod.",
        "key_columns": ["RecID", "BudgetCalendarID", "StoreID", "EmpID", "ScheduleHrs", "PayPeriod", "IsActive", "IsDeleted", "LastUpdatedOn"],
        "notes": "ScheduleHrs is native float. Filter IsActive = 1 AND IsDeleted = 0.",
    },
    "dbo.OverTimeRequestNew": {
        "description": "RESTRICTED (lead/admin) employee overtime requests (StartDate, EndDate, TotalHours, WeeklyBudgetHours, Reason).",
        "key_columns": ["RecID", "ProfileID", "EmpID", "StartDate", "EndDate", "StartTime", "EndTime", "TotalHours", "WeeklyBudgetHours", "Reason", "IsActive", "IsDeleted", "LastUpdatedOn"],
        "notes": "TotalHours is nvarchar (use TRY_CAST). StartDate/EndDate are native date. Filter IsActive = 1 AND IsDeleted = 0.",
    },
    "dbo.TimeCorrection": {
        "description": "RESTRICTED (lead/admin) time correction/punch edit requests (CheckIn, CheckOut, TotalHours, Date, StatusID, StoreID, TM/TC/HR comments).",
        "key_columns": ["RecID", "UserID", "EmpID", "Nature", "CheckIn", "CheckOut", "TotalHours", "Reason", "Date", "StatusID", "StoreID", "TMFlag", "TCFlag", "HRFlag", "IsActive", "IsDeleted", "LastUpdatedOn"],
        "notes": "TotalHours is native float. Date is native date. Filter IsActive = 1 AND IsDeleted = 0.",
    },
    "dbo.vw_SSV2_Requests": {
        "description": "SSV2 helpdesk/support request tickets (ticket Token number, DomainID, StoreID, RequesterUserID, StatusID, StatusComment, SubmittedDate, LastStatusDate).",
        "key_columns": ["ProfileID", "Token", "DomainID", "ActualDomain", "StoreID", "RequesterUserID", "StatusID", "StatusComment", "SubmittedDate", "LastStatusDate"],
        "notes": "Token is a support ticket number (not an auth secret). Join dbo.vw_SSV2_Statuses on StatusID for StatusName (e.g. 'Pending').",
    },
    "dbo.vw_SSV2_Statuses": {
        "description": "Lookup view mapping StatusID to human-readable StatusName (e.g., 'Pending') and DomainID.",
        "key_columns": ["StatusID", "StatusName", "DomainID", "IsActive"],
        "notes": "Filter IsActive = 1.",
    },
    "dbo.Complaints": {
        "description": "Customer/store complaint tickets (ticket Token, TypeID, UserID, MarketID, StoreID, IssueDesc, StatusID, DomainID, ProcessedBy).",
        "key_columns": ["ID", "Token", "TypeID", "UserID", "MarketID", "StoreID", "IssueDesc", "StatusID", "DomainID", "ProcessedBy", "IsActive", "IsDeleted", "LastUpdatedOn"],
        "notes": "Token is a ticket number. Filter IsActive = 1 AND IsDeleted = 0.",
    },
    "dbo.HDRequestProfile": {
        "description": "Helpdesk request profile records (ticket Token, UserID, StoreID, DomainID, StatusID, StatusComment, RespondedByID).",
        "key_columns": ["RecID", "Token", "UserID", "StoreID", "DomainID", "StatusID", "StatusComment", "RespondedByID", "IsActive", "IsDeleted", "LastUpdatedOn"],
        "notes": "Token is a ticket number. Filter IsActive = 1 AND IsDeleted = 0.",
    },
    "dbo.UtilitiesBillingLog": {
        "description": (
            "Store utility billing & payment log (48 cols: StoreUID, Utility, Vendor Code, Due Date, "
            "Current Due Amount, Total Current Bill Amount, Current Usage, Current Rate, IsAutoPay, "
            "PenaltyCharges, PaymentStatus, ApprovalStatus, PaymentAmount, PaymentDate)."
        ),
        "key_columns": [
            "RecID", "UtlityRecID", "StoreUID", "Utility", "[Vendor Code]", "[Extracting Date]",
            "[Generation Date]", "[Due Date]", "[Current Due Amount]", "[Total Current Bill Amount]",
            "[Current Usage]", "[Current Rate]", "IsAutoPay", "PenaltyCharges", "InvoiceStatus",
            "PaymentStatus", "ApprovalStatus", "PaymentAmount", "PaymentDate", "Isactive", "IsDeleted", "LastupdatedOn",
        ],
        "notes": (
            "ALL amount/usage/rate columns are nvarchar — wrap in TRY_CAST([Col] AS DECIMAL(18,2)). "
            "Prefer InvoiceStatus over [Invoice status]. Filter Isactive = 1 AND IsDeleted = 0."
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
                if obj in OPS_UPDATES:
                    entry.update(OPS_UPDATES[obj])
                    updated.append(obj)
    CATALOG_PATH.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=1000),
        encoding="utf-8",
    )
    print(f"[PASS] Enriched {len(updated)}/13 ops tables: {', '.join(updated)}")


if __name__ == "__main__":
    main()
