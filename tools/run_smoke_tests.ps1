Write-Host ""
Write-Host "============================================"
Write-Host " Local Tutor Smoke Tests"
Write-Host "============================================"
Write-Host ""

$ErrorActionPreference = "Continue"

Write-Host "[1/4] Compile source" -ForegroundColor Cyan
uv run python -m compileall .\src\italian_agents
if ($LASTEXITCODE -ne 0) { Write-Host "Compile failed" -ForegroundColor Red; exit 1 }

Write-Host "[2/4] API import" -ForegroundColor Cyan
uv run python -c "from italian_agents.api_server import app; print('API import OK')"
if ($LASTEXITCODE -ne 0) { Write-Host "API import failed" -ForegroundColor Red; exit 1 }

Write-Host "[3/4] Self-test module" -ForegroundColor Cyan
uv run python -c "from italian_agents.self_test import run_self_test; import json; print(json.dumps(run_self_test(), ensure_ascii=False, indent=2))"

Write-Host "[4/4] Key modules" -ForegroundColor Cyan
uv run python - <<'PY'
modules = [
    "italian_agents.knowledge_base",
    "italian_agents.vector_knowledge",
    "italian_agents.road_sign_trainer",
    "italian_agents.ocr_import",
    "italian_agents.pronunciation_trainer",
    "italian_agents.scenario_game",
    "italian_agents.visual_charts",
    "italian_agents.sqlite_migration",
    "italian_agents.onboarding_store",
    "italian_agents.user_profile_store",
    "italian_agents.portfolio_export",
]
import importlib
for m in modules:
    importlib.import_module(m)
    print("OK", m)
PY

Write-Host ""
Write-Host "Smoke tests complete." -ForegroundColor Green
