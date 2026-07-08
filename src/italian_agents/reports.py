import json
from datetime import datetime
from italian_agents.config import OUTPUT_DIR
from italian_agents.prompts import REPORT_RULES
from italian_agents.memory_store import load_memory
from italian_agents.history_utils import sanitize_chat_history
from italian_agents.ollama_client import call_ollama

def create_session_report(history) -> str:
    memory = load_memory()
    clean_history = sanitize_chat_history(history)
    context = {"memory": memory, "recent_history": clean_history[-12:]}
    messages = [
        {"role": "system", "content": REPORT_RULES},
        {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
    ]
    try:
        report = call_ollama(messages=messages, temperature=0.1, max_tokens=380)
    except Exception as error:
        report = f"Could not create report: {error}"
    OUTPUT_DIR.mkdir(exist_ok=True)
    report_path = OUTPUT_DIR / f"italian_session_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    with report_path.open("w", encoding="utf-8") as file:
        file.write(report)
    return report + f"\n\nSaved to: `{report_path}`"
