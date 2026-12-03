$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Py = "$Root\.venv\Scripts\python.exe"
$Kit = Join-Path (Split-Path -Parent $Root) "ps2-selling-to-machines-no-rezolve\ps2-selling-to-machines"

Write-Host "1) Running official PS2 evaluator (210 scenarios)..." -ForegroundColor Cyan
Push-Location $Kit
& $Py evaluate.py --seller ..\..\NeuroSymbioCommerce\competition\official_adapter\seller.py --no-baseline --log ..\..\NeuroSymbioCommerce\results\official_transcripts.jsonl
Pop-Location

Write-Host "2) Running full 7-system comparative ablation & security suite..." -ForegroundColor Cyan
& $Py "$Root\benchmarks\runners\run_all_benchmarks.py"
Write-Host "Benchmarks complete. Inspect $Root\results\" -ForegroundColor Green
