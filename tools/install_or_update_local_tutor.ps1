Write-Host ""
Write-Host "============================================"
Write-Host " Local Italian Tutor Installer / Updater"
Write-Host "============================================"
Write-Host ""

$ErrorActionPreference = "Stop"

if (!(Test-Path ".\pyproject.toml")) {
    Write-Host "Run this script from the project root." -ForegroundColor Red
    exit 1
}

Write-Host "[1/5] Installing Python dependencies..." -ForegroundColor Cyan
uv sync
uv add pypdf piper-tts

Write-Host "[2/5] Compiling source..." -ForegroundColor Cyan
uv run python -m compileall .\src\italian_agents

Write-Host "[3/5] Checking API import..." -ForegroundColor Cyan
uv run python -c "from italian_agents.api_server import app; print('API import OK')"

Write-Host "[4/5] Creating desktop shortcut..." -ForegroundColor Cyan
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\create_desktop_shortcut.ps1

Write-Host "[5/5] Running environment check..." -ForegroundColor Cyan
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\check_environment.ps1

Write-Host ""
Write-Host "Done. Start the app with:" -ForegroundColor Green
Write-Host ".\run_secure_tutor.ps1"
