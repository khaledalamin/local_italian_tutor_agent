import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from italian_agents.config import OUTPUT_DIR
from italian_agents.database import record_event


ROAD_SIGN_DIR = OUTPUT_DIR / "road_signs"
ROAD_SIGN_PATH = ROAD_SIGN_DIR / "road_sign_cards.json"


DEFAULT_SIGNS = [
    {
        "name": "Dare precedenza",
        "category": "precedenza",
        "meaning_it": "Devi dare la precedenza ai veicoli che circolano sulla strada con diritto di precedenza.",
        "meaning_en": "You must give priority to vehicles on the priority road.",
        "driver_action": "Rallenta, controlla e lascia passare chi ha precedenza.",
    },
    {
        "name": "STOP",
        "category": "precedenza",
        "meaning_it": "Devi fermarti completamente e dare precedenza.",
        "meaning_en": "You must stop completely and give priority.",
        "driver_action": "Fermati alla linea di arresto, controlla, poi riparti solo se sicuro.",
    },
    {
        "name": "Divieto di accesso",
        "category": "divieto",
        "meaning_it": "È vietato entrare da questo lato della strada.",
        "meaning_en": "Entry from this side is forbidden.",
        "driver_action": "Non entrare. Cerca un altro percorso.",
    },
    {
        "name": "Senso vietato",
        "category": "divieto",
        "meaning_it": "È vietato procedere in quella direzione.",
        "meaning_en": "You may not proceed in that direction.",
        "driver_action": "Non proseguire in quella direzione.",
    },
    {
        "name": "Rotatoria",
        "category": "obbligo/indicazione",
        "meaning_it": "Indica una circolazione rotatoria o obbligo di seguire il senso della rotatoria.",
        "meaning_en": "Indicates roundabout circulation or obligation to follow the roundabout direction.",
        "driver_action": "Rallenta, guarda la segnaletica e rispetta le precedenze.",
    },
    {
        "name": "Attraversamento pedonale",
        "category": "pericolo/indicazione",
        "meaning_it": "Segnala la presenza di un attraversamento pedonale.",
        "meaning_en": "Indicates a pedestrian crossing.",
        "driver_action": "Rallenta e dai precedenza ai pedoni.",
    },
]


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ensure_dir() -> None:
    ROAD_SIGN_DIR.mkdir(parents=True, exist_ok=True)


def load_cards() -> list[dict]:
    ensure_dir()

    if not ROAD_SIGN_PATH.exists():
        cards = []
        for sign in DEFAULT_SIGNS:
            cards.append(
                {
                    "id": f"sign_{uuid4().hex[:10]}",
                    "image_path": "",
                    "created_at": now_string(),
                    "review_count": 0,
                    "wrong_count": 0,
                    **sign,
                }
            )
        save_cards(cards)
        return cards

    try:
        with ROAD_SIGN_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)

        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_cards(cards: list[dict]) -> None:
    ensure_dir()

    with ROAD_SIGN_PATH.open("w", encoding="utf-8") as file:
        json.dump(cards, file, ensure_ascii=False, indent=2)


def add_sign_card(
    name: str,
    category: str,
    meaning_it: str,
    meaning_en: str = "",
    driver_action: str = "",
    image_path: str = "",
) -> dict:
    cards = load_cards()
    card = {
        "id": f"sign_{uuid4().hex[:10]}",
        "name": str(name or "Unnamed sign").strip(),
        "category": str(category or "general").strip(),
        "meaning_it": str(meaning_it or "").strip(),
        "meaning_en": str(meaning_en or "").strip(),
        "driver_action": str(driver_action or "").strip(),
        "image_path": str(image_path or "").strip(),
        "created_at": now_string(),
        "review_count": 0,
        "wrong_count": 0,
    }
    cards.append(card)
    save_cards(cards)

    record_event(
        event_type="road_sign_added",
        source="road_signs",
        title=card["name"],
        payload={"category": card["category"], "has_image": bool(image_path)},
    )

    return card


def road_sign_dashboard() -> dict:
    cards = load_cards()
    categories = {}

    for card in cards:
        category = card.get("category", "general")
        categories[category] = categories.get(category, 0) + 1

    return {
        "total": len(cards),
        "categories": categories,
        "cards": cards[:20],
        "path": str(ROAD_SIGN_DIR),
    }


def make_sign_quiz() -> dict:
    cards = load_cards()

    if not cards:
        return {"ok": False, "message": "No road sign cards available."}

    # Prioritize signs answered wrong before.
    cards_sorted = sorted(cards, key=lambda item: (item.get("wrong_count", 0), -item.get("review_count", 0)), reverse=True)
    card = cards_sorted[0]

    options = [card.get("name", "")]
    for other in cards:
        name = other.get("name", "")
        if name and name not in options:
            options.append(name)
        if len(options) >= 4:
            break

    return {
        "ok": True,
        "card_id": card["id"],
        "question": "Che cosa indica questo segnale?",
        "image_path": card.get("image_path", ""),
        "category": card.get("category", ""),
        "options": options,
    }


def answer_sign_quiz(card_id: str, answer: str) -> dict:
    cards = load_cards()
    answer = str(answer or "").strip().lower()

    for card in cards:
        if card.get("id") == card_id:
            correct = answer == str(card.get("name", "")).strip().lower()
            card["review_count"] = int(card.get("review_count", 0) or 0) + 1
            if not correct:
                card["wrong_count"] = int(card.get("wrong_count", 0) or 0) + 1

            save_cards(cards)
            record_event(
                event_type="road_sign_answered",
                source="road_signs",
                title=card.get("name", ""),
                payload={"correct": correct, "answer": answer},
            )

            return {
                "ok": True,
                "correct": correct,
                "correct_answer": card.get("name", ""),
                "explanation": (
                    f"Italiano: {card.get('meaning_it', '')}\n\n"
                    f"English: {card.get('meaning_en', '')}\n\n"
                    f"Azione: {card.get('driver_action', '')}"
                ),
                "card": card,
                "dashboard": road_sign_dashboard(),
            }

    return {"ok": False, "message": "Road sign card not found."}
