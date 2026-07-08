# Phase 38C — Windows Stability + HTTP Smoke Tests

This patch is for the state after Phase 32–38 when the app compiles, imports, and runs, but Windows sometimes prints noisy connection-reset tracebacks.

## Why this patch exists

On Windows, Python's default Proactor event loop can sometimes print noisy errors like:

```text
ConnectionResetError: [WinError 10054] An existing connection was forcibly closed by the remote host
```

In your logs, the server continued working and endpoints returned `200 OK`, so this was log noise rather than a fatal app crash.

This patch adds a stable Windows launcher that uses:

```python
asyncio.WindowsSelectorEventLoopPolicy()
```

and adds real HTTP smoke tests for a running server.

## New / updated files

```text
src/italian_agents/server_launcher.py
src/italian_agents/app_version.py
src/italian_agents/api_server.py
frontend/mobile/index.html
frontend/mobile/service-worker.js
tools/run_secure_tutor_stable.ps1
tools/run_http_smoke_tests.ps1
tools/final_product_checklist.ps1
README_PHASE38C_WINDOWS_STABILITY.md
```

## Install

Copy the package contents into your project root and replace files.

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
uv run python -m compileall .\src\italian_agents
```

## Start in stable mode

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_secure_tutor_stable.ps1
```

Open:

```text
https://localhost:8443/app/?v=38c
```

or on phone:

```text
https://YOUR-IP:8443/app/?v=38c
```

## Run HTTP smoke tests

Open a second PowerShell window while the server is running:

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
$env:ITALIAN_TUTOR_TOKEN="PASTE_THE_TOKEN_PRINTED_BY_THE_SERVER"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_http_smoke_tests.ps1
```

Or pass it directly:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_http_smoke_tests.ps1 -Token "PASTE_TOKEN"
```

## Final checklist

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\final_product_checklist.ps1
```

## Notes

- This patch does not remove features.
- It adds a quieter Windows server launcher.
- It adds real HTTP checks after the server is running.
- It changes the app version to `0.38.1`.
- It uses `?v=38c` to force frontend cache refresh.
