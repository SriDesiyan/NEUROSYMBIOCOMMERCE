$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Write-Host "=== NeuroSymbioCommerce Setup (Team TECH AVERIX) ===" -ForegroundColor Cyan

if (!(Test-Path "$Root\.venv")) {
    Write-Host "Creating Python 3.10 virtual environment..."
    uv venv "$Root\.venv" --python 3.10
}

Write-Host "Installing Python dependencies..."
uv pip install --python "$Root\.venv\Scripts\python.exe" -r "$Root\backend\requirements.txt"

Write-Host "Installing frontend Node dependencies..."
Push-Location "$Root\frontend"
npm install
npm run build
Pop-Location

if (!(Test-Path "$Root\.env")) {
    Copy-Item "$Root\.env.example" "$Root\.env"
    Write-Host "Created default .env from .env.example."
}

Write-Host "Setup complete." -ForegroundColor Green
