#!/usr/bin/env python3
"""
SPVC Project Report OOXML + Zero-Vision PDF Validator (v2.1 — 100% Sandbox-Safe)
================================================================================
Audits a generated (or Word-COM-updated) .docx file — and optionally its exported
.pdf via --pdf — for SPVC / OVEC formatting and layout compliance WITHOUT requiring
MS Word or LLM Vision PNG inspection.

Defaults to ultra-compact minified JSON (`--compact` is ON by default; pass `--full`
or `--no-compact` for verbose human-readable output & full JSON report).

Programmatic Zero-Vision Coverage:
  OOXML Checks:
    1. ZIP & XML well-formedness across all parts.
    2. A4 Portrait/Landscape page dimensions & SPVC margins across all sections.
    3. Deep typography audit: word/styles.xml (Normal, Heading1..3, TOC1..3,
       TableofFigures, Header, Footer), run-level, pPr/rPr, header/footer & TOC-run
       font/size leaks, No Spacing + lineRule="auto" on BOTH body AND table-cell
       paragraphs, forbidden fallback symbols (✓, ☐, emojis), and authorized code/math fonts.
    4. Opening sections: 0.5-in exact top spacer, hidden first-page header,
       Thai front-matter numbering, exact Chapter 1 ('บทที่ 1', not 'บทที่ 10')
       Arabic start=1, and Acknowledgement sign-off ('คณะผู้จัดทำ' OR 'ผู้จัดทำ').
    5. Unconditional <w:updateFields w:val="true"/> and style-level right
       dot-leader tab stops on TOC1..3 & TableofFigures.
    6. Academic hygiene: draft markers in headings, OVEC Author-Year citations,
       placeholder inventory excluding [ออนไลน์] / [Online].
    7. Tables & images: full_grid / academic_double (including OVEC p.81 rule 6
       single bottom border on non-final split chunks), tblHeader, cantSplit,
       section-aware width bounds, and (ต่อ) LOT-leak prevention.

  Zero-Vision PDF Layout Gate (--pdf <out.pdf>, pypdfium2 + fast PIL histogram):
    1. Fail-closed if neither pypdfium2 nor PyMuPDF (fitz) is importable.
    2. Blank page detection (near-zero body ink or header-only pages).
    3. Orphan / sparse trailing page detection (1-3 body lines & low ink density).
    4. Front-matter 1-page ceiling checks (Cover, Inside Cover, Approval,
       Abstract TH, Abstract EN, Acknowledgement).
    5. Bottom-zone orphan heading detection using text bounding boxes.
    6. Thai mid-word wrap & horizontal right-margin overflow detection.
    7. Multi-page table continuation check for missing '(ต่อ)' caption.
    8. TOC / LOT / LOF sanity (broken fields, single & wrapped 2-line entries,
       cached .docx PAGEREF parity) and embedded PDF font-leak audit (incl. SegoeUISymbol).

CLI:
    Pre-COM:  python scripts/validate_spvc_docx.py --input <report.docx> [--compact|--full] [--report <json>]
    Post-COM: python scripts/validate_spvc_docx.py --input <report.docx> --pdf <report.pdf> [--compact|--full] [--report <json>]

Exit codes:
    0 -> Passed (0 errors; informational warnings/placeholders allowed)
    1 -> Failed (1 or more errors)
"""

from __future__ import annotations

import argparse
import ctypes
import io
import json
import re
import sys
import zipfile
import zlib
from pathlib import Path
from typing import Any

from lxml import etree
from PIL import Image

try:
    import pypdfium2 as pdfium
except Exception:
    pdfium = None

try:
    import pypdfium2.raw as _pdfium_raw
except Exception:
    _pdfium_raw = None

try:
    import fitz as _fitz  # PyMuPDF (optional fallback)
except Exception:
    _fitz = None

try:
    import pypdf as _pypdf  # pypdf (optional)
except Exception:
    _pypdf = None

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

NS = {"w": W_NS, "r": R_NS, "a": A_NS, "wp": WP_NS, "m": M_NS}

# Expected SPVC Portrait A4 dimensions (in twips / dxa; 1 in = 1440 dxa)
A4_W_DXA = 11906
A4_H_DXA = 16838
A4_W_PT = 595.28
A4_H_PT = 841.89
A4_TOL_PT = 2.5
MARGIN_TOP_DXA = 2160      # 1.5 in
MARGIN_LEFT_DXA = 2160     # 1.5 in
MARGIN_RIGHT_DXA = 1440    # 1.0 in
MARGIN_BOTTOM_DXA = 1440   # 1.0 in
HEADER_DIST_DXA = 1440     # 1.0 in
MAX_TABLE_W_DXA = 8350     # 5.77 in = 8309 dxa (+ small rounding slack)
MAX_IMG_CX_EMU = 5300000   # 5.77 in = 5276088 EMU (+ small rounding slack)
MAX_IMG_CY_EMU = 8450000   # 9.19 in printable height = 8403336 EMU (+ small rounding slack)

# Expected SPVC Landscape A4 dimensions (297x210 mm, T=1.5 in, L/R/B=1.0 in)
MAX_LANDSCAPE_TABLE_W_DXA = 14000    # 9.69 in = 13954 dxa (+ small rounding slack)
MAX_LANDSCAPE_IMG_CX_EMU = 8900000   # 9.69 in = 8860536 EMU (+ small rounding slack)
MAX_LANDSCAPE_IMG_CY_EMU = 5350000   # 5.77 in printable height = 5276088 EMU (+ small rounding slack)

OPENING_PREFIXES = ("บทที่ ", "บรรณานุกรม", "ภาคผนวก", "ประวัติผู้จัดทำ")

# Exact Chapter 1 boundary matcher: matches "บทที่ 1", "บทที่ 1 บทนำ", NOT "บทที่ 10"
CH1_RE = re.compile(r"^บทที่\s*1(?!\d)")
CHAPTER_HEADING_RE = re.compile(r"^บทที่\s*\d+(?!\d)")
L2_SUBHEADING_RE = re.compile(r"^\d+\.\d+\.\d+\s+\S+")
TOC_CONT_HEADER_RE = re.compile(r"^สารบัญ(?:ตาราง|ภาพ)?\s*\(ต่อ\)")
OPENER_LINE_PREFIXES = (
    "บทที่",
    "บรรณานุกรม",
    "ภาคผนวก",
    "ประวัติผู้จัดทำ",
    "บทคัดย่อ",
    "Abstract",
    "กิตติกรรมประกาศ",
    "สารบัญ",
    "ใบรับรองโครงงาน",
    "หน้าอนุมัติ",
)

# Exclude Thai/English OVEC online citation tags [ออนไลน์] / [Online] (case-insensitive)
PLACEHOLDER_RE = re.compile(
    r"\[(?!\s*(?:ออนไลน์|online)\s*\])[^\[\]\n]{2,120}\]",
    re.IGNORECASE,
)
NON_PLACEHOLDER_BRACKETS = {"[online]", "[ออนไลน์]"}
DRAFT_MARKER_RE = re.compile(r"(\(ถ้ามี\)|\(optional\)|\bTODO\b|\bTBD\b|\bFIXME\b)", re.IGNORECASE)

# Authorized secondary fonts: monospace inside code blocks & math/symbol fonts for equations
ALLOWED_CODE_FONT_KEYS = {"consolas", "couriernew", "courier", "lucidaconsole"}
ALLOWED_MATH_FONT_KEYS = {"cambriamath", "symbol"}

# Heading patterns for bottom-zone orphan heading detection
# Note: 'ตารางที่ N' requires a descriptive title so prose ending with "ดังแสดงใน\nตารางที่ 9" is not misflagged.
ORPHAN_HEADING_PATTERNS = [
    re.compile(r"^บทที่\s*\d+(?:\s|$)"),
    re.compile(r"^\d+\.\d+(?:\.\d+)*\s+\S+"),
    re.compile(r"^(?:ภาคผนวก\s+[ก-ฮ]|บรรณานุกรม|ประวัติผู้จัดทำ)(?:\s|$)"),
    re.compile(r"^ตารางที่\s*\d+\s+\S{2,}"),
]

# Fast C-level byte translation table for horizontal table-border detection:
# pixel < 220 -> b"1" (49, dark/anti-aliased rule pixel), >= 220 -> b"0" (48, white or #EEF2F7/#F2F4F8 tint >=241)
_HRULE_TRANS = bytes(49 if i < 220 else 48 for i in range(256))
UNRESOLVED_REF_RE = re.compile(r"\{\{ref:[A-Za-z0-9_.\-]+\}\}")
RAW_MD_BOLD_RE = re.compile(r"\*\*[^*\n]{2,80}\*\*")
RAW_MD_HEADING_RE = re.compile(r"^#{2,4}\s+\S+")
TABLE_CAP_START_RE = re.compile(r"^ตาราง(?:ที่)?\s*\d+")

# Word broken field error signatures on TOC / LOT / LOF or body pages
BROKEN_FIELD_RE = re.compile(
    r"(?:Error!\s*(?:Bookmark not defined|Reference source not found|No table of|Unknown op code)"
    r"|ข้อผิดพลาด!\s*ไม่พบ|(?<![A-Za-z0-9])\?\?(?![A-Za-z0-9]))",
    re.IGNORECASE,
)

# OVEC Author-Year in-text citations (Thai & English parenthetical or narrative)
CITATION_PATTERNS = [
    re.compile(r"\([^()\n]{2,90}\.\s*(?:25\d{2}|20\d{2}|19\d{2})(?:\s*[:;]\s*[\d\-–,\s]+)?\)"),
    re.compile(r"\(\s*(?:25\d{2}|20\d{2}|19\d{2})\s*:\s*[\d\-–,\s]+\)"),
    re.compile(r"\([A-Za-z][^()\n]{1,70}(?:,|\.)\s*(?:20\d{2}|19\d{2})(?:\s*[:;]\s*[\d\-–,\s]+)?\)"),
]

# Fallback Unicode glyphs missing from TH Sarabun New that trigger SegoeUISymbol / Cambria Math embedding
FORBIDDEN_SYMBOLS: dict[str, str] = {
    "\u2713": "CHECK MARK (✓) -> triggers SegoeUISymbol; use 'เครื่องหมายถูก (/)' or '/'",
    "\u2714": "HEAVY CHECK MARK (✔) -> triggers SegoeUISymbol",
    "\u2717": "BALLOT X (✗) -> triggers SegoeUISymbol",
    "\u2718": "HEAVY BALLOT X (✘) -> triggers SegoeUISymbol",
    "\u2610": "BALLOT BOX (☐) -> triggers SegoeUISymbol; use '[ ]'",
    "\u2611": "BALLOT BOX WITH CHECK (☑) -> triggers SegoeUISymbol",
    "\u2612": "BALLOT BOX WITH X (☒) -> triggers SegoeUISymbol",
    "\u2605": "BLACK STAR (★) -> triggers SegoeUISymbol",
    "\u2606": "WHITE STAR (☆) -> triggers SegoeUISymbol",
    "\u2794": "ARROW (➔) -> triggers SegoeUISymbol",
    "\u279C": "ARROW (➜) -> triggers SegoeUISymbol",
    "\u27A4": "ARROW (➤) -> triggers SegoeUISymbol",
}
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF]")

THAI_PAGE_LETTERS = [
    "ก", "ข", "ค", "ง", "จ", "ฉ", "ช", "ซ", "ฌ", "ญ",
    "ฎ", "ฏ", "ฐ", "ฑ", "ฒ", "ณ", "ด", "ต", "ถ", "ท",
    "ธ", "น", "บ", "ป", "ผ", "ฝ", "พ", "ฟ", "ภ", "ม",
    "ย", "ร", "ล", "ว", "ศ", "ษ", "ส", "ห", "ฬ", "อ", "ฮ",
]
THAI_PAGE_LETTER_SET = set(THAI_PAGE_LETTERS)

# Thai characters that can NEVER validly start a wrapped line (combining/following vowels, tone marks, signs)
THAI_NON_INITIAL_CHARS = frozenset(
    "\u0E2F\u0E30\u0E31\u0E32\u0E33\u0E34\u0E35\u0E36\u0E37\u0E38\u0E39\u0E3A"
    "\u0E45\u0E46\u0E47\u0E48\u0E49\u0E4A\u0E4B\u0E4C\u0E4D\u0E4E"
)
# Thai leading vowels that can NEVER validly be stranded at the very end of a wrapped line
THAI_LEADING_VOWELS = frozenset("\u0E40\u0E41\u0E42\u0E43\u0E44")  # เ แ โ ใ ไ


