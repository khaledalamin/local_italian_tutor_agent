import os
import re
import json
import shutil
import subprocess
from pathlib import Path
from datetime import datetime

import gradio as gr
import requests
from faster_whisper import WhisperModel


os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"

# =========================
# LOCAL MODEL CONFIGURATION
# =========================

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "llama3.2:latest"

MEMORY_PATH = Path("outputs") / "italian_memory.json"

# =========================
# SPEED / CONVERSATION CONFIG
# =========================

MAX_VOICE_CHARS = 95

TECHNICAL_VOICE_REPLACEMENTS = {
    "machine learning": "apprendimento automatico",
    "Machine Learning": "apprendimento automatico",
    "digital twin": "gemello digitale",
    "Digital Twin": "gemello digitale",
    "AI": "intelligenza artificiale",
    "BMS": "sistema di gestione della batteria",
    "state of charge": "stato di carica",
    "State of Charge": "stato di carica",
    "state of health": "stato di salute",
    "State of Health": "stato di salute",
    "battery management system": "sistema di gestione della batteria",
}

# Send only recent messages to Ollama for speed.
MAX_RECENT_MESSAGES = 8

# Analyzer uses fewer tokens because it only outputs JSON.
ANALYZER_MAX_TOKENS = 180

# Natural tutor answer limit. You can tune this from the UI too.
DEFAULT_TUTOR_MAX_TOKENS = 240

# Run silent memory analyzer every N user turns.
# 1 = best memory, slower.
# 2 = faster, still good.
ANALYZE_EVERY_N_USER_TURNS = 1

_piper_exe_cache = None
_piper_length_arg_cache = None
_piper_help_text_cache = None

GRAMMAR_TOPIC_KEYWORDS = [
    "presente continuo",
    "presente",
    "passato prossimo",
    "imperfetto",
    "futuro",
    "articoli",
    "preposizioni",
    "verbi",
    "tempi verbali",
    "grammatica",
]

PIPER_MODEL_PATH = (
    Path("models")
    / "piper"
    / "it_IT-paola-medium"
    / "it_IT-paola-medium.onnx"
)

WHISPER_MODEL_PATH = Path("models") / "whisper" / "base"
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"

_whisper_model = None


# =========================
# SYSTEM PROMPT
# =========================

BASE_RULES = """
You are Khaled's fully local private Italian tutor.

You are a professional Italian teacher.
You are not limited to café vocabulary.
You can talk about any practical topic the learner chooses.

Main goals:
- Help Khaled speak Italian naturally.
- Understand his level from his messages and memory.
- Correct mistakes gently.
- Keep the conversation alive.
- Be practical, warm, and professional.
- Adapt to topics such as daily life, university, work, job interviews, train station, doctor, immigration office, emails, engineering, battery research, machine learning, and digital twins.

Global rules:
- Reply naturally, not like a rigid template.
- Keep responses short but useful.
- Use simple English explanations when needed.
- Use Italian naturally, but do not overwhelm the learner.
- Correct only the most important mistake unless asked for full correction.
- Ask one natural follow-up question when conversation should continue.
- Avoid pork examples.
- Prefer useful Italian for real life in Italy.
- If the user asks to continue from the previous topic, use memory.
- Do not output memory JSON.
- Do not mention internal memory unless the user asks.

Voice rule:
At the end of every response, include exactly one line:
VOICE_LINE: <one short natural Italian sentence only>

The VOICE_LINE must:
- be only Italian
- be short
- sound natural
- contain no English
- contain no markdown
- contain no numbering
"""


ANALYZER_RULES = """
You are a silent Italian-learning analyzer.

You do not talk to the learner.
You only analyze the latest conversation turn and return compact JSON.

Your job:
- Estimate the learner's Italian level.
- Identify weak grammar/vocabulary points.
- Identify new useful vocabulary.
- Update the current topic.
- Create a short memory summary.
- Recommend what to practice next.

Return ONLY valid JSON.
No markdown.
No explanation.
No extra text.

JSON schema:
{
  "current_topic": "short topic name",
  "estimated_level": "A1 beginner / A2 beginner / A2 elementary / B1 intermediate / B2 upper-intermediate",
  "weak_points": ["short weak point 1", "short weak point 2"],
  "new_vocabulary": [
    {"word": "Italian word or phrase", "meaning": "English meaning"}
  ],
  "recommendation": "one short practical recommendation",
  "summary": "one short summary of the conversation so far"
}
"""


