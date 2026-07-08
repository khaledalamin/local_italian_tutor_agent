import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from fastapi import FastAPI, UploadFile, File, Request, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, FileResponse
from starlette.responses import JSONResponse
from pydantic import BaseModel, Field

from italian_agents.config import OUTPUT_DIR
from italian_agents.memory_store import default_memory, load_memory, save_memory, memory_to_display, memory_summary_cards
from italian_agents.settings_store import load_settings, save_settings
from italian_agents.tutor_core import chat_turn, start_daily_coach, practice_weak_point, reset_chat
from italian_agents.speech_engine import transcribe_audio
from italian_agents.reports import create_session_report
from italian_agents.diagnostics import run_diagnostics, test_ollama_generation, test_piper_voice
from italian_agents.session_store import create_session, save_session, load_session, delete_session, list_sessions, export_session_markdown
from italian_agents.vocabulary_store import (
    add_or_update_card,
    delete_card,
    due_cards,
    export_vocabulary_csv,
    list_cards,
    review_card,
    sync_vocabulary_from_memory,
    vocabulary_summary,
    vocabulary_to_markdown,
)
from italian_agents.patente_coach import make_lesson, make_quiz, check_answer, explain_question, patente_dashboard, get_topics
from italian_agents.master_learning_engine import get_master_dashboard, complete_task, regenerate_plan, reset_plan
from italian_agents.database import (
    initialize_database,
    database_health,
    compact_database,
    recent_events,
    export_events_json,
    record_event,
)
from italian_agents.backup_manager import (
    create_backup,
    list_backups,
    restore_backup,
    export_user_data,
    get_backup_path,
)

from italian_agents.grammar_store import (
    add_mistake,
    delete_mistake,
    due_mistakes,
    grammar_summary,
    list_mistakes,
    review_mistake,
    grammar_review_prompt,
)
from italian_agents.grammar_analyzer import analyze_and_store_grammar
from italian_agents.patente_exam import start_exam, answer_exam, cancel_exam, exam_dashboard
from italian_agents.import_manager import import_file, import_summary, clear_imported_questions
from italian_agents.analytics_engine import analytics_dashboard, analytics_text_report
from italian_agents.performance_cache import cached_call, cache_info, clear_cache

from italian_agents.knowledge_base import (
    add_file_to_knowledge,
    add_text_to_knowledge,
    answer_context_for_query,
    clear_knowledge,
    knowledge_summary,
    search_knowledge,
)
from italian_agents.smart_session import build_smart_session, smart_session_summary
from italian_agents.road_sign_trainer import (
    add_sign_card,
    answer_sign_quiz,
    make_sign_quiz,
    road_sign_dashboard,
)
from italian_agents.learning_journey import journey_dashboard
from italian_agents.weekly_report import create_weekly_report

from italian_agents.vector_knowledge import (
    rebuild_vector_index,
    vector_answer_context,
    vector_search,
    vector_summary,
    DEFAULT_EMBED_MODEL,
)
from italian_agents.road_sign_image_trainer import (
    add_road_sign_with_image,
    get_image_path,
)
from italian_agents.ocr_import import extract_upload
from italian_agents.pronunciation_trainer import pronunciation_check, shadowing_prompt
from italian_agents.scenario_game import list_scenarios, start_scenario, evaluate_turn
from italian_agents.visual_charts import charts_dashboard
from italian_agents.sqlite_migration import migrate_to_sqlite, migration_status

from italian_agents.app_version import version_info
from italian_agents.error_log import error_summary, clear_errors, log_error
from italian_agents.self_test import run_self_test
from italian_agents.onboarding_store import load_onboarding, save_onboarding, reset_onboarding, onboarding_plan
from italian_agents.user_profile_store import list_profiles, create_profile, switch_profile, current_profile
from italian_agents.portfolio_export import create_portfolio_readme, create_demo_script


app = FastAPI(
    title="Local Intelligent Italian Tutor API",
    description="Private local Italian tutor API with voice, memory, sessions, vocabulary review, Patente B coach, master learning plan, SQLite, backups, grammar tracking, exam simulator, imports, analytics, and packaging helpers, UX polish, speed, Windows stability patch, HTTP smoke tests, QA hardening, onboarding, portfolio export, and installer-ready product tools.",
    version="0.38.2",
)

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ITALIAN_TUTOR_ALLOWED_ORIGINS",
        "http://localhost:8000,http://127.0.0.1:8000,https://localhost:8443,https://127.0.0.1:8443",
    ).split(",")
    if origin.strip()
]

API_TOKEN = os.getenv("ITALIAN_TUTOR_TOKEN", "").strip()

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-App-Token"],
)

PUBLIC_EXACT_PATHS = {"/", "/health", "/docs", "/openapi.json", "/redoc", "/mobile", "/favicon.ico"}
PUBLIC_PREFIXES = ("/app",)


@app.on_event("startup")
def startup_event():
    initialize_database()
    record_event(
        event_type="server_start",
        source="api",
        title="Server started",
        payload={"version": "0.38.2"},
    )


@app.middleware("http")
async def local_api_token_guard(request: Request, call_next):
    path = request.url.path
    is_public_exact = path in PUBLIC_EXACT_PATHS
    is_public_prefix = any(path.startswith(prefix) for prefix in PUBLIC_PREFIXES)

    if API_TOKEN and not is_public_exact and not is_public_prefix:
        incoming_token = request.headers.get("X-App-Token", "")
        if incoming_token != API_TOKEN:
            return JSONResponse(
                status_code=401,
                content={"ok": False, "message": "Missing or invalid X-App-Token.", "data": {}},
            )

    return await call_next(request)


OUTPUT_DIR.mkdir(exist_ok=True)
AUDIO_DIR = OUTPUT_DIR / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

FRONTEND_DIR = Path("frontend") / "mobile"
if FRONTEND_DIR.exists():
    app.mount("/app", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="mobile_app")


@app.get("/mobile")
def mobile_redirect():
    return RedirectResponse(url="/app/")


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = Field(default_factory=list)
    mode: str = "normal"
    level: str = "auto"
    topic: str = ""
    temperature: float = 0.22
    max_tokens: int = 190
    voice_enabled: bool = True
    piper_length_scale: float = 1.35
    voice_length: str = "medium"
    memory_interval: int = 4
    fast_mode: bool = True



class ChatTextRequest(BaseModel):
    message: str
    history: list[ChatMessage] = Field(default_factory=list)
    mode: str = "normal"
    level: str = "auto"
    topic: str = ""
    temperature: float = 0.18
    max_tokens: int = 160
    memory_interval: int = 4
    fast_mode: bool = True


