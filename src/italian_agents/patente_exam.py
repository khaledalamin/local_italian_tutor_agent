import random

from italian_agents.patente_coach import QUESTION_BANK, question_id, check_answer
from italian_agents.patente_exam_store import (
    create_exam,
    get_active_exam,
    answer_exam_question,
    cancel_exam,
    exam_summary,
    exam_history,
)


def build_exam_questions(count: int = 30) -> list[dict]:
    pool = QUESTION_BANK.copy()

    if not pool:
        return []

    random.shuffle(pool)

    questions = []
    index = 0

    while len(questions) < count:
        item = pool[index % len(pool)]
        questions.append(
            {
                "id": question_id(item["question"], item["topic"]),
                "topic": item["topic"],
                "question": item["question"],
                "type": "vero_falso",
                "answer_options": ["vero", "falso"],
                "number": len(questions) + 1,
            }
        )
        index += 1

    return questions


def start_exam(count: int = 30, duration_minutes: int = 20, max_errors: int = 3) -> dict:
    questions = build_exam_questions(count=count)
    return create_exam(
        questions=questions,
        duration_minutes=duration_minutes,
        max_errors=max_errors,
    )


def answer_exam(question_id_value: str, answer: str) -> dict:
    result = check_answer(question_id_value=question_id_value, answer=answer)

    if not result.get("ok"):
        return result

    exam = answer_exam_question(
        question_id=question_id_value,
        answer=answer,
        correct_answer=result.get("correct_answer", ""),
        correct=result.get("correct", False),
        topic=result.get("topic", ""),
        explanation=result.get("explanation", ""),
    )

    return {
        "ok": True,
        "answer_result": result,
        "exam": exam,
        "summary": exam_summary(),
    }


def exam_dashboard() -> dict:
    return {
        "active_exam": get_active_exam(),
        "summary": exam_summary(),
        "history": exam_history(limit=8),
    }
