import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any
import httpx
from app.config import get_settings
from app.mis.endpoints import MisEndpoint

logger = logging.getLogger("app.mis.client")


@dataclass
class MisApiResult:
    ok: bool
    endpoint_name: str
    endpoint_path: str
    status_code: int | None = None
    rows: list[dict[str, Any]] = field(default_factory=list)
    raw_data: Any = None
    is_mock: bool = False
    error: str = ""


def _extract_rows(payload: Any) -> list[dict[str, Any]]:
    """Normalize common REST JSON shapes into a flat list of row dicts."""
    if isinstance(payload, list):
        return [r for r in payload if isinstance(r, dict)]
    if isinstance(payload, dict):
        for key in ("data", "rows", "items", "results", "records"):
            if isinstance(payload.get(key), list):
                return [r for r in payload[key] if isinstance(r, dict)]
        return [payload]
    return []


def _mock_response(endpoint: MisEndpoint, params: dict[str, Any]) -> MisApiResult:
    """Realistic structured mock data used only when MIS_API_BASE_URL is empty."""
    if endpoint.name == "daily_sales_summary":
        period = str(params.get("period", "today"))
        branch = str(params.get("branch", "all"))
        # Return 14 rows so we can also test the large-result evidence CSV flow
        rows = [
            {
                "date": f"2026-12-{day:02d}",
                "branch": branch if branch != "all" else f"BR-{(day % 3) + 1:02d}",
                "orders": 40 + day * 3,
                "gross_sales_pkr": 125000 + day * 8500,
                "returns_pkr": 2500 + (day % 4) * 500,
            }
            for day in range(1, 15)
        ]
        if period.lower() in {"today", "yesterday"}:
            rows = rows[-2:]
        return MisApiResult(
            ok=True,
            endpoint_name=endpoint.name,
            endpoint_path=endpoint.path,
            status_code=200,
            rows=rows,
            raw_data={"period": period, "branch": branch, "data": rows},
            is_mock=True,
        )

    if endpoint.name == "record_lookup":
        ref = str(params.get("reference_id", "INV-000"))
        row = {
            "reference_id": ref,
            "status": "POSTED",
            "customer": "Sample Client Ltd",
            "amount_pkr": 48200,
            "updated_at": "2026-12-28 18:10:00",
        }
        return MisApiResult(
            ok=True,
            endpoint_name=endpoint.name,
            endpoint_path=endpoint.path,
            status_code=200,
            rows=[row],
            raw_data=row,
            is_mock=True,
        )

    return MisApiResult(
        ok=False,
        endpoint_name=endpoint.name,
        endpoint_path=endpoint.path,
        error="no_mock_defined_for_endpoint",
        is_mock=True,
    )


class MisApiClient:
    """Strict read-only (GET only) async HTTP client for the MIS API."""

    def __init__(self, max_retries: int = 2) -> None:
        self.max_retries = max_retries

    async def fetch(self, endpoint: MisEndpoint, params: dict[str, Any]) -> MisApiResult:
        settings = get_settings()

        if endpoint.method != "GET":
            return MisApiResult(
                ok=False,
                endpoint_name=endpoint.name,
                endpoint_path=endpoint.path,
                error="read_only_violation",
            )

        if not settings.mis_api_base_url.strip():
            logger.info("MIS_API_BASE_URL not set; using mock data for %s", endpoint.name)
            return _mock_response(endpoint, params)

        url = f"{settings.mis_api_base_url.rstrip('/')}/{endpoint.path.lstrip('/')}"
        headers: dict[str, str] = {"Accept": "application/json"}
        if settings.mis_api_read_key:
            headers["Authorization"] = f"Bearer {settings.mis_api_read_key}"

        last_error = ""
        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=settings.mis_api_timeout_seconds) as client:
                    resp = await client.get(url, params=params, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    return MisApiResult(
                        ok=True,
                        endpoint_name=endpoint.name,
                        endpoint_path=endpoint.path,
                        status_code=200,
                        rows=_extract_rows(data),
                        raw_data=data,
                    )
                if 400 <= resp.status_code < 500:
                    return MisApiResult(
                        ok=False,
                        endpoint_name=endpoint.name,
                        endpoint_path=endpoint.path,
                        status_code=resp.status_code,
                        error=f"mis_http_{resp.status_code}",
                    )
                last_error = f"mis_http_{resp.status_code}"
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = f"{type(exc).__name__}"

            if attempt < self.max_retries:
                await asyncio.sleep(0.5 * (2 ** attempt))

        return MisApiResult(
            ok=False,
            endpoint_name=endpoint.name,
            endpoint_path=endpoint.path,
            error=last_error or "mis_request_failed",
        )
