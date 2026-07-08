# Phase 18–23 — Standout Master App Upgrade

This package adds the “wow” features that make the app feel like a real standout product.

## Phase 18 — Knowledge Brain + Smart Session Orchestrator

### Knowledge Brain
Upload or paste your own material:

- Italian PDFs
- Patente theory PDFs
- driving school notes
- quiz CSVs
- grammar notes
- markdown or text notes

The app extracts text, chunks it locally, and searches your material using a local lexical retrieval engine.

New endpoints:

```text
GET  /knowledge/summary
POST /knowledge/upload
POST /knowledge/add-text
POST /knowledge/search
POST /knowledge/answer
POST /knowledge/clear
```

New files:

```text
src/italian_agents/knowledge_base.py
outputs/knowledge_base/
```

### Smart Session

One button creates a mixed guided session:

```text
1. Italian warm-up
2. Vocabulary review
3. Grammar review
4. Patente quiz
5. Study from your uploaded material
6. Session summary
```

New endpoints:

```text
POST /smart-session/start
POST /smart-session/summary
```

New file:

```text
src/italian_agents/smart_session.py
```

---

## Phase 19 — Road Sign Trainer

Adds a road-sign practice system:

- default starter road sign cards
- add your own sign cards
- sign quiz
- track wrong signs
- explanation in Italian + English

New endpoints:

```text
GET  /road-signs/dashboard
GET  /road-signs/quiz
POST /road-signs/add
POST /road-signs/answer
```

New file:

```text
src/italian_agents/road_sign_trainer.py
```

---

## Phase 20 — Voice Conversation Game Mode

The backend already includes `/voice/conversation` from previous phases. This package keeps it integrated with the polished app.

Future extension: add scenario buttons such as café, driving school, police checkpoint, job interview, and apartment rental.

---

## Phase 21 — Exam Readiness Score + Learning Journey

Adds a learning journey dashboard:

```text
Italian readiness
Patente readiness
Speaking readiness
Recommended next steps
Journey paths
```

New endpoint:

```text
GET /journey/dashboard
```

New file:

```text
src/italian_agents/learning_journey.py
```

---

## Phase 22 — Weekly Report

Creates a weekly markdown report with:

- journey scores
- recommendations
- Knowledge Brain stats
- road sign stats
- analytics report

New endpoint:

```text
GET /weekly-report
```

New file:

```text
src/italian_agents/weekly_report.py
```

Reports are saved under:

```text
outputs/weekly_reports/
```

---

## Phase 23 — Better Installer / Packaging Helper

Adds an installer/updater helper script:

```text
tools/install_or_update_local_tutor.ps1
```

Run it from the project root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\install_or_update_local_tutor.ps1
```

---

# Files included

```text
src/italian_agents/knowledge_base.py
src/italian_agents/smart_session.py
src/italian_agents/road_sign_trainer.py
src/italian_agents/learning_journey.py
src/italian_agents/weekly_report.py
src/italian_agents/api_server.py
frontend/mobile/index.html
frontend/mobile/service-worker.js
tools/install_or_update_local_tutor.ps1
README_PHASE18_TO_23_STANDOUT_APP.md
```

The package also includes prior Phase 11–17 compatibility files.

---

# Install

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

Open:

```text
https://YOUR-IP:8443/app/?v=23
```

Use `?v=23`, not `/v23`.

---

# First test checklist

## Home

1. Open Home.
2. Press **Start Today’s Smart Session**.
3. Mark a few steps done.
4. Press **Finish + Summary**.

## Knowledge Brain

1. Open Settings.
2. Upload a small `.txt` or `.pdf`.
3. Press **Knowledge Summary**.
4. Ask a question and press **Search**.
5. Press **Answer from Material**.

## Patente

1. Open Patente.
2. Press **Road Sign Dashboard**.
3. Press **Sign Quiz**.
4. Type an answer and press **Answer**.
5. Start Mini Exam and answer questions.

## Progress

1. Open Progress.
2. Press **Learning Journey**.
3. Press **Weekly Report**.
4. Press **Analytics Dashboard**.

## Packaging

Run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\install_or_update_local_tutor.ps1
```

---

# Notes

- PDF import works best for text-based PDFs.
- For scanned image PDFs, OCR is not included yet.
- The Knowledge Brain uses a local lightweight lexical retrieval system. It does not require cloud APIs.
- A future version can add vector embeddings with `nomic-embed-text` through Ollama.
