from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import os
import urllib.request

from .settings import Settings


def _readyz_returns_ok(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=1) as response:
            return response.status == 200
    except OSError:
        return False


class ManagedCodexProcess:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.process: asyncio.subprocess.Process | None = None
        self._log_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if not self.settings.manage_app_server:
            return
        env = os.environ.copy()
        if self.settings.codex_home:
            env["CODEX_HOME"] = self.settings.codex_home
        self.process = await asyncio.create_subprocess_exec(
            *self.command(),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env=env,
        )
        self._log_task = asyncio.create_task(self._drain_logs())
        await self._wait_ready()

    def command(self) -> tuple[str, ...]:
        return (
            self.settings.codex_binary,
            "app-server",
            "-c",
            f"model={json.dumps(self.settings.model)}",
            "-c",
            f"model_reasoning_effort={json.dumps(self.settings.model_reasoning_effort)}",
            "-c",
            (
                "plan_mode_reasoning_effort="
                f"{json.dumps(self.settings.plan_mode_reasoning_effort)}"
            ),
            "-c",
            f"web_search={json.dumps(self.settings.web_search)}",
            "--listen",
            self.settings.codex_listen_url,
            *self._ws_auth_args(),
        )

    def _ws_auth_args(self) -> tuple[str, ...]:
        """Secure non-loopback WebSocket listeners without exposing the token."""
        token = self.settings.codex_app_server_token
        if self.settings.app_server_listener_is_loopback and not token:
            return ()
        if not token:
            raise RuntimeError(
                "CODEX_APP_SERVER_TOKEN is required when "
                "CODEX_APP_SERVER_HOST is not loopback"
            )

        args = ("--ws-auth", "capability-token")
        if token_file := self.settings.codex_app_server_token_file:
            return (*args, "--ws-token-file", token_file)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        return (*args, "--ws-token-sha256", token_hash)

    async def stop(self) -> None:
        if self.process is None:
            return
        if self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=5)
            except TimeoutError:
                self.process.kill()
                await self.process.wait()
        if self._log_task:
            self._log_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._log_task

    async def _wait_ready(self) -> None:
        deadline = asyncio.get_event_loop().time() + 20
        while True:
            if self.process is not None and self.process.returncode is not None:
                raise RuntimeError(
                    f"codex app-server exited early with code {self.process.returncode}"
                )
            if await asyncio.to_thread(_readyz_returns_ok, self.settings.readyz_url):
                return
            if asyncio.get_event_loop().time() >= deadline:
                raise RuntimeError("timed out waiting for codex app-server")
            await asyncio.sleep(0.25)

    async def _drain_logs(self) -> None:
        if self.process is None or self.process.stdout is None:
            return
        while True:
            line = await self.process.stdout.readline()
            if not line:
                return
