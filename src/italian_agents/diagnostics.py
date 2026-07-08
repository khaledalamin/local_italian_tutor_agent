import shutil
import time
import requests

from italian_agents.config import OLLAMA_URL, MODEL_NAME, MEMORY_PATH, SETTINGS_PATH, PIPER_MODEL_PATH, WHISPER_MODEL_PATH
from italian_agents.memory_store import load_memory
from italian_agents.settings_store import load_settings
from italian_agents.ollama_client import call_ollama
from italian_agents.voice_engine import make_tts_audio

def ok_line(name: str, detail: str = "") -> str:
    return f"✅ **{name}:** {detail}" if detail else f"✅ **{name}**"

def warn_line(name: str, detail: str = "") -> str:
    return f"⚠️ **{name}:** {detail}" if detail else f"⚠️ **{name}**"

def bad_line(name: str, detail: str = "") -> str:
    return f"❌ **{name}:** {detail}" if detail else f"❌ **{name}**"

def ollama_tags_url() -> str:
    return OLLAMA_URL.replace("/api/chat", "/api/tags")

def check_ollama() -> list[str]:
    lines = []
    try:
        start = time.perf_counter()
        response = requests.get(ollama_tags_url(), timeout=10)
        elapsed = time.perf_counter() - start
        response.raise_for_status()
        models = response.json().get("models", [])
        model_names = [item.get("name", "") for item in models if item.get("name", "")]
        lines.append(ok_line("Ollama server", f"running · response time {elapsed:.2f} s"))
        if MODEL_NAME in model_names:
            lines.append(ok_line("Selected model", MODEL_NAME))
        else:
            close_matches = [name for name in model_names if MODEL_NAME.split(":")[0] in name]
            if close_matches:
                lines.append(warn_line("Selected model", f"{MODEL_NAME} not exact, but found: {', '.join(close_matches[:3])}"))
            else:
                shown_models = ", ".join(model_names[:5]) if model_names else "no models listed"
                lines.append(bad_line("Selected model", f"{MODEL_NAME} not found. Available: {shown_models}"))
    except Exception as error:
        lines.append(bad_line("Ollama server", f"not reachable at {OLLAMA_URL}. Error: {error}"))
    return lines

def check_piper() -> list[str]:
    lines = []
    piper_exe = shutil.which("piper")
    lines.append(ok_line("Piper command", piper_exe) if piper_exe else bad_line("Piper command", "not found. Run: uv add piper-tts"))
    lines.append(ok_line("Piper Italian model", str(PIPER_MODEL_PATH)) if PIPER_MODEL_PATH.exists() else bad_line("Piper Italian model", f"missing: {PIPER_MODEL_PATH}"))
    return lines

def check_whisper() -> list[str]:
    return [ok_line("Whisper model folder", str(WHISPER_MODEL_PATH)) if WHISPER_MODEL_PATH.exists() else bad_line("Whisper model folder", f"missing: {WHISPER_MODEL_PATH}")]

def check_memory_and_settings() -> list[str]:
    lines = []
    try:
        memory = load_memory()
        lines.append(ok_line("Memory file", f"{MEMORY_PATH} · level: {memory.get('profile', {}).get('estimated_level', 'unknown')} · topic: {memory.get('current_topic', 'unknown')}"))
    except Exception as error:
        lines.append(bad_line("Memory file", f"could not load memory: {error}"))
    try:
        settings = load_settings()
        lines.append(ok_line("Settings file", f"{SETTINGS_PATH} · voice: {settings.get('voice_length', 'unknown')} · fast mode: {settings.get('fast_mode', 'unknown')}"))
    except Exception as error:
        lines.append(bad_line("Settings file", f"could not load settings: {error}"))
    return lines

def run_diagnostics() -> str:
    lines = [
        "# System Diagnostics", "",
        f"**Model:** `{MODEL_NAME}`",
        f"**Ollama URL:** `{OLLAMA_URL}`", "",
        "## Ollama",
    ]
    lines.extend(check_ollama())
    lines += ["", "## Piper Voice"]
    lines.extend(check_piper())
    lines += ["", "## Whisper Speech Recognition"]
    lines.extend(check_whisper())
    lines += ["", "## Memory and Settings"]
    lines.extend(check_memory_and_settings())
    lines += [
        "", "## Recommended settings",
        "- Fast mode: **ON**",
        "- Answer length: **180–220**",
        "- Speech length: **short** or **medium**",
        "- Piper slowness: **1.35–1.45**",
        "- Memory update interval: **4**",
    ]
    return "\n".join(lines)

def test_ollama_generation() -> str:
    lines = ["# Ollama Generation Test", ""]
    messages = [
        {"role": "system", "content": "You are a diagnostic test. Reply with one short sentence only."},
        {"role": "user", "content": "Say that the local Italian tutor is working."},
    ]
    try:
        start = time.perf_counter()
        response = call_ollama(messages=messages, temperature=0.0, max_tokens=30)
        elapsed = time.perf_counter() - start
        lines.append(ok_line("Ollama generation", f"completed in {elapsed:.2f} s"))
        lines += ["", "## Model reply", response]
    except Exception as error:
        lines.append(bad_line("Ollama generation", str(error)))
    return "\n".join(lines)

def test_piper_voice():
    diagnostic_text = "VOICE_TEXT: Ciao Khaled, il sistema vocale funziona. Facciamo pratica con una frase semplice."
    audio_path = make_tts_audio(text=diagnostic_text, length_scale=1.35, voice_length="medium", topic="daily life in Italy")
    if audio_path:
        status = "# Piper Voice Test\n\n✅ Piper generated a test voice file.\n\n" + f"File: `{audio_path}`\n\nThe spoken text should be clean Italian, without noise."
        return audio_path, status
    return None, "# Piper Voice Test\n\n❌ Piper could not generate audio.\n\nCheck that Piper is installed and that the Italian model path is correct."
