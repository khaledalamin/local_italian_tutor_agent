from datetime import datetime
from pathlib import Path
from uuid import uuid4

from italian_agents.config import OUTPUT_DIR
from italian_agents.road_sign_trainer import add_sign_card, road_sign_dashboard
from italian_agents.database import record_event


IMAGE_DIR = OUTPUT_DIR / "road_signs" / "images"
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def safe_image_name(original_name: str) -> str:
    suffix = Path(original_name or "sign.png").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        suffix = ".png"
    return f"road_sign_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}{suffix}"


def save_road_sign_image(content: bytes, original_name: str) -> dict:
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    filename = safe_image_name(original_name)
    path = IMAGE_DIR / filename
    path.write_bytes(content)

    record_event(
        event_type="road_sign_image_saved",
        source="road_signs",
        title=filename,
        payload={"size_bytes": len(content)},
    )

    return {
        "filename": filename,
        "path": str(path),
        "url": f"/secure-image/{filename}",
        "size_bytes": len(content),
    }


def add_road_sign_with_image(
    image_content: bytes,
    original_name: str,
    name: str,
    category: str,
    meaning_it: str,
    meaning_en: str = "",
    driver_action: str = "",
) -> dict:
    image = save_road_sign_image(image_content, original_name)
    card = add_sign_card(
        name=name,
        category=category,
        meaning_it=meaning_it,
        meaning_en=meaning_en,
        driver_action=driver_action,
        image_path=image["url"],
    )
    return {
        "image": image,
        "card": card,
        "dashboard": road_sign_dashboard(),
    }


def get_image_path(filename: str) -> Path:
    safe = Path(filename).name
    if safe != filename:
        raise ValueError("Invalid filename.")
    path = IMAGE_DIR / safe
    if not path.exists():
        raise FileNotFoundError("Image not found.")
    return path
