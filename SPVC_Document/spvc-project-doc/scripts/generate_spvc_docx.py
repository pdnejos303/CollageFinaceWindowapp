#!/usr/bin/env python3
"""
SPVC Project Report Word (.docx) Generator (v2.1 — Zero-Vision)
===============================================================
Generates an SPVC / OVEC (สอศ.) formatted Thai vocational project report (.docx)
from a structured UTF-8 YAML specification OR modular project directory
(`meta.yaml` + `chapters/*.md` / `chapters/*.yaml`, plus YAML `!include` tags),
100% backward-compatible with v1.0/v1.1/v1.2 single-file YAML configs.

CLI:
    python scripts/generate_spvc_docx.py --input <yaml_or_dir> --output <out.docx> [--check-only] [--compact]
    python scripts/generate_spvc_docx.py --init-scaffold <out_dir> [--level pws|pwch|pwc] [--mode report|proposal|manual]
"""

from __future__ import annotations

import argparse
import io
import math
import re
import sys
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

# Ensure sibling scripts (lint_spvc_input.py) are importable from any working directory
_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from lint_spvc_input import (  # noqa: E402
    KNOWN_SETTINGS_KEYS,
    format_lint_report,
    lint_spvc_data,
    load_spvc_input,
    select_chapters,
)

try:
    from pythainlp.tokenize import word_tokenize as _thai_word_tokenize
except Exception:
    _thai_word_tokenize = None

# Ensure UTF-8 output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Printable width on A4 Portrait (210mm = 8.2677 in) with Left 1.5 in + Right 1.0 in margins
A4_W_DXA = 11906  # 210 mm
A4_H_DXA = 16838  # 297 mm
MAX_CONTENT_WIDTH_IN = 5.77
MAX_CONTENT_WIDTH_DXA = 8308  # 5.77 in * 1440 dxa/in
MAX_FIGURE_HEIGHT_IN = 7.20   # Leaves room for caption + source on A4 (9.19 in printable height)

# Printable area on A4 Landscape (297x210 mm = 11.69x8.27 in) with Top 1.5 in (binding), L/R/B 1.0 in
MAX_LANDSCAPE_CONTENT_WIDTH_IN = 9.69
MAX_LANDSCAPE_CONTENT_WIDTH_DXA = 13954  # 9.69 in * 1440 dxa/in
MAX_LANDSCAPE_FIGURE_HEIGHT_IN = 4.95    # Leaves room for caption + source on Landscape A4 (5.77 in printable height)

CODE_FONT_NAME = "Consolas"
MATH_FONT_NAME = "Cambria Math"
OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REF_TOKEN_RE = re.compile(r"\{\{ref:([A-Za-z0-9_.\-]+)\}\}")

# Zero-width Thai combining marks (above/below vowels & tone marks) that add 0 horizontal width
THAI_COMBINING_MARKS = frozenset(
    "\u0E31\u0E34\u0E35\u0E36\u0E37\u0E38\u0E39\u0E3A"
    "\u0E47\u0E48\u0E49\u0E4A\u0E4B\u0E4C\u0E4D\u0E4E"
)
INLINE_MARKERS_STRIP_RE = re.compile(r"\*\*|\*(?!\s)|(?<!\s)\*|\^|~")


def _safe_str(val: Any, default: str = "") -> str:
    """Safely convert any YAML value to string without turning None into 'None'."""
    if val is None:
        return default
    return str(val)


def _cell_plain_text(cell_val: Any) -> str:
    """Extract plain string from a table cell (scalar or dict cell spec)."""
    if isinstance(cell_val, dict):
        return _safe_str(cell_val.get("text"))
    return _safe_str(cell_val)


def _visual_char_len(val: Any) -> float:
    """Measure horizontal visual length ignoring Thai combining marks and inline formatting syntax."""
    txt = _cell_plain_text(val)
    if not txt:
        return 0.0
    txt = INLINE_MARKERS_STRIP_RE.sub("", txt)
    best = 0.0
    for line in txt.split("\n"):
        cnt = sum(1 for ch in line if ch not in THAI_COMBINING_MARKS and ch != "\u200b")
        if cnt > best:
            best = float(cnt)
    return best


def _clamp_widths_sum(widths: list[float], max_w: float, *, respect_small: bool = False) -> list[float]:
    """Ensure rounded column widths NEVER overflow max_w without inflating explicit narrow columns."""
    if not widths:
        return []
    n = len(widths)
    # When user provides explicit col_widths/col_widths_in (respect_small=True), NEVER raise
    # narrow columns (e.g. 0.19" week columns in a 20-col Gantt) above their requested width!
    if respect_small:
        min_w = 0.08
    else:
        min_w = min(0.35, max(0.08, math.floor((max_w / n) * 1000.0) / 1000.0))
    out = [round(max(min_w, float(w)), 3) for w in widths]
    if sum(out) > max_w:
        scale = max_w / sum(out)
        out = [round(max(0.08 if respect_small else min_w, w * scale), 3) for w in out]
    excess = round(sum(out) - max_w, 3)
    if excess > 0 and out:
        idx_max = max(range(n), key=lambda i: out[i])
        out[idx_max] = round(max(min_w, out[idx_max] - excess), 3)
    while out and sum(out) > max_w + 1e-6:
        idx_max = max(range(n), key=lambda i: out[i])
        if out[idx_max] <= min_w + 1e-4:
            # All columns at floor; trim uniformly to stay strictly <= max_w
            step = math.ceil(((sum(out) - max_w) / n) * 1000.0) / 1000.0
            out = [round(max(0.05, w - step), 3) for w in out]
            break
        out[idx_max] = round(out[idx_max] - 0.001, 3)
    return out


def _en_sort_key(text: str) -> str:
    s = re.sub(r"^[^A-Za-z0-9]+", "", _safe_str(text)).strip().rstrip(".")
    return re.sub(r"\s+", " ", s).casefold()


def _norm_author_key(author: str) -> str:
    return re.sub(r"\s+", " ", _safe_str(author)).strip().rstrip(".").casefold()

SUMMARY_ROW_PREFIXES = (
    "รวม",
    "รวมทั้งหมด",
    "รวมทั้งสิ้น",
    "รวมงบประมาณ",
    "รวมเฉลี่ย",
    "ค่าเฉลี่ยรวม",
    "ผลรวม",
    "total",
    "grand total",
)

_CAPTION_FONT_CACHE: dict[tuple[str, float], Any] = {}


def _measure_caption_prefix_in(prefix_text: str, font_name: str, size_pt: float) -> float:
    """
    Measure exact width (in inches) of a bold table caption prefix such as 'ตารางที่ 1  '
    or 'ตารางที่ 10  ' so wrapped line 2 aligns directly under the first character of the title.
    """
    cache_key = (font_name.lower(), size_pt)
    if cache_key not in _CAPTION_FONT_CACHE:
        loaded = None
        fonts_dir = Path("C:/Windows/Fonts")
        if fonts_dir.is_dir():
            norm = re.sub(r"[^a-z0-9]", "", font_name.lower())
            candidates = []
            if "sarabunnew" in norm:
                candidates.extend(["THSarabunNew Bold.ttf", "THSarabun Bold.ttf"])
            elif "sarabun" in norm:
                candidates.extend(["THSarabun Bold.ttf", "THSarabunNew Bold.ttf"])
            elif "angsana" in norm:
                candidates.extend(["angsab.ttf", "angsau.ttf"])
            elif "cordia" in norm:
                candidates.extend(["cordiab.ttf", "cordiau.ttf"])
            for cname in candidates:
                cpath = fonts_dir / cname
                if cpath.is_file():
                    try:
                        loaded = ImageFont.truetype(str(cpath), int(round(size_pt * 96.0 / 72.0)))
                        break
                    except Exception:
                        pass
        _CAPTION_FONT_CACHE[cache_key] = loaded

    font_obj = _CAPTION_FONT_CACHE[cache_key]
    if font_obj is not None:
        try:
            w_px = float(font_obj.getlength(prefix_text))
            return round(max(0.45, min(w_px / 96.0, 1.50)), 3)
        except Exception:
            pass

    # Calibrated fallback for TH Sarabun New 16 pt bold (scaled proportionally by size_pt)
    scale = size_pt / 16.0
    non_combining = sum(1 for ch in prefix_text if ch not in THAI_NO_BREAK_BEFORE)
    return round(max(0.45, min(non_combining * 0.072 * scale, 1.50)), 3)

INLINE_FMT_RE = re.compile(
    r"(\*\*[^*\n]+?\*\*|\*(?!\s)[^*\n]+?(?<!\s)\*|\^(?!\s)[^\^\n]+?(?<!\s)\^|~(?!\s)[^~\n]+?(?<!\s)~)"
)
BRACKET_OR_REF_RE = re.compile(r"(\[[^\[\]\n]+\]|\{\{ref:[^\}\n]+\}\})")
THAI_SPAN_RE = re.compile(r"[\u0E00-\u0E7F]{6,}")
# Thai vowels, tone marks, and repetition/abbreviation signs that must never start a wrapped line
THAI_NO_BREAK_BEFORE = set(
    "\u0E2F\u0E30\u0E31\u0E32\u0E33\u0E34\u0E35\u0E36\u0E37\u0E38\u0E39\u0E3A"
    "\u0E45\u0E46\u0E47\u0E48\u0E49\u0E4A\u0E4B\u0E4C\u0E4D\u0E4E"
)

# Thai Royal Institute Dictionary collation order
_THAI_LEADING_VOWELS = frozenset("\u0E40\u0E41\u0E42\u0E43\u0E44")  # เ แ โ ใ ไ
_THAI_DIACRITIC_ORDER = {
    "\u0E47": 1,  # ็
    "\u0E48": 2,  # ่
    "\u0E49": 3,  # ้
    "\u0E4A": 4,  # ๊
    "\u0E4B": 5,  # ๋
    "\u0E4C": 6,  # ์
    "\u0E4D": 7,  # ํ
}
_THAI_BASE_SEQ = (
    "กขฃคฅฆงจฉชซฌญฎฏฐฑฒณดตถทธนบปผฝพฟภมยรฤลฦวศษสหฬอฮ"
    "ะัาำิีึืุูเแโใไ"
)
_THAI_BASE_ORDER = {ch: idx + 1 for idx, ch in enumerate(_THAI_BASE_SEQ)}


def thai_royal_institute_sort_key(text: str) -> tuple[list[int], list[int], str]:
    """
    Compute Thai Royal Institute Dictionary (พจนานุกรม ฉบับราชบัณฑิตยสถาน) sort key:
    - Reorders leading vowels (เ แ โ ใ ไ) after their following base consonant.
    - Primary weight: consonants ก-ฮ followed by vowels in dictionary order.
    - Secondary weight: tone marks / diacritics (็ ่ ้ ๊ ๋ ์).
    """
    s = re.sub(r"^\s+", "", _safe_str(text)).strip()
    chars = list(s)
    reordered: list[str] = []
    i = 0
    n = len(chars)
    while i < n:
        ch = chars[i]
        if ch in _THAI_LEADING_VOWELS and i + 1 < n and ("\u0E01" <= chars[i + 1] <= "\u0E2E"):
            reordered.append(chars[i + 1])
            reordered.append(ch)
            i += 2
        else:
            reordered.append(ch)
            i += 1

    primary: list[int] = []
    secondary: list[int] = []
    for ch in reordered:
        if ch in _THAI_DIACRITIC_ORDER:
            secondary.append(_THAI_DIACRITIC_ORDER[ch])
        elif ch in _THAI_BASE_ORDER:
            primary.append(_THAI_BASE_ORDER[ch])
        elif ch.isspace() or ch in ".,;:()[]\"'-–—":
            continue
        else:
            primary.append(1000 + ord(ch.lower()))
    return (primary, secondary, _norm_author_key(s))


# Thai compound words and proper nouns that must NEVER be split across wrapped lines (OVEC p. 79 rule 4)
_THAI_PROTECTED_WORDS = (
    "รายงาน",
    "บุญชม",
    "ศรีสะอาด",
    "แฮช",
    "ทุกรอบ",
    "แดชบอร์ด",
    "มาตรฐาน",
    "การเงิน",
    "ค่าธรรมเนียม",
    "ใบเสร็จรับเงิน",
    "นักศึกษา",
    "วิทยาลัย",
    "อาชีวศึกษา",
    "สุพรรณบุรี",
    "สมรรถนะ",
    "วิชาชีพ",
    "โครงงาน",
    "ประสิทธิภาพ",
    "พึงพอใจ",
    "ฐานข้อมูล",
    "โปรแกรม",
    "เดสก์ท็อป",
    "ออฟไลน์",
    "ลูกโซ่",
    "ลูกโซ่แฮช",
    "ประจำวัน",
    "ส่วนเบี่ยงเบน",
    "ความพึงพอใจ",
    "ความปลอดภัย",
    "ความถูกต้อง",
    "ความสมบูรณ์",
    "ความต้องการ",
    "ความเที่ยงตรง",
    "ความสอดคล้อง",
    "ความน่าเชื่อถือ",
    "ความสะดวก",
    "ความรวดเร็ว",
    "ยกห้องเรียน",
    "คลังภาพ",
    "การรายงาน",
    "การประเมิน",
    "การตรวจจับ",
    "วิทยาการ",
)
# Standalone valid 1-char Thai words that may safely start/end a wrapped line
_THAI_VALID_SINGLE_CHAR_WORDS = frozenset({"ณ", "ก", "ข", "ค", "ง"})


def _split_long_thai_compound(tok: str) -> list[str]:
    """
    Split overly long Thai compound tokens (e.g., 'ความพึงพอใจ') only at clean
    prefix/word boundaries ('ความ'/'การ' + sub-tokens) so narrow table headers
    never force Word into mid-syllable character wrapping ('พึงพ / อใจ').
    """
    if len(tok) < 10 or _thai_word_tokenize is None:
        return [tok]
    for pref in ("ความ", "การ"):
        if tok.startswith(pref) and len(tok) - len(pref) >= 4:
            rem = tok[len(pref):]
            if rem[0] not in THAI_NO_BREAK_BEFORE:
                if rem in _THAI_PROTECTED_WORDS:
                    return [pref, rem]
                sub = _thai_word_tokenize(rem, engine="newmm", keep_whitespace=False)
                if len(sub) > 1 and all(len(s) >= 2 for s in sub):
                    return [pref] + sub
                return [pref, rem]
    return [tok]


def add_thai_zwsp(text: str, *, allow_compound_split: bool = False) -> str:
    """
    Insert invisible zero-width space (U+200B) word-break hints inside contiguous
    Thai spans (>= 6 Thai chars) using pythainlp newmm so Microsoft Word wraps
    Thai text cleanly at real word boundaries under thaiDistribute and in narrow
    table headers/cells even when Thai Proofing Tools are not active.
    - NEVER breaks before combining vowels/tone marks OR after leading vowels (เ แ โ ใ ไ).
    - NEVER leaves a dangling 1-char Thai fragment (e.g. 'แฮ / ช').
    - NEVER breaks protected Thai compounds/proper nouns ('ความพึงพอใจ', 'ความปลอดภัย', 'ยกห้องเรียน', 'คลังภาพ', etc.).
    - Compound prefix splitting ('ความ'/'การ') is DISABLED in body prose (allow_compound_split=False)
      and enabled only inside narrow table cells (< 1.30 in).
    - NEVER touches `[...]` bracket tokens or `{{ref:...}}` tokens.
    """
    safe = _safe_str(text)
    if not safe or _thai_word_tokenize is None:
        return safe

    def _seg(match: re.Match[str]) -> str:
        span = match.group(0)
        raw_tokens = _thai_word_tokenize(span, engine="newmm", keep_whitespace=False)
        tokens: list[str] = []
        for t in raw_tokens:
            if not t:
                continue
            if allow_compound_split:
                tokens.extend(_split_long_thai_compound(t))
            else:
                tokens.append(t)
        if len(tokens) <= 1:
            return span
        merged: list[str] = []
        for tok in tokens:
            if not tok:
                continue
            base_len = sum(1 for ch in tok if ch not in THAI_NO_BREAK_BEFORE)
            # Never start a chunk with combining vowel/tone mark, leave a trailing leading vowel (เ แ โ ใ ไ),
            # or strand a 1-char Thai fragment (like 'ช' in 'แฮช')
            is_tiny_frag = (base_len <= 1 and tok not in _THAI_VALID_SINGLE_CHAR_WORDS)
            if merged and (
                tok[0] in THAI_NO_BREAK_BEFORE
                or merged[-1][-1] in _THAI_LEADING_VOWELS
                or is_tiny_frag
            ):
                merged[-1] += tok
            else:
                merged.append(tok)
        joined = "\u200b".join(merged)
        # Re-fuse any protected Thai compound/proper noun that newmm may have split (e.g., ราย\u200bงาน, บุญ\u200bชม, ทุ\u200bกรอบ)
        for pw in _THAI_PROTECTED_WORDS:
            if pw in span:
                pat = "\u200b?".join(re.escape(ch) for ch in pw)
                joined = re.sub(pat, pw, joined)
        return joined

    parts = BRACKET_OR_REF_RE.split(safe)
    out: list[str] = []
    for idx, part in enumerate(parts):
        if not part:
            continue
        if idx % 2 == 1:
            # Never inject ZWSP inside [...] placeholders, [ออนไลน์], or {{ref:...}} tokens
            # so Word Ctrl+F, OOXML validators, and programmatic regex checks see exact verbatim text.
            out.append(part)
        else:
            out.append(THAI_SPAN_RE.sub(_seg, part))
    return "".join(out)


_LONG_IDENT_RE = re.compile(r"(?:https?://[^\s\])>]+|[A-Za-z0-9][A-Za-z0-9_./\-]{10,})")
_SPACE_COLON_RE = re.compile(r"(?<=[^\s\u00A0]) : ")
_LONG_PLACEHOLDER_RE = re.compile(r"\[[^\[\]\n]{24,}\]")


def _protect_colon_nbsp(text: str) -> str:
    """Replace ' : ' with '\\u00A0: ' so colons in OVEC citations & bibliography never orphan at line start."""
    safe = _safe_str(text)
    if " : " not in safe:
        return safe
    return _SPACE_COLON_RE.sub("\u00A0: ", safe)


def _strip_redundant_prefix(val: str, prefixes: tuple[str, ...]) -> str:
    """Strip duplicate metadata label prefix (e.g. 'สาขาวิชา' or 'ปีการศึกษา') from value cell."""
    s = _safe_str(val).strip()
    if not s:
        return s
    for pref in prefixes:
        if s.lower().startswith(pref.lower()):
            rem = s[len(pref):].lstrip(" :\t")
            if rem:
                return rem
    return s


def add_identifier_zwsp(text: str) -> str:
    """
    Insert clean zero-width break hints after '_', '/', '-', '.' and at camelCase
    boundaries (>= 16 chars) inside long ASCII filenames, class/table names, or URLs
    (e.g. 'FinanceWebhookDispatcher', 'database_url', 'receipts.student_id', 'https://...')
    so Word wraps cleanly without violently stretching Thai lines under thaiDistribute.
    Never touches `[...]` placeholders or `{{ref:...}}` tokens.
    """
    safe = _safe_str(text)
    if not safe:
        return safe

    def _break_ident(match: re.Match[str]) -> str:
        tok = match.group(0)
        # Break after '_', '/', '-', and '.' before identifier chars (avoid breaking right after '://')
        tok = re.sub(r"_(?!\u200b)", "_\u200b", tok)
        tok = re.sub(r"(?<!:/)(?<!/)/(?!/)(?!\u200b)", "/\u200b", tok)
        tok = re.sub(r"-(?!\u200b)", "-\u200b", tok)
        tok = re.sub(r"\.(?=[A-Za-z_])(?!\u200b)", ".\u200b", tok)
        # Break long PascalCase / camelCase class names (>= 16 chars, e.g. FinanceWebhookDispatcher)
        if len(tok.replace("\u200b", "")) >= 16 and not tok.startswith(("http://", "https://")):
            tok = re.sub(r"(?<=[a-z])(?=[A-Z])(?!\u200b)", "\u200b", tok)
        return tok

    parts = BRACKET_OR_REF_RE.split(safe)
    out: list[str] = []
    for idx, part in enumerate(parts):
        if not part:
            continue
        if idx % 2 == 1:
            out.append(part)
        else:
            out.append(_LONG_IDENT_RE.sub(_break_ident, part))
    return "".join(out)

THAI_ALPHA_ITEMS = [
    "ก", "ข", "ค", "ง", "จ", "ฉ", "ช", "ซ", "ฌ", "ญ",
    "ฎ", "ฏ", "ฐ", "ฑ", "ฒ", "ณ", "ด", "ต", "ถ", "ท",
    "ธ", "น", "บ", "ป", "ผ", "ฝ", "พ", "ฟ", "ภ", "ม",
    "ย", "ร", "ล", "ว", "ศ", "ษ", "ส", "ห", "ฬ", "อ", "ฮ",
]

DEFAULT_SETTINGS: dict[str, Any] = {
    "font_name": "TH Sarabun New",
    "body_font_size": 16,
    "chapter_title_size": 20,
    "chapter_subtitle_size": 18,
    "h1_size": 16,
    "h2_size": 16,
    "h3_size": 16,
    "document_mode": "report",                   # "report" | "proposal" | "manual"
    "front_matter_page_numbers": "thaiLetters",  # "thaiLetters" (v1.1 default) | "none"
    "numbering_style": "continuous",             # "continuous" | "by_chapter"
    "heading_style": "numbered",                 # "numbered" | "unnumbered"
    "table_prefix": "ตารางที่",                   # "ตารางที่" (v1.1 default) | "ตาราง"
    "table_border_style": "full_grid",           # "full_grid" (v1.1 default) | "academic_double"
    "body_alignment": "thai_distribute",         # "thai_distribute" (v1.1 default) | "justify" | "left"
    "bibliography_alignment": "left",            # "left" (v1.2 default: prevents Thai/URL justify rivers) | "thai_distribute" | "justify"
    "include_approval_page": True,
    "include_english_abstract": True,
    "include_acknowledgement": True,
    "include_toc": True,
    "include_list_of_tables": True,
    "include_list_of_figures": True,
    "allow_landscape": False,                    # False (default: strict Portrait A4 throughout) | True (opt-in landscape)
}


# ---------------------------------------------------------------------------
# Low-level OOXML helpers
# ---------------------------------------------------------------------------

def _get_or_add(parent, tag: str):
    el = parent.find(qn(tag))
    if el is None:
        el = OxmlElement(tag)
        parent.append(el)
    return el


def set_rpr_font(
    rPr,
    font_name: str,
    size_pt: float | None = None,
    bold: bool | None = None,
    italic: bool | None = None,
    color_hex: str | None = "000000",
    underline: bool | None = None,
) -> None:
    """Apply font across ALL 4 OOXML slots (ascii, hAnsi, cs, eastAsia) + sz/szCs + b/bCs."""
    rFonts = _get_or_add(rPr, "w:rFonts")
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if qn(attr) in rFonts.attrib:
            del rFonts.attrib[qn(attr)]
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:cs"), font_name)
    rFonts.set(qn("w:eastAsia"), font_name)

    if size_pt is not None:
        half_pts = str(int(round(size_pt * 2)))
        sz = _get_or_add(rPr, "w:sz")
        sz.set(qn("w:val"), half_pts)
        szCs = _get_or_add(rPr, "w:szCs")
        szCs.set(qn("w:val"), half_pts)

    if bold is not None:
        for tag in ("w:b", "w:bCs"):
            el = rPr.find(qn(tag))
            if el is None:
                el = OxmlElement(tag)
                rPr.append(el)
            if bold:
                el.set(qn("w:val"), "true")
            else:
                el.set(qn("w:val"), "0")

    if italic is not None:
        for tag in ("w:i", "w:iCs"):
            el = rPr.find(qn(tag))
            if el is None:
                el = OxmlElement(tag)
                rPr.append(el)
            if italic:
                el.set(qn("w:val"), "true")
            else:
                el.set(qn("w:val"), "0")

    if underline is not None:
        u = _get_or_add(rPr, "w:u")
        u.set(qn("w:val"), "single" if underline else "none")

    if color_hex is not None:
        color = _get_or_add(rPr, "w:color")
        color.set(qn("w:val"), color_hex.lstrip("#").upper())

    lang = _get_or_add(rPr, "w:lang")
    lang.set(qn("w:val"), "en-US")
    lang.set(qn("w:bidi"), "th-TH")


def style_run(
    run,
    font_name: str,
    size_pt: float,
    bold: bool = False,
    italic: bool = False,
    color_hex: str = "000000",
    underline: bool = False,
    superscript: bool = False,
    subscript: bool = False,
):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.underline = underline
    if superscript:
        run.font.superscript = True
    elif subscript:
        run.font.subscript = True
    if color_hex:
        run.font.color.rgb = RGBColor.from_string(color_hex.lstrip("#").upper())
    rPr = run._r.get_or_add_rPr()
    set_rpr_font(
        rPr,
        font_name=font_name,
        size_pt=size_pt,
        bold=bold,
        italic=italic,
        color_hex=color_hex,
        underline=underline,
    )
    return run


