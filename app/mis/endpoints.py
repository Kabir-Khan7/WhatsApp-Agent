from typing import Literal
from pydantic import BaseModel, Field


class ParamSpec(BaseModel):
    name: str
    description: str
    param_type: Literal["string", "integer"] = "string"
    required: bool = False
    clarification_options: list[str] = Field(default_factory=list)


class MisEndpoint(BaseModel):
    name: str
    method: Literal["GET"] = "GET"
    path: str
    description: str
    required_scope: str
    enabled: bool = True
    params: list[ParamSpec] = Field(default_factory=list)


MIS_ENDPOINTS: dict[str, MisEndpoint] = {
    "stores_lookup": MisEndpoint(
        name="stores_lookup",
        method="GET",
        path="/api/callingtree/stores",
        description=(
            "Search or list company stores (389 total) with region, market, address, "
            "phone, opening hours, timezone (ETZ/CTZ/MTZ/PTZ), HRGroup, OPSGroup, Area, "
            "store leadership (SSM, SEM, SD, HRM, RSM, CM), tier, and HIT store status. "
            "All parameters are optional; leave blank to list all stores."
        ),
        required_scope="stores:read",
        enabled=True,
        params=[
            ParamSpec(
                name="store_query",
                description="Store name, StoreUID, street address, or RQFullName to match (exact Store name prioritized).",
            ),
            ParamSpec(
                name="region",
                description="Region name to filter by (e.g., 'Arkansas & Mid-South').",
            ),
            ParamSpec(
                name="market",
                description="MarketName to filter by (e.g., 'Chattanooga / Knoxville').",
            ),
            ParamSpec(
                name="manager_query",
                description="Name of SSM, SEM, SD, HRM, RSM, SRSM, TM, or Loss Prevention contact.",
            ),
            ParamSpec(
                name="tier",
                description="Store tier (e.g., 'Regular', 'Focus', 'Battleship', 'Flagship').",
            ),
            ParamSpec(
                name="hit_status",
                description="Filter by HitStoreStatus ('Yes' or 'No').",
            ),
            ParamSpec(
                name="timezone",
                description="Store TimeZone code to filter by (e.g., 'ETZ', 'CTZ', 'MTZ', 'PTZ').",
            ),
            ParamSpec(
                name="hr_group",
                description="HRGroup code to filter by (e.g., 'HR1').",
            ),
            ParamSpec(
                name="ops_group",
                description="OPSGroup code to filter by (e.g., 'OPS1', 'OPS2').",
            ),
            ParamSpec(
                name="area",
                description="Store Area label to filter by (e.g., 'Open Area').",
            ),
        ],
    ),
    "employees_lookup": MisEndpoint(
        name="employees_lookup",
        method="GET",
        path="/api/callingtree/users",
        description=(
            "Search or list employees / calling-tree users (1,172 total) with name, "
            "email, store name, StoreUID, market, tier, EmployeeID, SystemID, role, "
            "and hire date. All parameters are optional; leave blank to list all employees."
        ),
        required_scope="users:read",
        enabled=True,
        params=[
            ParamSpec(
                name="query",
                description="Employee name, email, EmployeeID, or SystemID (partial match allowed).",
            ),
            ParamSpec(
                name="store_query",
                description="StoreName or StoreUID to list employees assigned to that store.",
            ),
            ParamSpec(
                name="market",
                description="Market name to filter by (e.g., 'Michigan').",
            ),
            ParamSpec(
                name="role",
                description="Role or title to filter by (e.g., 'RSM', 'Retail Store Manager').",
            ),
        ],
    ),
}


def get_enabled_endpoints() -> dict[str, MisEndpoint]:
    return {name: ep for name, ep in MIS_ENDPOINTS.items() if ep.enabled}


def get_endpoint(name: str) -> MisEndpoint | None:
    ep = MIS_ENDPOINTS.get(name)
    return ep if ep and ep.enabled else None
