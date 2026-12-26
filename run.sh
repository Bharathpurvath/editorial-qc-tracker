#!/usr/bin/env bash
# Rebuild everything from scratch: invented log -> cleaned database -> dashboard.
set -e
python3 scripts/generate_logs.py
python3 scripts/clean_load.py
streamlit run app.py