class CoachRequest(BaseModel):
    history: list[ChatMessage] = Field(default_factory=list)
    level: str = "auto"
    topic: str = ""
    temperature: float = 0.22
    max_tokens: int = 190
    voice_enabled: bool = True
    piper_length_scale: float = 1.35
    voice_length: str = "medium"
    memory_interval: int = 4
    fast_mode: bool = True


class SettingsRequest(BaseModel):
    mode: str = "normal"
    level: str = "auto"
    topic: str = ""
    temperature: float = 0.22
    max_tokens: int = 190
    memory_interval: int = 4
    voice_enabled: bool = True
    voice_length: str = "medium"
    piper_length_scale: float = 1.35
    fast_mode: bool = True


class SessionCreateRequest(BaseModel):
    title: str | None = None


class SessionSaveRequest(BaseModel):
    session_id: str
    title: str | None = None
    history: list[ChatMessage] = Field(default_factory=list)


class SessionIdRequest(BaseModel):
    session_id: str


class VocabularyAddRequest(BaseModel):
    word: str
    meaning: str = ""
    example: str = ""
    source: str = "manual"


class VocabularyReviewRequest(BaseModel):
    card_id: str
    rating: str


class VocabularyDeleteRequest(BaseModel):
    card_id: str


class PatenteTopicRequest(BaseModel):
    topic: str = "Precedenza e incroci"
    language_mode: str = "simple"


class PatenteAnswerRequest(BaseModel):
    question_id: str
    answer: str


class PatenteExplainRequest(BaseModel):
    question: str
    topic: str = "Generale"


class MasterTaskRequest(BaseModel):
    task_id: str


class BackupCreateRequest(BaseModel):
    include_audio: bool = False


class BackupRestoreRequest(BaseModel):
    backup_name: str
    restore_outputs_only: bool = True



class GrammarAnalyzeRequest(BaseModel):
    message: str
    assistant_message: str = ""
    level: str = "auto"


class GrammarAddRequest(BaseModel):
    wrong_sentence: str
    corrected_sentence: str = ""
    category: str = "general grammar"
    explanation: str = ""
    severity: str = "medium"


class GrammarReviewRequest(BaseModel):
    mistake_id: str
    rating: str


class GrammarDeleteRequest(BaseModel):
    mistake_id: str


class ExamStartRequest(BaseModel):
    count: int = 30
    duration_minutes: int = 20
    max_errors: int = 3


class ExamAnswerRequest(BaseModel):
    question_id: str
    answer: str


class VoiceConversationRequest(BaseModel):
    message: str
    history: list[ChatMessage] = Field(default_factory=list)
    topic: str = "daily Italian conversation"
    level: str = "auto"
    voice_enabled: bool = True



class KnowledgeTextRequest(BaseModel):
    title: str
    text: str
    source: str = "manual"
    tags: list[str] = Field(default_factory=list)


class KnowledgeSearchRequest(BaseModel):
    query: str
    limit: int = 5


class KnowledgeAnswerRequest(BaseModel):
    question: str
    history: list[ChatMessage] = Field(default_factory=list)
    level: str = "auto"
    voice_enabled: bool = False


class SmartSessionRequest(BaseModel):
    topic: str = "daily Italian and Patente practice"


class SmartSessionSummaryRequest(BaseModel):
    session: dict
    completed_step_ids: list[str] = Field(default_factory=list)


class RoadSignAddRequest(BaseModel):
    name: str
    category: str = "general"
    meaning_it: str = ""
    meaning_en: str = ""
    driver_action: str = ""
    image_path: str = ""


class RoadSignAnswerRequest(BaseModel):
    card_id: str
    answer: str



class VectorRebuildRequest(BaseModel):
    model: str = DEFAULT_EMBED_MODEL
    limit: int | None = None


class VectorSearchRequest(BaseModel):
    query: str
    limit: int = 5
    model: str = DEFAULT_EMBED_MODEL


class VectorAnswerRequest(BaseModel):
    question: str
    history: list[ChatMessage] = Field(default_factory=list)
    level: str = "auto"
    voice_enabled: bool = False
    model: str = DEFAULT_EMBED_MODEL


class PronunciationRequest(BaseModel):
    expected_sentence: str
    transcript: str


class ScenarioStartRequest(BaseModel):
    scenario_id: str = "cafe"
    level: str = "A1"


class ScenarioTurnRequest(BaseModel):
    session: dict
    message: str



class OnboardingRequest(BaseModel):
    completed: bool = True
    goals: list[str] = Field(default_factory=lambda: ["Italian", "Patente"])
    daily_minutes: int = 15
    italian_level: str = "auto"
    english_explanations: bool = True
    voice_enabled: bool = True
    preferred_mode: str = "mixed"
    notes: str = ""


class ProfileCreateRequest(BaseModel):
    name: str
    email: str = ""
    notes: str = ""


class ProfileSwitchRequest(BaseModel):
    profile_id: str


class ManualErrorRequest(BaseModel):
    area: str = "manual"
    message: str


class ApiResponse(BaseModel):
    ok: bool
    message: str = ""
    data: dict[str, Any] = Field(default_factory=dict)


def history_to_dicts(history: list[ChatMessage]) -> list[dict]:
    return [{"role": item.role, "content": item.content} for item in history]


def model_to_dict(model: BaseModel) -> dict:
    if hasattr(model, "model_dump"):
        return model.model_dump()
    return model.dict()


def audio_path_to_url(audio_path: str | None) -> str | None:
    if not audio_path:
        return None

    path = Path(audio_path)
    if not path.exists():
        return None

    return f"/secure-audio/{path.name}"


def safe_vocabulary_summary() -> dict:
    try:
        return vocabulary_summary()
    except Exception as error:
        return {"total": 0, "due": 0, "learning": 0, "review": 0, "error": str(error)}


def package_tutor_result(result: tuple) -> dict:
    updated_history, audio_path, cleared_input, memory_markdown, level_card, topic_card, weak_card, vocab_card, status = result

    return {
        "history": updated_history,
        "audio_path": audio_path,
        "audio_url": audio_path_to_url(audio_path),
        "cleared_input": cleared_input,
        "memory_markdown": memory_markdown,
        "cards": {
            "level": level_card,
            "topic": topic_card,
            "weak_points": weak_card,
            "vocabulary": vocab_card,
        },
        "status": status,
        "vocabulary_summary": safe_vocabulary_summary(),
    }


