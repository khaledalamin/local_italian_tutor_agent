# Phase 38D — Stable Launcher + HTTP Smoke Test Fix

This patch fixes two issues found during Phase 38C testing.

## Fixed issues

### 1. PowerShell variable parse error

The stable launcher had:

```powershell
https://$IP:$Port/app/?v=38c
```

PowerShell interprets `$IP:` as a drive-style variable reference. Fixed with:

```powershell
https://${IP}:${Port}/app/?v=38d
```

### 2. HTTP smoke test was run with placeholder token / no running server

The HTTP smoke test now stops early if the token is still:

```text
PASTE_TOKEN_PRINTED_BY_SERVER
```

It also prints token length and clearer causes.

## Install

Copy this package into your project root and replace files.

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
uv run python -m compileall .\src\italian_agents
```

## Start stable server

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_secure_tutor_stable.ps1
```

Open:

```text
https://localhost:8443/app/?v=38d
```

## Run HTTP smoke tests

Keep the server running. Open a second PowerShell:

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_http_smoke_tests.ps1 -Token "REAL_TOKEN_PRINTED_BY_SERVER"
```

Do not use the placeholder token.

## Quick verification

```powershell
Select-String -Path .\tools\run_secure_tutor_stable.ps1 -Pattern '\$\{IP\}:\$\{Port\}'
Select-String -Path .\src\italian_agents\app_version.py -Pattern '0.38.2|v38d'
```
