@echo off
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
if not exist .env copy .env.example .env
echo 请确认 .env 中已填写 OPENAI_API_KEY；未填写时只能使用本地计算和记录。
python -m uvicorn app:app --host 0.0.0.0 --port 8000
pause
