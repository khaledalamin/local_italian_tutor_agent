import hashlib
import random
from dataclasses import dataclass

from italian_agents.ollama_client import call_ollama
from italian_agents.patente_store import record_attempt, record_lesson, progress_summary, mistakes


TOPICS = [
    "Segnali di pericolo",
    "Segnali di divieto e obbligo",
    "Precedenza e incroci",
    "Limiti di velocità",
    "Distanza di sicurezza",
    "Sorpasso",
    "Fermata, sosta e parcheggio",
    "Rotatorie",
    "Sicurezza e comportamento",
    "Incidenti e primo soccorso",
    "Alcol, farmaci e stanchezza",
    "Documenti, revisione e punti patente",
]


QUESTION_BANK = [
    {
        "topic": "Precedenza e incroci",
        "question": "A un incrocio senza segnali, di norma si deve dare precedenza ai veicoli provenienti da destra.",
        "answer": "vero",
        "explanation_it": "Di norma, agli incroci non regolati da segnali o semafori si dà precedenza a destra.",
        "explanation_en": "Usually, at intersections without signs or traffic lights, you give priority to vehicles coming from the right.",
    },
    {
        "topic": "Precedenza e incroci",
        "question": "La presenza del segnale STOP obbliga sempre a fermarsi, anche se la strada sembra libera.",
        "answer": "vero",
        "explanation_it": "Lo STOP impone l'arresto completo prima di impegnare l'incrocio.",
        "explanation_en": "A STOP sign requires a full stop before entering the intersection.",
    },
    {
        "topic": "Limiti di velocità",
        "question": "Il limite massimo ordinario sulle autostrade per le autovetture è 130 km/h, salvo diversa segnalazione.",
        "answer": "vero",
        "explanation_it": "In condizioni ordinarie, il limite massimo in autostrada è 130 km/h, salvo segnali diversi o condizioni particolari.",
        "explanation_en": "Normally, cars may travel up to 130 km/h on motorways unless signs or conditions say otherwise.",
    },
    {
        "topic": "Distanza di sicurezza",
        "question": "La distanza di sicurezza deve aumentare quando la strada è bagnata o scivolosa.",
        "answer": "vero",
        "explanation_it": "Con pioggia, neve, ghiaccio o scarsa aderenza lo spazio di frenata aumenta.",
        "explanation_en": "With rain, snow, ice, or poor grip, braking distance increases.",
    },
    {
        "topic": "Sorpasso",
        "question": "Il sorpasso è sempre consentito in prossimità degli incroci.",
        "answer": "falso",
        "explanation_it": "Il sorpasso in prossimità o in corrispondenza degli incroci è generalmente vietato, salvo casi specifici.",
        "explanation_en": "Overtaking near or at intersections is generally forbidden except in specific cases.",
    },
    {
        "topic": "Fermata, sosta e parcheggio",
        "question": "La sosta è vietata davanti ai passi carrabili.",
        "answer": "vero",
        "explanation_it": "Davanti ai passi carrabili non si deve sostare perché bisogna lasciare libero l'accesso.",
        "explanation_en": "Parking is not allowed in front of driveways because access must remain clear.",
    },
    {
        "topic": "Rotatorie",
        "question": "Entrando in una rotatoria, bisogna sempre controllare la segnaletica e dare precedenza secondo i segnali presenti.",
        "answer": "vero",
        "explanation_it": "Nelle rotatorie si seguono i segnali presenti e si guida con prudenza.",
        "explanation_en": "At roundabouts, follow the signs and drive carefully.",
    },
    {
        "topic": "Alcol, farmaci e stanchezza",
        "question": "La stanchezza può ridurre i tempi di reazione del conducente.",
        "answer": "vero",
        "explanation_it": "La stanchezza riduce attenzione, percezione e rapidità di reazione.",
        "explanation_en": "Fatigue reduces attention, perception, and reaction speed.",
    },
    {
        "topic": "Incidenti e primo soccorso",
        "question": "In caso di incidente, bisogna fermarsi e prestare assistenza se necessario.",
        "answer": "vero",
        "explanation_it": "Il conducente coinvolto in un incidente deve fermarsi e, se necessario, prestare assistenza.",
        "explanation_en": "A driver involved in an accident must stop and provide assistance if needed.",
    },
    {
        "topic": "Documenti, revisione e punti patente",
        "question": "La revisione del veicolo serve anche a controllare le condizioni di sicurezza del mezzo.",
        "answer": "vero",
        "explanation_it": "La revisione verifica sicurezza, emissioni e condizioni generali del veicolo.",
        "explanation_en": "Vehicle inspection checks safety, emissions, and general vehicle condition.",
    },
    {
        "topic": "Segnali di pericolo",
        "question": "I segnali di pericolo avvisano il conducente di una situazione che richiede maggiore prudenza.",
        "answer": "vero",
        "explanation_it": "I segnali di pericolo servono ad anticipare un rischio sulla strada.",
        "explanation_en": "Warning signs alert the driver to a possible risk on the road.",
    },
    {
        "topic": "Segnali di divieto e obbligo",
        "question": "Un segnale di divieto indica un comportamento che non è consentito.",
        "answer": "vero",
        "explanation_it": "I segnali di divieto vietano una manovra o un comportamento.",
        "explanation_en": "Prohibition signs forbid a maneuver or behavior.",
    },
]


