from datetime import datetime
from uuid import uuid4

from italian_agents.database import record_event
from italian_agents.ollama_client import call_ollama


SCENARIOS = {
    "cafe": {
        "title": "Ordering coffee",
        "language": "Italian",
        "goal": "Order a coffee politely and ask the price.",
        "starter": "Buongiorno! Che cosa desidera?",
        "useful_words": ["un caffè", "per favore", "quanto costa", "grazie"],
    },
    "train": {
        "title": "Buying train tickets",
        "language": "Italian",
        "goal": "Buy a train ticket and ask about platform/time.",
        "starter": "Buongiorno, dove vuole andare?",
        "useful_words": ["un biglietto", "binario", "partenza", "arrivo"],
    },
    "driving_school": {
        "title": "Driving school",
        "language": "Italian + Patente",
        "goal": "Explain what to do at an intersection.",
        "starter": "Siamo a un incrocio senza segnali. Che cosa fai?",
        "useful_words": ["precedenza", "destra", "rallento", "controllo"],
    },
    "police_checkpoint": {
        "title": "Police checkpoint",
        "language": "Italian",
        "goal": "Answer basic questions from police politely.",
        "starter": "Buongiorno, patente e libretto per favore.",
        "useful_words": ["ecco", "documenti", "patente", "assicurazione"],
    },
    "job_interview": {
        "title": "Job interview",
        "language": "Italian",
        "goal": "Introduce yourself and explain your skills.",
        "starter": "Mi parli un po' di lei.",
        "useful_words": ["esperienza", "ricerca", "intelligenza artificiale", "batterie"],
    },
}


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def list_scenarios() -> dict:
    return {
        "scenarios": [
            {"id": key, **value}
            for key, value in SCENARIOS.items()
        ]
    }


def start_scenario(scenario_id: str = "cafe", level: str = "A1") -> dict:
    scenario = SCENARIOS.get(scenario_id, SCENARIOS["cafe"])
    session = {
        "id": f"scenario_{uuid4().hex[:10]}",
        "scenario_id": scenario_id,
        "level": level,
        "title": scenario["title"],
        "goal": scenario["goal"],
        "starter": scenario["starter"],
        "turns": [
            {
                "role": "tutor",
                "content": scenario["starter"],
                "created_at": now_string(),
            }
        ],
        "score": 0,
        "created_at": now_string(),
    }

    record_event(
        event_type="scenario_started",
        source="scenario",
        title=scenario["title"],
        payload={"scenario_id": scenario_id, "level": level},
    )

    return session


def evaluate_turn(session: dict, user_message: str) -> dict:
    scenario_id = session.get("scenario_id", "cafe")
    scenario = SCENARIOS.get(scenario_id, SCENARIOS["cafe"])
    user_message = str(user_message or "").strip()

    prompt = f"""
You are running a short Italian learning scenario game.

Scenario: {scenario['title']}
Goal: {scenario['goal']}
Useful words: {', '.join(scenario['useful_words'])}
Learner message: {user_message}

Return a short response with:
1. Score from 0 to 10
2. One corrected/better sentence in Italian
3. One short tutor reply continuing the scenario
4. One tiny tip

Keep it concise.
"""

    try:
        reply = call_ollama(
            messages=[
                {"role": "system", "content": "You are a friendly Italian scenario game coach."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=220,
        )
    except Exception:
        score = 5 if len(user_message.split()) >= 3 else 2
        reply = (
            f"Score: {score}/10\n"
            f"Better sentence: {user_message}\n"
            f"Tutor: Va bene. Puoi continuare?\n"
            f"Tip: Usa una frase completa e aggiungi 'per favore' quando serve."
        )

    session.setdefault("turns", []).append(
        {"role": "user", "content": user_message, "created_at": now_string()}
    )
    session["turns"].append(
        {"role": "tutor", "content": reply, "created_at": now_string()}
    )

    # Simple score extraction.
    import re
    match = re.search(r"(\d+)\s*/\s*10", reply)
    score = int(match.group(1)) if match else session.get("score", 0)
    session["score"] = round((float(session.get("score", 0)) + score) / 2, 1) if session.get("score") else score

    record_event(
        event_type="scenario_turn",
        source="scenario",
        title=scenario["title"],
        payload={"score": score, "message_chars": len(user_message)},
    )

    return {
        "session": session,
        "reply": reply,
        "score": score,
    }
