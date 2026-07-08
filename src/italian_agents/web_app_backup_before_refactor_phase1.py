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


# ============================================================
# LOCAL CONFIG
# ============================================================

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "llama3.2:latest"

OUTPUT_DIR = Path("outputs")
MEMORY_PATH = OUTPUT_DIR / "italian_memory.json"
SETTINGS_PATH = OUTPUT_DIR / "italian_settings.json"
SESSION_LOG_PATH = OUTPUT_DIR / "italian_web_conversation_log.md"

PIPER_MODEL_PATH = (
    Path("models")
    / "piper"
    / "it_IT-paola-medium"
    / "it_IT-paola-medium.onnx"
)

WHISPER_MODEL_PATH = Path("models") / "whisper" / "base"
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"

MAX_RECENT_MESSAGES = 6
ANALYZER_MAX_TOKENS = 140
DEFAULT_TUTOR_MAX_TOKENS = 190

_whisper_model = None
_http = requests.Session()

_piper_exe_cache = None
_piper_length_arg_cache = None
_piper_help_text_cache = None


# ============================================================
# VOICE SAFETY
# ============================================================

VOICE_LIMITS = {
    "short": {"max_chars": 80, "max_sentences": 1},
    "medium": {"max_chars": 135, "max_sentences": 2},
    "long": {"max_chars": 190, "max_sentences": 2},
}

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
    "research": "ricerca",
    "dataset": "insieme di dati",
    "datasets": "insiemi di dati",
    "cloud": "nuvola informatica",
    "edge": "dispositivo locale",
    "deep learning": "apprendimento profondo",
    "neural network": "rete neurale",
    "neural networks": "reti neurali",
}

UNSAFE_VOICE_WORDS = [
    "machine learning",
    "digital twin",
    "dataset",
    "cloud",
    "edge",
    "state of charge",
    "state of health",
    "battery management system",
    "bms",
    "research",
    "the ",
    " with ",
    " and ",
    " for ",
]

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


# ============================================================
# PROMPTS
# ============================================================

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
- Use simple English explanations only when useful.
- Use Italian naturally, but do not overwhelm the learner.
- Correct only the most important mistake unless asked for full correction.
- Ask one natural follow-up question when conversation should continue.
- Avoid pork examples.
- Prefer useful Italian for real life in Italy.
- If the user asks to continue from the previous topic, use memory.
- Do not output memory JSON.
- Do not mention internal memory unless the user asks.

Important correction style:
- If the user writes mixed English and Italian, gently rewrite it in natural Italian.
- If the user wants normal conversation, do not turn every answer into a grammar lesson.
- For technical topics, explain in simple Italian and English when useful.
- When the user asks about improving Italian, give a practical plan and ask one speaking question.

Voice rule:
At the end of every response, include exactly one line:
VOICE_TEXT: <one or two short natural Italian sentences only>

The VOICE_TEXT must:
- be only Italian
- be simple and clean
- contain no English
- contain no markdown
- contain no numbering
- contain no technical English words
- avoid long complex sentences
- avoid quotes, brackets, slash symbols, code symbols

Examples:
- use "apprendimento automatico", not "machine learning"
- use "gemello digitale", not "digital twin"
- use "batterie", not "battery"
- use "ricerca", not "research"

Good VOICE_TEXT examples:
VOICE_TEXT: Parliamo del tuo progetto sulle batterie.
VOICE_TEXT: Spiegami il tuo lavoro con parole semplici.
VOICE_TEXT: Oggi facciamo pratica con frasi brevi e naturali.
"""

ANALYZER_RULES = """
You are a silent Italian-learning analyzer.

You do not talk to the learner.
You only analyze the latest conversation turn and return compact JSON.

Your job:
- Estimate the learner's Italian level.
- Identify weak grammar/vocabulary points.
- Identify new useful vocabulary.
- Update the current communicative topic.
- The current_topic must describe what the learner is talking about, not the grammar mistake.
- Grammar items such as presente continuo, articoli, preposizioni, passato prossimo, and verbi must go into weak_points, not current_topic.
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
  "summary": "one short summary"
}
"""

REPORT_RULES = """
You are a professional Italian tutor.
Create a concise session report from the local memory and recent chat.

