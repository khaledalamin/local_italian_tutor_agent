import re
from difflib import SequenceMatcher
from datetime import datetime

from italian_agents.database import record_event


def normalize(text: str) -> list[str]:
    text = str(text or "").lower()
    text = re.sub(r"[^a-zàèéìòù0-9\s']", " ", text)
    return [part for part in text.split() if part.strip()]


def pronunciation_check(expected_sentence: str, transcript: str) -> dict:
    expected_words = normalize(expected_sentence)
    spoken_words = normalize(transcript)

    matcher = SequenceMatcher(a=expected_words, b=spoken_words)
    ratio = matcher.ratio() if expected_words or spoken_words else 0.0

    missing = []
    extra = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in {"delete", "replace"}:
            missing.extend(expected_words[i1:i2])
        if tag in {"insert", "replace"}:
            extra.extend(spoken_words[j1:j2])

    score = round(ratio * 100.0, 1)

    tips = []
    if score >= 90:
        tips.append("Excellent. Your transcript is very close to the expected sentence.")
    elif score >= 70:
        tips.append("Good. Repeat once more slowly and focus on the missing words.")
    elif score >= 45:
        tips.append("Not bad, but speak more slowly and separate the words clearly.")
    else:
        tips.append("Try shadowing: listen, pause, repeat only half the sentence first.")

    if missing:
        tips.append("Missing or changed words: " + ", ".join(missing[:8]))
    if extra:
        tips.append("Extra or unexpected words: " + ", ".join(extra[:8]))

    result = {
        "expected_sentence": expected_sentence,
        "transcript": transcript,
        "score": score,
        "missing_words": missing,
        "extra_words": extra,
        "tips": tips,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    record_event(
        event_type="pronunciation_checked",
        source="pronunciation",
        title=expected_sentence[:80],
        payload={"score": score, "missing": missing[:8], "extra": extra[:8]},
    )

    return result


def shadowing_prompt(level: str = "A1") -> dict:
    if "B" in str(level).upper():
        sentence = "Quando arrivo alla rotatoria, devo rallentare e dare precedenza se necessario."
    else:
        sentence = "Devo dare precedenza a destra."

    return {
        "sentence": sentence,
        "steps": [
            "Listen to the sentence.",
            "Repeat slowly.",
            "Record yourself.",
            "Compare transcript with the expected sentence.",
        ],
    }
