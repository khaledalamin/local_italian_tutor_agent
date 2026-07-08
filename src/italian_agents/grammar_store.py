import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

from italian_agents.config import OUTPUT_DIR
from italian_agents.database import record_event


GRAMMAR_PATH = OUTPUT_DIR / "grammar_mistakes.json"


def now_dt() -> datetime:
    return datetime.now()


def now_string() -> str:
    return now_dt().strftime("%Y-%m-%d %H:%M:%S")


def date_string(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def default_store() -> dict:
    return {
        "version": "1",
        "updated_at": "",
        "mistakes": {},
        "review_log": [],
    }


def load_grammar_store() -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)

    if not GRAMMAR_PATH.exists():
        store = default_store()
        save_grammar_store(store)
        return store

    try:
        with GRAMMAR_PATH.open("r", encoding="utf-8") as file:
            store = json.load(file)

        if not isinstance(store, dict):
            raise ValueError("Invalid grammar store.")

        store.setdefault("version", "1")
        store.setdefault("updated_at", "")
        store.setdefault("mistakes", {})
        store.setdefault("review_log", [])

        if not isinstance(store["mistakes"], dict):
            store["mistakes"] = {}

        return store

    except Exception:
        store = default_store()
        save_grammar_store(store)
        return store


def save_grammar_store(store: dict) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    store["updated_at"] = now_string()

    with GRAMMAR_PATH.open("w", encoding="utf-8") as file:
        json.dump(store, file, ensure_ascii=False, indent=2)


def normalize_category(category: str) -> str:
    category = str(category or "").strip().lower()

    mapping = {
        "articles": "articles",
        "article": "articles",
        "articoli": "articles",
        "preposition": "prepositions",
        "prepositions": "prepositions",
        "preposizioni": "prepositions",
        "verb": "verbs",
        "verbs": "verbs",
        "verbi": "verbs",
        "tense": "verb tense",
        "passato prossimo": "passato prossimo",
        "imperfetto": "imperfetto",
        "agreement": "agreement",
        "accordo": "agreement",
        "word order": "word order",
        "ordine": "word order",
        "pronoun": "pronouns",
        "pronouns": "pronouns",
        "pronomi": "pronouns",
        "gender": "gender",
        "genere": "gender",
        "plural": "plural",
        "singular/plural": "singular/plural",
    }

    return mapping.get(category, category or "general grammar")


def make_mistake_id() -> str:
    return f"grammar_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}"


def add_mistake(
    wrong_sentence: str,
    corrected_sentence: str,
    category: str = "general grammar",
    explanation: str = "",
    source: str = "chat",
    severity: str = "medium",
) -> dict:
    wrong_sentence = str(wrong_sentence or "").strip()
    corrected_sentence = str(corrected_sentence or "").strip()
    category = normalize_category(category)
    explanation = str(explanation or "").strip()
    source = str(source or "chat").strip()
    severity = str(severity or "medium").strip().lower()

    if not wrong_sentence and not corrected_sentence:
        raise ValueError("Wrong or corrected sentence is required.")

    if not corrected_sentence:
        corrected_sentence = wrong_sentence

    now = now_dt()
    mistake = {
        "id": make_mistake_id(),
        "wrong_sentence": wrong_sentence,
        "corrected_sentence": corrected_sentence,
        "category": category,
        "explanation": explanation,
        "source": source,
        "severity": severity,
        "created_at": date_string(now),
        "updated_at": date_string(now),
        "due_at": date_string(now),
        "last_reviewed_at": "",
        "review_count": 0,
        "interval_days": 0,
        "status": "learning",
    }

    store = load_grammar_store()
    store["mistakes"][mistake["id"]] = mistake
    save_grammar_store(store)

    record_event(
        event_type="grammar_mistake_added",
        source="grammar",
        title=category,
        payload={
            "wrong_sentence": wrong_sentence,
            "corrected_sentence": corrected_sentence,
            "severity": severity,
        },
    )

    return mistake


def add_mistakes(items: list[dict], source: str = "chat") -> list[dict]:
    added = []

    if not isinstance(items, list):
        return added

    for item in items:
        if not isinstance(item, dict):
            continue

        try:
            wrong = item.get("wrong_sentence") or item.get("wrong") or ""
            corrected = item.get("corrected_sentence") or item.get("correct") or ""
            category = item.get("category") or item.get("type") or "general grammar"
            explanation = item.get("explanation") or ""
            severity = item.get("severity") or "medium"

            if not wrong and not corrected:
                continue

            added.append(
                add_mistake(
                    wrong_sentence=wrong,
                    corrected_sentence=corrected,
                    category=category,
                    explanation=explanation,
                    source=source,
                    severity=severity,
                )
            )
        except Exception:
            continue

    return added


