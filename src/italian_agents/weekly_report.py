from datetime import datetime
from pathlib import Path

from italian_agents.config import OUTPUT_DIR
from italian_agents.analytics_engine import analytics_text_report
from italian_agents.learning_journey import journey_dashboard
from italian_agents.knowledge_base import knowledge_summary
from italian_agents.road_sign_trainer import road_sign_dashboard


REPORT_DIR = OUTPUT_DIR / "weekly_reports"


def now_stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def create_weekly_report() -> dict:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    journey = journey_dashboard()
    knowledge = knowledge_summary()
    signs = road_sign_dashboard()
    analytics = analytics_text_report()

    lines = []
    lines.append("# Weekly Master Learning Report")
    lines.append("")
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    lines.append("## Journey Scores")
    lines.append(f"- Italian: {journey['italian']['score']}% · {journey['italian']['level']}")
    lines.append(f"- Patente: {journey['patente']['score']}% · {journey['patente']['level']}")
    lines.append(f"- Speaking: {journey['speaking']['score']}% · {journey['speaking']['level']}")
    lines.append("")
    lines.append("## Recommendations")
    for item in journey.get("recommendations", []):
        lines.append(f"- {item}")
    if not journey.get("recommendations"):
        lines.append("- Continue your current plan. You are on track.")
    lines.append("")
    lines.append("## Knowledge Brain")
    lines.append(f"- Documents: {knowledge.get('documents', 0)}")
    lines.append(f"- Chunks: {knowledge.get('chunks', 0)}")
    lines.append("")
    lines.append("## Road Sign Trainer")
    lines.append(f"- Cards: {signs.get('total', 0)}")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(analytics)

    report_text = "\n".join(lines)
    path = REPORT_DIR / f"weekly_report_{now_stamp()}.md"
    path.write_text(report_text, encoding="utf-8")

    return {
        "path": str(path),
        "report": report_text,
    }