def current_memory_payload() -> dict:
    memory = load_memory()
    level_card, topic_card, weak_card, vocab_card = memory_summary_cards(memory)

    return {
        "memory": memory,
        "memory_markdown": memory_to_display(memory),
        "cards": {
            "level": level_card,
            "topic": topic_card,
            "weak_points": weak_card,
            "vocabulary": vocab_card,
        },
    }


@app.get("/")
def root():
    return {"name": "Local Intelligent Italian Tutor API", "status": "running", "docs": "/docs", "app": "/app/"}


@app.get("/health")
def health():
    return {"ok": True, "message": "API server is running.", "version": version_info(), "database": database_health()}


@app.get("/favicon.ico")
def favicon():
    icon_path = FRONTEND_DIR / "icon-192.png"
    if icon_path.exists():
        return FileResponse(str(icon_path), media_type="image/png")
    raise HTTPException(status_code=404, detail="Favicon not found.")


@app.get("/secure-image/{filename}")
def secure_image(filename: str):
    try:
        image_path = get_image_path(filename)
    except Exception as error:
        raise HTTPException(status_code=404, detail=str(error))

    suffix = image_path.suffix.lower()
    media_type = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }.get(suffix, "application/octet-stream")

    return FileResponse(path=str(image_path), media_type=media_type, filename=image_path.name)


@app.get("/secure-audio/{filename}")
def secure_audio(filename: str):
    safe_name = Path(filename).name
    if safe_name != filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")
    if not safe_name.lower().endswith((".wav", ".mp3", ".m4a", ".aac", ".webm")):
        raise HTTPException(status_code=400, detail="Unsupported audio file type.")

    audio_path = AUDIO_DIR / safe_name
    resolved_audio = audio_path.resolve()
    resolved_dir = AUDIO_DIR.resolve()

    if not str(resolved_audio).startswith(str(resolved_dir)):
        raise HTTPException(status_code=400, detail="Invalid audio path.")
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail="Audio file not found.")

    return FileResponse(path=str(audio_path), media_type="audio/wav", filename=safe_name)


@app.get("/dashboard/quick")
def api_dashboard_quick():
    def build_dashboard():
        memory_payload = current_memory_payload()
        progress = {
            "vocabulary": safe_vocabulary_summary(),
            "patente": patente_dashboard().get("summary", {}),
            "sessions": {"count": len(list_sessions())},
            "master": get_master_dashboard().get("summary", {}),
            "grammar": grammar_summary(),
            "exam": exam_dashboard().get("summary", {}),
            "analytics": analytics_dashboard().get("readiness", {}),
            "journey": journey_dashboard(),
            "knowledge": knowledge_summary(),
            "road_signs": road_sign_dashboard(),
            "vector": vector_summary(),
            "migration": migration_status(),
            "database": database_health(),
        }
        return {
            "memory": {
                "cards": memory_payload.get("cards", {}),
                "memory_markdown": memory_payload.get("memory_markdown", ""),
            },
            "progress": progress,
            "master": get_master_dashboard(),
            "cache": cache_info(),
        }

    return ApiResponse(
        ok=True,
        message="Quick dashboard loaded.",
        data=cached_call("dashboard_quick", 12, build_dashboard),
    )


@app.post("/dashboard/refresh")
def api_dashboard_refresh():
    clear_cache("dashboard")
    return api_dashboard_quick()


@app.post("/chat-text")
def chat_text(request: ChatTextRequest):
    result = chat_turn(
        user_message=request.message,
        history=history_to_dicts(request.history),
        mode=request.mode,
        level=request.level,
        topic=request.topic,
        temperature=request.temperature,
        max_tokens=request.max_tokens,
        voice_enabled=False,
        piper_length_scale=1.35,
        voice_length="short",
        memory_interval=request.memory_interval,
        fast_mode=request.fast_mode,
    )
    record_event(
        "chat_text_turn",
        "chat",
        request.mode,
        {"message_chars": len(request.message or ""), "history_len": len(request.history)},
    )
    clear_cache("dashboard")
    return ApiResponse(ok=True, message="Text response generated.", data=package_tutor_result(result))


@app.get("/performance/cache")
def api_performance_cache():
    return ApiResponse(ok=True, message="Performance cache loaded.", data={"cache": cache_info()})


@app.post("/performance/cache/clear")
def api_performance_cache_clear():
    removed = clear_cache()
    return ApiResponse(ok=True, message="Performance cache cleared.", data={"removed": removed})


@app.get("/memory")
def get_memory():
    return ApiResponse(ok=True, message="Memory loaded.", data=current_memory_payload())


@app.post("/memory/reset")
def reset_memory():
    memory = default_memory()
    save_memory(memory)
    record_event("memory_reset", "memory", "Memory reset", {})
    return ApiResponse(ok=True, message="Memory reset.", data=current_memory_payload())


@app.get("/settings")
def get_settings():
    return ApiResponse(ok=True, message="Settings loaded.", data={"settings": load_settings()})


@app.post("/settings")
def update_settings(request: SettingsRequest):
    settings = model_to_dict(request)
    save_settings(settings)
    clear_cache("dashboard")
    record_event("settings_saved", "settings", "Settings saved", settings)
    return ApiResponse(ok=True, message="Settings saved.", data={"settings": settings})


@app.post("/chat")
def chat(request: ChatRequest):
    result = chat_turn(
        user_message=request.message,
        history=history_to_dicts(request.history),
        mode=request.mode,
        level=request.level,
        topic=request.topic,
        temperature=request.temperature,
        max_tokens=request.max_tokens,
        voice_enabled=request.voice_enabled,
        piper_length_scale=request.piper_length_scale,
        voice_length=request.voice_length,
        memory_interval=request.memory_interval,
        fast_mode=request.fast_mode,
    )
    clear_cache("dashboard")
    record_event(
        "chat_turn",
        "chat",
        request.mode,
        {"message_chars": len(request.message or ""), "history_len": len(request.history)},
    )
    return ApiResponse(ok=True, message="Chat response generated.", data=package_tutor_result(result))


@app.post("/daily-coach")
def daily_coach(request: CoachRequest):
    result = start_daily_coach(
        history=history_to_dicts(request.history),
        level=request.level,
        topic=request.topic,
        temperature=request.temperature,
        max_tokens=request.max_tokens,
        voice_enabled=request.voice_enabled,
        piper_length_scale=request.piper_length_scale,
        voice_length=request.voice_length,
        memory_interval=request.memory_interval,
        fast_mode=request.fast_mode,
    )
    record_event("daily_coach", "chat", "Daily Coach", {"history_len": len(request.history)})
    return ApiResponse(ok=True, message="Daily Coach response generated.", data=package_tutor_result(result))


