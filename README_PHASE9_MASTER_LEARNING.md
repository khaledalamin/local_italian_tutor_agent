# Phase 9 — Master Learning Engine + Daily Plan

This package adds the app's learning brain: a daily adaptive study plan that connects Italian chat, vocabulary review, Patente B practice, speaking practice, weak-point practice, sessions, and progress.

## Files included

```text
src/italian_agents/master_learning_store.py      # new
src/italian_agents/master_learning_engine.py     # new
src/italian_agents/api_server.py                 # updated
src/italian_agents/patente_store.py              # included
src/italian_agents/patente_coach.py              # included
frontend/mobile/index.html                       # updated
frontend/mobile/service-worker.js                # updated
README_PHASE9_MASTER_LEARNING.md
```

## New API endpoints

```text
GET  /learning/dashboard
POST /learning/plan
POST /learning/task/complete
POST /learning/task/todo
POST /learning/today/reset
GET  /progress/summary  # now includes learning summary
```

## New local file

```text
outputs/master_learning_progress.json
```

It stores today's plan, completed tasks, streaks, and learning events.

## Install

Copy the package contents into your existing project root:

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
https://YOUR-IP:8443/app/?v=15
```

Use `?v=15`, not `/v15`.

## First test

1. Open Home.
2. Check that Today's Master Plan appears.
3. Press Open on one task.
4. Mark it Done.
5. Open Progress and refresh.
6. Press Regenerate to create a new adaptive plan.
7. Press Reset to reopen today's tasks.

## What the master engine does

The daily plan is built from:

- due vocabulary cards
- Patente B accuracy and weak topics
- Italian memory weak points
- current topic
- session count

It recommends tasks such as:

- review due Italian words
- practice Patente weak topic
- do one Vero/Falso quiz
- practice one grammar weak point
- speak Italian for two minutes