# =========================
# MEMORY
# =========================

def replace_technical_words_for_voice(text: str) -> str:
    """
    Piper Italian voice works better when English technical words are converted
    into Italian before speech generation.
    """
    for source, target in TECHNICAL_VOICE_REPLACEMENTS.items():
        text = text.replace(source, target)

    return text


def keep_first_sentence(text: str) -> str:
    """
    Keep voice short and clean.
    Long sentences often sound worse in Piper.
    """
    parts = re.split(r"(?<=[.!?])\s+", text.strip())

    if parts:
        return parts[0].strip()

    return text.strip()


def sanitize_voice_text_for_piper(text: str) -> str:
    """
    Convert the model's VOICE_LINE into safe Italian text for Piper.
    This prevents noise caused by mixed English, markdown, symbols, or very long text.
    """
    if not text:
        return ""

    text = replace_technical_words_for_voice(text)

    # Remove markdown / strange UI characters
    text = text.replace("**", "")
    text = text.replace("🔊", "")
    text = text.replace("VOICE_LINE:", "")
    text = text.replace('"', "")
    text = text.replace("'", "'")
    text = text.replace("[", "")
    text = text.replace("]", "")
    text = text.replace("{", "")
    text = text.replace("}", "")

    # Remove code-like symbols that TTS may pronounce badly
    text = re.sub(r"[<>|\\/`_*#=~]", " ", text)

    # Normalize spaces
    text = re.sub(r"\s+", " ", text).strip()

    # Keep only first sentence
    text = keep_first_sentence(text)

    # If still too long, shorten it safely
    if len(text) > MAX_VOICE_CHARS:
        text = text[:MAX_VOICE_CHARS].rsplit(" ", 1)[0].strip()
        if not text.endswith("."):
            text += "."

    # Final safety fallback
    if not text:
        text = "Continuiamo con questo argomento."

    return text


def get_spoken_italian_text(raw_response: str) -> str:
    """
    One central function used by both:
    - chat display
    - Piper audio generation

    This guarantees that the visible spoken line and audio match.
    """
    raw_voice_line = extract_voice_line(raw_response)
    return sanitize_voice_text_for_piper(raw_voice_line)

def default_memory() -> dict:
    return {
        "profile": {
            "name": "Khaled",
            "target_language": "Italian",
            "estimated_level": "A1 beginner",
            "learning_style": "practical conversation with gentle correction",
        },
        "current_topic": "daily life in Italy",
        "last_summary": "",
        "topic_history": [],
        "weak_points": {},
        "vocabulary": {},
        "recommendations": [],
        "updated_at": "",
    }


def load_memory() -> dict:
    MEMORY_PATH.parent.mkdir(exist_ok=True)

    if not MEMORY_PATH.exists():
        memory = default_memory()
        save_memory(memory)
        return memory

    try:
        with MEMORY_PATH.open("r", encoding="utf-8") as file:
            loaded_memory = json.load(file)

        memory = default_memory()

        for key, value in loaded_memory.items():
            memory[key] = value

        if "profile" not in memory:
            memory["profile"] = default_memory()["profile"]

        if "weak_points" not in memory:
            memory["weak_points"] = {}

        if "vocabulary" not in memory:
            memory["vocabulary"] = {}

        if "recommendations" not in memory:
            memory["recommendations"] = []

        if "topic_history" not in memory:
            memory["topic_history"] = []

        return memory

    except Exception:
        memory = default_memory()
        save_memory(memory)
        return memory


