from datetime import datetime
from pathlib import Path
import json

from italian_agents.config import OUTPUT_DIR
from italian_agents.app_version import version_info
from italian_agents.analytics_engine import analytics_dashboard
from italian_agents.learning_journey import journey_dashboard
from italian_agents.self_test import run_self_test


PORTFOLIO_DIR = OUTPUT_DIR / "portfolio"


def create_portfolio_readme() -> dict:
    PORTFOLIO_DIR.mkdir(parents=True, exist_ok=True)
    version = version_info()
    analytics = analytics_dashboard()
    journey = journey_dashboard()
    self_test = run_self_test()

    text = f"""# Local Italian Tutor — Private AI Learning Coach

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Version: {version['version']}
Phase: {version['phase']}

## What this project demonstrates

- Local-first AI app architecture
- FastAPI backend
- Mobile PWA frontend
- Local LLM integration through Ollama
- Voice input/output pipeline
- Italian learning tutor
- Patente B theory coach
- Grammar mistake tracker
- Vocabulary spaced repetition
- Knowledge Brain for local documents
- Vector search with local embeddings
- OCR import foundation
- Road sign trainer
- Scenario game mode
- SQLite event/migration layer
- Backup/restore data center
- Analytics and charts
- Windows helper scripts

## Current readiness

```json
{json.dumps(journey, ensure_ascii=False, indent=2)}
```

## Self-test

```json
{json.dumps(self_test, ensure_ascii=False, indent=2)}
```

## Analytics

```json
{json.dumps(analytics.get('readiness', {}), ensure_ascii=False, indent=2)}
```

## Demo flow

1. Open the app on phone.
2. Start Smart Session.
3. Upload material into Knowledge Brain.
4. Build vector index.
5. Ask a question from uploaded material.
6. Practice Patente mini exam.
7. Upload or review road signs.
8. Run scenario game.
9. Check pronunciation.
10. Show charts and weekly report.

## Privacy

The project is designed for local usage. User data is stored under `outputs/`.
"""

    path = PORTFOLIO_DIR / "PORTFOLIO_README.md"
    path.write_text(text, encoding="utf-8")

    return {
        "path": str(path),
        "markdown": text,
    }


def create_demo_script() -> dict:
    PORTFOLIO_DIR.mkdir(parents=True, exist_ok=True)

    text = """# Demo Script — Local Italian Tutor

## 30-second pitch

This is a private local AI learning coach for Italian and the Italian Patente B exam. It runs on my laptop, uses local models through Ollama, supports voice, memory, vocabulary review, grammar tracking, local document search, Patente exams, road signs, charts, and backups.

## Demo steps

1. Show Home dashboard and Smart Session.
2. Start Smart Session.
3. Open Knowledge Brain and upload a small note.
4. Build Vector Index.
5. Ask: "What should I do at an intersection without signs?"
6. Show Patente Mini Exam.
7. Show Road Sign Trainer.
8. Show Scenario Game.
9. Show Pronunciation Check.
10. Show Visual Charts and Weekly Report.
11. Show Data Center backup and health.

## Key engineering points

- FastAPI API server
- Mobile PWA frontend
- Ollama local model integration
- Local file persistence and SQLite
- Modular Python architecture
- Privacy-first design
"""

    path = PORTFOLIO_DIR / "DEMO_SCRIPT.md"
    path.write_text(text, encoding="utf-8")

    return {
        "path": str(path),
        "markdown": text,
    }
