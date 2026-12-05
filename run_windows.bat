@echo off
REM Nirbhor - one-click start on Windows (Python 3.10+ from python.org, "Add to PATH" ticked)
cd /d "%~dp0"
if not exist venv ( python -m venv venv )
call venv\Scripts\activate
pip install -r requirements.txt
if not exist .env ( copy .env.example .env )
echo.
echo Open http://localhost:5000 in your browser.  Press Ctrl+C to stop.
python run.py
pause
