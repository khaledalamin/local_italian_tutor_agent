import json
import math
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from italian_agents.config import OUTPUT_DIR
from italian_agents.database import record_event


KNOWLEDGE_DIR = OUTPUT_DIR / "knowledge_base"
DOCS_PATH = KNOWLEDGE_DIR / "documents.json"
CHUNKS_PATH = KNOWLEDGE_DIR / "chunks.json"


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ensure_dir() -> None:
    KNOWLEDGE_DIR.mkdir(parents=True, exist_ok=True)


def load_json(path: Path, default):
    ensure_dir()

    if not path.exists():
        save_json(path, default)
        return default

    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        return data
    except Exception:
        return default


def save_json(path: Path, data) -> None:
    ensure_dir()

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def document_id() -> str:
    return f"doc_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}"


def chunk_id() -> str:
    return f"chunk_{uuid4().hex[:12]}"


def tokenize(text: str) -> list[str]:
    text = str(text or "").lower()
    words = re.findall(r"[a-zàèéìòù0-9]{2,}", text, flags=re.IGNORECASE)
    stop = {
        "the", "and", "for", "con", "per", "una", "uno", "gli", "del", "della", "che", "non",
        "sono", "come", "this", "that", "with", "from", "nel", "nella", "dei", "degli", "delle",
        "alla", "allo", "alle", "sul", "sulla", "sulle", "is", "to", "of", "in", "a", "il", "la",
    }
    return [w for w in words if w not in stop]


def split_text(text: str, chunk_words: int = 180, overlap: int = 35) -> list[str]:
    tokens = str(text or "").split()

    if not tokens:
        return []

    chunks = []
    start = 0

    while start < len(tokens):
        end = min(len(tokens), start + chunk_words)
        chunk = " ".join(tokens[start:end]).strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(tokens):
            break

        start = max(0, end - overlap)

    return chunks


def read_text_file(path: Path) -> str:
    suffix = path.suffix.lower()

    if suffix in {".txt", ".md", ".csv", ".json"}:
        return path.read_text(encoding="utf-8", errors="ignore")

    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except Exception:
            try:
                from PyPDF2 import PdfReader
            except Exception:
                return ""

        try:
            reader = PdfReader(str(path))
            pages = []
            for page in reader.pages:
                try:
                    pages.append(page.extract_text() or "")
                except Exception:
                    pass
            return "\n".join(pages)
        except Exception:
            return ""

    return ""


def add_text_to_knowledge(title: str, text: str, source: str = "manual", tags: list[str] | None = None) -> dict:
    title = str(title or "Untitled").strip()
    text = str(text or "").strip()

    if not text:
        raise ValueError("No text to add to knowledge base.")

    docs = load_json(DOCS_PATH, [])
    chunks = load_json(CHUNKS_PATH, [])

    doc_id = document_id()
    tags = tags or []

    doc = {
        "id": doc_id,
        "title": title,
        "source": source,
        "tags": tags,
        "char_count": len(text),
        "created_at": now_string(),
    }

    docs.append(doc)

    new_chunks = []
    for index, chunk_text in enumerate(split_text(text)):
        words = tokenize(chunk_text)
        item = {
            "id": chunk_id(),
            "doc_id": doc_id,
            "title": title,
            "source": source,
            "chunk_index": index,
            "text": chunk_text,
            "tokens": dict(Counter(words)),
            "created_at": now_string(),
        }
        new_chunks.append(item)

    chunks.extend(new_chunks)

    save_json(DOCS_PATH, docs)
    save_json(CHUNKS_PATH, chunks)

    record_event(
        event_type="knowledge_added",
        source="knowledge",
        title=title,
        payload={"doc_id": doc_id, "chunk_count": len(new_chunks), "source": source},
    )

    return {
        "document": doc,
        "chunks_added": len(new_chunks),
        "total_documents": len(docs),
        "total_chunks": len(chunks),
    }


def add_file_to_knowledge(path: str, title: str | None = None, source: str = "upload", tags: list[str] | None = None) -> dict:
    file_path = Path(path)
    text = read_text_file(file_path)

    if not text.strip():
        raise ValueError("Could not extract text from file. For PDFs, install pypdf and use text-based PDFs.")

    return add_text_to_knowledge(
        title=title or file_path.name,
        text=text,
        source=source,
        tags=tags or [],
    )


def score_chunk(query_tokens: Counter, chunk: dict) -> float:
    chunk_tokens = chunk.get("tokens", {}) or {}
    score = 0.0

    for token, q_count in query_tokens.items():
        c_count = float(chunk_tokens.get(token, 0) or 0)
        if c_count:
            score += (1.0 + math.log(1.0 + c_count)) * (1.0 + math.log(1.0 + q_count))

    # Small title/source boost.
    query_text = " ".join(query_tokens.keys())
    title = str(chunk.get("title", "")).lower()

    for token in query_tokens:
        if token in title:
            score += 1.25

    return score


def search_knowledge(query: str, limit: int = 5) -> dict:
    chunks = load_json(CHUNKS_PATH, [])
    query_tokens = Counter(tokenize(query))

    if not query_tokens:
        return {"query": query, "results": [], "total_chunks": len(chunks)}

    scored = []
    for chunk in chunks:
        score = score_chunk(query_tokens, chunk)
        if score > 0:
            scored.append((score, chunk))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    results = []
    for score, chunk in scored[:limit]:
        copy = {key: value for key, value in chunk.items() if key != "tokens"}
        copy["score"] = round(score, 3)
        results.append(copy)

    return {
        "query": query,
        "results": results,
        "total_chunks": len(chunks),
    }


def knowledge_summary() -> dict:
    docs = load_json(DOCS_PATH, [])
    chunks = load_json(CHUNKS_PATH, [])

    return {
        "documents": len(docs),
        "chunks": len(chunks),
        "recent_documents": list(reversed(docs[-8:])),
        "path": str(KNOWLEDGE_DIR),
        "updated_at": now_string(),
    }


def clear_knowledge() -> dict:
    save_json(DOCS_PATH, [])
    save_json(CHUNKS_PATH, [])

    record_event(
        event_type="knowledge_cleared",
        source="knowledge",
        title="Knowledge base cleared",
        payload={},
    )

    return knowledge_summary()


def answer_context_for_query(query: str, limit: int = 4) -> str:
    results = search_knowledge(query, limit=limit).get("results", [])

    if not results:
        return ""

    lines = []
    for index, item in enumerate(results, start=1):
        lines.append(f"[Source {index}: {item.get('title', 'Untitled')}]")
        lines.append(item.get("text", "")[:1200])
        lines.append("")

    return "\n".join(lines).strip()