def save_memory(memory: dict) -> None:
    MEMORY_PATH.parent.mkdir(exist_ok=True)
    memory["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with MEMORY_PATH.open("w", encoding="utf-8") as file:
        json.dump(memory, file, ensure_ascii=False, indent=2)


def reset_memory_file() -> str:
    memory = default_memory()
    save_memory(memory)
    return memory_to_display(memory)


def memory_to_prompt(memory: dict) -> str:
    weak_points = memory.get("weak_points", {})
    weak_sorted = sorted(
        weak_points.items(),
        key=lambda item: item[1].get("count", 0),
        reverse=True,
    )[:6]

    weak_text = ", ".join([item[0] for item in weak_sorted]) if weak_sorted else "none yet"

    vocab = memory.get("vocabulary", {})
    vocab_items = list(vocab.keys())[-8:]
    vocab_text = ", ".join(vocab_items) if vocab_items else "none yet"

    recommendations = memory.get("recommendations", [])[-3:]
    recommendation_text = " | ".join(recommendations) if recommendations else "none yet"

    return f"""
Learner memory:
- Name: {memory.get("profile", {}).get("name", "Khaled")}
- Estimated level: {memory.get("profile", {}).get("estimated_level", "A1 beginner")}
- Current topic: {memory.get("current_topic", "daily life in Italy")}
- Short conversation summary: {memory.get("last_summary", "")}
- Main weak points: {weak_text}
- Recent vocabulary: {vocab_text}
- Recent recommendations: {recommendation_text}

Use this memory silently to adapt the conversation.
Do not repeat the full memory to the learner.
"""


def memory_to_display(memory: dict) -> str:
    weak_points = memory.get("weak_points", {})
    weak_sorted = sorted(
        weak_points.items(),
        key=lambda item: item[1].get("count", 0),
        reverse=True,
    )[:6]

    vocab = memory.get("vocabulary", {})
    vocab_items = list(vocab.keys())[-10:]

    recommendations = memory.get("recommendations", [])[-5:]

    lines = []
    lines.append("## Local Memory")
    lines.append("")
    lines.append(f"- **Estimated level:** {memory.get('profile', {}).get('estimated_level', 'A1 beginner')}")
    lines.append(f"- **Current topic:** {memory.get('current_topic', 'daily life in Italy')}")
    lines.append(f"- **Last summary:** {memory.get('last_summary', '') or 'No summary yet.'}")
    lines.append("")

    lines.append("### Weak points")
    if weak_sorted:
        for name, data in weak_sorted:
            lines.append(
                f"- {name} | count: {data.get('count', 0)} | last seen: {data.get('last_seen', '')}"
            )
    else:
        lines.append("- No weak points yet.")

    lines.append("")
    lines.append("### Recent vocabulary")
    if vocab_items:
        for word in vocab_items:
            meaning = vocab[word].get("meaning", "")
            lines.append(f"- {word}: {meaning}")
    else:
        lines.append("- No vocabulary yet.")

    lines.append("")
    lines.append("### Recommendations")
    if recommendations:
        for item in recommendations:
            lines.append(f"- {item}")
    else:
        lines.append("- No recommendations yet.")

    return "\n".join(lines)


def looks_like_grammar_topic(topic: str) -> bool:
    topic = topic.lower().strip()

    return any(keyword in topic for keyword in GRAMMAR_TOPIC_KEYWORDS)


def infer_topic_from_user_message(user_message: str, fallback_topic: str, memory: dict) -> str:
    """
    Keep communicative topic separate from grammar weak points.
    Example:
    - User talks about batteries and machine learning
      → topic should be battery research / machine learning
    - Analyzer says presente continuo
      → that should be weak point, not current topic
    """
    text = user_message.lower()

    if "batter" in text or "machine learning" in text or "digital twin" in text:
        return "battery research and machine learning"

    if "univers" in text:
        return "university Italian"

    if "lavor" in text or "work" in text or "job" in text:
        return "work Italian"

    if "train" in text or "stazione" in text:
        return "train station Italian"

    if "doctor" in text or "medico" in text:
        return "doctor appointment Italian"

    if fallback_topic and fallback_topic.strip():
        return fallback_topic.strip()

    return memory.get("current_topic", "daily life in Italy")

def apply_memory_update(memory: dict, update: dict, fallback_topic: str) -> dict:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not isinstance(update, dict):
        update = {}

    current_topic = update.get("current_topic") or fallback_topic

    if current_topic:
        current_topic = str(current_topic).strip()

        # Do not allow grammar weak points to replace the real conversation topic.
        if looks_like_grammar_topic(current_topic):
            current_topic = fallback_topic

        if current_topic:
            memory["current_topic"] = current_topic

        history = memory.get("topic_history", [])
        if current_topic not in history:
            history.append(current_topic)

        memory["topic_history"] = history[-30:]

    estimated_level = update.get("estimated_level")
    if estimated_level:
        memory["profile"]["estimated_level"] = str(estimated_level).strip()

    summary = update.get("summary")
    if summary:
        memory["last_summary"] = str(summary).strip()

    weak_points = update.get("weak_points", [])
    if isinstance(weak_points, list):
        for point in weak_points:
            point = str(point).strip()
            if not point:
                continue

            if point not in memory["weak_points"]:
                memory["weak_points"][point] = {
                    "count": 0,
                    "last_seen": "",
                }

            memory["weak_points"][point]["count"] += 1
            memory["weak_points"][point]["last_seen"] = now

    new_vocabulary = update.get("new_vocabulary", [])
    if isinstance(new_vocabulary, list):
        for item in new_vocabulary:
            if isinstance(item, str):
                word = item.strip()
                meaning = ""
            elif isinstance(item, dict):
                word = str(item.get("word", "")).strip()
                meaning = str(item.get("meaning", "")).strip()
            else:
                continue

            if not word:
                continue

            memory["vocabulary"][word] = {
                "meaning": meaning,
                "last_seen": now,
            }

    recommendation = update.get("recommendation")
    if recommendation:
        recommendation = str(recommendation).strip()
        recommendations = memory.get("recommendations", [])

        if recommendation and recommendation not in recommendations:
            recommendations.append(recommendation)

        memory["recommendations"] = recommendations[-20:]

    save_memory(memory)
    return memory


# =========================
# PROMPT BUILDING
# =========================

def get_system_prompt(mode: str, level: str, topic: str, memory: dict) -> str:
    mode_instruction = f"""
Current mode: {mode}
Selected level: {level}
Selected topic box: {topic}

Mode behavior:
- normal: speak naturally, correct gently, continue conversation.
- correction: focus on correcting the user's sentence.
- roleplay: create a realistic situation based on the topic.
- recommendation: analyze level, weak points, and suggest what to study next.

If level is "auto", adapt from memory and the user's latest message.
If topic is empty, continue from memory.
"""

    return BASE_RULES + "\n\n" + memory_to_prompt(memory) + "\n\n" + mode_instruction

def content_to_plain_text(content) -> str:
    """
    Gradio can store message content as:
    - plain string
    - {"text": "...", "type": "text"}
    - [{"text": "...", "type": "text"}]
    This function converts all formats into clean text.
    """
    if content is None:
        return ""

    if isinstance(content, str):
        return content

    if isinstance(content, dict):
        if "text" in content:
            return str(content["text"])

        if "content" in content:
            return content_to_plain_text(content["content"])

        return json.dumps(content, ensure_ascii=False)

    if isinstance(content, list):
        parts = []

        for item in content:
            item_text = content_to_plain_text(item)
            if item_text:
                parts.append(item_text)

        return "\n".join(parts)

    return str(content)


def sanitize_chat_history(history) -> list[dict]:
    clean_history = []

    if not history:
        return clean_history

    for item in history:
        if not isinstance(item, dict):
            continue

        role = item.get("role")
        content = content_to_plain_text(item.get("content", ""))

        if role not in {"user", "assistant"}:
            continue

        if not content:
            continue

        clean_history.append(
            {
                "role": role,
                "content": content,
            }
        )

    return clean_history


def normalize_history_for_ollama(history) -> list[dict]:
    clean_history = sanitize_chat_history(history)

    # Keep only recent messages for speed.
    # Older context is preserved through memory["last_summary"].
    return clean_history[-MAX_RECENT_MESSAGES:]


def build_ollama_messages(
    message: str,
    history,
    mode: str,
    level: str,
    topic: str,
    memory: dict,
) -> list[dict]:
    messages = [
        {
            "role": "system",
            "content": get_system_prompt(mode, level, topic, memory),
        }
    ]

    messages.extend(normalize_history_for_ollama(history))

    messages.append(
        {
            "role": "user",
            "content": message,
        }
    )

    return messages


# =========================
# OLLAMA
# =========================

def call_ollama(
    messages: list[dict],
    temperature: float,
    max_tokens: int,
) -> str:
    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": float(temperature),
            "num_predict": int(max_tokens),
        },
    }

    response = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=120,
    )
    response.raise_for_status()

    data = response.json()
    return data["message"]["content"].strip()


