Write-Host ""
Write-Host "============================================"
Write-Host " Prepare GitHub Repository"
Write-Host "============================================"
Write-Host ""

$ErrorActionPreference = "Stop"

if (!(Test-Path ".\pyproject.toml")) {
    Write-Host "Run this from the project root." -ForegroundColor Red
    exit 1
}

Write-Host "[1/6] Creating safe backup..." -ForegroundColor Cyan
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\create_safe_backup.ps1

Write-Host "[2/6] Checking important ignore rules..." -ForegroundColor Cyan
if (!(Test-Path ".\.gitignore")) {
    Write-Host ".gitignore missing. Copy the provided .gitignore first." -ForegroundColor Red
    exit 1
}

Write-Host "[3/6] Checking for obvious secrets..." -ForegroundColor Cyan
$SecretHits = Select-String -Path .\src\*,.\tools\*,.\frontend\* -Pattern "LT8IqAU|BEGIN PRIVATE KEY|ITALIAN_TUTOR_TOKEN\s*=" -Recurse -ErrorAction SilentlyContinue
if ($SecretHits) {
    Write-Host "Potential secrets found:" -ForegroundColor Yellow
    $SecretHits
    Write-Host "Review before public GitHub." -ForegroundColor Yellow
}

Write-Host "[4/6] Initializing git if needed..." -ForegroundColor Cyan
if (!(Test-Path ".\.git")) {
    git init
}

Write-Host "[5/6] Git status..." -ForegroundColor Cyan
git status --short

Write-Host "[6/6] Suggested next commands:" -ForegroundColor Green
Write-Host ""
Write-Host "git add README.md LICENSE .gitignore .env.example docs src frontend tools pyproject.toml uv.lock"
Write-Host "git status"
Write-Host "git commit -m `"Initial local AI tutor portfolio project`""
Write-Host "git branch -M main"
Write-Host "git remote add origin https://github.com/YOUR_USERNAME/private-local-ai-tutor.git"
Write-Host "git push -u origin main"
