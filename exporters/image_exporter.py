"""Official Thai Receipt PNG Image Renderer using Pillow and bundled TH Sarabun fonts."""

import os
import re
import tempfile
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from core.config import (
    format_receipt_date_thai,
    get_base_dir,
    get_default_term,
    get_garuda_emblem_path,
    load_config,
    normalize_template_style,
    thai_baht_text,
)
from exporters.base import (
    BaseFinanceExporter,
    extract_common_receipt_fields,
    normalize_receipt_items as _normalize_items,
    resolve_faculty_and_major as _resolve_faculty_and_major,
    safe_float,
    safe_str,
)

# A4 proportion at ~150 DPI: crisp for zoomable preview, fast & compact on older PCs.
PAGE_WIDTH_PX = 1240
PAGE_HEIGHT_PX = 1754
MM_TO_PX = PAGE_WIDTH_PX / 210.0  # ~5.9048 px/mm

_FONT_PATH_CACHE: Optional[Tuple[str, str, bool]] = None
_FONT_OBJ_CACHE: Dict[Tuple[str, int], Any] = {}
_GARUDA_IMG_CACHE: Dict[Tuple[str, int], Image.Image] = {}


def _mm(value_mm: float) -> int:
    return int(round(value_mm * MM_TO_PX))


def _resolve_thai_font_paths() -> Tuple[str, str, bool]:
    """Locate bundled TH Sarabun fonts (falling back to Windows Tahoma if unavailable)."""
    global _FONT_PATH_CACHE
    if _FONT_PATH_CACHE is not None:
        reg, bold, is_sarabun = _FONT_PATH_CACHE
        if (not reg or os.path.exists(reg)) and (not bold or os.path.exists(bold)):
            return _FONT_PATH_CACHE

    base_dir = get_base_dir()
    bundled_dir = os.path.join(base_dir, "data", "fonts")
    user_fonts_dir = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")
    win_fonts_dir = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")

    sarabun_candidates = [
        (os.path.join(bundled_dir, "THSarabunNew.ttf"), os.path.join(bundled_dir, "THSarabunNew Bold.ttf")),
        (os.path.join(bundled_dir, "THSarabun.ttf"), os.path.join(bundled_dir, "THSarabun Bold.ttf")),
        (os.path.join(user_fonts_dir, "THSarabunNew.ttf"), os.path.join(user_fonts_dir, "THSarabunNew Bold.ttf")),
        (os.path.join(user_fonts_dir, "THSarabun.ttf"), os.path.join(user_fonts_dir, "THSarabun Bold.ttf")),
        (os.path.join(win_fonts_dir, "THSarabunNew.ttf"), os.path.join(win_fonts_dir, "THSarabunNew Bold.ttf")),
        (os.path.join(win_fonts_dir, "THSarabun.ttf"), os.path.join(win_fonts_dir, "THSarabun Bold.ttf")),
    ]
    for reg_path, bold_path in sarabun_candidates:
        if os.path.isfile(reg_path):
            _FONT_PATH_CACHE = (reg_path, bold_path if os.path.isfile(bold_path) else reg_path, True)
            return _FONT_PATH_CACHE

    tahoma_reg = os.path.join(win_fonts_dir, "tahoma.ttf")
    tahoma_bold = os.path.join(win_fonts_dir, "tahomabd.ttf")
    if os.path.isfile(tahoma_reg):
        _FONT_PATH_CACHE = (tahoma_reg, tahoma_bold if os.path.isfile(tahoma_bold) else tahoma_reg, False)
        return _FONT_PATH_CACHE

    _FONT_PATH_CACHE = ("", "", False)
    return _FONT_PATH_CACHE


def _get_font(size_px: int, bold: bool = False) -> Tuple[Any, bool]:
    reg_path, bold_path, is_sarabun = _resolve_thai_font_paths()
    font_path = bold_path if bold else reg_path
    if not font_path:
        return ImageFont.load_default(), False

    key = (font_path, int(size_px))
    cached = _FONT_OBJ_CACHE.get(key)
    if cached is not None:
        return cached, is_sarabun
    try:
        font = ImageFont.truetype(font_path, int(size_px))
        _FONT_OBJ_CACHE[key] = font
        return font, is_sarabun
    except Exception:
        return ImageFont.load_default(), False


