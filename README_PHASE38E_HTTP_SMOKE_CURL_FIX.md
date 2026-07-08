# Phase 38E — HTTP Smoke Test curl.exe Fix

Your stable server worked correctly. The browser and server logs showed many GET and POST endpoints returning `200 OK`, including `/version`, `/settings`, `/dashboard/quick`, `/qa/self-test`, and more.

However, the PowerShell HTTP smoke script still failed many GET requests with:

```text
The underlying connection was closed: An unexpected error occurred on a send.
```

This points to `Invoke-RestMethod` / Windows PowerShell HTTPS behavior, not the FastAPI app itself.

This patch replaces the HTTP smoke test internals with `curl.exe`:

```powershell
curl.exe -k --http1.1 -H "Connection: close" ...
```

## Install

Replace:

```text
tools/run_http_smoke_tests.ps1
```

with the patched file.

## Run

Keep the stable server running in the first PowerShell window.

In a second PowerShell window:

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_http_smoke_tests.ps1 -Token "REAL_TOKEN_PRINTED_BY_SERVER"
```

For your current server token:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_http_smoke_tests.ps1 -Token "LT8IqAUqhQXvTJ50Cxe6kZZc70tMQ8riMNVfQVqT2hw"
```

## Quick manual check

```powershell
curl.exe -k https://localhost:8443/health
curl.exe -k -H "X-App-Token: LT8IqAUqhQXvTJ50Cxe6kZZc70tMQ8riMNVfQVqT2hw" https://localhost:8443/version
```
