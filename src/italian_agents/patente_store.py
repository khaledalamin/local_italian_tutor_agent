import json
from datetime import datetime
from pathlib import Path

from italian_agents.config import OUTPUT_DIR


PATENTE_PROGRESS_PATH = OUTPUT_DIR / "patente_b_theory_progress.json"


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def default_progress() -> dict:
    return {
        "version": "1",
        "updated_at": "",
        "stats": {
            "attempted": 0,
            "correct": 0,
            "wrong": 0,
            "streak": 0,
            "best_streak": 0,
        },
        "topics": {},
        "mistakes": [],
        "lesson_history": [],
    }


def load_patente_progress() -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)

    if not PATENTE_PROGRESS_PATH.exists():
        progress = default_progress()
        save_patente_progress(progress)
        return progress

    try:
        with PATENTE_PROGRESS_PATH.open("r", encoding="utf-8") as file:
            progress = json.load(file)

        if not isinstance(progress, dict):
            raise ValueError("Invalid progress file.")

        progress.setdefault("version", "1")
        progress.setdefault("updated_at", "")
        progress.setdefault("stats", default_progress()["stats"])
        progress.setdefault("topics", {})
        progress.setdefault("mistakes", [])
        progress.setdefault("lesson_history", [])

        for key, value in default_progress()["stats"].items():
            progress["stats"].setdefault(key, value)

        return progress

    except Exception:
        progress = default_progress()
        save_patente_progress(progress)
        return progress


def save_patente_progress(progress: dict) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    progress["updated_at"] = now_string()

    with PATENTE_PROGRESS_PATH.open("w", encoding="utf-8") as file:
        json.dump(progress, file, ensure_ascii=False, indent=2)


def ensure_topic(progress: dict, topic: str) -> dict:
    topic = topic or "Generale"

    if topic not in progress["topics"]:
        progress["topics"][topic] = {
            "attempted": 0,
            "correct": 0,
            "wrong": 0,
            "last_seen": "",
        }

    return progress["topics"][topic]


def record_lesson(topic: str) -> dict:
    progress = load_patente_progress()
    topic_data = ensure_topic(progress, topic)
    topic_data["last_seen"] = now_string()

    progress["lesson_history"].append(
        {
            "topic": topic,
            "created_at": now_string(),
        }
    )
    progress["lesson_history"] = progress["lesson_history"][-100:]

    save_patente_progress(progress)
    return progress


def record_attempt(
    topic: str,
    question: str,
    user_answer: str,
    correct_answer: str,
    correct: bool,
    explanation: str,
) -> dict:
    progress = load_patente_progress()
    topic_data = ensure_topic(progress, topic)

    progress["stats"]["attempted"] += 1
    topic_data["attempted"] += 1
    topic_data["last_seen"] = now_string()

    if correct:
        progress["stats"]["correct"] += 1
        progress["stats"]["streak"] += 1
        progress["stats"]["best_streak"] = max(
            progress["stats"]["best_streak"],
            progress["stats"]["streak"],
        )
        topic_data["correct"] += 1
    else:
        progress["stats"]["wrong"] += 1
        progress["stats"]["streak"] = 0
        topic_data["wrong"] += 1

        progress["mistakes"].append(
            {
                "topic": topic,
                "question": question,
                "user_answer": user_answer,
                "correct_answer": correct_answer,
                "explanation": explanation,
                "created_at": now_string(),
            }
        )
        progress["mistakes"] = progress["mistakes"][-200:]

    save_patente_progress(progress)
    return progress


def topic_accuracy(topic_data: dict) -> float:
    attempted = int(topic_data.get("attempted", 0) or 0)
    correct = int(topic_data.get("correct", 0) or 0)

    if attempted <= 0:
        return 0.0

    return round(correct / attempted * 100.0, 1)


def weak_topics(limit: int = 5) -> list[dict]:
    progress = load_patente_progress()
    items = []

    for topic, data in progress.get("topics", {}).items():
        attempted = int(data.get("attempted", 0) or 0)
        wrong = int(data.get("wrong", 0) or 0)

        if attempted <= 0:
            continue

        items.append(
            {
                "topic": topic,
                "attempted": attempted,
                "correct": int(data.get("correct", 0) or 0),
                "wrong": wrong,
                "accuracy": topic_accuracy(data),
                "weak_score": wrong * 2 + max(0, 70 - topic_accuracy(data)),
            }
        )

    items.sort(key=lambda item: item["weak_score"], reverse=True)
    return items[:limit]


def progress_summary() -> dict:
    progress = load_patente_progress()
    stats = progress.get("stats", {})
    attempted = int(stats.get("attempted", 0) or 0)
    correct = int(stats.get("correct", 0) or 0)
    wrong = int(stats.get("wrong", 0) or 0)
    accuracy = round(correct / attempted * 100.0, 1) if attempted else 0.0

    return {
        "attempted": attempted,
        "correct": correct,
        "wrong": wrong,
        "accuracy": accuracy,
        "streak": int(stats.get("streak", 0) or 0),
        "best_streak": int(stats.get("best_streak", 0) or 0),
        "weak_topics": weak_topics(),
        "mistake_count": len(progress.get("mistakes", [])),
        "updated_at": progress.get("updated_at", ""),
    }


def mistakes(limit: int = 20) -> list[dict]:
    progress = load_patente_progress()
    return list(reversed(progress.get("mistakes", [])[-limit:]))