Return a useful report with:
1. What was practiced
2. Main mistakes
3. New vocabulary
4. Recommended next practice
5. Three useful Italian sentences
Keep it practical and not too long.
"""


# ============================================================
# SETTINGS
# ============================================================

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
    OUTPUT_DIR.mkdir(exist_ok=True)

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
    OUTPUT_DIR.mkdir(exist_ok=True)

    with SETTINGS_PATH.open("w", encoding="utf-8") as file:
        json.dump(settings, file, ensure_ascii=False, indent=2)


def save_ui_settings(
    mode,
    level,
    topic,
    temperature,
    max_tokens,
    memory_interval,
    voice_enabled,
    voice_length,
    piper_length_scale,
    fast_mode,
):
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

    return (
        "✅ Settings saved locally.\n\n"
        f"- Mode: {mode}\n"
        f"- Level: {level}\n"
        f"- Topic: {topic or 'continue from memory'}\n"
        f"- Temperature: {temperature}\n"
        f"- Max tokens: {max_tokens}\n"
        f"- Memory interval: {memory_interval}\n"
        f"- Voice length: {voice_length}\n"
        f"- Piper slowness: {piper_length_scale}\n"
        f"- Fast mode: {fast_mode}"
    )


APP_SETTINGS = load_settings()


# ============================================================
# MEMORY
# ============================================================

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
    OUTPUT_DIR.mkdir(exist_ok=True)

    if not MEMORY_PATH.exists():
        memory = default_memory()
        save_memory(memory)
        return memory

    try:
        with MEMORY_PATH.open("r", encoding="utf-8") as file:
            loaded_memory = json.load(file)

        memory = default_memory()
        memory.update(loaded_memory)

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
    OUTPUT_DIR.mkdir(exist_ok=True)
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
    )[:5]

    weak_text = ", ".join([item[0] for item in weak_sorted]) if weak_sorted else "none yet"

    vocab = memory.get("vocabulary", {})
    vocab_items = list(vocab.keys())[-6:]
    vocab_text = ", ".join(vocab_items) if vocab_items else "none yet"

    recommendations = memory.get("recommendations", [])[-3:]
    recommendation_text = " | ".join(recommendations) if recommendations else "none yet"

    return f"""
Learner memory:
- Name: {memory.get('profile', {}).get('name', 'Khaled')}
- Estimated level: {memory.get('profile', {}).get('estimated_level', 'A1 beginner')}
- Current topic: {memory.get('current_topic', 'daily life in Italy')}
- Short conversation summary: {memory.get('last_summary', '')}
- Main weak points: {weak_text}
- Recent vocabulary: {vocab_text}
- Recent recommendations: {recommendation_text}

Use this memory silently.
Do not repeat the full memory.
"""


def memory_to_display(memory: dict) -> str:
    weak_points = memory.get("weak_points", {})
    weak_sorted = sorted(
        weak_points.items(),
        key=lambda item: item[1].get("count", 0),
        reverse=True,
    )[:5]

    vocab = memory.get("vocabulary", {})
    vocab_items = list(vocab.keys())[-8:]

    recommendations = memory.get("recommendations", [])[-5:]

    lines = []
    lines.append("## 🧠 Memory")
    lines.append("")
    lines.append(f"**Level:** {memory.get('profile', {}).get('estimated_level', 'A1 beginner')}")
    lines.append("")
    lines.append(f"**Topic:** {memory.get('current_topic', 'daily life in Italy')}")
    lines.append("")
    lines.append(f"**Summary:** {memory.get('last_summary', '') or 'No summary yet.'}")
    lines.append("")

    lines.append("### Weak points")
    if weak_sorted:
        for name, data in weak_sorted:
            lines.append(f"- {name} · {data.get('count', 0)}")
    else:
        lines.append("- No weak points yet.")

    lines.append("")
    lines.append("### Vocabulary")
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


def memory_summary_cards(memory: dict) -> tuple[str, str, str, str]:
    level = memory.get("profile", {}).get("estimated_level", "A1 beginner")
    topic = memory.get("current_topic", "daily life in Italy")
    weak_count = len(memory.get("weak_points", {}))
    vocab_count = len(memory.get("vocabulary", {}))

    return (
        f"<div class='metric-title'>Level</div><div class='metric-value'>{level}</div>",
        f"<div class='metric-title'>Topic</div><div class='metric-value'>{topic}</div>",
        f"<div class='metric-title'>Weak points</div><div class='metric-value'>{weak_count}</div>",
        f"<div class='metric-title'>Vocabulary</div><div class='metric-value'>{vocab_count}</div>",
    )


def looks_like_grammar_topic(topic: str) -> bool:
    topic = topic.lower().strip()
    return any(keyword in topic for keyword in GRAMMAR_TOPIC_KEYWORDS)


def infer_topic_from_user_message(user_message: str, fallback_topic: str, memory: dict) -> str:
    text = user_message.lower()

    if (
        "batter" in text
        or "machine learning" in text
        or "apprendimento automatico" in text
        or "digital twin" in text
        or "gemello digitale" in text
    ):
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
                memory["weak_points"][point] = {"count": 0, "last_seen": ""}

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


# ============================================================
# HISTORY
# ============================================================

def content_to_plain_text(content) -> str:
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

        clean_history.append({"role": role, "content": content})

    return clean_history


def normalize_history_for_ollama(history) -> list[dict]:
    clean_history = sanitize_chat_history(history)
    return clean_history[-MAX_RECENT_MESSAGES:]


def count_user_turns(history) -> int:
    clean_history = sanitize_chat_history(history)
    return sum(1 for item in clean_history if item.get("role") == "user")


# ============================================================
# OLLAMA
# ============================================================

def get_system_prompt(
    mode: str,
    level: str,
    topic: str,
    memory: dict,
    voice_length: str,
) -> str:
    mode_instruction = f"""
