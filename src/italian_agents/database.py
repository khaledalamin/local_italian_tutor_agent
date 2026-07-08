import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from italian_agents.config import OUTPUT_DIR


DB_PATH = OUTPUT_DIR / "local_tutor.db"


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_connection() -> sqlite3.Connection:
    OUTPUT_DIR.mkdir(exist_ok=True)
    connection = sqlite3.connect(str(DB_PATH))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL;")
    connection.execute("PRAGMA foreign_keys=ON;")
    return connection


def initialize_database() -> None:
    with get_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS app_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'app',
                title TEXT NOT NULL DEFAULT '',
                payload_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS daily_progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                day TEXT NOT NULL,
                category TEXT NOT NULL,
                metric TEXT NOT NULL,
                value REAL NOT NULL DEFAULT 0,
                payload_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS backup_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                backup_name TEXT NOT NULL,
                backup_path TEXT NOT NULL,
                size_bytes INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_app_events_type_created
            ON app_events(event_type, created_at);

            CREATE INDEX IF NOT EXISTS idx_app_events_source_created
            ON app_events(source, created_at);

            CREATE INDEX IF NOT EXISTS idx_daily_progress_day
            ON daily_progress(day);

            CREATE INDEX IF NOT EXISTS idx_backup_history_created
            ON backup_history(created_at);
            """
        )


def json_dumps(data: Any) -> str:
    try:
        return json.dumps(data, ensure_ascii=False)
    except Exception:
        return json.dumps({"unserializable": str(data)}, ensure_ascii=False)


def record_event(
    event_type: str,
    source: str = "app",
    title: str = "",
    payload: dict | list | str | None = None,
) -> int:
    initialize_database()

    if payload is None:
        payload = {}

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO app_events(event_type, source, title, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                str(event_type),
                str(source),
                str(title or ""),
                json_dumps(payload),
                now_string(),
            ),
        )
        return int(cursor.lastrowid)


def record_daily_metric(
    day: str,
    category: str,
    metric: str,
    value: float,
    payload: dict | None = None,
) -> int:
    initialize_database()

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO daily_progress(day, category, metric, value, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                str(day),
                str(category),
                str(metric),
                float(value),
                json_dumps(payload or {}),
                now_string(),
            ),
        )
        return int(cursor.lastrowid)


def record_backup(backup_name: str, backup_path: str, size_bytes: int) -> int:
    initialize_database()

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO backup_history(backup_name, backup_path, size_bytes, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                str(backup_name),
                str(backup_path),
                int(size_bytes or 0),
                now_string(),
            ),
        )
        return int(cursor.lastrowid)


def row_to_dict(row: sqlite3.Row) -> dict:
    result = dict(row)

    if "payload_json" in result:
        try:
            result["payload"] = json.loads(result.get("payload_json") or "{}")
        except Exception:
            result["payload"] = {}
        result.pop("payload_json", None)

    return result


def recent_events(limit: int = 50) -> list[dict]:
    initialize_database()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM app_events
            ORDER BY id DESC
            LIMIT ?
            """,
            (int(limit),),
        ).fetchall()

    return [row_to_dict(row) for row in rows]


def recent_backups(limit: int = 20) -> list[dict]:
    initialize_database()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM backup_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (int(limit),),
        ).fetchall()

    return [row_to_dict(row) for row in rows]


def database_health() -> dict:
    initialize_database()

    with get_connection() as connection:
        tables = {}
        for table in ["app_events", "daily_progress", "backup_history"]:
            count = connection.execute(f"SELECT COUNT(*) AS count FROM {table}").fetchone()["count"]
            tables[table] = int(count)

        pragma_integrity = connection.execute("PRAGMA integrity_check;").fetchone()[0]
        journal_mode = connection.execute("PRAGMA journal_mode;").fetchone()[0]
        page_count = connection.execute("PRAGMA page_count;").fetchone()[0]
        page_size = connection.execute("PRAGMA page_size;").fetchone()[0]

    db_exists = DB_PATH.exists()
    db_size = DB_PATH.stat().st_size if db_exists else 0

    return {
        "ok": pragma_integrity == "ok",
        "path": str(DB_PATH),
        "exists": db_exists,
        "size_bytes": db_size,
        "integrity_check": pragma_integrity,
        "journal_mode": journal_mode,
        "estimated_pages_bytes": int(page_count) * int(page_size),
        "tables": tables,
        "updated_at": now_string(),
    }


def compact_database() -> dict:
    initialize_database()

    before_size = DB_PATH.stat().st_size if DB_PATH.exists() else 0

    with get_connection() as connection:
        connection.execute("VACUUM;")

    after_size = DB_PATH.stat().st_size if DB_PATH.exists() else 0

    record_event(
        event_type="database_compact",
        source="database",
        title="Database compacted",
        payload={"before_size": before_size, "after_size": after_size},
    )

    return {
        "before_size": before_size,
        "after_size": after_size,
        "saved_bytes": before_size - after_size,
    }


def export_events_json() -> str:
    initialize_database()
    export_path = OUTPUT_DIR / "database_events_export.json"

    data = {
        "exported_at": now_string(),
        "health": database_health(),
        "recent_events": recent_events(limit=10000),
        "recent_backups": recent_backups(limit=10000),
    }

    with export_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    record_event(
        event_type="database_export",
        source="database",
        title="Database events exported",
        payload={"export_path": str(export_path)},
    )

    return str(export_path)
