import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.config import get_settings
from app.mis.endpoints import MisEndpoint

logger = logging.getLogger(__name__)

# Fields that must NEVER reach the LLM prompt or WhatsApp CSV exports
REDACTED_STORE_FIELDS = {
    "EmaintPassword",
    "EmaintID",
    "EkeyName",
    "EKeybackedupDate",
}


class MisApiError(RuntimeError):
    pass


@dataclass
class MisApiResult:
    ok: bool
    status_code: int
    endpoint_name: str = ""
    rows: list[dict[str, Any]] = field(default_factory=list)
    error: str = ""
    is_mock: bool = False
    latency_ms: int = 0


class MisApiClient:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._token: str | None = None
        self._token_expires_at: float = 0.0
        self._token_lock = asyncio.Lock()

    async def _get_token(self, client: httpx.AsyncClient, force_refresh: bool = False) -> str:
        async with self._token_lock:
            now = time.monotonic()
            if not force_refresh and self._token and now < self._token_expires_at:
                return self._token

            base_url = self._settings.mis_api_base_url.rstrip("/")
            token_url = f"{base_url}{self._settings.MIS_API_TOKEN_PATH}"
            resp = await client.post(
                token_url,
                json={
                    "UserID": self._settings.MIS_API_USER_ID,
                    "Password": self._settings.MIS_API_PASSWORD,
                },
            )
            resp.raise_for_status()
            payload = resp.json()

            token = payload.get("Token") if isinstance(payload, dict) else None
            if not token:
                raise MisApiError(f"Token response missing 'Token' field: {list(payload.keys())}")

            expires_in = float(payload.get("ExpiresIn") or 3600)
            self._token = token
            self._token_expires_at = time.monotonic() + max(expires_in - 60.0, 30.0)
            logger.info("Refreshed MIS Bearer token (ttl=%.0fs)", expires_in)
            return token

    async def _get_json(self, path: str) -> tuple[int, Any]:
        base_url = self._settings.mis_api_base_url.rstrip("/")
        url = f"{base_url}{path}"
        timeout = float(self._settings.mis_api_timeout_seconds)

        async with httpx.AsyncClient(timeout=timeout) as client:
            for attempt in range(2):
                token = await self._get_token(client, force_refresh=(attempt > 0))
                resp = await client.get(url, headers={"Authorization": f"Bearer {token}"})
                if resp.status_code == 401 and attempt == 0:
                    logger.warning("MIS API returned 401; refreshing token and retrying once")
                    continue
                resp.raise_for_status()
                return resp.status_code, resp.json()

        raise MisApiError(f"Failed to fetch {path} after token refresh")

    async def fetch(
        self, endpoint: MisEndpoint, params: dict[str, Any] | None = None
    ) -> MisApiResult:
        if endpoint.method != "GET":
            return MisApiResult(
                ok=False,
                status_code=405,
                endpoint_name=endpoint.name,
                error=f"Read-only guard blocked {endpoint.method} on {endpoint.name}",
            )

        if not self._settings.mis_api_base_url:
            logger.warning("mis_api_base_url not set; returning empty list for %s", endpoint.name)
            return MisApiResult(
                ok=True,
                status_code=200,
                endpoint_name=endpoint.name,
                rows=[],
                is_mock=True,
            )

        started = time.monotonic()
        try:
            status_code, raw = await self._get_json(endpoint.path)
            rows = raw if isinstance(raw, list) else raw.get("data", []) if isinstance(raw, dict) else []
            cleaned = self._sanitize_rows(endpoint.name, rows)
            filtered = self._filter_rows(endpoint.name, cleaned, params or {})
            latency_ms = int((time.monotonic() - started) * 1000)
            return MisApiResult(
                ok=True,
                status_code=status_code,
                endpoint_name=endpoint.name,
                rows=filtered,
                is_mock=False,
                latency_ms=latency_ms,
            )
        except httpx.HTTPStatusError as exc:
            latency_ms = int((time.monotonic() - started) * 1000)
            return MisApiResult(
                ok=False,
                status_code=exc.response.status_code,
                endpoint_name=endpoint.name,
                error=f"HTTP {exc.response.status_code}: {exc.response.text[:200]}",
                latency_ms=latency_ms,
            )
        except Exception as exc:
            latency_ms = int((time.monotonic() - started) * 1000)
            return MisApiResult(
                ok=False,
                status_code=0,
                endpoint_name=endpoint.name,
                error=str(exc),
                latency_ms=latency_ms,
            )

    @staticmethod
    def _sanitize_rows(endpoint_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if endpoint_name != "stores_lookup":
            return rows
        cleaned: list[dict[str, Any]] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            item = {}
            for k, v in row.items():
                if k in REDACTED_STORE_FIELDS:
                    continue
                item[k] = v.strip() if isinstance(v, str) else v
            cleaned.append(item)
        return cleaned

    @staticmethod
    def _contains(row: dict[str, Any], fields: tuple[str, ...], needle: Any) -> bool:
        if needle is None or str(needle).strip() == "":
            return True
        q = str(needle).strip().lower()
        return any(q in str(row.get(f) or "").lower() for f in fields)

    @classmethod
    def _filter_rows(
        cls, endpoint_name: str, rows: list[dict[str, Any]], params: dict[str, Any]
    ) -> list[dict[str, Any]]:
        if not params:
            return rows

        result = rows
        if endpoint_name == "stores_lookup":
            if params.get("store_query"):
                sq = str(params["store_query"]).strip().lower()
                # Prioritize exact Store name or StoreUID match before partial/address match
                exact = [
                    r for r in result
                    if str(r.get("Store") or "").strip().lower() == sq
                    or str(r.get("StoreUID") or "").strip().lower() == sq
                ]
                result = exact if exact else [
                    r for r in result
                    if cls._contains(
                        r,
                        ("Store", "StoreUID", "StoreAddress", "RQFullName", "CMName"),
                        params["store_query"],
                    )
                ]
            if params.get("region"):
                result = [r for r in result if cls._contains(r, ("Region",), params["region"])]
            if params.get("market"):
                result = [r for r in result if cls._contains(r, ("MarketName",), params["market"])]
            if params.get("manager_query"):
                result = [
                    r for r in result
                    if cls._contains(
                        r,
                        (
                            "VPName", "SSMName", "MPOCName", "SEMName", "SSDName",
                            "SDName", "TMName", "HRM", "RSM", "RSM II",
                            "SRSMName", "LossPrevention", "StretchRole",
                        ),
                        params["manager_query"],
                    )
                ]
            if params.get("tier"):
                result = [r for r in result if cls._contains(r, ("Tier",), params["tier"])]
            if params.get("hit_status"):
                result = [r for r in result if cls._contains(r, ("HitStoreStatus",), params["hit_status"])]
            if params.get("timezone"):
                result = [r for r in result if cls._contains(r, ("TimeZone",), params["timezone"])]
            if params.get("hr_group"):
                result = [r for r in result if cls._contains(r, ("HRGroup",), params["hr_group"])]
            if params.get("ops_group"):
                result = [r for r in result if cls._contains(r, ("OPSGroup",), params["ops_group"])]
            if params.get("area"):
                result = [r for r in result if cls._contains(r, ("Area",), params["area"])]

        elif endpoint_name == "employees_lookup":
            if params.get("query"):
                result = [
                    r for r in result
                    if cls._contains(r, ("Name", "Email", "EmployeeID", "SystemID"), params["query"])
                ]
            if params.get("store_query"):
                result = [
                    r for r in result
                    if cls._contains(r, ("StoreName", "StoreUID"), params["store_query"])
                ]
            if params.get("market"):
                result = [r for r in result if cls._contains(r, ("Market",), params["market"])]
            if params.get("role"):
                result = [r for r in result if cls._contains(r, ("Role", "LevelUpRole"), params["role"])]

        return result
