# Windows Setup

## Requirements

- Windows 10/11
- Python managed through `uv`
- Ollama
- mkcert for local HTTPS certificates
- Optional: Piper / Whisper / Tesseract

## Install dependencies

```powershell
uv sync
```

Optional:

```powershell
uv add pypdf piper-tts pillow pytesseract
```

## Pull local models

```powershell
ollama pull llama3.2
ollama pull nomic-embed-text
```

## Generate a token

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Set it for the current shell:

```powershell
$env:ITALIAN_TUTOR_TOKEN="PASTE_GENERATED_TOKEN"
```

## Compile check

```powershell
uv run python -m compileall .\src\italian_agents
```

## Start server

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_secure_tutor_stable.ps1
```

Open:

```text
https://localhost:8443/app/?v=38d
```

## Smoke tests

First keep the server running.

Then open a second PowerShell:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_http_smoke_tests.ps1 -Token "PASTE_TOKEN"
```

Expected:

```text
Passed: 15
Failed: 0
All HTTP smoke tests passed.
```
