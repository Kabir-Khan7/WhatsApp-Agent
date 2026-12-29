import logging
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.agent.llm_factory import build_chat_model

logger = logging.getLogger("app.agent.router")

DomainName = Literal["stores", "employees", "chat", "out_of_scope"]

# Map each logical domain to the exact endpoint name(s) in app/mis/endpoints.py
DOMAIN_TO_TOOLS: dict[str, list[str]] = {
    "stores": ["stores_lookup"],
    "employees": ["employees_lookup"],
    # Add future domains here, e.g.:
    # "sales_gp": ["gp_report"],
}


class RouteDecision(BaseModel):
    domains: list[DomainName] = Field(
        description=(
            "One or more domains needed to answer the user message. "
            "Use ['stores'] for store counts, store details, timings, timezone, region, market, tier, HIT status, or store leadership (SD/RSM/SSM/SEM/HRM). "
            "Use ['employees'] for individual people, staff lists, emails, EmployeeID, SystemID, roles, or hire dates. "
            "Use both ['stores', 'employees'] only for compound questions asking about BOTH. "
            "Use ['chat'] for pure greetings/thanks with no data question. "
            "Use ['out_of_scope'] for IT help, payroll, WiFi, or reports not listed above."
        )
    )
    reason: str = Field(description="Short 1-sentence reason for the routing decision.")


async def route_query(user_text: str) -> RouteDecision:
    """Classify the user's message so the controller only binds relevant tools."""
    llm = build_chat_model().with_structured_output(RouteDecision)
    decision = await llm.ainvoke(
        [
            SystemMessage(
                content=(
                    "You are the routing gatekeeper for an MIS Support WhatsApp Agent.\n"
                    "Choose the minimal domain(s) needed to answer the user.\n"
                    "- 'stores': store counts, store names/UIDs, addresses, timings, TimeZone (ETZ/CTZ/MTZ/PTZ), "
                    "region, market, tier, HitStoreStatus, HRGroup, OPSGroup, Area, or who is the SD/RSM/SSM/SEM/HRM of a store.\n"
                    "- 'employees': employee/user lists, person lookup, email, EmployeeID, SystemID, Role, LevelUpRole, HireDate.\n"
                    "- 'chat': greetings or casual messages with no MIS data request (hello, salam, thanks).\n"
                    "- 'out_of_scope': anything not covered by stores or employees.\n"
                    "If a message has a greeting PLUS a data question (e.g. 'Salam, how many stores in ETZ?'), "
                    "route to the data domain (['stores']), NOT ['chat']."
                )
            ),
            HumanMessage(content=user_text),
        ]
    )
    logger.info("router -> domains=%s reason=%s", decision.domains, decision.reason)
    return decision
