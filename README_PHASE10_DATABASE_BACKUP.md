# Phase 10 — SQLite Database + Backup Center

This phase adds a safer local data foundation for the Italian Tutor app.

## New features

- SQLite database: `outputs/local_tutor.db`
- App event logging
- Database health check
- Database compact / VACUUM
- Backup center
- Restore outputs from backup
- Export user data
- Recent app events
- Data Center UI inside Settings

## Files included

```text
src/italian_agents/database.py
src/italian_agents/backup_manager.py
src/italian_agents/master_learning_store.py
src/italian_agents/master_learning_engine.py
src/italian_agents/api_server.py
frontend/mobile/index.html
frontend/mobile/service-worker.js
README_PHASE10_DATABASE_BACKUP.md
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
https://YOUR-IP:8443/app/?v=16
```

Use `?v=16`, not `/v16`.

## First test

1. Open Home
2. Check Today’s Master Plan
3. Open Settings
4. Press Database Health
5. Press Create Backup
6. Press List Backups
7. Press Recent Events
8. Open Progress
9. Refresh Progress

## Backup location

Backups are saved here:

```text
outputs/backups/
```

Example:

```text
outputs/backups/italian_tutor_backup_20260707_134500.zip
```

## Restore behavior

The Restore button restores only files under:

```text
outputs/
```

This is safer because it restores user data but does not overwrite source code.

## Notes

This phase keeps your existing JSON files. SQLite is introduced as a professional event/data layer first.
Future phases can migrate vocabulary, Patente attempts, sessions, and grammar mistakes fully into SQLite.
