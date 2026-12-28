from typing import Literal
from pydantic import BaseModel, Field


class ParamSpec(BaseModel):
    """Describes one query parameter an MIS endpoint accepts."""
    name: str
    description: str
    param_type: Literal["string", "date", "integer"] = "string"
    required: bool = True
    clarification_options: list[str] = Field(default_factory=list)


class MisEndpoint(BaseModel):
    """Single source of truth for one read-only MIS API endpoint."""
    name: str                     # Internal intent/tool name
    path: str                     # Relative path appended to MIS_API_BASE_URL
    method: Literal["GET"] = "GET"  # Enforced read-only
    description: str              # Used by Gemini to match user queries
    required_scope: str           # RBAC scope needed by sender phone number
    params: list[ParamSpec] = Field(default_factory=list)
    enabled: bool = True          # Flip to False to disable without deleting


# ---------------------------------------------------------------------------
# EDIT ONLY THIS LIST when you add, update, or remove MIS API endpoints.
# Replace these 2 sample entries with your real endpoints when ready.
# ---------------------------------------------------------------------------
MIS_ENDPOINTS: dict[str, MisEndpoint] = {
    "daily_sales_summary": MisEndpoint(
        name="daily_sales_summary",
        path="/api/v1/reports/daily-sales",
        description="Get daily sales totals and transaction counts for a given period and optional branch.",
        required_scope="sales:read",
        params=[
            ParamSpec(
                name="period",
                description="Date or range to query (e.g., 2026-12-24, today, yesterday, this_week).",
                param_type="string",
                required=True,
                clarification_options=["Today", "Yesterday", "This week", "Last month"],
            ),
            ParamSpec(
                name="branch",
                description="Branch code or name. Use 'all' for consolidated totals.",
                param_type="string",
                required=False,
                clarification_options=["All branches", "Head Office", "Karachi Main"],
            ),
        ],
    ),
    "record_lookup": MisEndpoint(
        name="record_lookup",
        path="/api/v1/records/lookup",
        description="Look up the current status and details of a specific invoice, order, or ticket ID.",
        required_scope="records:read",
        params=[
            ParamSpec(
                name="reference_id",
                description="Exact invoice, order, or ticket reference number.",
                param_type="string",
                required=True,
            ),
        ],
    ),
}


def get_enabled_endpoints() -> dict[str, MisEndpoint]:
    return {name: ep for name, ep in MIS_ENDPOINTS.items() if ep.enabled}


def get_endpoint(name: str) -> MisEndpoint | None:
    ep = MIS_ENDPOINTS.get(name)
    return ep if ep and ep.enabled else None
