@echo off
rem Opens Taimanin RPGX (FANZA GAMES, R18) in a window with only the game.
cd /d "%~dp0"
set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
%PY% launch.py --r18 %* || pause
