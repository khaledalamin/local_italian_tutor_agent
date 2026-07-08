# Phase 7B Vocabulary Review Full Replacement Files

Copy these files into your project root, replacing existing files where prompted.

Files included:

- `src/italian_agents/vocabulary_store.py` new
- `src/italian_agents/api_server.py` updated
- `src/italian_agents/tutor_core.py` updated
- `src/italian_agents/voice_engine.py` updated
- `frontend/mobile/index.html` updated
- `frontend/mobile/service-worker.js` updated

Then run:

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
uv run python -m compileall .\src\italian_agents
.\run_secure_tutor.ps1
```

Open your phone app with a cache bypass:

```text
https://YOUR-LAPTOP-IP:8443/app/?v=8
```

New functionality:

- Review tab
- Due vocabulary cards
- Again / Hard / Good / Easy scheduling
- Manual card add
- Sync cards from memory
- Export vocabulary CSV to `outputs/italian_vocabulary_export.csv`
- Inline `VOICE_TEXT:` is hidden from chat display