@app.post("/weak-point")
def weak_point(request: CoachRequest):
    result = practice_weak_point(
        history=history_to_dicts(request.history),
        level=request.level,
        topic=request.topic,
        temperature=request.temperature,
        max_tokens=request.max_tokens,
        voice_enabled=request.voice_enabled,
        piper_length_scale=request.piper_length_scale,
        voice_length=request.voice_length,
        memory_interval=request.memory_interval,
        fast_mode=request.fast_mode,
    )
    record_event("weak_point_practice", "chat", "Weak Point", {"history_len": len(request.history)})
    return ApiResponse(ok=True, message="Weak-point practice generated.", data=package_tutor_result(result))


@app.post("/reset-chat")
def api_reset_chat():
    record_event("chat_reset", "chat", "Chat reset", {})
    return ApiResponse(ok=True, message="Chat reset.", data=package_tutor_result(reset_chat()))


@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...)):
    suffix = Path(file.filename or "audio.wav").suffix or ".wav"
    with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        temp_path = Path(temp_file.name)
        temp_file.write(await file.read())

    try:
        transcript = transcribe_audio(str(temp_path))
        record_event("voice_transcribed", "voice", "Audio transcribed", {"chars": len(transcript or "")})
        return ApiResponse(ok=True, message="Audio transcribed.", data={"transcript": transcript})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Transcription failed: {error}", data={})
    finally:
        try:
            temp_path.unlink(missing_ok=True)
        except Exception:
            pass


@app.post("/session-report")
def session_report(history: list[ChatMessage]):
    report = create_session_report(history_to_dicts(history))
    record_event("session_report", "sessions", "Session report created", {"history_len": len(history)})
    return ApiResponse(ok=True, message="Session report created.", data={"report": report})


@app.get("/sessions")
def api_list_sessions():
    return ApiResponse(ok=True, message="Sessions loaded.", data={"sessions": list_sessions()})


@app.post("/sessions/new")
def api_create_session(request: SessionCreateRequest):
    session = create_session(title=request.title)
    record_event("session_created", "sessions", session.get("title", ""), {"session_id": session.get("id")})
    return ApiResponse(ok=True, message="Session created.", data={"session": session})


@app.get("/sessions/{session_id}")
def api_load_session(session_id: str):
    try:
        return ApiResponse(ok=True, message="Session loaded.", data={"session": load_session(session_id)})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not load session: {error}", data={})


@app.post("/sessions/save")
def api_save_session(request: SessionSaveRequest):
    try:
        session = save_session(session_id=request.session_id, history=history_to_dicts(request.history), title=request.title)
        record_event(
            "session_saved",
            "sessions",
            session.get("title", ""),
            {"session_id": request.session_id, "message_count": len(request.history)},
        )
        return ApiResponse(ok=True, message="Session saved.", data={"session": session})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not save session: {error}", data={})


@app.post("/sessions/delete")
def api_delete_session(request: SessionIdRequest):
    try:
        deleted = delete_session(request.session_id)
        record_event("session_deleted", "sessions", request.session_id, {"deleted": deleted})
        return ApiResponse(ok=deleted, message="Session deleted." if deleted else "Session not found.", data={"deleted": deleted})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not delete session: {error}", data={})


@app.get("/sessions/{session_id}/export")
def api_export_session(session_id: str):
    try:
        return ApiResponse(ok=True, message="Session exported.", data={"markdown": export_session_markdown(session_id)})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not export session: {error}", data={})


@app.get("/vocabulary/summary")
def api_vocabulary_summary():
    return ApiResponse(ok=True, message="Vocabulary summary loaded.", data={"summary": safe_vocabulary_summary(), "markdown": vocabulary_to_markdown()})


@app.get("/vocabulary/due")
def api_vocabulary_due():
    try:
        cards = due_cards(limit=20)
        return ApiResponse(ok=True, message="Due vocabulary loaded.", data={"cards": cards, "summary": safe_vocabulary_summary()})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not load due vocabulary: {error}", data={"cards": [], "summary": safe_vocabulary_summary()})


@app.get("/vocabulary/all")
def api_vocabulary_all():
    return ApiResponse(ok=True, message="Vocabulary loaded.", data={"cards": list_cards(include_suspended=True), "summary": safe_vocabulary_summary()})


@app.post("/vocabulary/add")
def api_vocabulary_add(request: VocabularyAddRequest):
    try:
        card = add_or_update_card(word=request.word, meaning=request.meaning, example=request.example, source=request.source)
        record_event("vocabulary_added", "vocabulary", request.word, {"meaning": request.meaning, "source": request.source})
        return ApiResponse(ok=True, message="Vocabulary card saved.", data={"card": card, "summary": safe_vocabulary_summary()})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not save vocabulary card: {error}", data={})


@app.post("/vocabulary/review")
def api_vocabulary_review(request: VocabularyReviewRequest):
    try:
        card = review_card(card_id=request.card_id, rating=request.rating)
        clear_cache("dashboard")
        record_event("vocabulary_reviewed", "vocabulary", card.get("word", request.card_id), {"rating": request.rating})
        return ApiResponse(ok=True, message=f"Card reviewed as {request.rating}.", data={"card": card, "summary": safe_vocabulary_summary(), "due_cards": due_cards(limit=20)})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not review card: {error}", data={})


@app.post("/vocabulary/delete")
def api_vocabulary_delete(request: VocabularyDeleteRequest):
    try:
        deleted = delete_card(request.card_id)
        record_event("vocabulary_deleted", "vocabulary", request.card_id, {"deleted": deleted})
        return ApiResponse(ok=deleted, message="Card deleted." if deleted else "Card not found.", data={"deleted": deleted, "summary": safe_vocabulary_summary()})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not delete card: {error}", data={})


@app.post("/vocabulary/sync-memory")
def api_vocabulary_sync_memory():
    try:
        result = sync_vocabulary_from_memory()
        record_event("vocabulary_synced", "vocabulary", "Sync memory", result)
        return ApiResponse(ok=True, message="Vocabulary synced from memory.", data=result)
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not sync vocabulary from memory: {error}", data={})


@app.get("/vocabulary/export")
def api_vocabulary_export():
    try:
        path = export_vocabulary_csv()
        record_event("vocabulary_exported", "vocabulary", "Vocabulary exported", {"path": path})
        return ApiResponse(ok=True, message="Vocabulary exported.", data={"csv_path": path})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not export vocabulary: {error}", data={})


