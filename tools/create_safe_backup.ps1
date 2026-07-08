Write-Host ""
Write-Host "============================================"
Write-Host " Create Safe Local Backup"
Write-Host "============================================"
Write-Host ""

$ErrorActionPreference = "Stop"

$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$OutDir = Join-Path (Get-Location) "outputs\manual_backups"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$ZipPath = Join-Path $OutDir "local_tutor_safe_backup_$Stamp.zip"

$Items = @(
    "src",
    "frontend",
    "tools",
    "outputs",
    "README*.md",
    "pyproject.toml",
    "uv.lock",
    ".gitignore",
    ".env.example"
)

$Existing = @()
foreach ($item in $Items) {
    if (Test-Path $item) {
        $Existing += (Join-Path (Get-Location) $item)
    }
}

Compress-Archive -Path $Existing -DestinationPath $ZipPath -Force

Write-Host "Backup created:" -ForegroundColor Green
Write-Host $ZipPath
