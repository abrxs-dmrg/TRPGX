@echo off
rem Translate everything (menus, voice lines, story, adult R18 scenes) and build the pack after each part.
rem Lines already translated are skipped, so running it again carries on. Progress: work.json, or the app.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PY=.venv\Scripts\python -u
%PY% trpgx.py translate menus screens names skills items quests battle system profiles voices
%PY% trpgx.py pack
%PY% trpgx.py translate --scene story
%PY% trpgx.py pack
%PY% trpgx.py translate --scene adult
%PY% trpgx.py pack
echo All done.