@app.get("/patente/dashboard")
def api_patente_dashboard():
    return ApiResponse(ok=True, message="Patente dashboard loaded.", data=patente_dashboard())


@app.get("/patente/topics")
def api_patente_topics():
    return ApiResponse(ok=True, message="Patente topics loaded.", data={"topics": get_topics()})


@app.post("/patente/lesson")
def api_patente_lesson(request: PatenteTopicRequest):
    record_event("patente_lesson", "patente", request.topic, {})
    return ApiResponse(ok=True, message="Patente lesson created.", data=make_lesson(topic=request.topic, language_mode=request.language_mode))


@app.post("/patente/quiz")
def api_patente_quiz(request: PatenteTopicRequest):
    record_event("patente_quiz_created", "patente", request.topic, {})
    return ApiResponse(ok=True, message="Patente quiz created.", data=make_quiz(topic=request.topic))


@app.post("/patente/answer")
def api_patente_answer(request: PatenteAnswerRequest):
    result = check_answer(question_id_value=request.question_id, answer=request.answer)
    record_event(
        "patente_answered",
        "patente",
        request.question_id,
        {"answer": request.answer, "correct": result.get("correct")},
    )
    return ApiResponse(ok=result.get("ok", False), message="Patente answer checked.", data=result)


@app.post("/patente/explain")
def api_patente_explain(request: PatenteExplainRequest):
    record_event("patente_explain", "patente", request.topic, {"question_chars": len(request.question or "")})
    return ApiResponse(ok=True, message="Patente explanation created.", data=explain_question(question=request.question, topic=request.topic))


@app.get("/master/dashboard")
def api_master_dashboard():
    return ApiResponse(ok=True, message="Master learning dashboard loaded.", data=get_master_dashboard())


@app.post("/master/task-done")
def api_master_task_done(request: MasterTaskRequest):
    try:
        return ApiResponse(ok=True, message="Task completed.", data=complete_task(request.task_id))
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not complete task: {error}", data={})


@app.post("/master/regenerate")
def api_master_regenerate():
    return ApiResponse(ok=True, message="Daily plan regenerated.", data=regenerate_plan())


@app.post("/master/reset")
def api_master_reset():
    return ApiResponse(ok=True, message="Daily plan reset.", data=reset_plan())


@app.get("/progress/summary")
def api_progress_summary():
    return ApiResponse(
        ok=True,
        message="Progress summary loaded.",
        data={
            "vocabulary": safe_vocabulary_summary(),
            "patente": patente_dashboard().get("summary", {}),
            "sessions": {"count": len(list_sessions())},
            "master": get_master_dashboard().get("summary", {}),
            "grammar": grammar_summary(),
            "exam": exam_dashboard().get("summary", {}),
            "analytics": analytics_dashboard().get("readiness", {}),
            "journey": journey_dashboard(),
            "knowledge": knowledge_summary(),
            "road_signs": road_sign_dashboard(),
            "vector": vector_summary(),
            "migration": migration_status(),
            "database": database_health(),
        },
    )


@app.get("/data/health")
def api_data_health():
    return ApiResponse(ok=True, message="Database health loaded.", data={"database": database_health()})


@app.post("/data/compact")
def api_data_compact():
    return ApiResponse(ok=True, message="Database compacted.", data={"result": compact_database(), "database": database_health()})


@app.get("/data/events")
def api_data_events():
    return ApiResponse(ok=True, message="Recent events loaded.", data={"events": recent_events(limit=80)})


@app.get("/data/export-events")
def api_data_export_events():
    try:
        path = export_events_json()
        return ApiResponse(ok=True, message="Database events exported.", data={"path": path})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not export database events: {error}", data={})


@app.get("/data/backups")
def api_data_backups():
    return ApiResponse(ok=True, message="Backups loaded.", data={"backups": list_backups()})


@app.post("/data/backup")
def api_data_backup(request: BackupCreateRequest):
    try:
        result = create_backup(include_audio=request.include_audio)
        return ApiResponse(ok=True, message="Backup created.", data={"backup": result, "backups": list_backups()})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not create backup: {error}", data={})


@app.post("/data/restore")
def api_data_restore(request: BackupRestoreRequest):
    try:
        result = restore_backup(backup_name=request.backup_name, restore_outputs_only=request.restore_outputs_only)
        return ApiResponse(ok=True, message="Backup restored.", data={"restore": result})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not restore backup: {error}", data={})


@app.get("/data/backup/{backup_name}")
def api_data_download_backup(backup_name: str):
    try:
        backup_path = get_backup_path(backup_name)
        return FileResponse(
            path=str(backup_path),
            media_type="application/zip",
            filename=backup_path.name,
        )
    except Exception as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.get("/data/export-user")
def api_data_export_user():
    try:
        result = export_user_data()
        return ApiResponse(ok=True, message="User data exported.", data={"export": result})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not export user data: {error}", data={})


@app.get("/version")
def api_version_alias():
    return ApiResponse(ok=True, message="App version loaded.", data=version_info())


@app.get("/system/version")
def api_system_version():
    return ApiResponse(ok=True, message="System version loaded.", data=version_info())


@app.get("/app/version")
def api_app_version():
    return ApiResponse(ok=True, message="App version loaded.", data=version_info())


@app.get("/qa/self-test")
def api_qa_self_test():
    try:
        return ApiResponse(ok=True, message="Self-test completed.", data=run_self_test())
    except Exception as error:
        log_error("self_test", error)
        return ApiResponse(ok=False, message=f"Self-test failed: {error}", data={})


@app.get("/qa/errors")
def api_qa_errors():
    return ApiResponse(ok=True, message="Error log loaded.", data=error_summary(limit=50))


@app.post("/qa/errors/clear")
def api_qa_errors_clear():
    return ApiResponse(ok=True, message="Error log cleared.", data=clear_errors())


@app.post("/qa/log")
def api_qa_log(request: ManualErrorRequest):
    return ApiResponse(ok=True, message="Manual error logged.", data=log_error(request.area, request.message))


@app.get("/onboarding")
def api_onboarding():
    return ApiResponse(ok=True, message="Onboarding loaded.", data={"profile": load_onboarding(), "plan": onboarding_plan()})


