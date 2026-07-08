from html import escape

from italian_agents.vocabulary_store import vocabulary_summary
from italian_agents.grammar_store import grammar_summary
from italian_agents.patente_store import progress_summary as patente_summary
from italian_agents.patente_exam_store import exam_summary
from italian_agents.learning_journey import journey_dashboard
from italian_agents.database import recent_events


def safe_call(fn, fallback):
    try:
        return fn()
    except Exception:
        return fallback


def svg_bar_chart(title: str, values: list[tuple[str, float]], width: int = 720, height: int = 260) -> str:
    max_value = max([value for _, value in values] + [1])
    left = 150
    bar_h = 24
    gap = 14
    top = 52
    svg_height = max(height, top + len(values) * (bar_h + gap) + 30)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{svg_height}" viewBox="0 0 {width} {svg_height}">',
        '<rect width="100%" height="100%" rx="18" fill="#0f172a"/>',
        f'<text x="24" y="32" fill="#f8fafc" font-size="20" font-family="Arial" font-weight="700">{escape(title)}</text>',
    ]

    for i, (label, value) in enumerate(values):
        y = top + i * (bar_h + gap)
        bar_w = int((width - left - 80) * (float(value) / max_value))
        parts.append(f'<text x="24" y="{y + 18}" fill="#cbd5e1" font-size="13" font-family="Arial">{escape(str(label))}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{width-left-55}" height="{bar_h}" rx="12" fill="#1e293b"/>')
        parts.append(f'<rect x="{left}" y="{y}" width="{bar_w}" height="{bar_h}" rx="12" fill="#38bdf8"/>')
        parts.append(f'<text x="{left + bar_w + 8}" y="{y + 17}" fill="#f8fafc" font-size="12" font-family="Arial">{round(value,1)}</text>')

    parts.append("</svg>")
    return "".join(parts)


def svg_score_cards(scores: dict, width: int = 720, height: int = 220) -> str:
    items = [
        ("Italian", scores.get("italian", {}).get("score", 0)),
        ("Patente", scores.get("patente", {}).get("score", 0)),
        ("Speaking", scores.get("speaking", {}).get("score", 0)),
    ]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" rx="18" fill="#0f172a"/>',
        '<text x="24" y="34" fill="#f8fafc" font-size="20" font-family="Arial" font-weight="700">Learning Readiness</text>',
    ]

    card_w = 205
    for i, (label, score) in enumerate(items):
        x = 24 + i * (card_w + 24)
        y = 62
        pct = max(0, min(float(score), 100))
        parts.append(f'<rect x="{x}" y="{y}" width="{card_w}" height="125" rx="18" fill="#1e293b" stroke="#334155"/>')
        parts.append(f'<text x="{x+18}" y="{y+32}" fill="#cbd5e1" font-size="15" font-family="Arial">{label}</text>')
        parts.append(f'<text x="{x+18}" y="{y+76}" fill="#f8fafc" font-size="34" font-family="Arial" font-weight="700">{round(pct,1)}%</text>')
        parts.append(f'<rect x="{x+18}" y="{y+94}" width="{card_w-36}" height="10" rx="5" fill="#334155"/>')
        parts.append(f'<rect x="{x+18}" y="{y+94}" width="{int((card_w-36)*pct/100)}" height="10" rx="5" fill="#22c55e"/>')

    parts.append("</svg>")
    return "".join(parts)


def charts_dashboard() -> dict:
    vocab = safe_call(vocabulary_summary, {"total": 0, "due": 0, "learning": 0, "review": 0})
    grammar = safe_call(grammar_summary, {"total": 0, "due": 0, "top_categories": []})
    patente = safe_call(patente_summary, {"attempted": 0, "accuracy": 0, "correct": 0, "wrong": 0})
    exams = safe_call(exam_summary, {"completed": 0, "passed": 0, "failed": 0})
    journey = safe_call(journey_dashboard, {})

    activity = {}
    for event in safe_call(lambda: recent_events(limit=200), []):
        source = event.get("source", "unknown")
        activity[source] = activity.get(source, 0) + 1

    charts = [
        {
            "id": "readiness",
            "title": "Learning Readiness",
            "svg": svg_score_cards(journey),
        },
        {
            "id": "learning_inventory",
            "title": "Learning Inventory",
            "svg": svg_bar_chart(
                "Learning Inventory",
                [
                    ("Vocabulary total", float(vocab.get("total", 0) or 0)),
                    ("Vocabulary due", float(vocab.get("due", 0) or 0)),
                    ("Grammar total", float(grammar.get("total", 0) or 0)),
                    ("Grammar due", float(grammar.get("due", 0) or 0)),
                    ("Patente attempts", float(patente.get("attempted", 0) or 0)),
                    ("Exam simulations", float(exams.get("completed", 0) or 0)),
                ],
            ),
        },
        {
            "id": "activity",
            "title": "Recent Activity",
            "svg": svg_bar_chart(
                "Recent Activity",
                sorted([(key, float(value)) for key, value in activity.items()], key=lambda x: x[1], reverse=True)[:8]
                or [("No events yet", 1)],
            ),
        },
    ]

    return {
        "charts": charts,
        "raw": {
            "vocabulary": vocab,
            "grammar": grammar,
            "patente": patente,
            "exams": exams,
            "journey": journey,
            "activity": activity,
        },
    }
