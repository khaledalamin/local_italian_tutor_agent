import json
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

from italian_agents.config import OUTPUT_DIR


ERROR_LOG_PATH = OUTPUT_DIR / "error_log.json"


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def default_log() -> dict:
    return {"version": "1", "updated_at": "", "errors": []}


def load_error_log() -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)

    if not ERROR_LOG_PATH.exists():
        save_error_log(default_log())
        return default_log()

    try:
        with ERROR_LOG_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            raise ValueError("Invalid error log.")

        data.setdefault("version", "1")
        data.setdefault("updated_at", "")
        data.setdefault("errors", [])
        return data
    except Exception:
        data = default_log()
        save_error_log(data)
        return data


def save_error_log(data: dict) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    data["updated_at"] = now_string()

    with ERROR_LOG_PATH.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def log_error(area: str, error: Exception | str, payload: Any | None = None) -> dict:
    data = load_error_log()

    if isinstance(error, Exception):
        message = str(error)
        error_type = error.__class__.__name__
        trace = traceback.format_exc()
    else:
        message = str(error)
        error_type = "ManualError"
        trace = ""

    item = {
        "area": str(area),
        "error_type": error_type,
        "message": message,
        "payload": payload or {},
        "traceback": trace[-4000:],
        "created_at": now_string(),
    }

    data.setdefault("errors", []).append(item)
    data["errors"] = data["errors"][-300:]
    save_error_log(data)
    return item


def error_summary(limit: int = 30) -> dict:
    data = load_error_log()
    errors = data.get("errors", [])

    by_area = {}
    by_type = {}
    for item in errors:
        by_area[item.get("area", "unknown")] = by_area.get(item.get("area", "unknown"), 0) + 1
        by_type[item.get("error_type", "unknown")] = by_type.get(item.get("error_type", "unknown"), 0) + 1

    return {
        "total": len(errors),
        "recent": list(reversed(errors[-limit:])),
        "by_area": by_area,
        "by_type": by_type,
        "path": str(ERROR_LOG_PATH),
        "updated_at": data.get("updated_at", ""),
    }


def clear_errors() -> dict:
    data = default_log()
    save_error_log(data)
    return error_summary()
