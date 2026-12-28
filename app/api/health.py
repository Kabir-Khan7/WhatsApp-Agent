from fastapi import APIRouter
import httpx
from app.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    settings = get_settings()
    waha_status = "unreachable"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(
                f"{settings.waha_base_url}/api/sessions",
                headers={"X-Api-Key": settings.waha_api_key},
            )
            waha_status = "ok" if resp.status_code == 200 else f"http_{resp.status_code}"
    except Exception:
        pass

    return {
        "status": "ok",
        "env": settings.app_env,
        "waha": waha_status,
        "mis_api_configured": bool(settings.mis_api_base_url),
        "gemini_configured": bool(
            settings.gemini_api_key
            and settings.gemini_api_key != "change-me-your-gemini-api-key"
        ),
    }
