@echo off
title Taimanin RPG Translator - keep open while playing
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  python -m venv .venv && .venv\Scripts\python -m pip install -r requirements.txt
)
.venv\Scripts\python trpgx.py app
pause