Current mode: {mode}
Selected level: {level}
Selected topic: {topic}
Selected voice length: {voice_length}

Mode behavior:
- normal: speak naturally, correct gently, continue conversation.
- correction: focus on correcting the user's sentence.
- roleplay: create a realistic situation based on the topic.
- recommendation: analyze level, weak points, and suggest what to study next.
- daily_coach: act like a daily Italian coach. Give a short warm-up, one weak-point exercise, one useful phrase, and one speaking question.
- weak_point: practice one weak point from memory with examples and one exercise.

Voice behavior:
- short: VOICE_TEXT should be one short Italian sentence.
- medium: VOICE_TEXT should be one or two short Italian sentences.
- long: VOICE_TEXT should still be simple and clean, maximum two short Italian sentences.

If level is "auto", adapt from memory and the latest message.
If topic is empty, continue from memory.
"""

    return BASE_RULES + "\n\n" + memory_to_prompt(memory) + "\n\n" + mode_instruction


def build_ollama_messages(
    message: str,
    history,
    mode: str,
    level: str,
    topic: str,
    memory: dict,
    voice_length: str,
) -> list[dict]:
    messages = [
        {
            "role": "system",
            "content": get_system_prompt(mode, level, topic, memory, voice_length),
        }
    ]

    messages.extend(normalize_history_for_ollama(history))
    messages.append({"role": "user", "content": message})

    return messages


def call_ollama(messages: list[dict], temperature: float, max_tokens: int) -> str:
    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": float(temperature),
            "num_predict": int(max_tokens),
        },
    }

    response = _http.post(OLLAMA_URL, json=payload, timeout=120)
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
    voice_length: str,
) -> str:
    messages = build_ollama_messages(
        message=message,
        history=history,
        mode=mode,
        level=level,
        topic=topic,
        memory=memory,
        voice_length=voice_length,
    )

    return call_ollama(messages=messages, temperature=temperature, max_tokens=max_tokens)


def safe_json_from_text(text: str) -> dict:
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
        "recent_history": recent_history[-5:],
        "latest_user_message": user_message,
        "latest_tutor_reply": assistant_message,
    }

    messages = [
        {"role": "system", "content": ANALYZER_RULES},
        {"role": "user", "content": json.dumps(analyzer_context, ensure_ascii=False)},
    ]

    try:
        raw_analysis = call_ollama(messages=messages, temperature=0.0, max_tokens=ANALYZER_MAX_TOKENS)
        return safe_json_from_text(raw_analysis)
    except Exception as error:
        print(f"Analyzer failed: {error}")
        return {}


# ============================================================
# VOICE TEXT
# ============================================================

def extract_voice_text(text: str) -> str:
    for line in text.splitlines():
        clean = line.strip()

        if clean.lower().startswith("voice_text:"):
            return clean.split(":", 1)[1].strip()

        if clean.lower().startswith("voice_line:"):
            return clean.split(":", 1)[1].strip()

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

    text = text.replace("**", "")
    text = text.replace("VOICE_TEXT:", "")
    text = text.replace("VOICE_LINE:", "")
    text = text.replace('"', "")
    text = text.replace("[", "")
    text = text.replace("]", "")
    text = text.replace("{", "")
    text = text.replace("}", "")

    text = re.sub(r"[<>|\\/`_*#=~]", " ", text)

    text = re.sub(
        r"[^A-Za-zÀ-ÖØ-öø-ÿ0-9 ,.;:!?'\-]",
        " ",
        text,
    )

    text = re.sub(r"\s+", " ", text).strip()

    if has_unsafe_voice_tokens(text):
        text = fallback_voice_sentence(topic)

    limits = VOICE_LIMITS.get(voice_length, VOICE_LIMITS["medium"])
    max_sentences = limits["max_sentences"]
    max_chars = limits["max_chars"]

    sentences = split_sentences(text)
    if sentences:
        text = " ".join(sentences[:max_sentences]).strip()

    if len(text) > max_chars:
        text = text[:max_chars].rsplit(" ", 1)[0].strip()
        if text and text[-1] not in ".!?":
            text += "."

    if not text:
        text = fallback_voice_sentence(topic)

    return text


def get_spoken_italian_text(raw_response: str, voice_length: str, topic: str) -> str:
    raw_voice_text = extract_voice_text(raw_response)
    return sanitize_voice_text_for_piper(raw_voice_text, voice_length, topic)


def clean_display_text(text: str, voice_length: str, topic: str) -> str:
    cleaned_lines = []
    spoken_text = get_spoken_italian_text(text, voice_length, topic)

    for line in text.splitlines():
        clean = line.strip()

        if clean.lower().startswith("voice_text:"):
            continue
        if clean.lower().startswith("voice_line:"):
            continue
        if clean.lower().startswith("memory_update_json:"):
            continue

        cleaned_lines.append(line)

    display_text = "\n".join(cleaned_lines).strip()

    if spoken_text:
        display_text += f"\n\n**Spoken Italian:** {spoken_text}"

    return display_text


# ============================================================
# PIPER TTS
# ============================================================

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


def normalize_wav_if_possible(audio_path: Path) -> None:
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


def make_tts_audio(
    text: str,
    length_scale: float = 1.35,
    voice_length: str = "medium",
    topic: str = "daily life in Italy",
) -> str | None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    output_dir = OUTPUT_DIR / "audio"
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    audio_path = output_dir / f"italian_tutor_piper_{timestamp}.wav"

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

    help_text = get_piper_help_text()

    if "--sentence_silence" in help_text:
        command.extend(["--sentence_silence", "0.35"])
    elif "--sentence-silence" in help_text:
        command.extend(["--sentence-silence", "0.35"])

    try:
        result = subprocess.run(
            command,
            input=speech_text,
            text=True,
            capture_output=True,
            check=True,
        )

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


# ============================================================
# WHISPER STT
# ============================================================

def get_whisper_model():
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
    if not audio_path:
        return ""

    try:
        return transcribe_audio(audio_path)

    except Exception as error:
        return f"[Transcription error: {error}]"


# ============================================================
# LOGGING / REPORT
# ============================================================

def save_chat_turn(mode: str, level: str, topic: str, user_message: str, assistant_message: str) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)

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

    with SESSION_LOG_PATH.open("a", encoding="utf-8") as file:
        file.write(entry)


def create_session_report(history) -> str:
    memory = load_memory()
    clean_history = sanitize_chat_history(history)

    context = {
        "memory": memory,
        "recent_history": clean_history[-12:],
    }

    messages = [
        {"role": "system", "content": REPORT_RULES},
        {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
    ]

    try:
        report = call_ollama(messages=messages, temperature=0.1, max_tokens=380)
    except Exception as error:
        report = f"Could not create report: {error}"

    report_path = OUTPUT_DIR / f"italian_session_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"

    with report_path.open("w", encoding="utf-8") as file:
        file.write(report)

    return report + f"\n\nSaved to: `{report_path}`"


# ============================================================
# CHAT LOGIC
# ============================================================

def welcome_history() -> list[dict]:
    memory = load_memory()

    return [
        {
            "role": "assistant",
            "content": (
                "Ciao Khaled! Sono il tuo tutor locale di italiano.\n\n"
                f"Last topic: {memory.get('current_topic', 'daily life in Italy')}\n"
                f"Estimated level: {memory.get('profile', {}).get('estimated_level', 'A1 beginner')}\n\n"
                "Start with text, voice, Daily Coach, or weak-point practice."
            ),
        }
    ]


def output_state(memory: dict, status: str):
    level_card, topic_card, weak_card, vocab_card = memory_summary_cards(memory)
    return memory_to_display(memory), level_card, topic_card, weak_card, vocab_card, status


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
    voice_length: str,
    memory_interval: int,
    fast_mode: bool,
):
    history = sanitize_chat_history(history)

    if not user_message or not user_message.strip():
        memory = load_memory()
        memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(memory, "Ready.")
        return history, None, "", memory_md, level_card, topic_card, weak_card, vocab_card, status

    user_message = user_message.strip()
    memory = load_memory()

    if not topic or not topic.strip():
        topic = memory.get("current_topic", "daily life in Italy")
    else:
        topic = topic.strip()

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
            voice_length=voice_length,
        )

        display_message = clean_display_text(raw_assistant_message, voice_length, topic)

        updated_history = history + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": display_message},
        ]

        memory_interval = int(memory_interval)

        should_analyze = False

        if mode in {"recommendation", "daily_coach", "weak_point"}:
            should_analyze = True
        elif not fast_mode and memory_interval > 0:
            should_analyze = count_user_turns(updated_history) % memory_interval == 0
        elif fast_mode:
            should_analyze = False

        if should_analyze:
            memory_update = analyze_turn_silently(
                user_message=user_message,
                assistant_message=display_message,
                history=updated_history,
                mode=mode,
                level=level,
                topic=topic,
                memory=memory,
            )

            memory = apply_memory_update(memory=memory, update=memory_update, fallback_topic=topic)
        else:
            memory = apply_memory_update(
                memory=memory,
                update={"current_topic": topic},
                fallback_topic=topic,
            )

        save_chat_turn(
            mode=mode,
            level=level,
            topic=topic,
            user_message=user_message,
            assistant_message=display_message,
        )

        audio_path = None
        if voice_enabled:
            audio_path = make_tts_audio(
                raw_assistant_message,
                length_scale=piper_length_scale,
                voice_length=voice_length,
                topic=topic,
            )

        memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(
            memory,
            f"Topic: {topic} · Fast mode: {fast_mode}",
        )

        return updated_history, audio_path, "", memory_md, level_card, topic_card, weak_card, vocab_card, status

    except requests.exceptions.ConnectionError:
        error_message = (
            "I could not connect to Ollama. Make sure Ollama is running and "
            "llama3.2:latest is available."
        )

        updated_history = history + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": error_message},
        ]

        memory = load_memory()
        memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(
            memory,
            "Ollama connection error.",
        )

        return updated_history, None, "", memory_md, level_card, topic_card, weak_card, vocab_card, status

    except Exception as error:
        error_message = f"Error while talking to Ollama: {error}"

        updated_history = history + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": error_message},
        ]

        memory = load_memory()
        memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(
            memory,
            "Runtime error.",
        )

        return updated_history, None, "", memory_md, level_card, topic_card, weak_card, vocab_card, status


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
    voice_length: str,
    memory_interval: int,
    fast_mode: bool,
):
    history = sanitize_chat_history(history)

    try:
        transcript = transcribe_audio(audio_path)

        if not transcript:
            memory = load_memory()
            memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(
                memory,
                "No transcript detected.",
            )
            return history, None, "", memory_md, level_card, topic_card, weak_card, vocab_card, status

        result = chat_turn(
            user_message=transcript,
            history=history,
            mode=mode,
            level=level,
            topic=topic,
            temperature=temperature,
            max_tokens=max_tokens,
            voice_enabled=voice_enabled,
            piper_length_scale=piper_length_scale,
            voice_length=voice_length,
            memory_interval=memory_interval,
            fast_mode=fast_mode,
        )

        updated_history, tutor_audio, _, memory_markdown, level_card, topic_card, weak_card, vocab_card, _ = result

        return (
            updated_history,
            tutor_audio,
            transcript,
            memory_markdown,
            level_card,
            topic_card,
            weak_card,
            vocab_card,
            f"Transcript: {transcript}",
        )

    except Exception as error:
        error_message = f"Voice input error: {error}"
        updated_history = history + [{"role": "assistant", "content": error_message}]

        memory = load_memory()
        memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(
            memory,
            "Voice input error.",
        )

        return updated_history, None, "", memory_md, level_card, topic_card, weak_card, vocab_card, status


def start_daily_coach(
    history,
    level: str,
    topic: str,
    temperature: float,
    max_tokens: int,
    voice_enabled: bool,
    piper_length_scale: float,
    voice_length: str,
    memory_interval: int,
    fast_mode: bool,
):
    daily_prompt = (
        "Start today's Daily Coach session based on my memory. "
        "Give me a short warm-up, one weak-point exercise, one useful phrase, "
        "and one speaking question at the end."
    )

    return chat_turn(
        user_message=daily_prompt,
        history=history,
        mode="daily_coach",
        level=level,
        topic=topic,
        temperature=temperature,
        max_tokens=max_tokens,
        voice_enabled=voice_enabled,
        piper_length_scale=piper_length_scale,
        voice_length=voice_length,
        memory_interval=1,
        fast_mode=False,
    )


def practice_weak_point(
    history,
    level: str,
    topic: str,
    temperature: float,
    max_tokens: int,
    voice_enabled: bool,
    piper_length_scale: float,
    voice_length: str,
    memory_interval: int,
    fast_mode: bool,
):
    memory = load_memory()
    weak_points = memory.get("weak_points", {})

    if weak_points:
        weakest = sorted(
            weak_points.items(),
            key=lambda item: item[1].get("count", 0),
            reverse=True,
        )[0][0]
    else:
        weakest = "basic Italian sentence structure"

    prompt = (
        f"Practice this weak point with me: {weakest}. "
        "Give one short explanation, one example, and one exercise question."
    )

    return chat_turn(
        user_message=prompt,
        history=history,
        mode="weak_point",
        level=level,
        topic=topic,
        temperature=temperature,
        max_tokens=max_tokens,
        voice_enabled=voice_enabled,
        piper_length_scale=piper_length_scale,
        voice_length=voice_length,
        memory_interval=1,
        fast_mode=False,
    )


def reset_chat():
    memory = load_memory()
    memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(memory, "Chat cleared.")
    return welcome_history(), None, "", memory_md, level_card, topic_card, weak_card, vocab_card, status


def reset_memory_and_cards():
    memory = default_memory()
    save_memory(memory)
    memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(memory, "Memory reset.")
    return memory_md, level_card, topic_card, weak_card, vocab_card, status


# ============================================================
# GUI
# ============================================================

CUSTOM_CSS = """
:root {
  --bg0: #0b1020;
  --bg1: #111827;
  --bg2: #182235;
  --panel: rgba(255,255,255,0.075);
  --panel2: rgba(255,255,255,0.105);
  --line: rgba(255,255,255,0.12);
  --text: #f8fafc;
  --muted: #a8b3c7;
  --accent: #38bdf8;
  --accent2: #22c55e;
  --warning: #f59e0b;
  --danger: #ef4444;
  --shadow: 0 18px 60px rgba(0,0,0,0.35);
}

