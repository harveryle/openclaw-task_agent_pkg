#!/usr/bin/env bash
set -euo pipefail
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp -n .env.example .env || true
python -m app.init_db
echo "Done. Edit .env then run:"
echo "source .venv/bin/activate && python -m app.telegram_bot"
