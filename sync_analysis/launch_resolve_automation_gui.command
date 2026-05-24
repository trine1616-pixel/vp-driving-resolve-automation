#!/usr/bin/env bash
cd "$(dirname "$0")"
ROOT_DIR="$(cd .. && pwd)"
export PYTHONPATH="$(pwd)"

if [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  "$ROOT_DIR/.venv/bin/python" -m resolve_automation
else
  python3 -m resolve_automation
fi
