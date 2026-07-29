from __future__ import annotations

import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "src" / "codex_remote_proto"


def _start_static_server() -> tuple[ThreadingHTTPServer, str]:
    handler = partial(SimpleHTTPRequestHandler, directory=str(PACKAGE_ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}/static/index.html"


def _status_payload() -> dict:
    return {
        "account": {
            "type": "chatgpt",
            "email": "tester@example.com",
            "planType": "pro",
        },
        "requiresOpenaiAuth": True,
        "defaultCwd": "/tmp/workspace",
        "model": "gpt-5.6-luna",
        "modelReasoningEffort": "max",
        "planModeReasoningEffort": "max",
        "webSearch": "live",
        "codexWsUrl": "ws://127.0.0.1:4517",
        "manageAppServer": True,
    }


def test_status_displays_the_default_model_and_effort() -> None:
    server, url = _start_static_server()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1400, "height": 900})
            _route_json(page, "**/api/status", _status_payload())
            _route_json(page, "**/api/threads*", {"data": [], "nextCursor": None})
            page.goto(url)
            page.wait_for_selector("#status-line")
            status = page.locator("#status-line").inner_text()
            browser.close()
        assert "gpt-5.6-luna · max" in status
    finally:
        server.shutdown()
        server.server_close()


def _thread_preview(text: str) -> dict:
    return {
        "id": "thread-1",
        "preview": text,
        "updatedAt": 1774850000,
        "createdAt": 1774850000,
        "cwd": "/tmp/workspace",
        "source": "cli",
        "status": {"type": "idle"},
        "path": "/tmp/session.jsonl",
        "gitInfo": None,
        "name": None,
    }


def _thread_payload(prompt: str, answer: str) -> dict:
    return {
        "thread": {
            "id": "thread-new",
            "preview": prompt,
            "cwd": "/tmp/workspace",
        },
        "messages": [
            {
                "id": "user-1",
                "role": "user",
                "kind": "userMessage",
                "text": prompt,
            },
            {
                "id": "assistant-1",
                "role": "assistant",
                "kind": "agentMessage",
                "text": answer,
                "phase": "final_answer",
            },
        ],
        "assistantText": answer,
        "completed": {
            "threadId": "thread-new",
            "turn": {"id": "turn-1", "status": "completed", "items": [], "error": None},
        },
    }


def _route_json(page: Page, pattern: str, payload: dict) -> None:
    page.route(
        pattern,
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=__import__("json").dumps(payload),
        ),
    )


def test_thread_cards_stay_within_sidebar() -> None:
    server, url = _start_static_server()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1600, "height": 900})
            _route_json(page, "**/api/status", _status_payload())
            _route_json(
                page,
                "**/api/threads*",
                {
                    "data": [
                        _thread_preview(
                            "http://localhost:48124/job/6fe853f523c8/upscaled?inspect=1&from=4 "
                            "why does she have halo in generate step but missing it in upscale "
                            "version? how are we missing it? what's happening?"
                        )
                    ],
                    "nextCursor": None,
                },
            )
            page.goto(url)
            page.wait_for_selector(".thread-row")
            sizes = page.evaluate(
                """() => ({
                    sidebarWidth: document.querySelector('.sidebar').getBoundingClientRect().width,
                    firstRowWidth: document.querySelector('.thread-row').getBoundingClientRect().width,
                    firstRowScrollWidth: document.querySelector('.thread-row').scrollWidth
                })"""
            )
            browser.close()
        assert sizes["firstRowWidth"] <= sizes["sidebarWidth"] + 1
        assert sizes["firstRowScrollWidth"] <= sizes["firstRowWidth"] + 1
    finally:
        server.shutdown()
        server.server_close()


def test_send_shows_pending_chat_immediately_for_new_thread() -> None:
    server, url = _start_static_server()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1400, "height": 900})
            page.add_init_script(
                """
                (() => {
                  const originalFetch = window.fetch.bind(window);
                  const payload = {
                    thread: {
                      id: "thread-new",
                      preview: "what is 5+5? answer with one token",
                      cwd: "/tmp/workspace"
                    },
                    messages: [
                      {
                        id: "user-1",
                        role: "user",
                        kind: "userMessage",
                        text: "what is 5+5? answer with one token"
                      },
                      {
                        id: "assistant-1",
                        role: "assistant",
                        kind: "agentMessage",
                        text: "10",
                        phase: "final_answer"
                      }
                    ],
                    assistantText: "10",
                    completed: {
                      threadId: "thread-new",
                      turn: {id: "turn-1", status: "completed", items: [], error: null}
                    }
                  };
                  window.fetch = async (...args) => {
                    const [resource, init] = args;
                    const url = typeof resource === "string" ? resource : resource.url;
                    if (url.includes("/api/messages") && ((init && init.method) || "GET") === "POST") {
                      return new Promise(resolve => {
                        setTimeout(() => {
                          resolve(new Response(JSON.stringify(payload), {
                            status: 200,
                            headers: {"Content-Type": "application/json"}
                          }));
                        }, 1000);
                      });
                    }
                    return originalFetch(...args);
                  };
                })();
                """
            )
            _route_json(page, "**/api/status", _status_payload())
            _route_json(page, "**/api/threads*",
                        {"data": [], "nextCursor": None})
            page.goto(url)
            page.get_by_role(
                "textbox",
                name="Ask Codex to research, search",
            ).fill("what is 5+5? answer with one token")
            page.get_by_role("button", name="Send").click()
            page.wait_for_timeout(100)
            state = page.evaluate(
                """() => ({
                    status: document.querySelector('#composer-status')?.textContent,
                    header: document.querySelector('.thread-header h2')?.textContent ?? null,
                    messages: Array.from(document.querySelectorAll('.message-body')).map(node => node.textContent)
                })"""
            )
            page.wait_for_timeout(1200)
            final_state = page.evaluate(
                """() => ({
                    status: document.querySelector('#composer-status')?.textContent,
                    messages: Array.from(document.querySelectorAll('.message-body')).map(node => node.textContent)
                })"""
            )
            browser.close()
        assert state["status"] == "Waiting for Codex..."
        assert "what is 5+5? answer with one token" in state["messages"]
        assert final_state["status"] == "Ready."
        assert "10" in final_state["messages"]
    finally:
        server.shutdown()
        server.server_close()