def wq(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def _int_attr(el, attr: str) -> int | None:
    if el is None:
        return None
    val = el.get(wq(attr))
    if val is None:
        return None
    try:
        return int(val)
    except ValueError:
        return None


def _is_enabled_bool_el(el) -> bool:
    if el is None:
        return False
    val = el.get(wq("val"))
    return val is None or val.lower() in ("1", "true", "on")


def _para_text(p) -> str:
    return "".join(p.xpath(".//w:t/text()", namespaces=NS)).replace("\u200b", "").strip()


def _normalize_font_key(name: str) -> str:
    """Normalize font name (strip subset prefix, PDF #20 escapes, style suffixes, spaces)."""
    s = name.strip()
    if "+" in s and len(s.split("+", 1)[0]) == 6 and s.split("+", 1)[0].isalpha():
        s = s.split("+", 1)[1]
    s = re.sub(r"#([0-9A-Fa-f]{2})", lambda m: chr(int(m.group(1), 16)), s)
    base = re.split(
        r"[-,](?:Bold|Italic|BoldItalic|Regular|Oblique|Light|Medium|PSMT|MT)\b",
        s,
        flags=re.IGNORECASE,
    )[0]
    return re.sub(r"[\s\-_]+", "", base).lower()


def _is_in_code_context(el) -> bool:
    """Return True if an OOXML run/pPr resides inside a shaded code block or code style."""
    cur = el
    while cur is not None:
        local = etree.QName(cur.tag).localname
        if local == "p":
            pPr = cur.find("w:pPr", namespaces=NS)
            if pPr is not None:
                ps = pPr.find("w:pStyle", namespaces=NS)
                if ps is not None and "code" in (ps.get(wq("val")) or "").lower():
                    return True
                shd = pPr.find("w:shd", namespaces=NS)
                if shd is not None and (shd.get(wq("fill")) or "").lower() not in ("", "auto", "ffffff"):
                    return True
        elif local == "tc":
            tcPr = cur.find("w:tcPr", namespaces=NS)
            if tcPr is not None:
                shd = tcPr.find("w:shd", namespaces=NS)
                if shd is not None and (shd.get(wq("fill")) or "").lower() not in ("", "auto", "ffffff"):
                    return True
        elif local == "body":
            break
        cur = cur.getparent()
    return False


def _is_in_math_context(el) -> bool:
    """Return True if an OOXML element resides inside an OMML math node."""
    cur = el
    while cur is not None:
        qn = etree.QName(cur.tag)
        if qn.namespace == M_NS or qn.localname in ("oMath", "oMathPara"):
            return True
        if qn.localname == "body":
            break
        cur = cur.getparent()
    return False


def _is_landscape_sectpr(sectPr) -> bool:
    pgSz = sectPr.find("w:pgSz", namespaces=NS)
    if pgSz is None:
        return False
    w = _int_attr(pgSz, "w") or 0
    h = _int_attr(pgSz, "h") or 0
    orient = (pgSz.get(wq("orient")) or "").lower()
    return orient == "landscape" or (w > h and abs(w - A4_H_DXA) <= 40 and abs(h - A4_W_DXA) <= 40)


def _extract_sections_with_paragraphs(body) -> list[dict[str, Any]]:
    sections: list[dict[str, Any]] = []
    cur_paras = []
    cur_tables = []

    for child in body:
        tag = etree.QName(child.tag).localname
        if tag == "p":
            cur_paras.append(child)
            sectPr = child.find("./w:pPr/w:sectPr", namespaces=NS)
            if sectPr is not None:
                sections.append({"sectPr": sectPr, "paragraphs": cur_paras, "tables": cur_tables})
                cur_paras = []
                cur_tables = []
        elif tag == "tbl":
            cur_tables.append(child)
        elif tag == "sectPr":
            sections.append({"sectPr": child, "paragraphs": cur_paras, "tables": cur_tables})
            cur_paras = []
            cur_tables = []
    return sections


def _fast_body_ink_and_hrules(pil_gray: Image.Image) -> tuple[float, list[float]]:
    """
    Compute body-area ink percentage using C-level PIL.Image.histogram() (~100x faster
    than Python per-pixel loops) and detect continuous horizontal table border rules
    using C-level bytes.translate() + substring search (eliminating false positives on
    dense Thai text lines).
    """
    w, h = pil_gray.size
    header_cut = int(h * 0.13)
    body_crop = pil_gray.crop((0, header_cut, w, h))

    # Fast C-level histogram for ink coverage
    hist = body_crop.histogram()
    total_px = max(sum(hist), 1)
    dark_px = sum(hist[:245])
    body_ink_pct = round(100.0 * dark_px / total_px, 4)

    # Fast C-level continuous horizontal rule scan:
    # Real table borders form an unbroken dark horizontal run (>=65% of printable width),
    # whereas text lines always have inter-character white gaps.
    # Start at 11.5% height (~1.34 in on A4) so tables starting flush at top margin (1.50 in = 12.8%) are NEVER clipped!
    hrule_cut = int(h * 0.115)
    x0 = int(w * 0.10)
    x1 = max(int(w * 0.90), x0 + 1)
    span_w = x1 - x0
    min_run = max(int(span_w * 0.65), 10)
    needle = b"1" * min_run
    raw_bits = pil_gray.tobytes().translate(_HRULE_TRANS)

    hrule_y_fracs: list[float] = []
    in_run = False
    for y in range(hrule_cut, h - int(h * 0.05)):
        row_start = y * w + x0
        if needle in raw_bits[row_start : row_start + span_w]:
            if not in_run:
                hrule_y_fracs.append(round(y / float(h), 4))
                in_run = True
        else:
            in_run = False

    return body_ink_pct, hrule_y_fracs


def _scan_outer_margin_ink(
    pil_gray: Image.Image,
    w_pt: float,
    h_pt: float,
    is_landscape: bool,
) -> dict[str, int]:
    """
    Fast C-level PIL histogram scan of forbidden outer margin strips (left, right, bottom).
    Catches ANY visual content — text, table borders, boxes, vector drawings, or images —
    that overflows beyond SPVC printable margins (L=1.5"/1.0", R=1.0", B=1.0").
    """
    w_px, h_px = pil_gray.size
    if w_px <= 10 or h_px <= 10 or w_pt <= 1.0 or h_pt <= 1.0:
        return {"left": 0, "right": 0, "bottom": 0}
    sx = w_px / w_pt
    sy = h_px / h_pt

    # Conservative outer strips well outside SPVC margins (108/72 pt L, 72 pt R, 72 pt B)
    left_cut_px = max(1, int(round((56.0 if is_landscape else 86.0) * sx)))
    right_start_px = min(w_px - 1, int(round((w_pt - 56.0) * sx)))
    bot_start_px = min(h_px - 1, int(round((h_pt - 52.0) * sy)))

    def _dark_count(box: tuple[int, int, int, int]) -> int:
        x0, y0, x1, y1 = box
        if x1 <= x0 or y1 <= y0:
            return 0
        hist = pil_gray.crop((x0, y0, x1, y1)).histogram()
        return int(sum(hist[:200]))

    return {
        "left": _dark_count((0, 0, left_cut_px, h_px)),
        "right": _dark_count((right_start_px, 0, w_px, h_px)),
        "bottom": _dark_count((0, bot_start_px, w_px, h_px)),
    }


def _classify_pdf_a4(w_pt: float, h_pt: float) -> str:
    """Return 'a4_portrait', 'a4_landscape', or 'non_a4' within ±A4_TOL_PT."""
    if abs(w_pt - A4_W_PT) <= A4_TOL_PT and abs(h_pt - A4_H_PT) <= A4_TOL_PT:
        return "a4_portrait"
    if abs(w_pt - A4_H_PT) <= A4_TOL_PT and abs(h_pt - A4_W_PT) <= A4_TOL_PT:
        return "a4_landscape"
    return "non_a4"


def _norm_header_compare(text: str) -> str:
    return re.sub(r"\s+", "", text.replace("\u200b", "")).strip().lower()


def _header_lines_match(a_lines: list[str], b_lines: list[str]) -> bool:
    """Return True if two short table-header text blocks represent the same repeated table header."""
    a_norm = _norm_header_compare(" ".join(a_lines))
    b_norm = _norm_header_compare(" ".join(b_lines))
    if len(a_norm) < 8 or len(b_norm) < 8:
        return False
    if a_norm == b_norm:
        return True
    # Substring containment for wrapped multi-line header rows
    short, long_s = (a_norm, b_norm) if len(a_norm) <= len(b_norm) else (b_norm, a_norm)
    if len(short) >= 12 and short in long_s and (len(short) / max(len(long_s), 1)) >= 0.65:
        return True
    # Token overlap check
    a_toks = {t for t in re.split(r"\s+", " ".join(a_lines).replace("\u200b", "").strip().lower()) if len(t) >= 2}
    b_toks = {t for t in re.split(r"\s+", " ".join(b_lines).replace("\u200b", "").strip().lower()) if len(t) >= 2}
    if len(a_toks) >= 2 and len(b_toks) >= 2:
        inter = len(a_toks & b_toks)
        ratio = inter / float(min(len(a_toks), len(b_toks)))
        if ratio >= 0.75:
            return True
    return False


def _detect_stretched_thai_lines_pdfium(tp, threshold_pt: float = 2.50) -> list[dict[str, Any]]:
    """
    Measure mean horizontal gap between consecutive Thai base characters per line using
    pypdfium2 charboxes. Normal TH Sarabun New 16 pt thaiDistribute averages 1.1–1.9 pt;
    >= 2.50 pt indicates severe over-stretching ('อักษรห่าง').
    """
    n_chars = tp.count_chars()
    if n_chars <= 0:
        return []
    chars: list[tuple[float, float, float, str]] = []
    for i in range(n_chars):
        ch = tp.get_text_range(i, 1)
        if not ch or ch in "\r\n\u200b":
            continue
        try:
            l, b, r, _ = tp.get_charbox(i)
        except Exception:
            continue
        if r > l:
            chars.append((float(b), float(l), float(r), ch))
    if not chars:
        return []
    chars.sort(key=lambda x: (-round(x[0] / 4.0) * 4.0, x[1]))
    lines: list[tuple[float, list[tuple[float, float, str]]]] = []
    for b, l, r, ch in chars:
        if lines and abs(b - lines[-1][0]) <= 5.5:
            lines[-1][1].append((l, r, ch))
        else:
            lines.append((b, [(l, r, ch)]))

    stretched: list[dict[str, Any]] = []
    for _, row in lines:
        row.sort(key=lambda x: x[0])
        gaps: list[float] = []
        prev_r: float | None = None
        prev_th = False
        for l, r, c in row:
            is_base_th = ("\u0e01" <= c <= "\u0e2e") or c in "\u0e30\u0e32\u0e33\u0e40\u0e41\u0e42\u0e43\u0e44"
            if is_base_th:
                if prev_th and prev_r is not None:
                    g = l - prev_r
                    if -2.0 <= g <= 18.0:
                        gaps.append(max(0.0, g))
                prev_r = r
                prev_th = True
            elif c == " ":
                prev_th = False
            elif not ("\u0e31" <= c <= "\u0e4e"):
                prev_th = False
        if len(gaps) >= 12:
            avg_g = sum(gaps) / float(len(gaps))
            if avg_g >= threshold_pt:
                txt = "".join(c for _, _, c in row).strip()
                stretched.append({"avg_gap_pt": round(avg_g, 2), "sample": txt[:55]})
    return stretched


def _extract_visual_lines_pdfium(tp, page_height_pt: float) -> list[dict[str, Any]]:
    """
    Reconstruct visual lines with bounding boxes from pypdfium2 textpage rects.
    PDF coordinates are bottom-up (bottom=0 at bottom edge, top=page_height at top edge).
    Returns lines sorted top-to-bottom (descending y_mid).
    """
    rect_count = tp.count_rects()
    if rect_count <= 0:
        return []

    raw_rects: list[tuple[float, float, float, float]] = []
    for i in range(rect_count):
        left, bottom, right, top = tp.get_rect(i)
        if right <= left or top <= bottom:
            continue
        raw_rects.append((float(left), float(bottom), float(right), float(top)))

    if not raw_rects:
        return []

    # Sort top-to-bottom by vertical midpoint, then left-to-right
    raw_rects.sort(key=lambda r: (-((r[1] + r[3]) * 0.5), r[0]))

    # Cluster into visual lines (tolerance 5.5 pt handles Thai diacritics & baseline shifts)
    clusters: list[dict[str, Any]] = []
    for l, b, r, t in raw_rects:
        ymid = (b + t) * 0.5
        if clusters and abs(ymid - clusters[-1]["ymid"]) <= 5.5:
            c = clusters[-1]
            c["left"] = min(c["left"], l)
            c["bottom"] = min(c["bottom"], b)
            c["right"] = max(c["right"], r)
            c["top"] = max(c["top"], t)
            c["n"] += 1
            c["ymid"] = (c["ymid"] * (c["n"] - 1) + ymid) / c["n"]
        else:
            clusters.append(
                {"left": l, "bottom": b, "right": r, "top": t, "ymid": ymid, "n": 1}
            )

    visual_lines: list[dict[str, Any]] = []
    h = max(page_height_pt, 1.0)
    for c in clusters:
        try:
            txt = tp.get_text_bounded(
                c["left"] - 1.5,
                c["bottom"] - 1.5,
                c["right"] + 1.5,
                c["top"] + 1.5,
            ) or ""
        except Exception:
            txt = ""
        txt = re.sub(r"\s+", " ", txt.replace("\u200b", "")).strip()
        if not txt:
            continue
        visual_lines.append(
            {
                "text": txt,
                "left": round(c["left"], 1),
                "bottom": round(c["bottom"], 1),
                "right": round(c["right"], 1),
                "top": round(c["top"], 1),
                "y_top_frac": round(1.0 - (c["top"] / h), 4),
                "y_bot_frac": round(1.0 - (c["bottom"] / h), 4),
            }
        )
    return visual_lines


def _extract_pdf_basefonts(pdf_path: Path) -> list[str]:
    """
    Extract all embedded /BaseFont names from a PDF file.
    Uses PyMuPDF (fitz) or pypdf if available, and ALWAYS runs a thorough raw-PDF +
    FlateDecode stream scan so compressed /ObjStm font dictionaries are never missed.
    """
    found: set[str] = set()

    if _fitz is not None:
        try:
            with _fitz.open(str(pdf_path)) as doc:
                for page in doc:
                    for f in page.get_fonts(full=True):
                        if len(f) >= 4 and f[3]:
                            found.add(str(f[3]))
        except Exception:
            pass

    if _pypdf is not None and not found:
        try:
            reader = _pypdf.PdfReader(str(pdf_path))
            for page in reader.pages:
                res = page.get("/Resources")
                if res and "/Font" in res:
                    fdict = res["/Font"].get_object()
                    for fv in fdict.values():
                        fobj = fv.get_object()
                        bf = fobj.get("/BaseFont")
                        if bf:
                            found.add(str(bf).lstrip("/"))
        except Exception:
            pass

    raw = pdf_path.read_bytes()
    bf_re = re.compile(rb"/BaseFont\s*/([^\s/<>\[\]()]+)")
    for m in bf_re.findall(raw):
        try:
            found.add(m.decode("latin-1"))
        except Exception:
            pass

    stream_re = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)
    for sm in stream_re.finditer(raw):
        chunk = sm.group(1)
        if not chunk:
            continue
        try:
            dec = zlib.decompress(chunk)
        except Exception:
            continue
        if b"/BaseFont" in dec:
            for m in bf_re.findall(dec):
                try:
                    found.add(m.decode("latin-1"))
                except Exception:
                    pass

    cleaned: set[str] = set()
    for f in found:
        s = f.lstrip("/")
        if "+" in s and len(s.split("+", 1)[0]) == 6 and s.split("+", 1)[0].isalpha():
            s = s.split("+", 1)[1]
        s = re.sub(r"#([0-9A-Fa-f]{2})", lambda m: chr(int(m.group(1), 16)), s)
        if s:
            cleaned.add(s)
    return sorted(cleaned)


def _extract_pdf_page_layout(pdf_path: Path) -> list[dict[str, Any]]:
    """
    Extract per-page text, visual line bounding boxes, fast histogram body ink %,
    image presence, and horizontal table-rule positions using pypdfium2 (or fitz).
    """
    pages_info: list[dict[str, Any]] = []

    if pdfium is not None:
        pdf = pdfium.PdfDocument(str(pdf_path))
        try:
            for idx in range(len(pdf)):
                page = pdf[idx]
                try:
                    w_pt = float(page.get_width())
                    h_pt = float(page.get_height())
                    tp = page.get_textpage()
                    try:
                        text = tp.get_text_range() or ""
                        visual_lines = _extract_visual_lines_pdfium(tp, h_pt)
                        stretched_thai_lines = _detect_stretched_thai_lines_pdfium(tp)
                    finally:
                        tp.close()

                    pil_img = page.render(scale=0.5).to_pil().convert("L")
                    body_ink_pct, hrule_y_fracs = _fast_body_ink_and_hrules(pil_img)
                    outer_margin_ink = _scan_outer_margin_ink(pil_img, w_pt, h_pt, w_pt > h_pt)

                    # Image-object count & bounding boxes (high bound so dense vector/table pages never skip images)
                    image_count = 0
                    image_bboxes: list[dict[str, float]] = []
                    if _pdfium_raw is not None:
                        try:
                            obj_count = _pdfium_raw.FPDFPage_CountObjects(page)
                            if obj_count <= 25000:
                                for oi in range(obj_count):
                                    obj = _pdfium_raw.FPDFPage_GetObject(page, oi)
                                    if _pdfium_raw.FPDFPageObj_GetType(obj) == _pdfium_raw.FPDF_PAGEOBJ_IMAGE:
                                        image_count += 1
                                        try:
                                            il, ib, ir, it = ctypes.c_float(), ctypes.c_float(), ctypes.c_float(), ctypes.c_float()
                                            if _pdfium_raw.FPDFPageObj_GetBounds(obj, ctypes.byref(il), ctypes.byref(ib), ctypes.byref(ir), ctypes.byref(it)):
                                                image_bboxes.append(
                                                    {
                                                        "left": round(float(il.value), 1),
                                                        "bottom": round(float(ib.value), 1),
                                                        "right": round(float(ir.value), 1),
                                                        "top": round(float(it.value), 1),
                                                    }
                                                )
                                        except Exception:
                                            pass
                        except Exception:
                            image_count = 0

                    pages_info.append(
                        {
                            "pdf_page": idx + 1,
                            "text": text,
                            "visual_lines": visual_lines,
                            "width_pt": round(w_pt, 1),
                            "height_pt": round(h_pt, 1),
                            "is_landscape": w_pt > h_pt,
                            "body_ink_pct": body_ink_pct,
                            "hrule_y_fracs": hrule_y_fracs,
                            "outer_margin_ink": outer_margin_ink,
                            "image_count": image_count,
                            "image_bboxes": image_bboxes,
                            "stretched_thai_lines": stretched_thai_lines,
                        }
                    )
                finally:
                    page.close()
        finally:
            pdf.close()
        return pages_info

    if _fitz is not None:
        with _fitz.open(str(pdf_path)) as doc:
            for idx, page in enumerate(doc):
                w_pt = float(page.rect.width)
                h_pt = float(page.rect.height)
                text = page.get_text("text") or ""

                # Extract visual lines with bounding boxes from PyMuPDF
                visual_lines: list[dict[str, Any]] = []
                d = page.get_text("dict")
                for blk in d.get("blocks", []):
                    if blk.get("type") != 0:
                        continue
                    for ln in blk.get("lines", []):
                        bbox = ln.get("bbox", (0, 0, 0, 0))
                        ltxt = "".join(sp.get("text", "") for sp in ln.get("spans", []))
                        ltxt = re.sub(r"\s+", " ", ltxt.replace("\u200b", "")).strip()
                        if not ltxt:
                            continue
                        # Convert PyMuPDF top-down y to PDF bottom-up y for consistency
                        y_top_pdf = h_pt - float(bbox[1])
                        y_bot_pdf = h_pt - float(bbox[3])
                        visual_lines.append(
                            {
                                "text": ltxt,
                                "left": round(float(bbox[0]), 1),
                                "bottom": round(y_bot_pdf, 1),
                                "right": round(float(bbox[2]), 1),
                                "top": round(y_top_pdf, 1),
                                "y_top_frac": round(float(bbox[1]) / max(h_pt, 1.0), 4),
                                "y_bot_frac": round(float(bbox[3]) / max(h_pt, 1.0), 4),
                            }
                        )
                visual_lines.sort(key=lambda r: (r["y_top_frac"], r["left"]))

                pix = page.get_pixmap(dpi=36, colorspace=_fitz.csGRAY)
                pil_img = Image.frombytes("L", [pix.width, pix.height], pix.samples)
                body_ink_pct, hrule_y_fracs = _fast_body_ink_and_hrules(pil_img)
                outer_margin_ink = _scan_outer_margin_ink(pil_img, w_pt, h_pt, w_pt > h_pt)
                imgs = page.get_images(full=False)
                image_count = len(imgs)
                image_bboxes: list[dict[str, float]] = []
                for im_info in imgs:
                    try:
                        for rect in page.get_image_rects(im_info[0]):
                            image_bboxes.append(
                                {
                                    "left": round(float(rect.x0), 1),
                                    "bottom": round(float(h_pt - rect.y1), 1),
                                    "right": round(float(rect.x1), 1),
                                    "top": round(float(h_pt - rect.y0), 1),
                                }
                            )
                    except Exception:
                        pass

                pages_info.append(
                    {
                        "pdf_page": idx + 1,
                        "text": text,
                        "visual_lines": visual_lines,
                        "width_pt": round(w_pt, 1),
                        "height_pt": round(h_pt, 1),
                        "is_landscape": w_pt > h_pt,
                        "body_ink_pct": body_ink_pct,
                        "hrule_y_fracs": hrule_y_fracs,
                        "outer_margin_ink": outer_margin_ink,
                        "image_count": image_count,
                        "image_bboxes": image_bboxes,
                    }
                )
        return pages_info

    return pages_info


def _is_page_number_token(tok: str) -> bool:
    t = tok.strip()
    return (t in THAI_PAGE_LETTER_SET) or (t.isdigit() and 1 <= int(t) <= 999)


def _is_heading_line(text: str) -> bool:
    t = text.strip()
    if not t or len(t) > 160:
        return False
    return any(pat.match(t) for pat in ORPHAN_HEADING_PATTERNS)


def _split_header_and_body_lines(raw_text: str) -> tuple[str | None, list[str]]:
    lines = [ln.strip() for ln in raw_text.replace("\u200b", "").splitlines() if ln.strip()]
    if not lines:
        return None, []
    if _is_page_number_token(lines[0]):
        return lines[0], lines[1:]
    if _is_page_number_token(lines[-1]):
        return lines[-1], lines[:-1]
    return None, lines


