$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Py = "$Root\.venv\Scripts\python.exe"
$env:PYTHONPATH = "$Root\backend;$Root"
Write-Host "Starting NeuroSymbioCommerce FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
& $Py -m uvicorn app.main:app --app-dir "$Root\backend" --host 127.0.0.1 --port 8000
