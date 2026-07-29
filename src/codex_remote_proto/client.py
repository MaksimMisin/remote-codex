from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any, Self

from websockets.asyncio.client import connect

from .policies import Mode, build_resume_params, build_thread_params, build_turn_params


class AppServerError(RuntimeError):
    def __init__(self, message: str, data: dict[str, Any] | None = None):
        super().__init__(message)
        self.data = data or {}


@dataclass
class TurnResult:
    assistant_text: str
    completed: dict[str, Any]
    turn: dict[str, Any]


class _Connection:
    def __init__(self, url: str, capability_token: str | None = None):
        self.url = url
        self.capability_token = capability_token
        self._next_id = 1
        self._ws = None

    async def __aenter__(self) -> Self:
        headers = None
        if self.capability_token:
            headers = {"Authorization": f"Bearer {self.capability_token}"}
        self._ws = await connect(
            self.url,
            max_size=10_000_000,
            additional_headers=headers,
        )
        await self.rpc(
            "initialize",
            {
                "clientInfo": {
                    "name": "codex_remote_proto",
                    "title": "Codex Remote Prototype",
                    "version": "0.1.0",
                }
            },
        )
        await self.notify("initialized", {})
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._ws is not None:
            await self._ws.close()

    async def notify(self, method: str, params: dict[str, Any]) -> None:
        assert self._ws is not None
        await self._ws.send(json.dumps({"method": method, "params": params}))

    async def rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        assert self._ws is not None
        request_id = self._next_id
        self._next_id += 1
        await self._ws.send(
            json.dumps({"id": request_id, "method": method, "params": params})
        )
        while True:
            message = json.loads(await self._ws.recv())
            if message.get("id") == request_id:
                if "error" in message:
                    error = message["error"]
                    raise AppServerError(error.get("message", method), data=error)
                return message.get("result", {})

    async def next_notification(self) -> dict[str, Any]:
        assert self._ws is not None
        while True:
            message = json.loads(await self._ws.recv())
            if message.get("method"):
                return message

    async def turn_and_wait(self, params: dict[str, Any]) -> TurnResult:
        assert self._ws is not None
        request_id = self._next_id
        self._next_id += 1
        await self._ws.send(
            json.dumps({"id": request_id, "method": "turn/start", "params": params})
        )
        turn: dict[str, Any] | None = None
        assistant_parts: list[str] = []
        completed: dict[str, Any] | None = None
        while True:
            message = json.loads(await self._ws.recv())
            if message.get("id") == request_id:
                if "error" in message:
                    error = message["error"]
                    raise AppServerError(error.get("message", "turn/start"), data=error)
                turn = message.get("result", {}).get("turn")
                continue
            method = message.get("method")
            if method == "item/agentMessage/delta":
                delta = message.get("params", {}).get("delta")
                if delta:
                    assistant_parts.append(str(delta))
            elif method == "turn/completed":
                completed = message.get("params", {})
                break
        if turn is None or completed is None:
            raise AppServerError("turn/start did not complete cleanly")
        return TurnResult(
            assistant_text="".join(assistant_parts),
            completed=completed,
            turn=turn,
        )


class CodexAppServer:
    def __init__(self, url: str, capability_token: str | None = None):
        self.url = url
        self.capability_token = capability_token

    def connection(self) -> _Connection:
        return _Connection(self.url, self.capability_token)

    async def account_read(self) -> dict[str, Any]:
        async with self.connection() as conn:
            return await conn.rpc("account/read", {"refreshToken": False})

    async def ensure_api_key_login(self, api_key: str | None) -> dict[str, Any]:
        async with self.connection() as conn:
            status = await conn.rpc("account/read", {"refreshToken": False})
            if status.get("account") or not status.get("requiresOpenaiAuth") or not api_key:
                return status
            await conn.rpc("account/login/start", {"type": "apiKey", "apiKey": api_key})
            with asyncio.timeout(15):
                while True:
                    message = await conn.next_notification()
                    if message.get("method") == "account/login/completed":
                        params = message.get("params", {})
                        if not params.get("success"):
                            raise AppServerError(
                                params.get("error") or "API key login failed"
                            )
                        break
            return await conn.rpc("account/read", {"refreshToken": False})

    async def list_threads(
        self,
        *,
        limit: int = 50,
        search_term: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit, "sortKey": "updated_at"}
        if search_term:
            params["searchTerm"] = search_term
        async with self.connection() as conn:
            return await conn.rpc("thread/list", params)

    async def read_thread(self, thread_id: str, *, include_turns: bool) -> dict[str, Any]:
        async with self.connection() as conn:
            return await conn.rpc(
                "thread/read",
                {"threadId": thread_id, "includeTurns": include_turns},
            )

    async def create_thread(
        self,
        *,
        mode: Mode,
        cwd: str,
        model: str,
        model_reasoning_effort: str,
        plan_mode_reasoning_effort: str,
        web_search: str,
    ) -> dict[str, Any]:
        async with self.connection() as conn:
            return await conn.rpc(
                "thread/start",
                build_thread_params(
                    mode=mode,
                    cwd=cwd,
                    model=model,
                    model_reasoning_effort=model_reasoning_effort,
                    plan_mode_reasoning_effort=plan_mode_reasoning_effort,
                    web_search=web_search,
                ),
            )

    async def create_thread_and_send_message(
        self,
        *,
        text: str,
        mode: Mode,
        cwd: str,
        model: str,
        model_reasoning_effort: str,
        plan_mode_reasoning_effort: str,
        web_search: str,
    ) -> dict[str, Any]:
        async with self.connection() as conn:
            created = await conn.rpc(
                "thread/start",
                build_thread_params(
                    mode=mode,
                    cwd=cwd,
                    model=model,
                    model_reasoning_effort=model_reasoning_effort,
                    plan_mode_reasoning_effort=plan_mode_reasoning_effort,
                    web_search=web_search,
                ),
            )
            thread_id = created["thread"]["id"]
            turn = await conn.turn_and_wait(
                build_turn_params(
                    thread_id=thread_id,
                    text=text,
                    mode=mode,
                    cwd=cwd,
                    model=model,
                    model_reasoning_effort=model_reasoning_effort,
                )
            )
            thread = await conn.rpc(
                "thread/read",
                {"threadId": thread_id, "includeTurns": True},
            )
            return {
                "assistantText": turn.assistant_text,
                "completed": turn.completed,
                "turn": turn.turn,
                "thread": thread["thread"],
            }

    async def send_message(
        self,
        *,
        thread_id: str,
        text: str,
        mode: Mode,
        cwd: str,
        model: str,
        model_reasoning_effort: str,
        plan_mode_reasoning_effort: str,
        web_search: str,
    ) -> dict[str, Any]:
        async with self.connection() as conn:
            await conn.rpc(
                "thread/resume",
                build_resume_params(
                    thread_id=thread_id,
                    mode=mode,
                    cwd=cwd,
                    model=model,
                    model_reasoning_effort=model_reasoning_effort,
                    plan_mode_reasoning_effort=plan_mode_reasoning_effort,
                    web_search=web_search,
                ),
            )
            turn = await conn.turn_and_wait(
                build_turn_params(
                    thread_id=thread_id,
                    text=text,
                    mode=mode,
                    cwd=cwd,
                    model=model,
                    model_reasoning_effort=model_reasoning_effort,
                )
            )
            thread = await conn.rpc(
                "thread/read",
                {"threadId": thread_id, "includeTurns": True},
            )
            return {
                "assistantText": turn.assistant_text,
                "completed": turn.completed,
                "turn": turn.turn,
                "thread": thread["thread"],
            }
