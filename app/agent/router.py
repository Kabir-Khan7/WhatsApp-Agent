import logging
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.agent.llm_factory import build_chat_model

logger = logging.getLogger("app.agent.router")

DomainName = Literal["stores", "employees", "sql", "sops", "chat", "out_of_scope"]

DOMAIN_TO_TOOLS: dict[str, list[str]] = {
    "stores": ["stores_lookup"],
    "employees": ["employees_lookup"],
}


class RouteDecision(BaseModel):
    domains: list[DomainName] = Field(
        description=(
            "One or more domains needed to answer the user message. "
            "Use ['stores'] for store directory counts, timings, timezone, region, market, tier, HIT status, or store leadership (SD/RSM/SSM/SEM/HRM). "
            "Use ['employees'] for individual people, staff lists, emails, EmployeeID, SystemID, roles, or hire dates. "
            "Use both ['stores', 'employees'] only for compound questions asking about BOTH. "
            "Use ['sql'] for MobilelinkDB analytics/reports (and follow-ups to previous MobilelinkDB results): sales/PDR/MTDPDR/YTDPDR, GP/gross profit, VRR/rebates/chargebacks, KPIs/activations/NPS, inventory/IMEI/SKU/accessory counts/product pricing, utility bills, actual/budget/schedule hours/overtime/attendance/time corrections, SSV2 tickets/complaints/helpdesk requests, or commissions. "
            "Use ['sops'] for how-to questions, policies, CSV export instructions, what reports this bot supports, or SSV2 process questions. "
            "Use ['chat'] for pure greetings/thanks with no data or how-to question. "
            "Use ['out_of_scope'] for IT help, WiFi, printer fixes, or unrelated questions."
        )
    )
    reason: str = Field(description="Short 1-sentence reason for the routing decision.")


async def route_query(user_text: str, context_hint: str = "") -> RouteDecision:
    """Classify the user's message using optional quoted/recent chat context."""
    llm = build_chat_model().with_structured_output(RouteDecision)
    human_content = (
        f"CONTEXT (quoted message / recent turns):\n{context_hint}\n\nUSER MESSAGE:\n{user_text}"
        if context_hint
        else user_text
    )
    decision = await llm.ainvoke(
        [
            SystemMessage(
                content=(
                    "You are the routing gatekeeper for an MIS Support WhatsApp Agent.\n"
                    "Choose the minimal domain(s) needed to answer the user.\n"
                    "- 'stores': store directory counts, store names/UIDs, addresses, timings, TimeZone (ETZ/CTZ/MTZ/PTZ), "
                    "region, market, tier, HitStoreStatus, HRGroup, OPSGroup, Area, or who is the SD/RSM/SSM/SEM/HRM of a store.\n"
                    "- 'employees': employee/user lists, person lookup, email, EmployeeID, SystemID, Role, LevelUpRole, HireDate.\n"
                    "- 'sql': MobilelinkDB database reports & analytics NOT covered by stores/employees (GP/gross profit, PDR/sales, "
                    "VRR/rebates/chargebacks, KPIs/activations/NPS, inventory/IMEI/SKU/accessory count/pricing, utility billing, "
                    "store actual/budget/schedule hours, overtime/attendance/time corrections, SSV2/complaints/helpdesk tickets, commissions, "
                    "active store counts grouped by region/market from SQL, or follow-ups to a quoted MobilelinkDB answer).\n"
                    "- 'sops': how-to guides, department policies, what this bot can do, or SSV2 submission/tracking rules.\n"
                    "- 'chat': greetings or casual messages with no MIS data request (hello, salam, thanks).\n"
                    "- 'out_of_scope': IT fixes, WiFi/hardware help, or unrelated non-MIS questions.\n"
                    "If a message has a greeting PLUS a data question (e.g. 'Salam, how many stores in ETZ?'), "
                    "route to the data domain (['stores']), NOT ['chat']."
                )
            ),
            HumanMessage(content=human_content),
        ]
    )
    logger.info("router -> domains=%s reason=%s", decision.domains, decision.reason)
    return decision
