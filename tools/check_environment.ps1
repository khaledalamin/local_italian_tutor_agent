Write-Host ""
Write-Host "============================================"
Write-Host " Local Tutor Environment Check"
Write-Host "============================================"
Write-Host ""

$ErrorActionPreference = "Continue"

function Check-Command($name, $hint) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($cmd) {
        Write-Host "[OK] $name found: $($cmd.Source)" -ForegroundColor Green
    } else {
        Write-Host "[MISSING] $name" -ForegroundColor Yellow
        Write-Host "  Hint: $hint" -ForegroundColor Yellow
    }
}

function Check-Uv-Command($commandName, $args, $hint) {
    Write-Host "[CHECK] uv run $commandName $args" -ForegroundColor Cyan
    $output = uv run $commandName $args 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] $commandName works through uv run" -ForegroundColor Green
    } else {
        Write-Host "[MISSING/FAILED] $commandName through uv run" -ForegroundColor Yellow
        Write-Host "  Hint: $hint" -ForegroundColor Yellow
        Write-Host "  Output: $output" -ForegroundColor DarkGray
    }
}

Check-Command "uv" "Install uv from https://docs.astral.sh/uv/"
Check-Command "ollama" "Install Ollama and run: ollama pull llama3.2"
Check-Command "mkcert" "Install with: winget install FiloSottile.mkcert"

Write-Host ""
Write-Host "Python package commands:"
Check-Uv-Command "python" "--version" "Python should be managed by uv."
Check-Uv-Command "piper" "--help" "Run: uv add piper-tts"
Check-Uv-Command "python" "-c `"import pypdf; print('pypdf OK')`"" "Run: uv add pypdf"

Write-Host ""
Write-Host "Project files:"
$files = @(
    "pyproject.toml",
    "run_secure_tutor.ps1",
    "src\italian_agents\api_server.py",
    "frontend\mobile\index.html",
    "models\piper\it_IT-paola-medium\it_IT-paola-medium.onnx",
    "models\whisper\base"
)

foreach ($file in $files) {
    if (Test-Path $file) {
        Write-Host "[OK] $file" -ForegroundColor Green
    } else {
        Write-Host "[MISSING] $file" -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "Compile check:"
uv run python -m compileall .\src\italian_agents

Write-Host ""
Write-Host "API import check:"
uv run python -c "from italian_agents.api_server import app; print('API import OK')"

Write-Host ""
Write-Host "Done."
