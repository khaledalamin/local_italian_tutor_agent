from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FRONTEND_DIR = Path("frontend") / "mobile"
FRONTEND_DIR.mkdir(parents=True, exist_ok=True)

def make_icon(size: int, output_path: Path) -> None:
    image = Image.new("RGB", (size, size), "#070b16")
    draw = ImageDraw.Draw(image)

    draw.ellipse((-size * 0.35, -size * 0.25, size * 0.85, size * 0.95), fill="#0ea5e9")
    draw.ellipse((size * 0.20, size * 0.05, size * 1.25, size * 1.10), fill="#22c55e")
    draw.ellipse((size * 0.08, size * 0.08, size * 0.92, size * 0.92), fill="#111827", outline="#94a3b8", width=max(3, size // 70))

    try:
        font_big = ImageFont.truetype("arial.ttf", size // 3)
        font_small = ImageFont.truetype("arial.ttf", size // 11)
    except Exception:
        font_big = ImageFont.load_default()
        font_small = ImageFont.load_default()

    main_text = "IT"
    sub_text = "Tutor"

    main_bbox = draw.textbbox((0, 0), main_text, font=font_big)
    main_w = main_bbox[2] - main_bbox[0]
    sub_bbox = draw.textbbox((0, 0), sub_text, font=font_small)
    sub_w = sub_bbox[2] - sub_bbox[0]

    draw.text(((size - main_w) / 2, size * 0.30), main_text, fill="#ffffff", font=font_big)
    draw.text(((size - sub_w) / 2, size * 0.64), sub_text, fill="#cbd5e1", font=font_small)

    image.save(output_path)

def main() -> None:
    make_icon(192, FRONTEND_DIR / "icon-192.png")
    make_icon(512, FRONTEND_DIR / "icon-512.png")
    make_icon(180, FRONTEND_DIR / "apple-touch-icon.png")
    print("PWA icons generated.")

if __name__ == "__main__":
    main()