def question_id(question: str, topic: str) -> str:
    raw = f"{topic}::{question}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:16]


def get_topics() -> list[str]:
    return TOPICS


def questions_for_topic(topic: str) -> list[dict]:
    topic = topic or ""
    matches = [item for item in QUESTION_BANK if item["topic"] == topic]

    if matches:
        return matches

    return QUESTION_BANK


def get_question_by_id(qid: str) -> dict | None:
    for item in QUESTION_BANK:
        if question_id(item["question"], item["topic"]) == qid:
            return item

    return None


def make_lesson(topic: str = "Precedenza e incroci", language_mode: str = "simple") -> dict:
    topic = topic or "Precedenza e incroci"
    record_lesson(topic)

    fallback = {
        "topic": topic,
        "lesson": (
            f"## {topic}\n\n"
            "Studia prima la regola generale, poi guarda le eccezioni. "
            "Per l'esame della patente, devi riconoscere le parole chiave della domanda: "
            "sempre, mai, di norma, salvo diversa segnalazione.\n\n"
            "**Metodo:** leggi la frase, cerca se contiene una parola assoluta, poi verifica se la regola è davvero sempre valida.\n\n"
            "**Mini frase in italiano:** Devo guidare con prudenza e rispettare la segnaletica."
        ),
    }

    prompt = f"""
You are a professional Italian driving-license theory coach for Patente B.

Create a short study lesson for this topic: {topic}

The learner is Khaled. Explain in:
- simple Italian first
- short English explanation after difficult points
- practical exam strategy
- 3 keywords to remember
- 2 vero/falso examples

Keep it clear and compact.
Do not claim to replace official ministerial material.
"""

    try:
        lesson = call_ollama(
            messages=[
                {
                    "role": "system",
                    "content": "You are a careful Patente B theory tutor. Use simple Italian and helpful English explanations.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=520,
        )
        return {"topic": topic, "lesson": lesson}

    except Exception:
        return fallback


def make_quiz(topic: str = "Precedenza e incroci") -> dict:
    topic = topic or "Precedenza e incroci"
    pool = questions_for_topic(topic)
    item = random.choice(pool)
    qid = question_id(item["question"], item["topic"])

    return {
        "id": qid,
        "topic": item["topic"],
        "question": item["question"],
        "type": "vero_falso",
        "answer_options": ["vero", "falso"],
    }


def check_answer(question_id_value: str, answer: str) -> dict:
    answer = str(answer or "").lower().strip()
    item = get_question_by_id(question_id_value)

    if not item:
        return {
            "ok": False,
            "message": "Question not found.",
        }

    correct_answer = item["answer"]
    correct = answer == correct_answer

    explanation = (
        f"Italiano: {item['explanation_it']}\n\n"
        f"English: {item['explanation_en']}"
    )

    progress = record_attempt(
        topic=item["topic"],
        question=item["question"],
        user_answer=answer,
        correct_answer=correct_answer,
        correct=correct,
        explanation=explanation,
    )

    return {
        "ok": True,
        "correct": correct,
        "correct_answer": correct_answer,
        "explanation": explanation,
        "topic": item["topic"],
        "question": item["question"],
        "summary": progress_summary(),
    }


def explain_question(question: str, topic: str = "Generale") -> dict:
    question = str(question or "").strip()
    topic = topic or "Generale"

    if not question:
        return {
            "explanation": "Paste a Patente theory question first.",
            "topic": topic,
        }

    prompt = f"""
Explain this Italian Patente B theory question.

Topic: {topic}
Question: {question}

Explain:
1. What the sentence means in simple Italian
2. English explanation
3. Which words are dangerous or tricky
4. Whether the sentence sounds probably true or false, but say that official answer should be checked
5. One memory tip

Keep it compact.
"""

    try:
        explanation = call_ollama(
            messages=[
                {
                    "role": "system",
                    "content": "You are a careful Patente B theory tutor. Do not invent official law citations. Explain clearly.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            max_tokens=420,
        )
    except Exception:
        explanation = (
            "Leggi la domanda lentamente. Cerca parole come sempre, mai, soltanto, obbligatorio, vietato. "
            "Queste parole spesso cambiano il significato della risposta. "
            "Controlla sempre la risposta ufficiale nel materiale della scuola guida."
        )

    return {
        "topic": topic,
        "question": question,
        "explanation": explanation,
    }


def patente_dashboard() -> dict:
    return {
        "topics": TOPICS,
        "summary": progress_summary(),
        "recent_mistakes": mistakes(limit=10),
    }
