import json
from datetime import datetime
from uuid import uuid4

from italian_agents.config import OUTPUT_DIR
from italian_agents.database import record_event


PROFILE_PATH = OUTPUT_DIR / "user_profiles.json"


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def default_store() -> dict:
    return {
        "current_profile_id": "khaled",
        "profiles": {
            "khaled": {
                "id": "khaled",
                "name": "Khaled",
                "email": "",
                "created_at": now_string(),
                "updated_at": now_string(),
                "notes": "Default local profile",
            }
        },
    }


def load_profiles() -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)

    if not PROFILE_PATH.exists():
        store = default_store()
        save_profiles(store)
        return store

    try:
        with PROFILE_PATH.open("r", encoding="utf-8") as file:
            store = json.load(file)

        if not isinstance(store, dict):
            raise ValueError("Invalid profile store.")

        store.setdefault("current_profile_id", "khaled")
        store.setdefault("profiles", default_store()["profiles"])
        return store
    except Exception:
        store = default_store()
        save_profiles(store)
        return store


def save_profiles(store: dict) -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)

    with PROFILE_PATH.open("w", encoding="utf-8") as file:
        json.dump(store, file, ensure_ascii=False, indent=2)

    return store


def list_profiles() -> dict:
    store = load_profiles()
    profiles = list(store.get("profiles", {}).values())
    return {
        "current_profile_id": store.get("current_profile_id"),
        "profiles": profiles,
    }


def create_profile(name: str, email: str = "", notes: str = "") -> dict:
    store = load_profiles()
    profile_id = f"user_{uuid4().hex[:8]}"

    profile = {
        "id": profile_id,
        "name": str(name or "New User").strip(),
        "email": str(email or "").strip(),
        "notes": str(notes or "").strip(),
        "created_at": now_string(),
        "updated_at": now_string(),
    }

    store.setdefault("profiles", {})[profile_id] = profile
    store["current_profile_id"] = profile_id
    save_profiles(store)

    record_event(
        event_type="profile_created",
        source="profiles",
        title=profile["name"],
        payload={"profile_id": profile_id},
    )

    return {"profile": profile, **list_profiles()}


def switch_profile(profile_id: str) -> dict:
    store = load_profiles()

    if profile_id not in store.get("profiles", {}):
        raise KeyError("Profile not found.")

    store["current_profile_id"] = profile_id
    save_profiles(store)

    record_event(
        event_type="profile_switched",
        source="profiles",
        title=profile_id,
        payload={},
    )

    return list_profiles()


def current_profile() -> dict:
    store = load_profiles()
    profile_id = store.get("current_profile_id")
    return store.get("profiles", {}).get(profile_id) or list(store.get("profiles", {}).values())[0]
