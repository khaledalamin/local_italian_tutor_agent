import json
import math
import os
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

from italian_agents.config import OUTPUT_DIR
from italian_agents.database import record_event
from italian_agents.knowledge_base import load_json, CHUNKS_PATH, search_knowledge, answer_context_for_query


VECTOR_PATH = OUTPUT_DIR / "knowledge_base" / "vector_chunks.json"
DEFAULT_EMBED_MODEL = os.getenv("ITALIAN_TUTOR_EMBED_MODEL", "nomic-embed-text")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def save_vectors(items: list[dict]) -> None:
    VECTOR_PATH.parent.mkdir(parents=True, exist_ok=True)
    with VECTOR_PATH.open("w", encoding="utf-8") as file:
        json.dump(items, file, ensure_ascii=False)


def load_vectors() -> list[dict]:
    VECTOR_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not VECTOR_PATH.exists():
        save_vectors([])
        return []
    try:
        with VECTOR_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def post_json(url: str, payload: dict, timeout: int = 60) -> dict:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url=url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def embed_text(text: str, model: str = DEFAULT_EMBED_MODEL) -> list[float]:
    text = str(text or "").strip()
    if not text:
        return []

    # Compatible with common Ollama versions.
    try:
        data = post_json(f"{OLLAMA_HOST}/api/embeddings", {"model": model, "prompt": text})
        vector = data.get("embedding", [])
        if vector:
            return [float(x) for x in vector]
    except Exception:
        pass

    # Newer endpoint fallback.
    data = post_json(f"{OLLAMA_HOST}/api/embed", {"model": model, "input": text})
    vectors = data.get("embeddings") or data.get("embedding") or []
    if vectors and isinstance(vectors[0], list):
        return [float(x) for x in vectors[0]]
    if vectors and isinstance(vectors[0], (float, int)):
        return [float(x) for x in vectors]
    return []


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if not na or not nb:
        return 0.0
    return dot / (na * nb)


def rebuild_vector_index(model: str = DEFAULT_EMBED_MODEL, limit: int | None = None) -> dict:
    chunks = load_json(CHUNKS_PATH, [])
    if limit:
        chunks = chunks[: int(limit)]

    vector_items = []
    errors = []

    for index, chunk in enumerate(chunks):
        text = chunk.get("text", "")
        try:
            vector = embed_text(text[:1800], model=model)
            if not vector:
                raise ValueError("Empty embedding returned.")
            vector_items.append(
                {
                    "chunk_id": chunk.get("id"),
                    "doc_id": chunk.get("doc_id"),
                    "title": chunk.get("title", ""),
                    "source": chunk.get("source", ""),
                    "chunk_index": chunk.get("chunk_index", index),
                    "text": text,
                    "vector": vector,
                    "model": model,
                    "created_at": now_string(),
                }
            )
        except Exception as error:
            errors.append({"chunk_id": chunk.get("id"), "error": str(error)})
            # Stop early when Ollama/model is clearly unavailable.
            if len(errors) >= 3 and not vector_items:
                break

    if vector_items:
        save_vectors(vector_items)

    record_event(
        event_type="vector_index_rebuilt",
        source="vector_knowledge",
        title=model,
        payload={"vectors": len(vector_items), "errors": len(errors)},
    )

    return {
        "ok": bool(vector_items),
        "model": model,
        "chunks_seen": len(chunks),
        "vectors_saved": len(vector_items),
        "errors": errors[:10],
        "path": str(VECTOR_PATH),
        "hint": "Run: ollama pull nomic-embed-text" if not vector_items else "",
    }


def vector_summary() -> dict:
    items = load_vectors()
    models = {}
    for item in items:
        model = item.get("model", "unknown")
        models[model] = models.get(model, 0) + 1
    return {
        "vectors": len(items),
        "models": models,
        "path": str(VECTOR_PATH),
        "updated_at": now_string(),
    }


def vector_search(query: str, limit: int = 5, model: str = DEFAULT_EMBED_MODEL) -> dict:
    vectors = load_vectors()
    if not vectors:
        lexical = search_knowledge(query, limit=limit)
        lexical["mode"] = "lexical_fallback"
        lexical["hint"] = "Build vector index first with nomic-embed-text."
        return lexical

    try:
        query_vector = embed_text(query, model=model)
    except Exception as error:
        lexical = search_knowledge(query, limit=limit)
        lexical["mode"] = "lexical_fallback_embedding_error"
        lexical["embedding_error"] = str(error)
        return lexical

    scored = []
    for item in vectors:
        score = cosine(query_vector, item.get("vector", []))
        if score > 0:
            copy = {key: value for key, value in item.items() if key != "vector"}
            copy["score"] = round(score, 4)
            scored.append(copy)

    scored.sort(key=lambda item: item.get("score", 0), reverse=True)
    return {
        "query": query,
        "mode": "vector",
        "results": scored[: max(1, min(int(limit), 20))],
        "total_vectors": len(vectors),
    }


def vector_answer_context(query: str, limit: int = 4, model: str = DEFAULT_EMBED_MODEL) -> str:
    results = vector_search(query, limit=limit, model=model).get("results", [])
    if not results:
        return answer_context_for_query(query, limit=limit)

    lines = []
    for index, item in enumerate(results, start=1):
        lines.append(f"[Vector Source {index}: {item.get('title', 'Untitled')} · score {item.get('score', 0)}]")
        lines.append(item.get("text", "")[:1400])
        lines.append("")
    return "\n".join(lines).strip()
