from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient, MockTransport, Request, Response

from instagram_auto_reply.config import Settings
from instagram_auto_reply.graph import GraphClient
from instagram_auto_reply.main import create_app
from instagram_auto_reply.webhook import IncomingDM, iter_incoming_dms, should_auto_reply


def make_settings(**overrides) -> Settings:
    base = dict(
        meta_app_id="app",
        meta_app_secret="secret",
        page_access_token="PAGE_TOKEN",
        page_id="",
        verify_token="my-verify-token",
        auto_reply_text="سلام؛ به زودی به شما جواب خواهم داد",
        graph_api_version="v21.0",
    )
    base.update(overrides)
    return Settings(**base)


SAMPLE_INBOUND = {
    "object": "instagram",
    "entry": [
        {
            "id": "IG_BIZ_ID",
            "time": 1710000000,
            "messaging": [
                {
                    "sender": {"id": "USER_IGSID"},
                    "recipient": {"id": "IG_BIZ_ID"},
                    "timestamp": 1710000001,
                    "message": {"mid": "m.1", "text": "سلام"},
                }
            ],
        }
    ],
}

SAMPLE_ECHO = {
    "object": "instagram",
    "entry": [
        {
            "id": "IG_BIZ_ID",
            "time": 1710000000,
            "messaging": [
                {
                    "sender": {"id": "IG_BIZ_ID"},
                    "recipient": {"id": "USER_IGSID"},
                    "timestamp": 1710000002,
                    "message": {"mid": "m.2", "text": "auto", "is_echo": True},
                }
            ],
        }
    ],
}


def test_iter_inbound_dm():
    dms = list(iter_incoming_dms(SAMPLE_INBOUND))
    assert len(dms) == 1
    assert dms[0].sender_id == "USER_IGSID"
    assert dms[0].text == "سلام"
    assert dms[0].is_echo is False


def test_skip_echo():
    dms = list(iter_incoming_dms(SAMPLE_ECHO))
    assert len(dms) == 1
    assert should_auto_reply(dms[0]) is False


def test_should_auto_reply_requires_message():
    assert should_auto_reply(IncomingDM("a", "b", mid=None, text=None, is_echo=False)) is False
    assert should_auto_reply(IncomingDM("a", "b", mid="m", text=None, is_echo=False)) is True


def test_webhook_verification_ok():
    app = create_app(make_settings())
    client = TestClient(app)
    r = client.get(
        "/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "my-verify-token",
            "hub.challenge": "12345",
        },
    )
    assert r.status_code == 200
    assert r.text == "12345"


def test_webhook_verification_rejects_bad_token():
    app = create_app(make_settings())
    client = TestClient(app)
    r = client.get(
        "/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong",
            "hub.challenge": "12345",
        },
    )
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_graph_send_text_payload():
    captured: dict = {}

    def handler(request: Request) -> Response:
        captured["url"] = str(request.url)
        captured["json"] = request.read()
        return Response(json={"message_id": "mid.ok"}, status_code=200)

    transport = MockTransport(handler)
    settings = make_settings()
    async with AsyncClient(transport=transport) as http:
        async with GraphClient(settings, client=http) as graph:
            result = await graph.send_text("USER_IGSID", settings.auto_reply_text)

    assert result["message_id"] == "mid.ok"
    assert "access_token=PAGE_TOKEN" in captured["url"]
    assert "/me/messages" in captured["url"]
    body = captured["json"].decode()
    assert "USER_IGSID" in body
    assert "سلام" in body


@pytest.mark.asyncio
async def test_receive_webhook_sends_reply(monkeypatch):
    sent: list[tuple[str, str]] = []

    class FakeGraph:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        async def send_text(self, recipient_id: str, text: str):
            sent.append((recipient_id, text))
            return {"message_id": "x"}

    monkeypatch.setattr("instagram_auto_reply.main.GraphClient", FakeGraph)
    app = create_app(make_settings())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.post("/webhook", json=SAMPLE_INBOUND)
    assert r.status_code == 200
    assert sent == [("USER_IGSID", "سلام؛ به زودی به شما جواب خواهم داد")]


@pytest.mark.asyncio
async def test_receive_webhook_skips_echo(monkeypatch):
    sent: list = []

    class FakeGraph:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        async def send_text(self, recipient_id: str, text: str):
            sent.append((recipient_id, text))
            return {"message_id": "x"}

    monkeypatch.setattr("instagram_auto_reply.main.GraphClient", FakeGraph)
    app = create_app(make_settings())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.post("/webhook", json=SAMPLE_ECHO)
    assert r.status_code == 200
    assert sent == []
