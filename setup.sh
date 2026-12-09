#!/usr/bin/env bash
# Create .venv in the project folder and install pinned packages.
#   ./setup.sh            full install (app + CLI + tests)
#   ./setup.sh --core     pandas, openpyxl, pyyaml only (CLI, workbook, static snapshot)
# Offline: put wheel files in ./wheels and the install uses only those.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)'; then
  echo "Python 3.12 or newer is required for the pinned numpy (found: $("$PY" --version 2>&1)). Set PYTHON=/path/to/python3." >&2
  exit 1
fi

REQ=requirements.txt
[ "${1:-}" = "--core" ] && REQ=requirements-core.txt

[ -d .venv ] || "$PY" -m venv .venv
# A venv made by uv has no pip; ensurepip adds it from the copy bundled with Python, offline.
if ! .venv/bin/python -m pip --version >/dev/null 2>&1 && ! .venv/bin/python -m ensurepip --upgrade >/dev/null 2>&1; then
  echo ".venv has no pip and ensurepip is unavailable. Remove .venv and run this again, or install with" >&2
  echo "  uv pip install --python .venv/bin/python -r $REQ" >&2
  exit 1
fi

PIP_ARGS=()
if [ -d wheels ]; then
  PIP_ARGS=(--no-index --find-links wheels)
fi

install() {
  .venv/bin/python -m pip install --disable-pip-version-check "${PIP_ARGS[@]+"${PIP_ARGS[@]}"}" -r "$1"
}

if [ "${1:-}" = "--core" ]; then
  install requirements-core.txt
elif ! install requirements.txt; then
  echo
  echo "Full install failed. Installing the core set instead: the CLI, workbook and static"
  echo "snapshot work; the Streamlit app does not." >&2
  install requirements-core.txt
fi

echo
echo "Done. Check the pipeline:  .venv/bin/python -m ticket_analysis check"
if .venv/bin/python -c 'import streamlit' 2>/dev/null; then
  echo "Start the app:             ./run.sh"
fi
