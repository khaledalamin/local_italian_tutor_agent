Write-Host ""
Write-Host "============================================"
Write-Host " Optional OCR Installer Helper"
Write-Host "============================================"
Write-Host ""

Write-Host "Installing Python OCR packages..." -ForegroundColor Cyan
uv add pillow pytesseract

Write-Host ""
Write-Host "Important:" -ForegroundColor Yellow
Write-Host "pytesseract also requires the Tesseract desktop app."
Write-Host "Install it manually on Windows, then restart PowerShell."
Write-Host ""
Write-Host "Common Windows option:"
Write-Host "winget install UB-Mannheim.TesseractOCR"
Write-Host ""
Write-Host "After installing, test with:"
Write-Host "uv run python -c `"import pytesseract; print(pytesseract.get_tesseract_version())`""
