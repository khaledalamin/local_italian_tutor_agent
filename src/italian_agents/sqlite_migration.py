import json

from italian_agents.database import get_connection, initialize_database, record_event
from italian_agents.vocabulary_store import list_cards
from italian_agents.grammar_store import list_mistakes
from italian_agents.patente_exam_store import exam_history
from italian_agents.road_sign_trainer import load_cards as road_sign_cards
from italian_agents.knowledge_base import load_json, DOCS_PATH, CHUNKS_PATH


def create_extended_tables() -> None:
    initialize_database()

    with get_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS tutor_entities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_type TEXT NOT NULL,
                entity_key TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT '',
                payload_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL,
                UNIQUE(entity_type, entity_key)
            );

            CREATE INDEX IF NOT EXISTS idx_tutor_entities_type
            ON tutor_entities(entity_type);

            CREATE TABLE IF NOT EXISTS tutor_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_tutor_messages_session
            ON tutor_messages(session_id);
            """
        )


def upsert_entity(entity_type: str, entity_key: str, title: str, payload: dict, updated_at: str = "") -> None:
    import datetime
    updated_at = updated_at or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO tutor_entities(entity_type, entity_key, title, payload_json, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(entity_type, entity_key)
            DO UPDATE SET
                title=excluded.title,
                payload_json=excluded.payload_json,
                updated_at=excluded.updated_at
            """,
            (
                entity_type,
                str(entity_key),
                str(title or ""),
                json.dumps(payload, ensure_ascii=False),
                updated_at,
            ),
        )


def migrate_to_sqlite() -> dict:
    create_extended_tables()

    counts = {
        "vocabulary": 0,
        "grammar": 0,
        "patente_exams": 0,
        "road_signs": 0,
        "knowledge_docs": 0,
        "knowledge_chunks": 0,
    }

    for card in list_cards(include_suspended=True):
        upsert_entity("vocabulary", card.get("id", card.get("word", "")), card.get("word", ""), card, card.get("updated_at", ""))
        counts["vocabulary"] += 1

    for mistake in list_mistakes(include_done=True):
        upsert_entity("grammar", mistake.get("id", ""), mistake.get("category", ""), mistake, mistake.get("updated_at", ""))
        counts["grammar"] += 1

    for exam in exam_history(limit=1000):
        upsert_entity("patente_exam", exam.get("id", ""), exam.get("id", ""), exam, exam.get("completed_at", ""))
        counts["patente_exams"] += 1

    for card in road_sign_cards():
        upsert_entity("road_sign", card.get("id", ""), card.get("name", ""), card, card.get("created_at", ""))
        counts["road_signs"] += 1

    for doc in load_json(DOCS_PATH, []):
        upsert_entity("knowledge_doc", doc.get("id", ""), doc.get("title", ""), doc, doc.get("created_at", ""))
        counts["knowledge_docs"] += 1

    for chunk in load_json(CHUNKS_PATH, []):
        upsert_entity("knowledge_chunk", chunk.get("id", ""), chunk.get("title", ""), {k: v for k, v in chunk.items() if k != "tokens"}, chunk.get("created_at", ""))
        counts["knowledge_chunks"] += 1

    record_event(
        event_type="sqlite_full_migration",
        source="migration",
        title="JSON data mirrored into SQLite",
        payload=counts,
    )

    return {"ok": True, "counts": counts}


def migration_status() -> dict:
    create_extended_tables()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT entity_type, COUNT(*) AS count
            FROM tutor_entities
            GROUP BY entity_type
            ORDER BY entity_type
            """
        ).fetchall()

    return {
        "tables_ready": True,
        "entity_counts": {row["entity_type"]: int(row["count"]) for row in rows},
    }