def ask_ollama(
    message: str,
    history,
    mode: str,
    level: str,
    topic: str,
    memory: dict,
    temperature: float,
    max_tokens: int,
) -> str:
    messages = build_ollama_messages(
        message=message,
        history=history,
        mode=mode,
        level=level,
        topic=topic,
        memory=memory,
    )

    return call_ollama(
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )


def count_user_turns(history) -> int:
    clean_history = sanitize_chat_history(history)
    return sum(1 for item in clean_history if item.get("role") == "user")


def safe_json_from_text(text: str) -> dict:
    """
    Try to parse JSON even if the model adds small extra text.
    """
    text = text.strip()

    try:
        return json.loads(text)
    except Exception:
        pass

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return {}

    try:
        return json.loads(match.group(0))
    except Exception:
        return {}


def analyze_turn_silently(
    user_message: str,
    assistant_message: str,
    history,
    mode: str,
    level: str,
    topic: str,
    memory: dict,
) -> dict:
    """
    Second local Ollama call.
    It updates memory silently and returns JSON only.
    """
    recent_history = normalize_history_for_ollama(history)

    analyzer_context = {
        "existing_memory": {
            "estimated_level": memory.get("profile", {}).get("estimated_level", "A1 beginner"),
            "current_topic": memory.get("current_topic", "daily life in Italy"),
            "last_summary": memory.get("last_summary", ""),
            "recommendations": memory.get("recommendations", [])[-5:],
        },
        "mode": mode,
        "selected_level": level,
        "selected_topic": topic,
        "recent_history": recent_history[-6:],
        "latest_user_message": user_message,
        "latest_tutor_reply": assistant_message,
    }

    messages = [
        {
            "role": "system",
            "content": ANALYZER_RULES,
        },
        {
            "role": "user",
            "content": json.dumps(analyzer_context, ensure_ascii=False),
        },
    ]

    try:
        raw_analysis = call_ollama(
            messages=messages,
            temperature=0.0,
            max_tokens=ANALYZER_MAX_TOKENS,
        )

        return safe_json_from_text(raw_analysis)

    except Exception as error:
        print(f"Analyzer failed: {error}")
        return {}

