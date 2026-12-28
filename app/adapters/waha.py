import logging
import httpx
from app.config import get_settings

logger = logging.getLogger("app.adapters.waha")


class WahaClient:
    """Thin async adapter around WAHA Core REST API."""

    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.waha_base_url.rstrip("/")
        self.session = settings.waha_session
        self.headers = {
            "X-Api-Key": settings.waha_api_key,
            "Content-Type": "application/json",
        }

    async def send_text_reply(
        self,
        chat_id: str,
        text: str,
        reply_to: str | None = None,
    ) -> dict:
        payload: dict = {
            "session": self.session,
            "chatId": chat_id,
            "text": text,
        }
        if reply_to:
            payload["reply_to"] = reply_to

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{self.base_url}/api/sendText",
                headers=self.headers,
                json=payload,
            )
            resp.raise_for_status()
            return resp.json()

    async def send_file_reply(
        self,
        chat_id: str,
        filename: str,
        data_base64: str,
        caption: str = "",
        mimetype: str = "text/csv",
        reply_to: str | None = None,
    ) -> dict:
        payload: dict = {
            "session": self.session,
            "chatId": chat_id,
            "file": {
                "mimetype": mimetype,
                "filename": filename,
                "data": data_base64,
            },
            "caption": caption,
        }
        if reply_to:
            payload["reply_to"] = reply_to

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{self.base_url}/api/sendFile",
                headers=self.headers,
                json=payload,
            )
            resp.raise_for_status()
            return resp.json()
