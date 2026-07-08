import importlib
import os
import socket
import urllib.request
from pathlib import Path

from italian_agents.app_version import version_info
from italian_agents.config import OUTPUT_DIR
from italian_agents.database import database_health
from italian_agents.error_log import error_summary


PROJECT_ROOT = Path.cwd()


CORE_MODULES = [
    "italian_agents.api_server",
    "italian_agents.tutor_core",
    "italian_agents.database",
    "italian_agents.backup_manager",
    "italian_agents.knowledge_base",
    "italian_agents.vector_knowledge",
    "italian_agents.road_sign_trainer",
    "italian_agents.pronunciation_trainer",
    "italian_agents.scenario_game",
    "italian_agents.visual_charts",
]


CORE_FILES = [
    "pyproject.toml",
    "run_secure_tutor.ps1",
    "src/italian_agents/api_server.py",
    "frontend/mobile/index.html",
    "frontend/mobile/service-worker.js",
]


def check_imports() -> list[dict]:
    results = []
    for module in CORE_MODULES:
        try:
            importlib.import_module(module)
            results.append({"name": module, "ok": True, "message": "import ok"})
        except Exception as error:
            results.append({"name": module, "ok": False, "message": str(error)})
    return results


def check_files() -> list[dict]:
    results = []
    for rel in CORE_FILES:
        path = PROJECT_ROOT / rel
        results.append({"path": rel, "ok": path.exists(), "message": "found" if path.exists() else "missing"})
    return results


def check_ollama(timeout: int = 2) -> dict:
    host = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    try:
        with urllib.request.urlopen(f"{host}/api/tags", timeout=timeout) as response:
            return {"ok": True, "host": host, "status": response.status}
    except Exception as error:
        return {"ok": False, "host": host, "message": str(error)}


def check_port(host: str = "127.0.0.1", port: int = 8443) -> dict:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(1.0)
    try:
        result = sock.connect_ex((host, port))
        return {"ok": result == 0, "host": host, "port": port, "message": "open" if result == 0 else "not open"}
    finally:
        sock.close()


def run_self_test() -> dict:
    imports = check_imports()
    files = check_files()
    ollama = check_ollama()
    db = database_health()
    errors = error_summary(limit=8)

    ok = (
        all(item["ok"] for item in imports)
        and all(item["ok"] for item in files)
        and bool(db.get("ok"))
    )

    return {
        "ok": ok,
        "version": version_info(),
        "imports": imports,
        "files": files,
        "ollama": ollama,
        "https_port": check_port(),
        "database": db,
        "errors": errors,
        "output_dir": str(OUTPUT_DIR),
    }
