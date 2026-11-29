@echo off
cd /d "%~dp0"

if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
    call venv\Scripts\pip install -r requirements.txt
)

echo Starting SlimPrompt (config: config.json)...
call venv\Scripts\python main.py