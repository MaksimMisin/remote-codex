#!/bin/sh
set -eu

display="${DISPLAY:-:99}"
vnc_port="${VNC_PORT:-5900}"
novnc_port="${NOVNC_PORT:-6080}"
token_file="${CODEX_APP_SERVER_TOKEN_FILE:-/codex-home/app-server.capability-token}"

mkdir -p "$(dirname "$token_file")"
if [ -n "${CODEX_APP_SERVER_TOKEN:-}" ]; then
  umask 077
  printf '%s' "$CODEX_APP_SERVER_TOKEN" >"$token_file"
elif [ -r "$token_file" ]; then
  CODEX_APP_SERVER_TOKEN="$(cat "$token_file")"
else
  umask 077
  CODEX_APP_SERVER_TOKEN="$(od -An -N32 -tx1 /dev/urandom | tr -d '[:space:]')"
  printf '%s' "$CODEX_APP_SERVER_TOKEN" >"$token_file"
fi
chmod 600 "$token_file"
export CODEX_APP_SERVER_TOKEN CODEX_APP_SERVER_TOKEN_FILE="$token_file"

Xvfb "$display" \
  -screen 0 "${BROWSER_SCREEN:-1440x1000x24}" \
  -ac \
  +extension GLX \
  +render \
  -noreset \
  -nolisten tcp \
  >/tmp/xvfb.log 2>&1 &

for _ in $(seq 1 50); do
  if [ -S "/tmp/.X11-unix/X${display#:}" ]; then
    break
  fi
  sleep 0.1
done

openbox --display "$display" >/tmp/openbox.log 2>&1 &

x11vnc \
  -display "$display" \
  -forever \
  -shared \
  -nopw \
  -localhost \
  -rfbport "$vnc_port" \
  >/tmp/x11vnc.log 2>&1 &

websockify \
  --web=/usr/share/novnc \
  "$novnc_port" \
  "127.0.0.1:$vnc_port" \
  >/tmp/novnc.log 2>&1 &

exec "$@"
