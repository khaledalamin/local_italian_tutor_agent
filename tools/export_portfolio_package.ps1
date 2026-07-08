Write-Host ""
Write-Host "============================================"
Write-Host " Export Portfolio Package"
Write-Host "============================================"
Write-Host ""

$ErrorActionPreference = "Stop"

$ProjectDir = (Get-Location).Path
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$PortfolioDir = Join-Path $ProjectDir "outputs\portfolio_export_$Stamp"
New-Item -ItemType Directory -Force -Path $PortfolioDir | Out-Null

Write-Host "[1/4] Creating portfolio docs..." -ForegroundColor Cyan
uv run python -c "from italian_agents.portfolio_export import create_portfolio_readme, create_demo_script; create_portfolio_readme(); create_demo_script(); print('Portfolio docs generated')"

Write-Host "[2/4] Copying documentation..." -ForegroundColor Cyan
Copy-Item ".\README_PHASE*.md" -Destination $PortfolioDir -ErrorAction SilentlyContinue
Copy-Item ".\outputs\portfolio\*.md" -Destination $PortfolioDir -ErrorAction SilentlyContinue

Write-Host "[3/4] Copying source overview..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path (Join-Path $PortfolioDir "src_overview") | Out-Null
Copy-Item ".\src\italian_agents\*.py" -Destination (Join-Path $PortfolioDir "src_overview") -ErrorAction SilentlyContinue

Write-Host "[4/4] Creating zip..." -ForegroundColor Cyan
$ZipPath = Join-Path $ProjectDir "outputs\local_tutor_portfolio_$Stamp.zip"
Compress-Archive -Path "$PortfolioDir\*" -DestinationPath $ZipPath -Force

Write-Host "Portfolio zip created:" -ForegroundColor Green
Write-Host $ZipPath
