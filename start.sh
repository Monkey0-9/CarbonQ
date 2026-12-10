#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERROR] python3 is required. Install Python 3.10+ and try again."
  exit 1
fi

python3 scripts/setup_and_run.py "$@"
