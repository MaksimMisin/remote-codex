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
        model="gpt-5.4",
        web_search="live",
    )
    assert params["approvalPolicy"] == "never"
    assert params["sandbox"] == "read-only"
    assert params["config"]["web_search"] == "live"


def test_edit_policy_uses_full_access() -> None:
    params = build_resume_params(
        thread_id="abc",
        mode="edit",
        cwd="/workspace",
        model=None,
        web_search="live",
    )
    assert params["threadId"] == "abc"
    assert params["sandbox"] == "danger-full-access"
    assert sandbox_policy("edit") == {"type": "dangerFullAccess"}


def test_turn_params_include_sandbox_override() -> None:
    params = build_turn_params("thread-1", "hello", "readonly", "/workspace")
    assert params["threadId"] == "thread-1"
    assert params["input"] == [{"type": "text", "text": "hello"}]
    assert params["approvalPolicy"] == "never"
    assert params["sandboxPolicy"]["type"] == "readOnly"
