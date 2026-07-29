from codex_remote_proto.policies import (
    build_resume_params,
    build_thread_params,
    build_turn_params,
    sandbox_policy,
)


def test_readonly_policy_enables_web_and_disables_approvals() -> None:
    params = build_thread_params(
        mode="readonly",
        cwd="/workspace",
        model="gpt-5.6-luna",
        model_reasoning_effort="max",
        plan_mode_reasoning_effort="max",
        web_search="live",
    )
    assert params["approvalPolicy"] == "never"
    assert params["sandbox"] == "read-only"
    assert params["config"]["web_search"] == "live"
    assert params["config"]["model_reasoning_effort"] == "max"
    assert params["config"]["plan_mode_reasoning_effort"] == "max"


def test_edit_policy_uses_full_access() -> None:
    params = build_resume_params(
        thread_id="abc",
        mode="edit",
        cwd="/workspace",
        model="gpt-5.6-luna",
        model_reasoning_effort="max",
        plan_mode_reasoning_effort="max",
        web_search="live",
    )
    assert params["threadId"] == "abc"
    assert params["sandbox"] == "danger-full-access"
    assert sandbox_policy("edit") == {"type": "dangerFullAccess"}


def test_turn_params_include_sandbox_override() -> None:
    params = build_turn_params(
        "thread-1",
        "hello",
        "readonly",
        "/workspace",
        model="gpt-5.6-luna",
        model_reasoning_effort="max",
    )
    assert params["threadId"] == "thread-1"
    assert params["input"] == [{"type": "text", "text": "hello"}]
    assert params["approvalPolicy"] == "never"
    assert params["sandboxPolicy"]["type"] == "readOnly"
    assert params["model"] == "gpt-5.6-luna"
    assert params["effort"] == "max"
