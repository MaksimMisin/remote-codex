from __future__ import annotations

from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .client import AppServerError, CodexAppServer
from .normalize import normalize_thread
from .policies import Mode
from .server_manager import ManagedCodexProcess
from .settings import Settings, load_settings

STATIC_DIR = Path(__file__).parent / "static"


class ThreadCreateRequest(BaseModel):
    mode: Mode = "readonly"
    cwd: str | None = None


class MessageCreateRequest(BaseModel):
    text: str = Field(min_length=1)
    mode: Mode = "readonly"
    cwd: str | None = None


def _thread_summary(thread: dict) -> dict:
    return {
        "id": thread.get("id"),
        "preview": thread.get("preview"),
        "updatedAt": thread.get("updatedAt"),
        "createdAt": thread.get("createdAt"),
        "cwd": thread.get("cwd"),
        "source": thread.get("source"),
        "status": thread.get("status"),
        "path": thread.get("path"),
        "gitInfo": thread.get("gitInfo"),
        "name": thread.get("name"),
    }


def _app_state(request: Request) -> tuple[Settings, CodexAppServer]:
    settings: Settings = request.app.state.settings
    client: CodexAppServer = request.app.state.client
    return settings, client


def create_app() -> FastAPI:
    settings = load_settings()
    manager = ManagedCodexProcess(settings)
    client = CodexAppServer(
        settings.codex_ws_url,
        capability_token=settings.codex_app_server_token,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await manager.start()
        try:
            if settings.openai_api_key:
                await client.ensure_api_key_login(settings.openai_api_key)
            app.state.settings = settings
            app.state.client = client
            app.state.manager = manager
            yield
        finally:
            with suppress(Exception):
                await manager.stop()

    app = FastAPI(title="Codex Remote Prototype", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/status")
    async def status(request: Request) -> dict:
        settings, client = _app_state(request)
        try:
            account = await client.account_read()
        except AppServerError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {
            "account": account.get("account"),
            "requiresOpenaiAuth": account.get("requiresOpenaiAuth"),
            "defaultCwd": settings.default_cwd,
            "model": settings.model,
            "modelReasoningEffort": settings.model_reasoning_effort,
            "planModeReasoningEffort": settings.plan_mode_reasoning_effort,
            "webSearch": settings.web_search,
            "codexWsUrl": settings.codex_ws_url,
            "manageAppServer": settings.manage_app_server,
        }

    @app.get("/api/threads")
    async def list_threads(
        request: Request,
        limit: int = 50,
        search: str | None = None,
    ) -> dict:
        _, client = _app_state(request)
        try:
            result = await client.list_threads(limit=limit, search_term=search)
        except AppServerError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {
            "data": [_thread_summary(thread) for thread in result.get("data", [])],
            "nextCursor": result.get("nextCursor"),
        }

    @app.get("/api/threads/{thread_id}")
    async def read_thread(request: Request, thread_id: str) -> dict:
        _, client = _app_state(request)
        try:
            result = await client.read_thread(thread_id, include_turns=True)
        except AppServerError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return normalize_thread(result["thread"])

    @app.post("/api/threads")
    async def create_thread_endpoint(
        request: Request,
        payload: ThreadCreateRequest,
    ) -> dict:
        settings, client = _app_state(request)
        cwd = payload.cwd or settings.default_cwd
        try:
            result = await client.create_thread(
                mode=payload.mode,
                cwd=cwd,
                model=settings.model,
                model_reasoning_effort=settings.model_reasoning_effort,
                plan_mode_reasoning_effort=settings.plan_mode_reasoning_effort,
                web_search=settings.web_search,
            )
        except AppServerError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return normalize_thread(result["thread"])

    @app.post("/api/threads/{thread_id}/messages")
    async def send_message_endpoint(
        request: Request,
        thread_id: str,
        payload: MessageCreateRequest,
    ) -> dict:
        settings, client = _app_state(request)
        cwd = payload.cwd or settings.default_cwd
        try:
            result = await client.send_message(
                thread_id=thread_id,
                text=payload.text,
                mode=payload.mode,
                cwd=cwd,
                model=settings.model,
                model_reasoning_effort=settings.model_reasoning_effort,
                plan_mode_reasoning_effort=settings.plan_mode_reasoning_effort,
                web_search=settings.web_search,
            )
        except AppServerError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        normalized = normalize_thread(result["thread"])
        normalized["assistantText"] = result["assistantText"]
        normalized["completed"] = result["completed"]
        return normalized

    @app.post("/api/messages")
    async def create_and_send_message_endpoint(
        request: Request,
        payload: MessageCreateRequest,
    ) -> dict:
        settings, client = _app_state(request)
        cwd = payload.cwd or settings.default_cwd
        try:
            result = await client.create_thread_and_send_message(
                text=payload.text,
                mode=payload.mode,
                cwd=cwd,
                model=settings.model,
                model_reasoning_effort=settings.model_reasoning_effort,
                plan_mode_reasoning_effort=settings.plan_mode_reasoning_effort,
                web_search=settings.web_search,
            )
        except AppServerError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        normalized = normalize_thread(result["thread"])
        normalized["assistantText"] = result["assistantText"]
        normalized["completed"] = result["completed"]
        return normalized

    return app