.gradio-container {
  max-width: 1600px !important;
  margin: auto !important;
  background:
    radial-gradient(circle at top left, rgba(56,189,248,0.22), transparent 32%),
    radial-gradient(circle at top right, rgba(34,197,94,0.12), transparent 30%),
    linear-gradient(135deg, var(--bg0), var(--bg1)) !important;
  color: var(--text) !important;
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif !important;
}

#hero {
  border: 1px solid var(--line);
  border-radius: 28px;
  padding: 26px 30px;
  margin: 12px 0 18px 0;
  background: linear-gradient(135deg, rgba(255,255,255,0.12), rgba(255,255,255,0.04));
  box-shadow: var(--shadow);
  backdrop-filter: blur(18px);
}

#hero h1 {
  margin: 0;
  font-size: 2.2rem;
  letter-spacing: -0.04em;
  color: #ffffff;
}

#hero p {
  margin: 8px 0 0 0;
  color: var(--muted);
  font-size: 1rem;
}

#hero .pill {
  display: inline-block;
  margin-top: 14px;
  margin-right: 8px;
  padding: 7px 11px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: rgba(255,255,255,0.07);
  color: #dbeafe;
  font-size: 0.85rem;
}

.glass {
  background: var(--panel) !important;
  border: 1px solid var(--line) !important;
  border-radius: 26px !important;
  padding: 16px !important;
  box-shadow: var(--shadow) !important;
  backdrop-filter: blur(16px);
}

