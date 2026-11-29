# SlimPrompt Startup Script (PowerShell)
# Run with: powershell -ExecutionPolicy Bypass -File start.ps1

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $scriptDir

if (-not (Test-Path "venv")) {
    Write-Host "Creating virtual environment..."
    python -m venv venv
    & .\venv\Scripts\pip install -r requirements.txt
}

Write-Host "Starting SlimPrompt (config: config.json)..."
& .\venv\Scripts\python main.py