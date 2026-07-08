import json
import re

from italian_agents.grammar_store import add_mistakes, grammar_summary
from italian_agents.ollama_client import call_ollama


COMMON_PATTERNS = [
    {
        "pattern": r"\bieri\s+(?:io\s+)?vado\b",
        "wrong": "Ieri vado ...",
        "correct": "Ieri sono andato ...",
        "category": "passato prossimo",
        "explanation": "For a completed past action, use passato prossimo, not present tense.",
    },
    {
        "pattern": r"\bsono\s+andato\s+a\s+casa\b",
        "wrong": "Sono andato a casa.",
        "correct": "Sono andato a casa.",
        "category": "passato prossimo",
        "explanation": "This is correct for masculine singular. For feminine speaker: sono andata.",
    },
    {
        "pattern": r"\bio\s+sono\s+(\w+)\b",
        "wrong": "Io sono ...",
        "correct": "Sono ...",
        "category": "subject pronouns",
        "explanation": "In Italian, subject pronouns are often omitted unless needed for emphasis.",
    },
]


def extract_json_block(text: str):
    text = str(text or "").strip()

    if not text:
        return None

    try:
        return json.loads(text)
    except Exception:
        pass

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)

    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            return None

    return None


def quick_pattern_analysis(user_message: str) -> list[dict]:
    items = []
    text = str(user_message or "")

    if not text.strip():
        return items

    for rule in COMMON_PATTERNS:
        if re.search(rule["pattern"], text, flags=re.IGNORECASE):
            items.append(
                {
                    "wrong_sentence": rule["wrong"],
                    "corrected_sentence": rule["correct"],
                    "category": rule["category"],
                    "explanation": rule["explanation"],
                    "severity": "low",
                }
            )

    return items


def analyze_grammar_mistakes(
    user_message: str,
    assistant_message: str = "",
    level: str = "auto",
    max_mistakes: int = 3,
) -> dict:
    user_message = str(user_message or "").strip()
    assistant_message = str(assistant_message or "").strip()

    if not user_message:
        return {"mistakes": [], "source": "empty"}

    prompt = f"""
Analyze this learner's Italian message for grammar mistakes.

Learner level: {level}
Learner message:
{user_message}

Tutor reply context:
{assistant_message[:900]}

Return ONLY valid JSON in this format:
{{
  "mistakes": [
    {{
      "wrong_sentence": "...",
      "corrected_sentence": "...",
      "category": "articles | prepositions | verbs | passato prossimo | agreement | word order | pronouns | gender | singular/plural | general grammar",
      "explanation": "short simple explanation",
      "severity": "low | medium | high"
    }}
  ]
}}

Rules:
- If the message is not Italian or has no clear grammar mistakes, return {{"mistakes":[]}}.
- Maximum {max_mistakes} mistakes.
- Do not correct style only; focus on real grammar learning.
"""

    try:
        response = call_ollama(
            messages=[
                {
                    "role": "system",
                    "content": "You are a careful Italian grammar teacher. Return only valid JSON.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.05,
            max_tokens=480,
        )
        data = extract_json_block(response) or {"mistakes": []}
        mistakes = data.get("mistakes", [])
        if not isinstance(mistakes, list):
            mistakes = []

        return {
            "mistakes": mistakes[:max_mistakes],
            "source": "ollama",
        }

    except Exception:
        return {
            "mistakes": quick_pattern_analysis(user_message)[:max_mistakes],
            "source": "patterns",
        }


def analyze_and_store_grammar(
    user_message: str,
    assistant_message: str = "",
    level: str = "auto",
) -> dict:
    result = analyze_grammar_mistakes(
        user_message=user_message,
        assistant_message=assistant_message,
        level=level,
    )
    added = add_mistakes(result.get("mistakes", []), source="chat")

    return {
        "analysis_source": result.get("source", ""),
        "added_count": len(added),
        "added": added,
        "summary": grammar_summary(),
    }
