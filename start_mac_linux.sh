#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
source .venv/bin/activate
python -m pip install -r requirements.txt
if [ ! -f .env ]; then cp .env.example .env; fi
echo "请确认 .env 中已填写 OPENAI_API_KEY；未填写时只能使用本地计算和记录。"
python -m uvicorn app:app --host 0.0.0.0 --port 8000
