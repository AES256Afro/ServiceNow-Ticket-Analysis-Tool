#!/usr/bin/env bash
# Start the app on http://127.0.0.1:8501 (loopback only; settings in .streamlit/config.toml) and open it in the
# browser. When it is already running, only open it: a second start would stop on the busy port. With arguments
# (another port, say) it starts Streamlit as given and opens nothing, since the address may differ.
set -euo pipefail
cd "$(dirname "$0")"
APP=ticket_analysis/app/streamlit_app.py
# Without this, a first run before setup.sh, or after setup.sh --core, stopped on "No such file or directory".
if [ ! -x .venv/bin/streamlit ]; then
  if [ -x .venv/bin/python ]; then
    echo "Streamlit is not installed in .venv (setup.sh --core leaves it out): run ./setup.sh for the app." >&2
  else
    echo "No .venv here yet: run ./setup.sh first, then ./run.sh." >&2
  fi
  exit 1
fi
if [ "$#" -gt 0 ]; then
  exec .venv/bin/streamlit run "$APP" --server.address 127.0.0.1 "$@"
fi
URL=http://127.0.0.1:8501
up() { curl -fs "$URL/_stcore/health" >/dev/null 2>&1; }
show() {
  if command -v open >/dev/null 2>&1; then open "$URL"
  elif command -v xdg-open >/dev/null 2>&1; then xdg-open "$URL" >/dev/null 2>&1 &
  else echo "Open $URL in a browser."
  fi
}
if up; then
  echo "Already running at $URL"
  show
  exit 0
fi
.venv/bin/streamlit run "$APP" --server.address 127.0.0.1 &
pid=$!
trap 'kill "$pid" 2>/dev/null' INT TERM
for _ in $(seq 1 60); do
  if up; then show; break; fi
  kill -0 "$pid" 2>/dev/null || break
  sleep 0.5
done
wait "$pid"