@app.post("/onboarding")
def api_onboarding_save(request: OnboardingRequest):
    data = model_to_dict(request)
    saved = save_onboarding(data)
    clear_cache("dashboard")
    return ApiResponse(ok=True, message="Onboarding saved.", data={"profile": saved, "plan": onboarding_plan()})


@app.post("/onboarding/reset")
def api_onboarding_reset():
    return ApiResponse(ok=True, message="Onboarding reset.", data={"profile": reset_onboarding(), "plan": onboarding_plan()})


@app.get("/profiles")
def api_profiles():
    return ApiResponse(ok=True, message="Profiles loaded.", data={"current": current_profile(), **list_profiles()})


@app.post("/profiles/create")
def api_profiles_create(request: ProfileCreateRequest):
    try:
        return ApiResponse(ok=True, message="Profile created.", data=create_profile(request.name, request.email, request.notes))
    except Exception as error:
        log_error("profiles_create", error)
        return ApiResponse(ok=False, message=f"Could not create profile: {error}", data={})


@app.post("/profiles/switch")
def api_profiles_switch(request: ProfileSwitchRequest):
    try:
        result = switch_profile(request.profile_id)
        clear_cache("dashboard")
        return ApiResponse(ok=True, message="Profile switched.", data=result)
    except Exception as error:
        log_error("profiles_switch", error, {"profile_id": request.profile_id})
        return ApiResponse(ok=False, message=f"Could not switch profile: {error}", data={})


@app.get("/portfolio/readme")
def api_portfolio_readme():
    try:
        return ApiResponse(ok=True, message="Portfolio README created.", data=create_portfolio_readme())
    except Exception as error:
        log_error("portfolio_readme", error)
        return ApiResponse(ok=False, message=f"Could not create portfolio README: {error}", data={})


@app.get("/portfolio/demo-script")
def api_portfolio_demo_script():
    try:
        return ApiResponse(ok=True, message="Demo script created.", data=create_demo_script())
    except Exception as error:
        log_error("portfolio_demo_script", error)
        return ApiResponse(ok=False, message=f"Could not create demo script: {error}", data={})


@app.get("/vector/summary")
def api_vector_summary():
    return ApiResponse(ok=True, message="Vector Knowledge Brain summary loaded.", data=vector_summary())


@app.post("/vector/rebuild")
def api_vector_rebuild(request: VectorRebuildRequest):
    try:
        result = rebuild_vector_index(model=request.model, limit=request.limit)
        clear_cache("dashboard")
        return ApiResponse(ok=result.get("ok", False), message="Vector index rebuild completed.", data=result)
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not rebuild vector index: {error}", data={"hint": "Run: ollama pull nomic-embed-text"})


@app.post("/vector/search")
def api_vector_search(request: VectorSearchRequest):
    try:
        return ApiResponse(
            ok=True,
            message="Vector search completed.",
            data=vector_search(request.query, limit=request.limit, model=request.model),
        )
    except Exception as error:
        return ApiResponse(ok=False, message=f"Vector search failed: {error}", data={})


@app.post("/vector/answer")
def api_vector_answer(request: VectorAnswerRequest):
    context = vector_answer_context(request.question, limit=4, model=request.model)
    if not context:
        return ApiResponse(ok=False, message="No relevant local vector knowledge found. Upload material and rebuild the vector index.", data={})

    prompt = (
        "Answer using the local retrieved material below. "
        "Be clear, practical, and cite the local source labels shown in the context. "
        "If the context is insufficient, say what is missing.\n\n"
        f"LOCAL RETRIEVED MATERIAL:\n{context}\n\n"
        f"QUESTION:\n{request.question}"
    )
    result = chat_turn(
        user_message=prompt,
        history=history_to_dicts(request.history),
        mode="normal",
        level=request.level,
        topic="Vector Knowledge Brain",
        temperature=0.08,
        max_tokens=460,
        voice_enabled=request.voice_enabled,
        piper_length_scale=1.35,
        voice_length="medium",
        memory_interval=4,
        fast_mode=True,
    )
    record_event("vector_answer", "vector_knowledge", request.question[:80], {"context_chars": len(context)})
    return ApiResponse(ok=True, message="Vector knowledge answer generated.", data={"context": context, "tutor": package_tutor_result(result)})


@app.post("/road-signs/upload-card")
async def api_road_sign_upload_card(
    file: UploadFile = File(...),
    name: str = Form(...),
    category: str = Form("general"),
    meaning_it: str = Form(""),
    meaning_en: str = Form(""),
    driver_action: str = Form(""),
):
    try:
        result = add_road_sign_with_image(
            image_content=await file.read(),
            original_name=file.filename or "road_sign.png",
            name=name,
            category=category,
            meaning_it=meaning_it,
            meaning_en=meaning_en,
            driver_action=driver_action,
        )
        clear_cache("dashboard")
        return ApiResponse(ok=True, message="Road sign image card uploaded.", data=result)
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not upload road sign image card: {error}", data={})


@app.post("/ocr/extract")
async def api_ocr_extract(
    file: UploadFile = File(...),
    add_to_knowledge: bool = Form(False),
):
    try:
        result = extract_upload(
            content=await file.read(),
            original_name=file.filename or "ocr_upload",
            add_to_knowledge=add_to_knowledge,
        )
        clear_cache("dashboard")
        return ApiResponse(ok=result.get("ok", False), message=result.get("message", "OCR completed."), data=result)
    except Exception as error:
        return ApiResponse(ok=False, message=f"OCR import failed: {error}", data={})


@app.get("/pronunciation/shadowing")
def api_pronunciation_shadowing(level: str = "A1"):
    return ApiResponse(ok=True, message="Shadowing prompt loaded.", data=shadowing_prompt(level=level))


@app.post("/pronunciation/check")
def api_pronunciation_check(request: PronunciationRequest):
    return ApiResponse(
        ok=True,
        message="Pronunciation check completed.",
        data=pronunciation_check(request.expected_sentence, request.transcript),
    )


@app.get("/scenario/list")
def api_scenario_list():
    return ApiResponse(ok=True, message="Scenarios loaded.", data=list_scenarios())


@app.post("/scenario/start")
def api_scenario_start(request: ScenarioStartRequest):
    return ApiResponse(ok=True, message="Scenario started.", data={"session": start_scenario(request.scenario_id, request.level)})


@app.post("/scenario/respond")
def api_scenario_respond(request: ScenarioTurnRequest):
    try:
        return ApiResponse(ok=True, message="Scenario turn evaluated.", data=evaluate_turn(request.session, request.message))
    except Exception as error:
        return ApiResponse(ok=False, message=f"Scenario turn failed: {error}", data={})