.mini-card {
  background: var(--panel2) !important;
  border: 1px solid var(--line) !important;
  border-radius: 20px !important;
  padding: 13px !important;
}

.metric-title {
  font-size: 0.78rem;
  color: var(--muted);
  margin-bottom: 5px;
}

.metric-value {
  color: white;
  font-weight: 800;
  font-size: 1.02rem;
  line-height: 1.25;
}

#status-strip {
  border: 1px solid var(--line);
  border-radius: 18px;
  padding: 12px 14px;
  background: rgba(255,255,255,0.07);
  color: #dbeafe;
}

#memory-box, #report-box {
  max-height: 430px;
  overflow-y: auto;
  padding: 8px;
}

button {
  border-radius: 16px !important;
  font-weight: 750 !important;
  border: 1px solid rgba(255,255,255,0.12) !important;
}

textarea, input, select {
  border-radius: 16px !important;
}

label, .label-wrap span {
  color: #dbeafe !important;
  font-weight: 700 !important;
}

.gradio-dropdown, .gradio-textbox, .gradio-slider, .gradio-checkbox {
  border-radius: 16px !important;
}

.tabs button {
  border-radius: 14px !important;
}

footer {
  display: none !important;
}
"""


memory_initial = load_memory()
level_card_initial, topic_card_initial, weak_card_initial, vocab_card_initial = memory_summary_cards(memory_initial)


with gr.Blocks(
    title="Local Intelligent Italian Tutor",
    css=CUSTOM_CSS,
    theme=gr.themes.Monochrome(
        primary_hue="sky",
        secondary_hue="slate",
        neutral_hue="slate",
        font=["Inter", "ui-sans-serif", "system-ui"],
    ),
) as demo:
    gr.HTML(
        """
