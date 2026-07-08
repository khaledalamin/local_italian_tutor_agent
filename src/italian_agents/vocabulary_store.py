import csv
import json
import re
from datetime import datetime, timedelta
from uuid import uuid4

from italian_agents.config import OUTPUT_DIR
from italian_agents.memory_store import load_memory


VOCAB_PATH = OUTPUT_DIR / "italian_vocabulary_review.json"
VOCAB_CSV_PATH = OUTPUT_DIR / "italian_vocabulary_export.csv"


def now_dt() -> datetime:
    return datetime.now()


def now_string() -> str:
    return now_dt().strftime("%Y-%m-%d %H:%M:%S")


def date_string(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def normalize_word(word: str) -> str:
    word = str(word or "").strip()
    word = re.sub(r"\s+", " ", word)
    return word


def make_card_id(word: str) -> str:
    clean = normalize_word(word).lower()
    clean = re.sub(r"[^a-zA-ZÀ-ÖØ-öø-ÿ0-9]+", "_", clean).strip("_")
    if not clean:
        clean = "card"
    return f"{clean}_{uuid4().hex[:8]}"


def default_store() -> dict:
    return {"version": "1", "updated_at": "", "cards": {}}


def load_vocabulary_store() -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)
    if not VOCAB_PATH.exists():
        store = default_store()
        save_vocabulary_store(store)
        return store
    try:
        with VOCAB_PATH.open("r", encoding="utf-8") as file:
            store = json.load(file)
        if not isinstance(store, dict):
            raise ValueError("Vocabulary store is not a dictionary.")
        store.setdefault("version", "1")
        store.setdefault("updated_at", "")
        store.setdefault("cards", {})
        if not isinstance(store["cards"], dict):
            store["cards"] = {}
        return store
    except Exception:
        store = default_store()
        save_vocabulary_store(store)
        return store


def save_vocabulary_store(store: dict) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    store["updated_at"] = now_string()
    with VOCAB_PATH.open("w", encoding="utf-8") as file:
        json.dump(store, file, ensure_ascii=False, indent=2)


def find_existing_card_id(store: dict, word: str) -> str | None:
    target = normalize_word(word).lower()
    for card_id, card in store.get("cards", {}).items():
        if normalize_word(card.get("word", "")).lower() == target:
            return card_id
    return None


def create_card(word: str, meaning: str = "", example: str = "", source: str = "") -> dict:
    word = normalize_word(word)
    created = now_dt()
    return {
        "id": make_card_id(word),
        "word": word,
        "meaning": str(meaning or "").strip(),
        "example": str(example or "").strip(),
        "source": str(source or "").strip(),
        "created_at": date_string(created),
        "updated_at": date_string(created),
        "last_reviewed_at": "",
        "due_at": date_string(created),
        "interval_days": 0,
        "ease": 2.5,
        "repetitions": 0,
        "lapses": 0,
        "status": "learning",
        "review_count": 0,
    }


def add_or_update_card(word: str, meaning: str = "", example: str = "", source: str = "") -> dict:
    word = normalize_word(word)
    if not word:
        raise ValueError("Word is required.")
    store = load_vocabulary_store()
    existing_id = find_existing_card_id(store, word)
    if existing_id:
        card = store["cards"][existing_id]
        meaning = str(meaning or "").strip()
        example = str(example or "").strip()
        source = str(source or "").strip()
        if meaning and not card.get("meaning"):
            card["meaning"] = meaning
        elif meaning and meaning.lower() not in card.get("meaning", "").lower():
            card["meaning"] = (card.get("meaning", "") + "; " + meaning).strip("; ")
        if example and not card.get("example"):
            card["example"] = example
        if source:
            card["source"] = source
        card["updated_at"] = now_string()
        store["cards"][existing_id] = card
        save_vocabulary_store(store)
        return card
    card = create_card(word=word, meaning=meaning, example=example, source=source)
    store["cards"][card["id"]] = card
    save_vocabulary_store(store)
    return card


def add_vocabulary_items(items, source_context: str = "") -> list[dict]:
    added = []
    if not isinstance(items, list):
        return added
    for item in items:
        try:
            if isinstance(item, str):
                word, meaning, example = item, "", ""
            elif isinstance(item, dict):
                word = item.get("word", "")
                meaning = item.get("meaning", "")
                example = item.get("example", "")
            else:
                continue
            word = normalize_word(word)
            if not word:
                continue
            added.append(add_or_update_card(word=word, meaning=meaning, example=example, source=source_context))
        except Exception:
            continue
    return added


def sync_vocabulary_from_memory() -> dict:
    memory = load_memory()
    vocabulary = memory.get("vocabulary", {})
    items = []
    if isinstance(vocabulary, dict):
        for word, data in vocabulary.items():
            if isinstance(data, dict):
                items.append({"word": word, "meaning": data.get("meaning", "")})
            else:
                items.append({"word": word, "meaning": str(data)})
    added = add_vocabulary_items(items, source_context=f"memory sync · {memory.get('current_topic', '')}")
    return {"added_or_updated": len(added), "summary": vocabulary_summary()}