@app.get("/charts/dashboard")
def api_charts_dashboard():
    return ApiResponse(ok=True, message="Charts dashboard loaded.", data=charts_dashboard())


@app.get("/migration/status")
def api_migration_status():
    return ApiResponse(ok=True, message="SQLite migration status loaded.", data=migration_status())


@app.post("/migration/run")
def api_migration_run():
    try:
        result = migrate_to_sqlite()
        return ApiResponse(ok=True, message="SQLite full migration completed.", data=result)
    except Exception as error:
        return ApiResponse(ok=False, message=f"SQLite migration failed: {error}", data={})


@app.get("/knowledge/summary")
def api_knowledge_summary():
    return ApiResponse(ok=True, message="Knowledge summary loaded.", data=knowledge_summary())


@app.post("/knowledge/add-text")
def api_knowledge_add_text(request: KnowledgeTextRequest):
    try:
        result = add_text_to_knowledge(
            title=request.title,
            text=request.text,
            source=request.source,
            tags=request.tags,
        )
        clear_cache("dashboard")
        return ApiResponse(ok=True, message="Text added to Knowledge Brain.", data=result)
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not add text: {error}", data={})


@app.post("/knowledge/upload")
async def api_knowledge_upload(file: UploadFile = File(...)):
    suffix = Path(file.filename or "material.txt").suffix or ".txt"
    safe_name = Path(file.filename or f"material{suffix}").name
    kb_upload_dir = OUTPUT_DIR / "knowledge_base" / "uploads"
    kb_upload_dir.mkdir(parents=True, exist_ok=True)
    target_path = kb_upload_dir / safe_name
    target_path.write_bytes(await file.read())

    try:
        result = add_file_to_knowledge(str(target_path), title=safe_name, source="upload")
        clear_cache("dashboard")
        return ApiResponse(ok=True, message="File added to Knowledge Brain.", data=result)
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not add file to knowledge base: {error}", data={})


@app.post("/knowledge/search")
def api_knowledge_search(request: KnowledgeSearchRequest):
    return ApiResponse(
        ok=True,
        message="Knowledge search completed.",
        data=search_knowledge(request.query, limit=max(1, min(request.limit, 12))),
    )


@app.post("/knowledge/answer")
def api_knowledge_answer(request: KnowledgeAnswerRequest):
    context = answer_context_for_query(request.question, limit=4)
    if not context:
        return ApiResponse(
            ok=False,
            message="No relevant local knowledge found. Upload material first.",
            data={"context": "", "answer": ""},
        )

    prompt = (
        "Answer using ONLY the local material below. "
        "If the material is insufficient, say what is missing. "
        "Explain simply in Italian with short English help when useful.\n\n"
        f"LOCAL MATERIAL:\n{context}\n\n"
        f"QUESTION:\n{request.question}"
    )
    result = chat_turn(
        user_message=prompt,
        history=history_to_dicts(request.history),
        mode="normal",
        level=request.level,
        topic="Knowledge Brain",
        temperature=0.08,
        max_tokens=420,
        voice_enabled=request.voice_enabled,
        piper_length_scale=1.35,
        voice_length="medium",
        memory_interval=4,
        fast_mode=True,
    )
    record_event("knowledge_answer", "knowledge", request.question[:80], {"context_chars": len(context)})
    return ApiResponse(ok=True, message="Knowledge answer generated.", data={"context": context, "tutor": package_tutor_result(result)})


@app.post("/knowledge/clear")
def api_knowledge_clear():
    clear_cache("dashboard")
    return ApiResponse(ok=True, message="Knowledge Brain cleared.", data=clear_knowledge())


@app.post("/smart-session/start")
def api_smart_session_start(request: SmartSessionRequest):
    try:
        session = build_smart_session(topic=request.topic)
        return ApiResponse(ok=True, message="Smart session created.", data={"session": session})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not create smart session: {error}", data={})


@app.post("/smart-session/summary")
def api_smart_session_summary(request: SmartSessionSummaryRequest):
    try:
        result = smart_session_summary(request.session, request.completed_step_ids)
        return ApiResponse(ok=True, message="Smart session summary created.", data=result)
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not summarize smart session: {error}", data={})


@app.get("/road-signs/dashboard")
def api_road_signs_dashboard():
    return ApiResponse(ok=True, message="Road sign dashboard loaded.", data=road_sign_dashboard())


@app.post("/road-signs/add")
def api_road_signs_add(request: RoadSignAddRequest):
    try:
        card = add_sign_card(
            name=request.name,
            category=request.category,
            meaning_it=request.meaning_it,
            meaning_en=request.meaning_en,
            driver_action=request.driver_action,
            image_path=request.image_path,
        )
        return ApiResponse(ok=True, message="Road sign card added.", data={"card": card, "dashboard": road_sign_dashboard()})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not add road sign: {error}", data={})


@app.get("/road-signs/quiz")
def api_road_signs_quiz():
    return ApiResponse(ok=True, message="Road sign quiz created.", data=make_sign_quiz())


@app.post("/road-signs/answer")
def api_road_signs_answer(request: RoadSignAnswerRequest):
    return ApiResponse(ok=True, message="Road sign answer checked.", data=answer_sign_quiz(request.card_id, request.answer))


@app.get("/journey/dashboard")
def api_journey_dashboard():
    return ApiResponse(ok=True, message="Learning journey loaded.", data=journey_dashboard())


@app.get("/weekly-report")
def api_weekly_report():
    try:
        return ApiResponse(ok=True, message="Weekly report created.", data=create_weekly_report())
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not create weekly report: {error}", data={})


@app.get("/grammar/summary")
def api_grammar_summary():
    return ApiResponse(ok=True, message="Grammar summary loaded.", data={"summary": grammar_summary()})


@app.get("/grammar/due")
def api_grammar_due():
    try:
        return ApiResponse(ok=True, message="Due grammar mistakes loaded.", data={"mistakes": due_mistakes(limit=10), "summary": grammar_summary()})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not load grammar mistakes: {error}", data={"mistakes": [], "summary": grammar_summary()})


@app.get("/grammar/all")
def api_grammar_all():
    return ApiResponse(ok=True, message="Grammar mistakes loaded.", data={"mistakes": list_mistakes(include_done=True), "summary": grammar_summary()})


@app.post("/grammar/analyze")
def api_grammar_analyze(request: GrammarAnalyzeRequest):
    try:
        result = analyze_and_store_grammar(user_message=request.message, assistant_message=request.assistant_message, level=request.level)
        return ApiResponse(ok=True, message="Grammar analysis completed.", data=result)
    except Exception as error:
        return ApiResponse(ok=False, message=f"Grammar analysis failed: {error}", data={})


