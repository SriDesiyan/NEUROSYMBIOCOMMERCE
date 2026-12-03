$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Write-Host "Starting NeuroSymbioCommerce Vite frontend on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
Push-Location "$Root\frontend"
npm run dev
Pop-Location
