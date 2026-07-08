import csv
import json
import re
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from italian_agents.config import OUTPUT_DIR
from italian_agents.database import record_event


IMPORT_DIR = OUTPUT_DIR / "imports"
QUESTION_BANK_PATH = IMPORT_DIR / "patente_imported_questions.json"


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ensure_import_dir() -> None:
    IMPORT_DIR.mkdir(parents=True, exist_ok=True)


def load_imported_questions() -> list[dict]:
    ensure_import_dir()

    if not QUESTION_BANK_PATH.exists():
        save_imported_questions([])
        return []

    try:
        with QUESTION_BANK_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if isinstance(data, list):
            return data

        return []

    except Exception:
        return []


def save_imported_questions(questions: list[dict]) -> None:
    ensure_import_dir()

    with QUESTION_BANK_PATH.open("w", encoding="utf-8") as file:
        json.dump(questions, file, ensure_ascii=False, indent=2)


def make_question_id() -> str:
    return f"imported_{uuid4().hex[:12]}"


def normalize_answer(value: str) -> str:
    value = str(value or "").strip().lower()

    if value in {"v", "vero", "true", "1", "yes", "si", "sì"}:
        return "vero"

    if value in {"f", "falso", "false", "0", "no"}:
        return "falso"

    return value


def parse_csv_questions(path: Path) -> list[dict]:
    questions = []

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            question = row.get("question") or row.get("domanda") or row.get("text") or ""
            answer = row.get("answer") or row.get("risposta") or row.get("correct_answer") or ""
            topic = row.get("topic") or row.get("argomento") or "Imported"

            question = question.strip()
            answer = normalize_answer(answer)

            if not question:
                continue

            questions.append(
                {
                    "id": make_question_id(),
                    "topic": topic.strip() or "Imported",
                    "question": question,
                    "answer": answer if answer in {"vero", "falso"} else "",
                    "explanation": row.get("explanation") or row.get("spiegazione") or "",
                    "source": path.name,
                    "created_at": now_string(),
                }
            )

    return questions


def parse_text_questions(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    questions = []

    # Simple format supported:
    # Domanda: ...
    # Risposta: vero/falso
    blocks = re.split(r"\n\s*\n", text)

    for block in blocks:
        block = block.strip()

        if not block:
            continue

        question_match = re.search(r"(?:Domanda|Question)\s*:\s*(.+)", block, flags=re.IGNORECASE)
        answer_match = re.search(r"(?:Risposta|Answer)\s*:\s*(vero|falso|true|false|v|f)", block, flags=re.IGNORECASE)
        topic_match = re.search(r"(?:Topic|Argomento)\s*:\s*(.+)", block, flags=re.IGNORECASE)

        if question_match:
            question = question_match.group(1).strip()
            answer = normalize_answer(answer_match.group(1)) if answer_match else ""
            topic = topic_match.group(1).strip() if topic_match else "Imported"

            questions.append(
                {
                    "id": make_question_id(),
                    "topic": topic,
                    "question": question,
                    "answer": answer,
                    "explanation": "",
                    "source": path.name,
                    "created_at": now_string(),
                }
            )

    # Fallback: each line with ? or final period as a question without answer.
    if not questions:
        for line in text.splitlines():
            line = line.strip()

            if len(line) > 20 and ("?" in line or line.endswith(".")):
                questions.append(
                    {
                        "id": make_question_id(),
                        "topic": "Imported",
                        "question": line,
                        "answer": "",
                        "explanation": "",
                        "source": path.name,
                        "created_at": now_string(),
                    }
                )

    return questions


def read_pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except Exception:
        try:
            from PyPDF2 import PdfReader
        except Exception:
            return ""

    try:
        reader = PdfReader(str(path))
        chunks = []
        for page in reader.pages:
            try:
                chunks.append(page.extract_text() or "")
            except Exception:
                pass
        return "\n".join(chunks)
    except Exception:
        return ""


def parse_pdf_questions(path: Path) -> list[dict]:
    text = read_pdf_text(path)

    if not text:
        return []

    temp_path = IMPORT_DIR / f"{path.stem}_extracted.txt"
    temp_path.write_text(text, encoding="utf-8")
    return parse_text_questions(temp_path)


def import_file(path: str, original_name: str | None = None) -> dict:
    ensure_import_dir()
    source_path = Path(path)
    display_name = original_name or source_path.name
    suffix = source_path.suffix.lower()

    if suffix == ".csv":
        questions = parse_csv_questions(source_path)
    elif suffix in {".txt", ".md"}:
        questions = parse_text_questions(source_path)
    elif suffix == ".json":
        with source_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        questions = data if isinstance(data, list) else data.get("questions", [])
    elif suffix == ".pdf":
        questions = parse_pdf_questions(source_path)
    else:
        questions = []

    existing = load_imported_questions()
    existing.extend(questions)
    save_imported_questions(existing)

    record_event(
        event_type="material_imported",
        source="import",
        title=display_name,
        payload={"question_count": len(questions), "suffix": suffix},
    )

    return {
        "source": display_name,
        "question_count": len(questions),
        "total_imported_questions": len(existing),
        "supported": suffix in {".csv", ".txt", ".md", ".json", ".pdf"},
        "note": "PDF import requires pypdf or PyPDF2 installed." if suffix == ".pdf" and not questions else "",
    }


def import_summary() -> dict:
    questions = load_imported_questions()
    topics = {}

    for question in questions:
        topic = question.get("topic", "Imported")
        topics[topic] = topics.get(topic, 0) + 1

    return {
        "total_questions": len(questions),
        "topics": topics,
        "path": str(QUESTION_BANK_PATH),
    }


def clear_imported_questions() -> dict:
    save_imported_questions([])
    record_event(
        event_type="imported_questions_cleared",
        source="import",
        title="Imported questions cleared",
        payload={},
    )
    return import_summary()
