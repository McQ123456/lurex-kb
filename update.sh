#!/bin/sh
# Local preview of an update: sync -> build -> quality check. The live site is published by GitHub Actions
# (.github/workflows/update.yml) every day at 04:00 Melbourne and on every push to main.
# Stops at the first failure, so nothing that fails check.py ever goes live.
#   sh update.sh                 normal daily update
#   NOTE="Policy: ..." sh update.sh   also writes a line in the public change log
set -e
cd "$(dirname "$0")"
run() { uv run -q --python 3.12 --with markdown --with markdownify --with beautifulsoup4 python -I "$@"; }
run sync.py
run build.py
run check.py || { echo "QUALITY CHECK FAILED: not deployed. See check-report.md"; exit 1; }
echo "Built and checked locally. Publishing happens on GitHub: push to main (or wait for the daily run),"
echo "and GitHub Actions repeats sync -> build -> check -> deploy in the cloud."
