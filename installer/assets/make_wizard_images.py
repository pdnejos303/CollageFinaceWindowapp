"""
Generate Inno Setup Wizard BMP branding assets for SPVC Smart Receipt Desktop System.

Outputs (24-bit RGB BMP in installer/assets/):
  - wizard_large.bmp      (164x314)  - 100% DPI Welcome/Finish left banner
  - wizard_large_150.bmp  (246x470)  - 150% DPI Welcome/Finish left banner
  - wizard_large_200.bmp  (328x628)  - 200% DPI Welcome/Finish left banner
  - wizard_small.bmp      (55x55)    - 100% DPI top-right header badge
  - wizard_small_150.bmp  (83x83)    - 150% DPI top-right header badge
  - wizard_small_200.bmp  (110x110)  - 200% DPI top-right header badge

Also exports PNG previews to installer/assets/_preview/ for visual inspection.
All file paths are strictly relative to the repository root.
"""

from pathlib import Path
from typing import Tuple
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ASSETS_DIR = Path(__file__).resolve().parent
REPO_ROOT = ASSETS_DIR.parents[1]
ICON_PATH = REPO_ROOT / "ui" / "assets" / "app_icon.png"
FONT_BOLD_PATH = REPO_ROOT / "data" / "fonts" / "THSarabunNew Bold.ttf"
FONT_REG_PATH = REPO_ROOT / "data" / "fonts" / "THSarabunNew.ttf"
PREVIEW_DIR = ASSETS_DIR / "_preview"

# AppTheme cohesive corporate palette
NAVY_TOP = (15, 23, 42)        # #0F172A Slate 900 (Sidebar Executive Navy)
NAVY_MID = (30, 58, 138)       # #1E3A8A Blue 900 (Deep Corporate Navy)
NAVY_BOT = (17, 29, 74)        # #111D4A Deep Royal Base
ROYAL_ACCENT = (30, 64, 175)   # #1E40AF Blue 800
SKY_BLUE = (56, 189, 248)      # #38BDF8 Sky 400
ICE_BLUE = (147, 197, 253)     # #93C5FD Blue 300
SOFT_SLATE = (203, 213, 225)   # #CBD5E1 Slate 300
GOLD_ACCENT = (251, 191, 36)   # #FBBF24 Amber 400 (matches Baht coin in logo)
WHITE = (255, 255, 255)

LARGE_SPECS = [
    ("wizard_large.bmp", 164, 314),
    ("wizard_large_150.bmp", 246, 470),
    ("wizard_large_200.bmp", 328, 628),
]

SMALL_SPECS = [
    ("wizard_small.bmp", 55, 55),
    ("wizard_small_150.bmp", 83, 83),
    ("wizard_small_200.bmp", 110, 110),
]


def _lerp_color(
    c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float
) -> Tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * t)),
        int(round(c1[1] + (c2[1] - c1[1]) * t)),
        int(round(c1[2] + (c2[2] - c1[2]) * t)),
    )


def _load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size=max(8, int(round(size))))


