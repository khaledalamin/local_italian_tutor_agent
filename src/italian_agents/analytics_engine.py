from collections import Counter, defaultdict
from datetime import datetime

from italian_agents.database import recent_events, database_health
from italian_agents.vocabulary_store import vocabulary_summary
from italian_agents.grammar_store import grammar_summary
from italian_agents.patente_store import progress_summary as patente_progress_summary
from italian_agents.patente_exam_store import exam_summary
from italian_agents.master_learning_store import master_summary
from italian_agents.session_store import list_sessions


def safe_call(fn, fallback):
    try:
        return fn()
    except Exception:
        return fallback


def event_analytics(limit: int = 500) -> dict:
    events = safe_call(lambda: recent_events(limit=limit), [])
    by_type = Counter()
    by_source = Counter()
    by_day = Counter()

    for event in events:
        by_type[event.get("event_type", "unknown")] += 1
        by_source[event.get("source", "unknown")] += 1
        created_at = str(event.get("created_at", ""))[:10]
        if created_at:
            by_day[created_at] += 1

    return {
        "total_events_loaded": len(events),
        "by_type": dict(by_type.most_common(20)),
        "by_source": dict(by_source.most_common(20)),
        "by_day": dict(sorted(by_day.items())[-30:]),
    }


def app_readiness_score() -> dict:
    vocab = safe_call(vocabulary_summary, {"total": 0, "due": 0})
    grammar = safe_call(grammar_summary, {"total": 0, "due": 0})
    patente = safe_call(patente_progress_summary, {"accuracy": 0, "attempted": 0})
    exams = safe_call(exam_summary, {"completed": 0, "pass_rate": 0})
    master = safe_call(master_summary, {"done_count": 0, "task_count": 0})
    sessions = safe_call(list_sessions, [])

    score = 0
    details = []

    if int(vocab.get("total", 0) or 0) >= 20:
        score += 15
        details.append("Vocabulary base is growing.")
    if int(vocab.get("due", 0) or 0) == 0 and int(vocab.get("total", 0) or 0) > 0:
        score += 10
        details.append("Vocabulary review is up to date.")

    if int(grammar.get("total", 0) or 0) >= 5:
        score += 15
        details.append("Grammar tracker has useful history.")
    if int(grammar.get("due", 0) or 0) == 0 and int(grammar.get("total", 0) or 0) > 0:
        score += 10
        details.append("Grammar review is up to date.")

    if int(patente.get("attempted", 0) or 0) >= 30:
        score += 15
        details.append("Patente quiz history is meaningful.")
    if float(patente.get("accuracy", 0) or 0) >= 80:
        score += 15
        details.append("Patente accuracy is strong.")

    if int(exams.get("completed", 0) or 0) >= 1:
        score += 10
        details.append("Exam simulator has been used.")
    if int(master.get("task_count", 0) or 0) > 0 and int(master.get("done_count", 0) or 0) >= 2:
        score += 10
        details.append("Daily plan is being followed.")
    if len(sessions) >= 3:
        score += 10
        details.append("Session history is building.")

    return {
        "score": min(score, 100),
        "details": details,
        "components": {
            "vocabulary": vocab,
            "grammar": grammar,
            "patente": patente,
            "exams": exams,
            "master": master,
            "sessions": {"count": len(sessions)},
        },
    }


def analytics_dashboard() -> dict:
    return {
        "readiness": app_readiness_score(),
        "events": event_analytics(),
        "database": safe_call(database_health, {}),
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def analytics_text_report() -> str:
    dashboard = analytics_dashboard()
    readiness = dashboard.get("readiness", {})
    components = readiness.get("components", {})

    lines = []
    lines.append("# Local Tutor Analytics Report")
    lines.append("")
    lines.append(f"Generated at: {dashboard.get('generated_at', '')}")
    lines.append("")
    lines.append(f"## Readiness Score: {readiness.get('score', 0)}/100")
    lines.append("")

    details = readiness.get("details", [])
    if details:
        lines.append("### Strengths")
        for item in details:
            lines.append(f"- {item}")
        lines.append("")

    vocab = components.get("vocabulary", {})
    grammar = components.get("grammar", {})
    patente = components.get("patente", {})
    exams = components.get("exams", {})
    master = components.get("master", {})

    lines.append("## Key Metrics")
    lines.append(f"- Vocabulary cards: {vocab.get('total', 0)} · due: {vocab.get('due', 0)}")
    lines.append(f"- Grammar mistakes: {grammar.get('total', 0)} · due: {grammar.get('due', 0)}")
    lines.append(f"- Patente attempts: {patente.get('attempted', 0)} · accuracy: {patente.get('accuracy', 0)}%")
    lines.append(f"- Exam simulations: {exams.get('completed', 0)} · pass rate: {exams.get('pass_rate', 0)}%")
    lines.append(f"- Daily plan: {master.get('done_count', 0)}/{master.get('task_count', 0)} done")
    lines.append("")

    events = dashboard.get("events", {})
    lines.append("## Recent Activity Sources")
    for source, count in events.get("by_source", {}).items():
        lines.append(f"- {source}: {count}")

    return "\n".join(lines)
