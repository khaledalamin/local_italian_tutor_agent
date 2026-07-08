import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

from italian_agents.config import OUTPUT_DIR
from italian_agents.database import record_backup, record_event, recent_backups, database_health


PROJECT_ROOT = Path.cwd()
BACKUP_DIR = OUTPUT_DIR / "backups"


def now_stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def safe_relative(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT)).replace("\\", "/")
    except Exception:
        return path.name


def should_skip(path: Path) -> bool:
    parts = set(path.parts)

    skip_dirs = {
        ".venv",
        "__pycache__",
        ".git",
        ".mypy_cache",
        ".pytest_cache",
        "node_modules",
    }

    if parts.intersection(skip_dirs):
        return True

    lower = path.name.lower()

    if lower.endswith((".pyc", ".pyo", ".tmp", ".log")):
        return True

    if lower.startswith("italian_tutor_backup_") and lower.endswith(".zip"):
        return True

    return False


def collect_backup_files(include_audio: bool = False) -> list[Path]:
    candidates = []

    include_roots = [
        PROJECT_ROOT / "src",
        PROJECT_ROOT / "frontend",
        PROJECT_ROOT / "tools",
        PROJECT_ROOT / "outputs",
        PROJECT_ROOT / "run_secure_tutor.ps1",
        PROJECT_ROOT / "pyproject.toml",
        PROJECT_ROOT / "uv.lock",
        PROJECT_ROOT / ".gitignore",
    ]

    for root in include_roots:
        if not root.exists():
            continue

        if root.is_file():
            if not should_skip(root):
                candidates.append(root)
            continue

        for path in root.rglob("*"):
            if path.is_file() and not should_skip(path):
                if not include_audio and "outputs" in path.parts and "audio" in path.parts:
                    continue
                candidates.append(path)

    return sorted(set(candidates))


def create_backup(include_audio: bool = False) -> dict:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    backup_name = f"italian_tutor_backup_{now_stamp()}.zip"
    backup_path = BACKUP_DIR / backup_name
    files = collect_backup_files(include_audio=include_audio)

    manifest = {
        "backup_name": backup_name,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "project_root": str(PROJECT_ROOT),
        "include_audio": include_audio,
        "files": [safe_relative(path) for path in files],
        "database_health": database_health(),
    }

    with zipfile.ZipFile(backup_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file_path in files:
            archive.write(file_path, safe_relative(file_path))

        archive.writestr(
            "backup_manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2),
        )

    size_bytes = backup_path.stat().st_size
    record_backup(backup_name, str(backup_path), size_bytes)
    record_event(
        event_type="backup_created",
        source="backup",
        title=backup_name,
        payload={
            "backup_path": str(backup_path),
            "size_bytes": size_bytes,
            "include_audio": include_audio,
            "file_count": len(files),
        },
    )

    return {
        "backup_name": backup_name,
        "backup_path": str(backup_path),
        "size_bytes": size_bytes,
        "file_count": len(files),
        "include_audio": include_audio,
    }


def list_backups() -> list[dict]:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    backups = []

    for path in sorted(BACKUP_DIR.glob("italian_tutor_backup_*.zip"), reverse=True):
        backups.append(
            {
                "backup_name": path.name,
                "backup_path": str(path),
                "size_bytes": path.stat().st_size,
                "created_at": datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    if not backups:
        return recent_backups()

    return backups


def get_backup_path(backup_name: str) -> Path:
    safe_name = Path(str(backup_name)).name

    if safe_name != backup_name:
        raise ValueError("Invalid backup name.")

    if not safe_name.startswith("italian_tutor_backup_") or not safe_name.endswith(".zip"):
        raise ValueError("Invalid backup filename.")

    path = BACKUP_DIR / safe_name

    if not path.exists():
        raise FileNotFoundError("Backup not found.")

    return path


def restore_backup(backup_name: str, restore_outputs_only: bool = True) -> dict:
    backup_path = get_backup_path(backup_name)

    restored = []
    skipped = []

    with zipfile.ZipFile(backup_path, "r") as archive:
        names = archive.namelist()

        for name in names:
            if name.endswith("/") or name == "backup_manifest.json":
                continue

            normalized = name.replace("\\", "/")

            if restore_outputs_only and not normalized.startswith("outputs/"):
                skipped.append(normalized)
                continue

            if normalized.startswith("../") or "/../" in normalized:
                skipped.append(normalized)
                continue

            target_path = PROJECT_ROOT / normalized
            target_path.parent.mkdir(parents=True, exist_ok=True)

            with archive.open(name) as source, target_path.open("wb") as target:
                shutil.copyfileobj(source, target)

            restored.append(normalized)

    record_event(
        event_type="backup_restored",
        source="backup",
        title=backup_name,
        payload={
            "backup_name": backup_name,
            "restore_outputs_only": restore_outputs_only,
            "restored_count": len(restored),
            "skipped_count": len(skipped),
        },
    )

    return {
        "backup_name": backup_name,
        "restore_outputs_only": restore_outputs_only,
        "restored_count": len(restored),
        "skipped_count": len(skipped),
        "restored_preview": restored[:30],
        "skipped_preview": skipped[:30],
    }


def export_user_data() -> dict:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    export_name = f"italian_tutor_user_data_export_{now_stamp()}.zip"
    export_path = BACKUP_DIR / export_name

    files = []
    for root in [PROJECT_ROOT / "outputs"]:
        if root.exists():
            for path in root.rglob("*"):
                if path.is_file() and not should_skip(path):
                    if "audio" in path.parts:
                        continue
                    files.append(path)

    with zipfile.ZipFile(export_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            archive.write(path, safe_relative(path))

        archive.writestr(
            "export_manifest.json",
            json.dumps(
                {
                    "export_name": export_name,
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "file_count": len(files),
                },
                ensure_ascii=False,
                indent=2,
            ),
        )

    size_bytes = export_path.stat().st_size
    record_event(
        event_type="user_data_exported",
        source="backup",
        title=export_name,
        payload={
            "export_path": str(export_path),
            "size_bytes": size_bytes,
            "file_count": len(files),
        },
    )

    return {
        "export_name": export_name,
        "export_path": str(export_path),
        "size_bytes": size_bytes,
        "file_count": len(files),
    }
