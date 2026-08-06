from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, Response

from instagram_auto_reply.config import Settings, get_settings
from instagram_auto_reply.graph import GraphClient
from instagram_auto_reply.webhook import iter_incoming_dms, should_auto_reply

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Instagram DM Auto-Reply", version="0.1.0")
    app.state.settings = settings

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/webhook")
    async def verify_webhook(
        hub_mode: str | None = Query(None, alias="hub.mode"),
        hub_verify_token: str | None = Query(None, alias="hub.verify_token"),
        hub_challenge: str | None = Query(None, alias="hub.challenge"),
    ) -> Response:
        """Meta webhook verification handshake."""
        if hub_mode == "subscribe" and hub_verify_token == settings.verify_token:
            logger.info("Webhook verified")
            return Response(content=hub_challenge or "", media_type="text/plain")
        logger.warning("Webhook verification failed (mode=%s)", hub_mode)
        raise HTTPException(status_code=403, detail="Verification failed")

    @app.post("/webhook")
    async def receive_webhook(request: Request) -> dict[str, str]:
        """Receive Instagram messaging events and auto-reply."""
        payload: dict[str, Any] = await request.json()
        logger.debug("Webhook payload: %s", payload)

        replied = 0
        async with GraphClient(settings) as graph:
            for dm in iter_incoming_dms(payload):
                if not should_auto_reply(dm):
                    logger.info("Skip event from %s (echo=%s mid=%s)", dm.sender_id, dm.is_echo, dm.mid)
                    continue
                logger.info("Inbound DM from %s text=%r", dm.sender_id, dm.text)
                try:
                    await graph.send_text(dm.sender_id, settings.auto_reply_text)
                    replied += 1
                except Exception:
                    logger.exception("Failed to auto-reply to %s", dm.sender_id)

        # Always 200 quickly so Meta does not retry aggressively.
        return {"status": "ok", "replied": str(replied)}

    return app


def main() -> None:
    import uvicorn

    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if not settings.page_access_token:
        logger.warning("PAGE_ACCESS_TOKEN is empty — webhook will accept events but cannot reply")
    if settings.verify_token in ("", "change-me", "change-me-to-a-long-random-string"):
        logger.warning("VERIFY_TOKEN is still the default — set a strong random value in .env")

    uvicorn.run(
        "instagram_auto_reply.main:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
