from italian_agents.master_learning_store import (
    get_today_plan,
    save_today_plan,
    reset_today_plan,
    mark_task_done,
    master_summary,
    today_string,
)
from italian_agents.vocabulary_store import vocabulary_summary
from italian_agents.grammar_store import grammar_summary
from italian_agents.patente_store import progress_summary as patente_progress_summary
from italian_agents.patente_exam_store import exam_summary
from italian_agents.session_store import list_sessions
from italian_agents.database import record_event


def safe_call(fn, fallback):
    try:
        return fn()
    except Exception:
        return fallback


def make_task(task_id: str, title: str, category: str, minutes: int, action: str, reason: str) -> dict:
    return {
        "id": task_id,
        "title": title,
        "category": category,
        "minutes": minutes,
        "action": action,
        "reason": reason,
        "done": False,
        "completed_at": "",
    }


def generate_daily_plan(force: bool = False) -> dict:
    if not force:
        existing = get_today_plan()
        if existing:
            return existing

    vocab = safe_call(vocabulary_summary, {"due": 0, "total": 0})
    grammar = safe_call(grammar_summary, {"due": 0, "total": 0, "top_categories": []})
    patente = safe_call(patente_progress_summary, {"accuracy": 0, "weak_topics": [], "attempted": 0})
    exams = safe_call(exam_summary, {"completed": 0, "pass_rate": 0})
    sessions = safe_call(list_sessions, [])

    tasks = []

    due_vocab = int(vocab.get("due", 0) or 0)
    if due_vocab > 0:
        tasks.append(
            make_task(
                "review_vocab",
                f"Review {min(due_vocab, 12)} Italian vocabulary cards",
                "review",
                5,
                "review",
                "Spaced repetition is most effective when done daily.",
            )
        )
    else:
        tasks.append(
            make_task(
                "add_vocab",
                "Add or review 3 useful Italian words",
                "review",
                4,
                "review",
                "Build your personal Italian vocabulary bank.",
            )
        )

    due_grammar = int(grammar.get("due", 0) or 0)
    top_categories = grammar.get("top_categories", []) or []
    grammar_topic = top_categories[0]["category"] if top_categories else "basic sentence structure"

    if due_grammar > 0 or int(grammar.get("total", 0) or 0) > 0:
        tasks.append(
            make_task(
                "grammar_review",
                f"Practice grammar: {grammar_topic}",
                "grammar",
                6,
                "review",
                "Repeated grammar mistakes become easy when reviewed deliberately.",
            )
        )

    weak_topics = patente.get("weak_topics", []) or []
    if weak_topics:
        weak_topic = weak_topics[0].get("topic", "Precedenza e incroci")
    else:
        weak_topic = "Precedenza e incroci"

    tasks.append(
        make_task(
            "patente_theory",
            f"Study Patente topic: {weak_topic}",
            "patente",
            8,
            "patente",
            "Focused theory study improves exam readiness.",
        )
    )

    tasks.append(
        make_task(
            "patente_quiz",
            "Answer 5 Patente Vero/Falso questions",
            "patente",
            7,
            "patente",
            "Quiz practice converts theory into exam performance.",
        )
    )

    if int(patente.get("attempted", 0) or 0) >= 20 or int(exams.get("completed", 0) or 0) > 0:
        tasks.append(
            make_task(
                "patente_exam",
                "Do one mini Patente exam simulation",
                "exam",
                10,
                "patente",
                "Exam mode trains time pressure and accuracy.",
            )
        )

    tasks.append(
        make_task(
            "italian_speaking",
            "Speak or write in Italian for 2 minutes",
            "chat",
            5,
            "chat",
            "Small daily speaking practice builds fluency.",
        )
    )

    if len(sessions) > 0:
        tasks.append(
            make_task(
                "continue_session",
                "Continue your latest learning session",
                "chat",
                5,
                "chat",
                "Continuity makes the tutor remember your real progress.",
            )
        )

    plan = {
        "day": today_string(),
        "title": "Today’s Master Learning Plan",
        "tasks": tasks,
        "estimated_minutes": sum(task["minutes"] for task in tasks),
        "generated_from": {
            "vocabulary_due": due_vocab,
            "grammar_due": due_grammar,
            "grammar_topic": grammar_topic,
            "patente_accuracy": patente.get("accuracy", 0),
            "patente_attempted": patente.get("attempted", 0),
            "exam_completed": exams.get("completed", 0),
            "session_count": len(sessions),
        },
    }

    save_today_plan(plan)
    record_event(
        event_type="daily_plan_generated",
        source="master_learning",
        title=plan["title"],
        payload=plan,
    )
    return plan


def get_master_dashboard() -> dict:
    plan = generate_daily_plan(force=False)
    return {
        "plan": plan,
        "summary": master_summary(),
        "next_action": next_action(plan),
    }


def next_action(plan: dict | None = None) -> dict:
    if plan is None:
        plan = generate_daily_plan(force=False)

    for task in plan.get("tasks", []):
        if not task.get("done"):
            return task

    return {
        "id": "done",
        "title": "All tasks completed",
        "category": "complete",
        "minutes": 0,
        "action": "progress",
        "reason": "Great job. Keep your streak alive tomorrow.",
        "done": True,
    }


def complete_task(task_id: str) -> dict:
    plan = mark_task_done(task_id)
    record_event(
        event_type="master_task_completed",
        source="master_learning",
        title=task_id,
        payload={"task_id": task_id, "plan_day": today_string()},
    )
    return {
        "plan": plan,
        "summary": master_summary(),
        "next_action": next_action(plan),
    }


def regenerate_plan() -> dict:
    plan = generate_daily_plan(force=True)
    return {
        "plan": plan,
        "summary": master_summary(),
        "next_action": next_action(plan),
    }


def reset_plan() -> dict:
    reset_today_plan()
    plan = generate_daily_plan(force=True)
    record_event(
        event_type="daily_plan_reset",
        source="master_learning",
        title="Daily plan reset",
        payload={"day": today_string()},
    )
    return {
        "plan": plan,
        "summary": master_summary(),
        "next_action": next_action(plan),
    }