def parse_due_at(card: dict) -> datetime:
    due_at = card.get("due_at") or card.get("created_at") or now_string()
    try:
        return datetime.strptime(due_at, "%Y-%m-%d %H:%M:%S")
    except Exception:
        return now_dt()


def sort_cards(cards: list[dict]) -> list[dict]:
    return sorted(cards, key=lambda card: (parse_due_at(card), normalize_word(card.get("word", "")).lower()))


def list_cards(include_suspended: bool = False) -> list[dict]:
    store = load_vocabulary_store()
    cards = list(store.get("cards", {}).values())
    if not include_suspended:
        cards = [card for card in cards if card.get("status") != "suspended"]
    return sort_cards(cards)


def due_cards(limit: int = 20) -> list[dict]:
    current = now_dt()
    cards = [card for card in list_cards() if parse_due_at(card) <= current]
    return sort_cards(cards)[:limit]


def get_card(card_id: str) -> dict:
    store = load_vocabulary_store()
    card = store.get("cards", {}).get(card_id)
    if not card:
        raise KeyError("Card not found.")
    return card


def review_card(card_id: str, rating: str) -> dict:
    rating = str(rating or "").lower().strip()
    if rating not in {"again", "hard", "good", "easy"}:
        raise ValueError("Rating must be one of: again, hard, good, easy.")
    store = load_vocabulary_store()
    if card_id not in store.get("cards", {}):
        raise KeyError("Card not found.")
    card = store["cards"][card_id]
    current_interval = int(card.get("interval_days", 0) or 0)
    current_ease = float(card.get("ease", 2.5) or 2.5)
    repetitions = int(card.get("repetitions", 0) or 0)
    lapses = int(card.get("lapses", 0) or 0)
    if rating == "again":
        next_interval = 0
        current_ease = max(1.3, current_ease - 0.25)
        repetitions = 0
        lapses += 1
        status = "learning"
        due_at = now_dt() + timedelta(minutes=10)
    elif rating == "hard":
        next_interval = max(1, current_interval)
        current_ease = max(1.3, current_ease - 0.15)
        repetitions += 1
        status = "learning" if repetitions < 3 else "review"
        due_at = now_dt() + timedelta(days=next_interval)
    elif rating == "good":
        if current_interval <= 0:
            next_interval = 1
        elif current_interval == 1:
            next_interval = 3
        else:
            next_interval = max(2, round(current_interval * current_ease))
        repetitions += 1
        status = "review"
        due_at = now_dt() + timedelta(days=next_interval)
    else:
        current_ease = min(3.2, current_ease + 0.15)
        if current_interval <= 0:
            next_interval = 3
        else:
            next_interval = max(4, round(current_interval * current_ease * 1.3))
        repetitions += 1
        status = "review"
        due_at = now_dt() + timedelta(days=next_interval)
    card["interval_days"] = int(next_interval)
    card["ease"] = round(current_ease, 2)
    card["repetitions"] = repetitions
    card["lapses"] = lapses
    card["status"] = status
    card["review_count"] = int(card.get("review_count", 0) or 0) + 1
    card["last_reviewed_at"] = now_string()
    card["updated_at"] = now_string()
    card["due_at"] = date_string(due_at)
    store["cards"][card_id] = card
    save_vocabulary_store(store)
    return card


def delete_card(card_id: str) -> bool:
    store = load_vocabulary_store()
    if card_id not in store.get("cards", {}):
        return False
    del store["cards"][card_id]
    save_vocabulary_store(store)
    return True


def vocabulary_summary() -> dict:
    cards = list_cards(include_suspended=True)
    due = due_cards(limit=100000)
    learned = [card for card in cards if card.get("status") == "review"]
    learning = [card for card in cards if card.get("status") == "learning"]
    return {
        "total": len(cards),
        "due": len(due),
        "learning": len(learning),
        "review": len(learned),
        "updated_at": load_vocabulary_store().get("updated_at", ""),
    }


def export_vocabulary_csv() -> str:
    cards = list_cards(include_suspended=True)
    OUTPUT_DIR.mkdir(exist_ok=True)
    fields = [
        "id", "word", "meaning", "example", "source", "status", "review_count",
        "repetitions", "lapses", "interval_days", "ease", "created_at", "updated_at",
        "last_reviewed_at", "due_at",
    ]
    with VOCAB_CSV_PATH.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for card in cards:
            writer.writerow({field: card.get(field, "") for field in fields})
    return str(VOCAB_CSV_PATH)


def vocabulary_to_markdown(limit: int = 30) -> str:
    summary = vocabulary_summary()
    cards = list_cards()[:limit]
    lines = [
        "# Vocabulary Review", "",
        f"- Total cards: {summary['total']}",
        f"- Due now: {summary['due']}",
        f"- Learning: {summary['learning']}",
        f"- Review: {summary['review']}", "",
    ]
    if not cards:
        lines.append("No vocabulary cards yet. Sync from memory or continue chatting.")
        return "\n".join(lines)
    lines.append("## Cards")
    for card in cards:
        lines.append(f"- **{card.get('word', '')}** — {card.get('meaning', '')} · due: {card.get('due_at', '')} · status: {card.get('status', '')}")
    return "\n".join(lines)
