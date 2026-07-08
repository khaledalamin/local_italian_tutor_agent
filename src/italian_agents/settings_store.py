import json
from italian_agents.config import SETTINGS_PATH

def default_settings() -> dict:
    return {
        "mode": "normal",
        "level": "auto",
        "topic": "",
        "temperature": 0.22,
        "max_tokens": 190,
        "memory_interval": 4,
        "voice_enabled": True,
        "voice_length": "medium",
        "piper_length_scale": 1.35,
        "fast_mode": True,
    }

def load_settings() -> dict:
    SETTINGS_PATH.parent.mkdir(exist_ok=True)
    if not SETTINGS_PATH.exists():
        settings = default_settings()
        save_settings(settings)
        return settings
    try:
        with SETTINGS_PATH.open("r", encoding="utf-8") as file:
            loaded = json.load(file)
        settings = default_settings()
        settings.update(loaded)
        return settings
    except Exception:
        settings = default_settings()
        save_settings(settings)
        return settings

def save_settings(settings: dict) -> None:
    SETTINGS_PATH.parent.mkdir(exist_ok=True)
    with SETTINGS_PATH.open("w", encoding="utf-8") as file:
        json.dump(settings, file, ensure_ascii=False, indent=2)

def save_ui_settings(mode, level, topic, temperature, max_tokens, memory_interval, voice_enabled, voice_length, piper_length_scale, fast_mode):
    settings = {
        "mode": mode,
        "level": level,
        "topic": topic,
        "temperature": float(temperature),
        "max_tokens": int(max_tokens),
        "memory_interval": int(memory_interval),
        "voice_enabled": bool(voice_enabled),
        "voice_length": voice_length,
        "piper_length_scale": float(piper_length_scale),
        "fast_mode": bool(fast_mode),
    }
    save_settings(settings)
    return "✅ Settings saved locally."
