from __future__ import annotations

import uvicorn

from .app import create_app
from .settings import load_settings


def main() -> None:
    settings = load_settings()
    uvicorn.run(
        "codex_remote_proto.app:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
    )
