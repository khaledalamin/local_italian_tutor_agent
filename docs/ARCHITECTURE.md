# Architecture

## Overview

```text
Mobile PWA / browser frontend
        ↓ HTTPS
FastAPI backend
        ↓
Application services
        ↓
Local LLM / voice / storage / analytics
```

## Main components

### Frontend

```text
frontend/mobile/
├── index.html
├── service-worker.js
├── manifest.json
└── pwa.js
```

Responsibilities:

- user interface
- chat screen
- Patente screen
- review screen
- progress screen
- settings/data center
- calls backend APIs with `X-App-Token`

### Backend

```text
src/italian_agents/
├── api_server.py
├── tutor_core.py
├── ollama_client.py
├── knowledge_base.py
├── vector_knowledge.py
├── road_sign_trainer.py
├── pronunciation_trainer.py
├── scenario_game.py
├── database.py
├── backup_manager.py
└── self_test.py
```

Responsibilities:

- HTTP API
- chat orchestration
- local knowledge retrieval
- learning progress
- SQLite health
- backup/export
- QA tests

### Storage

Local data is stored under:

```text
outputs/
```

Examples:

```text
outputs/local_tutor.db
outputs/italian_memory.json
outputs/italian_settings.json
outputs/sessions/
outputs/backups/
outputs/knowledge_base/
outputs/road_signs/
```

This folder should not be committed.

## Runtime flow

```text
User opens PWA
    ↓
Frontend reads local token
    ↓
API request with X-App-Token
    ↓
FastAPI endpoint
    ↓
Tutor / knowledge / progress service
    ↓
Ollama or local JSON/SQLite
    ↓
Response returned to PWA
```

## Local AI

The app uses Ollama locally.

Recommended models:

```text
llama3.2
nomic-embed-text
```

Optional:

```text
Piper for TTS
Whisper for speech transcription
```
