#!/usr/bin/env bash
# Rebuild everything from scratch: invented log -> cleaned database -> dashboard data.
set -e
python3 scripts/generate_logs.py
python3 scripts/clean_load.py
python3 scripts/build_dashboard.py
echo "Done. Open docs/index.html"