def _draw_centered_text(
    draw: ImageDraw.ImageDraw,
    center_x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int],
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    w = bbox[2] - bbox[0]
    h = bbox[3] - bbox[1]
    draw.text((center_x - w // 2, y), text, font=font, fill=fill)
    return h


def render_large_banner(target_w: int, target_h: int) -> Image.Image:
    """Render the vertical Welcome/Finish banner at 2x supersampling then downscale to target_w x target_h."""
    ss = 2
    w = target_w * ss
    h = target_h * ss
    scale = w / 328.0  # normalized against 164px @ 2x = 328px width

    # 1. Smooth 3-stop vertical gradient background
    img = Image.new("RGBA", (w, h), NAVY_TOP + (255,))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        if t < 0.55:
            color = _lerp_color(NAVY_TOP, NAVY_MID, t / 0.55)
        else:
            color = _lerp_color(NAVY_MID, NAVY_BOT, (t - 0.55) / 0.45)
        row_rgba = color + (255,)
        for x in range(w):
            px[x, y] = row_rgba

    # 2. Subtle architectural geometric accents (matching AppTheme rectangular design)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    # Diagonal subtle light bands in upper and lower background
    odraw.polygon(
        [
            (0, int(h * 0.12)),
            (w, int(h * 0.02)),
            (w, int(h * 0.24)),
            (0, int(h * 0.34)),
        ],
        fill=(56, 189, 248, 16),
    )
    odraw.polygon(
        [
            (0, int(h * 0.62)),
            (w, int(h * 0.50)),
            (w, int(h * 0.66)),
            (0, int(h * 0.78)),
        ],
        fill=(30, 64, 175, 28),
    )

    # Subtle framing border and top/bottom brand accent bars
    top_bar_h = max(4, int(round(6 * scale)))
    odraw.rectangle([0, 0, w - 1, top_bar_h], fill=SKY_BLUE + (255,))
    odraw.rectangle(
        [0, top_bar_h, int(w * 0.38), top_bar_h + max(2, int(round(3 * scale)))],
        fill=GOLD_ACCENT + (255,),
    )

    bot_bar_h = max(4, int(round(6 * scale)))
    odraw.rectangle([0, h - bot_bar_h, w - 1, h - 1], fill=GOLD_ACCENT + (255,))

    # Inner subtle structural frame line
    pad_frame = int(round(14 * scale))
    odraw.rectangle(
        [pad_frame, int(round(20 * scale)), w - 1 - pad_frame, h - 1 - int(round(20 * scale))],
        outline=(147, 197, 253, 42),
        width=max(1, int(round(1.5 * scale))),
    )

    img = Image.alpha_composite(img, overlay)

    # 3. App icon centered in upper section with soft ambient glow
    icon_size = int(round(144 * scale))
    cx = w // 2
    icon_top = int(round(46 * scale))

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    glow_pad = int(round(14 * scale))
    gdraw.rounded_rectangle(
        [
            cx - icon_size // 2 - glow_pad,
            icon_top - glow_pad,
            cx + icon_size // 2 + glow_pad,
            icon_top + icon_size + glow_pad,
        ],
        radius=int(round(32 * scale)),
        fill=(56, 189, 248, 38),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(2, int(round(10 * scale)))))
    img = Image.alpha_composite(img, glow)

    # White glass backing border around icon for crisp separation against dark navy
    card_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(card_layer)
    ring_pad = int(round(4 * scale))
    cdraw.rounded_rectangle(
        [
            cx - icon_size // 2 - ring_pad,
            icon_top - ring_pad,
            cx + icon_size // 2 + ring_pad,
            icon_top + icon_size + ring_pad,
        ],
        radius=int(round(30 * scale)),
        fill=(255, 255, 255, 30),
        outline=(147, 197, 253, 120),
        width=max(1, int(round(2 * scale))),
    )
    img = Image.alpha_composite(img, card_layer)

    raw_icon = Image.open(ICON_PATH).convert("RGBA")
    resized_icon = raw_icon.resize((icon_size, icon_size), Image.Resampling.LANCZOS)
    img.alpha_composite(resized_icon, (cx - icon_size // 2, icon_top))

    # 4. Typography hierarchy using repo-bundled THSarabunNew Bold / Regular
    draw = ImageDraw.Draw(img)

    font_brand_main = _load_font(FONT_BOLD_PATH, int(round(52 * scale)))
    font_brand_sub = _load_font(FONT_BOLD_PATH, int(round(40 * scale)))
    font_th_title = _load_font(FONT_BOLD_PATH, int(round(30 * scale)))
    font_th_sub = _load_font(FONT_REG_PATH, int(round(25 * scale)))
    font_badge = _load_font(FONT_BOLD_PATH, int(round(22 * scale)))
    font_footer = _load_font(FONT_REG_PATH, int(round(22 * scale)))

    y_cursor = icon_top + icon_size + int(round(24 * scale))

    # Main English Title: "SPVC" and "Smart Receipt"
    _draw_centered_text(draw, cx, y_cursor, "SPVC", font_brand_main, WHITE)
    y_cursor += int(round(44 * scale))
    _draw_centered_text(draw, cx, y_cursor, "Smart Receipt", font_brand_sub, ICE_BLUE)
    y_cursor += int(round(48 * scale))

    # Gold + Sky accent divider
    div_half = int(round(88 * scale))
    div_y = y_cursor
    draw.line(
        [(cx - div_half, div_y), (cx + div_half, div_y)],
        fill=(147, 197, 253, 110),
        width=max(1, int(round(2 * scale))),
    )
    gold_half = int(round(32 * scale))
    draw.line(
        [(cx - gold_half, div_y), (cx + gold_half, div_y)],
        fill=GOLD_ACCENT + (255,),
        width=max(2, int(round(4 * scale))),
    )
    y_cursor += int(round(18 * scale))

    # Thai Title & College Name
    _draw_centered_text(
        draw, cx, y_cursor, "ระบบออกใบเสร็จรับเงินค่าเทอม", font_th_title, WHITE
    )
    y_cursor += int(round(34 * scale))
    _draw_centered_text(
        draw, cx, y_cursor, "วิทยาลัยอาชีวศึกษาสุพรรณบุรี", font_th_sub, SOFT_SLATE
    )
    y_cursor += int(round(48 * scale))

    # Subtle feature highlights panel in lower-mid section
    feat_w = int(round(264 * scale))
    feat_h = int(round(68 * scale))
    feat_y = y_cursor
    feat_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fdraw = ImageDraw.Draw(feat_layer)
    fdraw.rounded_rectangle(
        [cx - feat_w // 2, feat_y, cx + feat_w // 2, feat_y + feat_h],
        radius=int(round(8 * scale)),
        fill=(15, 23, 42, 115),
        outline=(147, 197, 253, 55),
        width=max(1, int(round(1.2 * scale))),
    )
    img = Image.alpha_composite(img, feat_layer)
    draw = ImageDraw.Draw(img)

    font_feat = _load_font(FONT_REG_PATH, int(round(21 * scale)))
    draw.text(
        (cx, feat_y + int(round(22 * scale))),
        "SQLite WAL  •  PDF / Word / Excel",
        font=font_feat,
        fill=ICE_BLUE,
        anchor="mm",
    )
    draw.text(
        (cx, feat_y + int(round(47 * scale))),
        "SHA-256 Audit  •  Auto Backup",
        font=font_feat,
        fill=SOFT_SLATE,
        anchor="mm",
    )

    # Bottom version pill badge & feature caption
    pill_w = int(round(168 * scale))
    pill_h = int(round(34 * scale))
    pill_y = h - int(round(92 * scale))
    pill_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(pill_layer)
    pdraw.rounded_rectangle(
        [cx - pill_w // 2, pill_y, cx + pill_w // 2, pill_y + pill_h],
        radius=int(round(6 * scale)),
        fill=(15, 23, 42, 190),
        outline=SKY_BLUE + (150,),
        width=max(1, int(round(1.5 * scale))),
    )
    img = Image.alpha_composite(img, pill_layer)
    draw = ImageDraw.Draw(img)

    badge_text = "VERSION 2.0.0"
    draw.text(
        (cx, pill_y + pill_h // 2),
        badge_text,
        font=font_badge,
        fill=GOLD_ACCENT,
        anchor="mm",
    )

    footer_y = h - int(round(50 * scale))
    _draw_centered_text(
        draw, cx, footer_y, "Enterprise Finance Edition", font_footer, ICE_BLUE
    )

    # Downsample to exact target dimensions and convert to 24-bit RGB
    final_img = img.resize((target_w, target_h), Image.Resampling.LANCZOS).convert("RGB")
    return final_img


def render_small_logo(target_w: int, target_h: int) -> Image.Image:
    """
    Render the top-right wizard header image (55x55, 83x83, 110x110).
    Inno Setup's modern wizard header background is pure white (#FFFFFF),
    so we composite the rounded-square SPVC logo onto a crisp white canvas
    with a subtle soft shadow and framing.
    """
    ss = 4
    w = target_w * ss
    h = target_h * ss

    canvas = Image.new("RGBA", (w, h), WHITE + (255,))
    margin = max(4, int(round(w * 0.055)))
    icon_w = w - 2 * margin
    icon_h = h - 2 * margin

    # Subtle ambient drop shadow under the icon badge
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    radius = int(round(icon_w * 0.22))
    sdraw.rounded_rectangle(
        [margin + 2, margin + 4, margin + icon_w + 2, margin + icon_h + 4],
        radius=radius,
        fill=(15, 23, 42, 45),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=max(2, int(round(w * 0.03)))))
    canvas = Image.alpha_composite(canvas, shadow)

    raw_icon = Image.open(ICON_PATH).convert("RGBA")
    resized_icon = raw_icon.resize((icon_w, icon_h), Image.Resampling.LANCZOS)
    canvas.alpha_composite(resized_icon, (margin, margin))

    final_img = canvas.resize((target_w, target_h), Image.Resampling.LANCZOS).convert("RGB")
    return final_img


def main() -> None:
    if not ICON_PATH.is_file():
        raise FileNotFoundError(f"Missing source icon: {ICON_PATH}")
    if not FONT_BOLD_PATH.is_file() or not FONT_REG_PATH.is_file():
        raise FileNotFoundError(f"Missing Thai fonts in {FONT_BOLD_PATH.parent}")

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    generated = []

    for filename, w, h in LARGE_SPECS:
        img = render_large_banner(w, h)
        bmp_path = ASSETS_DIR / filename
        img.save(bmp_path, format="BMP")
        png_path = PREVIEW_DIR / (Path(filename).stem + ".png")
        img.save(png_path, format="PNG")
        generated.append((bmp_path, w, h))

    for filename, w, h in SMALL_SPECS:
        img = render_small_logo(w, h)
        bmp_path = ASSETS_DIR / filename
        img.save(bmp_path, format="BMP")
        png_path = PREVIEW_DIR / (Path(filename).stem + ".png")
        img.save(png_path, format="PNG")
        generated.append((bmp_path, w, h))

    # Verify exact dimensions, format, and 24-bit RGB mode
    for bmp_path, exp_w, exp_h in generated:
        with Image.open(bmp_path) as check:
            assert check.format == "BMP", f"{bmp_path.name}: expected BMP, got {check.format}"
            assert check.mode == "RGB", f"{bmp_path.name}: expected 24-bit RGB, got {check.mode}"
            assert check.size == (exp_w, exp_h), (
                f"{bmp_path.name}: expected {(exp_w, exp_h)}, got {check.size}"
            )
        print(f"OK: {bmp_path.name:22s} -> {exp_w}x{exp_h} (24-bit BMP, {bmp_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
