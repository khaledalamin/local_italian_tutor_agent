# Phase 17 — UX Polish + Speed Optimization

This phase makes the app feel more like a polished product and less like a developer dashboard.

## What changed

### Better user experience
- Friendlier Home dashboard
- Clear quick actions
- Better "Today’s Master Plan" progress bar
- Cleaner Settings area
- Advanced Data Center hidden inside an expandable section
- Toast notifications
- Top loading bar
- Better wording across Home actions

### Faster feeling app
- New `/dashboard/quick` endpoint
- Dashboard cache with short TTL
- `/dashboard/refresh` endpoint
- `/performance/cache` and `/performance/cache/clear`
- Frontend now uses quick dashboard loading
- Optional text-first replies through `/chat-text`

### Text-first mode
Settings now includes:

```text
Text-first replies for speed
```

When enabled, normal chat uses `/chat-text`, which returns a text answer without waiting for Piper audio. This is much faster for mobile use.

When you need spoken answers, turn off text-first mode or use the voice-related flows.

### Improved environment checker
The old check looked for a global `piper` command and could report a false warning.

The new checker tests:

```powershell
uv run piper --help
uv run python -c "import pypdf; print('pypdf OK')"
```

This matches your actual uv-based project setup.

## Files included

```text
src/italian_agents/performance_cache.py
src/italian_agents/api_server.py
frontend/mobile/index.html
frontend/mobile/service-worker.js
tools/check_environment.ps1
README_PHASE17_UX_SPEED_POLISH.md
```

The zip also includes the full previous Phase 11–16 code so you can copy it safely as one integrated package.

## Install

Copy this package into your project root:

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
https://YOUR-IP:8443/app/?v=18
```

Use `?v=18`, not `/v18`.

## First test checklist

1. Home loads with progress bar.
2. Chat sends quickly with text-first mode.
3. Settings contains Text-first replies for speed.
4. Settings → Data Center is hidden in an expandable section.
5. Settings → Data Center → Database Health works.
6. Progress → Analytics Dashboard works.
7. Review → Grammar Review still works.
8. Patente → Mini Exam still works.
9. Run the new checker:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\check_environment.ps1
```

## Important note

If you want spoken audio for every reply, disable:

```text
Text-first replies for speed
```

Text-first mode is designed to make the app feel fast on mobile.
