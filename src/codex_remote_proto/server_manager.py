from __future__ import annotations

import asyncio
import contextlib
import os
import urllib.request

from .settings import Settings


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
            self.settings.codex_binary,
            "app-server",
            "--listen",
            self.settings.codex_listen_url,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env=env,
        )
        self._log_task = asyncio.create_task(self._drain_logs())
        await self._wait_ready()

    async def stop(self) -> None:
        if self.process is None:
            return
        if self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=5)
            except asyncio.TimeoutError:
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
            try:
                with urllib.request.urlopen(self.settings.readyz_url, timeout=1) as response:
                    if response.status == 200:
                        return
            except Exception:
                pass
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