def _get_garuda_image(target_width_px: int) -> Optional[Image.Image]:
    garuda_path = get_garuda_emblem_path()
    if not garuda_path or not os.path.isfile(garuda_path):
        return None
    key = (garuda_path, int(target_width_px))
    cached = _GARUDA_IMG_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        with Image.open(garuda_path) as raw:
            rgba = raw.convert("RGBA")
        ratio = target_width_px / max(1, rgba.width)
        target_h = max(1, int(round(rgba.height * ratio)))
        resized = rgba.resize((int(target_width_px), target_h), Image.Resampling.LANCZOS)
        _GARUDA_IMG_CACHE[key] = resized
        return resized
    except Exception:
        return None


def _measure_text_width(draw: ImageDraw.ImageDraw, text: str, font: Any) -> float:
    try:
        return float(draw.textlength(text, font=font))
    except Exception:
        bbox = draw.textbbox((0, 0), text, font=font)
        return float(bbox[2] - bbox[0])


def _fit_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width_px: float) -> str:
    txt = str(text or "")
    if not txt or max_width_px <= 0:
        return txt
    if _measure_text_width(draw, txt, font) <= max_width_px:
        return txt
    ellipsis = "..."
    lo, hi = 0, len(txt)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        candidate = txt[:mid].rstrip() + ellipsis
        if _measure_text_width(draw, candidate, font) <= max_width_px:
            lo = mid
        else:
            hi = mid - 1
    return (txt[:lo].rstrip() + ellipsis) if lo > 0 else ellipsis


def _draw_left(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: Any,
    fill: Tuple[int, int, int] = (0, 0, 0),
    max_width: Optional[float] = None,
) -> None:
    txt = _fit_text(draw, text, font, max_width) if max_width else str(text or "")
    draw.text((x, y), txt, font=font, fill=fill)


def _draw_right(
    draw: ImageDraw.ImageDraw,
    right_x: int,
    y: int,
    text: str,
    font: Any,
    fill: Tuple[int, int, int] = (0, 0, 0),
    max_width: Optional[float] = None,
) -> None:
    txt = _fit_text(draw, text, font, max_width) if max_width else str(text or "")
    w = _measure_text_width(draw, txt, font)
    draw.text((int(round(right_x - w)), y), txt, font=font, fill=fill)


def _draw_center(
    draw: ImageDraw.ImageDraw,
    left_x: int,
    width: int,
    y: int,
    text: str,
    font: Any,
    fill: Tuple[int, int, int] = (0, 0, 0),
) -> None:
    txt = _fit_text(draw, text, font, max(10, width - 8))
    w = _measure_text_width(draw, txt, font)
    cx = int(round(left_x + (width - w) / 2.0))
    draw.text((cx, y), txt, font=font, fill=fill)


def _draw_void_stamp(canvas: Image.Image, data: Dict[str, Any], is_sarabun: bool) -> Image.Image:
    """Overlay a crisp diagonal VOIDED watermark and notice box so voided receipts stand out clearly."""
    overlay = Image.new("RGBA", canvas.size, (255, 255, 255, 0))
    stamp_w, stamp_h = 760, 210
    stamp = Image.new("RGBA", (stamp_w, stamp_h), (255, 255, 255, 0))
    sd = ImageDraw.Draw(stamp)

    red_border = (185, 28, 28, 175)
    red_fill = (254, 226, 226, 90)
    sd.rounded_rectangle([(8, 8), (stamp_w - 8, stamp_h - 8)], radius=18, fill=red_fill, outline=red_border, width=8)
    sd.rounded_rectangle([(20, 20), (stamp_w - 20, stamp_h - 20)], radius=12, outline=(185, 28, 28, 140), width=3)

    f_big, _ = _get_font(78 if is_sarabun else 52, bold=True)
    f_sub, _ = _get_font(42 if is_sarabun else 28, bold=True)

    main_txt = "ยกเลิกแล้ว / VOIDED"
    mw = _measure_text_width(sd, main_txt, f_big)
    sd.text((int((stamp_w - mw) / 2), 28), main_txt, font=f_big, fill=(185, 28, 28, 195))

    reason = safe_str(data.get("void_reason"))
    sub_txt = f"สาเหตุ: {reason}" if reason else "เอกสารฉบับนี้ถูกยกเลิกในระบบแล้ว"
    sub_txt = _fit_text(sd, sub_txt, f_sub, stamp_w - 70)
    sw = _measure_text_width(sd, sub_txt, f_sub)
    sd.text((int((stamp_w - sw) / 2), 124), sub_txt, font=f_sub, fill=(153, 27, 27, 190))

    rotated = stamp.rotate(18, expand=True, resample=Image.Resampling.BICUBIC)
    px = (canvas.width - rotated.width) // 2
    py = int(canvas.height * 0.44) - rotated.height // 2
    overlay.alpha_composite(rotated, dest=(px, py))

    combined = Image.alpha_composite(canvas.convert("RGBA"), overlay)
    return combined.convert("RGB")