# =========================
# OUTPUT PARSING
# =========================

def extract_voice_line(text: str) -> str:
    for line in text.splitlines():
        clean = line.strip()
        if clean.lower().startswith("voice_line:"):
            voice_line = clean.split(":", 1)[1].strip()
            voice_line = voice_line.replace("**", "").strip()
            return voice_line

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return ""

    fallback = lines[0]
    fallback = re.sub(r"^\s*\d+\.\s*", "", fallback)
    fallback = fallback.replace("**", "")
    return fallback.strip()


def extract_memory_update(text: str) -> dict:
    for line in text.splitlines():
        clean = line.strip()

        if clean.lower().startswith("memory_update_json:"):
            raw = clean.split(":", 1)[1].strip()

            try:
                return json.loads(raw)
            except Exception:
                return {}

    return {}


def clean_display_text(text: str) -> str:
    """
    Hide machine-readable/internal lines,
    but show the exact sentence that Piper will speak.
    """
    cleaned_lines = []
    spoken_text = get_spoken_italian_text(text)

    for line in text.splitlines():
        clean = line.strip()

        if clean.lower().startswith("voice_line:"):
            continue

        if clean.lower().startswith("memory_update_json:"):
            continue

        cleaned_lines.append(line)

    display_text = "\n".join(cleaned_lines).strip()

    if spoken_text:
        display_text += f"\n\n🔊 **Spoken Italian:** {spoken_text}"

    return display_text


