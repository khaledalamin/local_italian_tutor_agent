Write-Host ""
Write-Host "============================================"
Write-Host " Starting Local Italian Tutor"
Write-Host "============================================"
Write-Host ""

$ErrorActionPreference = "Continue"

if (!(Test-Path ".\pyproject.toml")) {
    Write-Host "Run this from the project root." -ForegroundColor Red
    exit 1
}

Write-Host "[1/4] Checking Ollama..." -ForegroundColor Cyan
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if ($ollama) {
    $ollamaProcesses = Get-Process ollama -ErrorAction SilentlyContinue
    if (!$ollamaProcesses) {
        Write-Host "Starting Ollama..." -ForegroundColor Yellow
        Start-Process -FilePath "ollama" -WindowStyle Minimized
        Start-Sleep -Seconds 3
    } else {
        Write-Host "Ollama appears to be running." -ForegroundColor Green
    }
} else {
    Write-Host "Ollama not found. Start it manually first." -ForegroundColor Yellow
}

Write-Host "[2/4] Checking source compile..." -ForegroundColor Cyan
uv run python -m compileall .\src\italian_agents

Write-Host "[3/4] Starting tutor server..." -ForegroundColor Cyan
Write-Host "A new server window will open. Keep it running." -ForegroundColor Yellow
Start-Process powershell.exe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PWD\run_secure_tutor.ps1`"" -WorkingDirectory $PWD

Start-Sleep -Seconds 5

Write-Host "[4/4] Opening local app..." -ForegroundColor Cyan
Start-Process "https://localhost:8443/app/?v=31"

Write-Host ""
Write-Host "Phone URL is printed by run_secure_tutor.ps1 in the server window." -ForegroundColor Green
Write-Host "Use ?v=31 to bypass cache."