class ReceiptImageExporter(BaseFinanceExporter):
    """
    Renders official SPVC receipts directly to PNG images using Pillow and bundled TH Sarabun fonts.
    Matches the CLASSIC and MODERN layouts of PdfReceiptExporter, including Garuda emblem and VOIDED state.
    """

    def export(self, data: Dict[str, Any], metadata: Optional[Dict[str, Any]] = None) -> str:
        meta = metadata if isinstance(metadata, dict) else {}
        rcp = data if isinstance(data, dict) else {}

        raw_style = (
            rcp.get("template_style")
            or meta.get("bill_template_style")
            or load_config().get("bill_template_style", "CLASSIC")
        )
        style = normalize_template_style(raw_style)

        canvas = Image.new("RGB", (PAGE_WIDTH_PX, PAGE_HEIGHT_PX), (255, 255, 255))
        draw = ImageDraw.Draw(canvas)

        if style == "MODERN":
            is_sarabun = self._render_modern(canvas, draw, rcp, meta)
        else:
            is_sarabun = self._render_classic(canvas, draw, rcp, meta)

        raw_status = str(rcp.get("receipt_status", rcp.get("status", "ISSUED"))).upper()
        if raw_status == "VOIDED":
            canvas = _draw_void_stamp(canvas, rcp, is_sarabun)

        target_abs = os.path.abspath(self.save_path)
        parent_dir = os.path.dirname(target_abs)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)

        # Atomic write via temporary file in the same directory so readers never see a partial PNG
        fd, tmp_path = tempfile.mkstemp(prefix=".rcp_img_", suffix=".png", dir=parent_dir or None)
        os.close(fd)
        try:
            canvas.save(tmp_path, format="PNG", compress_level=4)
            os.replace(tmp_path, target_abs)
        except Exception:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass
            raise

        return os.path.realpath(target_abs)

    def _extract_common_fields(self, data: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
        return extract_common_receipt_fields(data, meta, self.college_name)

    def _render_classic(
        self,
        canvas: Image.Image,
        draw: ImageDraw.ImageDraw,
        data: Dict[str, Any],
        meta: Dict[str, Any],
    ) -> bool:
        f_title, is_sarabun = _get_font(44, bold=True)
        if not is_sarabun:
            f_title, _ = _get_font(30, bold=True)
        f_tbl_hdr, _ = _get_font(36 if is_sarabun else 24, bold=True)
        f_body, _ = _get_font(34 if is_sarabun else 22, bold=False)
        f_body_b, _ = _get_font(34 if is_sarabun else 22, bold=True)
        f_small, _ = _get_font(30 if is_sarabun else 20, bold=False)

        info = self._extract_common_fields(data, meta)
        black = (0, 0, 0)

        # 1. Center Top Garuda Emblem
        garuda = _get_garuda_image(_mm(25.0))
        if garuda is not None:
            canvas.paste(garuda, (_mm(92.5), _mm(10.5)), garuda)

        # 2. Header Two-Column Layout
        left_x = _mm(16.0)
        right_x = _mm(130.0)
        left_max_w = _mm(108.0)
        right_max_w = _mm(64.0)

        _draw_left(draw, left_x, _mm(13.0), "ใบเสร็จรับเงิน", f_title, black, _mm(72.0))
        _draw_left(draw, right_x, _mm(14.5), f"เลขที่  {info['rcp_no']}", f_body, black, right_max_w)

        _draw_left(draw, left_x, _mm(22.5), "ในราชการกรมอาชีวศึกษา", f_body, black, _mm(75.0))
        _draw_left(draw, right_x, _mm(22.5), f"ที่ทำการ  {info['college']}", f_body, black, right_max_w)

        _draw_left(draw, left_x, _mm(30.0), "กระทรวงศึกษาธิการ", f_body, black, _mm(75.0))
        _draw_left(draw, right_x, _mm(30.0), f"วันที่  {info['rcp_date_th']}", f_body, black, right_max_w)

        _draw_left(draw, left_x, _mm(38.0), f"ได้รับเงินจาก  {info['stu_name']}", f_body, black, left_max_w)
        _draw_left(draw, right_x, _mm(38.0), f"รหัสประจำตัว  {info['stu_code']}", f_body, black, right_max_w)

        _draw_left(draw, left_x, _mm(46.0), f"ภาค/ปีการศึกษา  {info['term_code']}", f_body, black, left_max_w)
        _draw_left(draw, right_x, _mm(46.0), f"คณะ  {info['faculty_name']}", f_body, black, right_max_w)

        _draw_left(draw, left_x, _mm(54.0), f"แผนกวิชา  {info['major_name']}", f_body, black, left_max_w)
        _draw_left(draw, right_x, _mm(54.0), f"ชั้น  {info['cls_grp']}", f_body, black, right_max_w)

        # 3. Items Table Header
        hdr_top_y = _mm(64.5)
        hdr_btm_y = _mm(73.0)
        x_start = _mm(16.0)
        x_end = _mm(194.0)
        draw.line([(x_start, hdr_top_y), (x_end, hdr_top_y)], fill=black, width=2)
        draw.line([(x_start, hdr_btm_y), (x_end, hdr_btm_y)], fill=black, width=2)

        _draw_center(draw, x_start, _mm(126.0), _mm(65.6), "รายการ", f_tbl_hdr, black)
        _draw_right(draw, _mm(192.0), _mm(65.6), "จำนวนเงิน", f_tbl_hdr, black)

        # 4. Items Rows
        cur_y_mm = 77.5
        max_items_y_mm = 236.0
        for it in info["items"]:
            if cur_y_mm > max_items_y_mm:
                break
            iname = safe_str(it.get("item_name"))
            qty = safe_float(it.get("quantity"), default=1.0)
            uprice = safe_float(it.get("unit_price"))
            ltotal = safe_float(it.get("line_total"))
            if qty > 1.0:
                iname_display = f"{iname} ({qty:,.0f} หน่วย x {uprice:,.2f})"
            else:
                iname_display = iname

            _draw_left(draw, x_start, _mm(cur_y_mm), iname_display, f_body, black, _mm(130.0))
            _draw_right(draw, _mm(192.0), _mm(cur_y_mm), f"{ltotal:,.2f}", f_body, black, _mm(44.0))
            cur_y_mm += 9.0

        if info["raw_status"] == "VOIDED":
            void_y_mm = min(226.0, max(cur_y_mm + 10.0, 185.0))
            _draw_center(
                draw,
                x_start,
                x_end - x_start,
                _mm(void_y_mm),
                "*** ใบเสร็จรับเงินฉบับนี้ถูกยกเลิกแล้ว (VOIDED) ***",
                f_tbl_hdr,
                (185, 28, 28),
            )
            if info["void_reason"] or info["voided_at"]:
                detail_parts = []
                if info["void_reason"]:
                    detail_parts.append(f"เหตุผล: {info['void_reason']}")
                if info["voided_at"]:
                    detail_parts.append(f"วันที่ยกเลิก: {info['voided_at']}")
                _draw_center(
                    draw,
                    x_start,
                    x_end - x_start,
                    _mm(void_y_mm + 8.0),
                    "  |  ".join(detail_parts),
                    f_small,
                    (153, 27, 27),
                )

        if info["remark"]:
            rem_y_mm = min(242.0, max(cur_y_mm + 4.0, 236.0))
            _draw_left(draw, x_start, _mm(rem_y_mm), f"หมายเหตุ: {info['remark']}", f_small, (51, 65, 85), _mm(175.0))

        # 5. Bottom Total Bar
        total_top_mm = max(min(cur_y_mm + 8.0, 252.0), 252.0)
        total_btm_mm = total_top_mm + 9.0
        draw.line([(x_start, _mm(total_top_mm)), (x_end, _mm(total_top_mm))], fill=black, width=2)
        draw.line([(x_start, _mm(total_btm_mm)), (x_end, _mm(total_btm_mm))], fill=black, width=2)

        _draw_center(draw, _mm(24.0), _mm(106.0), _mm(total_top_mm + 1.4), info["baht_txt"], f_body, black)
        _draw_right(draw, _mm(192.0), _mm(total_top_mm + 1.4), f"รวม        {info['net_val']:,.2f}", f_body_b, black)

        # 6. Footer & Signature Section
        line1_mm = total_btm_mm + 5.0
        line2_mm = total_btm_mm + 12.5
        line3_mm = total_btm_mm + 20.0

        _draw_center(draw, _mm(24.0), _mm(106.0), _mm(line1_mm), "(ตัวอักษร)", f_body, black)
        _draw_center(draw, _mm(24.0), _mm(106.0), _mm(line2_mm), "ไว้เป็นการถูกต้องแล้ว", f_body, black)

        sig_x = _mm(120.0)
        _draw_left(draw, sig_x, _mm(line2_mm), "ลงชื่อ ............................................. ผู้รับเงิน", f_body, black)
        _draw_left(draw, sig_x, _mm(line3_mm), "(ตำแหน่ง)", f_body, black)
        _draw_center(draw, _mm(142.0), _mm(44.0), _mm(line3_mm), info["position"], f_body, black)

        return is_sarabun

    def _render_modern(
        self,
        canvas: Image.Image,
        draw: ImageDraw.ImageDraw,
        data: Dict[str, Any],
        meta: Dict[str, Any],
    ) -> bool:
        f_title, is_sarabun = _get_font(46, bold=True)
        if not is_sarabun:
            f_title, _ = _get_font(31, bold=True)
        f_tbl_hdr, _ = _get_font(36 if is_sarabun else 24, bold=True)
        f_body, _ = _get_font(34 if is_sarabun else 22, bold=False)
        f_body_b, _ = _get_font(34 if is_sarabun else 22, bold=True)
        f_lbl, _ = _get_font(32 if is_sarabun else 21, bold=True)
        f_small, _ = _get_font(26 if is_sarabun else 18, bold=False)

        info = self._extract_common_fields(data, meta)
        navy = (15, 23, 42)
        slate_dark = (30, 41, 59)
        slate_muted = (71, 85, 105)
        slate_soft = (100, 116, 139)
        border_col = (203, 213, 225)
        divider_col = (226, 232, 240)
        card_bg = (248, 250, 252)
        total_bg = (241, 245, 249)

        x_start = _mm(16.0)
        x_end = _mm(194.0)

        # Top Executive Accent Bar
        draw.rectangle([x_start, _mm(8.5), x_end, _mm(9.9)], fill=navy)
        draw.line([(x_start, _mm(10.6)), (x_end, _mm(10.6))], fill=(148, 163, 184), width=2)

        # 1. Garuda Emblem
        garuda = _get_garuda_image(_mm(25.0))
        if garuda is not None:
            canvas.paste(garuda, (_mm(92.5), _mm(11.8)), garuda)

        # 2. Left Header
        _draw_left(draw, x_start, _mm(13.2), "ใบเสร็จรับเงิน", f_title, navy, _mm(72.0))
        _draw_left(draw, x_start, _mm(22.2), "ในราชการกรมอาชีวศึกษา", f_body, slate_dark, _mm(75.0))
        _draw_left(draw, x_start, _mm(29.2), "กระทรวงศึกษาธิการ", f_body, slate_dark, _mm(75.0))

        # Right Document Meta Box
        draw.rectangle([_mm(125.0), _mm(13.0), x_end, _mm(36.5)], fill=card_bg, outline=border_col, width=2)
        draw.rectangle([_mm(125.0), _mm(13.0), _mm(127.0), _mm(36.5)], fill=navy)

        rx_lbl = _mm(128.5)
        rx_val = _mm(143.5)
        val_max = _mm(49.5)
        f_college, _ = _get_font(30 if is_sarabun else 20, bold=False)
        _draw_left(draw, rx_lbl, _mm(14.2), "เลขที่", f_lbl, slate_muted)
        _draw_left(draw, rx_val, _mm(14.0), info["rcp_no"], f_body_b, navy, val_max)

        _draw_left(draw, rx_lbl, _mm(21.4), "ที่ทำการ", f_lbl, slate_muted)
        _draw_left(draw, rx_val, _mm(21.6), info["college"], f_college, navy, val_max)

        _draw_left(draw, rx_lbl, _mm(28.6), "วันที่", f_lbl, slate_muted)
        _draw_left(draw, rx_val, _mm(28.6), info["rcp_date_th"], f_body, navy, val_max)

        # 3. Student Information Card
        draw.rectangle([x_start, _mm(39.5), x_end, _mm(63.5)], fill=card_bg, outline=border_col, width=2)
        draw.rectangle([x_start, _mm(39.5), _mm(18.0), _mm(63.5)], fill=slate_dark)
        draw.line([(_mm(18.0), _mm(47.5)), (x_end, _mm(47.5))], fill=divider_col, width=1)
        draw.line([(_mm(18.0), _mm(55.5)), (x_end, _mm(55.5))], fill=divider_col, width=1)
        draw.line([(_mm(125.0), _mm(39.5)), (_mm(125.0), _mm(63.5))], fill=divider_col, width=1)

        _draw_left(draw, _mm(20.0), _mm(40.5), "ได้รับเงินจาก", f_lbl, slate_muted)
        _draw_left(draw, _mm(47.0), _mm(40.3), info["stu_name"], f_body_b, navy, _mm(76.0))
        _draw_left(draw, _mm(128.0), _mm(40.5), "รหัสประจำตัว", f_lbl, slate_muted)
        _draw_left(draw, _mm(153.0), _mm(40.3), info["stu_code"], f_body_b, navy, _mm(39.0))

        _draw_left(draw, _mm(20.0), _mm(48.5), "ภาค/ปีการศึกษา", f_lbl, slate_muted)
        _draw_left(draw, _mm(50.0), _mm(48.5), info["term_code"], f_body, navy, _mm(72.0))
        _draw_left(draw, _mm(128.0), _mm(48.5), "คณะ", f_lbl, slate_muted)
        _draw_left(draw, _mm(143.0), _mm(48.5), info["faculty_name"], f_body, navy, _mm(49.0))

        _draw_left(draw, _mm(20.0), _mm(56.3), "แผนกวิชา", f_lbl, slate_muted)
        _draw_left(draw, _mm(47.0), _mm(56.3), info["major_name"], f_body, navy, _mm(76.0))
        _draw_left(draw, _mm(128.0), _mm(56.3), "ชั้น", f_lbl, slate_muted)
        _draw_left(draw, _mm(143.0), _mm(56.3), info["cls_grp"], f_body, navy, _mm(49.0))

        # 4. Items Table
        hdr_top_mm = 66.5
        hdr_btm_mm = 75.3
        col_split_x = _mm(152.0)

        draw.rectangle([x_start, _mm(hdr_top_mm), x_end, _mm(hdr_btm_mm)], fill=navy)
        draw.line([(col_split_x, _mm(hdr_top_mm)), (col_split_x, _mm(hdr_btm_mm))], fill=slate_muted, width=1)
        _draw_center(draw, x_start, col_split_x - x_start, _mm(hdr_top_mm + 1.3), "รายการ", f_tbl_hdr, (255, 255, 255))
        _draw_right(draw, _mm(191.0), _mm(hdr_top_mm + 1.3), "จำนวนเงิน", f_tbl_hdr, (255, 255, 255))

        cur_y_mm = hdr_btm_mm
        row_h_mm = 9.2
        max_items_y_mm = 236.0
        for idx, it in enumerate(info["items"]):
            if cur_y_mm > max_items_y_mm:
                break
            iname = safe_str(it.get("item_name"))
            qty = safe_float(it.get("quantity"), default=1.0)
            uprice = safe_float(it.get("unit_price"))
            ltotal = safe_float(it.get("line_total"))
            if qty > 1.0:
                iname_display = f"{iname} ({qty:,.0f} หน่วย x {uprice:,.2f})"
            else:
                iname_display = iname

            if idx % 2 == 1:
                draw.rectangle([x_start + 1, _mm(cur_y_mm), x_end - 1, _mm(cur_y_mm + row_h_mm)], fill=card_bg)
            draw.line([(x_start, _mm(cur_y_mm + row_h_mm)), (x_end, _mm(cur_y_mm + row_h_mm))], fill=divider_col, width=1)

            _draw_left(draw, _mm(20.0), _mm(cur_y_mm + 1.4), iname_display, f_body, navy, _mm(128.0))
            _draw_right(draw, _mm(191.0), _mm(cur_y_mm + 1.4), f"{ltotal:,.2f}", f_body_b, navy, _mm(37.0))
            cur_y_mm += row_h_mm

        total_top_mm = 250.0
        total_btm_mm = total_top_mm + 9.5

        draw.rectangle([x_start, _mm(hdr_top_mm), x_end, _mm(total_top_mm)], outline=border_col, width=2)
        draw.line([(col_split_x, _mm(hdr_btm_mm)), (col_split_x, _mm(total_top_mm))], fill=border_col, width=2)

        if info["raw_status"] == "VOIDED":
            void_y_mm = min(224.0, max(cur_y_mm + 10.0, 185.0))
            _draw_center(
                draw,
                x_start,
                x_end - x_start,
                _mm(void_y_mm),
                "*** ใบเสร็จรับเงินฉบับนี้ถูกยกเลิกแล้ว (VOIDED) ***",
                f_tbl_hdr,
                (185, 28, 28),
            )
            if info["void_reason"] or info["voided_at"]:
                detail_parts = []
                if info["void_reason"]:
                    detail_parts.append(f"เหตุผล: {info['void_reason']}")
                if info["voided_at"]:
                    detail_parts.append(f"วันที่ยกเลิก: {info['voided_at']}")
                _draw_center(
                    draw,
                    x_start,
                    x_end - x_start,
                    _mm(void_y_mm + 8.0),
                    "  |  ".join(detail_parts),
                    f_small,
                    (153, 27, 27),
                )

        if info["remark"]:
            _draw_left(draw, _mm(20.0), _mm(total_top_mm - 7.8), f"หมายเหตุ: {info['remark']}", f_small, slate_muted, _mm(128.0))

        # 5. Bottom Total Bar
        draw.rectangle([x_start, _mm(total_top_mm), x_end, _mm(total_btm_mm)], fill=total_bg, outline=navy, width=3)
        draw.line([(col_split_x, _mm(total_top_mm)), (col_split_x, _mm(total_btm_mm))], fill=navy, width=2)

        _draw_center(draw, _mm(20.0), col_split_x - _mm(22.0), _mm(total_top_mm + 1.5), info["baht_txt"], f_body_b, navy)
        _draw_right(draw, _mm(191.0), _mm(total_top_mm + 1.5), f"รวม      {info['net_val']:,.2f}", f_body_b, navy)

        # 6. Footer Verification & Signature Box
        line1_mm = total_btm_mm + 4.5
        line2_mm = total_btm_mm + 11.8
        line3_mm = total_btm_mm + 19.2

        _draw_center(draw, _mm(20.0), _mm(95.0), _mm(line1_mm), "(ตัวอักษร)", f_body, slate_muted)
        _draw_center(draw, _mm(20.0), _mm(95.0), _mm(line2_mm), "ไว้เป็นการถูกต้องแล้ว", f_body_b, navy)
        _draw_left(draw, x_start, _mm(line3_mm + 1.2), f"REF: {info['rcp_no']} • {info['college']}", f_small, slate_soft, _mm(98.0))

        sig_box_x = _mm(118.0)
        draw.rectangle([sig_box_x, _mm(total_btm_mm + 3.0), x_end, _mm(total_btm_mm + 26.5)], fill=card_bg, outline=border_col, width=2)
        _draw_left(draw, sig_box_x + _mm(2.5), _mm(line2_mm - 1.5), "ลงชื่อ .......................................... ผู้รับเงิน", f_body, navy)
        _draw_left(draw, sig_box_x + _mm(2.5), _mm(line3_mm - 0.5), "(ตำแหน่ง)", f_body, navy)
        _draw_center(draw, sig_box_x + _mm(24.0), _mm(44.0), _mm(line3_mm - 0.5), info["position"], f_body_b, navy)

        return is_sarabun


def render_receipt_to_image(
    receipt_data: Dict[str, Any],
    save_path: str,
    config: Optional[Dict[str, Any]] = None,
) -> str:
    """Convenience wrapper to render a receipt dictionary directly to a PNG file."""
    meta = config if isinstance(config, dict) else {}
    college_name = str(meta.get("college_name") or "วิทยาลัยอาชีวศึกษาสุพรรณบุรี")
    exporter = ReceiptImageExporter(save_path=save_path, college_name=college_name)
    return exporter.export(receipt_data, metadata=meta)