def validate_pdf(
    pdf_path: Path,
    primary_font: str | None,
    *,
    allow_code_fonts: bool = True,
    allow_math_fonts: bool = True,
    cached_docx_toc_entries: list[tuple[str, str]] | None = None,
    portrait_only: bool = True,
) -> tuple[list[str], list[str], list[dict[str, Any]], dict[str, Any]]:
    """
    Comprehensive Zero-Vision PDF Layout Gate:
      1. Fail-closed if neither pypdfium2 nor fitz is importable.
      2. Embedded PDF font-leak audit (target font + allowed monospace/math only).
      3. Blank page detection (0 body lines & <0.05% body ink).
      4. Orphan / sparse trailing page detection (1-3 body lines & low ink density).
      5. Front-matter 1-page ceiling checks (Cover, Inside Cover, Approval,
         Abstract TH, Abstract EN, Acknowledgement).
      6. Bottom-zone orphan heading detection via text bounding boxes.
      7. Multi-page table continuation '(ต่อ)' check.
      8. TOC / LOT / LOF broken-field & page-number accuracy (single + wrapped lines).
    """
    pdf_errors: list[str] = []
    pdf_warnings: list[str] = []
    flagged_pages: list[dict[str, Any]] = []

    if pdfium is None and _fitz is None:
        msg = (
            "PDF validation requires 'pypdfium2' (or PyMuPDF 'fitz'), but neither is importable. "
            "Install via: pip install pypdfium2"
        )
        return [msg], [], [], {"status": "FAIL", "file": str(pdf_path), "error": "missing_pdf_backend"}

    if not pdf_path.is_file():
        return (
            [f"PDF file not found: {pdf_path}"],
            [],
            [],
            {"status": "FAIL", "file": str(pdf_path)},
        )

    # (a) Embedded PDF Fonts
    embedded_fonts = _extract_pdf_basefonts(pdf_path)
    target_key = _normalize_font_key(primary_font or "TH Sarabun New")
    authorized_secondary: list[str] = []
    disallowed_fonts: list[str] = []
    for fname in embedded_fonts:
        fkey = _normalize_font_key(fname)
        if fkey == target_key or fkey.startswith(target_key):
            continue
        if allow_code_fonts and fkey in ALLOWED_CODE_FONT_KEYS:
            authorized_secondary.append(fname)
            continue
        if allow_math_fonts and fkey in ALLOWED_MATH_FONT_KEYS:
            authorized_secondary.append(fname)
            continue
        disallowed_fonts.append(fname)

    if disallowed_fonts:
        segoe_hit = any("segoeuisymbol" in _normalize_font_key(f) for f in disallowed_fonts)
        extra_hint = (
            " SegoeUISymbol leak detected (caused by ✓/✔/✗/☐/★/➔ or emojis — replace with '/', '[ ]', or plain text)."
            if segoe_hit
            else ""
        )
        pdf_errors.append(
            f"PDF embeds unauthorized font(s): {disallowed_fonts} "
            f"(expected '{primary_font or 'TH Sarabun New'}', plus allowed code/math fonts only).{extra_hint}"
        )

    # Extract layout data for all pages
    pages_info = _extract_pdf_page_layout(pdf_path)
    total_pages = len(pages_info)
    if total_pages == 0:
        pdf_errors.append(f"PDF has 0 readable pages: {pdf_path}")
        return pdf_errors, pdf_warnings, flagged_pages, {
            "status": "FAIL",
            "file": str(pdf_path),
            "total_pages": 0,
        }

    non_a4_pages: list[dict[str, Any]] = []
    landscape_pages: list[int] = []
    blank_pages: list[int] = []
    sparse_pages: list[dict[str, Any]] = []
    orphan_last_pages: list[dict[str, Any]] = []
    mid_word_thai_wraps: list[dict[str, Any]] = []
    orphan_leading_colons: list[dict[str, Any]] = []
    table_cell_mid_word_chops: list[dict[str, Any]] = []
    stretched_thai_lines_found: list[dict[str, Any]] = []
    right_margin_overflows: list[dict[str, Any]] = []
    left_margin_overflows: list[dict[str, Any]] = []
    bottom_margin_overflows: list[dict[str, Any]] = []
    image_margin_overflows: list[dict[str, Any]] = []
    outer_margin_ink_overflows: list[dict[str, Any]] = []
    stray_top_drop_pages: list[dict[str, Any]] = []
    toc_header_margin_issues: list[dict[str, Any]] = []
    orphan_headings: list[dict[str, Any]] = []
    orphan_table_headers: list[dict[str, Any]] = []
    unlabelled_table_repeats: list[dict[str, Any]] = []
    missing_table_cont_pages: list[int] = []
    front_matter_overflows: list[dict[str, Any]] = []
    broken_field_pages: list[int] = []

    # Build map of printed/implied page labels -> pdf_page (1-based)
    label_to_pdf_page: dict[str, int] = {}
    pdf_page_to_text: dict[int, str] = {}
    page_body_lines_map: dict[int, list[str]] = {}
    thai_seq_idx: int | None = None
    arabic_seq: int | None = None
    ch1_pdf_page: int | None = None

    # Front-matter section start pages (1-based) for 1-page ceiling checks
    fm_starts: dict[str, int] = {}
    toc_start_page: int | None = None

    for pinfo in pages_info:
        pno = pinfo["pdf_page"]
        raw_text = pinfo["text"]
        pdf_page_to_text[pno] = raw_text
        printed_label, body_lines = _split_header_and_body_lines(raw_text)
        page_body_lines_map[pno] = body_lines
        joined = "\n".join(body_lines)
        first_line = body_lines[0] if body_lines else ""
        head_3 = " ".join(body_lines[:3])

        # Detect Chapter 1 using exact boundary regex (never matches "บทที่ 10")
        is_ch1_page = bool(CH1_RE.match(first_line))
        if is_ch1_page and ch1_pdf_page is None:
            ch1_pdf_page = pno

        # Track front-matter milestones (only before Chapter 1)
        if ch1_pdf_page is None:
            if toc_start_page is None and (first_line.startswith("สารบัญ") or "สารบัญ" == first_line):
                toc_start_page = pno
            if toc_start_page is None:
                if "approval" not in fm_starts and (
                    "ใบรับรองโครงงาน" in head_3 or "หน้าอนุมัติ" in head_3 or "อนุมัติโครงงาน" in head_3
                ):
                    fm_starts["approval"] = pno
                elif "abstract_th" not in fm_starts and first_line.startswith("บทคัดย่อ"):
                    fm_starts["abstract_th"] = pno
                elif "abstract_en" not in fm_starts and first_line.lower().startswith("abstract"):
                    fm_starts["abstract_en"] = pno
                elif "acknowledgement" not in fm_starts and first_line.startswith("กิตติกรรมประกาศ"):
                    fm_starts["acknowledgement"] = pno

        # Track continuous Thai & Arabic page numbering (including hidden openers)
        if printed_label in THAI_PAGE_LETTER_SET:
            thai_seq_idx = THAI_PAGE_LETTERS.index(printed_label)
            label_to_pdf_page[printed_label] = pno
        elif is_ch1_page:
            arabic_seq = 1
            label_to_pdf_page["1"] = pno
        elif printed_label and printed_label.isdigit():
            arabic_seq = int(printed_label)
            label_to_pdf_page[printed_label] = pno
        elif arabic_seq is not None:
            arabic_seq += 1
            label_to_pdf_page[str(arabic_seq)] = pno
        elif thai_seq_idx is not None and not CHAPTER_HEADING_RE.match(first_line):
            thai_seq_idx += 1
            if thai_seq_idx < len(THAI_PAGE_LETTERS):
                label_to_pdf_page[THAI_PAGE_LETTERS[thai_seq_idx]] = pno

        # Check broken Word fields anywhere in PDF
        if BROKEN_FIELD_RE.search(raw_text):
            broken_field_pages.append(pno)
            flagged_pages.append(
                {
                    "page": pno,
                    "issue": "broken_field_error",
                    "severity": "error",
                    "detail": "Broken Word field text ('Error! ...' or '??') found on page.",
                    "hint": "Re-run Word COM field update (--update-docx --export-only) and verify bookmarks/captions.",
                }
            )

        # (b) Blank page detection
        body_ink = pinfo["body_ink_pct"]
        img_cnt = pinfo["image_count"]
        if len(body_lines) == 0 and body_ink < 0.05 and img_cnt == 0:
            blank_pages.append(pno)
            flagged_pages.append(
                {
                    "page": pno,
                    "issue": "blank_page",
                    "severity": "error",
                    "detail": f"100% blank body (0 body lines, {body_ink}% ink).",
                    "hint": "Remove stray empty paragraph or duplicate section/page break before this page.",
                }
            )
            continue

        # (c) Orphan / sparse trailing page detection (skip Cover/Inside Cover, figure pages, Appendix dividers, short initial LOT/LOF)
        is_divider = first_line.startswith("ภาคผนวก") and len(body_lines) <= 3
        is_toc_cont = first_line.startswith("สารบัญ") and "(ต่อ)" in first_line
        is_initial_lot_lof = first_line in ("สารบัญตาราง", "สารบัญภาพ")
        if pno >= 3 and img_cnt == 0 and not is_divider and not is_initial_lot_lof:
            is_orphan_last = (pno == total_pages) and (1 <= len(body_lines) <= 2) and body_ink < 1.5 and not is_toc_cont
            is_sparse_lines = (1 <= len(body_lines) <= 3) and body_ink < 2.0 and not is_toc_cont
            is_ultra_sparse = body_ink < 0.65 and len(body_lines) <= 4 and not is_toc_cont
            if is_orphan_last:
                orphan_last_pages.append(
                    {
                        "pdf_page": pno,
                        "body_lines": len(body_lines),
                        "body_ink_pct": body_ink,
                        "sample": first_line[:60],
                    }
                )
                flagged_pages.append(
                    {
                        "page": pno,
                        "issue": "orphan_last_page",
                        "severity": "error",
                        "detail": f"Final page p.{pno} has only {len(body_lines)} trailing line(s) ({body_ink}% ink: '{first_line[:45]}').",
                        "hint": "Tighten Author Bio / final section table padding or font size so it does not spill 1-2 lines onto a trailing page.",
                    }
                )
            elif is_toc_cont and len(body_lines) <= 6 and body_ink < 1.5:
                sparse_pages.append(
                    {
                        "pdf_page": pno,
                        "body_lines": len(body_lines),
                        "body_ink_pct": body_ink,
                        "sample": first_line[:60],
                    }
                )
                flagged_pages.append(
                    {
                        "page": pno,
                        "issue": "sparse_toc_spillover",
                        "severity": "warning",
                        "detail": f"TOC continuation page p.{pno} has only {len(body_lines)} line(s) ({body_ink}% ink) — sparse spillover.",
                        "hint": "Tighten TOC exact line spacing (e.g. 19.5 pt / 390 dxa) so TOC fits cleanly without a sparse trailing page.",
                    }
                )
            elif is_sparse_lines or is_ultra_sparse:
                sparse_pages.append(
                    {
                        "pdf_page": pno,
                        "body_lines": len(body_lines),
                        "body_ink_pct": body_ink,
                        "sample": first_line[:60],
                    }
                )
                flagged_pages.append(
                    {
                        "page": pno,
                        "issue": "sparse_orphan_page",
                        "severity": "warning",
                        "detail": f"Only {len(body_lines)} body line(s), {body_ink}% ink ('{first_line[:45]}').",
                        "hint": "Tighten prior section/table padding, use compact table, or remove forced page_break_before.",
                    }
                )

        # (c2) Programmatic mid-word Thai wrap detection on PDF visual & text lines
        seen_wrap_samples: set[str] = set()
        for raw_ln in body_lines:
            ln_clean = raw_ln.strip()
            if not ln_clean:
                continue
            # Rule 1: Line starts with a non-initial Thai vowel/tone mark (e.g. 'าตรฐาน' from 'ส่วนเบี่ยงเบนม / าตรฐาน')
            if ln_clean[0] in THAI_NON_INITIAL_CHARS:
                key = f"lead:{ln_clean[:24]}"
                if key not in seen_wrap_samples:
                    seen_wrap_samples.add(key)
                    mid_word_thai_wraps.append({"pdf_page": pno, "kind": "leading_non_initial", "sample": ln_clean[:50]})
                    flagged_pages.append(
                        {
                            "page": pno,
                            "issue": "mid_word_thai_wrap",
                            "severity": "error",
                            "detail": f"Line starts with broken Thai vowel/mark: '{ln_clean[:45]}'.",
                            "hint": "Widen table column or check pythainlp ZWSP word boundary before this phrase.",
                        }
                    )
            # Rule 2: Line ends with a stranded Thai leading vowel (เ แ โ ใ ไ, e.g. '...สำหรับงานการเ')
            if ln_clean[-1] in THAI_LEADING_VOWELS:
                key = f"trail:{ln_clean[-24:]}"
                if key not in seen_wrap_samples:
                    seen_wrap_samples.add(key)
                    mid_word_thai_wraps.append({"pdf_page": pno, "kind": "trailing_leading_vowel", "sample": ln_clean[-50:]})
                    flagged_pages.append(
                        {
                            "page": pno,
                            "issue": "mid_word_thai_wrap",
                            "severity": "error",
                            "detail": f"Line ends with stranded Thai leading vowel: '...{ln_clean[-40:]}'.",
                            "hint": "Ensure add_thai_zwsp never breaks after เ/แ/โ/ใ/ไ and widen tight containers.",
                        }
                    )
            # Rule 3: Line starts with a lone 1-char Thai consonant fragment followed by space (e.g. 'ช SHA-256' from 'แฮ / ช SHA-256')
            # Exclude lines where pypdfium2 renders wide thaiDistribute letter-spacing across consecutive single Thai chars ('ภ า ค เรี ย น')
            m_lone = re.match(r"^([\u0E01-\u0E2E])\s+(\S+)", ln_clean)
            is_spaced_thai_distribute = bool(re.match(r"^(?:[\u0E00-\u0E7F]{1,2}\s+){3,}", ln_clean))
            if (
                m_lone
                and not is_spaced_thai_distribute
                and m_lone.group(1) not in ("ณ", "ก", "ข", "ค", "ง")
                and len(m_lone.group(2)) >= 2
                and not re.match(r"^[.\-–—\)]", m_lone.group(2))
            ):
                key = f"lone:{ln_clean[:24]}"
                if key not in seen_wrap_samples:
                    seen_wrap_samples.add(key)
                    mid_word_thai_wraps.append({"pdf_page": pno, "kind": "lone_thai_consonant", "sample": ln_clean[:50]})
                    flagged_pages.append(
                        {
                            "page": pno,
                            "issue": "mid_word_thai_wrap",
                            "severity": "error",
                            "detail": f"Line starts with dangling 1-char Thai consonant fragment: '{ln_clean[:45]}'.",
                            "hint": "Suppress ZWSP before 1-char Thai tokens and add compound word to _THAI_PROTECTED_WORDS.",
                        }
                    )
            # Rule 4: Orphan leading colon ':' at line start (e.g. ': 120-124)' or ': สำนัก...')
            if ln_clean.startswith(":"):
                key = f"colon:{ln_clean[:24]}"
                if key not in seen_wrap_samples:
                    seen_wrap_samples.add(key)
                    orphan_leading_colons.append({"pdf_page": pno, "sample": ln_clean[:50]})
                    flagged_pages.append(
                        {
                            "page": pno,
                            "issue": "orphan_leading_colon",
                            "severity": "error",
                            "detail": f"Orphan leading colon ':' at start of line: '{ln_clean[:45]}'.",
                            "hint": "Use non-breaking space '\\u00A0: ' before colon in citations and bibliography.",
                        }
                    )

        # Rule 5: Table-cell mid-word Thai placeholder chop (e.g. '[กรอกข้อมูลจ' / 'ริง]')
        # Check BOTH cell-ordered body_lines AND visual_lines (handles multi-column table rows!)
        chop_seen_on_pg: set[str] = set()

        def _record_mid_chop(snip: str) -> None:
            if snip not in chop_seen_on_pg:
                chop_seen_on_pg.add(snip)
                table_cell_mid_word_chops.append({"pdf_page": pno, "sample": snip[:50]})
                flagged_pages.append(
                    {
                        "page": pno,
                        "issue": "table_cell_mid_word_chop",
                        "severity": "error",
                        "detail": f"Unbreakable bracketed Thai token chopped mid-word across lines: '{snip[:45]}'.",
                        "hint": "Widen narrow table column or reduce cell font size so placeholder fits cleanly.",
                    }
                )

        for bi in range(len(body_lines) - 1):
            m_bo = re.search(r"\[[^\[\]\s]{4,}[\u0E00-\u0E7F]$", body_lines[bi].strip())
            if m_bo:
                m_bc = re.match(r"^([\u0E00-\u0E7F]{1,8})\]", body_lines[bi + 1].strip())
                if m_bc:
                    _record_mid_chop(f"{m_bo.group(0)} / {m_bc.group(0)}")

        vls_pg = pinfo.get("visual_lines") or []
        for vi, vl in enumerate(vls_pg):
            vt = vl["text"].strip()
            open_hits = list(re.finditer(r"\[[^\[\]\s]{4,}[\u0E00-\u0E7F](?=\s|$)", vt))
            if not open_hits:
                continue
            for vj in range(vi + 1, min(len(vls_pg), vi + 4)):
                vt2 = vls_pg[vj]["text"].strip()
                m_close = re.search(r"(?:^|\s)([\u0E00-\u0E7F]{1,8}\])", vt2)
                if m_close:
                    _record_mid_chop(f"{open_hits[0].group(0)} / {m_close.group(1)}")
                    break

        # Rule 6: Severe over-stretched thaiDistribute justification gaps (avg_gap_pt >= 2.50 pt)
        for st_ln in (pinfo.get("stretched_thai_lines") or [])[:3]:
            stretched_thai_lines_found.append({"pdf_page": pno, **st_ln})
            flagged_pages.append(
                {
                    "page": pno,
                    "issue": "stretched_thai_distribute",
                    "severity": "error",
                    "detail": (
                        f"Over-stretched thaiDistribute line (avg Thai gap {st_ln['avg_gap_pt']} pt >= 2.50 pt): "
                        f"'{st_ln['sample']}'."
                    ),
                    "hint": "Break long ASCII/camelCase identifiers with ZWSP or switch placeholder-heavy paragraphs to standard JUSTIFY.",
                }
            )

        # (a2) Strict PDF A4 page-size check (595.28x841.89 pt portrait or 841.89x595.28 pt landscape, ±2.5 pt)
        w_pt_pg = float(pinfo["width_pt"])
        h_pt_pg = float(pinfo["height_pt"])
        a4_cls = _classify_pdf_a4(w_pt_pg, h_pt_pg)
        if a4_cls == "non_a4":
            non_a4_pages.append({"pdf_page": pno, "width_pt": w_pt_pg, "height_pt": h_pt_pg})
            flagged_pages.append(
                {
                    "page": pno,
                    "issue": "non_a4_page_size",
                    "severity": "error",
                    "detail": (
                        f"PDF p.{pno} dimensions {w_pt_pg:.1f}x{h_pt_pg:.1f} pt "
                        f"({w_pt_pg * 25.4 / 72.0:.1f}x{h_pt_pg * 25.4 / 72.0:.1f} mm) deviate from ISO A4 "
                        f"(595.3x841.9 pt portrait or 841.9x595.3 pt landscape)."
                    ),
                    "hint": "Lock every DOCX section <w:pgSz> to exact A4 twips (11906x16838, w:code='9') and re-export PDF.",
                }
            )
        elif a4_cls == "a4_landscape":
            landscape_pages.append(pno)
            if portrait_only:
                flagged_pages.append(
                    {
                        "page": pno,
                        "issue": "landscape_page_disallowed",
                        "severity": "error",
                        "detail": f"PDF p.{pno} is Landscape A4 ({w_pt_pg:.1f}x{h_pt_pg:.1f} pt) under --portrait-only mode.",
                        "hint": "Set settings.allow_landscape: false (or remove orientation: landscape) and rebuild.",
                    }
                )

        # (c3) Tighter margin overflow detection (text lines, image bboxes, and PIL outer-margin ink scan)
        hdr_y_lim = 0.16 if pinfo["is_landscape"] else 0.13
        left_min_pt = 60.0 if pinfo["is_landscape"] else 96.0
        rm_hits_on_page = 0
        lm_hit_on_page = False
        bm_hit_on_page = False
        for vl in pinfo["visual_lines"]:
            if vl["y_top_frac"] < hdr_y_lim and _is_page_number_token(vl["text"]):
                continue
            rem_right = round(w_pt_pg - float(vl["right"]), 1)
            if rem_right < 64.0 and rm_hits_on_page < 3:
                rm_hits_on_page += 1
                right_margin_overflows.append(
                    {"pdf_page": pno, "right_margin_pt": rem_right, "sample": vl["text"][:50]}
                )
                flagged_pages.append(
                    {
                        "page": pno,
                        "issue": "right_margin_overflow",
                        "severity": "error",
                        "detail": f"Line overflows past right margin (only {rem_right} pt from right edge; expected >=72 pt, threshold <64 pt): '{vl['text'][:45]}'.",
                        "hint": "Break long URL/identifier, widen/adjust table col_widths, or switch wide table to orientation: landscape.",
                    }
                )
            if not lm_hit_on_page and float(vl["left"]) < left_min_pt:
                lm_hit_on_page = True
                left_margin_overflows.append(
                    {"pdf_page": pno, "left_pt": vl["left"], "sample": vl["text"][:50]}
                )
                flagged_pages.append(
                    {
                        "page": pno,
                        "issue": "left_margin_overflow",
                        "severity": "error",
                        "detail": f"Line intrudes into left binding margin (x={vl['left']} pt < {left_min_pt} pt): '{vl['text'][:45]}'.",
                        "hint": "Check negative paragraph/table indents (w:tblInd / w:ind).",
                    }
                )
            if not bm_hit_on_page and float(vl["bottom"]) < 60.0:
                bm_hit_on_page = True
                bottom_margin_overflows.append(
                    {"pdf_page": pno, "bottom_pt": vl["bottom"], "sample": vl["text"][:50]}
                )
                flagged_pages.append(
                    {
                        "page": pno,
                        "issue": "bottom_margin_overflow",
                        "severity": "error",
                        "detail": f"Line intrudes into bottom margin (bottom={vl['bottom']} pt < 60 pt; expected >=72 pt): '{vl['text'][:45]}'.",
                        "hint": "Reduce oversized block/table height or split table across pages.",
                    }
                )

        # Image bounding-box overflow check
        for ib in pinfo.get("image_bboxes") or []:
            img_rem_r = round(w_pt_pg - float(ib["right"]), 1)
            img_left = float(ib["left"])
            img_bot = float(ib["bottom"])
            img_top_rem = round(h_pt_pg - float(ib["top"]), 1)
            if (
                img_rem_r < 58.0
                or img_left < (58.0 if pinfo["is_landscape"] else 94.0)
                or img_bot < 56.0
                or img_top_rem < 56.0
            ):
                image_margin_overflows.append({"pdf_page": pno, "bbox": ib})
                flagged_pages.append(
                    {
                        "page": pno,
                        "issue": "image_margin_overflow",
                        "severity": "error",
                        "detail": (
                            f"Image bbox ({ib['left']},{ib['bottom']},{ib['right']},{ib['top']}) pt "
                            f"overflows A4 printable margins on p.{pno}."
                        ),
                        "hint": "Clamp figure width_in <= 5.77 in (9.69 in landscape) and height <= 7.20 in (4.95 in landscape).",
                    }
                )
                break

        # PIL outer-margin ink scan (catches overflowing table borders, boxes, vector shapes, images)
        om_ink = pinfo.get("outer_margin_ink") or {}
        bad_edges = {k: v for k, v in om_ink.items() if int(v) >= 4}
        if bad_edges:
            outer_margin_ink_overflows.append({"pdf_page": pno, "edges": bad_edges})
            flagged_pages.append(
                {
                    "page": pno,
                    "issue": "outer_margin_ink_overflow",
                    "severity": "error",
                    "detail": f"Non-zero ink pixels detected in outer A4 margin strip(s) on p.{pno}: {bad_edges}.",
                    "hint": "Check tables, borders, figures, or text extending past A4 printable margins.",
                }
            )

        # (c4) TOC/LOT/LOF '(ต่อ)' continuation header top-margin check (must not intrude above y = 1.45")
        for vl in pinfo["visual_lines"][:4]:
            if TOC_CONT_HEADER_RE.match(vl["text"]):
                top_in = round((h_pt_pg - float(vl["top"])) / 72.0, 2)
                if top_in < 1.45:
                    toc_header_margin_issues.append(
                        {"pdf_page": pno, "top_in": top_in, "text": vl["text"][:40]}
                    )
                    flagged_pages.append(
                        {
                            "page": pno,
                            "issue": "toc_cont_header_above_margin",
                            "severity": "error",
                            "detail": (
                                f"Continuation header '{vl['text'][:35]}' renders at y={top_in:.2f}\" "
                                "(above 1.50\" top margin; threshold <1.45\")."
                            ),
                            "hint": "Adjust TOC/LOT/LOF continuation header spacing so '(ต่อ)' starts at y >= 1.50\" while keeping page letter at 1.00\".",
                        }
                    )
                break

    # (d) Front-matter 1-page ceiling checks
    # Build ordered milestones before TOC/Ch1
    fm_order = [
        ("approval", "หน้าอนุมัติ (Approval)"),
        ("abstract_th", "บทคัดย่อ (Abstract TH)"),
        ("abstract_en", "Abstract (EN)"),
        ("acknowledgement", "กิตติกรรมประกาศ (Acknowledgement)"),
    ]
    # Cover + Inside Cover must occupy pages 1..2 (so Approval starts at p. 3)
    if "approval" in fm_starts and fm_starts["approval"] > 3:
        overflow_span = fm_starts["approval"] - 1
        front_matter_overflows.append(
            {
                "section": "ปกนอก/ปกใน (Cover/Inside Cover)",
                "start_page": 1,
                "pages": overflow_span,
                "max_pages": 2,
            }
        )
        flagged_pages.append(
            {
                "page": fm_starts["approval"] - 1,
                "issue": "front_matter_overflow",
                "severity": "error",
                "detail": f"Cover + Inside Cover occupy {overflow_span} pages (expected 2: 1 Cover + 1 Inside Cover).",
                "hint": "Shorten title spacing or reduce author/cover vertical spacers so Cover and Inside Cover each fit 1 page.",
            }
        )

    # Check each 1-page front-matter section span
    present_fm = [(k, lbl, fm_starts[k]) for k, lbl in fm_order if k in fm_starts]
    present_fm.sort(key=lambda x: x[2])
    boundary_end = toc_start_page or ch1_pdf_page
    for i, (k, lbl, start_p) in enumerate(present_fm):
        next_p = present_fm[i + 1][2] if i + 1 < len(present_fm) else boundary_end
        if next_p is None:
            continue
        span = next_p - start_p
        if span > 1:
            front_matter_overflows.append(
                {"section": lbl, "start_page": start_p, "pages": span, "max_pages": 1}
            )
            flagged_pages.append(
                {
                    "page": start_p + 1,
                    "issue": "front_matter_overflow",
                    "severity": "error",
                    "detail": f"{lbl} overflows onto {span} pages (PDF pp. {start_p}-{next_p - 1}; ceiling is 1 page).",
                    "hint": f"Trim text or tighten spacing in {lbl} so it fits cleanly within 1 page.",
                }
            )

    # (e) Bottom-zone orphan heading detection (body chapters & back matter)
    body_start_pno = ch1_pdf_page if ch1_pdf_page is not None else (toc_start_page or 3)
    for pinfo in pages_info:
        pno = pinfo["pdf_page"]
        if pno < body_start_pno:
            continue
        vlines = pinfo["visual_lines"]
        if not vlines:
            continue
        h_pt = pinfo["height_pt"]
        w_pt = pinfo["width_pt"]
        # Filter out top header page-number line
        hdr_y_lim = 0.16 if pinfo["is_landscape"] else 0.13
        body_vlines = [
            vl for vl in vlines
            if not (vl["y_top_frac"] < hdr_y_lim and _is_page_number_token(vl["text"]))
        ]
        if not body_vlines:
            continue

        # (e0) Stray top-of-page blank spacer drop check on non-opener continuation pages:
        # Normal continuation body starts at ~1.50"-1.56"; a stray blank spacer paragraph drops it to 1.72"-1.95".
        # Exclude intentional 2.0" openers, figure pages, table-top continuation pages (hrule above text),
        # and centered divider/equation-only pages.
        first_vl = body_vlines[0]
        first_top_in = round((h_pt - float(first_vl["top"])) / 72.0, 2)
        is_opener_page = any(first_vl["text"].startswith(pref) for pref in OPENER_LINE_PREFIXES)
        has_rule_above_first = any(yf < first_vl["y_top_frac"] - 0.005 for yf in pinfo["hrule_y_fracs"])
        mid_x = (float(first_vl["left"]) + float(first_vl["right"])) * 0.5
        is_centered_short = (abs(mid_x - (w_pt * 0.5)) < 25.0) and len(body_vlines) <= 4
        if (
            1.72 <= first_top_in <= 1.95
            and not is_opener_page
            and pinfo["image_count"] == 0
            and not has_rule_above_first
            and not is_centered_short
        ):
            stray_top_drop_pages.append(
                {"pdf_page": pno, "top_in": first_top_in, "sample": first_vl["text"][:50]}
            )
            flagged_pages.append(
                {
                    "page": pno,
                    "issue": "stray_top_blank_drop",
                    "severity": "error",
                    "detail": (
                        f"Non-opener page p.{pno} first line drops to y={first_top_in:.2f}\" "
                        f"(expected ~1.50\"; stray blank spacer at top: '{first_vl['text'][:45]}')."
                    ),
                    "hint": "Replace literal empty spacer paragraph before heading/table with paragraph space_before (auto-suppressed by Word at page top).",
                }
            )

        # Check trailing line(s): if the bottommost 1-2 lines are headings with NO body line below
        # AND sit in the bottom ~15% of printable area (bottom <= 22% of page height, i.e. y_bot_frac >= 0.78)
        # AND there are no horizontal table rules below the heading
        last_vl = body_vlines[-1]
        if _is_heading_line(last_vl["text"]):
            # Walk up consecutive trailing heading lines (e.g. "1.2 ..." + "1.2.1 ...")
            first_trailing = last_vl
            if len(body_vlines) >= 2 and _is_heading_line(body_vlines[-2]["text"]):
                first_trailing = body_vlines[-2]

            in_bottom_zone = first_trailing["y_bot_frac"] >= 0.78 or last_vl["y_bot_frac"] >= 0.80
            has_table_below = any(yf > last_vl["y_bot_frac"] + 0.005 for yf in pinfo["hrule_y_fracs"])
            if in_bottom_zone and not has_table_below and pinfo["image_count"] == 0:
                orphan_headings.append(
                    {
                        "pdf_page": pno,
                        "heading": first_trailing["text"][:70],
                        "bottom_pt": first_trailing["bottom"],
                    }
                )
                flagged_pages.append(
                    {
                        "page": pno,
                        "issue": "bottom_orphan_heading",
                        "severity": "error",
                        "detail": (
                            f"Orphan heading '{first_trailing['text'][:55]}' stranded in bottom zone "
                            f"(y={first_trailing['bottom']} pt, {int(first_trailing['y_bot_frac'] * 100)}% down) with no body below."
                        ),
                        "hint": "Enable keep_with_next or add page_break_before on this heading.",
                    }
                )

    # (f) Multi-page table continuation '(ต่อ)', orphan table header & unlabelled tblHeader repeat detection
    for idx in range(1, total_pages):
        prev_p = pages_info[idx - 1]
        cur_p = pages_info[idx]
        pno = cur_p["pdf_page"]
        if pno < body_start_pno:
            continue

        prev_hrules = prev_p["hrule_y_fracs"]
        cur_hrules = cur_p["hrule_y_fracs"]
        if not prev_hrules or len(cur_hrules) < 2:
            continue

        # Skip embedded figure/diagram pages (diagram borders inside PNGs are not Word tables)
        prev_body_lines = page_body_lines_map.get(pno - 1, [])
        cur_body_lines = page_body_lines_map.get(pno, [])
        if prev_p["image_count"] > 0 and any("ภาพที่" in ln for ln in prev_body_lines):
            continue
        if cur_p["image_count"] > 0 and any("ภาพที่" in ln for ln in cur_body_lines):
            continue

        # Previous page ended with a table rule in lower half (y_frac >= 0.45)
        prev_ends_with_table = max(prev_hrules) >= 0.45
        # Current page starts with a table rule near top body (y_frac <= 0.28)
        cur_top_rule = min(cur_hrules)
        cur_starts_with_table = cur_top_rule <= 0.28

        if not (prev_ends_with_table and cur_starts_with_table):
            continue

        top_lines_join = " ".join(cur_body_lines[:3])
        # Skip if page already has '(ต่อ)' or starts a new table/chapter/appendix/bio
        if (
            "(ต่อ)" in top_lines_join
            or "ตารางที่" in top_lines_join
            or re.search(r"^ตาราง\s+\d+", top_lines_join)
            or any(
                (cur_body_lines[0] if cur_body_lines else "").startswith(pref)
                for pref in ("บทที่", "ภาคผนวก", "บรรณานุกรม", "ประวัติผู้จัดทำ", "สารบัญ")
            )
        ):
            continue

        prev_hdr_lim = 0.16 if prev_p["is_landscape"] else 0.13
        cur_hdr_lim = 0.16 if cur_p["is_landscape"] else 0.13
        prev_body_vlines = [
            vl for vl in prev_p["visual_lines"]
            if not (vl["y_top_frac"] < prev_hdr_lim and _is_page_number_token(vl["text"]))
        ]
        cur_body_vlines = [
            vl for vl in cur_p["visual_lines"]
            if not (vl["y_top_frac"] < cur_hdr_lim and _is_page_number_token(vl["text"]))
        ]
        first_text_y = cur_body_vlines[0]["y_top_frac"] if cur_body_vlines else 0.5

        # Check for orphaned table header stranded at bottom of pno-1 (0 data rows below header)
        # AND unlabelled repeated tblHeader at top of pno!
        # Note: Do NOT gate this on cur_top_rule <= first_text_y because thin top borders at y=1.50"
        # may render sub-pixel at scale=0.5 while the header-bottom rule sits cleanly at y_frac <= 0.28.
        cur_head_candidates = [vl["text"] for vl in cur_body_vlines[:4]]
        prev_tail_candidates = [vl["text"] for vl in prev_body_vlines[-4:]]
        is_orphan_hdr = False
        for k in (1, 2, 3, 4):
            if len(prev_tail_candidates) >= k and len(cur_head_candidates) >= k:
                if _header_lines_match(prev_tail_candidates[-k:], cur_head_candidates[:k]):
                    is_orphan_hdr = True
                    break

        # Also check if prev_p has a table caption near its end and ALL text below that caption repeats at top of cur_p
        if not is_orphan_hdr and prev_body_vlines:
            cap_idx = None
            for vi in range(len(prev_body_vlines) - 1, max(-1, len(prev_body_vlines) - 8), -1):
                if TABLE_CAP_START_RE.match(prev_body_vlines[vi]["text"]):
                    cap_idx = vi
                    break
            if cap_idx is not None:
                after_cap = [vl["text"] for vl in prev_body_vlines[cap_idx + 1 :]]
                if 1 <= len(after_cap) <= 4 and cur_head_candidates:
                    if _header_lines_match(after_cap, cur_head_candidates[: len(after_cap)]):
                        is_orphan_hdr = True

        first_snip = (cur_body_lines[0][:50] if cur_body_lines else "")
        if is_orphan_hdr:
            orphan_table_headers.append({"pdf_page": pno - 1, "cont_page": pno, "header_sample": first_snip})
            flagged_pages.append(
                {
                    "page": pno - 1,
                    "issue": "orphan_table_header",
                    "severity": "error",
                    "detail": (
                        f"Orphaned table header row stranded at bottom of p.{pno - 1} with 0 data rows below; "
                        f"header repeats unlabelled at top of p.{pno} ('{first_snip}')."
                    ),
                    "hint": "Ensure ALL paragraphs in <w:tblHeader/> rows have <w:keepNext/> so Word moves the header with row 1.",
                }
            )
            flagged_pages.append(
                {
                    "page": pno,
                    "issue": "unlabelled_table_repeat",
                    "severity": "error",
                    "detail": f"Table header repeats at top of p.{pno} without a 'ตารางที่ X (ต่อ)' caption ('{first_snip}').",
                    "hint": "Fix <w:keepNext/> on table headers or split table cleanly with split_at_rows.",
                }
            )
            continue

        # Check if an earlier header row on prev_p (after a table caption) repeats at top of cur_p without '(ต่อ)'
        is_unlabelled_repeat = False
        if prev_body_vlines and cur_head_candidates:
            for vi, vl in enumerate(prev_body_vlines):
                if TABLE_CAP_START_RE.match(vl["text"]):
                    hdr_slice = [x["text"] for x in prev_body_vlines[vi + 1 : vi + 4]]
                    if hdr_slice and any(
                        _header_lines_match(hdr_slice[:k], cur_head_candidates[:k])
                        for k in range(1, min(len(hdr_slice), len(cur_head_candidates)) + 1)
                    ):
                        is_unlabelled_repeat = True
                        break
        if is_unlabelled_repeat:
            unlabelled_table_repeats.append({"pdf_page": pno, "header_sample": first_snip})
            flagged_pages.append(
                {
                    "page": pno,
                    "issue": "unlabelled_table_repeat",
                    "severity": "error",
                    "detail": f"Table header repeats automatically at top of p.{pno} without a 'ตารางที่ X (ต่อ)' caption ('{first_snip}').",
                    "hint": "Split the table with split_at_rows in YAML so the generator emits 'ตารางที่ X (ต่อ)' above the continuation.",
                }
            )
            continue

        if cur_top_rule <= first_text_y + 0.025:
            missing_table_cont_pages.append(pno)
            flagged_pages.append(
                {
                    "page": pno,
                    "issue": "missing_table_continuation_caption",
                    "severity": "warning",
                    "y_frac": cur_top_rule,
                    "snippet": first_snip,
                    "detail": (
                        f"Table continues from PDF p.{pno - 1} onto p.{pno} without a 'ตารางที่ X (ต่อ)' caption "
                        f"(top rule at {int(cur_top_rule * 100)}%, first line: '{first_snip}')."
                    ),
                    "hint": "Split the table with split_at_rows in YAML so the generator emits 'ตารางที่ X (ต่อ)' above the continuation.",
                }
            )

    # (g) Verify TOC / LOT / LOF page numbers (single-line AND wrapped 2-line entries!)
    toc_entries_checked = 0
    toc_mismatches: list[str] = []
    in_toc_block = False
    toc_entry_re = re.compile(r"^(.+?)\s*(?:\.{2,}\s*|\s+)([ก-ฮ]|\d{1,3})$")
    toc_skip_prefixes = ("สารบัญ", "เรื่อง", "ตารางที่ หน้า", "ภาพที่ หน้า", "หน้า")

    for pinfo in pages_info:
        pno = pinfo["pdf_page"]
        _, body_lines = _split_header_and_body_lines(pinfo["text"])
        if not body_lines:
            continue
        head_join = " ".join(body_lines[:4])
        first_ln = body_lines[0]
        if any(k in head_join for k in ("สารบัญ", "สารบัญตาราง", "สารบัญภาพ")):
            in_toc_block = True
        elif CH1_RE.match(first_ln) or CHAPTER_HEADING_RE.match(first_ln) or first_ln.startswith("1.1 "):
            in_toc_block = False

        if not in_toc_block:
            continue

        pending_prefix = ""
        for ln in body_lines:
            if any(ln.startswith(skip) for skip in toc_skip_prefixes) and not toc_entry_re.match(ln):
                pending_prefix = ""
                continue
            m = toc_entry_re.match(ln)
            if not m:
                # Buffer wrapped first line of a 2-line Thai TOC/LOT/LOF entry
                if len(ln) >= 3 and not _is_page_number_token(ln):
                    pending_prefix = (pending_prefix + " " + ln).strip() if pending_prefix else ln
                continue

            title_part = re.sub(r"(?:\s*\.\s*){2,}$", "", m.group(1)).strip()
            if pending_prefix:
                title_part = f"{pending_prefix} {title_part}".strip()
                pending_prefix = ""
            ref_label = m.group(2).strip()
            if not title_part or len(title_part) < 2 or not _is_page_number_token(ref_label):
                continue
            if title_part in ("เรื่อง", "ตารางที่", "ภาพที่", "ตาราง"):
                continue

            toc_entries_checked += 1
            target_pdf_page = label_to_pdf_page.get(ref_label)
            if target_pdf_page is None:
                toc_mismatches.append(
                    f"TOC entry '{title_part[:35]}' points to '{ref_label}' (page not found in PDF)"
                )
                flagged_pages.append(
                    {
                        "page": pno,
                        "issue": "toc_page_mismatch",
                        "severity": "error",
                        "detail": f"Entry '{title_part[:35]}' points to missing page '{ref_label}'.",
                        "hint": "Re-run Word COM 2-pass update (--update-docx --export-only).",
                    }
                )
                continue

            target_text = re.sub(r"\s+", " ", pdf_page_to_text.get(target_pdf_page, ""))
            anchor_m = re.match(
                r"^((?:บทที่|ภาคผนวก|ตารางที่|ตาราง|ภาพที่)\s*[\dก-ฮ\.]+|\d+\.\d+(?:\.\d+)?)",
                title_part,
            )
            anchor = anchor_m.group(1) if anchor_m else title_part[:14]
            anchor_norm = re.sub(r"\s+", " ", anchor).strip()
            if anchor_norm and anchor_norm not in target_text:
                if anchor_norm.replace(" ", "") not in target_text.replace(" ", ""):
                    toc_mismatches.append(
                        f"TOC/LOT/LOF mismatch: '{title_part[:40]}' lists page '{ref_label}' "
                        f"(PDF p.{target_pdf_page}), but '{anchor_norm}' not found on that page"
                    )
                    flagged_pages.append(
                        {
                            "page": pno,
                            "issue": "toc_page_mismatch",
                            "severity": "error",
                            "detail": f"'{title_part[:35]}' -> '{ref_label}' (PDF p.{target_pdf_page}) missing '{anchor_norm}'.",
                            "hint": "Re-run Word COM 2-pass update (--update-docx --export-only).",
                        }
                    )

    # (h) Verify cached .docx TOC/LOT/LOF PAGEREF entries match actual rendered PDF pages
    cached_toc_mismatches: list[str] = []
    if cached_docx_toc_entries:
        for title_part, ref_label in cached_docx_toc_entries:
            target_pdf_page = label_to_pdf_page.get(ref_label)
            if target_pdf_page is None:
                cached_toc_mismatches.append(
                    f"Cached .docx TOC entry '{title_part[:35]}' -> '{ref_label}' (page not found in rendered PDF)"
                )
                continue
            target_text = re.sub(r"\s+", " ", pdf_page_to_text.get(target_pdf_page, ""))
            anchor_m = re.match(
                r"^((?:บทที่|ภาคผนวก|ตารางที่|ตาราง|ภาพที่)\s*[\dก-ฮ\.]+|\d+\.\d+(?:\.\d+)?)",
                title_part,
            )
            anchor = anchor_m.group(1) if anchor_m else title_part[:14]
            anchor_norm = re.sub(r"\s+", " ", anchor).strip()
            if anchor_norm and anchor_norm not in target_text and anchor_norm.replace(" ", "") not in target_text.replace(" ", ""):
                cached_toc_mismatches.append(
                    f"Cached .docx TOC mismatch: '{title_part[:38]}' caches '{ref_label}' "
                    f"(PDF p.{target_pdf_page}), but '{anchor_norm}' not on that page"
                )

    # Aggregate errors & warnings
    for na4 in non_a4_pages[:10]:
        pdf_errors.append(
            f"PDF p.{na4['pdf_page']}: non-A4 page dimensions {na4['width_pt']}x{na4['height_pt']} pt "
            f"(expected A4 595.3x841.9 pt portrait or 841.9x595.3 pt landscape)."
        )
    if len(non_a4_pages) > 10:
        pdf_errors.append(f"... and {len(non_a4_pages) - 10} more non-A4 page(s).")
    if portrait_only and landscape_pages:
        pdf_errors.append(f"PDF contains landscape page(s) disallowed under --portrait-only: {landscape_pages}")
    if blank_pages:
        pdf_errors.append(f"PDF contains 100% blank page(s): {blank_pages}")
    if broken_field_pages:
        pdf_errors.append(f"PDF contains broken Word field error(s) on page(s): {sorted(set(broken_field_pages))}")
    for olp in orphan_last_pages:
        pdf_errors.append(
            f"PDF p.{olp['pdf_page']}: 1-2 line orphan final page ({olp['body_lines']} line(s), {olp['body_ink_pct']}% ink: '{olp['sample']}')."
        )
    if mid_word_thai_wraps:
        for mw in mid_word_thai_wraps[:10]:
            pdf_errors.append(
                f"PDF p.{mw['pdf_page']}: mid-word Thai wrap ({mw['kind']}): '{mw['sample']}'."
            )
        if len(mid_word_thai_wraps) > 10:
            pdf_errors.append(f"... and {len(mid_word_thai_wraps) - 10} more mid-word Thai wrap(s).")
    for olc in orphan_leading_colons[:10]:
        pdf_errors.append(f"PDF p.{olc['pdf_page']}: orphan leading colon ':' at line start: '{olc['sample']}'.")
    for tmc in table_cell_mid_word_chops[:10]:
        pdf_errors.append(f"PDF p.{tmc['pdf_page']}: table-cell mid-word Thai chop: '{tmc['sample']}'.")
    for stl in stretched_thai_lines_found[:10]:
        pdf_errors.append(
            f"PDF p.{stl['pdf_page']}: over-stretched thaiDistribute line (avg gap {stl['avg_gap_pt']} pt): '{stl['sample']}'."
        )
    if right_margin_overflows:
        for ovr in right_margin_overflows[:10]:
            pdf_errors.append(
                f"PDF p.{ovr['pdf_page']}: horizontal right-margin overflow ({ovr['right_margin_pt']} pt remaining): '{ovr['sample']}'."
            )
        if len(right_margin_overflows) > 10:
            pdf_errors.append(f"... and {len(right_margin_overflows) - 10} more right-margin overflow(s).")
    if left_margin_overflows:
        for lmo in left_margin_overflows[:10]:
            pdf_errors.append(
                f"PDF p.{lmo['pdf_page']}: left-margin overflow (x={lmo['left_pt']} pt): '{lmo['sample']}'."
            )
    if bottom_margin_overflows:
        for bmo in bottom_margin_overflows[:10]:
            pdf_errors.append(
                f"PDF p.{bmo['pdf_page']}: bottom-margin overflow (bottom={bmo['bottom_pt']} pt): '{bmo['sample']}'."
            )
    if image_margin_overflows:
        for imo in image_margin_overflows[:10]:
            pdf_errors.append(
                f"PDF p.{imo['pdf_page']}: image bounding box overflows A4 printable margins ({imo['bbox']})."
            )
    if outer_margin_ink_overflows:
        for omi in outer_margin_ink_overflows[:10]:
            pdf_errors.append(
                f"PDF p.{omi['pdf_page']}: outer-margin ink overflow detected in forbidden A4 margin strip(s): {omi['edges']}."
            )
    for oth in orphan_table_headers:
        pdf_errors.append(
            f"PDF p.{oth['pdf_page']}: orphaned table header row stranded at page bottom (0 data rows; repeats unlabelled on p.{oth['cont_page']}: '{oth['header_sample']}')."
        )
    for utr in unlabelled_table_repeats:
        pdf_errors.append(
            f"PDF p.{utr['pdf_page']}: table header repeats at page top without 'ตารางที่ X (ต่อ)' caption ('{utr['header_sample']}')."
        )
    if stray_top_drop_pages:
        for std in stray_top_drop_pages[:10]:
            pdf_errors.append(
                f"PDF p.{std['pdf_page']}: stray blank spacer drop at page top (y={std['top_in']:.2f}\", expected ~1.50\"): '{std['sample']}'."
            )
        if len(stray_top_drop_pages) > 10:
            pdf_errors.append(f"... and {len(stray_top_drop_pages) - 10} more stray top-drop page(s).")
    for thm in toc_header_margin_issues:
        pdf_errors.append(
            f"PDF p.{thm['pdf_page']}: continuation header '{thm['text']}' intrudes into top margin (y={thm['top_in']:.2f}\", must be >=1.45\")."
        )
    for ov in front_matter_overflows:
        pdf_errors.append(
            f"Front-matter 1-page ceiling violated: {ov['section']} spans {ov['pages']} pages "
            f"(starting PDF p.{ov['start_page']}, max {ov['max_pages']})."
        )
    for oh in orphan_headings:
        pdf_errors.append(
            f"PDF p.{oh['pdf_page']}: bottom-zone orphan heading '{oh['heading']}' (y={oh['bottom_pt']} pt) with no body below."
        )
    if toc_mismatches:
        pdf_errors.extend(toc_mismatches[:15])
        if len(toc_mismatches) > 15:
            pdf_errors.append(f"... and {len(toc_mismatches) - 15} more TOC/LOT/LOF page mismatch(es).")
    if cached_toc_mismatches:
        pdf_errors.extend(cached_toc_mismatches[:15])
        if len(cached_toc_mismatches) > 15:
            pdf_errors.append(f"... and {len(cached_toc_mismatches) - 15} more cached .docx TOC mismatch(es).")

    for sp in sparse_pages:
        pdf_warnings.append(
            f"PDF p.{sp['pdf_page']} is sparse/orphan ({sp['body_lines']} body line(s), "
            f"{sp['body_ink_pct']}% ink) — check for spillover."
        )
    for mp in missing_table_cont_pages:
        pdf_warnings.append(
            f"PDF p.{mp}: table appears to continue across page break without a '(ต่อ)' continuation caption."
        )

    pdf_check = {
        "status": "PASS" if not pdf_errors else "FAIL",
        "file": str(pdf_path),
        "total_pages": total_pages,
        "non_a4_pages": non_a4_pages,
        "landscape_pages": landscape_pages,
        "embedded_fonts": embedded_fonts,
        "authorized_secondary_fonts": authorized_secondary,
        "disallowed_fonts": disallowed_fonts,
        "blank_pages": blank_pages,
        "orphan_last_pages": len(orphan_last_pages),
        "mid_word_thai_wraps": len(mid_word_thai_wraps),
        "orphan_leading_colons": len(orphan_leading_colons),
        "table_cell_mid_word_chops": len(table_cell_mid_word_chops),
        "stretched_thai_lines": len(stretched_thai_lines_found),
        "right_margin_overflows": len(right_margin_overflows),
        "left_margin_overflows": len(left_margin_overflows),
        "bottom_margin_overflows": len(bottom_margin_overflows),
        "image_margin_overflows": len(image_margin_overflows),
        "outer_margin_ink_overflows": len(outer_margin_ink_overflows),
        "orphan_table_headers": orphan_table_headers,
        "unlabelled_table_repeats": unlabelled_table_repeats,
        "stray_top_drop_pages": [x["pdf_page"] for x in stray_top_drop_pages],
        "toc_header_margin_issues": len(toc_header_margin_issues),
        "sparse_pages": len(sparse_pages),
        "front_matter_overflows": len(front_matter_overflows),
        "bottom_orphan_headings": len(orphan_headings),
        "missing_table_continuations": missing_table_cont_pages,
        "broken_field_pages": sorted(set(broken_field_pages)),
        "toc_entries_verified": toc_entries_checked,
        "toc_mismatches": len(toc_mismatches),
        "cached_toc_entries_verified": len(cached_docx_toc_entries or []),
        "cached_toc_mismatches": len(cached_toc_mismatches),
    }
    return pdf_errors, pdf_warnings, flagged_pages, pdf_check


