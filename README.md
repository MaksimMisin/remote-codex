# Codex Remote Prototype

This prototype wraps `codex app-server` behind a small HTTP app and browser chat.

It uses Codex's native thread/session store for persistence, so threads created from the web UI and from native remote clients live in the same history.

## What it does

- Lists existing Codex threads from disk.
- Loads a past thread into a chat view with normalized user, assistant, and tool items.
- Starts a new shared thread.
- Continues an existing thread from another device.
- Exposes two modes with zero confirmations:
  - `readonly`: full file read access, live web search, network enabled, no edits.
  - `edit`: full filesystem access, network enabled, no confirmations.
- Can run `codex app-server` itself, or connect to an already running remote app-server.

## Local run

Requirements:

- `codex` installed and available on `PATH`
- existing Codex login, or `OPENAI_API_KEY`

Run:

```bash
uv sync
uv run codex-remote-proto
```

Open:

- `http://127.0.0.1:8080`

By default the app starts a local app-server at `ws://127.0.0.1:4517`.

Useful environment variables:

- `CODEX_REMOTE_PROTO_HOST`
- `CODEX_REMOTE_PROTO_PORT`
- `CODEX_DEFAULT_CWD`
- `CODEX_APP_SERVER_HOST`
- `CODEX_APP_SERVER_PORT`
- `CODEX_REMOTE_WS_URL`
- `CODEX_MODEL`
- `OPENAI_API_KEY`
- `CODEX_HOME`

## Docker test

Build and run:

```bash
docker compose up --build
```

Open:

- Web UI: `http://127.0.0.1:8080`
- Native remote CLI target: `ws://127.0.0.1:4517`

If you prefer ChatGPT login instead of `OPENAI_API_KEY`, run this once against the persistent volume:

```bash
docker compose exec app codex login
```

## Notes

- Thread history comes from Codex session files under `CODEX_HOME`.
- New threads become durable on the first user message. Codex does not persist an empty thread created on one connection until it has at least one turn.
- `thread/read` is intentionally lossy for some tool details; command outputs are not always replayed by Codex.
- The wrapper does not add any extra permission gates. Safety is delegated entirely to the selected Codex sandbox mode.