@app.post("/grammar/add")
def api_grammar_add(request: GrammarAddRequest):
    try:
        mistake = add_mistake(
            wrong_sentence=request.wrong_sentence,
            corrected_sentence=request.corrected_sentence,
            category=request.category,
            explanation=request.explanation,
            severity=request.severity,
            source="manual",
        )
        return ApiResponse(ok=True, message="Grammar mistake saved.", data={"mistake": mistake, "summary": grammar_summary()})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not save grammar mistake: {error}", data={})


@app.post("/grammar/review")
def api_grammar_review(request: GrammarReviewRequest):
    try:
        mistake = review_mistake(request.mistake_id, request.rating)
        return ApiResponse(ok=True, message=f"Grammar mistake reviewed as {request.rating}.", data={"mistake": mistake, "summary": grammar_summary(), "due_mistakes": due_mistakes(limit=10)})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not review grammar mistake: {error}", data={})


@app.post("/grammar/delete")
def api_grammar_delete(request: GrammarDeleteRequest):
    try:
        deleted = delete_mistake(request.mistake_id)
        return ApiResponse(ok=deleted, message="Grammar mistake deleted." if deleted else "Grammar mistake not found.", data={"deleted": deleted, "summary": grammar_summary()})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not delete grammar mistake: {error}", data={})


@app.post("/grammar/practice")
def api_grammar_practice(request: CoachRequest):
    prompt = grammar_review_prompt()
    result = chat_turn(
        user_message=prompt,
        history=history_to_dicts(request.history),
        mode="weak_point",
        level=request.level,
        topic=request.topic or "Italian grammar review",
        temperature=request.temperature,
        max_tokens=request.max_tokens,
        voice_enabled=request.voice_enabled,
        piper_length_scale=request.piper_length_scale,
        voice_length=request.voice_length,
        memory_interval=1,
        fast_mode=False,
    )
    record_event("grammar_practice", "grammar", "Grammar practice", {"prompt": prompt[:200]})
    return ApiResponse(ok=True, message="Grammar practice generated.", data=package_tutor_result(result))


@app.post("/voice/conversation")
def api_voice_conversation(request: VoiceConversationRequest):
    result = chat_turn(
        user_message=("Voice conversation mode. Reply naturally and briefly in simple Italian. Correct me gently only if needed. My message: " + request.message),
        history=history_to_dicts(request.history),
        mode="roleplay",
        level=request.level,
        topic=request.topic,
        temperature=0.18,
        max_tokens=130,
        voice_enabled=request.voice_enabled,
        piper_length_scale=1.35,
        voice_length="short",
        memory_interval=4,
        fast_mode=True,
    )
    record_event("voice_conversation", "voice", "Voice conversation turn", {"message_chars": len(request.message or "")})
    return ApiResponse(ok=True, message="Voice conversation response generated.", data=package_tutor_result(result))


@app.get("/exam/dashboard")
def api_exam_dashboard():
    return ApiResponse(ok=True, message="Exam dashboard loaded.", data=exam_dashboard())


@app.post("/exam/start")
def api_exam_start(request: ExamStartRequest):
    try:
        exam = start_exam(count=max(1, min(int(request.count), 30)), duration_minutes=max(1, int(request.duration_minutes)), max_errors=max(0, int(request.max_errors)))
        return ApiResponse(ok=True, message="Exam started.", data={"exam": exam, "dashboard": exam_dashboard()})
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not start exam: {error}", data={})


@app.post("/exam/answer")
def api_exam_answer(request: ExamAnswerRequest):
    try:
        result = answer_exam(question_id_value=request.question_id, answer=request.answer)
        return ApiResponse(ok=result.get("ok", False), message="Exam answer checked.", data=result)
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not answer exam question: {error}", data={})


@app.post("/exam/cancel")
def api_exam_cancel():
    try:
        return ApiResponse(ok=True, message="Exam cancelled.", data=cancel_exam())
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not cancel exam: {error}", data={})


@app.get("/import/summary")
def api_import_summary():
    return ApiResponse(ok=True, message="Import summary loaded.", data=import_summary())


@app.post("/import/material")
async def api_import_material(file: UploadFile = File(...)):
    suffix = Path(file.filename or "material.txt").suffix or ".txt"
    safe_name = Path(file.filename or f"material{suffix}").name
    import_dir = OUTPUT_DIR / "imports"
    import_dir.mkdir(parents=True, exist_ok=True)
    target_path = import_dir / safe_name
    content = await file.read()
    target_path.write_bytes(content)

    try:
        result = import_file(str(target_path), original_name=safe_name)
        return ApiResponse(ok=True, message="Material imported.", data=result)
    except Exception as error:
        return ApiResponse(ok=False, message=f"Could not import material: {error}", data={})


@app.post("/import/clear")
def api_import_clear():
    return ApiResponse(ok=True, message="Imported questions cleared.", data=clear_imported_questions())


@app.get("/analytics/dashboard")
def api_analytics_dashboard():
    return ApiResponse(ok=True, message="Analytics dashboard loaded.", data=analytics_dashboard())


@app.get("/analytics/report")
def api_analytics_report():
    return ApiResponse(ok=True, message="Analytics report created.", data={"report": analytics_text_report()})


@app.get("/package/info")
def api_package_info():
    return ApiResponse(
        ok=True,
        message="Packaging information loaded.",
        data={
            "windows_scripts": [
                "tools/create_desktop_shortcut.ps1",
                "tools/check_environment.ps1",
                "run_secure_tutor.ps1",
            ],
            "recommendation": "Use create_desktop_shortcut.ps1 to make a launcher shortcut after testing the app.",
        },
    )


@app.get("/diagnostics")
def diagnostics():
    return ApiResponse(ok=True, message="Diagnostics completed.", data={"diagnostics": run_diagnostics(), "database": database_health()})


@app.get("/diagnostics/ollama")
def diagnostics_ollama():
    return ApiResponse(ok=True, message="Ollama test completed.", data={"result": test_ollama_generation()})


@app.get("/diagnostics/piper")
def diagnostics_piper():
    audio_path, status = test_piper_voice()
    return ApiResponse(ok=audio_path is not None, message="Piper test completed." if audio_path else "Piper test failed.", data={"status": status, "audio_path": audio_path, "audio_url": audio_path_to_url(audio_path)})
