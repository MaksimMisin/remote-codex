import asyncio
import json

from codex_remote_proto import client


class _FakeWebSocket:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.closed = False

    async def send(self, message: str) -> None:
        self.sent.append(json.loads(message))

    async def recv(self) -> str:
        return json.dumps({"id": 1, "result": {}})

    async def close(self) -> None:
        self.closed = True


def test_capability_token_is_sent_in_websocket_handshake(monkeypatch) -> None:
    received: dict[str, object] = {}
    websocket = _FakeWebSocket()

    async def fake_connect(url: str, **kwargs):
        received["url"] = url
        received.update(kwargs)
        return websocket

    monkeypatch.setattr(client, "connect", fake_connect)

    async def verify() -> None:
        async with client.CodexAppServer(
            "ws://127.0.0.1:4517", capability_token="capability-token"
        ).connection():
            pass

    asyncio.run(verify())

    assert received["url"] == "ws://127.0.0.1:4517"
    assert received["additional_headers"] == {
        "Authorization": "Bearer capability-token"
    }
    assert websocket.sent[0]["method"] == "initialize"
    assert websocket.closed
