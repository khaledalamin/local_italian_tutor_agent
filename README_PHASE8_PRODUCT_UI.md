# Phase 8 — Product UI + Performance Cleanup

This package replaces the developer-style tab interface with a cleaner product-style mobile app:

- Home
- Chat
- Patente
- Review
- Progress
- Settings

## Files included

```text
src/italian_agents/api_server.py
src/italian_agents/patente_store.py
src/italian_agents/patente_coach.py
frontend/mobile/index.html
frontend/mobile/service-worker.js
```

## Install

Copy this package into your existing project root:

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
```

Then compile:

```powershell
uv run python -m compileall .\src\italian_agents
```

Restart:

```powershell
.\run_secure_tutor.ps1
```

Open on phone:

```text
https://YOUR-IP:8443/app/?v=14
```

Use `?v=14`, not `/v14`.

## New structure

The app now has a bottom navigation:

```text
Home | Chat | Patente | Review | Progress | Settings
```

## Improvements

- Cleaner dashboard
- Less clutter
- Bigger mobile buttons
- Lazy loading for Review, Patente, and Progress
- Session controls moved into Chat
- Diagnostics moved into Settings
- Patente coach kept inside its own product area
- Review tab focused on vocabulary spaced repetition
- Progress page combines vocabulary, Patente, sessions, and reports