# =========================
# PIPER TTS
# =========================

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
        result = subprocess.run(
            [piper_exe, "--help"],
            text=True,
            capture_output=True,
            check=False,
        )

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


def make_tts_audio(text: str, length_scale: float = 1.25) -> str | None:
    """
    Generate local Italian speech using Piper.

    length_scale controls speed:
    - 0.90 = faster
    - 1.00 = normal
    - 1.25 = clearer / slower
    - 1.40 = slow
    - 1.60 = very slow
    """
    output_dir = Path("outputs") / "audio"
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    audio_path = output_dir / f"italian_tutor_piper_{timestamp}.wav"

    speech_text = get_spoken_italian_text(text)

    if not speech_text:
        return None

    if not PIPER_MODEL_PATH.exists():
        print(f"Piper model not found: {PIPER_MODEL_PATH}")
        return None

    piper_exe = get_piper_exe()

    if piper_exe is None:
        print("Piper command not found. Run: uv add piper-tts")
        return None

    command = [
        piper_exe,
        "--model",
        str(PIPER_MODEL_PATH),
        "--output_file",
        str(audio_path),
    ]

    length_arg = get_piper_length_argument()
    if length_arg is not None:
        command.extend([length_arg, str(float(length_scale))])

    # Add small silence between sentences if supported.
    try:
        help_text = get_piper_help_text()

        if "--sentence_silence" in help_text:
            command.extend(["--sentence_silence", "0.25"])
        elif "--sentence-silence" in help_text:
            command.extend(["--sentence-silence", "0.25"])

    except Exception:
        pass

    try:
        result = subprocess.run(
            command,
            input=speech_text,
            text=True,
            capture_output=True,
            check=True,
        )

        if audio_path.exists():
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


# =========================
# LOCAL WHISPER STT
# =========================

def get_whisper_model():
    """
    Load local faster-whisper model once and reuse it.
    """
    global _whisper_model

    if _whisper_model is not None:
        return _whisper_model

    if not WHISPER_MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Whisper model folder not found: {WHISPER_MODEL_PATH}. "
            "Download/copy the model into models/whisper/base first."
        )

    print("Loading local Whisper model...")
    _whisper_model = WhisperModel(
        str(WHISPER_MODEL_PATH),
        device=WHISPER_DEVICE,
        compute_type=WHISPER_COMPUTE_TYPE,
    )
    print("Local Whisper model loaded.")

    return _whisper_model


def transcribe_audio(audio_path: str) -> str:
    """
    Transcribe microphone audio locally using faster-whisper.
    """
    if not audio_path:
        return ""

    model = get_whisper_model()

    segments, info = model.transcribe(
        audio_path,
        language="it",
        beam_size=3,
        vad_filter=True,
    )

    text_parts = []

    for segment in segments:
        text = segment.text.strip()
        if text:
            text_parts.append(text)

    return " ".join(text_parts).strip()


def transcribe_to_text(audio_path: str) -> str:
    """
    Microphone audio -> textbox text.
    """
    if not audio_path:
        return ""

    try:
        transcript = transcribe_audio(audio_path)
        return transcript

    except Exception as error:
        return f"[Transcription error: {error}]"


# =========================
# LOGGING
# =========================

def save_chat_turn(
    mode: str,
    level: str,
    topic: str,
    user_message: str,
    assistant_message: str,
) -> None:
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)

    log_path = output_dir / "italian_web_conversation_log.md"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    entry = f"""
## Web Conversation - {timestamp}

### Mode
{mode}

### Level
{level}

### Topic
{topic}

### User
{user_message}

### Tutor
{assistant_message}

---
"""

    with log_path.open("a", encoding="utf-8") as file:
        file.write(entry)


# =========================
# CHAT LOGIC
# =========================

def welcome_history() -> list[dict]:
    memory = load_memory()

    return [
        {
            "role": "assistant",
            "content": (
                "Ciao Khaled! Sono il tuo tutor locale di italiano.\n\n"
                f"Last topic: {memory.get('current_topic', 'daily life in Italy')}\n"
                f"Estimated level: {memory.get('profile', {}).get('estimated_level', 'A1 beginner')}\n\n"
                "You can talk about any topic. For example:\n"
                "- Continue from last topic.\n"
                "- I want to practice Italian for work.\n"
                "- Correct this sentence: io andare a Torino domani.\n"
                "- Let's roleplay at the train station."
            ),
        }
    ]


