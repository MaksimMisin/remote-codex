from codex_remote_proto.normalize import normalize_thread


def test_normalize_thread_extracts_user_assistant_and_tool_messages() -> None:
    thread = {
        "id": "t1",
        "turns": [
            {
                "items": [
                    {
                        "type": "userMessage",
                        "id": "u1",
                        "content": [{"type": "text", "text": "hello"}],
                    },
                    {
                        "type": "commandExecution",
                        "id": "c1",
                        "command": ["rg", "needle"],
                        "status": "completed",
                    },
                    {
                        "type": "agentMessage",
                        "id": "a1",
                        "text": "world",
                        "phase": "final_answer",
                    },
                ]
            }
        ],
    }
    normalized = normalize_thread(thread)
    assert normalized["messages"] == [
        {"id": "u1", "role": "user", "kind": "userMessage", "text": "hello"},
        {
            "id": "c1",
            "role": "tool",
            "kind": "commandExecution",
            "text": "rg needle",
            "status": "completed",
            "source": None,
        },
        {
            "id": "a1",
            "role": "assistant",
            "kind": "agentMessage",
            "text": "world",
            "phase": "final_answer",
        },
    ]
