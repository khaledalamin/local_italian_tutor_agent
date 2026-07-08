from datetime import datetime
from pathlib import Path

from italian_agents.config import OUTPUT_DIR
from italian_agents.knowledge_base import add_text_to_knowledge, read_text_file
from italian_agents.database import record_event


OCR_DIR = OUTPUT_DIR / "ocr_imports"
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}
TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".pdf"}


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def save_upload(content: bytes, original_name: str) -> Path:
    OCR_DIR.mkdir(parents=True, exist_ok=True)
    safe = Path(original_name or "upload.txt").name
    target = OCR_DIR / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{safe}"
    target.write_bytes(content)
    return target


def image_ocr(path: Path) -> dict:
    try:
        from PIL import Image
        import pytesseract
    except Exception as error:
        return {
            "ok": False,
            "text": "",
            "engine": "missing",
            "message": (
                "Image OCR needs Pillow + pytesseract + the Tesseract desktop app. "
                "Install Python packages with: uv add pillow pytesseract. "
                "Then install Tesseract for Windows."
            ),
            "error": str(error),
        }

    try:
        text = pytesseract.image_to_string(Image.open(path), lang="ita+eng")
        return {
            "ok": bool(text.strip()),
            "text": text.strip(),
            "engine": "pytesseract",
            "message": "OCR completed." if text.strip() else "No text detected.",
        }
    except Exception as error:
        return {
            "ok": False,
            "text": "",
            "engine": "pytesseract",
            "message": "OCR failed.",
            "error": str(error),
        }


def extract_text_from_path(path: Path) -> dict:
    suffix = path.suffix.lower()

    if suffix in IMAGE_EXTENSIONS:
        return image_ocr(path)

    if suffix in TEXT_EXTENSIONS:
        text = read_text_file(path)
        return {
            "ok": bool(text.strip()),
            "text": text.strip(),
            "engine": "file_text_extractor",
            "message": "Text extracted." if text.strip() else "No extractable text found.",
        }

    return {
        "ok": False,
        "text": "",
        "engine": "unsupported",
        "message": f"Unsupported file type: {suffix}",
    }


def extract_upload(content: bytes, original_name: str, add_to_knowledge: bool = False) -> dict:
    path = save_upload(content, original_name)
    result = extract_text_from_path(path)
    result["path"] = str(path)
    result["filename"] = path.name

    if add_to_knowledge and result.get("text"):
        kb = add_text_to_knowledge(
            title=Path(original_name or path.name).name,
            text=result["text"],
            source="ocr_import",
            tags=["ocr", "import"],
        )
        result["knowledge"] = kb

    record_event(
        event_type="ocr_import",
        source="ocr",
        title=original_name or path.name,
        payload={"ok": result.get("ok"), "engine": result.get("engine"), "chars": len(result.get("text", ""))},
    )

    return result