def validate_docx(docx_path: Path, pdf_path: Path | None = None, *, portrait_only: bool = True) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    flagged_pages: list[dict[str, Any]] = []
    checks: dict[str, Any] = {}

    # 1. ZIP & XML Integrity
    if not docx_path.is_file():
        return {
            "file": str(docx_path),
            "passed": False,
            "error_count": 1,
            "warning_count": 0,
            "errors": [f"File not found: {docx_path}"],
            "warnings": [],
            "flagged_pages": [],
            "checks": {},
        }

    if not zipfile.is_zipfile(docx_path):
        return {
            "file": str(docx_path),
            "passed": False,
            "error_count": 1,
            "warning_count": 0,
            "errors": ["File is not a valid ZIP/OOXML archive."],
            "warnings": [],
            "flagged_pages": [],
            "checks": {},
        }

    with zipfile.ZipFile(docx_path, "r") as zf:
        names = set(zf.namelist())
        required_parts = ["[Content_Types].xml", "word/document.xml", "word/styles.xml", "word/settings.xml"]
        missing_parts = [p for p in required_parts if p not in names]
        if missing_parts:
            errors.append(f"Missing required OOXML parts: {missing_parts}")
            return {
                "file": str(docx_path),
                "passed": False,
                "error_count": len(errors),
                "warning_count": 0,
                "errors": errors,
                "warnings": warnings,
                "flagged_pages": [],
                "checks": checks,
            }

        xml_parse_errors = []
        parsed: dict[str, etree._Element] = {}
        for name in names:
            if name.endswith(".xml") or name.endswith(".rels"):
                try:
                    parsed[name] = etree.fromstring(zf.read(name))
                except Exception as exc:
                    xml_parse_errors.append(f"{name}: {exc}")
        if xml_parse_errors:
            errors.append(f"Malformed XML parts: {xml_parse_errors}")
            return {
                "file": str(docx_path),
                "passed": False,
                "error_count": len(errors),
                "warning_count": 0,
                "errors": errors,
                "warnings": warnings,
                "flagged_pages": [],
                "checks": checks,
            }

        doc_xml = parsed["word/document.xml"]
        styles_xml = parsed["word/styles.xml"]
        settings_xml = parsed["word/settings.xml"]
        doc_rels = parsed.get("word/_rels/document.xml.rels")

        rel_map: dict[str, str] = {}
        if doc_rels is not None:
            for rel in doc_rels.findall(f"{{{REL_NS}}}Relationship"):
                rid = rel.get("Id")
                tgt = rel.get("Target")
                if rid and tgt:
                    rel_map[rid] = tgt

        checks["ooxml_integrity"] = {"status": "PASS", "xml_parts_checked": len(parsed)}

        # 2. Page Size (A4 Portrait OR Landscape) & SPVC Margins across ALL sections
        body = doc_xml.find("w:body", namespaces=NS)
        sections = _extract_sections_with_paragraphs(body)
        all_sectprs = doc_xml.xpath(".//w:sectPr", namespaces=NS)
        if len(all_sectprs) != len(sections):
            errors.append(
                f"Detected {len(all_sectprs)} <w:sectPr> elements in document.xml vs {len(sections)} top-level sections."
            )
        if len(sections) < 2:
            errors.append(f"Expected multiple sections (front matter + chapters); found only {len(sections)}.")

        bad_size = []
        bad_margins = []
        landscape_sections = 0
        for idx, sec in enumerate(sections, start=1):
            sectPr = sec["sectPr"]
            pgSz = sectPr.find("w:pgSz", namespaces=NS)
            w = _int_attr(pgSz, "w")
            h = _int_attr(pgSz, "h")
            orient_attr = (pgSz.get(wq("orient")) or "").lower() if pgSz is not None else ""
            code_attr = pgSz.get(wq("code")) if pgSz is not None else None
            is_land = _is_landscape_sectpr(sectPr)
            sec["is_landscape"] = is_land

            if is_land:
                landscape_sections += 1
                if portrait_only:
                    bad_size.append(f"Section {idx} (landscape): disallowed under --portrait-only")
                if w is None or h is None or abs(w - A4_H_DXA) > 40 or abs(h - A4_W_DXA) > 40:
                    bad_size.append(f"Section {idx} (landscape): {w}x{h} dxa (expected Landscape A4 {A4_H_DXA}x{A4_W_DXA})")
                elif orient_attr != "landscape":
                    bad_size.append(f"Section {idx} (landscape): w>h ({w}x{h}) missing explicit w:orient='landscape'")
            else:
                if w is None or h is None or abs(w - A4_W_DXA) > 40 or abs(h - A4_H_DXA) > 40:
                    bad_size.append(f"Section {idx}: {w}x{h} dxa (expected A4 {A4_W_DXA}x{A4_H_DXA})")
                elif orient_attr == "landscape":
                    bad_size.append(f"Section {idx} (portrait): has contradictory w:orient='landscape' with w={w}, h={h}")

            if pgSz is not None and code_attr != "9":
                bad_size.append(
                    f"Section {idx}: <w:pgSz> missing ISO A4 w:code='9' (got {code_attr!r}; prevents printer-driver Letter remap)"
                )

            pgMar = sectPr.find("w:pgMar", namespaces=NS)
            mt = _int_attr(pgMar, "top")
            ml = _int_attr(pgMar, "left")
            mr = _int_attr(pgMar, "right")
            mb = _int_attr(pgMar, "bottom")
            mh = _int_attr(pgMar, "header")
            if is_land:
                ml_ok = ml is not None and (abs(ml - 1440) <= 25 or abs(ml - 2160) <= 25)
                if (
                    mt is None or abs(mt - MARGIN_TOP_DXA) > 25
                    or not ml_ok
                    or mr is None or abs(mr - MARGIN_RIGHT_DXA) > 25
                    or mb is None or abs(mb - MARGIN_BOTTOM_DXA) > 25
                ):
                    bad_margins.append(f"Section {idx} (landscape): T={mt} L={ml} R={mr} B={mb} H={mh}")
                elif mh is not None and abs(mh - HEADER_DIST_DXA) > 50:
                    warnings.append(f"Section {idx} (landscape): header distance is {mh} dxa (expected ~{HEADER_DIST_DXA} dxa / 1.0 in)")
            else:
                if (
                    mt is None or abs(mt - MARGIN_TOP_DXA) > 25
                    or ml is None or abs(ml - MARGIN_LEFT_DXA) > 25
                    or mr is None or abs(mr - MARGIN_RIGHT_DXA) > 25
                    or mb is None or abs(mb - MARGIN_BOTTOM_DXA) > 25
                ):
                    bad_margins.append(f"Section {idx}: T={mt} L={ml} R={mr} B={mb} H={mh}")
                elif mh is not None and abs(mh - HEADER_DIST_DXA) > 50:
                    warnings.append(f"Section {idx}: header distance is {mh} dxa (expected ~{HEADER_DIST_DXA} dxa / 1.0 in)")

        if bad_size:
            errors.append("Non-A4 sections: " + "; ".join(bad_size))
        if bad_margins:
            errors.append("Non-SPVC margins: " + "; ".join(bad_margins))

        checks["page_layout"] = {
            "status": "PASS" if (not bad_size and not bad_margins) else "FAIL",
            "section_count": len(sections),
            "landscape_sections": landscape_sections,
            "a4_errors": len(bad_size),
            "margin_errors": len(bad_margins),
        }

        # 3. Typography: styles.xml deep audit + document.xml runs, pPr/rPr, table paragraphs, lineRule="auto"
        default_rpr = styles_xml.find(".//w:docDefaults/w:rPrDefault/w:rPr", namespaces=NS)
        default_rfonts = default_rpr.find("w:rFonts", namespaces=NS) if default_rpr is not None else None
        primary_font = default_rfonts.get(wq("cs")) if default_rfonts is not None else None
        primary_sz = _int_attr(default_rpr.find("w:szCs", namespaces=NS) if default_rpr is not None else None, "val")
        if primary_sz is None and default_rpr is not None:
            primary_sz = _int_attr(default_rpr.find("w:sz", namespaces=NS), "val")
        primary_sz = primary_sz or 32  # default 16 pt

        if not primary_font:
            errors.append("styles.xml docDefaults missing w:rFonts/@w:cs (Thai complex-script font).")

        primary_font_key = _normalize_font_key(primary_font) if primary_font else ""
        fonts_found: set[str] = set()
        if primary_font:
            fonts_found.add(primary_font)

        style_issues: list[str] = []
        heading_style_bcs_issues: list[str] = []
        audited_style_ids = ("Normal", "Heading1", "Heading2", "Heading3", "TOC1", "TOC2", "TOC3", "TableofFigures", "Header", "Footer")

        for sid in audited_style_ids:
            st = styles_xml.find(f".//w:style[@w:styleId='{sid}']", namespaces=NS)
            if st is None:
                continue

            if sid in ("TOC1", "TOC2", "TOC3", "TableofFigures") and st.find("w:autoRedefine", namespaces=NS) is not None:
                style_issues.append(f"styles.xml {sid} has <w:autoRedefine/> (risk of Normal.dotm font overwrite)")

            srpr = st.find("w:rPr", namespaces=NS)
            if srpr is not None:
                srf = srpr.find("w:rFonts", namespaces=NS)
                if srf is not None:
                    for slot in ("ascii", "hAnsi", "cs", "eastAsia"):
                        fv = srf.get(wq(slot))
                        if fv:
                            fonts_found.add(fv)
                            if primary_font_key and _normalize_font_key(fv) != primary_font_key:
                                style_issues.append(f"styles.xml {sid} sets non-target font w:{slot}='{fv}' (expected '{primary_font}')")
                    for ta in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme"):
                        if srf.get(wq(ta)):
                            style_issues.append(f"styles.xml {sid} has theme font attribute w:{ta}='{srf.get(wq(ta))}'")

                if sid in ("Normal", "TOC1", "TOC2", "TOC3", "TableofFigures", "Header", "Footer"):
                    for sz_tag in ("sz", "szCs"):
                        sv = _int_attr(srpr.find(f"w:{sz_tag}", namespaces=NS), "val")
                        if sv is not None and sv != primary_sz:
                            style_issues.append(
                                f"styles.xml {sid} has wrong size w:{sz_tag}={sv/2:.1f}pt (expected {primary_sz/2:.1f}pt)"
                            )

                if sid in ("Heading1", "Heading2", "Heading3"):
                    if not _is_enabled_bool_el(srpr.find("w:b", namespaces=NS)) or not _is_enabled_bool_el(srpr.find("w:bCs", namespaces=NS)):
                        heading_style_bcs_issues.append(sid)
            elif sid in ("Heading1", "Heading2", "Heading3"):
                heading_style_bcs_issues.append(sid)

            spPr = st.find("w:pPr", namespaces=NS)
            if spPr is not None:
                ssp = spPr.find("w:spacing", namespaces=NS)
                if ssp is not None:
                    sb = _int_attr(ssp, "before") or 0
                    sa = _int_attr(ssp, "after") or 0
                    if sb > 0 or sa > 0:
                        style_issues.append(f"styles.xml {sid} has non-zero spacing (before={sb}, after={sa} dxa; expected 0)")

        if heading_style_bcs_issues:
            errors.append(f"Heading style(s) missing w:b + w:bCs: {heading_style_bcs_issues}")
        if style_issues:
            errors.extend(style_issues)

        runs_total = 0
        runs_missing_cs = 0
        runs_missing_szcs = 0
        runs_missing_bcs = 0
        runs_with_theme_override = 0
        runs_non_target_font = 0
        has_code_blocks = False
        omml_equation_count = len(doc_xml.xpath(".//m:oMath", namespaces=NS))
        has_math_blocks = omml_equation_count > 0

        for r in doc_xml.xpath(".//w:r", namespaces=NS):
            has_text = bool(r.xpath("./w:t", namespaces=NS))
            if not has_text:
                continue
            runs_total += 1
            rPr = r.find("w:rPr", namespaces=NS)
            if rPr is None:
                continue
            in_code = _is_in_code_context(r)
            in_math = _is_in_math_context(r)
            if in_code:
                has_code_blocks = True
            rf = rPr.find("w:rFonts", namespaces=NS)
            if rf is not None:
                cs_font = rf.get(wq("cs"))
                ascii_font = rf.get(wq("ascii"))
                for slot in ("ascii", "hAnsi", "cs", "eastAsia"):
                    fv = rf.get(wq(slot))
                    if fv:
                        fonts_found.add(fv)
                        fkey = _normalize_font_key(fv)
                        if primary_font_key and fkey != primary_font_key:
                            if in_code and fkey in ALLOWED_CODE_FONT_KEYS:
                                continue
                            if in_math and fkey in ALLOWED_MATH_FONT_KEYS:
                                continue
                            runs_non_target_font += 1
                if not cs_font and ascii_font:
                    runs_missing_cs += 1
                if any(rf.get(wq(ta)) for ta in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme")):
                    runs_with_theme_override += 1
            sz = rPr.find("w:sz", namespaces=NS)
            szCs = rPr.find("w:szCs", namespaces=NS)
            if sz is not None and szCs is None:
                runs_missing_szcs += 1
            b_el = rPr.find("w:b", namespaces=NS)
            bcs_el = rPr.find("w:bCs", namespaces=NS)
            if _is_enabled_bool_el(b_el) and not _is_enabled_bool_el(bcs_el):
                runs_missing_bcs += 1

        # Inspect w:pPr/w:rPr/w:rFonts for theme font leaks & non-target fonts
        ppr_theme_leaks = 0
        ppr_non_target_fonts = 0
        for ppr_rf in doc_xml.xpath(".//w:pPr/w:rPr/w:rFonts", namespaces=NS):
            in_code = _is_in_code_context(ppr_rf)
            if any(ppr_rf.get(wq(ta)) for ta in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme")):
                ppr_theme_leaks += 1
            for slot in ("ascii", "hAnsi", "cs", "eastAsia"):
                fv = ppr_rf.get(wq(slot))
                if fv:
                    fonts_found.add(fv)
                    fkey = _normalize_font_key(fv)
                    if primary_font_key and fkey != primary_font_key:
                        if in_code and fkey in ALLOWED_CODE_FONT_KEYS:
                            continue
                        ppr_non_target_fonts += 1

        # Inspect word/header*.xml & word/footer*.xml for theme/non-target font leaks
        hf_font_leaks = 0
        for part_name, part_el in parsed.items():
            if not (part_name.startswith(("word/header", "word/footer")) and part_name.endswith(".xml")):
                continue
            for rf in part_el.xpath(".//w:rPr/w:rFonts", namespaces=NS):
                if any(rf.get(wq(ta)) for ta in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme")):
                    hf_font_leaks += 1
                    continue
                for slot in ("ascii", "hAnsi", "cs", "eastAsia"):
                    fv = rf.get(wq(slot))
                    if fv and primary_font_key and _normalize_font_key(fv) != primary_font_key:
                        hf_font_leaks += 1
                        break

        # Inspect populated TOC/LOT/LOF runs in document.xml for wrong font sizes (e.g. 20 pt Angsana/Normal.dotm leak)
        toc_wrong_size_runs = 0
        cached_docx_toc_entries: list[tuple[str, str]] = []
        toc_style_ids = {"TOC1", "TOC2", "TOC3", "TableofFigures"}
        for p in doc_xml.xpath(".//w:body/w:p", namespaces=NS):
            pStyle = p.find("./w:pPr/w:pStyle", namespaces=NS)
            sid = pStyle.get(wq("val")) if pStyle is not None else ""
            if sid not in toc_style_ids:
                continue
            for r in p.xpath(".//w:r[w:t]", namespaces=NS):
                rPr = r.find("w:rPr", namespaces=NS)
                if rPr is None:
                    continue
                for sz_tag in ("sz", "szCs"):
                    sv = _int_attr(rPr.find(f"w:{sz_tag}", namespaces=NS), "val")
                    if sv is not None and sv != primary_sz:
                        toc_wrong_size_runs += 1
                        break
            # Preserve <w:tab/> as '\t' so Word-updated TOC/LOT/LOF entries keep title & page label separated
            t_tag = wq("t")
            tab_tag = wq("tab")
            ptxt = "".join(
                "\t" if el.tag == tab_tag else (el.text or "")
                for el in p.iter()
                if el.tag in (t_tag, tab_tag)
            ).replace("\u200b", "").strip()
            if ptxt and not ptxt.startswith("["):
                m_toc = re.match(r"^(.+?)\s+([ก-ฮ]|\d{1,3})$", ptxt)
                if m_toc:
                    t_clean = re.sub(r"(?:\s*\.\s*){2,}$", "", m_toc.group(1)).strip()
                    lbl_clean = m_toc.group(2).strip()
                    if t_clean and _is_page_number_token(lbl_clean):
                        cached_docx_toc_entries.append((t_clean, lbl_clean))

        if hf_font_leaks > 0:
            errors.append(f"{hf_font_leaks} header/footer font declaration(s) leak theme or non-target fonts (expected '{primary_font}').")
        if toc_wrong_size_runs > 0:
            errors.append(f"{toc_wrong_size_runs} TOC/LOT/LOF text run(s) have wrong font size (expected {primary_sz/2:.1f} pt).")

        # Check No Spacing + lineRule="auto" across BOTH body paragraphs AND table-cell paragraphs
        non_zero_spacing_paras = 0
        table_non_zero_spacing_paras = 0
        toc_non_zero_spacing_paras = 0
        non_single_auto_line_paras = 0
        thai_distribute_paras = 0

        def _audit_para_spacing(p, is_table_cell: bool) -> None:
            nonlocal non_zero_spacing_paras, table_non_zero_spacing_paras
            nonlocal toc_non_zero_spacing_paras, non_single_auto_line_paras, thai_distribute_paras
            pPr = p.find("w:pPr", namespaces=NS)
            if pPr is None:
                return
            pStyle = pPr.find("w:pStyle", namespaces=NS)
            sid = pStyle.get(wq("val")) if pStyle is not None else "Normal"
            jc = pPr.find("w:jc", namespaces=NS)
            if not is_table_cell and jc is not None and jc.get(wq("val")) == "thaiDistribute":
                thai_distribute_paras += 1
            sp = pPr.find("w:spacing", namespaces=NS)
            if sp is None:
                return
            before_v = _int_attr(sp, "before") or 0
            after_v = _int_attr(sp, "after") or 0
            line_rule = sp.get(wq("lineRule"))
            line_v = _int_attr(sp, "line")
            # Skip intentional 0.5-in exact top spacer (720 dxa)
            if not is_table_cell and line_rule == "exact" and line_v is not None and abs(line_v - 720) <= 20:
                return
            # Allow intentional Word-suppressed space_before (after==0, <=480 dxa) on structural headings/captions/figures
            # used to prevent stray blank paragraphs at page top
            is_structural_before = (
                not is_table_cell
                and before_v > 0
                and before_v <= 480
                and after_v == 0
                and (
                    sid in ("Heading1", "Heading2", "Heading3", "SPVCTableCaption", "SPVCFigureCaption")
                    or bool(p.xpath(".//w:drawing", namespaces=NS))
                )
            )
            if (before_v > 0 or after_v > 0) and not is_structural_before:
                if sid.startswith("TOC") or sid == "TableofFigures":
                    toc_non_zero_spacing_paras += 1
                elif is_table_cell:
                    table_non_zero_spacing_paras += 1
                else:
                    non_zero_spacing_paras += 1
            # Detect non-single auto line spacing (e.g., 1.15x=276, 1.5x=360, 2.0x=480; single=240)
            if line_v is not None and (line_rule in (None, "auto")) and line_v > 250:
                non_single_auto_line_paras += 1

        for p in doc_xml.xpath(".//w:body/w:p", namespaces=NS):
            _audit_para_spacing(p, is_table_cell=False)
        for p in doc_xml.xpath(".//w:tbl//w:p", namespaces=NS):
            _audit_para_spacing(p, is_table_cell=True)

        # Forbidden fallback symbols (✓ etc.)
        all_doc_text = "\n".join(doc_xml.xpath(".//w:t/text()", namespaces=NS)).replace("\u200b", "")
        symbol_hits: list[str] = []
        for sym, reason in FORBIDDEN_SYMBOLS.items():
            cnt = all_doc_text.count(sym)
            if cnt > 0:
                symbol_hits.append(f"U+{ord(sym):04X} x{cnt}: {reason}")
        emoji_matches = sorted(set(EMOJI_RE.findall(all_doc_text)))
        if emoji_matches:
            symbol_hits.append(f"Emoji character(s) found ({len(emoji_matches)} unique) -> triggers fallback font")

        if runs_missing_cs > 0:
            errors.append(f"{runs_missing_cs} text run(s) set w:ascii without w:cs (Complex Script Thai font).")
        if runs_missing_szcs > 0:
            errors.append(f"{runs_missing_szcs} text run(s) set w:sz without w:szCs (Thai font size mismatch risk).")
        if runs_missing_bcs > 0:
            errors.append(f"{runs_missing_bcs} bold text run(s) set w:b without w:bCs (Thai complex-script bold missing).")
        if runs_with_theme_override > 0:
            errors.append(f"{runs_with_theme_override} text run(s) retain Word theme font attributes (*Theme).")
        if runs_non_target_font > 0:
            errors.append(f"{runs_non_target_font} text run font slot(s) use a non-target font (expected '{primary_font}').")
        if ppr_theme_leaks > 0:
            errors.append(f"{ppr_theme_leaks} paragraph mark(s) (w:pPr/w:rPr/w:rFonts) leak Word theme font attributes (*Theme).")
        if ppr_non_target_fonts > 0:
            errors.append(f"{ppr_non_target_fonts} paragraph mark font slot(s) use a non-target font (expected '{primary_font}').")
        if toc_non_zero_spacing_paras > 0:
            errors.append(f"{toc_non_zero_spacing_paras} TOC/LOT/LOF paragraph(s) have non-zero before/after spacing.")
        if symbol_hits:
            errors.append("Forbidden fallback symbol(s) detected: " + "; ".join(symbol_hits))
        if non_zero_spacing_paras > 0:
            warnings.append(f"{non_zero_spacing_paras} body paragraph(s) have non-zero before/after spacing (No Spacing recommended).")
        if table_non_zero_spacing_paras > 0:
            warnings.append(f"{table_non_zero_spacing_paras} table-cell paragraph(s) have non-zero before/after spacing (No Spacing recommended).")
        if non_single_auto_line_paras > 0:
            warnings.append(f"{non_single_auto_line_paras} paragraph(s) use lineRule='auto' > 1.0x (>250 dxa; SPVC requires single spacing / No Spacing).")

        checks["typography"] = {
            "status": "PASS" if (
                primary_font
                and not heading_style_bcs_issues
                and not style_issues
                and runs_missing_cs == 0
                and runs_missing_szcs == 0
                and runs_missing_bcs == 0
                and runs_with_theme_override == 0
                and runs_non_target_font == 0
                and ppr_theme_leaks == 0
                and ppr_non_target_fonts == 0
                and hf_font_leaks == 0
                and toc_wrong_size_runs == 0
                and toc_non_zero_spacing_paras == 0
                and not symbol_hits
            ) else "FAIL",
            "primary_cs_font": primary_font,
            "fonts_observed": sorted(fonts_found),
            "text_runs_checked": runs_total,
            "style_issues": len(style_issues),
            "ppr_theme_leaks": ppr_theme_leaks,
            "hf_font_leaks": hf_font_leaks,
            "toc_wrong_size_runs": toc_wrong_size_runs,
            "forbidden_symbols": len(symbol_hits),
            "runs_missing_cs": runs_missing_cs,
            "runs_missing_szcs": runs_missing_szcs,
            "runs_missing_bcs": runs_missing_bcs,
            "thai_distribute_paragraphs": thai_distribute_paras,
            "non_zero_spacing_paragraphs": non_zero_spacing_paras,
            "table_non_zero_spacing_paragraphs": table_non_zero_spacing_paras,
            "non_single_auto_line_paragraphs": non_single_auto_line_paras,
        }

        # 4. Opening Sections, 2.0-in Top Spacer, Different First Page Header, Thai Front Matter & Arabic Ch.1
        ch1_found = False
        ch1_arabic_start_ok = False
        thai_front_sections = 0
        opening_sections_checked = 0
        opening_header_issues = []
        opening_spacer_issues = []
        has_ack_section = False
        ack_has_signoff = False

        for idx, sec in enumerate(sections, start=1):
            non_empty_texts = [_para_text(p) for p in sec["paragraphs"] if _para_text(p)]
            first_text = non_empty_texts[0] if non_empty_texts else ""
            is_opening = any(first_text.startswith(pref) for pref in OPENING_PREFIXES)
            is_chapter = bool(CHAPTER_HEADING_RE.match(first_text))
            is_ch1 = bool(CH1_RE.match(first_text))

            # First page (Cover / Section 1): must also have exact 0.5-in (720 dxa) top spacer -> 2.0 in from top
            if idx == 1 and not is_opening:
                p0_first = sec["paragraphs"][0] if sec["paragraphs"] else None
                sp_first = p0_first.find("./w:pPr/w:spacing", namespaces=NS) if p0_first is not None else None
                lv_first = _int_attr(sp_first, "line")
                lr_first = sp_first.get(wq("lineRule")) if sp_first is not None else None
                if not (lr_first == "exact" and lv_first is not None and abs(lv_first - 720) <= 20):
                    opening_spacer_issues.append(
                        f"Section 1 (First page / Cover): missing exact 0.5-in (720 dxa) top spacer for 2.0-in top spacing"
                    )

            pgNumType = sec["sectPr"].find("w:pgNumType", namespaces=NS)
            if pgNumType is not None and pgNumType.get(wq("fmt")) == "thaiLetters":
                thai_front_sections += 1

            if first_text.startswith("ใบรับรองโครงงาน") or first_text.startswith("หน้าอนุมัติ"):
                # Verify a blank/spacer paragraph separates the approval signature table from 'วันที่อนุมัติ'
                body_children = list(body)
                for ci, ch_el in enumerate(body_children):
                    if etree.QName(ch_el.tag).localname == "p" and "วันที่อนุมัติ" in _para_text(ch_el):
                        if ci > 0 and etree.QName(body_children[ci - 1].tag).localname == "tbl":
                            warnings.append("Approval page missing blank spacer line above 'วันที่อนุมัติ'.")
                        break

            if first_text.startswith("กิตติกรรมประกาศ"):
                has_ack_section = True
                # Accept BOTH group ('คณะผู้จัดทำ') AND solo student ('ผู้จัดทำ') sign-off
                tail_lines = non_empty_texts[1:][-5:] if len(non_empty_texts) >= 2 else []
                ack_has_signoff = any(
                    ("คณะผู้จัดทำ" in ln or "ผู้จัดทำ" in ln) and len(ln.strip()) <= 60
                    for ln in tail_lines
                )

            if is_opening:
                opening_sections_checked += 1
                sectPr = sec["sectPr"]

                if sectPr.find("w:titlePg", namespaces=NS) is None:
                    opening_header_issues.append(f"Section {idx} ({first_text[:25]}): missing <w:titlePg/> (first page header not hidden)")

                hdr_refs = sectPr.findall("w:headerReference", namespaces=NS)
                has_default_page_field = False
                for href in hdr_refs:
                    htype = href.get(wq("type"))
                    rid = href.get(f"{{{R_NS}}}id")
                    target = rel_map.get(rid, "")
                    hdr_part = f"word/{target.lstrip('/')}" if not target.startswith("word/") else target
                    hdr_el = parsed.get(hdr_part)
                    if hdr_el is None:
                        continue
                    hdr_text = "".join(hdr_el.xpath(".//w:t/text()", namespaces=NS)).strip()
                    hdr_instr = " ".join(hdr_el.xpath(".//w:instrText/text()", namespaces=NS)).upper()
                    if htype == "first" and (hdr_text or "PAGE" in hdr_instr):
                        opening_header_issues.append(f"Section {idx} ({first_text[:25]}): first-page header is not empty")
                    if htype == "default" and "PAGE" in hdr_instr:
                        has_default_page_field = True
                if not has_default_page_field:
                    opening_header_issues.append(f"Section {idx} ({first_text[:25]}): default header missing PAGE field")

                p0 = sec["paragraphs"][0] if sec["paragraphs"] else None
                sp = p0.find("./w:pPr/w:spacing", namespaces=NS) if p0 is not None else None
                line_val = _int_attr(sp, "line")
                line_rule = sp.get(wq("lineRule")) if sp is not None else None
                if not (line_rule == "exact" and line_val is not None and abs(line_val - 720) <= 20):
                    opening_spacer_issues.append(f"Section {idx} ({first_text[:25]}): missing exact 0.5-in (720 dxa) top spacer")

                # Every 'บทที่ ...' opening page must have exact 2 blank lines ('สองเคาะ') after the chapter heading
                if is_chapter:
                    sec_ps = sec["paragraphs"]
                    h_idx = next((pi for pi, pe in enumerate(sec_ps) if _para_text(pe)), None)
                    if h_idx is not None:
                        blank_after = 0
                        for pe in sec_ps[h_idx + 1 :]:
                            if _para_text(pe) or pe.xpath(".//w:drawing", namespaces=NS):
                                break
                            blank_after += 1
                        if blank_after < 2:
                            opening_spacer_issues.append(
                                f"Section {idx} ({first_text[:25]}): expected 2 blank lines ('สองเคาะ') after chapter heading, found {blank_after}"
                            )

            if is_ch1:
                ch1_found = True
                start_val = pgNumType.get(wq("start")) if pgNumType is not None else None
                fmt_val = pgNumType.get(wq("fmt")) if pgNumType is not None else "decimal"
                if start_val == "1" and (fmt_val in (None, "decimal")):
                    ch1_arabic_start_ok = True
                else:
                    errors.append(f"Chapter 1 (Section {idx}) page numbering must start at Arabic 1; got fmt={fmt_val}, start={start_val}")

        # Check L2 subheadings (X.Y.Z ...) have proper left indent (>= 650 dxa / ~0.45 in) in body chapters
        style_left_ind_cache: dict[str, int] = {}
        for st in styles_xml.findall("w:style", namespaces=NS):
            s_id = st.get(wq("styleId")) or ""
            st_ind = st.find("./w:pPr/w:ind", namespaces=NS)
            if s_id and st_ind is not None:
                lv = _int_attr(st_ind, "left")
                if lv is None:
                    lv = _int_attr(st_ind, "start")
                if lv is not None:
                    style_left_ind_cache[s_id] = lv

        l2_subheadings_checked = 0
        l2_indent_issues: list[str] = []
        in_body_for_l2 = False
        for sec in sections:
            sec_texts = [_para_text(p) for p in sec["paragraphs"] if _para_text(p)]
            first_t = sec_texts[0] if sec_texts else ""
            if first_t.startswith("บทที่ "):
                in_body_for_l2 = True
            elif first_t.startswith(("บรรณานุกรม", "ภาคผนวก", "ประวัติผู้จัดทำ")):
                in_body_for_l2 = False
            if not in_body_for_l2:
                continue
            for p in sec["paragraphs"]:
                ptxt = _para_text(p)
                if not ptxt or not L2_SUBHEADING_RE.match(ptxt):
                    continue
                pPr = p.find("w:pPr", namespaces=NS)
                pStyle = pPr.find("w:pStyle", namespaces=NS) if pPr is not None else None
                sid = pStyle.get(wq("val")) if pStyle is not None else "Normal"
                if sid in toc_style_ids:
                    continue
                l2_subheadings_checked += 1
                p_ind = pPr.find("w:ind", namespaces=NS) if pPr is not None else None
                left_dxa = _int_attr(p_ind, "left") if p_ind is not None else None
                if left_dxa is None and p_ind is not None:
                    left_dxa = _int_attr(p_ind, "start")
                if left_dxa is None:
                    left_dxa = style_left_ind_cache.get(sid, 0)
                if left_dxa < 650:
                    l2_indent_issues.append(
                        f"L2 subheading '{ptxt[:45]}' has left indent {left_dxa} dxa ({left_dxa / 1440.0:.2f}\"; expected >=650 dxa / 0.50\")"
                    )

        if l2_indent_issues:
            errors.extend(l2_indent_issues[:10])
            if len(l2_indent_issues) > 10:
                errors.append(f"... and {len(l2_indent_issues) - 10} more L2 subheading indent error(s).")

        if not ch1_found:
            errors.append("Chapter 1 ('บทที่ 1') section not found in document.")
        if opening_header_issues:
            errors.extend(opening_header_issues)
        if opening_spacer_issues:
            errors.extend(opening_spacer_issues)
        if has_ack_section and not ack_has_signoff:
            errors.append("Acknowledgement ('กิตติกรรมประกาศ') is missing 'คณะผู้จัดทำ' or 'ผู้จัดทำ' sign-off.")

        checks["sections_and_pagination"] = {
            "status": "PASS" if (
                ch1_found
                and ch1_arabic_start_ok
                and not opening_header_issues
                and not opening_spacer_issues
                and not l2_indent_issues
                and (not has_ack_section or ack_has_signoff)
            ) else "FAIL",
            "opening_sections_checked": opening_sections_checked,
            "thai_letter_front_sections": thai_front_sections,
            "chapter1_arabic_start_1": ch1_arabic_start_ok,
            "ack_signoff_present": ack_has_signoff if has_ack_section else None,
            "l2_subheadings_checked": l2_subheadings_checked,
            "l2_indent_issues": len(l2_indent_issues),
        }

        # 5. Unconditional w:updateFields & Style-Level TOC Dot Leaders
        uf = settings_xml.find("w:updateFields", namespaces=NS)
        update_fields_ok = uf is not None and uf.get(wq("val")) in ("true", "1")

        instrs = [t.strip() for t in doc_xml.xpath(".//w:instrText/text()", namespaces=NS) if t.strip()]
        instrs.extend(
            (el.get(wq("instr")) or "").strip()
            for el in doc_xml.xpath(".//w:fldSimple", namespaces=NS)
            if (el.get(wq("instr")) or "").strip()
        )
        has_toc = any("TOC" in i and "\\o" in i for i in instrs)
        has_lot = any("TOC" in i and ("SPVC Table Caption" in i or '\\c "Table"' in i) for i in instrs)
        has_lof = any("TOC" in i and ("SPVC Figure Caption" in i or '\\c "Figure"' in i) for i in instrs)
        has_pageref = any("PAGEREF" in i.upper() for i in instrs)

        toc_dot_leader_missing = []
        for sid in ("TOC1", "TOC2", "TOC3", "TableofFigures"):
            st = styles_xml.find(f".//w:style[@w:styleId='{sid}']", namespaces=NS)
            if st is None:
                toc_dot_leader_missing.append(f"{sid}(missing)")
                continue
            tabs = st.xpath("./w:pPr/w:tabs/w:tab[@w:val='right' and @w:leader='dot']", namespaces=NS)
            if not tabs:
                toc_dot_leader_missing.append(sid)

        toc_dot_leader_ok = len(toc_dot_leader_missing) == 0
        auto_fields_ok = update_fields_ok and toc_dot_leader_ok

        if not update_fields_ok:
            errors.append(
                "word/settings.xml missing <w:updateFields w:val='true'/> (required unconditionally, including post-Word-COM)."
            )
        if not toc_dot_leader_ok:
            errors.append(f"styles.xml TOC/TOF style(s) missing right dot-leader tab stop: {toc_dot_leader_missing}")

        if not has_toc:
            warnings.append("No automatic TOC field (TOC \\o ...) found (may be disabled in settings).")
        if not has_lot:
            warnings.append("No automatic List of Tables field found (may be disabled in settings).")
        if not has_lof:
            warnings.append("No automatic List of Figures field found (may be disabled in settings).")

        checks["auto_fields"] = {
            "status": "PASS" if auto_fields_ok else "FAIL",
            "update_fields_on_open": update_fields_ok,
            "populated_toc_pagerefs": has_pageref,
            "toc_dot_leader_styles_ok": toc_dot_leader_ok,
            "has_toc_field": has_toc,
            "has_lot_field": has_lot,
            "has_lof_field": has_lof,
        }

        # 6. Draft Markers in Headings & Body Author-Year Citation Check
        draft_heading_hits: list[str] = []
        for p in doc_xml.xpath(".//w:body/w:p", namespaces=NS):
            pStyle = p.find("./w:pPr/w:pStyle", namespaces=NS)
            sid = pStyle.get(wq("val")) if pStyle is not None else ""
            if sid in ("Heading1", "Heading2", "Heading3"):
                txt = _para_text(p)
                if DRAFT_MARKER_RE.search(txt):
                    draft_heading_hits.append(f"[{sid}] '{txt[:60]}'")

        if draft_heading_hits:
            errors.append("Draft/template marker(s) found in headings: " + "; ".join(draft_heading_hits))

        body_chapter_texts: list[str] = []
        bib_entries_texts: list[str] = []
        in_body_chapters = False
        for sec in sections:
            texts = [_para_text(p) for p in sec["paragraphs"] if _para_text(p)]
            first_t = texts[0] if texts else ""
            if first_t.startswith("บทที่ "):
                in_body_chapters = True
            elif first_t.startswith(("บรรณานุกรม", "ภาคผนวก", "ประวัติผู้จัดทำ")):
                in_body_chapters = False
            if in_body_chapters:
                body_chapter_texts.extend(texts)
            elif first_t.startswith("บรรณานุกรม"):
                bib_entries_texts.extend(texts[1:])
        body_joined = "\n".join(body_chapter_texts)
        body_lower = body_joined.lower()
        citation_count = 0
        for pat in CITATION_PATTERNS:
            citation_count += len(pat.findall(body_joined))
        if body_chapter_texts and citation_count == 0:
            warnings.append(
                "Body chapters (บทที่ 1-5) contain 0 OVEC Author-Year in-text citations (e.g., '(ผู้แต่ง. 2566 : 12)')."
            )

        unreferenced_bib: list[str] = []
        if body_chapter_texts and bib_entries_texts:
            for entry_txt in bib_entries_texts:
                if entry_txt.startswith("[") or entry_txt.startswith("___"):
                    continue
                author_seg = entry_txt.split(".", 1)[0].strip()
                cands: list[str] = []
                if "," in author_seg:
                    cands.append(author_seg.split(",", 1)[0].strip())
                else:
                    cands.append(author_seg)
                    toks = [t.strip() for t in re.split(r"[\s/]+", author_seg) if len(t.strip()) >= 3]
                    if toks:
                        cands.append(toks[0])
                for ac in re.findall(r"\b(?:ISO(?:/IEC)?\s*\d+|NIST|SQLite|Python|Pytest|FPDF2?|OpenPyXL|CustomTkinter|PDPA)\b", entry_txt, re.IGNORECASE):
                    cands.append(ac.strip())
                if "อาชีวศึกษา" in author_seg:
                    cands.extend(["อาชีวศึกษา", "สอศ."])
                if "คุ้มครองข้อมูลส่วนบุคคล" in author_seg:
                    cands.extend(["คุ้มครองข้อมูลส่วนบุคคล", "PDPA"])
                if not any(c.lower() in body_lower for c in cands if len(c) >= 3):
                    unreferenced_bib.append(author_seg[:45])
            if unreferenced_bib:
                warnings.append(
                    f"{len(unreferenced_bib)} bibliography entry(ies) not clearly cited in chapters 1-5: {unreferenced_bib[:8]}"
                )

        # Check native OMML equation presence if Ch. 3.6 mentions statistical formulas (S.D. / IOC)
        ch3_mentions_stats = (
            ("3.6" in body_joined or "สถิติที่ใช้ในการวิเคราะห์" in body_joined)
            and ("S.D." in body_joined or "IOC" in body_joined)
        )
        if ch3_mentions_stats and omml_equation_count == 0:
            warnings.append(
                "Ch. 3.6 references statistical formulas (S.D./IOC) but document contains 0 native OMML (<m:oMath>) equations; use type: 'equation' blocks."
            )

        # Check for unresolved {{ref:...}} tokens or raw unrendered Markdown (**bold**, ### heading) outside code blocks
        unresolved_refs = sorted(set(UNRESOLVED_REF_RE.findall(all_doc_text)))
        if unresolved_refs:
            errors.append(f"Unresolved cross-reference token(s) in DOCX: {unresolved_refs[:10]}")

        raw_md_hits: list[str] = []
        for p in doc_xml.xpath(".//w:body//w:p", namespaces=NS):
            if _is_in_code_context(p):
                continue
            ptxt = _para_text(p)
            if not ptxt:
                continue
            if RAW_MD_BOLD_RE.search(ptxt) or RAW_MD_HEADING_RE.match(ptxt):
                raw_md_hits.append(ptxt[:55])
        if raw_md_hits:
            errors.append(f"Raw unrendered Markdown syntax leaked into DOCX ({len(raw_md_hits)} para(s)): {raw_md_hits[:5]}")

        checks["academic_hygiene"] = {
            "status": "PASS" if (not draft_heading_hits and not unresolved_refs and not raw_md_hits) else "FAIL",
            "draft_markers_in_headings": len(draft_heading_hits),
            "unresolved_refs": len(unresolved_refs),
            "raw_markdown_leaks": len(raw_md_hits),
            "intext_citations_detected": citation_count,
            "unreferenced_bibliography": len(unreferenced_bib),
            "omml_equation_count": omml_equation_count,
        }

        # 7. Tables Check (full_grid OR academic_double incl. OVEC p.81 split single bottom border, tblGrid/tcW/tblInd, tblHeader keepNext)
        academic_tables_checked = 0
        full_grid_tables = 0
        double_border_tables = 0
        table_issues = []

        t_idx = 0
        for sec in sections:
            max_tbl_w = MAX_LANDSCAPE_TABLE_W_DXA if sec["is_landscape"] else MAX_TABLE_W_DXA
            max_tbl_lbl = "9.69 in" if sec["is_landscape"] else "5.77 in"
            # Audit both top-level and any nested tables inside this section
            sec_all_tables: list[Any] = []
            for top_tbl in sec["tables"]:
                sec_all_tables.append(top_tbl)
                sec_all_tables.extend(top_tbl.xpath(".//w:tbl", namespaces=NS))
            for tbl in sec_all_tables:
                t_idx += 1
                tblPr = tbl.find("w:tblPr", namespaces=NS)
                tblBorders = tblPr.find("w:tblBorders", namespaces=NS) if tblPr is not None else None

                def _bval(edge: str) -> str:
                    if tblBorders is None:
                        return "none"
                    el = tblBorders.find(f"w:{edge}", namespaces=NS)
                    return el.get(wq("val")) if el is not None and el.get(wq("val")) else "none"

                top_val = _bval("top")
                bot_val = _bval("bottom")
                left_val = _bval("left")
                right_val = _bval("right")
                inh_val = _bval("insideH")
                inv_val = _bval("insideV")

                tblW = tblPr.find("w:tblW", namespaces=NS) if tblPr is not None else None
                w_val = _int_attr(tblW, "w")
                w_type = tblW.get(wq("type")) if tblW is not None else None
                if w_type == "dxa" and w_val is not None and w_val > max_tbl_w:
                    table_issues.append(
                        f"Table #{t_idx}: w:tblW {w_val} dxa exceeds max printable width ({max_tbl_w} dxa / {max_tbl_lbl})"
                    )

                # Validate w:tblInd (negative or excessive indent pushes table outside margins)
                tblInd = tblPr.find("w:tblInd", namespaces=NS) if tblPr is not None else None
                if tblInd is not None and (tblInd.get(wq("type")) or "dxa") == "dxa":
                    ind_val = _int_attr(tblInd, "w") or 0
                    if ind_val < -40:
                        table_issues.append(f"Table #{t_idx}: negative w:tblInd={ind_val} dxa intrudes into left margin")
                    elif w_type == "dxa" and w_val is not None and (ind_val + w_val) > max_tbl_w + 40:
                        table_issues.append(
                            f"Table #{t_idx}: w:tblInd({ind_val}) + w:tblW({w_val}) = {ind_val + w_val} dxa exceeds {max_tbl_w} dxa"
                        )

                # Validate sum(w:tblGrid/w:gridCol/@w:w)
                tblGrid = tbl.find("w:tblGrid", namespaces=NS)
                if tblGrid is not None:
                    g_widths = [_int_attr(gc, "w") or 0 for gc in tblGrid.findall("w:gridCol", namespaces=NS)]
                    grid_sum = sum(g_widths)
                    if grid_sum > max_tbl_w:
                        table_issues.append(
                            f"Table #{t_idx}: sum(w:gridCol)={grid_sum} dxa exceeds max printable width ({max_tbl_w} dxa / {max_tbl_lbl})"
                        )

                rows = tbl.findall("w:tr", namespaces=NS)
                # Validate per-row sum(w:tcW)
                max_row_tcw = 0
                for tr in rows:
                    row_tcw = 0
                    for tc in tr.findall("w:tc", namespaces=NS):
                        tcW = tc.find("./w:tcPr/w:tcW", namespaces=NS)
                        if tcW is not None and (tcW.get(wq("type")) or "dxa") == "dxa":
                            row_tcw += _int_attr(tcW, "w") or 0
                    if row_tcw > max_row_tcw:
                        max_row_tcw = row_tcw
                if max_row_tcw > max_tbl_w:
                    table_issues.append(
                        f"Table #{t_idx}: max row sum(w:tcW)={max_row_tcw} dxa exceeds max printable width ({max_tbl_w} dxa / {max_tbl_lbl})"
                    )

                hdr_rows = [r for r in rows if r.find("./w:trPr/w:tblHeader", namespaces=NS) is not None]
                has_tbl_header = bool(rows and rows[0].find("./w:trPr/w:tblHeader", namespaces=NS) is not None)
                is_full_grid = all(v != "none" for v in (top_val, bot_val, left_val, right_val, inh_val, inv_val))
                # OVEC p.81 rule 6: split academic_double chunks use single bottom border; final chunk uses double
                is_academic_double = (
                    top_val == "double"
                    and bot_val in ("double", "single")
                    and left_val == "none"
                    and right_val == "none"
                )

                if not has_tbl_header:
                    # Non-circular check: warn if a bordered multi-row, multi-column data table omitted tblHeader
                    first_row_cols = len(rows[0].findall("w:tc", namespaces=NS)) if rows else 0
                    if len(rows) >= 2 and first_row_cols >= 3 and (is_full_grid or is_academic_double):
                        warnings.append(
                            f"Table #{t_idx} has bordered grid ({len(rows)}x{first_row_cols}) but is missing <w:tblHeader/> on header row."
                        )
                    continue

                academic_tables_checked += 1
                if is_full_grid:
                    full_grid_tables += 1
                elif is_academic_double:
                    double_border_tables += 1
                else:
                    table_issues.append(
                        f"Data table #{t_idx}: invalid border configuration "
                        f"(top={top_val}, bottom={bot_val}, left={left_val}, right={right_val}, insideH={inh_val}, insideV={inv_val}); "
                        "expected full_grid (all 6 edges) or academic_double."
                    )

                missing_cant_split = sum(1 for r in rows if r.find("./w:trPr/w:cantSplit", namespaces=NS) is None)
                if missing_cant_split > 0:
                    table_issues.append(f"Data table #{t_idx}: {missing_cant_split} row(s) missing <w:cantSplit/>")

                # Anti-regression gate: ban blue-filled Gantt bars (#8EA9DB / #4472C4 / #5B9BD5) in data table body cells
                # (OVEC/SPVC schedule tables require crisp black arrows on white cells)
                BANNED_GANTT_BLUE_FILLS = {"8EA9DB", "4472C4", "5B9BD5", "2F5597", "1F4E79", "305496", "9BC2E6", "BDD7EE"}
                # Also verify embedded arrow/drawing images inside table cells never overflow their cell width (tcW)
                for b_tr in rows[len(hdr_rows):]:
                    for b_tc in b_tr.findall("w:tc", namespaces=NS):
                        b_tcw = b_tc.find("./w:tcPr/w:tcW", namespaces=NS)
                        b_tcw_dxa = _int_attr(b_tcw, "w") if (b_tcw is not None and (b_tcw.get(wq("type")) or "dxa") == "dxa") else None
                        if b_tcw_dxa:
                            max_cell_cx = b_tcw_dxa * 635 + 10000  # 1 dxa = 635 EMU (+ small rounding slack)
                            for ext_el in b_tc.xpath(".//wp:extent", namespaces=NS):
                                cx_v = int(ext_el.get("cx") or 0)
                                if cx_v > max_cell_cx:
                                    table_issues.append(
                                        f"Data table #{t_idx}: embedded cell image/arrow width ({cx_v} EMU) exceeds cell width ({b_tcw_dxa} dxa)"
                                    )
                blue_bar_cells = 0
                for body_tr in rows[len(hdr_rows) :]:
                    for tc in body_tr.findall("w:tc", namespaces=NS):
                        shd = tc.find("./w:tcPr/w:shd", namespaces=NS)
                        if shd is not None:
                            fill_v = (shd.get(wq("fill")) or "").strip().lstrip("#").upper()
                            if fill_v in BANNED_GANTT_BLUE_FILLS:
                                blue_bar_cells += 1
                if blue_bar_cells > 0:
                    table_issues.append(
                        f"Data table #{t_idx}: {blue_bar_cells} body cell(s) use banned blue Gantt fill (e.g. #8EA9DB); "
                        "use OVEC black arrows (ลูกศรสีดำ) on white cells instead."
                    )

                # Anti-regression gate (PDF p.21 orphan header): ALL paragraphs in EVERY <w:tblHeader/> row MUST have <w:keepNext/>
                if len(rows) > len(hdr_rows):
                    missing_keep_next = 0
                    for hr in hdr_rows:
                        for tc in hr.findall("w:tc", namespaces=NS):
                            for p_el in tc.findall("w:p", namespaces=NS):
                                kn = p_el.find("./w:pPr/w:keepNext", namespaces=NS)
                                if not _is_enabled_bool_el(kn):
                                    missing_keep_next += 1
                    if missing_keep_next > 0:
                        table_issues.append(
                            f"Data table #{t_idx}: header row(s) missing <w:keepNext/> on {missing_keep_next} paragraph(s) (orphan table-header risk)"
                        )

        tbl_captions = [
            _para_text(p)
            for p in doc_xml.xpath(".//w:p[w:pPr/w:pStyle[@w:val='SPVCTableCaption']]", namespaces=NS)
        ]
        # Ensure '(ต่อ)' continuation captions never use SPVCTableCaption (which would leak into LOT!)
        cont_leaks_in_lot = [c for c in tbl_captions if "(ต่อ)" in c]
        if cont_leaks_in_lot:
            table_issues.append(
                f"{len(cont_leaks_in_lot)} continuation caption(s) with '(ต่อ)' use SPVCTableCaption style (will leak into LOT)."
            )

        cont_captions = [
            _para_text(p)
            for p in doc_xml.xpath(".//w:body/w:p", namespaces=NS)
            if "(ต่อ)" in _para_text(p) and "ตาราง" in _para_text(p)
        ]

        if table_issues:
            errors.extend(table_issues)

        checks["tables"] = {
            "status": "PASS" if not table_issues else "FAIL",
            "total_tables_in_docx": t_idx,
            "data_tables_checked": academic_tables_checked,
            "full_grid_tables": full_grid_tables,
            "academic_double_tables": double_border_tables,
            "table_captions": len(tbl_captions),
            "continuation_captions": len(cont_captions),
            "issues": len(table_issues),
        }

        # 8. Embedded Images Integrity & Section-Aware Width Bounds
        media_files = [n for n in names if n.startswith("word/media/")]
        img_issues = []
        valid_images = 0
        for mf in media_files:
            try:
                raw = zf.read(mf)
                with Image.open(io.BytesIO(raw)) as im:
                    im.verify()
                with Image.open(io.BytesIO(raw)) as im2:
                    if im2.size[0] <= 0 or im2.size[1] <= 0:
                        img_issues.append(f"{mf}: zero dimensions")
                    else:
                        valid_images += 1
            except Exception as exc:
                img_issues.append(f"{mf}: corrupt image ({exc})")

        for sec in sections:
            max_cx = MAX_LANDSCAPE_IMG_CX_EMU if sec["is_landscape"] else MAX_IMG_CX_EMU
            max_cy = MAX_LANDSCAPE_IMG_CY_EMU if sec["is_landscape"] else MAX_IMG_CY_EMU
            max_w_lbl = "9.69 in" if sec["is_landscape"] else "5.77 in"
            max_h_lbl = "5.77 in" if sec["is_landscape"] else "9.19 in"
            containers = list(sec["paragraphs"]) + list(sec["tables"])
            for container in containers:
                for ext in container.xpath(".//wp:extent", namespaces=NS):
                    cx = ext.get("cx")
                    cy = ext.get("cy")
                    if cx and int(cx) > max_cx:
                        img_issues.append(
                            f"Embedded drawing width {int(cx)} EMU exceeds printable width ({max_cx} EMU / {max_w_lbl})"
                        )
                    if cy and int(cy) > max_cy:
                        img_issues.append(
                            f"Embedded drawing height {int(cy)} EMU exceeds printable height ({max_cy} EMU / {max_h_lbl})"
                        )

        if img_issues:
            errors.extend(img_issues)

        checks["images"] = {
            "status": "PASS" if not img_issues else "FAIL",
            "media_files_found": len(media_files),
            "valid_images": valid_images,
        }

        # 9. User Placeholders Inventory (Informational Warnings ONLY; excludes [Online]/[ออนไลน์])
        raw_matches = [
            m for m in PLACEHOLDER_RE.findall(all_doc_text)
            if re.sub(r"\s+", "", m.strip().lower()) not in NON_PLACEHOLDER_BRACKETS
        ]
        unique_placeholders = sorted(set(raw_matches))
        if unique_placeholders:
            warnings.append(
                f"Found {len(raw_matches)} user placeholder occurrence(s) ({len(unique_placeholders)} unique) awaiting real student/field data."
            )

        checks["placeholders"] = {
            "status": "INFO",
            "total_occurrences": len(raw_matches),
            "unique_count": len(unique_placeholders),
            "unique_items": unique_placeholders,
        }

        # 10. Zero-Vision --pdf Layout Gate
        pdf_pages: int | None = None
        if pdf_path is not None:
            pdf_errs, pdf_warns, pdf_flagged, pdf_chk = validate_pdf(
                pdf_path,
                primary_font,
                allow_code_fonts=has_code_blocks or True,
                allow_math_fonts=has_math_blocks,
                cached_docx_toc_entries=cached_docx_toc_entries,
                portrait_only=portrait_only,
            )
            errors.extend(pdf_errs)
            warnings.extend(pdf_warns)
            flagged_pages.extend(pdf_flagged)
            checks["pdf_verification"] = pdf_chk
            pdf_pages = pdf_chk.get("total_pages")

    return {
        "file": str(docx_path),
        "passed": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "pdf_pages": pdf_pages,
        "errors": errors,
        "warnings": warnings,
        "flagged_pages": flagged_pages,
        "checks": checks,
    }


def build_compact_report(report: dict[str, Any]) -> dict[str, Any]:
    """Build an ultra-concise (<200 tokens minified) Zero-Vision JSON summary."""
    checks_summary = {
        k: v.get("status", "UNKNOWN")
        for k, v in report.get("checks", {}).items()
    }
    compact: dict[str, Any] = {
        "passed": report["passed"],
        "error_count": report["error_count"],
        "warning_count": report["warning_count"],
        "checks_summary": checks_summary,
    }
    if report.get("pdf_pages") is not None:
        compact["pdf_pages"] = report["pdf_pages"]
    if report["errors"]:
        errs = report["errors"]
        if len(errs) > 15:
            # Ensure PDF errors remain visible in compact summary even when many OOXML errors exist
            pdf_es = [e for e in errs if e.startswith(("PDF ", "Front-matter", "TOC", "Cached "))]
            ooxml_es = [e for e in errs if e not in pdf_es]
            picked = ooxml_es[: max(7, 15 - len(pdf_es[:8]))] + pdf_es[:8]
            compact["errors"] = picked[:15]
            compact["errors_truncated"] = len(errs) - len(compact["errors"])
        else:
            compact["errors"] = errs
    if report.get("flagged_pages"):
        compact["flagged_pages"] = report["flagged_pages"][:15]
        if len(report["flagged_pages"]) > 15:
            compact["flagged_pages_truncated"] = len(report["flagged_pages"]) - 15
    # Surface non-page warnings concisely (avoid repeating warnings already in flagged_pages)
    non_page_warnings = [w for w in report.get("warnings", []) if not w.startswith("PDF p.")]
    if non_page_warnings:
        compact["warnings"] = non_page_warnings[:8]
    return compact


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Validate an SPVC Word (.docx) report (and optional exported .pdf) via OOXML + "
            "Zero-Vision pypdfium2 checks. Defaults to ultra-compact minified JSON (--compact)."
        ),
        epilog=(
            "ZERO-VISION GUARDRAIL: Replaces direct Vision/read_file QA on PDFs and PNGs. "
            "Default output is compact minified JSON; pass --full or --no-compact for verbose text & full JSON."
        ),
    )
    parser.add_argument("--input", "-i", required=True, help="Path to .docx file to validate.")
    parser.add_argument("--pdf", "-p", default=None, help="Optional path to exported .pdf for Zero-Vision layout gate.")
    parser.add_argument(
        "--report",
        "--json-out",
        "-j",
        dest="report_path",
        default=None,
        help="Optional path to save JSON validation report.",
    )
    parser.add_argument(
        "--compact",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Emit concise minified Zero-Vision JSON summary (default: True; use --no-compact or --full for verbose).",
    )
    parser.add_argument(
        "--full",
        "--verbose",
        dest="full",
        action="store_true",
        help="Alias for --no-compact: emit verbose human-readable text and full JSON report.",
    )
    parser.add_argument(
        "--portrait-only",
        action="store_true",
        default=True,
        help="Fail if any DOCX section or PDF page uses Landscape orientation (default: True; enforce strict Portrait A4).",
    )
    parser.add_argument(
        "--allow-landscape",
        action="store_true",
        help="Opt-in: permit Landscape A4 sections/pages instead of enforcing strict Portrait-only A4.",
    )
    args = parser.parse_args()

    in_path = Path(args.input).resolve()
    pdf_path = Path(args.pdf).resolve() if args.pdf else None
    strict_portrait = bool(args.portrait_only) and not bool(args.allow_landscape)
    report = validate_docx(in_path, pdf_path=pdf_path, portrait_only=strict_portrait)
    use_compact = bool(args.compact) and not bool(args.full)

    if use_compact:
        compact = build_compact_report(report)
        compact_str = json.dumps(compact, ensure_ascii=False, separators=(",", ":"))
        if args.report_path:
            rp = Path(args.report_path).resolve()
            rp.parent.mkdir(parents=True, exist_ok=True)
            rp.write_text(compact_str, encoding="utf-8")
        print(compact_str)
        return 0 if report["passed"] else 1

    if args.report_path:
        rp = Path(args.report_path).resolve()
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    status_str = "PASS" if report["passed"] else "FAIL"
    print(f"=== SPVC DOCX VALIDATION: {status_str} ===")
    print(f"File: {report['file']}")
    for k, v in report.get("checks", {}).items():
        st = v.get("status", "")
        summary = ", ".join(f"{sk}={sv}" for sk, sv in v.items() if sk not in ("status", "unique_items"))
        print(f"  [{st:4s}] {k}: {summary}")

    if report["errors"]:
        print(f"\nErrors ({len(report['errors'])}):")
        for e in report["errors"]:
            print(f"  - {e}")

    if report.get("flagged_pages"):
        print(f"\nFlagged PDF Pages ({len(report['flagged_pages'])}):")
        for fp in report["flagged_pages"][:20]:
            print(f"  - p.{fp['page']} [{fp['severity'].upper()} {fp['issue']}]: {fp['detail']} | Fix: {fp['hint']}")

    if report["warnings"]:
        print(f"\nWarnings / Info ({len(report['warnings'])}):")
        for w in report["warnings"]:
            print(f"  - {w}")

    ph = report.get("checks", {}).get("placeholders", {})
    if ph.get("unique_items"):
        print(f"\nUser Placeholders to Fill ({ph['unique_count']} unique):")
        for item in ph["unique_items"][:25]:
            print(f"  * {item}")
        if ph["unique_count"] > 25:
            print(f"  ... and {ph['unique_count'] - 25} more (see JSON report)")

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
