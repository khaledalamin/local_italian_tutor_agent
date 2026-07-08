# Phase 38F — HTTP Smoke Test POST JSON Fix

The app/server is healthy. Your previous HTTP smoke test showed:

```text
13 GET endpoints passed
2 POST endpoints failed with 422 JSON decode error
```

That means the API endpoints are reachable. The remaining problem was the PowerShell/curl JSON body quoting for POST requests.

This patch writes POST JSON into a temporary `.json` file and sends it with:

```powershell
--data-binary "@tempfile.json"
```

That avoids PowerShell quote-escaping problems.

## Install

Replace only this file:

```text
tools/run_http_smoke_tests.ps1
```

## Run

Keep the stable server running.

In a second PowerShell:

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_http_smoke_tests.ps1 -Token "LT8IqAUqhQXvTJ50Cxe6kZZc70tMQ8riMNVfQVqT2hw"
```

Expected:

```text
Passed: 15
Failed: 0
All HTTP smoke tests passed.
```
