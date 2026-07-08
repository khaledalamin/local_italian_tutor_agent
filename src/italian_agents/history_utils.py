import json
from italian_agents.config import MAX_RECENT_MESSAGES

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
        return "\n".join([content_to_plain_text(item) for item in content if content_to_plain_text(item)])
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
        if role not in {"user", "assistant"} or not content:
            continue
        clean_history.append({"role": role, "content": content})
    return clean_history

def normalize_history_for_ollama(history) -> list[dict]:
    return sanitize_chat_history(history)[-MAX_RECENT_MESSAGES:]

def count_user_turns(history) -> int:
    return sum(1 for item in sanitize_chat_history(history) if item.get("role") == "user")
