from __future__ import annotations

from typing import Literal

Mode = Literal["readonly", "edit"]


def build_thread_params(
    mode: Mode,
    cwd: str,
    model: str,
    model_reasoning_effort: str,
    plan_mode_reasoning_effort: str,
    web_search: str,
) -> dict:
    return {
        "approvalPolicy": "never",
        "cwd": cwd,
        "sandbox": "read-only" if mode == "readonly" else "danger-full-access",
        "model": model,
        "config": {
            "model_reasoning_effort": model_reasoning_effort,
            "plan_mode_reasoning_effort": plan_mode_reasoning_effort,
            "web_search": web_search,
        },
    }


def build_resume_params(
    thread_id: str,
    mode: Mode,
    cwd: str,
    model: str,
    model_reasoning_effort: str,
    plan_mode_reasoning_effort: str,
    web_search: str,
) -> dict:
    params = build_thread_params(
        mode=mode,
        cwd=cwd,
        model=model,
        model_reasoning_effort=model_reasoning_effort,
        plan_mode_reasoning_effort=plan_mode_reasoning_effort,
        web_search=web_search,
    )
    params["threadId"] = thread_id
    return params


def build_turn_params(
    thread_id: str,
    text: str,
    mode: Mode,
    cwd: str | None = None,
    *,
    model: str,
    model_reasoning_effort: str,
) -> dict:
    params: dict = {
        "threadId": thread_id,
        "input": [{"type": "text", "text": text}],
        "approvalPolicy": "never",
        "sandboxPolicy": sandbox_policy(mode),
        "model": model,
        "effort": model_reasoning_effort,
    }
    if cwd:
        params["cwd"] = cwd
    return params


def sandbox_policy(mode: Mode) -> dict:
    if mode == "readonly":
        return {
            "type": "readOnly",
            "networkAccess": True,
            "access": {"type": "fullAccess"},
        }
    return {"type": "dangerFullAccess"}
