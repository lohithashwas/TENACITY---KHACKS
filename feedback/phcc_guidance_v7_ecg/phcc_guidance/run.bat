@echo off
cd /d %~dp0
if not exist .venv (
  python -m venv .venv
  call .venv\Scripts\activate.bat
  pip install -r requirements.txt
  python scripts\download_models.py
) else (
  call .venv\Scripts\activate.bat
)
python scripts\aadhaar_gate.py
start "" http://127.0.0.1:8005
python -m phcc.server
