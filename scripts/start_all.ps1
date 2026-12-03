$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Write-Host "Launching NeuroSymbioCommerce Full Stack (Backend + Frontend)..." -ForegroundColor Cyan

$BackendProc = Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "$Root\scripts\start_backend.ps1" -PassThru
Start-Sleep -Seconds 2
$FrontendProc = Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "$Root\scripts\start_frontend.ps1" -PassThru

Write-Host "Backend PID: $($BackendProc.Id) | Frontend PID: $($FrontendProc.Id)" -ForegroundColor Green
Write-Host "Open Command Center at: http://127.0.0.1:5173" -ForegroundColor Yellow
Write-Host "Stop either window or run Stop-Process -Id $($BackendProc.Id),$($FrontendProc.Id) to shut down."