def add_formatted_runs(
    paragraph,
    text: Any,
    font_name: str,
    size_pt: float,
    *,
    base_bold: bool = False,
    italic: bool = False,
    color_hex: str = "000000",
    thai_zwsp: bool = True,
    allow_compound_split: bool = False,
) -> None:
    """
    Render text supporting inline **bold**, *italic*, ^sup^, and ~sub~ markers
    with both w:b/w:bCs and w:i/w:iCs (plus Thai ZWSP word-break hints outside [...]).
    """
    safe_text = _protect_colon_nbsp(_safe_str(text))
    if not safe_text:
        return
    parts = INLINE_FMT_RE.split(safe_text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            inner = add_thai_zwsp(part[2:-2], allow_compound_split=allow_compound_split) if thai_zwsp else part[2:-2]
            style_run(
                paragraph.add_run(inner),
                font_name,
                size_pt,
                bold=True,
                italic=italic,
                color_hex=color_hex,
            )
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            inner = add_thai_zwsp(part[1:-1], allow_compound_split=allow_compound_split) if thai_zwsp else part[1:-1]
            style_run(
                paragraph.add_run(inner),
                font_name,
                size_pt,
                bold=base_bold,
                italic=True,
                color_hex=color_hex,
            )
        elif part.startswith("^") and part.endswith("^") and len(part) > 2:
            inner = part[1:-1]
            style_run(
                paragraph.add_run(inner),
                font_name,
                size_pt,
                bold=base_bold,
                italic=italic,
                color_hex=color_hex,
                superscript=True,
            )
        elif part.startswith("~") and part.endswith("~") and len(part) > 2:
            inner = part[1:-1]
            style_run(
                paragraph.add_run(inner),
                font_name,
                size_pt,
                bold=base_bold,
                italic=italic,
                color_hex=color_hex,
                subscript=True,
            )
        else:
            chunk = add_thai_zwsp(part, allow_compound_split=allow_compound_split) if thai_zwsp else part
            style_run(
                paragraph.add_run(chunk),
                font_name,
                size_pt,
                bold=base_bold,
                italic=italic,
                color_hex=color_hex,
            )


def set_paragraph_widow_control(paragraph, enable: bool = True) -> None:
    pPr = paragraph._p.get_or_add_pPr()
    wc = pPr.find(qn("w:widowControl"))
    if wc is None:
        wc = OxmlElement("w:widowControl")
        pPr.append(wc)
    if not enable:
        wc.set(qn("w:val"), "0")
    elif qn("w:val") in wc.attrib:
        del wc.attrib[qn("w:val")]


def set_paragraph_no_spacing(paragraph) -> None:
    """Enforce Word 'No Spacing': before=0 pt, after=0 pt, single line spacing (1.0)."""
    pf = paragraph.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    pPr = paragraph._p.get_or_add_pPr()
    sp = _get_or_add(pPr, "w:spacing")
    sp.set(qn("w:before"), "0")
    sp.set(qn("w:after"), "0")
    sp.set(qn("w:line"), "240")
    sp.set(qn("w:lineRule"), "auto")


def set_paragraph_rpr_default(paragraph, font_name: str, size_pt: float, bold: bool | None = None) -> None:
    """Set paragraph mark rPr so even empty paragraphs carry the target font/size."""
    pPr = paragraph._p.get_or_add_pPr()
    rPr = _get_or_add(pPr, "w:rPr")
    set_rpr_font(rPr, font_name=font_name, size_pt=size_pt, bold=bold, color_hex="000000")


def enable_update_fields_on_open(doc: Document) -> None:
    settings_el = doc.settings.element
    uf = settings_el.find(qn("w:updateFields"))
    if uf is None:
        uf = OxmlElement("w:updateFields")
        settings_el.append(uf)
    uf.set(qn("w:val"), "true")
    # Lock document math font to Cambria Math so OMML operators never fall back to Calibri/Arial
    if settings_el.find(f"{{{OMML_NS}}}mathPr") is None:
        math_pr = parse_xml(
            f'<m:mathPr xmlns:m="{OMML_NS}">'
            f'<m:mathFont m:val="{MATH_FONT_NAME}"/>'
            '</m:mathPr>'
        )
        settings_el.append(math_pr)


def _lock_section_pgsz_a4(section, *, landscape: bool = False) -> None:
    """Lock exact ISO A4 paper dimensions (w:code='9', exact twips, explicit w:orient) on <w:sectPr><w:pgSz>."""
    if landscape:
        section.orientation = WD_ORIENT.LANDSCAPE
        section.page_width = Mm(297)
        section.page_height = Mm(210)
    else:
        section.orientation = WD_ORIENT.PORTRAIT
        section.page_width = Mm(210)
        section.page_height = Mm(297)

    sectPr = section._sectPr
    pgSz = _get_or_add(sectPr, "w:pgSz")
    if landscape:
        pgSz.set(qn("w:w"), str(A4_H_DXA))
        pgSz.set(qn("w:h"), str(A4_W_DXA))
        pgSz.set(qn("w:orient"), "landscape")
    else:
        pgSz.set(qn("w:w"), str(A4_W_DXA))
        pgSz.set(qn("w:h"), str(A4_H_DXA))
        pgSz.set(qn("w:orient"), "portrait")
    pgSz.set(qn("w:code"), "9")  # ISO A4 paper size code (prevents US Letter printer-driver remap)


def configure_section_a4_spvc(section) -> None:
    """Configure Portrait A4 paper and official SPVC margins (Top/Left 1.5 in, Right/Bottom 1.0 in)."""
    _lock_section_pgsz_a4(section, landscape=False)
    section.top_margin = Inches(1.5)
    section.left_margin = Inches(1.5)
    section.right_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.header_distance = Inches(1.0)
    section.footer_distance = Inches(0.5)


def configure_section_a4_landscape(section) -> None:
    """Configure Landscape A4 paper (297x210 mm) with binding top margin 1.5 in and L/R/B 1.0 in (~24.6 cm width)."""
    _lock_section_pgsz_a4(section, landscape=True)
    section.top_margin = Inches(1.5)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.header_distance = Inches(1.0)
    section.footer_distance = Inches(0.5)


def set_section_page_numbering(section, fmt: str = "decimal", start: int | None = None) -> None:
    sectPr = section._sectPr
    pgNumType = sectPr.find(qn("w:pgNumType"))
    if pgNumType is None:
        pgNumType = OxmlElement("w:pgNumType")
        sectPr.append(pgNumType)
    pgNumType.set(qn("w:fmt"), fmt)
    if start is not None:
        pgNumType.set(qn("w:start"), str(start))
    elif qn("w:start") in pgNumType.attrib:
        del pgNumType.attrib[qn("w:start")]


def clear_header_footer(hf, font_name: str, size_pt: float) -> None:
    hf.is_linked_to_previous = False
    for p in list(hf.paragraphs):
        p.text = ""
        set_paragraph_no_spacing(p)
        set_paragraph_rpr_default(p, font_name, size_pt)
    if len(hf.paragraphs) > 1:
        for p in hf.paragraphs[1:]:
            p._element.getparent().remove(p._element)


def add_complex_field(
    paragraph,
    instr: str,
    font_name: str,
    size_pt: float,
    placeholder_text: str = "",
    bold: bool = False,
    color_hex: str = "000000",
) -> None:
    """Insert a proper OOXML complex field (begin -> instrText -> separate -> result -> end)."""
    r_begin = paragraph.add_run()
    style_run(r_begin, font_name, size_pt, bold=bold, color_hex=color_hex)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    fld_begin.set(qn("w:dirty"), "true")
    r_begin._r.append(fld_begin)

    r_instr = paragraph.add_run()
    style_run(r_instr, font_name, size_pt, bold=bold, color_hex=color_hex)
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = f" {instr.strip()} "
    r_instr._r.append(instr_el)

    r_sep = paragraph.add_run()
    style_run(r_sep, font_name, size_pt, bold=bold, color_hex=color_hex)
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fld_sep)

    if placeholder_text:
        r_res = paragraph.add_run(placeholder_text)
        style_run(r_res, font_name, size_pt, bold=bold, color_hex=color_hex)

    r_end = paragraph.add_run()
    style_run(r_end, font_name, size_pt, bold=bold, color_hex=color_hex)
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r_end._r.append(fld_end)


def set_top_right_page_number_header(section, font_name: str, size_pt: float, hide_first_page: bool = True) -> None:
    """Put right-aligned PAGE field in top-right header; optionally hide on section's first page."""
    section.different_first_page_header_footer = hide_first_page
    clear_header_footer(section.footer, font_name, size_pt)
    clear_header_footer(section.first_page_footer, font_name, size_pt)

    if hide_first_page:
        clear_header_footer(section.first_page_header, font_name, size_pt)

    hdr = section.header
    clear_header_footer(hdr, font_name, size_pt)
    p = hdr.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.left_indent = Inches(0)
    p.paragraph_format.right_indent = Inches(0)
    p.paragraph_format.first_line_indent = Inches(0)
    set_paragraph_no_spacing(p)
    set_paragraph_rpr_default(p, font_name, size_pt)
    add_complex_field(p, "PAGE", font_name=font_name, size_pt=size_pt, placeholder_text="")


def add_top_opening_spacer(doc: Document, font_name: str, size_pt: float) -> None:
    """
    Add exact 0.5 in (36 pt / 720 dxa) spacer at the top of a chapter/bibliography/appendix/bio
    section so that combined with 1.5 in top margin, the heading starts at exact 2.0 in from top edge.
    """
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.first_line_indent = Inches(0)
    pf.left_indent = Inches(0)
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(36)  # 0.5 inch = 36 pt = 720 dxa
    pf.keep_with_next = True
    set_paragraph_widow_control(p, True)
    set_paragraph_rpr_default(p, font_name, size_pt)


def _set_tc_borders(tc, **edges: dict[str, Any] | None) -> None:
    """Set individual cell borders directly on a <w:tc> XML element (avoids python-docx proxy id() reuse)."""
    tcPr = tc.get_or_add_tcPr()
    tcBorders = _get_or_add(tcPr, "w:tcBorders")
    for edge_name, spec in edges.items():
        existing = tcBorders.find(qn(f"w:{edge_name}"))
        if existing is not None:
            tcBorders.remove(existing)
        if spec is None:
            continue
        b = OxmlElement(f"w:{edge_name}")
        b.set(qn("w:val"), str(spec.get("val", "none")))
        if spec.get("val", "none") != "none":
            b.set(qn("w:sz"), str(spec.get("sz", 4)))
            b.set(qn("w:space"), str(spec.get("space", 0)))
            b.set(qn("w:color"), str(spec.get("color", "000000")))
        tcBorders.append(b)


