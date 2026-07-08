import json
from datetime import datetime
from italian_agents.config import MEMORY_PATH, GRAMMAR_TOPIC_KEYWORDS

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
        memory.update(loaded_memory)
        memory.setdefault("profile", default_memory()["profile"])
        memory.setdefault("weak_points", {})
        memory.setdefault("vocabulary", {})
        memory.setdefault("recommendations", [])
        memory.setdefault("topic_history", [])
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

def memory_to_prompt(memory: dict) -> str:
    weak_points = memory.get("weak_points", {})
    weak_sorted = sorted(weak_points.items(), key=lambda item: item[1].get("count", 0), reverse=True)[:5]
    weak_text = ", ".join([item[0] for item in weak_sorted]) if weak_sorted else "none yet"
    vocab_items = list(memory.get("vocabulary", {}).keys())[-6:]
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
    weak_sorted = sorted(weak_points.items(), key=lambda item: item[1].get("count", 0), reverse=True)[:5]
    vocab = memory.get("vocabulary", {})
    vocab_items = list(vocab.keys())[-8:]
    recommendations = memory.get("recommendations", [])[-5:]
    lines = [
        "## 🧠 Memory",
        "",
        f"**Level:** {memory.get('profile', {}).get('estimated_level', 'A1 beginner')}",
        "",
        f"**Topic:** {memory.get('current_topic', 'daily life in Italy')}",
        "",
        f"**Summary:** {memory.get('last_summary', '') or 'No summary yet.'}",
        "",
        "### Weak points",
    ]
    if weak_sorted:
        for name, data in weak_sorted:
            lines.append(f"- {name} · {data.get('count', 0)}")
    else:
        lines.append("- No weak points yet.")
    lines += ["", "### Vocabulary"]
    if vocab_items:
        for word in vocab_items:
            lines.append(f"- {word}: {vocab[word].get('meaning', '')}")
    else:
        lines.append("- No vocabulary yet.")
    lines += ["", "### Recommendations"]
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
    if "batter" in text or "machine learning" in text or "apprendimento automatico" in text or "digital twin" in text or "gemello digitale" in text:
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
    for point in update.get("weak_points", []) if isinstance(update.get("weak_points", []), list) else []:
        point = str(point).strip()
        if not point:
            continue
        memory["weak_points"].setdefault(point, {"count": 0, "last_seen": ""})
        memory["weak_points"][point]["count"] += 1
        memory["weak_points"][point]["last_seen"] = now
    new_vocabulary = update.get("new_vocabulary", [])
    if isinstance(new_vocabulary, list):
        for item in new_vocabulary:
            if isinstance(item, str):
                word, meaning = item.strip(), ""
            elif isinstance(item, dict):
                word, meaning = str(item.get("word", "")).strip(), str(item.get("meaning", "")).strip()
            else:
                continue
            if word:
                memory["vocabulary"][word] = {"meaning": meaning, "last_seen": now}
    recommendation = update.get("recommendation")
    if recommendation:
        recommendation = str(recommendation).strip()
        recommendations = memory.get("recommendations", [])
        if recommendation and recommendation not in recommendations:
            recommendations.append(recommendation)
        memory["recommendations"] = recommendations[-20:]
    save_memory(memory)
    return memory
