import json
from datetime import date, datetime
from pathlib import Path

from italian_agents.config import OUTPUT_DIR


MASTER_PROGRESS_PATH = OUTPUT_DIR / "master_learning_progress.json"


def today_string() -> str:
    return date.today().isoformat()


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def default_store() -> dict:
    return {
        "version": "1",
        "updated_at": "",
        "streak": {
            "current": 0,
            "best": 0,
            "last_completed_day": "",
        },
        "plans": {},
        "events": [],
    }


def load_master_store() -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)

    if not MASTER_PROGRESS_PATH.exists():
        store = default_store()
        save_master_store(store)
        return store

    try:
        with MASTER_PROGRESS_PATH.open("r", encoding="utf-8") as file:
            store = json.load(file)

        if not isinstance(store, dict):
            raise ValueError("Invalid master learning store.")

        store.setdefault("version", "1")
        store.setdefault("updated_at", "")
        store.setdefault("streak", default_store()["streak"])
        store.setdefault("plans", {})
        store.setdefault("events", [])
        return store

    except Exception:
        store = default_store()
        save_master_store(store)
        return store


def save_master_store(store: dict) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    store["updated_at"] = now_string()

    with MASTER_PROGRESS_PATH.open("w", encoding="utf-8") as file:
        json.dump(store, file, ensure_ascii=False, indent=2)


def get_today_plan() -> dict | None:
    store = load_master_store()
    return store.get("plans", {}).get(today_string())


def save_today_plan(plan: dict) -> dict:
    store = load_master_store()
    store.setdefault("plans", {})
    store["plans"][today_string()] = plan
    save_master_store(store)
    return plan


def reset_today_plan() -> dict:
    store = load_master_store()
    store.setdefault("plans", {})
    store["plans"].pop(today_string(), None)
    save_master_store(store)
    return store


def log_master_event(event_type: str, title: str, payload: dict | None = None) -> dict:
    store = load_master_store()
    event = {
        "event_type": event_type,
        "title": title,
        "payload": payload or {},
        "created_at": now_string(),
    }
    store.setdefault("events", []).append(event)
    store["events"] = store["events"][-500:]
    save_master_store(store)
    return event


def mark_task_done(task_id: str) -> dict:
    store = load_master_store()
    day = today_string()
    plan = store.get("plans", {}).get(day)

    if not plan:
        raise KeyError("No plan for today.")

    found = False

    for task in plan.get("tasks", []):
        if task.get("id") == task_id:
            task["done"] = True
            task["completed_at"] = now_string()
            found = True
            break

    if not found:
        raise KeyError("Task not found.")

    all_done = all(task.get("done") for task in plan.get("tasks", []))

    if all_done:
        streak = store.setdefault("streak", default_store()["streak"])
        if streak.get("last_completed_day") != day:
            streak["current"] = int(streak.get("current", 0) or 0) + 1
            streak["best"] = max(int(streak.get("best", 0) or 0), streak["current"])
            streak["last_completed_day"] = day

    store["plans"][day] = plan
    save_master_store(store)
    return plan


def master_summary() -> dict:
    store = load_master_store()
    plan = store.get("plans", {}).get(today_string())

    tasks = plan.get("tasks", []) if plan else []
    done = [task for task in tasks if task.get("done")]

    return {
        "day": today_string(),
        "streak": store.get("streak", default_store()["streak"]),
        "has_plan": plan is not None,
        "task_count": len(tasks),
        "done_count": len(done),
        "remaining_count": len(tasks) - len(done),
        "updated_at": store.get("updated_at", ""),
    }
