from __future__ import annotations

from typing import Any


def _content_text(content: list[dict[str, Any]] | None) -> str:
    parts: list[str] = []
    for item in content or []:
        text = item.get("text")
        if text:
            parts.append(str(text))
    return "\n".join(parts).strip()


def _command_text(command: Any) -> str:
    if isinstance(command, list):
        return " ".join(str(part) for part in command)
    if isinstance(command, str):
        return command
    return ""


def normalize_thread(thread: dict[str, Any]) -> dict[str, Any]:
    messages: list[dict[str, Any]] = []
    for turn in thread.get("turns", []):
        for item in turn.get("items", []):
            item_type = item.get("type")
            if item_type == "userMessage":
                text = _content_text(item.get("content"))
                if text:
                    messages.append(
                        {
                            "id": item.get("id"),
                            "role": "user",
                            "kind": item_type,
                            "text": text,
                        }
                    )
            elif item_type == "agentMessage":
                text = item.get("text", "")
                if text:
                    messages.append(
                        {
                            "id": item.get("id"),
                            "role": "assistant",
                            "kind": item_type,
                            "text": text,
                            "phase": item.get("phase"),
                        }
                    )
            elif item_type == "commandExecution":
                command = _command_text(item.get("command"))
                messages.append(
                    {
                        "id": item.get("id"),
                        "role": "tool",
                        "kind": item_type,
                        "text": command,
                        "status": item.get("status"),
                        "source": item.get("source"),
                    }
                )
            elif item_type == "fileChange":
                messages.append(
                    {
                        "id": item.get("id"),
                        "role": "tool",
                        "kind": item_type,
                        "text": item.get("path")
                        or item.get("relativePath")
                        or item.get("filePath")
                        or "file change",
                        "status": item.get("status"),
                    }
                )
    return {
        "thread": thread,
        "messages": messages,
    }
