from __future__ import annotations

import os
from dataclasses import dataclass
from ipaddress import ip_address
from pathlib import Path


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    return int(raw)


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    codex_binary: str
    codex_app_server_host: str
    codex_app_server_port: int
    default_cwd: str
    model: str
    model_reasoning_effort: str
    plan_mode_reasoning_effort: str
    web_search: str
    codex_home: str | None
    openai_api_key: str | None
    remote_ws_url: str | None
    codex_app_server_token: str | None
    codex_app_server_token_file: str | None

    @property
    def manage_app_server(self) -> bool:
        return self.remote_ws_url is None

    @property
    def codex_ws_url(self) -> str:
        if self.remote_ws_url:
            return self.remote_ws_url
        return f"ws://127.0.0.1:{self.codex_app_server_port}"

    @property
    def codex_listen_url(self) -> str:
        return f"ws://{self.codex_app_server_host}:{self.codex_app_server_port}"

    @property
    def readyz_url(self) -> str:
        return f"http://127.0.0.1:{self.codex_app_server_port}/readyz"

    @property
    def app_server_listener_is_loopback(self) -> bool:
        host = self.codex_app_server_host.strip().strip("[]")
        if host.lower() == "localhost":
            return True
        try:
            return ip_address(host).is_loopback
        except ValueError:
            return False


def load_settings() -> Settings:
    default_cwd = os.getenv("CODEX_DEFAULT_CWD", str(Path.cwd()))
    model = os.getenv("CODEX_MODEL") or "gpt-5.6-luna"
    codex_home = os.getenv("CODEX_HOME") or None
    remote_ws_url = os.getenv("CODEX_REMOTE_WS_URL") or None
    return Settings(
        host=os.getenv("CODEX_REMOTE_PROTO_HOST", "127.0.0.1"),
        port=_env_int("CODEX_REMOTE_PROTO_PORT", 8080),
        codex_binary=os.getenv("CODEX_BINARY", "codex"),
        codex_app_server_host=os.getenv("CODEX_APP_SERVER_HOST", "127.0.0.1"),
        codex_app_server_port=_env_int("CODEX_APP_SERVER_PORT", 4517),
        default_cwd=default_cwd,
        model=model,
        model_reasoning_effort=(
            os.getenv("CODEX_MODEL_REASONING_EFFORT") or "max"
        ),
        plan_mode_reasoning_effort=(
            os.getenv("CODEX_PLAN_MODE_REASONING_EFFORT") or "max"
        ),
        web_search=os.getenv("CODEX_WEB_SEARCH", "live"),
        codex_home=codex_home,
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        remote_ws_url=remote_ws_url,
        codex_app_server_token=os.getenv("CODEX_APP_SERVER_TOKEN") or None,
        codex_app_server_token_file=(
            os.getenv("CODEX_APP_SERVER_TOKEN_FILE") or None
        ),
    )
