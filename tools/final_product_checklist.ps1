Write-Host ""
Write-Host "============================================"
Write-Host " Final Product Checklist"
Write-Host "============================================"
Write-Host ""

$Items = @(
    "1. Smoke tests pass: tools\run_smoke_tests.ps1",
    "2. Stable server starts: tools\run_secure_tutor_stable.ps1",
    "3. HTTP smoke tests pass: tools\run_http_smoke_tests.ps1",
    "4. Home loads with version 0.38.1",
    "5. Chat sends one text-first message",
    "6. Smart Session starts",
    "7. Knowledge Brain summary loads",
    "8. Vector index builds after uploading material",
    "9. Patente mini exam starts",
    "10. Road Sign Dashboard loads",
    "11. Visual Charts loads",
    "12. QA Self-Test works from UI",
    "13. Error Log is clean",
    "14. Data Center backup completes",
    "15. Portfolio README export completes",
    "16. Installer-ready package export completes"
)

foreach ($item in $Items) {
    Write-Host "[ ] $item"
}

$OutDir = Join-Path (Get-Location) "outputs"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$OutPath = Join-Path $OutDir "final_product_checklist_$Stamp.txt"

@"
Final Product Checklist
Generated: $(Get-Date)

$($Items -join "`r`n")
"@ | Set-Content -Path $OutPath -Encoding UTF8

Write-Host ""
Write-Host "Checklist saved:"
Write-Host $OutPath
Write-Host ""
Write-Host "Use this checklist while preparing the demo video and final portfolio package."
