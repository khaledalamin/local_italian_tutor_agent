import json
import re
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from italian_agents.config import OUTPUT_DIR
from italian_agents.history_utils import sanitize_chat_history

SESSIONS_DIR = OUTPUT_DIR / "sessions"
SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def safe_session_id(session_id: str) -> str:
    session_id = str(session_id or "").strip()
    if not re.fullmatch(r"[a-zA-Z0-9_\-]+", session_id):
        raise ValueError("Invalid session id.")
    return session_id

def session_path(session_id: str) -> Path:
    return SESSIONS_DIR / f"{safe_session_id(session_id)}.json"

def make_title_from_history(history: list[dict]) -> str:
    clean_history = sanitize_chat_history(history)
    for item in clean_history:
        if item.get("role") == "user":
            text = re.sub(r"\s+", " ", item.get("content", "").strip())
            if text:
                return text[:60]
    return "New Italian session"

def create_session(title: str | None = None) -> dict:
    session_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid4().hex[:8]
    session = {
        "id": session_id,
        "title": title or "New Italian session",
        "created_at": now_string(),
        "updated_at": now_string(),
        "history": [],
        "metadata": {"source": "local_italian_tutor", "version": "1"},
    }
    save_session(session_id=session_id, history=[], title=session["title"])
    return session

def save_session(session_id: str, history: list[dict], title: str | None = None) -> dict:
    session_id = safe_session_id(session_id)
    clean_history = sanitize_chat_history(history)
    path = session_path(session_id)
    if path.exists():
        try:
            with path.open("r", encoding="utf-8") as file:
                existing = json.load(file)
        except Exception:
            existing = {}
    else:
        existing = {}
    session = {
        "id": session_id,
        "title": title or existing.get("title") or make_title_from_history(clean_history),
        "created_at": existing.get("created_at") or now_string(),
        "updated_at": now_string(),
        "history": clean_history,
        "metadata": existing.get("metadata", {"source": "local_italian_tutor", "version": "1"}),
    }
    with path.open("w", encoding="utf-8") as file:
        json.dump(session, file, ensure_ascii=False, indent=2)
    return session

def load_session(session_id: str) -> dict:
    path = session_path(session_id)
    if not path.exists():
        raise FileNotFoundError("Session not found.")
    with path.open("r", encoding="utf-8") as file:
        session = json.load(file)
    session["history"] = sanitize_chat_history(session.get("history", []))
    return session

def delete_session(session_id: str) -> bool:
    path = session_path(session_id)
    if not path.exists():
        return False
    path.unlink()
    return True

def list_sessions(limit: int = 50) -> list[dict]:
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    sessions = []
    for path in SESSIONS_DIR.glob("*.json"):
        try:
            with path.open("r", encoding="utf-8") as file:
                data = json.load(file)
            sessions.append({
                "id": data.get("id", path.stem),
                "title": data.get("title", "Untitled session"),
                "created_at": data.get("created_at", ""),
                "updated_at": data.get("updated_at", ""),
                "message_count": len(data.get("history", [])),
            })
        except Exception:
            continue
    sessions.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
    return sessions[:limit]

def export_session_markdown(session_id: str) -> str:
    session = load_session(session_id)
    lines = [
        f"# {session.get('title', 'Italian session')}", "",
        f"Session ID: `{session.get('id', session_id)}`",
        f"Created: {session.get('created_at', '')}",
        f"Updated: {session.get('updated_at', '')}", "",
    ]
    for item in session.get("history", []):
        role = item.get("role", "unknown")
        content = item.get("content", "")
        lines.append("## User" if role == "user" else "## Tutor" if role == "assistant" else f"## {role}")
        lines.append("")
        lines.append(content)
        lines.append("")
    return "\n".join(lines)
