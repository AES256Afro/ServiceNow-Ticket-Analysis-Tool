#!/usr/bin/env bash
# Start the app on http://127.0.0.1:8501 (loopback only; settings in .streamlit/config.toml).
set -euo pipefail
cd "$(dirname "$0")"
exec .venv/bin/streamlit run ticket_analysis/app/streamlit_app.py --server.address 127.0.0.1 "$@"
