from datetime import datetime
from uuid import uuid4

from italian_agents.database import record_event
from italian_agents.grammar_store import due_mistakes, grammar_summary
from italian_agents.vocabulary_store import due_cards, vocabulary_summary
from italian_agents.patente_store import progress_summary as patente_summary
from italian_agents.patente_coach import make_quiz
from italian_agents.knowledge_base import search_knowledge, knowledge_summary


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def new_session_id() -> str:
    return f"smart_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}"


def make_step(step_id: str, title: str, kind: str, prompt: str, minutes: int, payload: dict | None = None) -> dict:
    return {
        "id": step_id,
        "title": title,
        "kind": kind,
        "prompt": prompt,
        "minutes": minutes,
        "payload": payload or {},
        "done": False,
    }


def build_smart_session(topic: str = "") -> dict:
    topic = topic or "daily Italian and Patente practice"

    vocab_due = due_cards(limit=5)
    grammar_due = due_mistakes(limit=3)
    patente = patente_summary()
    quiz = make_quiz((patente.get("weak_topics") or [{}])[0].get("topic", "Precedenza e incroci") if patente.get("weak_topics") else "Precedenza e incroci")
    knowledge = search_knowledge(topic, limit=2)

    steps = []

    steps.append(
        make_step(
            "warmup",
            "Italian warm-up",
            "chat",
            "Start a two-minute simple Italian warm-up. Ask me one friendly question in Italian.",
            2,
        )
    )

    if vocab_due:
        steps.append(
            make_step(
                "vocabulary",
                f"Review {len(vocab_due)} vocabulary cards",
                "review",
                "Review due vocabulary cards.",
                4,
                {"cards": vocab_due},
            )
        )

    if grammar_due:
        first = grammar_due[0]
        steps.append(
            make_step(
                "grammar",
                f"Fix grammar: {first.get('category', 'grammar')}",
                "grammar",
                "Review one repeated grammar mistake and make one new sentence.",
                5,
                {"mistakes": grammar_due},
            )
        )
    else:
        steps.append(
            make_step(
                "grammar",
                "Grammar mini-practice",
                "grammar",
                "Practice one useful A1/A2 Italian grammar point.",
                5,
            )
        )

    steps.append(
        make_step(
            "patente_quiz",
            "Patente Vero/Falso",
            "patente",
            "Answer this Patente question.",
            5,
            {"quiz": quiz},
        )
    )

    if knowledge.get("results"):
        steps.append(
            make_step(
                "knowledge",
                "Study from your material",
                "knowledge",
                "Read the best matching local material and explain it simply.",
                5,
                {"results": knowledge.get("results", [])},
            )
        )

    steps.append(
        make_step(
            "summary",
            "Session summary",
            "summary",
            "Summarize what I practiced and what I should do next.",
            2,
        )
    )

    session = {
        "id": new_session_id(),
        "title": "Smart Learning Session",
        "topic": topic,
        "created_at": now_string(),
        "estimated_minutes": sum(step["minutes"] for step in steps),
        "steps": steps,
        "signals": {
            "vocabulary": vocabulary_summary(),
            "grammar": grammar_summary(),
            "patente": patente,
            "knowledge": knowledge_summary(),
        },
    }

    record_event(
        event_type="smart_session_created",
        source="smart_session",
        title=session["title"],
        payload={"id": session["id"], "steps": len(steps), "topic": topic},
    )

    return session


def smart_session_summary(session: dict, completed_step_ids: list[str] | None = None) -> dict:
    completed_step_ids = set(completed_step_ids or [])
    steps = session.get("steps", [])
    done = 0

    for step in steps:
        if step.get("id") in completed_step_ids or step.get("done"):
            done += 1

    pct = round(done / len(steps) * 100.0, 1) if steps else 0.0

    record_event(
        event_type="smart_session_summary",
        source="smart_session",
        title=session.get("title", ""),
        payload={"done": done, "total": len(steps), "percent": pct},
    )

    return {
        "session_id": session.get("id", ""),
        "done": done,
        "total": len(steps),
        "percent": pct,
        "recommendation": "Repeat weak items tomorrow." if pct < 100 else "Great job. Keep the streak alive tomorrow.",
    }
