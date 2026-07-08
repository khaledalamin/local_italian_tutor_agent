import re
import shutil
import subprocess
from datetime import datetime

from italian_agents.config import OUTPUT_DIR, PIPER_MODEL_PATH, VOICE_LIMITS, TECHNICAL_VOICE_REPLACEMENTS, UNSAFE_VOICE_WORDS

_piper_exe_cache = None
_piper_length_arg_cache = None
_piper_help_text_cache = None

def extract_voice_text(text: str) -> str:
    text = str(text or "")

    # Handles separate-line and inline formats:
    # VOICE_TEXT: ...
    # Some reply. VOICE_TEXT: ...
    match = re.search(
        r"(?:^|\n|\s)VOICE[_\s-]*TEXT\s*:\s*(.+)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )

    if match:
        raw = match.group(1).strip()
        raw = raw.splitlines()[0].strip()
        return raw

    match = re.search(
        r"(?:^|\n|\s)VOICE[_\s-]*LINE\s*:\s*(.+)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )

    if match:
        raw = match.group(1).strip()
        raw = raw.splitlines()[0].strip()
        return raw

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return ""

    fallback = lines[0]
    fallback = re.sub(r"^\s*\d+\.\s*", "", fallback)
    fallback = fallback.replace("**", "")
    return fallback.strip()


def replace_technical_words_for_voice(text: str) -> str:
    for source, target in TECHNICAL_VOICE_REPLACEMENTS.items():
        text = text.replace(source, target)
    return text

def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [part.strip() for part in parts if part.strip()]

def has_unsafe_voice_tokens(text: str) -> bool:
    lower = text.lower()
    return any(token in lower for token in UNSAFE_VOICE_WORDS)

def fallback_voice_sentence(topic: str) -> str:
    topic_lower = topic.lower()
    if "batter" in topic_lower:
        return "Parliamo del tuo progetto sulle batterie."
    if "work" in topic_lower or "lavor" in topic_lower:
        return "Parliamo del tuo lavoro con frasi semplici."
    if "university" in topic_lower or "univers" in topic_lower:
        return "Parliamo della tua vita universitaria."
    if "train" in topic_lower or "stazione" in topic_lower:
        return "Facciamo pratica con una situazione alla stazione."
    return "Continuiamo con una frase semplice in italiano."

def sanitize_voice_text_for_piper(text: str, voice_length: str, topic: str) -> str:
    if not text:
        return fallback_voice_sentence(topic)
    text = replace_technical_words_for_voice(text)
    text = text.replace("**", "").replace("VOICE_TEXT:", "").replace("VOICE_LINE:", "")
    text = text.replace('"', "").replace("[", "").replace("]", "").replace("{", "").replace("}", "")
    text = re.sub(r"[<>|\\/`_*#=~]", " ", text)
    text = re.sub(r"[^A-Za-zÀ-ÖØ-öø-ÿ0-9 ,.;:!?'\-]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if has_unsafe_voice_tokens(text):
        text = fallback_voice_sentence(topic)
    limits = VOICE_LIMITS.get(voice_length, VOICE_LIMITS["medium"])
    sentences = split_sentences(text)
    if sentences:
        text = " ".join(sentences[:limits["max_sentences"]]).strip()
    if len(text) > limits["max_chars"]:
        text = text[:limits["max_chars"]].rsplit(" ", 1)[0].strip()
        if text and text[-1] not in ".!?":
            text += "."
    return text or fallback_voice_sentence(topic)

def get_spoken_italian_text(raw_response: str, voice_length: str, topic: str) -> str:
    return sanitize_voice_text_for_piper(extract_voice_text(raw_response), voice_length, topic)

def remove_voice_text_from_display(text: str) -> str:
    text = str(text or "")

    # Remove VOICE_TEXT even when the model places it inline inside the answer.
    text = re.sub(
        r"(\s*)VOICE[_\s-]*TEXT\s*:\s*.*?(?=\n|$)",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"(\s*)VOICE[_\s-]*LINE\s*:\s*.*?(?=\n|$)",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"(\s*)MEMORY_UPDATE_JSON\s*:\s*.*?(?=\n|$)",
        "",
        text,
        flags=re.IGNORECASE,
    )

    return text.strip()


def clean_display_text(
    text: str,
    voice_length: str,
    topic: str,
) -> str:
    spoken_text = get_spoken_italian_text(
        raw_response=text,
        voice_length=voice_length,
        topic=topic,
    )

    display_text = remove_voice_text_from_display(text)

    cleaned_lines = []
    for line in display_text.splitlines():
        if line.strip():
            cleaned_lines.append(line.rstrip())

    display_text = "\n".join(cleaned_lines).strip()

    if spoken_text:
        display_text += f"\n\n**Spoken Italian:** {spoken_text}"

    return display_text


def get_piper_exe() -> str | None:
    global _piper_exe_cache
    if _piper_exe_cache is not None:
        return _piper_exe_cache
    _piper_exe_cache = shutil.which("piper")
    return _piper_exe_cache

def get_piper_help_text() -> str:
    global _piper_help_text_cache
    if _piper_help_text_cache is not None:
        return _piper_help_text_cache
    piper_exe = get_piper_exe()
    if piper_exe is None:
        _piper_help_text_cache = ""
        return _piper_help_text_cache
    try:
        result = subprocess.run([piper_exe, "--help"], text=True, capture_output=True, check=False)
        _piper_help_text_cache = result.stdout + result.stderr
    except Exception:
        _piper_help_text_cache = ""
    return _piper_help_text_cache

def get_piper_length_argument() -> str | None:
    global _piper_length_arg_cache
    if _piper_length_arg_cache is not None:
        return _piper_length_arg_cache
    help_text = get_piper_help_text()
    if "--length_scale" in help_text:
        _piper_length_arg_cache = "--length_scale"
    elif "--length-scale" in help_text:
        _piper_length_arg_cache = "--length-scale"
    else:
        _piper_length_arg_cache = ""
    return _piper_length_arg_cache or None

def normalize_wav_if_possible(audio_path) -> None:
    try:
        import soundfile as sf
        import numpy as np
        data, samplerate = sf.read(str(audio_path), always_2d=False)
        if data is None:
            return
        if hasattr(data, "ndim") and data.ndim > 1:
            data = data.mean(axis=1)
        max_abs = float(np.max(np.abs(data))) if len(data) else 0.0
        if max_abs > 0:
            data = data / max_abs * 0.80
        sf.write(str(audio_path), data, samplerate, subtype="PCM_16")
    except Exception as error:
        print(f"Audio normalization skipped: {error}")

def make_tts_audio(text: str, length_scale: float = 1.35, voice_length: str = "medium", topic: str = "daily life in Italy") -> str | None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    output_dir = OUTPUT_DIR / "audio"
    output_dir.mkdir(parents=True, exist_ok=True)
    audio_path = output_dir / f"italian_tutor_piper_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.wav"
    speech_text = get_spoken_italian_text(text, voice_length, topic)
    if not speech_text:
        return None
    if not PIPER_MODEL_PATH.exists():
        print(f"Piper model not found: {PIPER_MODEL_PATH}")
        return None
    piper_exe = get_piper_exe()
    if piper_exe is None:
        print("Piper command not found. Run: uv add piper-tts")
        return None
    command = [piper_exe, "--model", str(PIPER_MODEL_PATH), "--output_file", str(audio_path)]
    length_arg = get_piper_length_argument()
    if length_arg is not None:
        command.extend([length_arg, str(float(length_scale))])
    help_text = get_piper_help_text()
    if "--sentence_silence" in help_text:
        command.extend(["--sentence_silence", "0.35"])
    elif "--sentence-silence" in help_text:
        command.extend(["--sentence-silence", "0.35"])
    try:
        result = subprocess.run(command, input=speech_text, text=True, capture_output=True, check=True)
        if audio_path.exists():
            normalize_wav_if_possible(audio_path)
            return str(audio_path)
        print("Piper finished but no audio file was created.")
        print(result.stdout)
        print(result.stderr)
        return None
    except subprocess.CalledProcessError as error:
        print("Piper failed.")
        print(error.stdout)
        print(error.stderr)
        return None
