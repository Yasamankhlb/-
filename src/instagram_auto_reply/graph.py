from __future__ import annotations

import logging
from typing import Any

import httpx

from instagram_auto_reply.config import Settings

logger = logging.getLogger(__name__)


class GraphClient:
    """Thin wrapper around Meta Graph API message send."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None):
        self._settings = settings
        self._client = client
        self._owns_client = client is None

    async def __aenter__(self) -> GraphClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None

    @property
    def _base(self) -> str:
        return f"https://graph.facebook.com/{self._settings.graph_api_version}"

    def _messages_url(self) -> str:
        # Prefer /{PAGE_ID}/messages when PAGE_ID is set; else /me/messages
        # (works with a Page Access Token scoped to that Page).
        target = self._settings.page_id.strip() or "me"
        return f"{self._base}/{target}/messages"

    async def send_text(self, recipient_id: str, text: str) -> dict[str, Any]:
        if not self._settings.page_access_token:
            raise ValueError("PAGE_ACCESS_TOKEN is required to send replies")
        if self._client is None:
            raise RuntimeError("GraphClient must be used as an async context manager")

        payload = {
            "recipient": {"id": recipient_id},
            "messaging_type": "RESPONSE",
            "message": {"text": text},
        }
        params = {"access_token": self._settings.page_access_token}
        response = await self._client.post(self._messages_url(), params=params, json=payload)
        data = response.json()
        if response.status_code >= 400:
            logger.error("Graph API send failed: %s %s", response.status_code, data)
            response.raise_for_status()
        logger.info("Sent auto-reply to %s (message_id=%s)", recipient_id, data.get("message_id"))
        return data
