import json
from datetime import datetime

from italian_agents.config import OUTPUT_DIR
from italian_agents.database import record_event


ONBOARDING_PATH = OUTPUT_DIR / "onboarding_profile.json"


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def default_onboarding() -> dict:
    return {
        "completed": False,
        "created_at": "",
        "updated_at": "",
        "goals": ["Italian", "Patente"],
        "daily_minutes": 15,
        "italian_level": "auto",
        "english_explanations": True,
        "voice_enabled": True,
        "preferred_mode": "mixed",
        "notes": "",
    }


def load_onboarding() -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)

    if not ONBOARDING_PATH.exists():
        data = default_onboarding()
        save_onboarding(data)
        return data

    try:
        with ONBOARDING_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            raise ValueError("Invalid onboarding file.")

        merged = default_onboarding()
        merged.update(data)
        return merged
    except Exception:
        data = default_onboarding()
        save_onboarding(data)
        return data


def save_onboarding(data: dict) -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)
    existing = default_onboarding()
    existing.update(data or {})
    if not existing.get("created_at"):
        existing["created_at"] = now_string()
    existing["updated_at"] = now_string()

    with ONBOARDING_PATH.open("w", encoding="utf-8") as file:
        json.dump(existing, file, ensure_ascii=False, indent=2)

    record_event(
        event_type="onboarding_saved",
        source="onboarding",
        title="Onboarding profile saved",
        payload={k: v for k, v in existing.items() if k != "notes"},
    )

    return existing


def reset_onboarding() -> dict:
    data = default_onboarding()
    save_onboarding(data)
    return data


def onboarding_plan() -> dict:
    profile = load_onboarding()
    goals = profile.get("goals", [])
    minutes = int(profile.get("daily_minutes", 15) or 15)

    blocks = []
    if "Italian" in goals:
        blocks.append({"title": "Italian conversation", "minutes": max(3, minutes // 3)})
        blocks.append({"title": "Vocabulary + grammar review", "minutes": max(3, minutes // 4)})
    if "Patente" in goals:
        blocks.append({"title": "Patente quiz/theory", "minutes": max(4, minutes // 3)})

    if not blocks:
        blocks.append({"title": "Smart mixed session", "minutes": minutes})

    return {
        "profile": profile,
        "recommended_blocks": blocks,
        "total_minutes": sum(block["minutes"] for block in blocks),
    }
