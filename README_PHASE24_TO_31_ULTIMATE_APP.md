# Phase 24–31 — Ultimate Standout Upgrade

This package adds the final major features that make the local tutor feel like a serious product.

## Included phases

### Phase 24 — Vector Knowledge Brain

Adds semantic retrieval using local Ollama embeddings.

Recommended model:

```powershell
ollama pull nomic-embed-text
```

New backend endpoints:

```text
GET  /vector/summary
POST /vector/rebuild
POST /vector/search
POST /vector/answer
```

New file:

```text
src/italian_agents/vector_knowledge.py
```

The app still falls back to lexical search if embeddings are not ready.

---

### Phase 25 — Road Sign Image Trainer

Adds image upload for road-sign cards.

New backend endpoints:

```text
POST /road-signs/upload-card
GET  /secure-image/{filename}
```

New file:

```text
src/italian_agents/road_sign_image_trainer.py
```

---

### Phase 26 — OCR Import

Adds OCR/text extraction import flow.

Supported:
- text PDFs through `pypdf`
- TXT / MD / CSV / JSON
- image OCR if optional Tesseract is installed

New endpoint:

```text
POST /ocr/extract
```

New file:

```text
src/italian_agents/ocr_import.py
```

Optional OCR install:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\install_ocr_optional.ps1
```

---

### Phase 27 — Speaking / Pronunciation Trainer

Adds transcript comparison and shadowing practice.

New endpoints:

```text
GET  /pronunciation/shadowing
POST /pronunciation/check
```

New file:

```text
src/italian_agents/pronunciation_trainer.py
```

---

### Phase 28 — Scenario Game Mode

Adds structured scenario games:

```text
- ordering coffee
- buying train tickets
- driving school
- police checkpoint
- job interview
```

New endpoints:

```text
GET  /scenario/list
POST /scenario/start
POST /scenario/respond
```

New file:

```text
src/italian_agents/scenario_game.py
```

---

### Phase 29 — Visual Charts Dashboard

Adds SVG chart generation for:
- readiness
- learning inventory
- activity by source

New endpoint:

```text
GET /charts/dashboard
```

New file:

```text
src/italian_agents/visual_charts.py
```

---

### Phase 30 — SQLite Full Migration Mirror

Mirrors JSON learning data into SQLite tables.

New endpoints:

```text
GET  /migration/status
POST /migration/run
```

New file:

```text
src/italian_agents/sqlite_migration.py
```

This is safe: it mirrors data into SQLite and does not delete your JSON files.

---

### Phase 31 — One-click Launcher Helpers

Adds:

```text
tools/start_local_tutor_one_click.ps1
tools/install_ocr_optional.ps1
```

Start helper:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\start_local_tutor_one_click.ps1
```

---

# Files included

```text
src/italian_agents/vector_knowledge.py
src/italian_agents/road_sign_image_trainer.py
src/italian_agents/ocr_import.py
src/italian_agents/pronunciation_trainer.py
src/italian_agents/scenario_game.py
src/italian_agents/visual_charts.py
src/italian_agents/sqlite_migration.py
src/italian_agents/api_server.py
frontend/mobile/index.html
frontend/mobile/service-worker.js
tools/start_local_tutor_one_click.ps1
tools/install_ocr_optional.ps1
README_PHASE24_TO_31_ULTIMATE_APP.md
```

The zip also includes previous Phase 10–23 compatibility files.

---

# Install

Copy this package into your existing project root:

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
```

Compile:

```powershell
uv run python -m compileall .\src\italian_agents
```

For vector search:

```powershell
ollama pull nomic-embed-text
```

Restart:

```powershell
.\run_secure_tutor.ps1
```

Open:

```text
https://YOUR-IP:8443/app/?v=31
```

Use `?v=31`, not `/v31`.

---

# First test checklist

## Vector Knowledge Brain

1. Settings → Knowledge Brain
2. Upload or paste material
3. Press **Build Vector Index**
4. Ask a question
5. Press **Vector Search**
6. Press **Vector Answer**

## Road Sign Image Trainer

1. Patente → Road Sign Trainer
2. Enter sign name and meaning
3. Choose image
4. Press **Upload Image Sign**
5. Press **Sign Quiz**

## OCR

1. Settings → Knowledge Brain
2. Choose PDF/image/text in OCR input
3. Press **OCR / Extract to Knowledge**
4. Build vector index after extraction

## Pronunciation

1. Chat → Speaking + Scenario Game
2. Press **Shadowing Sentence**
3. Paste transcript
4. Press **Check Pronunciation**

## Scenario Game

1. Chat → choose scenario
2. Press **Start Scenario**
3. Write your reply in the chat box
4. Press **Send to Scenario**

## Charts

1. Progress
2. Press **Visual Charts**

## Migration

1. Settings → Data Center
2. Press **Migration Status**
3. Press **Run SQLite Migration**

## One-click start

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\start_local_tutor_one_click.ps1
```

---

# Notes

- Vector search requires Ollama running and `nomic-embed-text` downloaded.
- OCR for scanned images requires Tesseract installed on Windows.
- SQLite migration is safe and keeps your JSON files.
- Road sign image cards are stored locally under `outputs/road_signs/images/`.
