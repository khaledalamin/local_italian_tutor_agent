# Phase 11–16 — Master App Full Upgrade

This package implements the next six phases as one integrated upgrade.

## Included phases

### Phase 11 — Grammar Mistake Tracker
- Detect grammar mistakes from Italian messages.
- Store wrong sentence, corrected sentence, category, explanation, severity.
- Review grammar mistakes with Again / Hard / Good / Easy.
- Grammar practice generated from your real weak points.
- New file: `outputs/grammar_mistakes.json`

### Phase 12 — Patente Exam Simulator
- Start full 30-question exam mode.
- Start mini exam mode.
- Answer Vero/Falso.
- Track passed/failed, correct/wrong, exam history.
- New file: `outputs/patente_exam_history.json`

### Phase 13 — Import Study Materials
- Import CSV, TXT, MD, JSON, or PDF study materials.
- CSV recommended columns: `question`, `answer`, `topic`, `explanation`.
- Imported questions are stored locally.
- New folder: `outputs/imports/`
- PDF import requires `pypdf` or `PyPDF2`.

Optional install for PDF extraction:

```powershell
uv add pypdf
```

### Phase 14 — Voice Conversation Mode
- Adds `/voice/conversation` backend endpoint.
- Gives short voice-friendly replies for natural speaking practice.
- Existing microphone and Piper voice infrastructure is reused.

### Phase 15 — Charts and Analytics Foundation
- Adds analytics dashboard and text report.
- Combines vocabulary, grammar, Patente, exam, master plan, sessions, and database health.
- Backend endpoints:
  - `/analytics/dashboard`
  - `/analytics/report`

### Phase 16 — Packaging / Installer Helpers
- Environment checker:
  - `tools/check_environment.ps1`
- Desktop shortcut creator:
  - `tools/create_desktop_shortcut.ps1`
- Release zip builder:
  - `tools/build_release_zip.ps1`

## Files included

```text
src/italian_agents/grammar_store.py
src/italian_agents/grammar_analyzer.py
src/italian_agents/patente_exam_store.py
src/italian_agents/patente_exam.py
src/italian_agents/import_manager.py
src/italian_agents/analytics_engine.py
src/italian_agents/master_learning_engine.py
src/italian_agents/api_server.py
frontend/mobile/index.html
frontend/mobile/service-worker.js
tools/check_environment.ps1
tools/create_desktop_shortcut.ps1
tools/build_release_zip.ps1
README_PHASE11_TO_16_MASTER_APP.md
```

The package also includes Phase 10 compatibility files if your local project is missing them.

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
https://YOUR-IP:8443/app/?v=17
```

Use `?v=17`, not `/v17`.

## First test checklist

1. Open Home.
2. Check Today’s Master Plan.
3. Open Review.
4. Test Grammar Review.
5. Add a manual grammar mistake.
6. Open Patente.
7. Start Mini Exam.
8. Answer two questions.
9. Import Summary.
10. Open Progress.
11. Press Analytics Dashboard.
12. Open Settings.
13. Press Package Info.
14. Run Data Center → Create Backup.

## CSV import example

Create a CSV with columns:

```csv
question,answer,topic,explanation
A un incrocio senza segnali si dà precedenza a destra.,vero,Precedenza e incroci,Di norma la precedenza si dà a destra.
Il sorpasso è sempre consentito agli incroci.,falso,Sorpasso,Il sorpasso agli incroci è generalmente vietato.
```

Then import it from the Patente page.

## Desktop shortcut

After confirming everything works, run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\create_desktop_shortcut.ps1
```

## Environment check

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\check_environment.ps1
```

## Release zip

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\build_release_zip.ps1
```

## Notes

This package keeps your local-first design:
- No cloud dependency except your local Ollama model.
- Data stays under `outputs/`.
- Backups are saved under `outputs/backups/`.
- Restore only restores `outputs/` data by default.
