from italian_agents.analytics_engine import app_readiness_score
from italian_agents.vocabulary_store import vocabulary_summary
from italian_agents.grammar_store import grammar_summary
from italian_agents.patente_store import progress_summary as patente_summary
from italian_agents.patente_exam_store import exam_summary
from italian_agents.road_sign_trainer import road_sign_dashboard


def safe_call(fn, fallback):
    try:
        return fn()
    except Exception:
        return fallback


def band(score: float) -> str:
    if score >= 85:
        return "Excellent"
    if score >= 70:
        return "Strong"
    if score >= 50:
        return "Building"
    if score >= 30:
        return "Early"
    return "Starting"


def journey_dashboard() -> dict:
    vocab = safe_call(vocabulary_summary, {"total": 0, "due": 0})
    grammar = safe_call(grammar_summary, {"total": 0, "due": 0, "top_categories": []})
    patente = safe_call(patente_summary, {"attempted": 0, "accuracy": 0})
    exams = safe_call(exam_summary, {"completed": 0, "pass_rate": 0})
    signs = safe_call(road_sign_dashboard, {"total": 0})
    readiness = safe_call(app_readiness_score, {"score": 0, "details": []})

    italian_score = min(
        100,
        int(vocab.get("total", 0) or 0) * 1.2
        + int(grammar.get("total", 0) or 0) * 2
        + (10 if int(vocab.get("due", 0) or 0) == 0 and int(vocab.get("total", 0) or 0) > 0 else 0),
    )

    patente_score = min(
        100,
        float(patente.get("accuracy", 0) or 0) * 0.55
        + int(patente.get("attempted", 0) or 0) * 0.5
        + float(exams.get("pass_rate", 0) or 0) * 0.25
        + min(15, int(signs.get("total", 0) or 0) * 1.5),
    )

    speaking_score = min(
        100,
        int(vocab.get("total", 0) or 0) * 0.8
        + max(0, 20 - int(grammar.get("due", 0) or 0) * 2)
        + readiness.get("score", 0) * 0.25,
    )

    recommendations = []

    if int(vocab.get("due", 0) or 0) > 0:
        recommendations.append("Review due vocabulary cards.")
    if int(grammar.get("due", 0) or 0) > 0:
        recommendations.append("Review due grammar mistakes.")
    if float(patente.get("accuracy", 0) or 0) < 80:
        recommendations.append("Do a Patente mini exam and review wrong answers.")
    if int(signs.get("total", 0) or 0) < 12:
        recommendations.append("Add or study more road sign cards.")
    if readiness.get("score", 0) < 70:
        recommendations.append("Complete the Smart Session today.")

    return {
        "italian": {
            "score": round(italian_score, 1),
            "level": band(italian_score),
            "path": ["A1 Survival", "A1 Strong", "A2 Daily Life", "B1 Confident"],
        },
        "patente": {
            "score": round(patente_score, 1),
            "level": band(patente_score),
            "path": ["Signs", "Precedence", "Safety", "Exam Ready"],
        },
        "speaking": {
            "score": round(speaking_score, 1),
            "level": band(speaking_score),
            "path": ["Repeat", "Answer", "Roleplay", "Natural conversation"],
        },
        "overall": readiness,
        "recommendations": recommendations,
        "signals": {
            "vocabulary": vocab,
            "grammar": grammar,
            "patente": patente,
            "exams": exams,
            "road_signs": signs,
        },
    }
