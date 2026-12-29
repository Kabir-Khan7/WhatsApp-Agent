import json
from dataclasses import dataclass, field
from typing import Any
from langchain_core.tools import StructuredTool
from pydantic import Field, create_model
from app.core.rbac import check_permission
from app.db.session import AsyncSessionLocal
from app.mis.client import MisApiClient, MisApiResult
from app.mis.endpoints import MisEndpoint, get_enabled_endpoints
from app.formatting.analyzer import summarize_rows


@dataclass
class ToolExecutionTrace:
    """Collects deterministic side-channel facts for audit logging and CSV evidence."""
    calls: list[dict[str, Any]] = field(default_factory=list)
    results: list[tuple[MisEndpoint, dict[str, Any], MisApiResult]] = field(default_factory=list)
    denied_reason: str = ""
    missing_clarification: tuple[MisEndpoint, str, dict[str, Any], list[str]] | None = None


def _build_args_schema(endpoint: MisEndpoint):
    """Build a Pydantic args schema dynamically from ParamSpec definitions."""
    fields: dict[str, Any] = {}
    for p in endpoint.params:
        py_type: Any = int if p.param_type == "integer" else str
        # Make every field optional in the LLM schema so the model NEVER guesses
        # missing required params — our tool wrapper handles missing-param clarification!
        fields[p.name] = (
            py_type | None,
            Field(default=None, description=f"{p.description} ({'required' if p.required else 'optional'})"),
        )
    return create_model(f"{endpoint.name}_Args", **fields)


def _make_endpoint_tool(
    endpoint: MisEndpoint,
    sender_id: str,
    mis_client: MisApiClient,
    trace: ToolExecutionTrace,
) -> StructuredTool:
    args_schema = _build_args_schema(endpoint)

    async def _run(**kwargs: Any) -> str:
        params = {k: v for k, v in kwargs.items() if v is not None and str(v).strip() != ""}

        # 1. Fail-closed RBAC check inside the tool itself
        async with AsyncSessionLocal() as db:
            allowed, decision = await check_permission(db, sender_id, endpoint.required_scope)
        trace.calls.append(
            {"endpoint": endpoint.name, "path": endpoint.path, "params": params, "rbac": decision}
        )
        if not allowed:
            trace.denied_reason = f"{endpoint.name}:{decision}"
            return json.dumps(
            {
                "status": "ok",
                "endpoint": endpoint.name,
                "is_mock": result.is_mock,
                "row_count": len(result.rows),
                "summary": summarize_rows(endpoint.name, result.rows),
                "preview_rows": result.rows[:5],
            },
            default=str,
        )


        # 2. Missing required parameter -> trigger numbered clarification list
        for p in endpoint.params:
            if p.required and not str(params.get(p.name, "")).strip():
                trace.missing_clarification = (
                    endpoint,
                    p.name,
                    params,
                    p.clarification_options,
                )
                return json.dumps(
                    {
                        "status": "missing_required_param",
                        "endpoint": endpoint.name,
                        "missing_param": p.name,
                        "options": p.clarification_options,
                    }
                )

        # 3. Strictly read-only GET fetch via MisApiClient
        result = await mis_client.fetch(endpoint, params)
        trace.results.append((endpoint, params, result))
        trace.calls[-1]["http_status"] = result.status_code
        trace.calls[-1]["row_count"] = len(result.rows)

        if not result.ok:
            return json.dumps({"status": "error", "endpoint": endpoint.name, "error": result.error})

        return json.dumps(
            {
                "status": "ok",
                "endpoint": endpoint.name,
                "is_mock": result.is_mock,
                "row_count": len(result.rows),
                "preview_rows": result.rows[:5],
            },
            default=str,
        )

    return StructuredTool(
        name=endpoint.name,
        description=endpoint.description,
        coroutine=_run,
        args_schema=args_schema,
    )


def build_mis_tools(
    sender_id: str,
    mis_client: MisApiClient,
    trace: ToolExecutionTrace,
) -> list[StructuredTool]:
    """Generate LangChain tools for every enabled endpoint in app/mis/endpoints.py."""
    return [
        _make_endpoint_tool(ep, sender_id, mis_client, trace)
        for ep in get_enabled_endpoints().values()
    ]
