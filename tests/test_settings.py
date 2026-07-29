from codex_remote_proto.server_manager import ManagedCodexProcess
from codex_remote_proto.settings import load_settings


def test_defaults_to_luna_at_max_reasoning(monkeypatch) -> None:
    for name in (
        "CODEX_MODEL",
        "CODEX_MODEL_REASONING_EFFORT",
        "CODEX_PLAN_MODE_REASONING_EFFORT",
        "CODEX_WEB_SEARCH",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = load_settings()

    assert settings.model == "gpt-5.6-luna"
    assert settings.model_reasoning_effort == "max"
    assert settings.plan_mode_reasoning_effort == "max"
    assert settings.web_search == "live"


def test_model_defaults_can_be_overridden(monkeypatch) -> None:
    monkeypatch.setenv("CODEX_MODEL", "gpt-5.6-terra")
    monkeypatch.setenv("CODEX_MODEL_REASONING_EFFORT", "high")
    monkeypatch.setenv("CODEX_PLAN_MODE_REASONING_EFFORT", "xhigh")

    settings = load_settings()

    assert settings.model == "gpt-5.6-terra"
    assert settings.model_reasoning_effort == "high"
    assert settings.plan_mode_reasoning_effort == "xhigh"


def test_managed_app_server_receives_model_defaults(monkeypatch) -> None:
    for name in (
        "CODEX_MODEL",
        "CODEX_MODEL_REASONING_EFFORT",
        "CODEX_PLAN_MODE_REASONING_EFFORT",
    ):
        monkeypatch.delenv(name, raising=False)

    command = ManagedCodexProcess(load_settings()).command()

    assert 'model="gpt-5.6-luna"' in command
    assert 'model_reasoning_effort="max"' in command
    assert 'plan_mode_reasoning_effort="max"' in command


def test_non_loopback_listener_uses_a_capability_token(monkeypatch) -> None:
    monkeypatch.setenv("CODEX_APP_SERVER_HOST", "0.0.0.0")
    monkeypatch.setenv("CODEX_APP_SERVER_TOKEN", "test-capability-token")
    monkeypatch.setenv(
        "CODEX_APP_SERVER_TOKEN_FILE", "/codex-home/app-server.capability-token"
    )

    settings = load_settings()
    command = ManagedCodexProcess(settings).command()

    assert settings.codex_app_server_token == "test-capability-token"
    assert "--ws-auth" in command
    assert command[command.index("--ws-auth") + 1] == "capability-token"
    assert "--ws-token-file" in command
    assert (
        command[command.index("--ws-token-file") + 1]
        == "/codex-home/app-server.capability-token"
    )
    assert "test-capability-token" not in command