def _set_tc_shading(tc, fill_hex: str) -> None:
    """Set cell background fill directly on a <w:tc> XML element."""
    tcPr = tc.get_or_add_tcPr()
    shd = _get_or_add(tcPr, "w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex.lstrip("#").upper())


def set_cell_borders(cell, **edges: dict[str, Any] | None) -> None:
    """Set individual cell borders (top, bottom, left, right) on a table cell."""
    _set_tc_borders(cell._tc, **edges)


def set_table_borders_none(table) -> None:
    tblPr = table._tbl.tblPr
    existing = tblPr.find(qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def set_table_full_grid_borders(table, *, header_row_count: int = 1) -> None:
    """
    SPVC v1.1 Default Table Borders (Full Rectangular Grid):
    Crisp solid black borders around the entire outer rectangle AND all inner
    horizontal & vertical grid lines, with subtle light tint on header row(s).
    """
    tblPr = table._tbl.tblPr
    existing = tblPr.find(qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
        '<w:left w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
        '<w:right w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)

    trs = table._tbl.findall(qn("w:tr"))
    hdr_limit = min(max(1, int(header_row_count)), len(trs))
    for tr in trs[:hdr_limit]:
        for tc in tr.findall(qn("w:tc")):
            _set_tc_shading(tc, "EEF2F7")
            _set_tc_borders(
                tc,
                top={"val": "single", "sz": 6, "color": "000000"},
                bottom={"val": "single", "sz": 6, "color": "000000"},
                left={"val": "single", "sz": 6, "color": "000000"},
                right={"val": "single", "sz": 6, "color": "000000"},
            )


def set_table_academic_borders(table, *, is_last_chunk: bool = True, header_row_count: int = 1) -> None:
    """
    Optional OVEC PDF p. 81 Academic Borders:
    - Double top border, single border below header, no outer vertical lines.
    - Per OVEC p. 81 rule 6: split multi-page tables use a SINGLE bottom border
      on non-final chunks (`is_last_chunk=False`), and DOUBLE bottom border ONLY
      on the final chunk (`is_last_chunk=True`).
    """
    bottom_val = "double" if is_last_chunk else "single"
    bottom_sz = "4" if is_last_chunk else "6"
    tblPr = table._tbl.tblPr
    existing = tblPr.find(qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="double" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'<w:bottom w:val="{bottom_val}" w:sz="{bottom_sz}" w:space="0" w:color="000000"/>'
        '<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideH w:val="single" w:sz="2" w:space="0" w:color="D9D9D9"/>'
        '<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)

    trs = table._tbl.findall(qn("w:tr"))
    hdr_limit = min(max(1, int(header_row_count)), len(trs))
    for hr_idx, tr in enumerate(trs[:hdr_limit]):
        top_b = {"val": "double", "sz": 4, "color": "000000"} if hr_idx == 0 else {"val": "single", "sz": 2, "color": "BFBFBF"}
        bot_b = {"val": "single", "sz": 6, "color": "000000"} if hr_idx == hdr_limit - 1 else {"val": "single", "sz": 2, "color": "BFBFBF"}
        for tc in tr.findall(qn("w:tc")):
            _set_tc_borders(
                tc,
                top=top_b,
                bottom=bot_b,
                left={"val": "none"},
                right={"val": "none"},
            )
    if len(trs) > hdr_limit:
        for tc in trs[-1].findall(qn("w:tc")):
            _set_tc_borders(
                tc,
                bottom={"val": bottom_val, "sz": int(bottom_sz), "color": "000000"},
                left={"val": "none"},
                right={"val": "none"},
            )


def set_table_fixed_widths(table, col_widths_in: list[float], *, max_total_dxa: int | None = None) -> None:
    col_dxa = [max(144, int(round(w_in * 1440))) for w_in in col_widths_in]
    if max_total_dxa is not None and col_dxa and sum(col_dxa) > max_total_dxa:
        excess = sum(col_dxa) - max_total_dxa
        while excess > 0:
            idx_max = max(range(len(col_dxa)), key=lambda i: col_dxa[i])
            if col_dxa[idx_max] <= 144:
                break
            trim = min(excess, max(1, col_dxa[idx_max] - 144))
            col_dxa[idx_max] -= trim
            excess -= trim
    total_dxa = sum(col_dxa)

    tblPr = table._tbl.tblPr
    tblLayout = _get_or_add(tblPr, "w:tblLayout")
    tblLayout.set(qn("w:type"), "fixed")

    tblW = _get_or_add(tblPr, "w:tblW")
    tblW.set(qn("w:w"), str(total_dxa))
    tblW.set(qn("w:type"), "dxa")

    tblInd = _get_or_add(tblPr, "w:tblInd")
    tblInd.set(qn("w:w"), "0")
    tblInd.set(qn("w:type"), "dxa")

    tblGrid = table._tbl.find(qn("w:tblGrid"))
    if tblGrid is not None:
        table._tbl.remove(tblGrid)
    tblGrid = OxmlElement("w:tblGrid")
    for w_d in col_dxa:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(w_d))
        tblGrid.append(gc)
    tblPr.addnext(tblGrid)

    # Colspan-aware width assignment: each unique <w:tc> gets the sum of its spanned gridCols
    for tr in table._tbl.findall(qn("w:tr")):
        col_cursor = 0
        for tc in tr.findall(qn("w:tc")):
            tcPr = tc.get_or_add_tcPr()
            gs = tcPr.find(qn("w:gridSpan"))
            span = int(gs.get(qn("w:val"))) if (gs is not None and gs.get(qn("w:val"))) else 1
            span = max(1, span)
            w_dxa = sum(col_dxa[col_cursor : min(col_cursor + span, len(col_dxa))])
            if w_dxa <= 0 and col_dxa:
                w_dxa = col_dxa[-1]
            tcW = _get_or_add(tcPr, "w:tcW")
            tcW.set(qn("w:w"), str(w_dxa))
            tcW.set(qn("w:type"), "dxa")
            col_cursor += span


def set_table_cell_margins(table, top_dxa=40, bottom_dxa=40, left_dxa=80, right_dxa=80) -> None:
    tblPr = table._tbl.tblPr
    existing = tblPr.find(qn("w:tblCellMar"))
    if existing is not None:
        tblPr.remove(existing)
    mar = parse_xml(
        f'<w:tblCellMar {nsdecls("w")}>'
        f'<w:top w:w="{top_dxa}" w:type="dxa"/>'
        f'<w:left w:w="{left_dxa}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom_dxa}" w:type="dxa"/>'
        f'<w:right w:w="{right_dxa}" w:type="dxa"/>'
        "</w:tblCellMar>"
    )
    tblPr.append(mar)


def _set_tc_margins(tc, *, top_dxa: int = 20, bottom_dxa: int = 20, left_dxa: int = 0, right_dxa: int = 0) -> None:
    """Override individual cell margins (<w:tcMar>) on a <w:tc> element (e.g. edge-to-edge Gantt arrows)."""
    tcPr = tc.get_or_add_tcPr()
    existing = tcPr.find(qn("w:tcMar"))
    if existing is not None:
        tcPr.remove(existing)
    mar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top_dxa}" w:type="dxa"/>'
        f'<w:left w:w="{left_dxa}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom_dxa}" w:type="dxa"/>'
        f'<w:right w:w="{right_dxa}" w:type="dxa"/>'
        "</w:tcMar>"
    )
    tcPr.append(mar)


def set_row_repeat_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    _get_or_add(trPr, "w:tblHeader")


def set_row_cant_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    _get_or_add(trPr, "w:cantSplit")


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = _get_or_add(tcPr, "w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex.lstrip("#").upper())


def _render_gantt_arrow_png_bytes(width_in: float, style: str = "both", height_in: float = 0.13) -> io.BytesIO:
    """
    Render a crisp 300-DPI pure-black (#000000) horizontal OVEC schedule arrow PNG
    in memory (2x supersampled with LANCZOS anti-aliasing on white background;
    ZERO SegoeUISymbol font leak, ZERO blue shading, identical in Word & LibreOffice).
    style: 'both' (double-headed ◄──► duration arrow, default) | 'right' (──►) | 'left' (◄──) | 'bar' (solid black bar).
    """
    dpi = 300
    ss = 2
    w_px = max(36, int(round(width_in * dpi)))
    h_px = max(26, int(round(height_in * dpi)))
    w2, h2 = w_px * ss, h_px * ss

    img = Image.new("RGB", (w2, h2), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    cy = h2 // 2
    # Tight horizontal margin (2 px at 300 DPI = 0.5 pt) so arrow tips align cleanly with week column borders
    pad_x = 4
    x0 = pad_x
    x1 = max(x0 + 16, w2 - pad_x)
    shaft_half = max(2, int(round(h2 * 0.05)))
    ah_len = min(int(round(h2 * 0.36)), max(10, int(round((x1 - x0) * 0.22))))
    ah_half_y = max(shaft_half + 5, int(round(h2 * 0.26)))

    st = (style or "both").strip().lower()
    if st == "bar":
        draw.rectangle([x0, cy - shaft_half * 2, x1, cy + shaft_half * 2], fill=(0, 0, 0))
    elif st == "right":
        shaft_end = max(x0 + 2, x1 - ah_len + 2)
        draw.rectangle([x0, cy - shaft_half, shaft_end, cy + shaft_half], fill=(0, 0, 0))
        draw.polygon([(x1, cy), (x1 - ah_len, cy - ah_half_y), (x1 - ah_len, cy + ah_half_y)], fill=(0, 0, 0))
    elif st == "left":
        shaft_start = min(x1 - 2, x0 + ah_len - 2)
        draw.rectangle([shaft_start, cy - shaft_half, x1, cy + shaft_half], fill=(0, 0, 0))
        draw.polygon([(x0, cy), (x0 + ah_len, cy - ah_half_y), (x0 + ah_len, cy + ah_half_y)], fill=(0, 0, 0))
    else:
        shaft_start = min(x1 - 2, x0 + ah_len - 2)
        shaft_end = max(shaft_start + 2, x1 - ah_len + 2)
        draw.rectangle([shaft_start, cy - shaft_half, shaft_end, cy + shaft_half], fill=(0, 0, 0))
        draw.polygon([(x0, cy), (x0 + ah_len, cy - ah_half_y), (x0 + ah_len, cy + ah_half_y)], fill=(0, 0, 0))
        draw.polygon([(x1, cy), (x1 - ah_len, cy - ah_half_y), (x1 - ah_len, cy + ah_half_y)], fill=(0, 0, 0))

    final = img.resize((w_px, h_px), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    final.save(buf, format="PNG", dpi=(dpi, dpi))
    buf.seek(0)
    return buf


_LATEX_SYMBOL_MAP = [
    (r"\\bar\{([A-Za-z0-9])\}", lambda m: m.group(1) + "\u0304"),
    (r"\\overline\{([A-Za-z0-9])\}", lambda m: m.group(1) + "\u0304"),
    (r"\\hat\{([A-Za-z0-9])\}", lambda m: m.group(1) + "\u0302"),
    (r"\\sum\b", "∑"),
    (r"\\prod\b", "∏"),
    (r"\\times\b", "×"),
    (r"\\cdot\b", "·"),
    (r"\\div\b", "÷"),
    (r"\\pm\b", "±"),
    (r"\\leq\b|\\le\b", "≤"),
    (r"\\geq\b|\\ge\b", "≥"),
    (r"\\neq\b|\\ne\b", "≠"),
    (r"\\approx\b", "≈"),
    (r"\\infty\b", "∞"),
    (r"\\alpha\b", "α"),
    (r"\\beta\b", "β"),
    (r"\\sigma\b", "σ"),
    (r"\\mu\b", "μ"),
    (r"\\pi\b", "π"),
    (r"\\Delta\b", "Δ"),
    (r"\\Sigma\b", "Σ"),
    (r"\\sqrt\{([^{}]+)\}", lambda m: f"√({m.group(1)})"),
    (r"\\sqrt\b", "√"),
    (r"\\left\s*|\\right\s*", ""),
    (r"\\text\{([^{}]+)\}", lambda m: m.group(1)),
    (r"\\mathrm\{([^{}]+)\}", lambda m: m.group(1)),
    (r"\\mathbf\{([^{}]+)\}", lambda m: m.group(1)),
    (r"\\qquad\b", "  "),
    (r"\\quad\b", " "),
    (r"\\[,;:]", " "),
    (r"\\%", "%"),
    (r"\\_", "_"),
]


def _normalize_math_text(expr: str) -> str:
    s = _safe_str(expr).strip()
    for pat, repl in _LATEX_SYMBOL_MAP:
        s = re.sub(pat, repl, s)
    s = s.replace("{", "").replace("}", "")
    return s


def _make_omml_ctrl_pr(size_pt: float) -> str:
    half_pts = str(int(round(size_pt * 2)))
    return (
        '<m:ctrlPr><w:rPr>'
        f'<w:rFonts w:ascii="{MATH_FONT_NAME}" w:hAnsi="{MATH_FONT_NAME}" w:cs="{MATH_FONT_NAME}" w:eastAsia="{MATH_FONT_NAME}"/>'
        f'<w:sz w:val="{half_pts}"/><w:szCs w:val="{half_pts}"/>'
        '<w:color w:val="000000"/>'
        '</w:rPr></m:ctrlPr>'
    )


def _make_omml_run(text: str, size_pt: float) -> Any:
    half_pts = str(int(round(size_pt * 2)))
    esc = (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    return parse_xml(
        f'<m:r xmlns:m="{OMML_NS}" xmlns:w="{W_NS}">'
        '<m:rPr><m:sty m:val="p"/></m:rPr>'
        '<w:rPr>'
        f'<w:rFonts w:ascii="{MATH_FONT_NAME}" w:hAnsi="{MATH_FONT_NAME}" w:cs="{MATH_FONT_NAME}" w:eastAsia="{MATH_FONT_NAME}"/>'
        f'<w:sz w:val="{half_pts}"/><w:szCs w:val="{half_pts}"/>'
        '<w:color w:val="000000"/>'
        '</w:rPr>'
        f'<m:t xml:space="preserve">{esc}</m:t>'
        '</m:r>'
    )


def _extract_braced(s: str, start: int) -> tuple[str, int] | None:
    if start >= len(s) or s[start] != "{":
        return None
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return s[start + 1 : i], i + 1
    return None


def _build_omml_nodes(expr: str, size_pt: float) -> list[Any]:
    """Convert plain Unicode or LaTeX-style equation into native OMML nodes (<m:f>, <m:rad>, <m:sSup>, <m:sSub>, <m:r>)."""
    nodes: list[Any] = []
    pos = 0
    n = len(expr)
    buf: list[str] = []

    def _flush_buf() -> None:
        if buf:
            txt = _normalize_math_text("".join(buf))
            if txt:
                nodes.append(_make_omml_run(txt, size_pt))
            buf.clear()

    def _pop_script_base() -> Any | None:
        """Extract the immediate preceding token (\\cmd{...}, \\cmd, group (...), or last char) as base for ^ or _."""
        raw_buf = "".join(buf)
        if raw_buf:
            stripped = raw_buf.rstrip()
            # 1. Preceding braced LaTeX command such as \bar{x}, \overline{x}, \hat{y}, \text{N}
            if stripped.endswith("}"):
                depth = 0
                brace_start = -1
                for j in range(len(stripped) - 1, -1, -1):
                    if stripped[j] == "}":
                        depth += 1
                    elif stripped[j] == "{":
                        depth -= 1
                        if depth == 0:
                            brace_start = j
                            break
                if brace_start >= 0:
                    m_cmd = re.search(r"(\\[A-Za-z]+)$", stripped[:brace_start])
                    tok_start = m_cmd.start() if m_cmd else brace_start
                    prefix = stripped[:tok_start]
                    base_str = stripped[tok_start:]
                    buf.clear()
                    if prefix:
                        txt_pre = _normalize_math_text(prefix)
                        if txt_pre:
                            nodes.append(_make_omml_run(txt_pre, size_pt))
                    norm_base = _normalize_math_text(base_str)
                    return [_make_omml_run(norm_base, size_pt)] if norm_base else None
            # 2. Preceding unbraced LaTeX command such as \sum, \prod, \sigma, \mu
            m_tail_cmd = re.search(r"(\\[A-Za-z]+)$", stripped)
            if m_tail_cmd:
                prefix = stripped[: m_tail_cmd.start()]
                base_cmd = m_tail_cmd.group(1)
                buf.clear()
                if prefix:
                    txt_pre = _normalize_math_text(prefix)
                    if txt_pre:
                        nodes.append(_make_omml_run(txt_pre, size_pt))
                return [_make_omml_run(_normalize_math_text(base_cmd), size_pt)]
            # 3. Preceding parenthesized group (...)
            if stripped.endswith(")"):
                depth = 0
                start_idx = -1
                for j in range(len(stripped) - 1, -1, -1):
                    if stripped[j] == ")":
                        depth += 1
                    elif stripped[j] == "(":
                        depth -= 1
                        if depth == 0:
                            start_idx = j
                            break
                if start_idx >= 0:
                    prefix = stripped[:start_idx]
                    base_str = stripped[start_idx:]
                    buf.clear()
                    if prefix:
                        txt_pre = _normalize_math_text(prefix)
                        if txt_pre:
                            nodes.append(_make_omml_run(txt_pre, size_pt))
                    return _build_omml_nodes(base_str, size_pt)
            # 4. Otherwise take the trailing single non-space char as base
            if stripped:
                prefix = stripped[:-1]
                base_ch = stripped[-1]
                buf.clear()
                if prefix:
                    txt_pre = _normalize_math_text(prefix)
                    if txt_pre:
                        nodes.append(_make_omml_run(txt_pre, size_pt))
                return [_make_omml_run(base_ch, size_pt)]
        elif nodes:
            return [nodes.pop()]
        return None

    while pos < n:
        if expr.startswith(r"\frac", pos):
            after = pos + 5
            while after < n and expr[after].isspace():
                after += 1
            num_res = _extract_braced(expr, after)
            if num_res is not None:
                num_str, after2 = num_res
                while after2 < n and expr[after2].isspace():
                    after2 += 1
                den_res = _extract_braced(expr, after2)
                if den_res is not None:
                    den_str, next_pos = den_res
                    _flush_buf()
                    frac_el = parse_xml(
                        f'<m:f xmlns:m="{OMML_NS}" xmlns:w="{W_NS}">'
                        f'<m:fPr>{_make_omml_ctrl_pr(size_pt)}</m:fPr>'
                        '<m:num/><m:den/></m:f>'
                    )
                    num_el = frac_el.find(f"{{{OMML_NS}}}num")
                    den_el = frac_el.find(f"{{{OMML_NS}}}den")
                    for ch_node in _build_omml_nodes(num_str, size_pt):
                        num_el.append(ch_node)
                    for ch_node in _build_omml_nodes(den_str, size_pt):
                        den_el.append(ch_node)
                    nodes.append(frac_el)
                    pos = next_pos
                    continue
        if expr.startswith(r"\sqrt", pos):
            after = pos + 5
            while after < n and expr[after].isspace():
                after += 1
            arg_res = _extract_braced(expr, after)
            if arg_res is not None:
                arg_str, next_pos = arg_res
                _flush_buf()
                rad_el = parse_xml(
                    f'<m:rad xmlns:m="{OMML_NS}" xmlns:w="{W_NS}">'
                    f'<m:radPr><m:degHide m:val="1"/>{_make_omml_ctrl_pr(size_pt)}</m:radPr>'
                    '<m:deg/><m:e/></m:rad>'
                )
                e_el = rad_el.find(f"{{{OMML_NS}}}e")
                for ch_node in _build_omml_nodes(arg_str, size_pt):
                    e_el.append(ch_node)
                nodes.append(rad_el)
                pos = next_pos
                continue
        if expr[pos] in ("^", "_") and pos + 1 < n:
            is_sup = expr[pos] == "^"
            after = pos + 1
            if expr[after] == "{":
                arg_res = _extract_braced(expr, after)
            else:
                arg_res = (expr[after], after + 1)
            if arg_res is not None:
                script_str, next_pos = arg_res
                base_nodes = _pop_script_base()
                if base_nodes:
                    tag = "sSup" if is_sup else "sSub"
                    child_tag = "sup" if is_sup else "sub"
                    sc_el = parse_xml(
                        f'<m:{tag} xmlns:m="{OMML_NS}" xmlns:w="{W_NS}">'
                        f'<m:{tag}Pr>{_make_omml_ctrl_pr(size_pt)}</m:{tag}Pr>'
                        f'<m:e/><m:{child_tag}/></m:{tag}>'
                    )
                    e_el = sc_el.find(f"{{{OMML_NS}}}e")
                    c_el = sc_el.find(f"{{{OMML_NS}}}{child_tag}")
                    for bn in base_nodes:
                        e_el.append(bn)
                    for sn in _build_omml_nodes(script_str, max(10.0, size_pt - 2)):
                        c_el.append(sn)
                    nodes.append(sc_el)
                    pos = next_pos
                    continue
        buf.append(expr[pos])
        pos += 1

    _flush_buf()
    return nodes


def append_omml_equation(paragraph, formula: str, size_pt: float) -> None:
    """Append native OOXML Math (<m:oMathPara><m:oMath>...) to paragraph."""
    omath_para = parse_xml(f'<m:oMathPara xmlns:m="{OMML_NS}"><m:oMath/></m:oMathPara>')
    omath = omath_para.find(f"{{{OMML_NS}}}oMath")
    for node in _build_omml_nodes(formula, size_pt):
        omath.append(node)
    paragraph._p.append(omath_para)


def set_style_dot_leader_tab(style_el, pos_dxa: int = MAX_CONTENT_WIDTH_DXA) -> None:
    """Add explicit right-aligned dot-leader tab stop to a TOC/TOF style in styles.xml."""
    pPr = _get_or_add(style_el, "w:pPr")
    tabs = pPr.find(qn("w:tabs"))
    if tabs is not None:
        pPr.remove(tabs)
    tabs = OxmlElement("w:tabs")
    tab = OxmlElement("w:tab")
    tab.set(qn("w:val"), "right")
    tab.set(qn("w:leader"), "dot")
    tab.set(qn("w:pos"), str(pos_dxa))
    tabs.append(tab)
    pPr.append(tabs)


# ---------------------------------------------------------------------------
# Style initialization
# ---------------------------------------------------------------------------

def init_styles(doc: Document, cfg: dict[str, Any]) -> None:
    font_name = cfg["font_name"]
    body_sz = float(cfg["body_font_size"])
    ch_sz = float(cfg["chapter_title_size"])
    h1_sz = float(cfg["h1_size"])
    h2_sz = float(cfg["h2_size"])

    # 1. Document defaults in styles.xml (strict No Spacing: before=0, after=0, line=240 auto)
    styles_el = doc.styles.element
    docDefaults = _get_or_add(styles_el, "w:docDefaults")
    rPrDefault = _get_or_add(docDefaults, "w:rPrDefault")
    rPr_def = _get_or_add(rPrDefault, "w:rPr")
    set_rpr_font(rPr_def, font_name=font_name, size_pt=body_sz, color_hex="000000")

    pPrDefault = _get_or_add(docDefaults, "w:pPrDefault")
    pPr_def = _get_or_add(pPrDefault, "w:pPr")
    spacing = _get_or_add(pPr_def, "w:spacing")
    spacing.set(qn("w:before"), "0")
    spacing.set(qn("w:after"), "0")
    spacing.set(qn("w:line"), "240")
    spacing.set(qn("w:lineRule"), "auto")
    _get_or_add(pPr_def, "w:widowControl")

    # 2. Built-in & Custom Paragraph Styles (all No Spacing!)
    def _configure_style(
        style_name: str,
        size_pt: float,
        bold: bool = False,
        italic: bool = False,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        keep_with_next: bool = False,
        outline_lvl: int | None = None,
        dot_leader_tab: bool = False,
    ):
        try:
            st = doc.styles[style_name]
        except KeyError:
            st = doc.styles.add_style(style_name, 1)  # WD_STYLE_TYPE.PARAGRAPH
        st.font.name = font_name
        st.font.size = Pt(size_pt)
        st.font.bold = bold
        st.font.italic = italic
        st.font.color.rgb = RGBColor(0, 0, 0)
        pf = st.paragraph_format
        pf.alignment = align
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
        pf.keep_with_next = keep_with_next
        pf.widow_control = True

        pPr = _get_or_add(st.element, "w:pPr")
        sp = _get_or_add(pPr, "w:spacing")
        sp.set(qn("w:before"), "0")
        sp.set(qn("w:after"), "0")
        if dot_leader_tab:
            # Compact exact 19.5 pt (390 dxa) line height on TOC/LOT/LOF entries keeps Thai diacritics unclipped
            # while preventing 2-entry sparse spillover onto a 3rd TOC page!
            pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            pf.line_spacing = Pt(19.5)
            sp.set(qn("w:line"), "390")
            sp.set(qn("w:lineRule"), "exact")
        else:
            sp.set(qn("w:line"), "240")
            sp.set(qn("w:lineRule"), "auto")

        rPr = _get_or_add(st.element, "w:rPr")
        set_rpr_font(rPr, font_name=font_name, size_pt=size_pt, bold=bold, italic=italic, color_hex="000000")

        if outline_lvl is not None:
            ol = _get_or_add(pPr, "w:outlineLvl")
            ol.set(qn("w:val"), str(outline_lvl))
        if dot_leader_tab:
            set_style_dot_leader_tab(st.element, MAX_CONTENT_WIDTH_DXA)
        return st

    _configure_style("Normal", body_sz, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT)
    _configure_style("Header", body_sz, bold=False, align=WD_ALIGN_PARAGRAPH.RIGHT)
    _configure_style("Footer", body_sz, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    _configure_style(
        "Heading 1",
        ch_sz,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        keep_with_next=True,
        outline_lvl=0,
    )
    _configure_style(
        "Heading 2",
        h1_sz,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        keep_with_next=True,
        outline_lvl=1,
    )
    is_unnumbered_h = str(cfg.get("heading_style", "numbered")).strip().lower() == "unnumbered"
    st_h3 = _configure_style(
        "Heading 3",
        h2_sz,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        keep_with_next=True,
        outline_lvl=2,
    )
    st_h3.paragraph_format.left_indent = Inches(0.75 if is_unnumbered_h else 0.50)

    # Custom Caption styles targeted by Word's List of Tables & List of Figures TOC \t fields
    st_tbl_cap = _configure_style(
        "SPVC Table Caption",
        body_sz,
        bold=False,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        keep_with_next=True,
    )
    st_tbl_cap.paragraph_format.left_indent = Inches(0.72)
    st_tbl_cap.paragraph_format.first_line_indent = Inches(-0.72)

    _configure_style(
        "SPVC Figure Caption",
        body_sz,
        bold=False,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        keep_with_next=False,
    )

    # Built-in lowercase TOC styles (toc 1..3 & table of figures) WITHOUT <w:autoRedefine/>
    # so MS Word uses our exact TH Sarabun New 16 pt / No Spacing / 19.5 pt exact / 5.77 in dot-leader
    # definitions instead of loading Thai Normal.dotm Angsana New 20 pt + after=100!
    def _configure_builtin_toc_style(
        style_id: str,
        builtin_name: str,
        left_in: float,
        hanging_in: float,
    ) -> None:
        # Remove any conflicting style with same styleId or matching case-insensitive name
        for existing in list(styles_el.findall(qn("w:style"))):
            sid = existing.get(qn("w:styleId"))
            nm_el = existing.find(qn("w:name"))
            nm_val = (nm_el.get(qn("w:val")) or "").lower() if nm_el is not None else ""
            if sid == style_id or nm_val == builtin_name.lower():
                styles_el.remove(existing)

        st_el = OxmlElement("w:style")
        st_el.set(qn("w:type"), "paragraph")
        st_el.set(qn("w:styleId"), style_id)
        # IMPORTANT: Do NOT set w:customStyle="1" and do NOT add <w:autoRedefine/>

        name_el = OxmlElement("w:name")
        name_el.set(qn("w:val"), builtin_name)
        st_el.append(name_el)

        based_el = OxmlElement("w:basedOn")
        based_el.set(qn("w:val"), "Normal")
        st_el.append(based_el)

        next_el = OxmlElement("w:next")
        next_el.set(qn("w:val"), "Normal")
        st_el.append(next_el)

        prio_el = OxmlElement("w:uiPriority")
        prio_el.set(qn("w:val"), "39")
        st_el.append(prio_el)

        pPr = OxmlElement("w:pPr")
        sp = OxmlElement("w:spacing")
        sp.set(qn("w:before"), "0")
        sp.set(qn("w:after"), "0")
        sp.set(qn("w:line"), "390")  # Exact 19.5 pt (fits cleanly on 2 TOC pages without clipping Thai tone marks)
        sp.set(qn("w:lineRule"), "exact")
        pPr.append(sp)

        ind = OxmlElement("w:ind")
        ind.set(qn("w:left"), str(int(round(left_in * 1440))))
        if hanging_in > 0:
            ind.set(qn("w:hanging"), str(int(round(hanging_in * 1440))))
        pPr.append(ind)

        tabs = OxmlElement("w:tabs")
        tab = OxmlElement("w:tab")
        tab.set(qn("w:val"), "right")
        tab.set(qn("w:leader"), "dot")
        tab.set(qn("w:pos"), str(MAX_CONTENT_WIDTH_DXA))
        tabs.append(tab)
        pPr.append(tabs)

        pPr.append(OxmlElement("w:widowControl"))
        st_el.append(pPr)

        rPr = OxmlElement("w:rPr")
        set_rpr_font(rPr, font_name=font_name, size_pt=body_sz, bold=False, italic=False, color_hex="000000")
        st_el.append(rPr)

        styles_el.append(st_el)

    _configure_builtin_toc_style("TOC1", "toc 1", left_in=0.35, hanging_in=0.35)
    _configure_builtin_toc_style("TOC2", "toc 2", left_in=0.65, hanging_in=0.40)
    _configure_builtin_toc_style("TOC3", "toc 3", left_in=1.00, hanging_in=0.50)
    _configure_builtin_toc_style("TableofFigures", "table of figures", left_in=0.72, hanging_in=0.72)

    # Strip any residual theme font attributes from existing built-in styles in python-docx's base template
    for st_el in styles_el.findall(qn("w:style")):
        sid = st_el.get(qn("w:styleId")) or ""
        if sid in ("Normal", "Heading1", "Heading2", "Heading3", "Header", "Footer", "Hyperlink", "DefaultParagraphFont"):
            ar = st_el.find(qn("w:autoRedefine"))
            if ar is not None:
                st_el.remove(ar)
            rPr = st_el.find(qn("w:rPr"))
            if rPr is not None:
                rf = rPr.find(qn("w:rFonts"))
                if rf is not None:
                    set_rpr_font(rPr, font_name=font_name, color_hex=None)


# ---------------------------------------------------------------------------
# Document Builder
# ---------------------------------------------------------------------------

class SPVCDocumentBuilder:
    def __init__(self, data: dict[str, Any], yaml_dir: Path, *, chapter_filter: str | None = None):
        self.data = data
        self.yaml_dir = yaml_dir
        self.chapter_filter = chapter_filter
        raw_settings = data.get("settings") or {}
        if isinstance(raw_settings, dict):
            for k in raw_settings:
                if k not in KNOWN_SETTINGS_KEYS:
                    print(f"[WARN] Unknown settings key ignored: settings.{k}", file=sys.stderr)
        self.cfg: dict[str, Any] = {**DEFAULT_SETTINGS, **(raw_settings if isinstance(raw_settings, dict) else {})}
        self.meta: dict[str, Any] = data.get("metadata") or {}

        self.doc = Document()
        init_styles(self.doc, self.cfg)
        enable_update_fields_on_open(self.doc)

        # Configure initial section (Cover — unnumbered)
        configure_section_a4_spvc(self.doc.sections[0])
        clear_header_footer(self.doc.sections[0].header, self.font_name, self.body_sz)
        clear_header_footer(self.doc.sections[0].footer, self.font_name, self.body_sz)
        self.doc.sections[0].different_first_page_header_footer = False

        # Counters & cross-reference registry
        self.global_table_idx = 0
        self.global_figure_idx = 0
        self.chapter_table_idx = 0
        self.chapter_figure_idx = 0
        self.current_chapter_label: str | None = None
        self.front_matter_thai_started = False
        self.body_numbering_started = False
        self._in_landscape = False
        self._current_extra_dir: Path | None = None
        self.ref_map: dict[str, str] = {}

    def _build_ref_map(self) -> None:
        """Pre-compute deterministic labels for all block `id`s so {{ref:id}} resolves anywhere (incl. forward refs)."""
        self.ref_map = {}
        num_style = _safe_str(self.cfg.get("numbering_style"), "continuous")
        tbl_prefix = _safe_str(self.cfg.get("table_prefix"), "ตารางที่").strip() or "ตารางที่"
        g_tbl = 0
        g_fig = 0
        g_eq = 0

        def _scan_blocks(blocks: list[Any], ch_lbl: str, c_state: dict[str, int]) -> None:
            nonlocal g_tbl, g_fig, g_eq
            for blk in blocks:
                if not isinstance(blk, dict):
                    continue
                btype = _safe_str(blk.get("type")).strip().lower()
                bid = _safe_str(blk.get("id")).strip()
                if btype == "table":
                    g_tbl += 1
                    c_state["tbl"] += 1
                    lbl = f"{tbl_prefix} {ch_lbl}.{c_state['tbl']}" if (num_style == "by_chapter" and ch_lbl) else f"{tbl_prefix} {g_tbl}"
                    if bid:
                        self.ref_map[bid] = lbl
                elif btype == "figure":
                    g_fig += 1
                    c_state["fig"] += 1
                    lbl = f"ภาพที่ {ch_lbl}.{c_state['fig']}" if (num_style == "by_chapter" and ch_lbl) else f"ภาพที่ {g_fig}"
                    if bid:
                        self.ref_map[bid] = lbl
                elif btype == "equation":
                    g_eq += 1
                    c_state["eq"] += 1
                    eq_num = _safe_str(blk.get("number")).strip()
                    if not eq_num:
                        eq_num = f"({ch_lbl}.{c_state['eq']})" if ch_lbl else f"({g_eq})"
                    if bid:
                        self.ref_map[bid] = f"สมการที่ {eq_num}"
                elif btype == "code":
                    if bid:
                        self.ref_map[bid] = _safe_str(blk.get("caption")).strip() or bid

        for ch_idx, ch in enumerate(self.data.get("chapters") or []):
            if not isinstance(ch, dict):
                continue
            ch_lbl = _safe_str(ch.get("number", ch_idx + 1))
            c_state = {"tbl": 0, "fig": 0, "eq": 0}
            for sec in ch.get("sections") or []:
                if isinstance(sec, dict):
                    _scan_blocks(sec.get("blocks") or [], ch_lbl, c_state)

        for app in self.data.get("appendices") or []:
            if not isinstance(app, dict):
                continue
            label = _safe_str(app.get("label")).strip()
            short_lbl = label[len("ภาคผนวก"):].strip() if label.startswith("ภาคผนวก") else (label or "ผนวก")
            c_state = {"tbl": 0, "fig": 0, "eq": 0}
            _scan_blocks(app.get("blocks") or [], short_lbl, c_state)

    def _resolve_refs(self, text: Any) -> str:
        s = _safe_str(text)
        if "{{" not in s or not self.ref_map:
            return s
        return REF_TOKEN_RE.sub(lambda m: self.ref_map.get(m.group(1), m.group(0)), s)

    def _add_exact_spacer(self, height_pt: float, *, keep_with_next: bool = False) -> None:
        """Insert a compact exact-height blank spacer paragraph (0 pt before/after, strict No Spacing)."""
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.first_line_indent = Inches(0)
        pf.left_indent = Inches(0)
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        pf.line_spacing = Pt(height_pt)
        pf.keep_with_next = keep_with_next
        set_paragraph_widow_control(p, True)
        set_paragraph_rpr_default(p, self.font_name, self.body_sz)

    def _set_paragraph_style_id(self, paragraph, style_id: str) -> None:
        """Assign an OOXML styleId directly on w:pPr/w:pStyle (works reliably for built-in lowercase TOC styles)."""
        pPr = paragraph._p.get_or_add_pPr()
        pStyle = _get_or_add(pPr, "w:pStyle")
        pStyle.set(qn("w:val"), style_id)

    @property
    def font_name(self) -> str:
        return str(self.cfg["font_name"])

    @property
    def body_sz(self) -> float:
        return float(self.cfg["body_font_size"])

    @property
    def ch_title_sz(self) -> float:
        return float(self.cfg["chapter_title_size"])

    @property
    def ch_subtitle_sz(self) -> float:
        return float(self.cfg["chapter_subtitle_size"])

    def body_align(self, lang: str = "th"):
        mode = str(self.cfg.get("body_alignment", "thai_distribute")).strip().lower()
        if mode == "left":
            return WD_ALIGN_PARAGRAPH.LEFT
        if lang == "en":
            return WD_ALIGN_PARAGRAPH.JUSTIFY
        if mode == "justify":
            return WD_ALIGN_PARAGRAPH.JUSTIFY
        return "thaiDistribute"

    # ---- Helper paragraph creators (All strictly No Spacing!) ----

    def add_blank_line(self, count: int = 1, *, keep_with_next: bool = False) -> None:
        """Insert explicit deliberate blank line(s) in strict No Spacing mode."""
        for _ in range(count):
            p = self.doc.add_paragraph()
            set_paragraph_no_spacing(p)
            p.paragraph_format.first_line_indent = Inches(0)
            p.paragraph_format.left_indent = Inches(0)
            p.paragraph_format.keep_with_next = keep_with_next
            set_paragraph_widow_control(p, True)
            set_paragraph_rpr_default(p, self.font_name, self.body_sz)

    def _pop_trailing_blank_paragraph(self) -> bool:
        """Remove an immediately preceding plain empty spacer paragraph (no text/drawing/sectPr)
        before a page-break or space_before structural heading/caption so no orphan blank line
        ever lands at the top of a new page."""
        body_children = [el for el in self.doc._body._body if el.tag != qn("w:sectPr")]
        if not body_children:
            return False
        last_el = body_children[-1]
        if last_el.tag != qn("w:p"):
            return False
        if "".join(last_el.xpath(".//w:t/text()")).strip():
            return False
        if last_el.xpath(".//w:drawing | .//w:sectPr | .//w:br | .//w:fldChar"):
            return False
        last_el.getparent().remove(last_el)
        return True

    def add_p(
        self,
        text: str = "",
        *,
        size_pt: float | None = None,
        bold: bool = False,
        italic: bool = False,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        first_line_in: float = 0.0,
        left_in: float = 0.0,
        right_in: float = 0.0,
        space_before_pt: float = 0.0,
        keep_with_next: bool = False,
        keep_together: bool = False,
        page_break_before: bool = False,
        style: str | None = None,
        color_hex: str = "000000",
        parse_inline_bold: bool = False,
        thai_zwsp: bool = False,
    ):
        p = self.doc.add_paragraph(style=style) if style else self.doc.add_paragraph()
        sz = self.body_sz if size_pt is None else size_pt
        set_paragraph_no_spacing(p)
        pf = p.paragraph_format
        if space_before_pt > 0.0:
            pf.space_before = Pt(space_before_pt)
            sp = _get_or_add(p._p.get_or_add_pPr(), "w:spacing")
            sp.set(qn("w:before"), str(int(round(space_before_pt * 20))))
        resolved_text = _protect_colon_nbsp(self._resolve_refs(text))
        eff_align = align
        # Avoid violent Thai character stretching under thaiDistribute on paragraphs carrying long [...] placeholders
        if eff_align == "thaiDistribute" and resolved_text and _LONG_PLACEHOLDER_RE.search(resolved_text):
            eff_align = WD_ALIGN_PARAGRAPH.JUSTIFY
        if eff_align == "thaiDistribute":
            pPr = p._p.get_or_add_pPr()
            jc = _get_or_add(pPr, "w:jc")
            jc.set(qn("w:val"), "thaiDistribute")
        else:
            pf.alignment = eff_align
        pf.first_line_indent = Inches(first_line_in)
        pf.left_indent = Inches(left_in)
        pf.right_indent = Inches(right_in)
        if keep_with_next:
            pf.keep_with_next = True
        if keep_together:
            pf.keep_together = True
        if page_break_before:
            pf.page_break_before = True
        set_paragraph_widow_control(p, True)
        set_paragraph_rpr_default(p, self.font_name, sz, bold=bold if bold else None)
        if resolved_text:
            if parse_inline_bold:
                # Insert clean separator/camelCase ZWSP on long ASCII identifiers (e.g. FinanceWebhookDispatcher, database_url)
                # so thaiDistribute/JUSTIFY wraps cleanly instead of stretching Thai letters!
                prep_text = add_identifier_zwsp(resolved_text) if eff_align in ("thaiDistribute", WD_ALIGN_PARAGRAPH.JUSTIFY) else resolved_text
                add_formatted_runs(
                    p,
                    prep_text,
                    self.font_name,
                    sz,
                    base_bold=bold,
                    italic=italic,
                    color_hex=color_hex,
                )
            else:
                out_txt = add_thai_zwsp(resolved_text) if thai_zwsp else resolved_text
                r = p.add_run(out_txt)
                style_run(r, self.font_name, sz, bold=bold, italic=italic, color_hex=color_hex)
        return p

    def add_next_section(self, *, kind: str, compact_prev_break: bool = False) -> Any:
        """
        Add a Next-Page section break configured for SPVC page size/margins/numbering.
        kind:
          - "front_unnumbered": cover/inside cover (no page numbers ever)
          - "front_matter": approval/abstract/ack/toc/lot/lof (honors front_matter_page_numbers: thaiLetters default)
          - "body_first": Chapter 1 (starts Arabic 1, hidden on first page, top-right on pages 2+)
          - "body_cont": Chapters 2+, Bibliography, Appendices, Author Bio (continuous Arabic, hidden on first page)
          - "body_landscape": Landscape A4 section for wide diagrams/tables (continuous Arabic, visible top-right)
          - "body_portrait_resume": Return to Portrait A4 mid-chapter (continuous Arabic, visible top-right)
        """
        # Remove any trailing empty spacer paragraph (e.g., after a table/figure at chapter end)
        # before inserting a Next-Page section break so it can NEVER spill onto a blank trailing page!
        if kind in ("body_first", "body_cont", "body_landscape", "body_portrait_resume"):
            self._pop_trailing_blank_paragraph()
            compact_prev_break = True

        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)

        # Compact the empty sectPr-carrier paragraph created by python-docx so sections ending near a page
        # bottom (especially TOC/LOT/LOF) never spill onto a blank trailing page!
        if compact_prev_break and len(self.doc.paragraphs) > 0:
            p_carrier = self.doc.paragraphs[-1]
            if not p_carrier.text and p_carrier._p.find(qn("w:pPr")) is not None:
                pPr_c = p_carrier._p.get_or_add_pPr()
                sp_c = _get_or_add(pPr_c, "w:spacing")
                sp_c.set(qn("w:before"), "0")
                sp_c.set(qn("w:after"), "0")
                sp_c.set(qn("w:line"), "20")  # Exact 1 pt
                sp_c.set(qn("w:lineRule"), "exact")
                set_paragraph_rpr_default(p_carrier, self.font_name, self.body_sz)

        if kind == "body_landscape":
            configure_section_a4_landscape(sec)
            self._in_landscape = True
            if not self.body_numbering_started:
                set_section_page_numbering(sec, fmt="decimal", start=1)
                self.body_numbering_started = True
            else:
                set_section_page_numbering(sec, fmt="decimal", start=None)
            set_top_right_page_number_header(sec, self.font_name, self.body_sz, hide_first_page=False)
            return sec

        configure_section_a4_spvc(sec)
        self._in_landscape = False

        if kind == "front_unnumbered":
            sec.different_first_page_header_footer = False
            clear_header_footer(sec.header, self.font_name, self.body_sz)
            clear_header_footer(sec.footer, self.font_name, self.body_sz)
        elif kind == "front_matter":
            fm_mode = str(self.cfg.get("front_matter_page_numbers", "thaiLetters"))
            if fm_mode == "thaiLetters":
                if not self.front_matter_thai_started:
                    set_section_page_numbering(sec, fmt="thaiLetters", start=1)
                    self.front_matter_thai_started = True
                else:
                    set_section_page_numbering(sec, fmt="thaiLetters", start=None)
                set_top_right_page_number_header(sec, self.font_name, self.body_sz, hide_first_page=False)
            else:
                sec.different_first_page_header_footer = False
                clear_header_footer(sec.header, self.font_name, self.body_sz)
                clear_header_footer(sec.footer, self.font_name, self.body_sz)
        elif kind == "body_first":
            set_section_page_numbering(sec, fmt="decimal", start=1)
            set_top_right_page_number_header(sec, self.font_name, self.body_sz, hide_first_page=True)
            self.body_numbering_started = True
        elif kind == "body_cont":
            if not self.body_numbering_started:
                set_section_page_numbering(sec, fmt="decimal", start=1)
                self.body_numbering_started = True
            else:
                set_section_page_numbering(sec, fmt="decimal", start=None)
            set_top_right_page_number_header(sec, self.font_name, self.body_sz, hide_first_page=True)
        elif kind == "body_portrait_resume":
            if not self.body_numbering_started:
                set_section_page_numbering(sec, fmt="decimal", start=1)
                self.body_numbering_started = True
            else:
                set_section_page_numbering(sec, fmt="decimal", start=None)
            set_top_right_page_number_header(sec, self.font_name, self.body_sz, hide_first_page=False)
        return sec

    def add_opening_heading(
        self,
        lines: list[tuple[str, float]],
        *,
        include_in_toc: bool = True,
        blank_lines_after: int = 1,
    ):
        """
        Render a 2.0-in-from-top centered bold heading (strict No Spacing + explicit blank lines after).
        Combines multi-line chapter/appendix titles using <w:br/> inside ONE paragraph
        so Word's TOC renders them cleanly on a single line!
        """
        add_top_opening_spacer(self.doc, self.font_name, self.body_sz)
        style_name = "Heading 1" if include_in_toc else None
        p = self.doc.add_paragraph(style=style_name) if style_name else self.doc.add_paragraph()
        set_paragraph_no_spacing(p)
        pf = p.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf.first_line_indent = Inches(0)
        pf.left_indent = Inches(0)
        pf.keep_with_next = True
        set_paragraph_widow_control(p, True)
        set_paragraph_rpr_default(p, self.font_name, lines[0][1] if lines else self.ch_title_sz, bold=True)

        for idx, (text, sz) in enumerate(lines):
            if idx > 0:
                r_br = p.add_run()
                style_run(r_br, self.font_name, sz, bold=True)
                r_br.add_break()
            r = p.add_run(text)
            style_run(r, self.font_name, sz, bold=True)

        if blank_lines_after > 0:
            self.add_blank_line(blank_lines_after)
        return p

    def _resolve_path(self, rel_or_abs: Any) -> Path | None:
        raw = _safe_str(rel_or_abs).strip()
        if not raw:
            return None
        p = Path(raw)
        if p.is_absolute():
            return p if p.exists() else None
        for d in (self._current_extra_dir, self.yaml_dir, Path.cwd()):
            if d is not None:
                cand = d / p
                if cand.exists():
                    return cand
        return None

    def _add_logo_or_placeholder(self) -> None:
        logo_str = str(self.meta.get("logo_path") or "").strip()
        logo_path = self._resolve_path(logo_str) if logo_str else None
        if logo_path and logo_path.is_file():
            p = self.add_p(align=WD_ALIGN_PARAGRAPH.CENTER)
            r = p.add_run()
            style_run(r, self.font_name, self.body_sz)
            with Image.open(logo_path) as im:
                w, h = im.size
            target_h = 1.15
            target_w = min(target_h * (w / max(h, 1)), 2.0)
            r.add_picture(str(logo_path), width=Inches(target_w))
            self.add_blank_line(2)
            return

        # Clean centered bordered placeholder box (1.2 in x 1.5 in)
        tbl = self.doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_fixed_widths(tbl, [1.5])
        cell = tbl.cell(0, 0)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        trPr = tbl.rows[0]._tr.get_or_add_trPr()
        trHeight = OxmlElement("w:trHeight")
        trHeight.set(qn("w:val"), str(int(1.2 * 1440)))
        trHeight.set(qn("w:hRule"), "exact")
        trPr.append(trHeight)
        set_cell_borders(
            cell,
            top={"val": "single", "sz": 6, "color": "666666"},
            bottom={"val": "single", "sz": 6, "color": "666666"},
            left={"val": "single", "sz": 6, "color": "666666"},
            right={"val": "single", "sz": 6, "color": "666666"},
        )
        set_cell_shading(cell, "F8F9FA")
        cp = cell.paragraphs[0]
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_paragraph_no_spacing(cp)
        set_paragraph_rpr_default(cp, self.font_name, 14)
        r = cp.add_run("[ตราสัญลักษณ์\nสถานศึกษา]")
        style_run(r, self.font_name, 14, color_hex="555555")
        self.add_blank_line(2)

    # ---- Front Matter Sections ----

    def build_cover(self, *, is_inside: bool = False) -> None:
        if is_inside:
            self.add_next_section(kind="front_unnumbered")
            add_top_opening_spacer(self.doc, self.font_name, self.body_sz)
            self.add_blank_line(2)
        else:
            # First page (Cover): exact 2.0-in top spacing (1.5 in margin + 0.5 in spacer) + 2 blank lines after logo
            add_top_opening_spacer(self.doc, self.font_name, self.body_sz)
            self._add_logo_or_placeholder()

        title_th = str(self.meta.get("project_title_th") or "[ชื่อโครงงานภาษาไทย]")
        title_en = str(self.meta.get("project_title_en") or "").strip()

        self.add_p(
            title_th,
            size_pt=self.ch_title_sz,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            thai_zwsp=True,
        )
        if title_en:
            self.add_blank_line(1)
            self.add_p(
                title_en,
                size_pt=self.ch_subtitle_sz,
                bold=True,
                align=WD_ALIGN_PARAGRAPH.CENTER,
            )

        self.add_blank_line(2)
        self.add_p("โดย", size_pt=self.body_sz, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        self.add_blank_line(1)

        authors = self.meta.get("authors") or []
        for a in authors:
            name_th = str(a.get("name_th") or "").strip()
            sid = str(a.get("student_id") or "").strip()
            if is_inside and sid:
                sid_disp = sid if "รหัสนักศึกษา" in sid else f"รหัสนักศึกษา {sid}"
                line = f"{name_th}   {sid_disp}"
            else:
                line = name_th
            self.add_p(line, size_pt=self.body_sz, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER)

        if is_inside:
            advisors = self.meta.get("advisors") or []
            if advisors:
                self.add_blank_line(2)
                self.add_p(
                    "ครูที่ปรึกษาโครงงาน",
                    size_pt=self.body_sz,
                    bold=True,
                    align=WD_ALIGN_PARAGRAPH.CENTER,
                )
                for adv in advisors:
                    adv_line = _safe_str(adv.get("name"))
                    role = _safe_str(adv.get("role")).strip()
                    if role:
                        adv_line = f"{adv_line} ({role})"
                    self.add_p(adv_line, size_pt=self.body_sz, align=WD_ALIGN_PARAGRAPH.CENTER)

        # Bottom institutional block (clean explicit blank lines, strict No Spacing)
        doc_type = str(self.meta.get("document_type_th") or "รายงานโครงงานพัฒนาสมรรถนะวิชาชีพ")
        level_th = str(self.meta.get("level_th") or "").strip()
        dept_th = str(self.meta.get("department_th") or "").strip()
        course_th = str(self.meta.get("course_code_th") or "").strip()
        college_th = str(self.meta.get("college_name_th") or "").strip()
        office_th = str(self.meta.get("office_th") or "").strip()
        sem_th = str(self.meta.get("semester_th") or "").strip()
        year_th = str(self.meta.get("academic_year_th") or "").strip()

        self.add_blank_line(2)
        self.add_p(
            f"{doc_type}นี้เป็นส่วนหนึ่งของการศึกษา",
            size_pt=self.body_sz,
            align=WD_ALIGN_PARAGRAPH.CENTER,
        )
        if course_th:
            course_disp = course_th if "รายวิชา" in course_th else f"รายวิชา {course_th}"
            self.add_p(course_disp, size_pt=self.body_sz, align=WD_ALIGN_PARAGRAPH.CENTER)
        if level_th or dept_th:
            lvl_dept = " ".join(x for x in [level_th, dept_th] if x)
            self.add_p(lvl_dept, size_pt=self.body_sz, align=WD_ALIGN_PARAGRAPH.CENTER)
        if college_th:
            self.add_p(college_th, size_pt=self.body_sz, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        if office_th:
            self.add_p(office_th, size_pt=self.body_sz, align=WD_ALIGN_PARAGRAPH.CENTER)
        sem_disp = (sem_th if "ภาคเรียน" in sem_th else f"ภาคเรียนที่ {sem_th}") if sem_th else ""
        year_disp = (year_th if "ปีการศึกษา" in year_th else f"ปีการศึกษา {year_th}") if year_th else ""
        term_str = " ".join(x for x in [sem_disp, year_disp] if x)
        if term_str:
            self.add_p(term_str, size_pt=self.body_sz, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    def build_approval_page(self) -> None:
        if not self.cfg.get("include_approval_page", True):
            return
        self.add_next_section(kind="front_matter")
        self.add_p(
            "ใบรับรองโครงงานพัฒนาสมรรถนะวิชาชีพ",
            size_pt=self.ch_subtitle_sz,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            keep_with_next=True,
        )
        self.add_blank_line(1)

        # Compact borderless metadata table at 15 pt so ALL 5 signatories + date fit cleanly on 1 A4 page (#2, #4)
        meta_sz = max(14.5, self.body_sz - 1)
        authors = self.meta.get("authors") or []
        advisors = self.meta.get("advisors") or []
        sem_th = str(self.meta.get("semester_th") or "").strip()
        year_th = str(self.meta.get("academic_year_th") or "").strip()
        sem_disp = (sem_th if "ภาคเรียน" in sem_th else f"ภาคเรียนที่ {sem_th}") if sem_th else ""
        year_disp = (year_th if "ปีการศึกษา" in year_th else f"ปีการศึกษา {year_th}") if year_th else ""
        term_disp = " ".join(x for x in [sem_disp, year_disp] if x)
        meta_rows = [
            ("หัวข้อโครงงาน", _safe_str(self.meta.get("project_title_th"))),
            ("ชื่อผู้จัดทำ", "\n".join(_safe_str(a.get("name_th")) for a in authors)),
            ("ระดับชั้น / สาขาวิชา", f"{_safe_str(self.meta.get('level_th'))} {_safe_str(self.meta.get('department_th'))}".strip()),
            ("ครูที่ปรึกษาโครงงาน", "\n".join(_safe_str(a.get("name")) for a in advisors)),
            ("สถานศึกษา", _safe_str(self.meta.get("college_name_th"))),
            ("ปีการศึกษา", term_disp),
        ]
        tbl = self.doc.add_table(rows=len(meta_rows), cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders_none(tbl)
        set_table_fixed_widths(tbl, [1.45, 4.32])
        set_table_cell_margins(tbl, top_dxa=12, bottom_dxa=12, left_dxa=25, right_dxa=25)
        for idx, (k, v) in enumerate(meta_rows):
            set_row_cant_split(tbl.rows[idx])
            c0, c1 = tbl.rows[idx].cells
            p0 = c0.paragraphs[0]
            set_paragraph_no_spacing(p0)
            set_paragraph_rpr_default(p0, self.font_name, meta_sz, bold=True)
            style_run(p0.add_run(k), self.font_name, meta_sz, bold=True)

            p1 = c1.paragraphs[0]
            set_paragraph_no_spacing(p1)
            set_paragraph_rpr_default(p1, self.font_name, meta_sz)
            for li, line in enumerate(v.split("\n")):
                if li > 0:
                    p1.add_run().add_break()
                style_run(p1.add_run(add_thai_zwsp(line)), self.font_name, meta_sz)

        self.add_blank_line(1)
        # Single continuous flowing paragraph (NO forced newline!), Thai distributed alignment (#2)
        self.add_p(
            "คณะกรรมการสอบโครงงานพัฒนาสมรรถนะวิชาชีพ ได้พิจารณาและเห็นชอบรายงานโครงงานฉบับนี้ เพื่อเป็นส่วนหนึ่งของการศึกษาตามหลักสูตรแล้ว",
            size_pt=self.body_sz,
            align=self.body_align("th"),
            first_line_in=0.5,
            parse_inline_bold=True,
        )

        approval = self.meta.get("approval") or {}
        committee = approval.get("committee") or []
        dept_head = approval.get("department_head") or {}
        director = approval.get("director") or {}
        approval_date = str(approval.get("approval_date_th") or "").strip()

        def _sig_row(items: list[dict[str, Any] | None], sig_sz: float = 14.5):
            """3-row borderless signature block so roles ALWAYS align horizontally even if a name wraps to 2 lines."""
            ncols = len(items)
            col_w = round(MAX_CONTENT_WIDTH_IN / ncols, 2)
            widths = [col_w] * (ncols - 1) + [round(MAX_CONTENT_WIDTH_IN - col_w * (ncols - 1), 2)]
            dots = "..........................." if ncols >= 3 else "......................................"
            stbl = self.doc.add_table(rows=3, cols=ncols)
            stbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            stbl.autofit = False
            set_table_borders_none(stbl)
            set_table_fixed_widths(stbl, widths)
            set_table_cell_margins(stbl, top_dxa=4, bottom_dxa=4, left_dxa=20, right_dxa=20)
            for r_i in range(3):
                set_row_cant_split(stbl.rows[r_i])
            for c_idx, item in enumerate(items):
                has_item = bool(item and (item.get("name") or item.get("role")))
                item_name = _safe_str(item.get("name")).strip() if has_item else ""
                texts = [
                    f"ลงชื่อ{dots}" if has_item else "",
                    f"({item_name or dots})" if has_item else "",
                    _safe_str(item.get("role")) if has_item else "",
                ]
                for r_i, txt in enumerate(texts):
                    cell = stbl.rows[r_i].cells[c_idx]
                    cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
                    p = cell.paragraphs[0]
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    set_paragraph_no_spacing(p)
                    if r_i < 2:
                        p.paragraph_format.keep_with_next = True
                    set_paragraph_rpr_default(p, self.font_name, sig_sz)
                    if txt:
                        style_run(p.add_run(add_thai_zwsp(txt) if r_i > 0 else txt), self.font_name, sig_sz)

        # Explicit blank line BEFORE คณะกรรมการสอบโครงงาน (#4)
        if committee:
            self.add_blank_line(1)
            self.add_p(
                "คณะกรรมการสอบโครงงาน",
                bold=True,
                align=WD_ALIGN_PARAGRAPH.CENTER,
                keep_with_next=True,
            )
            if len(committee) == 3:
                # 3-column single row fits all 3 committee members cleanly on Page ก!
                _sig_row(committee, sig_sz=14.0)
            else:
                for i in range(0, len(committee), 2):
                    left = committee[i]
                    right = committee[i + 1] if i + 1 < len(committee) else None
                    _sig_row([left, right], sig_sz=14.5)

        # Department Head & Director (same page!)
        if dept_head or director:
            self.add_blank_line(1)
            self.add_p(
                "ผู้อนุมัติ",
                bold=True,
                align=WD_ALIGN_PARAGRAPH.CENTER,
                keep_with_next=True,
            )
            _sig_row([dept_head if dept_head else None, director if director else None], sig_sz=14.5)

        if approval_date:
            self._add_exact_spacer(10)
            date_disp = approval_date if "วันที่อนุมัติ" in approval_date else f"วันที่อนุมัติ  {approval_date}"
            self.add_p(
                date_disp,
                size_pt=meta_sz,
                align=WD_ALIGN_PARAGRAPH.CENTER,
            )

    def build_abstract_th(self) -> None:
        abs_th = self.data.get("abstract_th") or {}
        if not abs_th:
            return
        self.add_next_section(kind="front_matter")
        self.add_opening_heading([("บทคัดย่อ", self.ch_title_sz)], include_in_toc=True, blank_lines_after=1)

        authors = self.meta.get("authors") or []
        advisors = self.meta.get("advisors") or []
        dept_th_clean = _strip_redundant_prefix(str(self.meta.get("department_th") or ""), ("สาขาวิชา",))
        year_th_clean = _strip_redundant_prefix(str(self.meta.get("academic_year_th") or ""), ("ปีการศึกษา",))
        info_rows = [
            ("ชื่อโครงงาน", str(self.meta.get("project_title_th") or "")),
            ("ผู้จัดทำ", ", ".join(str(a.get("name_th") or "") for a in authors if a.get("name_th"))),
            ("ครูที่ปรึกษา", ", ".join(str(a.get("name") or "") for a in advisors if a.get("name"))),
            ("สาขาวิชา", dept_th_clean),
            ("ปีการศึกษา", year_th_clean),
        ]
        self._add_kv_borderless_table(info_rows, col_widths=[1.30, 4.47], top_dxa=10, bottom_dxa=10)
        self._add_exact_spacer(8)

        for para in abs_th.get("paragraphs") or []:
            self.add_p(
                _safe_str(para),
                align=self.body_align("th"),
                first_line_in=0.5,
                parse_inline_bold=True,
            )

        kws = abs_th.get("keywords") or []
        if kws:
            self._add_exact_spacer(8)
            kw_prefix = "คำสำคัญ: "
            kw_indent = _measure_caption_prefix_in(kw_prefix, self.font_name, self.body_sz)
            p = self.add_p(align=WD_ALIGN_PARAGRAPH.LEFT, left_in=kw_indent, first_line_in=-kw_indent)
            style_run(p.add_run(kw_prefix), self.font_name, self.body_sz, bold=True)
            style_run(p.add_run(add_thai_zwsp(", ".join(_safe_str(k) for k in kws if _safe_str(k).strip()))), self.font_name, self.body_sz)

    def build_abstract_en(self) -> None:
        if not self.cfg.get("include_english_abstract", True):
            return
        abs_en = self.data.get("abstract_en") or {}
        if not abs_en:
            return
        self.add_next_section(kind="front_matter")
        self.add_opening_heading([("Abstract", self.ch_title_sz)], include_in_toc=True, blank_lines_after=1)

        authors = self.meta.get("authors") or []
        advisors = self.meta.get("advisors") or []
        adv_en_names = [str(a.get("name_en") or "").strip() for a in advisors if str(a.get("name_en") or "").strip()]
        dept_en_clean = _strip_redundant_prefix(str(self.meta.get("department_en") or ""), ("Department of", "Department:"))
        year_en_clean = _strip_redundant_prefix(
            str(self.meta.get("academic_year_en") or self.meta.get("academic_year_th") or ""),
            ("Academic Year", "ปีการศึกษา"),
        )
        info_rows: list[tuple[str, str]] = [
            ("Project Title", str(self.meta.get("project_title_en") or self.meta.get("project_title_th") or "")),
            ("Authors", ", ".join(str(a.get("name_en") or a.get("name_th") or "") for a in authors)),
        ]
        if adv_en_names:
            info_rows.append(("Advisor" if len(adv_en_names) == 1 else "Advisors", ", ".join(adv_en_names)))
        if dept_en_clean:
            info_rows.append(("Department", dept_en_clean))
        info_rows.extend([
            ("Institution", str(self.meta.get("college_name_en") or self.meta.get("college_name_th") or "")),
            ("Academic Year", year_en_clean),
        ])
        kv_pad = 6 if len(info_rows) >= 5 else 10
        self._add_kv_borderless_table(info_rows, col_widths=[1.35, 4.42], top_dxa=kv_pad, bottom_dxa=kv_pad)
        self._add_exact_spacer(8)

        for para in abs_en.get("paragraphs") or []:
            self.add_p(
                _safe_str(para),
                align=self.body_align("en"),
                first_line_in=0.5,
                parse_inline_bold=True,
            )

        kws = abs_en.get("keywords") or []
        if kws:
            self._add_exact_spacer(8)
            kw_prefix = "Keywords: "
            kw_indent = _measure_caption_prefix_in(kw_prefix, self.font_name, self.body_sz)
            p = self.add_p(align=WD_ALIGN_PARAGRAPH.LEFT, left_in=kw_indent, first_line_in=-kw_indent)
            style_run(p.add_run(kw_prefix), self.font_name, self.body_sz, bold=True)
            style_run(p.add_run(", ".join(_safe_str(k) for k in kws if _safe_str(k).strip())), self.font_name, self.body_sz)

    def build_acknowledgement(self) -> None:
        if not self.cfg.get("include_acknowledgement", True):
            return
        ack = self.data.get("acknowledgement") or {}
        if not ack:
            return
        self.add_next_section(kind="front_matter")
        self.add_opening_heading([("กิตติกรรมประกาศ", self.ch_title_sz)], include_in_toc=True, blank_lines_after=1)

        for para in ack.get("paragraphs") or []:
            self.add_p(
                _safe_str(para),
                align=self.body_align("th"),
                first_line_in=0.5,
                parse_inline_bold=True,
            )

        # Render sign-off cleanly at bottom-right (supports group 'คณะผู้จัดทำ' & solo 'ผู้จัดทำ')
        authors = self.meta.get("authors") or []
        default_signoff = "ผู้จัดทำ" if len(authors) == 1 else "คณะผู้จัดทำ"
        sign_off = _safe_str(ack.get("sign_off")).strip() or default_signoff
        self.add_blank_line(2)
        self.add_p(
            sign_off,
            bold=False,
            align=WD_ALIGN_PARAGRAPH.RIGHT,
            keep_together=True,
        )

    def _add_toc_header_row(self, left_label: str, right_label: str = "หน้า") -> None:
        p = self.add_p(keep_with_next=True)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(MAX_CONTENT_WIDTH_IN), WD_TAB_ALIGNMENT.RIGHT)
        style_run(p.add_run(left_label), self.font_name, self.body_sz, bold=True)
        style_run(p.add_run("\t"), self.font_name, self.body_sz, bold=True)
        style_run(p.add_run(right_label), self.font_name, self.body_sz, bold=True)
        # Clean breathing space below header row before entry 1 (strict No Spacing)
        self._add_exact_spacer(6, keep_with_next=True)

    def _configure_toc_continuation_header(self, sec, cont_title: str, left_label: str, right_label: str = "หน้า") -> None:
        """
        Configure page 2+ continuation header on TOC/LOT/LOF sections so multi-page
        tables of contents automatically display '<Title> (ต่อ)' + '<left_label> / หน้า'
        at the top of every continuation page while keeping page 1 clean!
        """
        fm_mode = str(self.cfg.get("front_matter_page_numbers", "thaiLetters"))
        show_page_num = fm_mode == "thaiLetters"

        sec.different_first_page_header_footer = True
        clear_header_footer(sec.footer, self.font_name, self.body_sz)
        clear_header_footer(sec.first_page_footer, self.font_name, self.body_sz)

        # Page 1 header: top-right Thai page number only (if enabled)
        clear_header_footer(sec.first_page_header, self.font_name, self.body_sz)
        if show_page_num:
            p1 = sec.first_page_header.paragraphs[0]
            p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            set_paragraph_no_spacing(p1)
            set_paragraph_rpr_default(p1, self.font_name, self.body_sz)
            add_complex_field(p1, "PAGE", font_name=self.font_name, size_pt=self.body_sz, placeholder_text="")

        # Page 2+ header: top-right Thai page number stays anchored at y=1.00" while an exact 18pt spacer
        # pushes '<Title> (ต่อ)' down to y >= 1.50" (cleanly at the 1.50" body top margin, never inside top margin)
        hdr = sec.header
        clear_header_footer(hdr, self.font_name, self.body_sz)
        p_pg = hdr.paragraphs[0]
        p_pg.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        set_paragraph_no_spacing(p_pg)
        set_paragraph_rpr_default(p_pg, self.font_name, self.body_sz)
        if show_page_num:
            add_complex_field(p_pg, "PAGE", font_name=self.font_name, size_pt=self.body_sz, placeholder_text="")

        p_sp = hdr.add_paragraph()
        set_paragraph_no_spacing(p_sp)
        p_sp.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p_sp.paragraph_format.line_spacing = Pt(18)  # 0.25 in below page-number line -> title starts >= 1.50"
        set_paragraph_rpr_default(p_sp, self.font_name, self.body_sz)

        p_title = hdr.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_paragraph_no_spacing(p_title)
        set_paragraph_rpr_default(p_title, self.font_name, self.ch_title_sz, bold=True)
        style_run(p_title.add_run(cont_title), self.font_name, self.ch_title_sz, bold=True)

        p_cols = hdr.add_paragraph()
        p_cols.alignment = WD_ALIGN_PARAGRAPH.LEFT
        set_paragraph_no_spacing(p_cols)
        p_cols.paragraph_format.tab_stops.add_tab_stop(Inches(MAX_CONTENT_WIDTH_IN), WD_TAB_ALIGNMENT.RIGHT)
        set_paragraph_rpr_default(p_cols, self.font_name, self.body_sz, bold=True)
        style_run(p_cols.add_run(left_label), self.font_name, self.body_sz, bold=True)
        style_run(p_cols.add_run("\t"), self.font_name, self.body_sz, bold=True)
        style_run(p_cols.add_run(right_label), self.font_name, self.body_sz, bold=True)

        p_gap = hdr.add_paragraph()
        set_paragraph_no_spacing(p_gap)
        p_gap.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p_gap.paragraph_format.line_spacing = Pt(6)
        set_paragraph_rpr_default(p_gap, self.font_name, self.body_sz)

    def build_toc(self) -> None:
        if not self.cfg.get("include_toc", True):
            return
        sec = self.add_next_section(kind="front_matter")
        self._configure_toc_continuation_header(sec, "สารบัญ (ต่อ)", "เรื่อง", "หน้า")
        # Do NOT put สารบัญ in Heading 1 so TOC does not list itself
        self.add_opening_heading([("สารบัญ", self.ch_title_sz)], include_in_toc=False, blank_lines_after=1)
        self._add_toc_header_row("เรื่อง", "หน้า")
        p = self.add_p()
        self._set_paragraph_style_id(p, "TOC1")
        add_complex_field(
            p,
            'TOC \\o "1-3" \\h \\z \\u',
            font_name=self.font_name,
            size_pt=self.body_sz,
            placeholder_text="[สารบัญอัตโนมัติ — คลิกขวาแล้วเลือก Update Field หรือรัน export_and_render_pdf.py --update-docx เพื่ออัปเดตเลขหน้า]",
            color_hex="444444",
        )

    def build_list_of_tables(self) -> None:
        if not self.cfg.get("include_list_of_tables", True):
            return
        tbl_prefix = str(self.cfg.get("table_prefix", "ตารางที่")).strip() or "ตารางที่"
        sec = self.add_next_section(kind="front_matter", compact_prev_break=True)
        self._configure_toc_continuation_header(sec, "สารบัญตาราง (ต่อ)", tbl_prefix, "หน้า")
        self.add_opening_heading([("สารบัญตาราง", self.ch_title_sz)], include_in_toc=True, blank_lines_after=1)
        self._add_toc_header_row(tbl_prefix, "หน้า")
        p = self.add_p()
        self._set_paragraph_style_id(p, "TableofFigures")
        add_complex_field(
            p,
            'TOC \\h \\z \\t "SPVC Table Caption,1"',
            font_name=self.font_name,
            size_pt=self.body_sz,
            placeholder_text="[สารบัญตารางอัตโนมัติ — คลิกขวาแล้วเลือก Update Field หรือรัน export_and_render_pdf.py --update-docx เพื่ออัปเดตเลขหน้า]",
            color_hex="444444",
        )

    def build_list_of_figures(self) -> None:
        if not self.cfg.get("include_list_of_figures", True):
            return
        sec = self.add_next_section(kind="front_matter", compact_prev_break=True)
        self._configure_toc_continuation_header(sec, "สารบัญภาพ (ต่อ)", "ภาพที่", "หน้า")
        self.add_opening_heading([("สารบัญภาพ", self.ch_title_sz)], include_in_toc=True, blank_lines_after=1)
        self._add_toc_header_row("ภาพที่", "หน้า")
        p = self.add_p()
        self._set_paragraph_style_id(p, "TableofFigures")
        add_complex_field(
            p,
            'TOC \\h \\z \\t "SPVC Figure Caption,1"',
            font_name=self.font_name,
            size_pt=self.body_sz,
            placeholder_text="[สารบัญภาพอัตโนมัติ — คลิกขวาแล้วเลือก Update Field หรือรัน export_and_render_pdf.py --update-docx เพื่ออัปเดตเลขหน้า]",
            color_hex="444444",
        )

    def _add_kv_borderless_table(
        self,
        rows: list[tuple[str, str]],
        col_widths: list[float],
        *,
        top_dxa: int = 16,
        bottom_dxa: int = 16,
        keep_block_together: bool = False,
        size_pt: float | None = None,
    ) -> None:
        if not rows:
            return
        sz = self.body_sz if size_pt is None else float(size_pt)
        tbl = self.doc.add_table(rows=len(rows), cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders_none(tbl)
        set_table_fixed_widths(tbl, col_widths, max_total_dxa=MAX_CONTENT_WIDTH_DXA)
        set_table_cell_margins(tbl, top_dxa=top_dxa, bottom_dxa=bottom_dxa, left_dxa=30, right_dxa=30)
        last_idx = len(rows) - 1
        for idx, (k, v) in enumerate(rows):
            set_row_cant_split(tbl.rows[idx])
            c0, c1 = tbl.rows[idx].cells
            p0 = c0.paragraphs[0]
            set_paragraph_no_spacing(p0)
            set_paragraph_widow_control(p0, True)
            if keep_block_together:
                p0.paragraph_format.keep_together = True
                if idx < last_idx:
                    p0.paragraph_format.keep_with_next = True
            set_paragraph_rpr_default(p0, self.font_name, sz, bold=True)
            style_run(p0.add_run(_safe_str(k)), self.font_name, sz, bold=True)

            p1 = c1.paragraphs[0]
            set_paragraph_no_spacing(p1)
            set_paragraph_widow_control(p1, True)
            if keep_block_together:
                p1.paragraph_format.keep_together = True
                if idx < last_idx:
                    p1.paragraph_format.keep_with_next = True
            set_paragraph_rpr_default(p1, self.font_name, sz)
            val_resolved = self._resolve_refs(_safe_str(v))
            for li, line in enumerate(val_resolved.split("\n")):
                if li > 0:
                    p1.add_run().add_break()
                style_run(p1.add_run(add_thai_zwsp(line)), self.font_name, sz)

    # ---- Chapters & Blocks ----

    def build_chapters(
        self,
        chapters_override: list[dict[str, Any]] | None = None,
        *,
        reuse_first_section: bool = False,
    ) -> None:
        chapters = chapters_override if chapters_override is not None else (self.data.get("chapters") or [])
        heading_style = _safe_str(self.cfg.get("heading_style"), "numbered")

        for ch_idx, ch in enumerate(chapters):
            ch_num = ch.get("number", ch_idx + 1)
            self.current_chapter_label = _safe_str(ch_num)
            self.chapter_table_idx = 0
            self.chapter_figure_idx = 0
            src_file = ch.get("_source_file")
            self._current_extra_dir = Path(src_file).parent if src_file else None

            if reuse_first_section and ch_idx == 0:
                sec0 = self.doc.sections[0]
                configure_section_a4_spvc(sec0)
                set_section_page_numbering(sec0, fmt="decimal", start=1)
                set_top_right_page_number_header(sec0, self.font_name, self.body_sz, hide_first_page=True)
                self.body_numbering_started = True
                self._in_landscape = False
            else:
                self.add_next_section(
                    kind="body_first" if ch_idx == 0 else "body_cont",
                    compact_prev_break=(ch_idx == 0),
                )

            # Chapter title (supports inverted-triangle explicit title_lines), 2 blank lines after
            raw_tl = ch.get("title_lines") or [_safe_str(ch.get("title"))]
            heading_parts: list[tuple[str, float]] = [(f"บทที่ {ch_num}", self.ch_title_sz)]
            for tl in raw_tl:
                s_tl = _safe_str(tl).strip()
                if s_tl:
                    heading_parts.append((s_tl, self.ch_subtitle_sz))
            self.add_opening_heading(heading_parts, include_in_toc=True, blank_lines_after=2)

            intro_paras = ch.get("intro_paragraphs") or []
            for ip in intro_paras:
                s_ip = _safe_str(ip)
                if s_ip:
                    self.add_p(
                        s_ip,
                        align=self.body_align("th"),
                        first_line_in=0.5,
                        parse_inline_bold=True,
                    )

            sections = ch.get("sections") or []
            for sec_idx, sec in enumerate(sections):
                sec_id = _safe_str(sec.get("id")).strip()
                sec_title = _safe_str(sec.get("title")).strip()
                pbb = bool(sec.get("page_break_before", False))

                if heading_style == "numbered" and sec_id:
                    full_sec_heading = f"{sec_id} {sec_title}"
                else:
                    full_sec_heading = sec_title

                if self._in_landscape:
                    self.add_next_section(kind="body_portrait_resume", compact_prev_break=True)

                # Use Word-suppressed space_before on Heading 2 (instead of a literal empty spacer paragraph)
                # so mid-page headings keep a clean gap while top-of-page headings start flush at y=1.50"!
                # IMPORTANT: Preserve the deliberate 2 blank lines ('สองเคาะ') after 'บทที่ X' when intro_paras is empty!
                if sec_idx > 0 or intro_paras:
                    self._pop_trailing_blank_paragraph()
                sec_space_before = 0.0
                if not pbb and (sec_idx > 0 or intro_paras):
                    sec_space_before = 24.0 if heading_style == "unnumbered" else 16.0

                self.add_p(
                    full_sec_heading,
                    size_pt=float(self.cfg["h1_size"]),
                    bold=True,
                    align=WD_ALIGN_PARAGRAPH.LEFT,
                    space_before_pt=sec_space_before,
                    keep_with_next=True,
                    page_break_before=pbb,
                    style="Heading 2",
                )
                self.render_blocks(sec.get("blocks") or [])
        self._current_extra_dir = None

    def _resolve_block_align(self, raw_align: str | None, default_lang: str = "th"):
        if not raw_align:
            return self.body_align(default_lang)
        mode = str(raw_align).strip().lower()
        if mode == "left":
            return WD_ALIGN_PARAGRAPH.LEFT
        if mode == "center":
            return WD_ALIGN_PARAGRAPH.CENTER
        if mode == "right":
            return WD_ALIGN_PARAGRAPH.RIGHT
        if mode == "justify":
            return WD_ALIGN_PARAGRAPH.JUSTIFY
        if mode in ("thai_distribute", "thaidistribute"):
            return "thaiDistribute"
        return self.body_align(default_lang)

    def render_blocks(self, blocks: list[dict[str, Any]]) -> None:
        allow_land = bool(self.cfg.get("allow_landscape", False))
        total_blks = len(blocks)
        for blk_idx, blk in enumerate(blocks):
            btype = str(blk.get("type") or "").strip().lower()
            pbb = bool(blk.get("page_break_before", False))
            want_landscape = allow_land and (str(blk.get("orientation") or "portrait").strip().lower() == "landscape")

            # Prevent stranding a subheading on a Portrait page immediately before a Landscape table/figure:
            # pull the subheading onto the Landscape page so keep_with_next binds it to its block.
            if (
                allow_land
                and not want_landscape
                and btype in ("subheading", "heading")
                and blk_idx + 1 < total_blks
                and isinstance(blocks[blk_idx + 1], dict)
                and str(blocks[blk_idx + 1].get("orientation") or "portrait").strip().lower() == "landscape"
            ):
                want_landscape = True

            just_switched_section = False
            if want_landscape and not self._in_landscape:
                self.add_next_section(kind="body_landscape", compact_prev_break=True)
                just_switched_section = True
            elif not want_landscape and self._in_landscape:
                self.add_next_section(kind="body_portrait_resume", compact_prev_break=True)
                just_switched_section = True

            # NEW_PAGE section break already starts on a fresh page; avoid double page-break blank page
            if just_switched_section:
                pbb = False

            if btype == "paragraph":
                text = str(blk.get("text") or "")
                if text:
                    self.add_p(
                        text,
                        align=self._resolve_block_align(blk.get("align"), "th"),
                        first_line_in=0.5,
                        page_break_before=pbb,
                        parse_inline_bold=True,
                    )

            elif btype in ("subheading", "heading"):
                lvl = int(blk.get("level") or 2)
                title = _safe_str(blk.get("title")).strip()
                in_toc = blk.get("in_toc", True)
                is_unnumbered = _safe_str(self.cfg.get("heading_style"), "numbered").strip().lower() == "unnumbered"
                if pbb:
                    self._pop_trailing_blank_paragraph()
                if lvl <= 2:
                    # Level-2 subheading (e.g. 1.4.1, 2.1.1): BOLD (w:b + w:bCs), No Spacing
                    # SPVC numbered mode: 0.50" (720 dxa); OVEC unnumbered mode (p.80 rule 3): 0.75" (1080 dxa)
                    # Setting in_toc: false renders bold lead-in WITHOUT Heading 3 so it never pollutes TOC!
                    l2_indent = 0.75 if is_unnumbered else 0.50
                    self.add_p(
                        title,
                        size_pt=float(self.cfg["h2_size"]),
                        bold=True,
                        align=WD_ALIGN_PARAGRAPH.LEFT,
                        left_in=l2_indent,
                        keep_with_next=True,
                        page_break_before=pbb,
                        style="Heading 3" if in_toc else None,
                    )
                else:
                    # Level-3 subheading: BOLD (w:b + w:bCs), 0.75" (numbered) / 1.00" (unnumbered)
                    l3_indent = 1.00 if is_unnumbered else 0.75
                    self.add_p(
                        title,
                        size_pt=float(self.cfg["h3_size"]),
                        bold=True,
                        align=WD_ALIGN_PARAGRAPH.LEFT,
                        left_in=l3_indent,
                        keep_with_next=True,
                        page_break_before=pbb,
                    )

            elif btype == "list":
                lstyle = str(blk.get("style") or "numbered").lower()
                list_align = self._resolve_block_align(blk.get("align"), "th")
                items = blk.get("items") or []
                self._render_list_items(items, lstyle=lstyle, list_align=list_align, pbb_first=pbb, depth=0)

            elif btype == "quote":
                text = str(blk.get("text") or "")
                if text:
                    self.add_p(
                        text,
                        align=self.body_align("th"),
                        left_in=0.57,
                        right_in=0.40,
                        first_line_in=0.0,
                        page_break_before=pbb,
                        parse_inline_bold=True,
                    )

            elif btype == "table":
                self._render_table(blk, is_landscape=want_landscape, suppress_pbb=just_switched_section)

            elif btype == "figure":
                self._render_figure(blk, is_landscape=want_landscape, suppress_pbb=just_switched_section)

            elif btype == "code":
                self._render_code_block(blk, is_landscape=want_landscape, suppress_pbb=just_switched_section)

            elif btype == "equation":
                self._render_equation_block(blk, is_landscape=want_landscape, suppress_pbb=just_switched_section)

            else:
                print(f"[WARN] Unknown block type skipped: {btype!r}", file=sys.stderr)

    def _render_list_items(
        self,
        items: list[Any],
        *,
        lstyle: str = "numbered",
        list_align=WD_ALIGN_PARAGRAPH.LEFT,
        pbb_first: bool = False,
        depth: int = 0,
    ) -> None:
        """Render flat or nested lists (up to 6 levels) supporting bullet, numbered, thai_alpha, paren_num, paren_thai."""
        hang_in = 0.25
        if lstyle in ("numbered", "right_paren", "paren_num"):
            if len(items) >= 100:
                hang_in = 0.40
            elif len(items) >= 10:
                hang_in = 0.30
        for idx, item in enumerate(items):
            if isinstance(item, dict):
                item_text = self._resolve_refs(item.get("text"))
                sub_items = item.get("children") or item.get("items") or []
                sub_style = _safe_str(item.get("style"), "paren_num" if depth == 0 else "paren_thai").lower()
                item_depth = max(0, int(item.get("level", depth + 1)) - 1) if "level" in item else depth
            else:
                item_text = self._resolve_refs(item)
                sub_items = []
                sub_style = "bullet"
                item_depth = depth

            eff_left = 0.50 + hang_in + (min(item_depth, 5) * 0.28)
            is_bullet = lstyle == "bullet"
            if is_bullet:
                prefix = "•\t"
            elif lstyle == "thai_alpha":
                letter = THAI_ALPHA_ITEMS[idx] if idx < len(THAI_ALPHA_ITEMS) else str(idx + 1)
                prefix = f"{letter}.\t"
            elif lstyle == "paren_num":
                prefix = f"({idx + 1})\t"
            elif lstyle == "paren_thai":
                letter = THAI_ALPHA_ITEMS[idx] if idx < len(THAI_ALPHA_ITEMS) else str(idx + 1)
                prefix = f"({letter})\t"
            elif lstyle == "right_paren":
                prefix = f"{idx + 1})\t"
            else:
                prefix = f"{idx + 1}.\t"

            eff_list_align = (
                WD_ALIGN_PARAGRAPH.JUSTIFY
                if (list_align == "thaiDistribute" and _LONG_PLACEHOLDER_RE.search(item_text))
                else list_align
            )
            p = self.add_p(
                align=eff_list_align,
                left_in=eff_left,
                first_line_in=-hang_in,
                page_break_before=(pbb_first and idx == 0 and depth == 0),
            )
            p.paragraph_format.tab_stops.add_tab_stop(Inches(eff_left), WD_TAB_ALIGNMENT.LEFT)
            style_run(p.add_run(prefix), self.font_name, self.body_sz, bold=is_bullet)
            rendered_txt = add_identifier_zwsp(item_text)
            add_formatted_runs(p, rendered_txt, self.font_name, self.body_sz, base_bold=False)
            if sub_items:
                self._render_list_items(sub_items, lstyle=sub_style, list_align=list_align, pbb_first=False, depth=item_depth + 1)

    def _render_code_block(self, blk: dict[str, Any], *, is_landscape: bool = False, suppress_pbb: bool = False) -> None:
        """Render a shaded monospace code block (Consolas 12 pt, No Spacing, keep_together)."""
        raw_code = blk.get("code") if "code" in blk else blk.get("text")
        code_text = _safe_str(raw_code).rstrip("\n")
        if not code_text.strip():
            return
        caption = self._resolve_refs(blk.get("caption") or "").strip()
        lang = str(blk.get("language") or "").strip()
        pbb = False if suppress_pbb else bool(blk.get("page_break_before", False))
        max_w = MAX_LANDSCAPE_CONTENT_WIDTH_IN if is_landscape else MAX_CONTENT_WIDTH_IN
        max_dxa = MAX_LANDSCAPE_CONTENT_WIDTH_DXA if is_landscape else MAX_CONTENT_WIDTH_DXA
        code_sz = float(blk.get("font_size") or 12.0)

        if not pbb and not is_landscape:
            self._add_exact_spacer(6, keep_with_next=bool(caption))

        if caption:
            lbl = f"{caption} ({lang.upper()})" if (lang and lang.lower() not in caption.lower()) else caption
            self.add_p(
                lbl,
                size_pt=max(14.0, self.body_sz - 1),
                bold=True,
                align=WD_ALIGN_PARAGRAPH.LEFT,
                keep_with_next=True,
                page_break_before=pbb,
                thai_zwsp=True,
            )
            pbb = False

        tbl = self.doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_fixed_widths(tbl, [max_w], max_total_dxa=max_dxa)
        set_table_cell_margins(tbl, top_dxa=80, bottom_dxa=80, left_dxa=120, right_dxa=120)
        set_row_cant_split(tbl.rows[0])
        cell = tbl.cell(0, 0)
        set_cell_shading(cell, "F6F8FA")
        set_cell_borders(
            cell,
            top={"val": "single", "sz": 4, "color": "CBD5E1"},
            bottom={"val": "single", "sz": 4, "color": "CBD5E1"},
            left={"val": "single", "sz": 12, "color": "475569"},
            right={"val": "single", "sz": 4, "color": "CBD5E1"},
        )
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        set_paragraph_no_spacing(p)
        p.paragraph_format.keep_together = True
        if pbb:
            p.paragraph_format.page_break_before = True
        set_paragraph_widow_control(p, True)
        set_paragraph_rpr_default(p, CODE_FONT_NAME, code_sz)
        for li, line in enumerate(code_text.split("\n")):
            if li > 0:
                r_br = p.add_run()
                style_run(r_br, CODE_FONT_NAME, code_sz)
                r_br.add_break()
            style_run(p.add_run(line), CODE_FONT_NAME, code_sz, color_hex="111827")

        if not is_landscape:
            self._add_exact_spacer(6)

    def _render_equation_block(self, blk: dict[str, Any], *, is_landscape: bool = False, suppress_pbb: bool = False) -> None:
        """Render a centered display equation with optional right-aligned equation number (e.g., '(3.1)')."""
        raw_formula = blk.get("formula") if "formula" in blk else blk.get("text")
        formula = _safe_str(raw_formula).strip()
        if not formula:
            return
        num_raw = str(blk.get("number") or "").strip()
        if num_raw and not num_raw.startswith("("):
            num_disp = f"({num_raw})"
        else:
            num_disp = num_raw
        pbb = False if suppress_pbb else bool(blk.get("page_break_before", False))
        max_w = MAX_LANDSCAPE_CONTENT_WIDTH_IN if is_landscape else MAX_CONTENT_WIDTH_IN
        max_dxa = MAX_LANDSCAPE_CONTENT_WIDTH_DXA if is_landscape else MAX_CONTENT_WIDTH_DXA

        if pbb:
            p_brk = self.doc.add_paragraph()
            set_paragraph_no_spacing(p_brk)
            p_brk.paragraph_format.page_break_before = True
            p_brk.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            p_brk.paragraph_format.line_spacing = Pt(1)
            set_paragraph_rpr_default(p_brk, self.font_name, self.body_sz)

        # Clean 3-column borderless layout: [side_pad, centered_formula, right_number]
        side_w = 0.75
        mid_w = round(max_w - 2 * side_w, 3)
        tbl = self.doc.add_table(rows=1, cols=3)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders_none(tbl)
        set_table_fixed_widths(tbl, [side_w, mid_w, side_w], max_total_dxa=max_dxa)
        set_table_cell_margins(tbl, top_dxa=14, bottom_dxa=14, left_dxa=20, right_dxa=20)
        set_row_cant_split(tbl.rows[0])

        c_left, c_mid, c_right = tbl.rows[0].cells
        for c in (c_left, c_mid, c_right):
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

        p_l = c_left.paragraphs[0]
        set_paragraph_no_spacing(p_l)
        set_paragraph_rpr_default(p_l, self.font_name, self.body_sz)

        p_m = c_mid.paragraphs[0]
        p_m.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_paragraph_no_spacing(p_m)
        set_paragraph_widow_control(p_m, True)
        set_paragraph_rpr_default(p_m, self.font_name, self.body_sz)
        # Render native Word OMML (<m:oMathPara><m:oMath>) for clean stacked fractions/radicals/symbols
        eq_lines = [ln.strip() for ln in formula.split("\n") if ln.strip()]
        for li, line in enumerate(eq_lines):
            target_p = p_m if li == 0 else c_mid.add_paragraph()
            if li > 0:
                target_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                set_paragraph_no_spacing(target_p)
                set_paragraph_widow_control(target_p, True)
                set_paragraph_rpr_default(target_p, self.font_name, self.body_sz)
            append_omml_equation(target_p, line, max(12.0, self.body_sz - 2))

        p_r = c_right.paragraphs[0]
        p_r.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        set_paragraph_no_spacing(p_r)
        set_paragraph_rpr_default(p_r, self.font_name, self.body_sz)
        if num_disp:
            style_run(p_r.add_run(num_disp), self.font_name, self.body_sz, bold=False)

    def _next_table_label(self) -> str:
        self.global_table_idx += 1
        self.chapter_table_idx += 1
        prefix = str(self.cfg.get("table_prefix", "ตารางที่")).strip() or "ตารางที่"
        if str(self.cfg.get("numbering_style", "continuous")) == "by_chapter" and self.current_chapter_label:
            return f"{prefix} {self.current_chapter_label}.{self.chapter_table_idx}"
        return f"{prefix} {self.global_table_idx}"

    def _next_figure_label(self) -> str:
        self.global_figure_idx += 1
        self.chapter_figure_idx += 1
        if str(self.cfg.get("numbering_style", "continuous")) == "by_chapter" and self.current_chapter_label:
            return f"ภาพที่ {self.current_chapter_label}.{self.chapter_figure_idx}"
        return f"ภาพที่ {self.global_figure_idx}"

    def _compute_col_widths(
        self,
        num_cols: int,
        raw_widths: list[Any] | None,
        headers: list[str],
        rows: list[list[Any]],
        max_w: float = MAX_CONTENT_WIDTH_IN,
    ) -> list[float]:
        if raw_widths is not None:
            if len(raw_widths) == num_cols:
                # Support percentages ("25%", "30%" or numbers summing to ~100) as well as inches
                is_pct = any(isinstance(w, str) and "%" in w for w in raw_widths)
                nums = []
                for w in raw_widths:
                    s = _safe_str(w).strip().rstrip("%").strip()
                    nums.append(max(0.01, float(s)))
                total_raw = sum(nums)
                if is_pct or total_raw > max_w * 2.5:
                    widths = [max_w * (v / max(total_raw, 1e-6)) for v in nums]
                else:
                    widths = [max(0.08, v) for v in nums]
                return _clamp_widths_sum(widths, max_w, respect_small=True)
            print(
                f"[WARN] col_widths length ({len(raw_widths)}) != num_cols ({num_cols}); auto-computing column widths.",
                file=sys.stderr,
            )

        # Ignore Thai combining marks & inline formatting markers (**/*/^/~) and account for colspan
        col_lens: list[list[float]] = [[_visual_char_len(headers[c])] for c in range(num_cols)]
        for r in rows[:40]:
            if not isinstance(r, list):
                continue
            c_cur = 0
            for cell_val in r:
                if c_cur >= num_cols:
                    break
                cspan = max(1, int(cell_val.get("colspan") or 1)) if isinstance(cell_val, dict) else 1
                vlen = min(_visual_char_len(cell_val), 60.0)
                if cspan == 1:
                    col_lens[c_cur].append(vlen)
                else:
                    per_col = vlen / float(cspan)
                    for dc in range(min(cspan, num_cols - c_cur)):
                        col_lens[c_cur + dc].append(per_col)
                c_cur += cspan

        scores = [max(sum(ls) / max(len(ls), 1), 4.0) for ls in col_lens]
        s_total = sum(scores)
        min_auto = min(0.55, max(0.10, max_w / max(num_cols, 1)))
        widths = [max(min_auto, max_w * (sc / max(s_total, 1e-6))) for sc in scores]
        return _clamp_widths_sum(widths, max_w)

    def _slice_table_rows(
        self,
        rows: list[list[Any]],
        split_spec: Any,
        *,
        col_widths: list[float] | None = None,
        tbl_sz: float = 16.0,
        is_landscape: bool = False,
    ) -> list[tuple[int, list[list[Any]]]]:
        """Split rows into explicit page chunks when table.split_at_rows is provided (list[int] or 'auto')."""
        if not split_spec or not rows:
            return [(0, rows)]
        if isinstance(split_spec, str) and split_spec.strip().lower() == "auto":
            n_rows = len(rows)
            n_cols = len(col_widths) if col_widths else max((len(r) for r in rows if isinstance(r, list)), default=1)
            widths = col_widths or [MAX_CONTENT_WIDTH_IN / max(n_cols, 1)] * max(n_cols, 1)
            max_lines_first = 18.0 if is_landscape else 28.0
            max_lines_cont = 20.0 if is_landscape else 34.0

            # Compute per-row line height & track vertical rowspan groups so splits NEVER break a rowspan
            row_h: list[float] = []
            rowspan_end: list[int] = list(range(n_rows))
            occupied: list[list[bool]] = [[False] * len(widths) for _ in range(n_rows)]
            for r_idx, row in enumerate(rows):
                est_lines = 1
                c_cur = 0
                for cell in (row if isinstance(row, list) else []):
                    while c_cur < len(widths) and occupied[r_idx][c_cur]:
                        c_cur += 1
                    if c_cur >= len(widths):
                        break
                    cspan = max(1, min(int(cell.get("colspan") or 1), len(widths) - c_cur)) if isinstance(cell, dict) else 1
                    rspan = max(1, min(int(cell.get("rowspan") or 1), n_rows - r_idx)) if isinstance(cell, dict) else 1
                    for dr in range(rspan):
                        for dc in range(cspan):
                            occupied[r_idx + dr][c_cur + dc] = True
                    if rspan > 1:
                        rowspan_end[r_idx] = max(rowspan_end[r_idx], r_idx + rspan - 1)
                    txt = _cell_plain_text(cell)
                    cw = sum(widths[c_cur : c_cur + cspan])
                    chars_per_line = max(8.0, cw * (13.5 if tbl_sz <= 14.5 else 11.5))
                    line_cnt = sum(max(1, int(math.ceil(_visual_char_len(ln) / chars_per_line))) for ln in txt.split("\n"))
                    est_lines = max(est_lines, max(1, int(math.ceil(line_cnt / float(rspan)))))
                    c_cur += cspan
                row_h.append(est_lines + 0.45)

            groups: list[tuple[int, int, float]] = []
            i = 0
            while i < n_rows:
                end = rowspan_end[i]
                j = i
                while j <= end:
                    end = max(end, rowspan_end[j])
                    j += 1
                groups.append((i, end + 1, sum(row_h[i : end + 1])))
                i = end + 1

            chunks: list[tuple[int, list[list[Any]]]] = []
            cur_start = 0
            cur_end = 0
            cur_lines = 0.0
            row_budget = max_lines_first
            for g_start, g_end, g_h in groups:
                if cur_end > cur_start and (cur_lines + g_h) > row_budget:
                    chunks.append((cur_start, rows[cur_start:cur_end]))
                    cur_start = g_start
                    cur_end = g_end
                    cur_lines = g_h
                    row_budget = max_lines_cont
                else:
                    if cur_end == cur_start:
                        cur_start = g_start
                    cur_end = g_end
                    cur_lines += g_h
            if cur_end > cur_start:
                chunks.append((cur_start, rows[cur_start:cur_end]))
            return chunks if chunks else [(0, rows)]

        if not isinstance(split_spec, list):
            return [(0, rows)]

        chunks = []
        pos = 0
        for count in split_spec:
            cnt = int(count)
            if cnt <= 0:
                continue
            if pos >= len(rows):
                break
            chunks.append((pos, rows[pos : pos + cnt]))
            pos += cnt
        if pos < len(rows):
            chunks.append((pos, rows[pos:]))
        return chunks if chunks else [(0, rows)]

    def _resolve_summary_row_indices(self, blk: dict[str, Any], rows: list[list[Any]]) -> set[int]:
        """Resolve 0-based indices of summary/total rows (explicit summary_rows or auto-detected 'รวม...')."""
        total_rows = len(rows)
        explicit = blk.get("summary_rows")
        result: set[int] = set()
        if explicit is not None:
            for idx in explicit:
                i = int(idx)
                if i < 0:
                    i = total_rows + i
                if 0 <= i < total_rows:
                    result.add(i)
            return result

        if blk.get("auto_summary_style", True) is False:
            return result

        for r_i, r_vals in enumerate(rows):
            first_non_empty = ""
            for v in r_vals:
                raw_v = v.get("text", "") if isinstance(v, dict) else v
                s = _safe_str(raw_v).replace("**", "").strip()
                if s:
                    first_non_empty = s
                    break
            low = first_non_empty.lower()
            if any(low.startswith(pref) for pref in SUMMARY_ROW_PREFIXES):
                result.add(r_i)
        return result

    def _build_single_table_grid(
        self,
        headers: list[str],
        chunk_rows: list[list[Any]],
        col_widths: list[float],
        align_spec: list[Any],
        *,
        header_rows: list[list[Any]] | None = None,
        row_offset: int = 0,
        summary_indices: set[int] | None = None,
        font_size: float | None = None,
        cell_padding_v: int | None = None,
        border_style_override: str | None = None,
        is_last_chunk: bool = True,
        is_landscape: bool = False,
    ) -> None:
        num_cols = len(col_widths) if col_widths else len(headers)
        eff_header_rows: list[list[Any]] = list(header_rows) if header_rows else [headers]
        num_hdr_rows = len(eff_header_rows)
        num_body_rows = len(chunk_rows)
        summary_set = summary_indices or set()
        align_map = {
            "left": WD_ALIGN_PARAGRAPH.LEFT,
            "center": WD_ALIGN_PARAGRAPH.CENTER,
            "right": WD_ALIGN_PARAGRAPH.RIGHT,
        }
        valign_map = {
            "top": WD_ALIGN_VERTICAL.TOP,
            "center": WD_ALIGN_VERTICAL.CENTER,
            "bottom": WD_ALIGN_VERTICAL.BOTTOM,
        }
        tbl = self.doc.add_table(rows=num_hdr_rows + num_body_rows, cols=num_cols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False

        if font_size is not None:
            tbl_sz = float(font_size)
            # When an ultra-wide table (>=12 cols) is forced into Portrait A4, cap font size so fixed cols never blow out
            if not is_landscape and num_cols >= 12 and tbl_sz > 12.0:
                tbl_sz = 12.0
        else:
            if not is_landscape and num_cols >= 12:
                tbl_sz = 12.0
            elif num_cols >= 6:
                tbl_sz = max(14.0, self.body_sz - 2)
            else:
                tbl_sz = self.body_sz
        if num_cols >= 18 and not is_landscape:
            pad_lr = 10
        elif num_cols >= 12:
            pad_lr = 15 if not is_landscape else 20
        elif num_cols >= 6 or tbl_sz <= 14.0:
            pad_lr = 50
        else:
            pad_lr = 75
        pad_v = int(cell_padding_v) if cell_padding_v is not None else (28 if tbl_sz <= 14.0 else 36)

        # Header row(s) with full colspan & rowspan support, <w:tblHeader/>, <w:cantSplit/>, <w:keepNext/>, No Spacing
        hdr_occupied: list[list[bool]] = [[False] * num_cols for _ in range(num_hdr_rows)]
        for hr_idx, hrow_vals in enumerate(eff_header_rows):
            hdr_row = tbl.rows[hr_idx]
            set_row_repeat_header(hdr_row)
            set_row_cant_split(hdr_row)
            c_cursor = 0
            for h_spec in hrow_vals:
                while c_cursor < num_cols and hdr_occupied[hr_idx][c_cursor]:
                    c_cursor += 1
                if c_cursor >= num_cols:
                    break
                if isinstance(h_spec, dict):
                    h_text = _safe_str(h_spec.get("text"))
                    colspan = max(1, min(int(h_spec.get("colspan", 1)), num_cols - c_cursor))
                    rowspan = max(1, min(int(h_spec.get("rowspan", 1)), num_hdr_rows - hr_idx))
                    h_align = align_map.get(str(h_spec.get("align", "center")).lower(), WD_ALIGN_PARAGRAPH.CENTER)
                    h_shade = h_spec.get("shading")
                else:
                    h_text = _safe_str(h_spec)
                    colspan = 1
                    rowspan = 1
                    h_align = WD_ALIGN_PARAGRAPH.CENTER
                    h_shade = None

                for dr in range(rowspan):
                    for dc in range(colspan):
                        hdr_occupied[hr_idx + dr][c_cursor + dc] = True

                cell = tbl.cell(hr_idx, c_cursor)
                if colspan > 1 or rowspan > 1:
                    end_cell = tbl.cell(hr_idx + rowspan - 1, c_cursor + colspan - 1)
                    cell = cell.merge(end_cell)
                    for extra_p in list(cell.paragraphs[1:]):
                        extra_p._element.getparent().remove(extra_p._element)

                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                if h_shade:
                    set_cell_shading(cell, str(h_shade))
                p = cell.paragraphs[0]
                p.alignment = h_align
                set_paragraph_no_spacing(p)
                if num_body_rows > 0:
                    p.paragraph_format.keep_with_next = True
                set_paragraph_widow_control(p, True)
                set_paragraph_rpr_default(p, self.font_name, tbl_sz, bold=True)
                hdr_span_w = sum(col_widths[c_cursor : min(c_cursor + colspan, len(col_widths))])
                for li, line in enumerate(self._resolve_refs(h_text).split("\n")):
                    if li > 0:
                        r_br = p.add_run()
                        style_run(r_br, self.font_name, tbl_sz, bold=True)
                        r_br.add_break()
                    style_run(
                        p.add_run(add_thai_zwsp(add_identifier_zwsp(line), allow_compound_split=(hdr_span_w < 1.30))),
                        self.font_name,
                        tbl_sz,
                        bold=True,
                    )
                c_cursor += colspan

            for c_rem in range(num_cols):
                if not hdr_occupied[hr_idx][c_rem]:
                    rem_cell = tbl.cell(hr_idx, c_rem)
                    p_rem = rem_cell.paragraphs[0]
                    set_paragraph_no_spacing(p_rem)
                    if num_body_rows > 0:
                        p_rem.paragraph_format.keep_with_next = True
                    set_paragraph_widow_control(p_rem, True)
                    set_paragraph_rpr_default(p_rem, self.font_name, tbl_sz, bold=True)

        # Guarantee EVERY paragraph in EVERY header row (including vMerge continuation cells) has <w:keepNext/>
        # so MS Word NEVER strands a table header row alone at the bottom of a page without its first data row!
        if num_body_rows > 0:
            for tr_hdr in tbl._tbl.findall(qn("w:tr"))[:num_hdr_rows]:
                for tc_hdr in tr_hdr.findall(qn("w:tc")):
                    for p_el in tc_hdr.findall(qn("w:p")):
                        pPr_el = _get_or_add(p_el, "w:pPr")
                        _get_or_add(pPr_el, "w:keepNext")

        # Body rows with full colspan & rowspan support
        has_arrow_cells = any(
            isinstance(c, dict) and (c.get("arrow") is not None or c.get("gantt_arrow") is not None)
            for row_vals in chunk_rows
            for c in row_vals
        )
        occupied: list[list[bool]] = [[False] * num_cols for _ in range(num_body_rows)]
        for r_idx, row_vals in enumerate(chunk_rows):
            global_r_idx = row_offset + r_idx
            is_summary = global_r_idx in summary_set
            tbl_r_idx = num_hdr_rows + r_idx
            row = tbl.rows[tbl_r_idx]
            set_row_cant_split(row)
            c_cursor = 0
            for cell_spec in row_vals:
                while c_cursor < num_cols and occupied[r_idx][c_cursor]:
                    c_cursor += 1
                if c_cursor >= num_cols:
                    break

                if isinstance(cell_spec, dict):
                    raw_val = _safe_str(cell_spec.get("text"))
                    colspan = max(1, min(int(cell_spec.get("colspan", 1)), num_cols - c_cursor))
                    rowspan = max(1, min(int(cell_spec.get("rowspan", 1)), num_body_rows - r_idx))
                    cell_align_override = cell_spec.get("align")
                    cell_valign_override = cell_spec.get("valign")
                    cell_bold_override = cell_spec.get("bold")
                    cell_shade = cell_spec.get("shading")
                    cell_arrow = cell_spec.get("arrow") if cell_spec.get("arrow") is not None else cell_spec.get("gantt_arrow")
                else:
                    raw_val = _safe_str(cell_spec)
                    colspan = 1
                    rowspan = 1
                    cell_align_override = None
                    cell_valign_override = None
                    cell_bold_override = None
                    cell_shade = None
                    cell_arrow = None

                for dr in range(rowspan):
                    for dc in range(colspan):
                        occupied[r_idx + dr][c_cursor + dc] = True

                cell = tbl.cell(tbl_r_idx, c_cursor)
                if colspan > 1 or rowspan > 1:
                    end_cell = tbl.cell(tbl_r_idx + rowspan - 1, c_cursor + colspan - 1)
                    cell = cell.merge(end_cell)
                    # Clear extra empty paragraphs python-docx may create on merge
                    for extra_p in list(cell.paragraphs[1:]):
                        extra_p._element.getparent().remove(extra_p._element)

                if cell_valign_override and str(cell_valign_override).lower() in valign_map:
                    cell.vertical_alignment = valign_map[str(cell_valign_override).lower()]
                elif rowspan > 1 or cell_shade or cell_arrow or has_arrow_cells:
                    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                else:
                    cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
                if cell_shade and not cell_arrow:
                    set_cell_shading(cell, str(cell_shade))

                al_key = (
                    str(cell_align_override).lower()
                    if cell_align_override
                    else ("center" if cell_arrow else (str(align_spec[c_cursor]).lower() if c_cursor < len(align_spec) else "left"))
                )
                cell_bold = bool(cell_bold_override) if cell_bold_override is not None else is_summary
                p = cell.paragraphs[0]
                p.alignment = align_map.get(al_key, WD_ALIGN_PARAGRAPH.LEFT)
                set_paragraph_no_spacing(p)
                set_paragraph_widow_control(p, True)
                set_paragraph_rpr_default(p, self.font_name, tbl_sz, bold=True if cell_bold else None)

                span_w_in = sum(col_widths[c_cursor : min(c_cursor + colspan, len(col_widths))])
                if cell_arrow:
                    arrow_style = "both" if cell_arrow is True else str(cell_arrow).strip().lower()
                    _set_tc_margins(cell._tc, top_dxa=pad_v, bottom_dxa=pad_v, left_dxa=0, right_dxa=0)
                    arrow_w_in = max(0.14, round(span_w_in - 0.015, 3))
                    arrow_buf = _render_gantt_arrow_png_bytes(arrow_w_in, style=arrow_style, height_in=0.13)
                    r_arr = p.add_run()
                    style_run(r_arr, self.font_name, tbl_sz)
                    r_arr.add_picture(arrow_buf, width=Inches(arrow_w_in))
                else:
                    resolved_val = self._resolve_refs(raw_val)
                    cell_sz = tbl_sz
                    # Prevent narrow table cells (< 1.15") from mid-syllable chopping unbreakable [...] placeholders
                    # (e.g. '[กรอกข้อมูลจ / ริง]') while preserving verbatim [...] text for Ctrl+F!
                    if span_w_in < 1.15 and "[" in resolved_val and "]" in resolved_val:
                        inner_w = max(0.25, span_w_in - (pad_lr * 2) / 1440.0 - 0.02)
                        vlen = _visual_char_len(resolved_val)
                        est_w = vlen * 0.068 * (cell_sz / 15.0)
                        if est_w > inner_w and cell_sz > 12.5:
                            cell_sz = max(12.5, round(cell_sz * (inner_w / est_w), 1))
                            set_paragraph_rpr_default(p, self.font_name, cell_sz, bold=True if cell_bold else None)
                    for li, line in enumerate(resolved_val.split("\n")):
                        if li > 0:
                            r_br = p.add_run()
                            style_run(r_br, self.font_name, cell_sz, bold=cell_bold)
                            r_br.add_break()
                        # Insert clean wrap hints for long .py filenames / snake_case identifiers in table cells
                        add_formatted_runs(
                            p,
                            add_identifier_zwsp(line),
                            self.font_name,
                            cell_sz,
                            base_bold=cell_bold,
                            allow_compound_split=(span_w_in < 1.30),
                        )

                c_cursor += colspan

            # Ensure any unfilled cells in a short row also have strict No Spacing & font defaults
            for c_rem in range(num_cols):
                if not occupied[r_idx][c_rem]:
                    rem_cell = tbl.cell(tbl_r_idx, c_rem)
                    p_rem = rem_cell.paragraphs[0]
                    set_paragraph_no_spacing(p_rem)
                    set_paragraph_widow_control(p_rem, True)
                    set_paragraph_rpr_default(p_rem, self.font_name, tbl_sz)

        max_tbl_dxa = MAX_LANDSCAPE_CONTENT_WIDTH_DXA if is_landscape else MAX_CONTENT_WIDTH_DXA
        set_table_fixed_widths(tbl, col_widths, max_total_dxa=max_tbl_dxa)
        set_table_cell_margins(tbl, top_dxa=pad_v, bottom_dxa=pad_v, left_dxa=pad_lr, right_dxa=pad_lr)

        border_style = str(border_style_override or self.cfg.get("table_border_style", "full_grid")).strip().lower()
        if border_style == "academic_double":
            set_table_academic_borders(tbl, is_last_chunk=is_last_chunk, header_row_count=num_hdr_rows)
        else:
            set_table_full_grid_borders(tbl, header_row_count=num_hdr_rows)

        # Apply subtle tint & crisp top border on summary/total rows (direct <w:tc> iteration avoids proxy id() reuse)
        all_trs = tbl._tbl.findall(qn("w:tr"))
        for r_idx in range(num_body_rows):
            if (row_offset + r_idx) in summary_set:
                str_el = all_trs[num_hdr_rows + r_idx]
                for tc in str_el.findall(qn("w:tc")):
                    _set_tc_shading(tc, "F2F4F8")
                    if border_style == "academic_double":
                        is_final_bottom_row = is_last_chunk and (r_idx == num_body_rows - 1)
                        bot_v = "double" if is_final_bottom_row else "single"
                        bot_sz = 4 if is_final_bottom_row else 6
                        _set_tc_borders(
                            tc,
                            top={"val": "single", "sz": 6, "color": "000000"},
                            bottom={"val": bot_v, "sz": bot_sz, "color": "000000"},
                            left={"val": "none"},
                            right={"val": "none"},
                        )
                    else:
                        _set_tc_borders(
                            tc,
                            top={"val": "single", "sz": 6, "color": "000000"},
                            bottom={"val": "single", "sz": 6, "color": "000000"},
                        )

    def _render_table(self, blk: dict[str, Any], *, is_landscape: bool = False, suppress_pbb: bool = False) -> None:
        raw_header_rows = blk.get("header_rows")
        header_rows: list[list[Any]] | None = None
        if isinstance(raw_header_rows, list) and len(raw_header_rows) > 0:
            header_rows = [r for r in raw_header_rows if isinstance(r, list)]

        headers = [_safe_str(h) for h in (blk.get("headers") or [])]
        rows = blk.get("rows") or []
        if header_rows:
            inferred_cols = sum(
                max(1, int(c.get("colspan", 1))) if isinstance(c, dict) else 1
                for c in header_rows[0]
            )
            if not headers:
                headers = [f"คอลัมน์ {i + 1}" for i in range(inferred_cols)]
            num_cols = inferred_cols
        else:
            if not headers and rows:
                headers = [f"คอลัมน์ {i + 1}" for i in range(len(rows[0]))]
            if not headers:
                return
            num_cols = len(headers)

        max_w = MAX_LANDSCAPE_CONTENT_WIDTH_IN if is_landscape else MAX_CONTENT_WIDTH_IN
        label = self._next_table_label()
        title = self._resolve_refs(blk.get("title") or "").strip()
        pbb = False if suppress_pbb else bool(blk.get("page_break_before", False))
        raw_widths = blk.get("col_widths") if blk.get("col_widths") is not None else blk.get("col_widths_in")
        col_widths = self._compute_col_widths(num_cols, raw_widths, headers, rows, max_w=max_w)
        align_spec = blk.get("align") or []
        font_size = float(blk["font_size"]) if blk.get("font_size") is not None else None
        eff_tbl_sz = font_size if font_size is not None else (max(14.0, self.body_sz - 2) if num_cols >= 6 else self.body_sz)
        chunks = self._slice_table_rows(
            rows,
            blk.get("split_at_rows"),
            col_widths=col_widths,
            tbl_sz=eff_tbl_sz,
            is_landscape=is_landscape,
        )
        summary_indices = self._resolve_summary_row_indices(blk, rows)
        cell_pad_v = int(blk["cell_padding_v"]) if blk.get("cell_padding_v") is not None else (20 if blk.get("compact") else None)
        border_override = blk.get("border_style")

        # Remove any preceding blank spacer and use Word-suppressed space_before on SPVC Table Caption
        # so tables starting at top of a new page align flush at y=1.50" (no stray blank drop!)
        # Note: Word does NOT suppress space_before on the first paragraph after a section break (e.g. Landscape->Portrait),
        # so suppress tbl_space_before_pt when immediately following a sectPr carrier paragraph.
        self._pop_trailing_blank_paragraph()
        _body_els = [el for el in self.doc._body._body if el.tag != qn("w:sectPr")]
        _after_sect_break = bool(_body_els and _body_els[-1].xpath("./w:pPr/w:sectPr"))
        tbl_space_before_pt = 16.0 if (not pbb and not is_landscape and not _after_sect_break) else 0.0

        # Compute exact hanging indent for this table's label ('ตารางที่ 1  ' vs 'ตารางที่ 10  ')
        prefix_text = f"{label}  "
        cap_indent_in = _measure_caption_prefix_in(prefix_text, self.font_name, self.body_sz)

        num_chunks = len(chunks)
        for chunk_idx, (row_offset, chunk_rows) in enumerate(chunks):
            is_last_chunk = chunk_idx == (num_chunks - 1)
            if chunk_idx == 0:
                # Primary caption indexed by List of Tables (SPVC Table Caption style)
                p_cap = self.doc.add_paragraph(style="SPVC Table Caption")
                set_paragraph_no_spacing(p_cap)
                if tbl_space_before_pt > 0.0:
                    p_cap.paragraph_format.space_before = Pt(tbl_space_before_pt)
                    sp_cap = _get_or_add(p_cap._p.get_or_add_pPr(), "w:spacing")
                    sp_cap.set(qn("w:before"), str(int(round(tbl_space_before_pt * 20))))
                p_cap.paragraph_format.left_indent = Inches(cap_indent_in)
                p_cap.paragraph_format.first_line_indent = Inches(-cap_indent_in)
                p_cap.paragraph_format.keep_with_next = True
                p_cap.paragraph_format.page_break_before = pbb
                set_paragraph_widow_control(p_cap, True)
                set_paragraph_rpr_default(p_cap, self.font_name, self.body_sz)
                style_run(p_cap.add_run(prefix_text), self.font_name, self.body_sz, bold=True)
                style_run(p_cap.add_run(add_thai_zwsp(title)), self.font_name, self.body_sz, bold=False)
            else:
                # Continuation page caption: ตารางที่ X (ต่อ) (NOT duplicated in LOT!)
                p_cont = self.add_p(
                    f"{label} (ต่อ)",
                    bold=True,
                    align=WD_ALIGN_PARAGRAPH.LEFT,
                    keep_with_next=True,
                    page_break_before=True,
                )
                set_paragraph_rpr_default(p_cont, self.font_name, self.body_sz, bold=True)

            self._build_single_table_grid(
                headers,
                chunk_rows,
                col_widths,
                align_spec,
                header_rows=header_rows,
                row_offset=row_offset,
                summary_indices=summary_indices,
                font_size=font_size,
                cell_padding_v=cell_pad_v,
                border_style_override=border_override,
                is_last_chunk=is_last_chunk,
                is_landscape=is_landscape,
            )

        source = self._resolve_refs(blk.get("source") or "").strip()
        note = self._resolve_refs(blk.get("note") or "").strip()
        note_sz = max(14.0, self.body_sz - 2)
        if source:
            p_src = self.add_p(size_pt=note_sz, align=WD_ALIGN_PARAGRAPH.LEFT)
            style_run(p_src.add_run("ที่มา: "), self.font_name, note_sz, bold=True)
            style_run(p_src.add_run(add_thai_zwsp(_protect_colon_nbsp(source))), self.font_name, note_sz)
        if note:
            p_note = self.add_p(size_pt=note_sz, align=WD_ALIGN_PARAGRAPH.LEFT)
            style_run(p_note.add_run("หมายเหตุ: "), self.font_name, note_sz, bold=True)
            style_run(p_note.add_run(add_thai_zwsp(_protect_colon_nbsp(note))), self.font_name, note_sz)
        if not is_landscape:
            self.add_blank_line(1)

    def _render_figure(self, blk: dict[str, Any], *, is_landscape: bool = False, suppress_pbb: bool = False) -> None:
        raw_path = str(blk.get("path") or "").strip()
        caption = self._resolve_refs(blk.get("caption") or "").strip()
        source = self._resolve_refs(blk.get("source") or "").strip()
        pbb = False if suppress_pbb else bool(blk.get("page_break_before", False))
        max_w = MAX_LANDSCAPE_CONTENT_WIDTH_IN if is_landscape else MAX_CONTENT_WIDTH_IN
        max_h = MAX_LANDSCAPE_FIGURE_HEIGHT_IN if is_landscape else MAX_FIGURE_HEIGHT_IN
        default_w = 9.20 if is_landscape else 5.50
        req_width = float(blk.get("width_in") or default_w)
        target_w = min(max(req_width, 1.0), max_w)

        # Pop any preceding literal blank spacer and use Word-suppressed space_before on p_img
        # so figures landing at page top align flush at y=1.50" (zero stray blank drop!)
        self._pop_trailing_blank_paragraph()
        _body_els = [el for el in self.doc._body._body if el.tag != qn("w:sectPr")]
        _after_sect_break = bool(_body_els and _body_els[-1].xpath("./w:pPr/w:sectPr"))
        fig_space_before_pt = 16.0 if (not pbb and not is_landscape and not _after_sect_break) else 0.0

        img_path = self._resolve_path(raw_path)
        p_img = self.add_p(
            align=WD_ALIGN_PARAGRAPH.CENTER,
            space_before_pt=fig_space_before_pt,
            keep_with_next=True,
            page_break_before=pbb,
        )

        if img_path and img_path.is_file():
            with Image.open(img_path) as im:
                w_px, h_px = im.size
            aspect = h_px / max(w_px, 1)
            est_h = target_w * aspect
            if est_h > max_h:
                target_w = max_h / aspect
            r = p_img.add_run()
            style_run(r, self.font_name, self.body_sz)
            r.add_picture(str(img_path), width=Inches(round(target_w, 3)))
        else:
            print(f"[WARN] Figure image not found: {raw_path}", file=sys.stderr)
            r = p_img.add_run(f"[ไม่พบไฟล์ภาพ: {raw_path}]")
            style_run(r, self.font_name, self.body_sz, bold=True, color_hex="990000")

        # Figure caption centered below image
        fig_label = self._next_figure_label()
        p_cap = self.doc.add_paragraph(style="SPVC Figure Caption")
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_paragraph_no_spacing(p_cap)
        p_cap.paragraph_format.keep_with_next = bool(source)
        set_paragraph_widow_control(p_cap, True)
        set_paragraph_rpr_default(p_cap, self.font_name, self.body_sz)
        style_run(p_cap.add_run(f"{fig_label} "), self.font_name, self.body_sz, bold=True)
        style_run(p_cap.add_run(add_thai_zwsp(caption)), self.font_name, self.body_sz, bold=False)

        # Left-aligned source matching table sources (prevents centered single-word orphan!)
        if source:
            src_sz = max(14.0, self.body_sz - 2)
            p_src = self.add_p(align=WD_ALIGN_PARAGRAPH.LEFT, size_pt=src_sz)
            style_run(p_src.add_run("ที่มา: "), self.font_name, src_sz, bold=True)
            style_run(p_src.add_run(add_thai_zwsp(_protect_colon_nbsp(source))), self.font_name, src_sz)
        if not is_landscape:
            self.add_blank_line(1)

    # ---- Back Matter: Bibliography, Appendices, Author Biography ----

    def build_bibliography(self) -> None:
        bib = self.data.get("bibliography") or {}
        thai_refs = list(bib.get("thai") or [])
        en_refs = list(bib.get("english") or [])
        if not thai_refs and not en_refs:
            return

        if bool(bib.get("auto_sort", False)):
            def _group_and_sort(entries: list[dict[str, Any]], key_fn) -> list[dict[str, Any]]:
                groups: list[list[dict[str, Any]]] = []
                for e in entries:
                    a_raw = _safe_str(e.get("author")).strip()
                    if a_raw.startswith("_") and groups:
                        groups[-1].append(e)
                    else:
                        groups.append([e])
                groups.sort(key=lambda g: key_fn(g[0]))
                return [item for grp in groups for item in grp]

            thai_refs = _group_and_sort(
                thai_refs,
                lambda e: (
                    thai_royal_institute_sort_key(_safe_str(e.get("author")).strip() or _safe_str(e.get("title")).strip()),
                    thai_royal_institute_sort_key(_safe_str(e.get("title")).strip()),
                ),
            )
            en_refs = _group_and_sort(
                en_refs,
                lambda e: (
                    _en_sort_key(_safe_str(e.get("author")).strip() or _safe_str(e.get("title")).strip()),
                    _en_sort_key(_safe_str(e.get("title")).strip()),
                ),
            )

        self.add_next_section(kind="body_cont")
        self.add_opening_heading([("บรรณานุกรม", self.ch_title_sz)], include_in_toc=True, blank_lines_after=2)

        bib_align_mode = _safe_str(self.cfg.get("bibliography_alignment"), "left").strip().lower()

        def _render_entries(entries: list[dict[str, Any]], lang: str):
            prev_norm_author: str | None = None
            if bib_align_mode == "left":
                entry_align = WD_ALIGN_PARAGRAPH.LEFT
            elif bib_align_mode == "justify":
                entry_align = WD_ALIGN_PARAGRAPH.JUSTIFY
            else:
                entry_align = self.body_align(lang)

            for entry in entries:
                author = _safe_str(entry.get("author")).strip()
                title = _safe_str(entry.get("title")).strip()
                rest = _safe_str(entry.get("rest")).strip()

                norm_a = _norm_author_key(author)
                if norm_a and prev_norm_author is not None and norm_a == prev_norm_author:
                    display_author = "_______."
                else:
                    display_author = author
                # Reset prev_norm_author when an entry has empty author so subsequent entries never inherit stale dashes
                prev_norm_author = norm_a if norm_a else None

                p = self.add_p(
                    align=entry_align,
                    left_in=0.5,
                    first_line_in=-0.5,
                )
                if display_author:
                    sep = " " if not display_author.endswith(" ") else ""
                    a_base = _protect_colon_nbsp(display_author)
                    a_txt = add_thai_zwsp(a_base) if lang == "th" else a_base
                    style_run(p.add_run(a_txt + sep), self.font_name, self.body_sz, bold=False)
                if title:
                    sep_t = " " if rest and not title.endswith(" ") else ""
                    t_base = _protect_colon_nbsp(title)
                    t_txt = add_thai_zwsp(t_base) if lang == "th" else t_base
                    style_run(p.add_run(t_txt + sep_t), self.font_name, self.body_sz, bold=True)
                if rest:
                    r_base = _protect_colon_nbsp(add_identifier_zwsp(rest))
                    r_txt = add_thai_zwsp(r_base) if lang == "th" else r_base
                    style_run(p.add_run(r_txt), self.font_name, self.body_sz, bold=False)

        if thai_refs:
            _render_entries(thai_refs, "th")
        if en_refs:
            _render_entries(en_refs, "en")

    def build_appendices(self) -> None:
        appendices = self.data.get("appendices") or []
        for app in appendices:
            label = _safe_str(app.get("label")).strip()
            title = _safe_str(app.get("title")).strip()
            src_file = app.get("_source_file")
            self._current_extra_dir = Path(src_file).parent if src_file else None
            if label.startswith("ภาคผนวก"):
                heading_label = label
                short_label = label[len("ภาคผนวก"):].strip() or "ผนวก"
            else:
                heading_label = f"ภาคผนวก {label}".strip() if label else "ภาคผนวก"
                short_label = label or "ผนวก"
            self.current_chapter_label = short_label
            self.chapter_table_idx = 0
            self.chapter_figure_idx = 0

            self.add_next_section(kind="body_cont")
            parts: list[tuple[str, float]] = [(heading_label, self.ch_title_sz)]
            if title:
                parts.append((title, self.ch_subtitle_sz))
            self.add_opening_heading(parts, include_in_toc=True, blank_lines_after=1)
            self.render_blocks(app.get("blocks") or [])
        self._current_extra_dir = None

    def build_author_biography(self) -> None:
        authors = self.meta.get("authors") or []
        if not authors:
            return
        bio_title = _safe_str(self.data.get("author_biography_title"), "ประวัติผู้จัดทำ").strip() or "ประวัติผู้จัดทำ"
        self.add_next_section(kind="body_cont")

        # Estimate visual lines so 2-author bios fit cleanly on 1 page without 1-row orphan spillover
        author_entries: list[tuple[dict[str, Any], list[tuple[str, str]]]] = []
        est_lines = 0
        for a in authors:
            bio = a.get("bio") or {}
            edu_list = bio.get("education") or []
            edu_str = (
                "\n".join(_safe_str(e) for e in edu_list if _safe_str(e).strip())
                if isinstance(edu_list, list)
                else _safe_str(edu_list)
            )
            rows = [
                ("ชื่อ-สกุล", _safe_str(a.get("name_th"))),
                ("ชื่อ-สกุล (ภาษาอังกฤษ)", _safe_str(a.get("name_en"))),
                ("รหัสนักศึกษา", _safe_str(a.get("student_id"))),
                ("บทบาทในโครงงาน", _safe_str(a.get("role"))),
                ("วัน/เดือน/ปีเกิด", _safe_str(bio.get("birth_date"))),
                ("ที่อยู่", _safe_str(bio.get("address"))),
                ("ประวัติการศึกษา", edu_str),
                ("ช่องทางติดต่อ", _safe_str(bio.get("contact"))),
            ]
            rows = [(k, v) for k, v in rows if v.strip()]
            author_entries.append((a, rows))
            for _, v in rows:
                est_lines += sum(max(1, (len(ln) + 46) // 47) for ln in v.split("\n"))
            if len(authors) > 1:
                est_lines += 2

        compact_multi = len(authors) == 2 and est_lines >= 16
        self.add_opening_heading(
            [(bio_title, self.ch_title_sz)],
            include_in_toc=True,
            blank_lines_after=0 if compact_multi else 1,
        )
        if compact_multi:
            self._add_exact_spacer(8, keep_with_next=True)

        pad_v = 4 if compact_multi else (8 if len(authors) > 1 else 14)
        bio_sz = max(14.5, self.body_sz - 1) if (compact_multi and est_lines >= 20) else self.body_sz

        for idx, (a, rows) in enumerate(author_entries):
            bio = a.get("bio") or {}
            if len(authors) > 1:
                if idx > 0:
                    self._add_exact_spacer(6 if compact_multi else 8, keep_with_next=True)
                self.add_p(f"ผู้จัดทำคนที่ {idx + 1}", size_pt=bio_sz, bold=True, keep_with_next=True)

            # Optional author portrait photo (v2.1 photo_path): render side-by-side 3-col layout
            # ([1.45 in label | 3.12 in value | 1.20 in photo] = 5.77 in) so 2 authors + 2 photos fit on 1 page!
            photo_raw = _safe_str(bio.get("photo_path")).strip()
            photo_path = self._resolve_path(photo_raw) if photo_raw else None
            if photo_raw and not (photo_path and photo_path.is_file()):
                print(f"[WARN] Author photo not found: {photo_raw}", file=sys.stderr)
                photo_path = None

            if photo_path and rows:
                tbl = self.doc.add_table(rows=len(rows), cols=3)
                tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                tbl.autofit = False
                set_table_borders_none(tbl)
                set_table_cell_margins(tbl, top_dxa=pad_v, bottom_dxa=pad_v, left_dxa=25, right_dxa=25)
                last_r = len(rows) - 1
                for r_i, (k, v) in enumerate(rows):
                    set_row_cant_split(tbl.rows[r_i])
                    c0 = tbl.rows[r_i].cells[0]
                    c1 = tbl.rows[r_i].cells[1]
                    p0 = c0.paragraphs[0]
                    set_paragraph_no_spacing(p0)
                    set_paragraph_widow_control(p0, True)
                    p0.paragraph_format.keep_together = True
                    if r_i < last_r:
                        p0.paragraph_format.keep_with_next = True
                    set_paragraph_rpr_default(p0, self.font_name, bio_sz, bold=True)
                    style_run(p0.add_run(_safe_str(k)), self.font_name, bio_sz, bold=True)

                    p1 = c1.paragraphs[0]
                    set_paragraph_no_spacing(p1)
                    set_paragraph_widow_control(p1, True)
                    p1.paragraph_format.keep_together = True
                    if r_i < last_r:
                        p1.paragraph_format.keep_with_next = True
                    set_paragraph_rpr_default(p1, self.font_name, bio_sz)
                    val_resolved = self._resolve_refs(_safe_str(v))
                    for li, line in enumerate(val_resolved.split("\n")):
                        if li > 0:
                            p1.add_run().add_break()
                        style_run(p1.add_run(add_thai_zwsp(line)), self.font_name, bio_sz)

                photo_cell = tbl.cell(0, 2)
                if len(rows) > 1:
                    photo_cell = photo_cell.merge(tbl.cell(last_r, 2))
                    for extra_p in list(photo_cell.paragraphs[1:]):
                        extra_p._element.getparent().remove(extra_p._element)
                photo_cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
                with Image.open(photo_path) as im:
                    pw, ph = im.size
                target_w = 1.05
                aspect = ph / max(pw, 1)
                if target_w * aspect > 1.45:
                    target_w = 1.45 / aspect
                p_ph = photo_cell.paragraphs[0]
                p_ph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                set_paragraph_no_spacing(p_ph)
                set_paragraph_widow_control(p_ph, True)
                p_ph.paragraph_format.keep_together = True
                set_paragraph_rpr_default(p_ph, self.font_name, bio_sz)
                r_ph = p_ph.add_run()
                style_run(r_ph, self.font_name, bio_sz)
                r_ph.add_picture(str(photo_path), width=Inches(round(target_w, 3)))
                set_table_fixed_widths(tbl, [1.45, 3.12, 1.20])
            else:
                self._add_kv_borderless_table(
                    rows,
                    col_widths=[1.75, 4.02],
                    top_dxa=pad_v,
                    bottom_dxa=pad_v,
                    keep_block_together=True,
                    size_pt=bio_sz,
                )

    # ---- Orchestration ----

    def build(self) -> Document:
        self._build_ref_map()

        if self.chapter_filter:
            all_chapters = self.data.get("chapters") or []
            selected = select_chapters(all_chapters, self.chapter_filter)
            if not selected:
                raise ValueError(f"No matching chapter found for --chapter {self.chapter_filter!r}.")
            # Pre-offset global table/figure counters for continuous numbering so preview matches full book
            first_sel_id = id(selected[0])
            for ch in all_chapters:
                if id(ch) == first_sel_id:
                    break
                for sec in ch.get("sections") or []:
                    for blk in sec.get("blocks") or []:
                        if not isinstance(blk, dict):
                            continue
                        bt = _safe_str(blk.get("type")).strip().lower()
                        if bt == "table":
                            self.global_table_idx += 1
                        elif bt == "figure":
                            self.global_figure_idx += 1
            self.build_chapters(chapters_override=selected, reuse_first_section=True)
            return self.doc

        mode = _safe_str(self.cfg.get("document_mode"), "report").strip().lower()

        if mode == "proposal":
            self.build_cover(is_inside=False)
            self.build_chapters()
            self.build_bibliography()
            self.build_appendices()
            return self.doc

        if mode == "manual":
            self.build_cover(is_inside=False)
            self.build_toc()
            self.build_list_of_tables()
            self.build_list_of_figures()
            self.build_chapters()
            self.build_appendices()
            return self.doc

        # Default "report": full SPVC / OVEC 5-chapter graduation report
        self.build_cover(is_inside=False)
        self.build_cover(is_inside=True)
        self.build_approval_page()
        self.build_abstract_th()
        self.build_abstract_en()
        self.build_acknowledgement()
        self.build_toc()
        self.build_list_of_tables()
        self.build_list_of_figures()
        self.build_chapters()
        self.build_bibliography()
        self.build_appendices()
        self.build_author_biography()
        return self.doc


# ---------------------------------------------------------------------------
# Modular Project Scaffold Generator (--init-scaffold)
# ---------------------------------------------------------------------------

def init_scaffold(out_dir: Path, *, level: str = "pws", mode: str = "report") -> Path:
    """
    Create a clean, lint-passing (0 errors, 0 warnings), build-passing modular SPVC
    project directory (`project_context.md` + `meta.yaml` + `chapters/*.md` + `figures/`) for:
      - level: 'pws' (ปวส.) | 'pwch' / 'pwc' (ปวช.)
      - mode:  'report' | 'proposal' | 'manual'
    """
    lvl = level.strip().lower()
    if lvl == "pwc":
        lvl = "pwch"
    md = mode.strip().lower()
    if lvl not in ("pws", "pwch"):
        raise ValueError(f"Unsupported --level {level!r}; expected 'pws', 'pwch', or 'pwc'.")
    if md not in ("report", "proposal", "manual"):
        raise ValueError(f"Unsupported --mode {mode!r}; expected 'report', 'proposal', or 'manual'.")

    out_dir.mkdir(parents=True, exist_ok=True)
    ch_dir = out_dir / "chapters"
    ch_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "figures").mkdir(parents=True, exist_ok=True)

    level_th = "ประกาศนียบัตรวิชาชีพชั้นสูง (ปวส.)" if lvl == "pws" else "ประกาศนียบัตรวิชาชีพ (ปวช.)"
    course_th = "[กรอกข้อมูลจริง: 3xxxx-8501 โครงงาน]" if lvl == "pws" else "[กรอกข้อมูลจริง: 2xxxx-8501 โครงงาน]"
    doc_type_map = {
        "report": "รายงานโครงงานพัฒนาสมรรถนะวิชาชีพ",
        "proposal": "แบบเสนอโครงงานพัฒนาสมรรถนะวิชาชีพ",
        "manual": "คู่มือการใช้งานระบบ",
    }

    include_full_fm = (md == "report")
    include_toc = (md in ("report", "manual"))

    # Keep scaffold meta.yaml concise & token-efficient: omit unused front-matter/bibliography blocks per mode
    # while ensuring 1:1 citation-to-bibliography parity across all 6 (level x mode) variants!
    fm_block = ""
    if include_full_fm:
        fm_block = """
abstract_th:
  paragraphs:
    - "[กรอกข้อมูลจริง: สรุปวัตถุประสงค์ วิธีดำเนินการ และผลการดำเนินงานภายใน 1 หน้า]"
  keywords: ["โครงงานพัฒนาสมรรถนะวิชาชีพ", "[กรอกข้อมูลจริง: คำสำคัญ]"]

abstract_en:
  paragraphs:
    - "[Fill: Concise English abstract summarizing objectives, methodology, and results within 1 page.]"
  keywords: ["Vocational Project", "[Fill: Keyword]"]

acknowledgement:
  paragraphs:
    - "โครงงานพัฒนาสมรรถนะวิชาชีพฉบับนี้สำเร็จลุล่วงได้ด้วยความกรุณาจากครูที่ปรึกษาและผู้เกี่ยวข้องทุกท่าน"
  sign_off: "ผู้จัดทำ"
"""

    bib_block = ""
    if md == "report" and lvl == "pws":
        bib_block = """
bibliography:
  auto_sort: true
  thai:
    - {author: "คณะกรรมการการอาชีวศึกษา, สำนักงาน.", title: "คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ.", rest: "[ออนไลน์]. สืบค้นเมื่อ [กรอกข้อมูลจริง: วันที่สืบค้น], จาก https://www.vec.go.th"}
    - {author: "บุญชม ศรีสะอาด.", title: "การวิจัยเบื้องต้น.", rest: "พิมพ์ครั้งที่ 10. กรุงเทพฯ : สุวีริยาสาส์น, 2560."}
  english:
    - {author: "Sommerville, Ian.", title: "Software Engineering.", rest: "10th ed. Boston : Pearson, 2016."}
"""
    elif md == "report" and lvl == "pwch":
        bib_block = """
bibliography:
  auto_sort: true
  thai:
    - {author: "คณะกรรมการการอาชีวศึกษา, สำนักงาน.", title: "คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ.", rest: "[ออนไลน์]. สืบค้นเมื่อ [กรอกข้อมูลจริง: วันที่สืบค้น], จาก https://www.vec.go.th"}
  english:
    - {author: "Sommerville, Ian.", title: "Software Engineering.", rest: "10th ed. Boston : Pearson, 2016."}
"""
    elif md == "proposal":
        bib_block = """
bibliography:
  auto_sort: true
  thai:
    - {author: "คณะกรรมการการอาชีวศึกษา, สำนักงาน.", title: "คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ.", rest: "[ออนไลน์]. สืบค้นเมื่อ [กรอกข้อมูลจริง: วันที่สืบค้น], จาก https://www.vec.go.th"}
"""

    approval_block = ""
    if include_full_fm:
        approval_block = """  approval:
    committee:
      - {role: "ประธานกรรมการ", name: "[กรอกข้อมูลจริง: ประธานกรรมการ]"}
      - {role: "กรรมการ", name: "[กรอกข้อมูลจริง: กรรมการ]"}
      - {role: "กรรมการและเลขานุการ", name: "[กรอกข้อมูลจริง: กรรมการและเลขานุการ]"}
    department_head: {role: "หัวหน้าแผนกวิชา", name: "[กรอกข้อมูลจริง: หัวหน้าแผนกวิชา]"}
    director: {role: "ผู้อำนวยการสถานศึกษา", name: "[กรอกข้อมูลจริง: ผู้อำนวยการ]"}
    approval_date_th: "[กรอกข้อมูลจริง: วันที่ ... เดือน ... พ.ศ. 2569]"
"""

    meta_yaml = f"""# SPVC Modular Project Config ({lvl.upper()} / {md}) — v2.4 Progressive Disclosure & Zero-Vision
# Ref: SPVC_Document/spvc-project-doc/references/front_matter.md & references/back_matter.md
settings:
  document_mode: "{md}"
  font_name: "TH Sarabun New"
  front_matter_page_numbers: "thaiLetters"
  table_prefix: "ตารางที่"
  table_border_style: "full_grid"
  bibliography_alignment: "left"
  heading_style: "numbered"
  include_approval_page: {str(include_full_fm).lower()}
  include_english_abstract: {str(include_full_fm).lower()}
  include_acknowledgement: {str(include_full_fm).lower()}
  include_toc: {str(include_toc).lower()}
  include_list_of_tables: {str(include_toc).lower()}
  include_list_of_figures: {str(include_toc).lower()}
  allow_landscape: false

metadata:
  college_name_th: "[กรอกข้อมูลจริง: ชื่อวิทยาลัย]"
  college_name_en: "[Fill: Official English College Name]"
  office_th: "สำนักงานคณะกรรมการการอาชีวศึกษา กระทรวงศึกษาธิการ"
  logo_path: ""
  document_type_th: "{doc_type_map[md]}"
  project_title_th: "[กรอกข้อมูลจริง: ชื่อโครงงานภาษาไทย]"
  project_title_en: "[Fill: Project Title in English]"
  level_th: "{level_th}"
  department_th: "[กรอกข้อมูลจริง: สาขาวิชา]"
  course_code_th: "{course_th}"
  semester_th: "[กรอกข้อมูลจริง: ภาคเรียนที่ 2]"
  academic_year_th: "[กรอกข้อมูลจริง: 2569]"
  academic_year_en: "[Fill: 2026]"
  authors:
    - name_th: "[กรอกข้อมูลจริง: ชื่อ-สกุล ผู้จัดทำ]"
      name_en: "[Fill: Author Full Name]"
      student_id: "[กรอกข้อมูลจริง: รหัสนักศึกษา]"
      role: "ผู้จัดทำ"
      bio:
        photo_path: ""
        birth_date: "[กรอกข้อมูลจริง: วัน เดือน ปีเกิด]"
        address: "[กรอกข้อมูลจริง: ที่อยู่ปัจจุบัน]"
        education: ["[กรอกข้อมูลจริง: ประวัติการศึกษา]"]
        contact: "[กรอกข้อมูลจริง: อีเมล / เบอร์โทรศัพท์]"
  advisors:
    - {{role: "ครูที่ปรึกษาโครงงาน", name: "[กรอกข้อมูลจริง: ชื่อครูที่ปรึกษา]"}}
{approval_block}{fm_block}
chapters_dir: "chapters"
{bib_block}
appendices:
  - label: "ภาคผนวก ก"
    title: "เอกสารประกอบเพิ่มเติม"
    blocks:
      - {{type: "paragraph", text: "[กรอกข้อมูลจริง: แนบเอกสารประกอบ เช่น พจนานุกรมข้อมูล แบบสอบถาม 16-20 ข้อ (ใช้เครื่องหมายถูก (/)) หรือผลการทดสอบ]"}}

author_biography_title: "ประวัติผู้จัดทำ"
"""
    (out_dir / "meta.yaml").write_text(meta_yaml, encoding="utf-8")

    # Cross-chapter bridge: project_context.md (single source of truth synced with meta.yaml)
    project_context_md = f"""---
# SPVC / OVEC Project Context — Single Source of Truth (Cross-Chapter Bridge)
# MANDATORY: Read this file + ONLY the single references/<target>.md for the active chapter.
# ZERO-VISION: NEVER call read_file on .pdf/.png/.jpg; use validate_spvc_docx.py --pdf & inspect_source_data.py.
project_title_th: "[กรอกข้อมูลจริง: ชื่อโครงงานภาษาไทย]"
project_title_en: "[Fill: Project Title in English]"
level: "{lvl}"
level_th: "{level_th}"
document_mode: "{md}"
department_th: "[กรอกข้อมูลจริง: สาขาวิชา]"
course_code_th: "{course_th}"
semester_th: "[กรอกข้อมูลจริง: ภาคเรียนที่ 2]"
academic_year_th: "[กรอกข้อมูลจริง: 2569]"

switches:
  font_name: "TH Sarabun New"
  front_matter_page_numbers: "thaiLetters"
  include_approval_page: {str(include_full_fm).lower()}
  include_english_abstract: {str(include_full_fm).lower()}
  include_acknowledgement: {str(include_full_fm).lower()}
  table_prefix: "ตารางที่"
  table_border_style: "full_grid"
  heading_style: "numbered"
  allow_landscape: false

authors:
  - name_th: "[กรอกข้อมูลจริง: ชื่อ-สกุล ผู้จัดทำ]"
    student_id: "[กรอกข้อมูลจริง: รหัสนักศึกษา]"
    role: "ผู้จัดทำ"
sign_off: "ผู้จัดทำ"
advisors:
  - "[กรอกข้อมูลจริง: ชื่อครูที่ปรึกษา]"

objectives:
  - "[กรอกข้อมูลจริง: 1. เพื่อออกแบบและพัฒนาระบบ...]"
  - "[กรอกข้อมูลจริง: 2. เพื่อทดสอบประสิทธิภาพและประเมินความพึงพอใจของผู้ใช้งาน]"

sample_group: "[กรอกข้อมูลจริง: อธิบายกลุ่มตัวอย่างและวิธีคัดเลือก]"
sample_size_n: "[กรอกข้อมูลจริง: N]"
ioc_experts: 3
likert_scale_author: "บุญชม ศรีสะอาด (2560)"
---

# Project Context — Cross-Chapter Consistency Anchor

## 1. ขอบเขตโครงงาน (Scope)
- **ขอบเขตด้านฟังก์ชันและระบบ:** [กรอกข้อมูลจริง: สรุปโมดูลหลักที่พัฒนาจริงในโค้ด]
- **ขอบเขตด้านประชากรและกลุ่มตัวอย่าง:** [กรอกข้อมูลจริง: ประชากรและกลุ่มตัวอย่าง N]
- **ขอบเขตด้านระยะเวลา (18 สัปดาห์):** [กรอกข้อมูลจริง: ภาคเรียนและเดือนที่ดำเนินการ]

## 2. เทคโนโลยีและโครงสร้างโค้ดจริง (Code-vs-Doc Truth Audit)
- **ภาษา / เฟรมเวิร์ก:** [กรอกข้อมูลจริง: ระบุเทคโนโลยีจริงจาก codebase]
- **ฐานข้อมูลและตารางหลัก (DB Tables):** [กรอกข้อมูลจริง: ชื่อตารางจริง, SQL FK vs Logical Ref]
- **บทบาทผู้ใช้ (RBAC Roles) / ผลทดสอบ (`pytest`):** [กรอกข้อมูลจริง: RBAC และผล pytest ผ่าน 100%]

## 3. นิยามศัพท์เฉพาะ (Key Terms)
- **[กรอกข้อมูลจริง: คำศัพท์เฉพาะ]:** [กรอกข้อมูลจริง: คำจำกัดความที่ใช้ตรงกันทุกบท]

## 4. ทะเบียนการอ้างอิงและตาราง/ภาพ (Citation & `{{ref:id}}` Registry)
- **Citations:** `(สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 : 57)`, `(บุญชม ศรีสะอาด. 2560 : 121)`, `(Sommerville. 2016 : 30)`
- **Tables/Equations:** `tbl_gantt_pws`, `tbl_budget`, `tbl_likert`, `eq_pct`, `eq_ioc`, `eq_mean`, `eq_sd`
"""
    (out_dir / "project_context.md").write_text(project_context_md, encoding="utf-8")

    if md == "proposal":
        ch1 = """<!-- Ref: SPVC_Document/spvc-project-doc/references/ch6_manual.md -->
# บทที่ 1 แบบเสนอโครงงานพัฒนาสมรรถนะวิชาชีพ

## 1.1 ชื่อโครงงาน
- **ภาษาไทย:** [กรอกข้อมูลจริง: ชื่อโครงงานภาษาไทย]
- **ภาษาอังกฤษ:** [Fill: Project Title in English]

## 1.2 รายชื่อสมาชิกกลุ่มผู้จัดทำโครงงาน
- [กรอกข้อมูลจริง: ชื่อ-สกุล รหัสนักศึกษา และบทบาท (ผู้จัดทำ / หัวหน้ากลุ่ม / สมาชิก)]

## 1.3 ครูประจำวิชาและครูที่ปรึกษาโครงงาน
- [กรอกข้อมูลจริง: ชื่อครูที่ปรึกษาโครงงาน และครูประจำวิชาโครงงาน]

## 1.4 ที่มาของแนวคิด
[กรอกข้อมูลจริง: อธิบายสภาพปัญหา สาเหตุ และความจำเป็นในการจัดทำโครงงาน] (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 : 76)

## 1.5 วัตถุประสงค์ของโครงงาน
1. [กรอกข้อมูลจริง: เพื่อออกแบบและพัฒนาชิ้นงานหรือระบบ...]
2. [กรอกข้อมูลจริง: เพื่อทดสอบประสิทธิภาพและประเมินความพึงพอใจของผู้ใช้งาน]

## 1.6 เป้าหมายของโครงงาน
### 1.6.1 เป้าหมายเชิงปริมาณ
- [กรอกข้อมูลจริง: ระบุจำนวนชิ้นงาน/ระบบ จำนวนกลุ่มเป้าหมาย และเกณฑ์ตัวเลขที่วัดได้]

### 1.6.2 เป้าหมายเชิงคุณภาพ
- [กรอกข้อมูลจริง: ระบุคุณภาพของระบบ ผลทดสอบ และระดับความพึงพอใจเป้าหมาย]

## 1.7 ขอบเขตของโครงงาน
- **ขอบเขตด้านเนื้อหาและฟังก์ชัน:** [กรอกข้อมูลจริง: ระบุความสามารถหลัก]
- **ขอบเขตด้านกลุ่มเป้าหมายและระยะเวลา:** [กรอกข้อมูลจริง: ระบุกลุ่มผู้ใช้และระยะเวลา 18 สัปดาห์]

## 1.8 แผนการดำเนินงาน (18 สัปดาห์)
แผนการดำเนินงานตลอดภาคเรียนแสดงใน {{ref:tbl_gantt}}

<!-- table: id=tbl_gantt title="แผนการดำเนินงานโครงงาน (18 สัปดาห์)" col_widths="40%,20%,40%" summary_rows=-1 -->
| ขั้นตอนการดำเนินงาน | สัปดาห์ที่ | ผลลัพธ์หลัก |
| :--- | :---: | :--- |
| 1. ศึกษาปัญหาและจัดทำแบบเสนอโครงงาน | 1-4 | แบบเสนอโครงงานฯ |
| 2. ออกแบบและพัฒนาชิ้นงาน/ระบบ | 5-12 | ระบบต้นแบบและเอกสาร |
| 3. ทดสอบ ประเมินผล และจัดทำเล่มรายงาน | 13-16 | รายงานฉบับสมบูรณ์ |
| 4. นำเสนอและสอบโครงงาน | 17-18 | ผลการประเมินโครงงาน |
| รวมระยะเวลาดำเนินงาน | 18 สัปดาห์ | ส่งมอบครบตามเกณฑ์ สอศ. |

## 1.9 งบประมาณค่าใช้จ่าย
<!-- table: id=tbl_budget title="ประมาณการงบประมาณค่าใช้จ่ายในการดำเนินโครงงาน" col_widths="12%,48%,20%,20%" summary_rows=-1 -->
| ลำดับ | รายการ | จำนวน/หน่วย | จำนวนเงิน (บาท) |
| :---: | :--- | :---: | :---: |
| 1 | ค่าจัดพิมพ์และเข้าเล่มรายงาน | [กรอกข้อมูลจริง: 3 เล่ม] | [กรอกข้อมูลจริง: 0.00] |
| 2 | ค่าวัสดุสำนักงานและอุปกรณ์ประกอบ | [กรอกข้อมูลจริง: 1 ชุด] | [กรอกข้อมูลจริง: 0.00] |
| รวม | รวมงบประมาณทั้งหมด | — | [กรอกข้อมูลจริง: 0.00] |

## 1.10 ประโยชน์ที่คาดว่าจะได้รับ
1. [กรอกข้อมูลจริง: ประโยชน์ต่อผู้ใช้งาน/หน่วยงาน]
2. [กรอกข้อมูลจริง: ประโยชน์ต่อการพัฒนาสมรรถนะวิชาชีพ]
"""
        (ch_dir / "ch01.md").write_text(ch1, encoding="utf-8")

    elif md == "manual":
        ch6_manual = """---
number: 1
title: "คู่มือการใช้งานระบบ"
---
<!-- Ref: SPVC_Document/spvc-project-doc/references/ch6_manual.md -->
# บทที่ 1 คู่มือการใช้งานระบบ

## 1.1 ภาพรวมและคุณสมบัติหลักของระบบ
[กรอกข้อมูลจริง: อธิบายวัตถุประสงค์ จุดเด่น และกลุ่มผู้ใช้งานของระบบให้ชัดเจนตามเกณฑ์ สอศ. ข้อ 3.3 (15 คะแนน)]

## 1.2 ความต้องการขั้นต่ำของระบบ
ข้อกำหนดขั้นต่ำด้านฮาร์ดแวร์และซอฟต์แวร์แสดงใน {{ref:tbl_req}}

<!-- table: id=tbl_req title="ความต้องการขั้นต่ำของระบบ" col_widths="30%,70%" -->
| รายการ | ข้อกำหนดขั้นต่ำ |
| :--- | :--- |
| ระบบปฏิบัติการ | [กรอกข้อมูลจริง: เช่น Windows 10/11 64-bit] |
| หน่วยประมวลผลและหน่วยความจำ | [กรอกข้อมูลจริง: CPU 2 Core / RAM 4 GB ขึ้นไป] |
| พื้นที่จัดเก็บข้อมูล | [กรอกข้อมูลจริง: พื้นที่ว่างอย่างน้อย 500 MB] |

## 1.3 การติดตั้งและการเข้าสู่ระบบ
1. เตรียมสภาพแวดล้อมให้ครบตาม {{ref:tbl_req}}
2. ติดตั้งแพ็กเกจและเริ่มต้นใช้งานระบบด้วยคำสั่งต่อไปนี้

<!-- code: caption="คำสั่งติดตั้งและเริ่มต้นใช้งานระบบ" -->
```bash
# [กรอกข้อมูลจริง: คำสั่งติดตั้งและรันระบบ]
python main.py
```

### 1.3.1 สิทธิ์ผู้ใช้งานระบบ (RBAC Roles)
- **[กรอกข้อมูลจริง: ผู้ดูแลระบบ (Admin)]:** [กรอกข้อมูลจริง: สิทธิ์การจัดการผู้ใช้และตั้งค่าระบบ]
- **[กรอกข้อมูลจริง: ผู้ใช้งานทั่วไป (Staff)]:** [กรอกข้อมูลจริง: สิทธิ์การบันทึกข้อมูลและออกรายงาน]

## 1.4 ขั้นตอนการใช้งานฟังก์ชันหลัก
[กรอกข้อมูลจริง: อธิบายขั้นตอนการใช้งานทีละโมดูลพร้อมแนบภาพหน้าจอจริงจากโฟลเดอร์ figures/]

## 1.5 การสำรองข้อมูลและการแก้ไขปัญหาเบื้องต้น
แนวทางการตรวจสอบและแก้ไขปัญหาที่พบบ่อยแสดงใน {{ref:tbl_trouble}}

<!-- table: id=tbl_trouble title="ตารางการแก้ไขปัญหาเบื้องต้น" col_widths="35%,30%,35%" -->
| อาการที่พบ | สาเหตุที่เป็นไปได้ | วิธีแก้ไข |
| :--- | :--- | :--- |
| [กรอกข้อมูลจริง: อาการที่พบ] | [กรอกข้อมูลจริง: สาเหตุ] | [กรอกข้อมูลจริง: ขั้นตอนการแก้ไข] |
"""
        (ch_dir / "ch06_manual.md").write_text(ch6_manual, encoding="utf-8")

    elif lvl == "pwch":
        # OVEC p. 78 concise 5-chapter vocational certificate (ปวช.) structure
        files = {
            "ch01.md": """<!-- Ref: SPVC_Document/spvc-project-doc/references/ch1_intro.md -->
# บทที่ 1 บทนำ

## 1.1 ความเป็นมาและความสำคัญของโครงงาน
[กรอกข้อมูลจริง: อธิบายสภาพปัญหาและเหตุผลในการทำโครงงานระดับ ปวช.] (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 : 78)

## 1.2 วัตถุประสงค์ของโครงงาน
1. [กรอกข้อมูลจริง: เพื่อสร้าง/พัฒนาชิ้นงานหรือระบบ]
2. [กรอกข้อมูลจริง: เพื่อทดสอบและประเมินความพึงพอใจ]

## 1.3 ขอบเขตของโครงงาน
- [กรอกข้อมูลจริง: ขอบเขตด้านการทำงานและกลุ่มเป้าหมาย]

## 1.4 นิยามศัพท์เฉพาะ
- **[กรอกข้อมูลจริง: คำศัพท์เฉพาะ]:** หมายถึง [กรอกข้อมูลจริง: ความหมายที่ใช้ในโครงงานนี้]

## 1.5 ประโยชน์ที่คาดว่าจะได้รับ
1. [กรอกข้อมูลจริง: ประโยชน์ที่ผู้ใช้งานได้รับ]
""",
            "ch02.md": """<!-- Ref: SPVC_Document/spvc-project-doc/references/ch2_literature.md -->
# บทที่ 2 แนวคิด ทฤษฎี และหลักการที่เกี่ยวข้อง

## 2.1 แนวคิดและหลักการที่ใช้ในการจัดทำโครงงาน
[กรอกข้อมูลจริง: สรุปทฤษฎี เครื่องมือ และวัสดุอุปกรณ์ที่ใช้] (Sommerville. 2016 : 30)
""",
            "ch03.md": """<!-- Ref: SPVC_Document/spvc-project-doc/references/ch3_methodology.md -->
# บทที่ 3 วิธีดำเนินการโครงงาน

## 3.1 แผนการดำเนินงานและวัสดุอุปกรณ์
แผนการดำเนินงานแสดงใน {{ref:tbl_plan_pwch}}

<!-- table: id=tbl_plan_pwch title="แผนการดำเนินงานโครงงาน (18 สัปดาห์)" col_widths="45%,20%,35%" summary_rows=-1 -->
| ขั้นตอน | สัปดาห์ที่ | ผลลัพธ์ |
| :--- | :---: | :--- |
| ขั้นเตรียมการและออกแบบ | 1-6 | แบบร่างและแบบเสนอ |
| ขั้นสร้างและทดสอบชิ้นงาน | 7-14 | ชิ้นงานต้นแบบและผลทดสอบ |
| ขั้นสรุปรายงานและนำเสนอ | 15-18 | เล่มรายงานและคู่มือ |
| รวมระยะเวลา | 18 สัปดาห์ | ครบตามหลักสูตร ปวช. |

## 3.2 สถิติที่ใช้ในการวิเคราะห์ข้อมูล
<!-- equation: id=eq_mean number=(3.1) -->
$$\\bar{x} = \\frac{\\sum x}{n}$$
""",
            "ch04.md": """<!-- Ref: SPVC_Document/spvc-project-doc/references/ch4_results.md -->
# บทที่ 4 ผลการดำเนินงาน

## 4.1 ผลการทดสอบชิ้นงานและประเมินความพึงพอใจ
[กรอกข้อมูลจริง: แสดงผลการทดสอบจริงและผลประเมินความพึงพอใจตาม {{ref:tbl_plan_pwch}}]
""",
            "ch05.md": """---
title_lines:
  - "สรุปผล อภิปรายผล"
  - "และข้อเสนอแนะ"
---
<!-- Ref: SPVC_Document/spvc-project-doc/references/ch5_conclusion.md -->
# บทที่ 5 สรุปผล อภิปรายผล และข้อเสนอแนะ

## 5.1 สรุปผลการดำเนินงาน
[กรอกข้อมูลจริง: สรุปผลเทียบกับวัตถุประสงค์]

## 5.2 อภิปรายผลและข้อเสนอแนะ
[กรอกข้อมูลจริง: อภิปรายผลและแนวทางพัฒนาต่อ]
""",
        }
        for fname, content in files.items():
            (ch_dir / fname).write_text(content, encoding="utf-8")

    else:
        # Full ปวส. (pws) 5-chapter research report aligned with SPVC_Doucment.txt (1.1-5.3)
        files = {
            "ch01.md": """<!-- Ref: SPVC_Document/spvc-project-doc/references/ch1_intro.md -->
# บทที่ 1 บทนำ

## 1.1 ความเป็นมาและความสำคัญของปัญหา
[กรอกข้อมูลจริง: อธิบายสภาพปัญหา สาเหตุ และความสำคัญของโครงงาน] (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 : 57)

## 1.2 วัตถุประสงค์ของการวิจัย
<!-- in_toc=false -->
### โครงงานวิจัยฉบับนี้มีวัตถุประสงค์เพื่อ
1. [กรอกข้อมูลจริง: เพื่อออกแบบและพัฒนาระบบ...]
2. [กรอกข้อมูลจริง: เพื่อทดสอบประสิทธิภาพและประเมินความพึงพอใจของผู้ใช้งาน]

## 1.3 สมมติฐานการวิจัย
[กรอกข้อมูลจริง: ระบุสมมติฐานที่ทดสอบได้ หรือลบหัวข้อ 1.3 ออกและเรียงเลขใหม่หากโครงงานไม่ใช้สมมติฐาน]

## 1.4 ขอบเขตของการวิจัย
### 1.4.1 ขอบเขตด้านเนื้อหาและฟังก์ชันของระบบ
- [กรอกข้อมูลจริง: ระบุฟังก์ชันหลักและบทบาทผู้ใช้ที่ตรวจสอบจากโค้ดจริง]

### 1.4.2 ขอบเขตด้านประชากร กลุ่มตัวอย่าง และระยะเวลา
- [กรอกข้อมูลจริง: ระบุกลุ่มตัวอย่าง N และภาคเรียนที่ดำเนินการให้ตรงกับ project_context.md]

## 1.5 นิยามศัพท์เฉพาะ
- **[กรอกข้อมูลจริง: คำศัพท์เฉพาะ]:** หมายถึง [กรอกข้อมูลจริง: ความหมายที่ใช้ในโครงงานนี้]

## 1.6 ประโยชน์ที่คาดว่าจะได้รับ
1. [กรอกข้อมูลจริง: ประโยชน์ข้อที่ 1]
2. [กรอกข้อมูลจริง: ประโยชน์ข้อที่ 2]
""",
            "ch02.md": """<!-- Ref: SPVC_Document/spvc-project-doc/references/ch2_literature.md -->
# บทที่ 2 เอกสารและงานวิจัยที่เกี่ยวข้อง

## 2.1 แนวคิดและทฤษฎีที่เกี่ยวข้อง
[กรอกข้อมูลจริง: อธิบายทฤษฎีหลักและกรอบวิศวกรรมซอฟต์แวร์] ซอมเมอร์วิลล์ (Sommerville. 2016 : 30)

## 2.2 เทคโนโลยีและเครื่องมือที่ใช้ในการวิจัย
<!-- code: caption="ตัวอย่างโครงสร้างตารางฐานข้อมูล" -->
```sql
CREATE TABLE records (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL
);
```

## 2.3 งานวิจัยที่เกี่ยวข้อง
[กรอกข้อมูลจริง: สังเคราะห์งานวิจัยที่เกี่ยวข้องอย่างน้อย 3 เรื่องพร้อมอ้างอิงแบบ สอศ.]

## 2.4 กรอบแนวคิดในการวิจัย
[กรอกข้อมูลจริง: แสดงกรอบแนวคิด Input-Process-Output หรือตัวแปรต้น-ตัวแปรตาม]
""",
            "ch03.md": """<!-- Ref: SPVC_Document/spvc-project-doc/references/ch3_methodology.md -->
# บทที่ 3 วิธีดำเนินการวิจัย

## 3.1 ประชากรและกลุ่มตัวอย่าง
[กรอกข้อมูลจริง: ระบุประชากร ขนาดกลุ่มตัวอย่าง N และวิธีการคัดเลือกให้ตรงกับ project_context.md]

## 3.2 เครื่องมือที่ใช้ในการวิจัย
1. [กรอกข้อมูลจริง: เครื่องมือด้านฮาร์ดแวร์และซอฟต์แวร์ที่ใช้พัฒนา]
2. [กรอกข้อมูลจริง: แบบประเมินความพึงพอใจมาตราส่วนประมาณค่า 5 ระดับ จำนวน 16-20 ข้อ (4 ด้าน)]

## 3.3 การสร้างและตรวจสอบคุณภาพเครื่องมือ
[กรอกข้อมูลจริง: ขั้นตอนการสร้างเครื่องมือและการตรวจสอบค่าดัชนีความสอดคล้อง (IOC) โดยผู้เชี่ยวชาญ 3 ท่าน]

## 3.4 วิธีการดำเนินการวิจัย
แผนการดำเนินงาน 18 สัปดาห์แสดงใน {{ref:tbl_gantt_pws}} (สำหรับตาราง Gantt 20 คอลัมน์ลูกศรสีดำแบบ สอศ. ใช้บล็อก spvc-yaml ตาม references/ch3_methodology.md) และงบประมาณใน {{ref:tbl_budget}}

<!-- table: id=tbl_gantt_pws title="แผนการดำเนินงานโครงงาน 18 สัปดาห์" col_widths="40%,20%,40%" summary_rows=-1 -->
| ขั้นตอนการดำเนินงาน | สัปดาห์ที่ | ผลลัพธ์หลัก |
| :--- | :---: | :--- |
| ขั้นเตรียมการและเสนอโครงงาน | 1-4 | แบบเสนอโครงงานฯ |
| ขั้นออกแบบและพัฒนา | 5-12 | ระบบต้นแบบและฐานข้อมูล |
| ขั้นทดสอบและเก็บข้อมูล | 13-16 | ผลทดสอบและผลแบบสอบถาม |
| ขั้นนำเสนอและจัดทำเล่ม | 17-18 | รายงาน 5 บทและคู่มือการใช้งาน |
| รวมระยะเวลาดำเนินงาน | 18 สัปดาห์ | ส่งมอบครบตามเกณฑ์ สอศ. |

<!-- table: id=tbl_budget title="ประมาณการงบประมาณในการดำเนินโครงงาน" col_widths="12%,48%,20%,20%" summary_rows=-1 -->
| ลำดับ | รายการ | จำนวน/หน่วย | จำนวนเงิน (บาท) |
| :---: | :--- | :---: | :---: |
| 1 | ค่าจัดพิมพ์และเข้าเล่มรายงาน | [กรอกข้อมูลจริง: 3 เล่ม] | [กรอกข้อมูลจริง: 0.00] |
| รวม | รวมงบประมาณทั้งหมด | — | [กรอกข้อมูลจริง: 0.00] |

## 3.5 การเก็บรวบรวมข้อมูล
1. [กรอกข้อมูลจริง: ติดตั้งและสาธิตการใช้งานระบบแก่กลุ่มตัวอย่าง]
2. [กรอกข้อมูลจริง: เก็บแบบประเมินความพึงพอใจและตรวจสอบความสมบูรณ์เพื่อนำไปวิเคราะห์]

## 3.6 การวิเคราะห์ข้อมูลและสถิติที่ใช้
การวิเคราะห์ข้อมูลใช้สถิติร้อยละดัง {{ref:eq_pct}} ค่าดัชนีความสอดคล้องดัง {{ref:eq_ioc}} ค่าเฉลี่ยเลขคณิตดัง {{ref:eq_mean}} และส่วนเบี่ยงเบนมาตรฐานดัง {{ref:eq_sd}} โดยแปลผลตามเกณฑ์ 5 ระดับ (บุญชม ศรีสะอาด. 2560 : 121) ดัง {{ref:tbl_likert}}

<!-- equation: id=eq_pct number=(3.1) -->
$$P = \\frac{f}{N} \\times 100$$

<!-- equation: id=eq_ioc number=(3.2) -->
$$IOC = \\frac{\\sum R}{N}$$

<!-- equation: id=eq_mean number=(3.3) -->
$$\\bar{x} = \\frac{\\sum X}{N}$$

<!-- equation: id=eq_sd number=(3.4) -->
$$S.D. = \\sqrt{\\frac{\\sum (x - \\bar{x})^2}{n - 1}}$$

<!-- table: id=tbl_likert title="เกณฑ์การแปลผลค่าเฉลี่ยความพึงพอใจ (มาตราส่วนประมาณค่า 5 ระดับ)" col_widths="25%,35%,40%" -->
| ระดับคะแนน | ช่วงค่าเฉลี่ย | การแปลความหมาย |
| :---: | :---: | :--- |
| 5 | 4.51 – 5.00 | มากที่สุด |
| 4 | 3.51 – 4.50 | มาก |
| 3 | 2.51 – 3.50 | ปานกลาง |
| 2 | 1.51 – 2.50 | น้อย |
| 1 | 1.00 – 1.50 | น้อยที่สุด |
""",
            "ch04.md": """<!-- Ref: SPVC_Document/spvc-project-doc/references/ch4_results.md -->
# บทที่ 4 ผลการวิเคราะห์ข้อมูล

## 4.1 ผลการพัฒนาระบบหรือผลงานวิจัย
[กรอกข้อมูลจริง: สรุปผลการพัฒนาระบบตามโค้ดจริง พร้อมภาพหน้าจอ UI ที่ผ่านการตรวจสอบด้วย inspect_source_data.py]

## 4.2 ผลการทดสอบประสิทธิภาพของระบบ
[กรอกข้อมูลจริง: รายงานผลการทดสอบอัตโนมัติ (pytest) และ Black-Box Testing ตามแผนใน {{ref:tbl_gantt_pws}}]

## 4.3 ผลการประเมินความพึงพอใจของผู้ใช้งาน
[กรอกข้อมูลจริง: ตารางสรุปค่าเฉลี่ยและ S.D. 4 ด้าน แปลผลตามเกณฑ์ใน {{ref:tbl_likert}}]

## 4.4 ผลการวิเคราะห์ข้อมูลตามวัตถุประสงค์การวิจัย
[กรอกข้อมูลจริง: ตารางเทียบผลลัพธ์จาก 4.1-4.3 กับวัตถุประสงค์ทุกข้อในบทที่ 1]
""",
            "ch05.md": """---
title_lines:
  - "สรุปผลการวิจัย อภิปรายผล"
  - "และข้อเสนอแนะ"
---
<!-- Ref: SPVC_Document/spvc-project-doc/references/ch5_conclusion.md -->
# บทที่ 5 สรุปผลการวิจัย อภิปรายผล และข้อเสนอแนะ

## 5.1 สรุปผลการวิจัย
[กรอกข้อมูลจริง: สรุปผลการวิจัยให้สอดคล้องกับวัตถุประสงค์ทุกข้อในบทที่ 1]

## 5.2 อภิปรายผลการวิจัย
[กรอกข้อมูลจริง: อภิปรายผลเชื่อมโยงกับทฤษฎีและงานวิจัยในบทที่ 2 พร้อมอ้างอิงแบบ สอศ.]

## 5.3 ข้อเสนอแนะ
### 5.3.1 ข้อเสนอแนะในการนำผลการวิจัยไปใช้ประโยชน์
- [กรอกข้อมูลจริง: ข้อเสนอแนะเชิงการใช้งานจริงและการบำรุงรักษา]

### 5.3.2 ข้อเสนอแนะสำหรับการวิจัยและพัฒนาในครั้งต่อไป
- [กรอกข้อมูลจริง: ข้อเสนอแนะเพื่อต่อยอดในอนาคต]
""",
        }
        for fname, content in files.items():
            (ch_dir / fname).write_text(content, encoding="utf-8")

    return out_dir


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate SPVC/OVEC Word (.docx) project report from YAML or modular project directory (v2.4 — Zero-Vision)."
    )
    parser.add_argument(
        "--input",
        "-i",
        help="Path to input UTF-8 YAML file (supports !include) OR modular project directory (meta.yaml + chapters/*.md).",
    )
    parser.add_argument(
        "--output",
        "-o",
        help="Path to output .docx file (required unless --check-only or --init-scaffold is used).",
    )
    parser.add_argument(
        "--chapter",
        "-c",
        default=None,
        help="Optional chapter filter (number like '1' or filename like 'ch03.md', comma-separated) for single-chapter lint/preview build.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Run pre-build input linter only without generating .docx.",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Output compact JSON when used with --check-only.",
    )
    parser.add_argument(
        "--init-scaffold",
        metavar="OUT_DIR",
        help="Initialize a modular SPVC project scaffold directory (project_context.md + meta.yaml + chapters/*.md + figures/).",
    )
    parser.add_argument(
        "--level",
        choices=("pws", "pwch", "pwc"),
        default="pws",
        help="Vocational level for --init-scaffold: pws (ปวส., default) or pwch/pwc (ปวช.).",
    )
    parser.add_argument(
        "--mode",
        choices=("report", "proposal", "manual"),
        default="report",
        help="Document mode for --init-scaffold: report (default), proposal, or manual.",
    )
    args = parser.parse_args()

    if args.init_scaffold:
        target_dir = Path(args.init_scaffold).resolve()
        created = init_scaffold(target_dir, level=args.level, mode=args.mode)
        print(f"[OK] Initialized SPVC modular scaffold ({args.level}/{args.mode}): {created}")
        return 0

    if not args.input:
        parser.error("--input/-i is required unless --init-scaffold is specified.")

    in_path = Path(args.input).resolve()
    try:
        data, base_dir = load_spvc_input(in_path)
    except Exception as exc:
        print(f"[ERROR] Failed to load SPVC input '{in_path}': {exc}", file=sys.stderr)
        return 1

    if args.check_only:
        report = lint_spvc_data(data, base_dir=base_dir, input_label=str(in_path), chapter_filter=args.chapter)
        print(format_lint_report(report, compact=args.compact))
        return 0 if report["passed"] else 1

    if not args.output:
        parser.error("--output/-o is required when generating .docx (or pass --check-only).")

    out_path = Path(args.output).resolve()
    try:
        builder = SPVCDocumentBuilder(data, yaml_dir=base_dir, chapter_filter=args.chapter)
        doc = builder.build()
    except Exception as exc:
        print(f"[ERROR] Failed to build SPVC document: {exc}", file=sys.stderr)
        return 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))

    ch_note = f" | ChapterFilter: {args.chapter}" if args.chapter else ""
    print(
        f"[OK] Generated SPVC Word document: {out_path}\n"
        f"     Mode: {builder.cfg.get('document_mode', 'report')}{ch_note} | Sections: {len(doc.sections)} | "
        f"Tables: {builder.global_table_idx} | Figures: {builder.global_figure_idx} | "
        f"Font: {builder.font_name} ({int(builder.body_sz)} pt) | Borders: {builder.cfg['table_border_style']} | "
        f"FrontNums: {builder.cfg['front_matter_page_numbers']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
