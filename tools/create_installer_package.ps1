Write-Host ""
Write-Host "============================================"
Write-Host " Create Installer-Ready Package"
Write-Host "============================================"
Write-Host ""

$ErrorActionPreference = "Stop"

$ProjectDir = (Get-Location).Path
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$OutZip = Join-Path $ProjectDir "local_italian_tutor_installer_ready_$Stamp.zip"

$Items = @(
    "src",
    "frontend",
    "tools",
    "models",
    "run_secure_tutor.ps1",
    "pyproject.toml",
    "uv.lock",
    "README_PHASE24_TO_31_ULTIMATE_APP.md",
    "README_PHASE32_TO_38_PRODUCT_HARDENING.md"
)

$Existing = @()
foreach ($item in $Items) {
    if (Test-Path $item) {
        $Existing += (Join-Path $ProjectDir $item)
    }
}

Compress-Archive -Path $Existing -DestinationPath $OutZip -Force

Write-Host "Installer-ready zip created:" -ForegroundColor Green
Write-Host $OutZip