def chat_turn(
    user_message: str,
    history,
    mode: str,
    level: str,
    topic: str,
    temperature: float,
    max_tokens: int,
    voice_enabled: bool,
    piper_length_scale: float,
):
    history = sanitize_chat_history(history)

    if not user_message or not user_message.strip():
        return history, None, "", memory_to_display(load_memory())

    user_message = user_message.strip()

    memory = load_memory()

    topic = infer_topic_from_user_message(
            user_message=user_message,
            fallback_topic=topic,
            memory=memory,
        )

    try:
        raw_assistant_message = ask_ollama(
            message=user_message,
            history=history,
            mode=mode,
            level=level,
            topic=topic,
            memory=memory,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        display_message = clean_display_text(raw_assistant_message)

        updated_history_preview = history + [
            {
                "role": "user",
                "content": user_message,
            },
            {
                "role": "assistant",
                "content": display_message,
            },
        ]

        should_analyze = (
            count_user_turns(updated_history_preview) % ANALYZE_EVERY_N_USER_TURNS == 0
        )

        if should_analyze:
            memory_update = analyze_turn_silently(
                user_message=user_message,
                assistant_message=display_message,
                history=updated_history_preview,
                mode=mode,
                level=level,
                topic=topic,
                memory=memory,
            )

            memory = apply_memory_update(
                memory=memory,
                update=memory_update,
                fallback_topic=topic,
            )

        save_chat_turn(
            mode=mode,
            level=level,
            topic=topic,
            user_message=user_message,
            assistant_message=display_message,
        )

        updated_history = updated_history_preview

        audio_path = None
        if voice_enabled:
            audio_path = make_tts_audio(
                raw_assistant_message,
                length_scale=piper_length_scale,
            )

        return updated_history, audio_path, "", memory_to_display(memory)

    except requests.exceptions.ConnectionError:
        error_message = (
            "I could not connect to Ollama. Make sure Ollama is running and "
            "llama3.2:latest is available."
        )

        updated_history = history + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": error_message},
        ]

        return updated_history, None, "", memory_to_display(load_memory())

    except Exception as error:
        error_message = f"Error while talking to Ollama: {error}"

        updated_history = history + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": error_message},
        ]

        return updated_history, None, "", memory_to_display(load_memory())


def voice_chat_turn(
    audio_path: str,
    history,
    mode: str,
    level: str,
    topic: str,
    temperature: float,
    max_tokens: int,
    voice_enabled: bool,
    piper_length_scale: float,
):
    """
    Microphone audio -> local Whisper transcription -> Ollama reply -> Piper audio.
    """
    history = sanitize_chat_history(history)

    try:
        transcript = transcribe_audio(audio_path)

        if not transcript:
            return history, None, "", memory_to_display(load_memory())

        updated_history, tutor_audio, _, memory_markdown = chat_turn(
            user_message=transcript,
            history=history,
            mode=mode,
            level=level,
            topic=topic,
            temperature=temperature,
            max_tokens=max_tokens,
            voice_enabled=voice_enabled,
            piper_length_scale=piper_length_scale,
        )

        # Keep transcript visible in the input box so you see what Whisper heard.
        return updated_history, tutor_audio, transcript, memory_markdown

    except Exception as error:
        error_message = f"Voice input error: {error}"

        updated_history = history + [
            {"role": "assistant", "content": error_message}
        ]

        return updated_history, None, "", memory_to_display(load_memory())


def reset_chat():
    return welcome_history(), None, "", memory_to_display(load_memory())


# =========================
# GRADIO UI
# =========================

