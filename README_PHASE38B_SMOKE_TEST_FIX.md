# Phase 38B — PowerShell Smoke Test Fix

This patch fixes `tools/run_smoke_tests.ps1`.

## What was wrong

The previous script used Bash-style heredoc syntax:

```powershell
uv run python - <<'PY'
```

PowerShell does not support that syntax, so it reported:

```text
Missing file specification after redirection operator.
The '<' operator is reserved for future use.
```

## Install

Copy this file into your project:

```text
tools/run_smoke_tests.ps1
```

Replace the old one.

Then run:

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_smoke_tests.ps1
```
