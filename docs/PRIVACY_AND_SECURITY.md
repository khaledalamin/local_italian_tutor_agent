# Privacy and Security

## Local-first design

The app is designed to run locally on the user's machine.

Private user data should remain inside:

```text
outputs/
```

## Never commit

```text
outputs/
certs/
.env
*.pem
*.key
*.crt
local API tokens
session files
audio files
local model files
```

## Token

The backend uses `X-App-Token`.

Generate a token:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Set token:

```powershell
$env:ITALIAN_TUTOR_TOKEN="PASTE_TOKEN"
```

## Before public GitHub

Run:

```powershell
git status
git diff --cached
```

Search for accidental secrets:

```powershell
Select-String -Path .\**\* -Pattern "LT8IqAU|ITALIAN_TUTOR_TOKEN|BEGIN PRIVATE KEY" -ErrorAction SilentlyContinue
```

Do not publish the repository until the search is clean.
