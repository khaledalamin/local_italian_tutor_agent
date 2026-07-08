# Phase 7C — Patente B Theory Coach

This package adds an Italian driving-license theory coach for the Patente B theory exam.

## New files

```text
src/italian_agents/patente_store.py
src/italian_agents/patente_coach.py
```

## Updated files

```text
src/italian_agents/api_server.py
frontend/mobile/index.html
frontend/mobile/service-worker.js
```

## Features

- Patente tab in the phone app
- topic selection
- daily theory lesson
- true/false quiz practice
- answer tracking
- weak topic summary
- paste-a-question explanation tool
- local progress saved in outputs/patente_b_theory_progress.json

## Run

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
uv run python -m compileall .\src\italian_agents
.\run_secure_tutor.ps1
```

Open:

```text
https://YOUR-IP:8443/app/?v=13
```

Use the new **Patente** tab.

## Important

This is a study coach and practice generator. It is not a replacement for official ministerial quiz databases or a certified driving school. For official practice, use official quiz lists and your driving school materials.
