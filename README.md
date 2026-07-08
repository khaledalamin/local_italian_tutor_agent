# Private Local AI Tutor

A privacy-first local AI learning assistant for Italian and Italian Patente B preparation.

It combines a FastAPI backend, mobile PWA frontend, Ollama local models, voice tools, local knowledge search, spaced repetition, exam simulation, analytics, backups, and Windows helper scripts.

> Current status: working local prototype / portfolio project. The UI is functional but still planned for a cleaner redesign.

## Highlights

- Local-first AI tutor using Ollama
- FastAPI backend
- Mobile-friendly PWA frontend
- Italian chat tutor
- Patente B theory coach
- Smart Sessions
- Vocabulary review and grammar mistake tracking
- Local Knowledge Brain for notes/PDF/text
- Vector search with `nomic-embed-text`
- Road sign trainer
- Speaking/pronunciation practice
- Scenario game mode
- Charts, weekly reports, and learning journey
- SQLite health/migration layer
- Backup, QA self-test, and HTTP smoke tests
- Windows launch and packaging helper scripts

## Architecture

```text
Phone / browser PWA
        ↓ HTTPS + X-App-Token
FastAPI backend
        ↓
Tutor core + local stores
        ↓
Ollama + local files + SQLite + optional Piper/Whisper
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Quick start on Windows

```powershell
cd C:\Users\YOUR_USER\agent-workspace\projects\italian_agents
uv sync
ollama pull llama3.2
ollama pull nomic-embed-text
uv run python -m compileall .\src\italian_agents
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_secure_tutor_stable.ps1
```

Open:

```text
https://localhost:8443/app/?v=38d
```

See [`docs/SETUP_WINDOWS.md`](docs/SETUP_WINDOWS.md).

## Security and privacy

Do not commit:

- `outputs/`
- `certs/`
- `.env`
- API tokens
- user sessions
- local model files

See [`docs/PRIVACY_AND_SECURITY.md`](docs/PRIVACY_AND_SECURITY.md).

## Demo

Suggested demo sequence:

1. Home dashboard
2. Smart Session
3. Chat
4. Knowledge Brain vector answer
5. Patente mini exam
6. Road sign trainer
7. Pronunciation check
8. Visual charts
9. QA self-test
10. Backup/export tools

See [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md).

## Roadmap

The next major improvement is the UI/UX redesign:

- simplify navigation
- reduce visual clutter
- create a modern dashboard
- split beginner/expert features
- improve color system
- make the app feel like a premium learning product

See [`docs/UI_REDESIGN_NOTES.md`](docs/UI_REDESIGN_NOTES.md).

## License

MIT License. See [`LICENSE`](LICENSE).
