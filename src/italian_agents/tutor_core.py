from datetime import datetime
import requests

from italian_agents.config import OUTPUT_DIR, SESSION_LOG_PATH
from italian_agents.memory_store import (
    default_memory, load_memory, save_memory, memory_to_display, memory_summary_cards,
    infer_topic_from_user_message, apply_memory_update,
)
from italian_agents.history_utils import sanitize_chat_history, count_user_turns
from italian_agents.ollama_client import ask_ollama, analyze_turn_silently
from italian_agents.voice_engine import clean_display_text, make_tts_audio
from italian_agents.speech_engine import transcribe_audio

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

def welcome_history() -> list[dict]:
    memory = load_memory()
    return [{
        "role": "assistant",
        "content": (
            "Ciao Khaled! Sono il tuo tutor locale di italiano.\n\n"
            f"Last topic: {memory.get('current_topic', 'daily life in Italy')}\n"
            f"Estimated level: {memory.get('profile', {}).get('estimated_level', 'A1 beginner')}\n\n"
            "Start with text, voice, Daily Coach, or weak-point practice."
        ),
    }]

def output_state(memory: dict, status: str):
    level_card, topic_card, weak_card, vocab_card = memory_summary_cards(memory)
    return memory_to_display(memory), level_card, topic_card, weak_card, vocab_card, status



def maybe_add_vocabulary_cards(memory_update: dict, topic: str) -> None:
    if not isinstance(memory_update, dict):
        return

    new_vocabulary = memory_update.get("new_vocabulary", [])

    if isinstance(new_vocabulary, list) and new_vocabulary:
        add_vocabulary_items(new_vocabulary, source_context=topic)

def chat_turn(
    user_message: str, history, mode: str, level: str, topic: str, temperature: float,
    max_tokens: int, voice_enabled: bool, piper_length_scale: float, voice_length: str,
    memory_interval: int, fast_mode: bool,
):
    history = sanitize_chat_history(history)
    if not user_message or not user_message.strip():
        memory = load_memory()
        memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(memory, "Ready.")
        return history, None, "", memory_md, level_card, topic_card, weak_card, vocab_card, status

    user_message = user_message.strip()
    memory = load_memory()
    topic = topic.strip() if topic and topic.strip() else memory.get("current_topic", "daily life in Italy")
    topic = infer_topic_from_user_message(user_message=user_message, fallback_topic=topic, memory=memory)

    try:
        raw_assistant_message = ask_ollama(
            message=user_message, history=history, mode=mode, level=level, topic=topic,
            memory=memory, temperature=temperature, max_tokens=max_tokens, voice_length=voice_length,
        )
        display_message = clean_display_text(text=raw_assistant_message, voice_length=voice_length, topic=topic)
        updated_history = history + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": display_message},
        ]

        memory_interval = int(memory_interval)
        if mode in {"recommendation", "daily_coach", "weak_point"}:
            should_analyze = True
        elif not fast_mode and memory_interval > 0:
            should_analyze = count_user_turns(updated_history) % memory_interval == 0
        else:
            should_analyze = False

        if should_analyze:
            memory_update = analyze_turn_silently(
                user_message=user_message, assistant_message=display_message, history=updated_history,
                mode=mode, level=level, topic=topic, memory=memory,
            )
            memory = apply_memory_update(memory=memory, update=memory_update, fallback_topic=topic)
        else:
            memory = apply_memory_update(memory=memory, update={"current_topic": topic}, fallback_topic=topic)

        save_chat_turn(mode=mode, level=level, topic=topic, user_message=user_message, assistant_message=display_message)

        audio_path = None
        if voice_enabled:
            audio_path = make_tts_audio(
                text=raw_assistant_message, length_scale=piper_length_scale,
                voice_length=voice_length, topic=topic,
            )

        memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(memory, f"Topic: {topic} · Fast mode: {fast_mode}")
        return updated_history, audio_path, "", memory_md, level_card, topic_card, weak_card, vocab_card, status

    except requests.exceptions.ConnectionError:
        error_message = "I could not connect to Ollama. Make sure Ollama is running and llama3.2:latest is available."
    except Exception as error:
        error_message = f"Error while talking to Ollama: {error}"

    updated_history = history + [
        {"role": "user", "content": user_message},
        {"role": "assistant", "content": error_message},
    ]
    memory = load_memory()
    memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(memory, "Runtime error.")
    return updated_history, None, "", memory_md, level_card, topic_card, weak_card, vocab_card, status

def voice_chat_turn(audio_path: str, history, mode: str, level: str, topic: str, temperature: float, max_tokens: int, voice_enabled: bool, piper_length_scale: float, voice_length: str, memory_interval: int, fast_mode: bool):
    history = sanitize_chat_history(history)
    try:
        transcript = transcribe_audio(audio_path)
        if not transcript:
            memory = load_memory()
            memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(memory, "No transcript detected.")
            return history, None, "", memory_md, level_card, topic_card, weak_card, vocab_card, status
        result = chat_turn(
            user_message=transcript, history=history, mode=mode, level=level, topic=topic,
            temperature=temperature, max_tokens=max_tokens, voice_enabled=voice_enabled,
            piper_length_scale=piper_length_scale, voice_length=voice_length,
            memory_interval=memory_interval, fast_mode=fast_mode,
        )
        updated_history, tutor_audio, _, memory_markdown, level_card, topic_card, weak_card, vocab_card, _ = result
        return updated_history, tutor_audio, transcript, memory_markdown, level_card, topic_card, weak_card, vocab_card, f"Transcript: {transcript}"
    except Exception as error:
        updated_history = history + [{"role": "assistant", "content": f"Voice input error: {error}"}]
        memory = load_memory()
        memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(memory, "Voice input error.")
        return updated_history, None, "", memory_md, level_card, topic_card, weak_card, vocab_card, status

def start_daily_coach(history, level: str, topic: str, temperature: float, max_tokens: int, voice_enabled: bool, piper_length_scale: float, voice_length: str, memory_interval: int, fast_mode: bool):
    daily_prompt = "Start today's Daily Coach session based on my memory. Give me a short warm-up, one weak-point exercise, one useful phrase, and one speaking question at the end."
    return chat_turn(daily_prompt, history, "daily_coach", level, topic, temperature, max_tokens, voice_enabled, piper_length_scale, voice_length, 1, False)

def practice_weak_point(history, level: str, topic: str, temperature: float, max_tokens: int, voice_enabled: bool, piper_length_scale: float, voice_length: str, memory_interval: int, fast_mode: bool):
    memory = load_memory()
    weak_points = memory.get("weak_points", {})
    weakest = sorted(weak_points.items(), key=lambda item: item[1].get("count", 0), reverse=True)[0][0] if weak_points else "basic Italian sentence structure"
    prompt = f"Practice this weak point with me: {weakest}. Give one short explanation, one example, and one exercise question."
    return chat_turn(prompt, history, "weak_point", level, topic, temperature, max_tokens, voice_enabled, piper_length_scale, voice_length, 1, False)

def reset_chat():
    memory = load_memory()
    memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(memory, "Chat cleared.")
    return welcome_history(), None, "", memory_md, level_card, topic_card, weak_card, vocab_card, status

def reset_memory_and_cards():
    memory = default_memory()
    save_memory(memory)
    memory_md, level_card, topic_card, weak_card, vocab_card, status = output_state(memory, "Memory reset.")
    return memory_md, level_card, topic_card, weak_card, vocab_card, status