def parse_date(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except Exception:
        return now_dt()


def list_mistakes(include_done: bool = True) -> list[dict]:
    store = load_grammar_store()
    items = list(store.get("mistakes", {}).values())

    if not include_done:
        items = [item for item in items if item.get("status") != "done"]

    return sorted(items, key=lambda item: parse_date(item.get("due_at", now_string())))


def due_mistakes(limit: int = 10) -> list[dict]:
    current = now_dt()
    items = [
        item
        for item in list_mistakes(include_done=False)
        if parse_date(item.get("due_at", now_string())) <= current
    ]

    return items[:limit]


def review_mistake(mistake_id: str, rating: str) -> dict:
    rating = str(rating or "").lower().strip()

    if rating not in {"again", "hard", "good", "easy"}:
        raise ValueError("Rating must be again, hard, good, or easy.")

    store = load_grammar_store()
    mistake = store.get("mistakes", {}).get(mistake_id)

    if not mistake:
        raise KeyError("Grammar mistake not found.")

    interval = int(mistake.get("interval_days", 0) or 0)

    if rating == "again":
        next_interval = 0
        due_at = now_dt() + timedelta(minutes=20)
        status = "learning"
    elif rating == "hard":
        next_interval = max(1, interval)
        due_at = now_dt() + timedelta(days=next_interval)
        status = "learning"
    elif rating == "good":
        next_interval = 1 if interval <= 0 else max(2, interval * 2)
        due_at = now_dt() + timedelta(days=next_interval)
        status = "review"
    else:
        next_interval = 3 if interval <= 0 else max(4, int(interval * 2.6))
        due_at = now_dt() + timedelta(days=next_interval)
        status = "review"

    mistake["interval_days"] = int(next_interval)
    mistake["due_at"] = date_string(due_at)
    mistake["last_reviewed_at"] = now_string()
    mistake["updated_at"] = now_string()
    mistake["review_count"] = int(mistake.get("review_count", 0) or 0) + 1
    mistake["status"] = status

    store["mistakes"][mistake_id] = mistake
    store.setdefault("review_log", []).append(
        {
            "mistake_id": mistake_id,
            "rating": rating,
            "created_at": now_string(),
        }
    )
    store["review_log"] = store["review_log"][-500:]
    save_grammar_store(store)

    record_event(
        event_type="grammar_mistake_reviewed",
        source="grammar",
        title=mistake.get("category", ""),
        payload={"mistake_id": mistake_id, "rating": rating},
    )

    return mistake


def delete_mistake(mistake_id: str) -> bool:
    store = load_grammar_store()

    if mistake_id not in store.get("mistakes", {}):
        return False

    mistake = store["mistakes"].pop(mistake_id)
    save_grammar_store(store)

    record_event(
        event_type="grammar_mistake_deleted",
        source="grammar",
        title=mistake.get("category", ""),
        payload={"mistake_id": mistake_id},
    )

    return True


def grammar_summary() -> dict:
    items = list_mistakes(include_done=True)
    due = due_mistakes(limit=10000)
    category_counter = Counter(item.get("category", "general grammar") for item in items)
    active = [item for item in items if item.get("status") != "done"]

    top_categories = [
        {
            "category": category,
            "count": count,
        }
        for category, count in category_counter.most_common(8)
    ]

    return {
        "total": len(items),
        "active": len(active),
        "due": len(due),
        "top_categories": top_categories,
        "updated_at": load_grammar_store().get("updated_at", ""),
    }


def grammar_review_prompt() -> str:
    due = due_mistakes(limit=5)

    if not due:
        summary = grammar_summary()
        if summary["top_categories"]:
            category = summary["top_categories"][0]["category"]
            return f"Practice this Italian grammar weak point with me: {category}. Give a short explanation and one exercise."
        return "Give me a short Italian grammar exercise for A1/A2 learners."

    first = due[0]
    return (
        "Help me review this Italian grammar mistake.\n"
        f"Wrong: {first.get('wrong_sentence', '')}\n"
        f"Correct: {first.get('corrected_sentence', '')}\n"
        f"Category: {first.get('category', '')}\n"
        "Explain it simply, then give me one similar exercise."
    )
