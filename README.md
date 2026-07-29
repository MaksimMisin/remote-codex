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
- Defaults every server, web, and native client thread to `gpt-5.6-luna` with
  `max` reasoning effort (including plan mode).
- Includes `playwright-cli`, a headed Chromium browser, and a noVNC view for
  browser-driven Codex work.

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
- `CODEX_APP_SERVER_TOKEN` (required for a non-loopback listener; Docker
  generates and persists one when it is not supplied)
- `CODEX_APP_SERVER_TOKEN_FILE`
- `CODEX_REMOTE_WS_URL`
- `CODEX_MODEL` (defaults to `gpt-5.6-luna`)
- `CODEX_MODEL_REASONING_EFFORT` (defaults to `max`)
- `CODEX_PLAN_MODE_REASONING_EFFORT` (defaults to `max`)
- `CODEX_WEB_SEARCH` (defaults to `live`)
- `OPENAI_API_KEY`
- `CODEX_HOME`

## Docker test

Build and run:

```bash
docker compose up --build
```

Open:

- Web UI: `http://127.0.0.1:8080`
- Native remote client target: `ws://127.0.0.1:4517` (Bearer capability token
  required)
- Headed browser: `http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale`

All published ports are bound to `127.0.0.1` by default. For a remote host,
tunnel the ports instead of exposing this zero-confirmation runtime publicly:

```bash
ssh -L 8080:127.0.0.1:8080 -L 4517:127.0.0.1:4517 -L 6080:127.0.0.1:6080 your-host
```

The wrapper uses the app-server capability token internally. A native
WebSocket client must include the same value as `Authorization: Bearer ...`;
retrieve the Docker-generated token only over a trusted shell session:

```bash
docker compose exec app cat /codex-home/app-server.capability-token
```

The image installs a Codex-discoverable `playwright-cli` skill. Ask Remote
Codex to use `$playwright-cli`, or invoke it directly:

```bash
docker compose exec app playwright-cli -s=browser open https://example.com
docker compose exec app playwright-cli -s=browser eval 'document.title'
docker compose exec app playwright-cli -s=browser close
```

Chromium is headed by default and is rendered on the noVNC display. Use
`--headed` explicitly when a command or runbook needs to make this requirement
clear.

If you prefer ChatGPT login instead of `OPENAI_API_KEY`, run this once against the persistent volume:

```bash
docker compose exec app codex login
```

`OPENAI_API_KEY` must be an OpenAI API key. Do not relabel a key for another
provider as an OpenAI key.

## Notes

- Thread history comes from Codex session files under `CODEX_HOME`.
- New threads become durable on the first user message. Codex does not persist an empty thread created on one connection until it has at least one turn.
- `thread/read` is intentionally lossy for some tool details; command outputs are not always replayed by Codex.
- The wrapper does not add any extra permission gates. Safety is delegated entirely to the selected Codex sandbox mode.