<div id="hero">
  <h1>Local Intelligent Italian Tutor</h1>
  <p>A private local Italian coach with memory, Daily Coach, voice input, Piper speech, and long-conversation support.</p>
  <span class="pill">Ollama local</span>
  <span class="pill">Piper voice</span>
  <span class="pill">Whisper STT</span>
  <span class="pill">Local memory</span>
</div>
"""
    )

    with gr.Row():
        with gr.Column(scale=1):
            with gr.Row():
                level_card = gr.HTML(level_card_initial, elem_classes=["mini-card"])
                topic_card = gr.HTML(topic_card_initial, elem_classes=["mini-card"])
                weak_card = gr.HTML(weak_card_initial, elem_classes=["mini-card"])
                vocab_card = gr.HTML(vocab_card_initial, elem_classes=["mini-card"])

    status_box = gr.Markdown("Ready.", elem_id="status-strip")

    with gr.Row():
        with gr.Column(scale=7, elem_classes=["glass"]):
            chatbot = gr.Chatbot(
                value=welcome_history(),
                label="Conversation",
                height=520,
            )

            audio_output = gr.Audio(
                label="Tutor voice",
                type="filepath",
                autoplay=True,
            )

            user_input = gr.Textbox(
                label="Message",
                placeholder="Type in Italian, English, or mixed language. Example: Voglio parlare del mio lavoro con batterie.",
                lines=2,
            )

            with gr.Row():
                send_button = gr.Button("Send", variant="primary")
                daily_button = gr.Button("Daily Coach")
                weak_button = gr.Button("Weak Point")
                clear_button = gr.Button("Clear")

        with gr.Column(scale=3, elem_classes=["glass"]):
            with gr.Tabs():
                with gr.Tab("Coach"):
                    mode = gr.Dropdown(
                        choices=["normal", "correction", "roleplay", "recommendation"],
                        value=APP_SETTINGS["mode"],
                        label="Mode",
                    )

                    level = gr.Dropdown(
                        choices=[
                            "auto",
                            "A1 beginner",
                            "A2 beginner",
                            "A2 elementary",
                            "B1 intermediate",
                            "B2 upper-intermediate",
                        ],
                        value=APP_SETTINGS["level"],
                        label="Level",
                    )

                    topic = gr.Textbox(
                        label="Topic",
                        value=APP_SETTINGS["topic"],
                        placeholder="Leave empty to continue from memory.",
                    )

                    temperature = gr.Slider(
                        minimum=0.0,
                        maximum=1.0,
                        value=APP_SETTINGS["temperature"],
                        step=0.05,
                        label="Creativity",
                    )

                    max_tokens = gr.Slider(
                        minimum=100,
                        maximum=500,
                        value=APP_SETTINGS["max_tokens"],
                        step=20,
                        label="Answer length",
                    )

                    memory_interval = gr.Slider(
                        minimum=1,
                        maximum=6,
                        value=APP_SETTINGS["memory_interval"],
                        step=1,
                        label="Memory update interval",
                    )

                    fast_mode = gr.Checkbox(
                        value=APP_SETTINGS["fast_mode"],
                        label="Fast mode",
                    )

                with gr.Tab("Voice"):
                    voice_enabled = gr.Checkbox(
                        value=APP_SETTINGS["voice_enabled"],
                        label="Speak reply",
                    )

                    voice_length = gr.Dropdown(
                        choices=["short", "medium", "long"],
                        value=APP_SETTINGS["voice_length"],
                        label="Speech length",
                    )

                    piper_length_scale = gr.Slider(
                        minimum=0.95,
                        maximum=1.60,
                        value=APP_SETTINGS["piper_length_scale"],
                        step=0.05,
                        label="Speech slowness",
                    )

                    microphone_input = gr.Audio(
                        label="Record voice",
                        sources=["microphone"],
                        type="filepath",
                    )

                    with gr.Row():
                        transcribe_button = gr.Button("Transcribe")
                        voice_send_button = gr.Button("Send Voice", variant="primary")

                with gr.Tab("Memory"):
                    memory_box = gr.Markdown(
                        value=memory_to_display(load_memory()),
                        elem_id="memory-box",
                    )

                    reset_memory_button = gr.Button("Reset Memory")

                with gr.Tab("Report"):
                    report_button = gr.Button("Create Report", variant="primary")
                    report_box = gr.Markdown("No report yet.", elem_id="report-box")

                with gr.Tab("Settings"):
                    save_settings_button = gr.Button("Save Settings", variant="primary")
                    settings_status = gr.Markdown("")

    gr.Examples(
        examples=[
            "Continue from the last topic.",
            "Voglio parlare del mio lavoro con batterie e apprendimento automatico.",
            "Come posso spiegare il gemello digitale in italiano?",
            "Correct this sentence: io andare a Torino domani.",
            "Let's roleplay at the train station.",
            "Can you estimate my Italian level and recommend what to study next?",
        ],
        inputs=user_input,
    )

    common_inputs = [
        user_input,
        chatbot,
        mode,
        level,
        topic,
        temperature,
        max_tokens,
        voice_enabled,
        piper_length_scale,
        voice_length,
        memory_interval,
        fast_mode,
    ]

    common_outputs = [
        chatbot,
        audio_output,
        user_input,
        memory_box,
        level_card,
        topic_card,
        weak_card,
        vocab_card,
        status_box,
    ]

    send_button.click(
        fn=chat_turn,
        inputs=common_inputs,
        outputs=common_outputs,
    )

    user_input.submit(
        fn=chat_turn,
        inputs=common_inputs,
        outputs=common_outputs,
    )

    daily_button.click(
        fn=start_daily_coach,
        inputs=[
            chatbot,
            level,
            topic,
            temperature,
            max_tokens,
            voice_enabled,
            piper_length_scale,
            voice_length,
            memory_interval,
            fast_mode,
        ],
        outputs=common_outputs,
    )

    weak_button.click(
        fn=practice_weak_point,
        inputs=[
            chatbot,
            level,
            topic,
            temperature,
            max_tokens,
            voice_enabled,
            piper_length_scale,
            voice_length,
            memory_interval,
            fast_mode,
        ],
        outputs=common_outputs,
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
            voice_length,
            memory_interval,
            fast_mode,
        ],
        outputs=common_outputs,
    )

    clear_button.click(
        fn=reset_chat,
        inputs=[],
        outputs=common_outputs,
    )

    reset_memory_button.click(
        fn=reset_memory_and_cards,
        inputs=[],
        outputs=[
            memory_box,
            level_card,
            topic_card,
            weak_card,
            vocab_card,
            status_box,
        ],
    )

    report_button.click(
        fn=create_session_report,
        inputs=[chatbot],
        outputs=[report_box],
    )

    save_settings_button.click(
        fn=save_ui_settings,
        inputs=[
            mode,
            level,
            topic,
            temperature,
            max_tokens,
            memory_interval,
            voice_enabled,
            voice_length,
            piper_length_scale,
            fast_mode,
        ],
        outputs=[settings_status],
    )


if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
    )