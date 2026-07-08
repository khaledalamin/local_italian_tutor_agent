import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from italian_agents.config import OUTPUT_DIR
from italian_agents.database import record_event


EXAM_PATH = OUTPUT_DIR / "patente_exam_history.json"


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def default_store() -> dict:
    return {
        "version": "1",
        "updated_at": "",
        "active_exam": None,
        "exam_history": [],
    }


def load_exam_store() -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)

    if not EXAM_PATH.exists():
        store = default_store()
        save_exam_store(store)
        return store

    try:
        with EXAM_PATH.open("r", encoding="utf-8") as file:
            store = json.load(file)

        if not isinstance(store, dict):
            raise ValueError("Invalid exam store.")

        store.setdefault("version", "1")
        store.setdefault("updated_at", "")
        store.setdefault("active_exam", None)
        store.setdefault("exam_history", [])
        return store

    except Exception:
        store = default_store()
        save_exam_store(store)
        return store


def save_exam_store(store: dict) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    store["updated_at"] = now_string()

    with EXAM_PATH.open("w", encoding="utf-8") as file:
        json.dump(store, file, ensure_ascii=False, indent=2)


def new_exam_id() -> str:
    return f"exam_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}"


def create_exam(questions: list[dict], duration_minutes: int = 20, max_errors: int = 3) -> dict:
    exam = {
        "id": new_exam_id(),
        "created_at": now_string(),
        "completed_at": "",
        "duration_minutes": int(duration_minutes),
        "max_errors": int(max_errors),
        "questions": questions,
        "answers": {},
        "score": {
            "answered": 0,
            "correct": 0,
            "wrong": 0,
            "passed": False,
            "completed": False,
        },
    }

    store = load_exam_store()
    store["active_exam"] = exam
    save_exam_store(store)

    record_event(
        event_type="patente_exam_started",
        source="patente_exam",
        title=exam["id"],
        payload={"question_count": len(questions), "duration_minutes": duration_minutes},
    )

    return exam


def get_active_exam() -> dict | None:
    return load_exam_store().get("active_exam")


def answer_exam_question(question_id: str, answer: str, correct_answer: str, correct: bool, topic: str, explanation: str) -> dict:
    store = load_exam_store()
    exam = store.get("active_exam")

    if not exam:
        raise KeyError("No active exam.")

    exam.setdefault("answers", {})
    exam["answers"][question_id] = {
        "answer": str(answer).lower().strip(),
        "correct_answer": correct_answer,
        "correct": bool(correct),
        "topic": topic,
        "explanation": explanation,
        "answered_at": now_string(),
    }

    answers = exam["answers"]
    correct_count = sum(1 for item in answers.values() if item.get("correct"))
    wrong_count = sum(1 for item in answers.values() if not item.get("correct"))
    answered_count = len(answers)
    completed = answered_count >= len(exam.get("questions", []))
    passed = completed and wrong_count <= int(exam.get("max_errors", 3))

    exam["score"] = {
        "answered": answered_count,
        "correct": correct_count,
        "wrong": wrong_count,
        "passed": passed,
        "completed": completed,
    }

    if completed:
        exam["completed_at"] = now_string()
        store.setdefault("exam_history", []).append(exam)
        store["exam_history"] = store["exam_history"][-100:]
        store["active_exam"] = None

        record_event(
            event_type="patente_exam_completed",
            source="patente_exam",
            title=exam["id"],
            payload=exam["score"],
        )
    else:
        store["active_exam"] = exam

    save_exam_store(store)
    return exam


def cancel_exam() -> dict:
    store = load_exam_store()
    active = store.get("active_exam")
    store["active_exam"] = None
    save_exam_store(store)

    record_event(
        event_type="patente_exam_cancelled",
        source="patente_exam",
        title=active.get("id", "") if isinstance(active, dict) else "",
        payload={},
    )

    return {"cancelled": active is not None}


def exam_summary() -> dict:
    store = load_exam_store()
    history = store.get("exam_history", [])
    active = store.get("active_exam")

    completed = len(history)
    passed = sum(1 for exam in history if exam.get("score", {}).get("passed"))
    total_wrong = sum(int(exam.get("score", {}).get("wrong", 0) or 0) for exam in history)
    total_correct = sum(int(exam.get("score", {}).get("correct", 0) or 0) for exam in history)

    return {
        "active": active is not None,
        "completed": completed,
        "passed": passed,
        "failed": completed - passed,
        "pass_rate": round(passed / completed * 100.0, 1) if completed else 0,
        "total_correct": total_correct,
        "total_wrong": total_wrong,
        "last_exam": history[-1] if history else None,
        "updated_at": store.get("updated_at", ""),
    }


def exam_history(limit: int = 10) -> list[dict]:
    store = load_exam_store()
    return list(reversed(store.get("exam_history", [])[-limit:]))
