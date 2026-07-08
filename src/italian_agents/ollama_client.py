import json
import re
import requests

from italian_agents.config import OLLAMA_URL, MODEL_NAME, ANALYZER_MAX_TOKENS
from italian_agents.prompts import BASE_RULES, ANALYZER_RULES
from italian_agents.memory_store import memory_to_prompt
from italian_agents.history_utils import normalize_history_for_ollama

_http = requests.Session()

def get_system_prompt(mode: str, level: str, topic: str, memory: dict, voice_length: str) -> str:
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

def build_ollama_messages(message: str, history, mode: str, level: str, topic: str, memory: dict, voice_length: str) -> list[dict]:
    messages = [{"role": "system", "content": get_system_prompt(mode, level, topic, memory, voice_length)}]
    messages.extend(normalize_history_for_ollama(history))
    messages.append({"role": "user", "content": message})
    return messages

def call_ollama(messages: list[dict], temperature: float, max_tokens: int) -> str:
    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False,
        "options": {"temperature": float(temperature), "num_predict": int(max_tokens)},
    }
    response = _http.post(OLLAMA_URL, json=payload, timeout=120)
    response.raise_for_status()
    data = response.json()
    return data["message"]["content"].strip()

def ask_ollama(message: str, history, mode: str, level: str, topic: str, memory: dict, temperature: float, max_tokens: int, voice_length: str) -> str:
    messages = build_ollama_messages(message, history, mode, level, topic, memory, voice_length)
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

def analyze_turn_silently(user_message: str, assistant_message: str, history, mode: str, level: str, topic: str, memory: dict) -> dict:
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
