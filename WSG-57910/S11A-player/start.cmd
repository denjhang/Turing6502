@echo off
cd /d "%~dp0"
python -B -X utf8 -c "import urllib.request,json; assert json.load(urllib.request.urlopen('http://127.0.0.1:18308/state',timeout=2)).get('board')=='S11D R2'" >nul 2>&1
if not errorlevel 1 (
  start "" "http://127.0.0.1:18308/"
  exit /b
)
python -B -X utf8 server.py --open
if errorlevel 1 pause
