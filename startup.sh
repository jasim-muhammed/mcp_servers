#!/bin/sh
set -eu

export PORT="${PORT:-${WEBSITES_PORT:-8000}}"
export PYTHONUNBUFFERED=1

exec python3 app.py
