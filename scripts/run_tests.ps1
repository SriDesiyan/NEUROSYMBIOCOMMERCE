$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Py = "$Root\.venv\Scripts\python.exe"
Write-Host "Running NeuroSymbioCommerce Test Suite (Pytest + Hypothesis)..." -ForegroundColor Cyan
& $Py -m pytest "$Root\tests" -v
