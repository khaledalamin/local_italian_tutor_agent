$ProjectDir = Split-Path -Parent $PSScriptRoot
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Output = Join-Path $ProjectDir "local_italian_tutor_release_$Stamp.zip"

$Items = @(
    "src",
    "frontend",
    "tools",
    "run_secure_tutor.ps1",
    "pyproject.toml",
    "uv.lock",
    ".gitignore",
    "README_PHASE11_TO_16_MASTER_APP.md"
)

$Existing = @()
foreach ($item in $Items) {
    $path = Join-Path $ProjectDir $item
    if (Test-Path $path) {
        $Existing += $path
    }
}

Compress-Archive -Path $Existing -DestinationPath $Output -Force

Write-Host "Release zip created:" -ForegroundColor Green
Write-Host $Output