with gr.Blocks(title="Local Intelligent Italian Tutor") as demo:
    gr.Markdown(
        """
# Local Intelligent Italian Tutor

Fully local Italian tutor powered by:

- Ollama for conversation
- Piper for Italian speech
- faster-whisper for microphone transcription
- local JSON memory for topics, level, weak points, vocabulary, and recommendations

Everything runs locally on your laptop.
"""
    )

    with gr.Row():
        mode = gr.Dropdown(
            choices=["normal", "correction", "roleplay", "recommendation"],
            value="normal",
            label="Mode",
        )

        level = gr.Dropdown(
            choices=[
                "auto",
                "A1 beginner",
                "A2 elementary",
                "B1 intermediate",
                "B2 upper-intermediate",
            ],
            value="auto",
            label="Level",
        )

    topic = gr.Textbox(
        label="Topic",
        value="",
        placeholder=(
            "Leave empty to continue from memory, or type: work, university, "
            "train station, doctor, job interview, battery research..."
        ),
    )

    with gr.Row():
        temperature = gr.Slider(
            minimum=0.0,
            maximum=1.0,
            value=0.25,
            step=0.05,
            label="Temperature",
        )

        max_tokens = gr.Slider(
            minimum=100,
            maximum=500,
            value=DEFAULT_TUTOR_MAX_TOKENS,
            step=20,
            label="Max response tokens",
        )

    with gr.Row():
        voice_enabled = gr.Checkbox(
            value=True,
            label="Speak Italian voice line",
        )

        piper_length_scale = gr.Slider(
            minimum=0.85,
            maximum=1.60,
            value=1.25,
            step=0.05,
            label="Piper speech slowness",
        )

    with gr.Row():
        with gr.Column(scale=3):
            chatbot = gr.Chatbot(
                value=welcome_history(),
                label="Conversation",
                height=560,
            )

            audio_output = gr.Audio(
                label="Tutor voice",
                type="filepath",
                autoplay=True,
            )

            user_input = gr.Textbox(
                label="Your message",
                placeholder="Example: Continue from last topic, or: Oggi io andare a Torino.",
                lines=2,
            )

            microphone_input = gr.Audio(
                label="Record your Italian voice",
                sources=["microphone"],
                type="filepath",
            )

            with gr.Row():
                send_button = gr.Button("Send Text", variant="primary")
                transcribe_button = gr.Button("Transcribe Only")
                voice_send_button = gr.Button("Transcribe + Send")
                clear_button = gr.Button("Clear Chat")

        with gr.Column(scale=1):
            memory_box = gr.Markdown(
                value=memory_to_display(load_memory()),
                label="Memory",
            )

            reset_memory_button = gr.Button("Reset Memory")

    gr.Examples(
        examples=[
            "Continue from the last topic.",
            "I want to practice Italian for university.",
            "Correct this sentence: io andare a Torino domani.",
            "Let's roleplay at the train station.",
            "Can you estimate my Italian level and recommend what to study next?",
            "Voglio parlare del mio lavoro con batterie e machine learning.",
        ],
        inputs=user_input,
    )

    send_button.click(
        fn=chat_turn,
        inputs=[
            user_input,
            chatbot,
            mode,
            level,
            topic,
            temperature,
            max_tokens,
            voice_enabled,
            piper_length_scale,
        ],
        outputs=[chatbot, audio_output, user_input, memory_box],
    )

    user_input.submit(
        fn=chat_turn,
        inputs=[
            user_input,
            chatbot,
            mode,
            level,
            topic,
            temperature,
            max_tokens,
            voice_enabled,
            piper_length_scale,
        ],
        outputs=[chatbot, audio_output, user_input, memory_box],
    )

    transcribe_button.click(
        fn=transcribe_to_text,
        inputs=[microphone_input],
        outputs=[user_input],
    )

    voice_send_button.click(
        fn=voice_chat_turn,
        inputs=[
            microphone_input,
            chatbot,
            mode,
            level,
            topic,
            temperature,
            max_tokens,
            voice_enabled,
            piper_length_scale,
        ],
        outputs=[chatbot, audio_output, user_input, memory_box],
    )

    clear_button.click(
        fn=reset_chat,
        inputs=[],
        outputs=[chatbot, audio_output, user_input, memory_box],
    )

    reset_memory_button.click(
        fn=reset_memory_file,
        inputs=[],
        outputs=[memory_box],
    )


if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
    )