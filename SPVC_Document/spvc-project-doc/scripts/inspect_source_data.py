#!/usr/bin/env python3
"""
SPVC Zero-Vision Programmatic Source Data Inspector (v2.1 — 100% Sandbox-Safe)
==============================================================================
STRICT ZERO-VISION POLICY:
  This tool REPLACES direct multimodal Vision / `read_file` on ANY `.pdf` or
  image file (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tif`, `.tiff`, `.gif`).
  It NEVER emits base64 payloads or raw binary dumps, and defaults to ultra-compact
  minified JSON (`--compact`) with strict character caps (`--max-chars`) for
  maximum token efficiency.

Modes (auto-detected by extension / directory, or forced via --mode):
  1. PDF mode (pypdfium2 + fast C-level PIL histogram):
     - --info                  : page count, dimensions, TOC/headings, char stats (default)
     - --pages 1-3,5           : clean extracted text with hard --max-chars budget
     - --search "keyword"      : matching page numbers + short snippets only (>95% token savings)
     - --layout [--pages 1-5]  : page bboxes, body ink %, margins, bottom whitespace, orphan flags
  2. Image mode (PIL.Image + ImageStat — single file or directory):
     - filename, format, width x height px, DPI, aspect ratio, size KB,
       C-level ink ratio %, blank / near-blank pixel & stddev heuristic, corrupt check,
       recommended SPVC Word width (in) & effective DPI — ZERO vision tokens, ZERO base64!
  3. DOCX mode (zipfile + lxml OOXML):
     - sections, landscape count, primary font, headings outline, table count/dimensions,
       figure count/captions, and user placeholder inventory (excluding [ออนไลน์]/[Online]).

CLI Examples:
  python scripts/inspect_source_data.py manual.pdf --info
  python scripts/inspect_source_data.py manual.pdf --search "บรรณานุกรม"
  python scripts/inspect_source_data.py manual.pdf --pages 1-2 --max-chars 800
  python scripts/inspect_source_data.py report.pdf --layout --pages 1,12,42
  python scripts/inspect_source_data.py output/figures/
  python scripts/inspect_source_data.py report.docx
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import zipfile
from pathlib import Path
from typing import Any

from lxml import etree
from PIL import Image, ImageOps, ImageStat

try:
    import pypdfium2 as pdfium
except ImportError:
    pdfium = None

try:
    import pypdfium2.raw as _pdfium_raw
except ImportError:
    _pdfium_raw = None

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
A4_W_PT = 595.28
A4_H_PT = 841.89
A4_TOL_PT = 2.5
MAX_PORTRAIT_WIDTH_IN = 5.77
MAX_LANDSCAPE_WIDTH_IN = 9.69


def _classify_pdf_a4(w_pt: float, h_pt: float) -> str:
    if abs(w_pt - A4_W_PT) <= A4_TOL_PT and abs(h_pt - A4_H_PT) <= A4_TOL_PT:
        return "a4_portrait"
    if abs(w_pt - A4_H_PT) <= A4_TOL_PT and abs(h_pt - A4_W_PT) <= A4_TOL_PT:
        return "a4_landscape"
    return "non_a4"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
NS = {"w": W_NS, "wp": WP_NS}

PLACEHOLDER_RE = re.compile(
    r"\[(?!\s*(?:ออนไลน์|online)\s*\])[^\[\]\n]{2,120}\]",
    re.IGNORECASE,
)
NON_PLACEHOLDER_BRACKETS = {"[online]", "[ออนไลน์]"}

HEADING_SCAN_RE = re.compile(
    r"^(?:บทที่\s*\d+|ภาคผนวก\s*[ก-ฮ]|บรรณานุกรม|ประวัติผู้จัดทำ|สารบัญ|บทคัดย่อ|กิตติกรรมประกาศ|\d+\.\d+(?:\.\d+)*\s+\S+)"
)
ORPHAN_HEADING_PATTERNS = [
    re.compile(r"^บทที่\s*\d+(?:\s|$)"),
    re.compile(r"^\d+\.\d+(?:\.\d+)*\s+\S+"),
    re.compile(r"^(?:ภาคผนวก\s+[ก-ฮ]|บรรณานุกรม|ประวัติผู้จัดทำ)(?:\s|$)"),
    re.compile(r"^ตารางที่\s*\d+\s+\S{2,}"),
]
THAI_PAGE_LETTER_SET = set(
    "กขคงจฉชซฌญฎฏฐฑฒณดตถทธนบปผฝพฟภมยรลวศษสหฬอฮ"
)


def _wq(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def _parse_pages_spec(raw: str | None, total_pages: int) -> list[int]:
    if not raw:
        return []
    out: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a_s, b_s = part.split("-", 1)
            a = max(1, int(a_s.strip()))
            b = min(total_pages, int(b_s.strip()))
            if a <= b:
                out.extend(range(a, b + 1))
        else:
            p = int(part)
            if 1 <= p <= total_pages:
                out.append(p)
    return sorted(set(out))


# Legacy Thai PDF PUA presentation forms (U+F700..U+F71A) -> standard Thai Unicode
_THAI_PUA_TABLE = str.maketrans(
    {
        "\uf700": "\u0e10",  # ฐ
        "\uf701": "\u0e34",  # ิ
        "\uf702": "\u0e35",  # ี
        "\uf703": "\u0e36",  # ึ
        "\uf704": "\u0e37",  # ื
        "\uf705": "\u0e48",  # ่
        "\uf706": "\u0e49",  # ้
        "\uf707": "\u0e4a",  # ๊
        "\uf708": "\u0e4b",  # ๋
        "\uf709": "\u0e4c",  # ์
        "\uf70a": "\u0e48",  # ่
        "\uf70b": "\u0e49",  # ้
        "\uf70c": "\u0e4a",  # ๊
        "\uf70d": "\u0e4b",  # ๋
        "\uf70e": "\u0e4c",  # ์
        "\uf70f": "\u0e0d",  # ญ
        "\uf710": "\u0e31",  # ั
        "\uf711": "\u0e4d",  # ํ
        "\uf712": "\u0e47",  # ็
        "\uf713": "\u0e48",  # ่
        "\uf714": "\u0e49",  # ้
        "\uf715": "\u0e4a",  # ๊
        "\uf716": "\u0e4b",  # ๋
        "\uf717": "\u0e4c",  # ์
        "\uf718": "\u0e38",  # ุ
        "\uf719": "\u0e39",  # ู
        "\uf71a": "\u0e3a",  # ฺ
    }
)
_DECOMP_TONE_SARA_AM_RE = re.compile(r"\u0e4d([\u0e48-\u0e4b])\u0e32")


def _normalize_thai_pdf_text(text: str) -> str:
    """Normalize legacy Thai PUA glyphs (U+F700..U+F71A) & decomposed สระอำ (\\u0e4d\\u0e32 -> ำ)."""
    if not text:
        return ""
    text = text.translate(_THAI_PUA_TABLE)
    text = _DECOMP_TONE_SARA_AM_RE.sub("\\1\u0e33", text)
    return text.replace("\u0e4d\u0e32", "\u0e33")


def _clean_text(text: str) -> str:
    text = _normalize_thai_pdf_text(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u200b", "")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def _is_page_num_token(tok: str) -> bool:
    t = tok.strip()
    return (t in THAI_PAGE_LETTER_SET) or (t.isdigit() and 1 <= int(t) <= 999)


def _fast_ink_pct(pil_gray: Image.Image, crop_top_frac: float = 0.0) -> float:
    w, h = pil_gray.size
    if w <= 0 or h <= 0:
        return 0.0
    region = pil_gray.crop((0, int(h * crop_top_frac), w, h)) if crop_top_frac > 0 else pil_gray
    hist = region.histogram()
    total_px = max(sum(hist), 1)
    dark_px = sum(hist[:245])
    return round(100.0 * dark_px / total_px, 4)


def _extract_visual_lines_pdfium(tp, page_height_pt: float) -> list[dict[str, Any]]:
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

    raw_rects.sort(key=lambda r: (-((r[1] + r[3]) * 0.5), r[0]))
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
            clusters.append({"left": l, "bottom": b, "right": r, "top": t, "ymid": ymid, "n": 1})

    h = max(page_height_pt, 1.0)
    lines: list[dict[str, Any]] = []
    for c in clusters:
        try:
            txt = tp.get_text_bounded(c["left"] - 1.5, c["bottom"] - 1.5, c["right"] + 1.5, c["top"] + 1.5) or ""
        except Exception:
            txt = ""
        txt = re.sub(r"\s+", " ", _normalize_thai_pdf_text(txt).replace("\u200b", "")).strip()
        if not txt:
            continue
        lines.append(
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
    return lines


def _count_pdf_page_images(page) -> int:
    if _pdfium_raw is None:
        return 0
    try:
        obj_count = _pdfium_raw.FPDFPage_CountObjects(page)
        if obj_count > 2500:
            return 0
        count = 0
        for oi in range(obj_count):
            obj = _pdfium_raw.FPDFPage_GetObject(page, oi)
            if _pdfium_raw.FPDFPageObj_GetType(obj) == _pdfium_raw.FPDF_PAGEOBJ_IMAGE:
                count += 1
        return count
    except Exception:
        return 0


def _ensure_pdfium() -> None:
    if pdfium is None:
        raise RuntimeError(
            "pypdfium2 is required for PDF inspection. Install via: pip install pypdfium2"
        )


def inspect_pdf_info(pdf_path: Path, compact: bool, max_chars: int) -> dict[str, Any]:
    _ensure_pdfium()
    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        total_pages = len(pdf)
        dim_counts: dict[str, int] = {}
        non_a4_pages: list[dict[str, Any]] = []
        landscape_pages: list[int] = []
        page_chars: list[int] = []
        blank_or_low_pages: list[int] = []
        scanned_headings: list[dict[str, Any]] = []

        # Extract embedded PDF bookmarks/TOC if available
        toc_items: list[dict[str, Any]] = []
        try:
            for item in pdf.get_toc():
                title = re.sub(r"\s+", " ", (item.title or "")).strip()
                pidx = item.page_index
                if title:
                    toc_items.append(
                        {
                            "level": int(item.level) + 1,
                            "title": title[:90],
                            "page": (pidx + 1) if pidx is not None else None,
                        }
                    )
        except Exception:
            toc_items = []

        for idx in range(total_pages):
            page = pdf[idx]
            try:
                w = round(float(page.get_width()), 1)
                h = round(float(page.get_height()), 1)
                orient = "landscape" if w > h else "portrait"
                dkey = f"{w}x{h} ({orient})"
                dim_counts[dkey] = dim_counts.get(dkey, 0) + 1
                a4_cls = _classify_pdf_a4(w, h)
                if a4_cls == "non_a4":
                    non_a4_pages.append({"page": idx + 1, "width_pt": w, "height_pt": h})
                elif a4_cls == "a4_landscape":
                    landscape_pages.append(idx + 1)

                tp = page.get_textpage()
                try:
                    raw = tp.get_text_range() or ""
                finally:
                    tp.close()
                cleaned = _clean_text(raw)
                cc = len(cleaned)
                page_chars.append(cc)
                if cc < 25:
                    blank_or_low_pages.append(idx + 1)

                if not toc_items and len(scanned_headings) < 60:
                    for ln in cleaned.splitlines()[:6]:
                        if HEADING_SCAN_RE.match(ln) and len(ln) <= 100:
                            scanned_headings.append({"page": idx + 1, "title": ln[:85]})
                            break
            finally:
                page.close()

        headings_out = toc_items if toc_items else scanned_headings
        cap = 25 if compact else 120
        headings_truncated = max(0, len(headings_out) - cap)
        if compact:
            # Trim long titles and enforce --max-chars budget on compact TOC list
            trimmed_headings: list[dict[str, Any]] = []
            h_budget = max(400, max_chars - 500)
            used = 0
            for item in headings_out[:cap]:
                t = item["title"][:65]
                cost = len(t) + 20
                if trimmed_headings and used + cost > h_budget:
                    headings_truncated += len(headings_out[:cap]) - len(trimmed_headings)
                    break
                entry_h: dict[str, Any] = {"page": item["page"], "title": t}
                if "level" in item:
                    entry_h["level"] = item["level"]
                trimmed_headings.append(entry_h)
                used += cost
            headings_out = trimmed_headings
        else:
            headings_out = headings_out[:cap]

        char_stats = {
            "total": sum(page_chars),
            "min": min(page_chars) if page_chars else 0,
            "median": int(statistics.median(page_chars)) if page_chars else 0,
            "max": max(page_chars) if page_chars else 0,
            "low_text_pages": blank_or_low_pages[:20],
        }
        result: dict[str, Any] = {
            "mode": "pdf_info",
            "file": pdf_path.name,
            "size_kb": round(pdf_path.stat().st_size / 1024.0, 1),
            "pages": total_pages,
            "dimensions_pt": dim_counts,
            "non_a4_pages": non_a4_pages,
            "landscape_pages": landscape_pages,
            "char_stats": char_stats,
            "toc_source": "bookmarks" if toc_items else "heading_scan",
            "toc_headings": headings_out,
        }
        if not compact:
            result["page_chars"] = page_chars
        if headings_truncated > 0:
            result["toc_headings_truncated"] = headings_truncated
        return result
    finally:
        pdf.close()


def inspect_pdf_pages_text(
    pdf_path: Path,
    pages_spec: str,
    max_chars: int,
    compact: bool,
) -> dict[str, Any]:
    _ensure_pdfium()
    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        total_pages = len(pdf)
        selected = _parse_pages_spec(pages_spec, total_pages)
        if not selected:
            raise ValueError(f"No valid pages in range '{pages_spec}' (PDF has {total_pages} pages).")

        remaining = max(50, max_chars)
        chars_total = 0
        chars_returned = 0
        truncated = False
        pages_out: list[dict[str, Any]] = []

        for pno in selected:
            page = pdf[pno - 1]
            try:
                tp = page.get_textpage()
                try:
                    raw = tp.get_text_range() or ""
                finally:
                    tp.close()
                cleaned = _clean_text(raw)
                chars_total += len(cleaned)
                if remaining <= 0:
                    truncated = True
                    pages_out.append({"page": pno, "chars": len(cleaned), "text": "", "truncated": True})
                    continue
                if len(cleaned) > remaining:
                    snippet = cleaned[:remaining]
                    chars_returned += len(snippet)
                    remaining = 0
                    truncated = True
                    pages_out.append({"page": pno, "chars": len(cleaned), "text": snippet, "truncated": True})
                else:
                    chars_returned += len(cleaned)
                    remaining -= len(cleaned)
                    pages_out.append({"page": pno, "chars": len(cleaned), "text": cleaned})
            finally:
                page.close()

        return {
            "mode": "pdf_text",
            "file": pdf_path.name,
            "total_pages": total_pages,
            "requested_pages": selected,
            "max_chars": max_chars,
            "chars_total": chars_total,
            "chars_returned": chars_returned,
            "truncated": truncated,
            "pages": pages_out,
        }
    finally:
        pdf.close()


def inspect_pdf_search(
    pdf_path: Path,
    query: str,
    pages_spec: str | None,
    use_regex: bool,
    context_chars: int,
    max_matches: int,
    max_chars: int,
) -> dict[str, Any]:
    _ensure_pdfium()
    pattern = re.compile(query if use_regex else re.escape(query), re.IGNORECASE)
    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        total_pages = len(pdf)
        selected = _parse_pages_spec(pages_spec, total_pages) if pages_spec else list(range(1, total_pages + 1))

        matching_pages: list[int] = []
        matches_out: list[dict[str, Any]] = []
        total_hits = 0
        budget = max(100, max_chars)
        truncated = False

        for pno in selected:
            page = pdf[pno - 1]
            try:
                tp = page.get_textpage()
                try:
                    raw = tp.get_text_range() or ""
                finally:
                    tp.close()
            finally:
                page.close()

            flat = re.sub(r"\s+", " ", _normalize_thai_pdf_text(raw).replace("\u200b", "")).strip()
            found = list(pattern.finditer(flat))
            if not found:
                continue

            matching_pages.append(pno)
            total_hits += len(found)

            if len(matches_out) >= max_matches or budget <= 0:
                truncated = True
                continue

            snippets: list[str] = []
            for m in found[:3]:
                s0 = max(0, m.start() - context_chars)
                s1 = min(len(flat), m.end() + context_chars)
                snip = flat[s0:s1].strip()
                if s0 > 0:
                    snip = "..." + snip
                if s1 < len(flat):
                    snip = snip + "..."
                if len(snip) > budget:
                    snip = snip[:budget]
                    truncated = True
                budget -= len(snip)
                snippets.append(snip)
                if budget <= 0:
                    truncated = True
                    break

            matches_out.append({"page": pno, "hits": len(found), "snippets": snippets})

        return {
            "mode": "pdf_search",
            "file": pdf_path.name,
            "query": query,
            "total_pages": total_pages,
            "matching_pages": matching_pages,
            "total_hits": total_hits,
            "truncated": truncated,
            "matches": matches_out,
        }
    finally:
        pdf.close()


def inspect_pdf_layout(
    pdf_path: Path,
    pages_spec: str | None,
    compact: bool,
) -> dict[str, Any]:
    _ensure_pdfium()
    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        total_pages = len(pdf)
        if pages_spec:
            selected = _parse_pages_spec(pages_spec, total_pages)
        else:
            selected = list(range(1, min(total_pages, 5) + 1))

        if not selected:
            raise ValueError(f"No valid pages in range '{pages_spec}' (PDF has {total_pages} pages).")

        pages_out: list[dict[str, Any]] = []
        non_a4_pages: list[dict[str, Any]] = []
        landscape_pages: list[int] = []
        for pno in selected:
            page = pdf[pno - 1]
            try:
                w_pt = float(page.get_width())
                h_pt = float(page.get_height())
                a4_cls = _classify_pdf_a4(w_pt, h_pt)
                if a4_cls == "non_a4":
                    non_a4_pages.append({"page": pno, "width_pt": round(w_pt, 1), "height_pt": round(h_pt, 1)})
                elif a4_cls == "a4_landscape":
                    landscape_pages.append(pno)
                tp = page.get_textpage()
                try:
                    raw = tp.get_text_range() or ""
                    vlines = _extract_visual_lines_pdfium(tp, h_pt)
                finally:
                    tp.close()

                pil_gray = page.render(scale=0.5).to_pil().convert("L")
                body_ink_pct = _fast_ink_pct(pil_gray, crop_top_frac=0.13)
                full_ink_pct = _fast_ink_pct(pil_gray, crop_top_frac=0.0)
                img_count = _count_pdf_page_images(page)

                body_vlines = [
                    vl for vl in vlines
                    if not (vl["y_top_frac"] < 0.13 and _is_page_num_token(vl["text"]))
                ]
                header_vlines = [vl for vl in vlines if vl not in body_vlines]

                margins_pt: dict[str, float | None] = {"top": None, "bottom": None, "left": None, "right": None}
                margins_in: dict[str, float | None] = {"top": None, "bottom": None, "left": None, "right": None}
                whitespace_bottom_pct = 100.0
                if body_vlines:
                    top_m = max(0.0, h_pt - max(vl["top"] for vl in body_vlines))
                    bot_m = max(0.0, min(vl["bottom"] for vl in body_vlines))
                    left_m = max(0.0, min(vl["left"] for vl in body_vlines))
                    right_m = max(0.0, w_pt - max(vl["right"] for vl in body_vlines))
                    margins_pt = {
                        "top": round(top_m, 1),
                        "bottom": round(bot_m, 1),
                        "left": round(left_m, 1),
                        "right": round(right_m, 1),
                    }
                    margins_in = {k: round(v / 72.0, 2) for k, v in margins_pt.items()}
                    lowest_y_frac = max(vl["y_bot_frac"] for vl in body_vlines)
                    whitespace_bottom_pct = round(max(0.0, (1.0 - lowest_y_frac) * 100.0), 1)

                diagnostics: list[str] = []
                if a4_cls == "non_a4":
                    diagnostics.append(f"non_a4_page ({round(w_pt, 1)}x{round(h_pt, 1)} pt)")
                if len(body_vlines) == 0 and body_ink_pct < 0.05 and img_count == 0:
                    diagnostics.append("blank_page")
                elif 1 <= len(body_vlines) <= 3 and body_ink_pct < 2.0 and img_count == 0:
                    diagnostics.append("sparse_orphan_page")
                if body_vlines:
                    last_vl = body_vlines[-1]
                    if (
                        any(pat.match(last_vl["text"]) for pat in ORPHAN_HEADING_PATTERNS)
                        and last_vl["y_bot_frac"] >= 0.78
                        and img_count == 0
                    ):
                        diagnostics.append(f"bottom_orphan_heading: '{last_vl['text'][:45]}'")
                    if margins_pt["right"] is not None and margins_pt["right"] < 64.0:
                        diagnostics.append(f"right_margin_tight ({margins_pt['right']} pt)")
                    left_lim = 60.0 if w_pt > h_pt else 96.0
                    if margins_pt["left"] is not None and margins_pt["left"] < left_lim:
                        diagnostics.append(f"left_margin_tight ({margins_pt['left']} pt)")
                    if margins_pt["bottom"] is not None and margins_pt["bottom"] < 60.0:
                        diagnostics.append(f"bottom_margin_tight ({margins_pt['bottom']} pt)")

                if compact:
                    if not body_vlines:
                        lines_sample: list[Any] = []
                    elif diagnostics:
                        # Include top 2 + bottom 2 with y-coords when page has diagnostics
                        picked = body_vlines[:2] + (body_vlines[-2:] if len(body_vlines) > 2 else [])
                        lines_sample = [{"y": vl["y_top_frac"], "text": vl["text"][:65]} for vl in picked]
                    else:
                        # Clean page: first & last line strings only (cuts ~85% tokens!)
                        lines_sample = (
                            [body_vlines[0]["text"][:60]]
                            if len(body_vlines) == 1
                            else [body_vlines[0]["text"][:60], body_vlines[-1]["text"][:60]]
                        )
                    page_rec: dict[str, Any] = {
                        "page": pno,
                        "orientation": "landscape" if w_pt > h_pt else "portrait",
                        "char_count": len(_clean_text(raw)),
                        "line_count": len(body_vlines),
                        "body_ink_pct": round(body_ink_pct, 2),
                        "margins_in": margins_in,
                        "whitespace_bottom_pct": whitespace_bottom_pct,
                        "lines": lines_sample,
                    }
                    if a4_cls == "non_a4":
                        page_rec["width_pt"] = round(w_pt, 1)
                        page_rec["height_pt"] = round(h_pt, 1)
                    if header_vlines:
                        page_rec["header"] = header_vlines[0]["text"]
                    if img_count > 0:
                        page_rec["image_count"] = img_count
                    if diagnostics:
                        page_rec["diagnostics"] = diagnostics
                    pages_out.append(page_rec)
                else:
                    pages_out.append(
                        {
                            "page": pno,
                            "width_pt": round(w_pt, 1),
                            "height_pt": round(h_pt, 1),
                            "orientation": "landscape" if w_pt > h_pt else "portrait",
                            "char_count": len(_clean_text(raw)),
                            "line_count": len(body_vlines),
                            "header_tokens": [hl["text"] for hl in header_vlines[:2]],
                            "image_count": img_count,
                            "full_ink_pct": full_ink_pct,
                            "body_ink_pct": body_ink_pct,
                            "margins_pt": margins_pt,
                            "margins_in": margins_in,
                            "whitespace_bottom_pct": whitespace_bottom_pct,
                            "diagnostics": diagnostics,
                            "lines": body_vlines,
                        }
                    )
            finally:
                page.close()

        out: dict[str, Any] = {
            "mode": "pdf_layout",
            "file": pdf_path.name,
            "total_pages": total_pages,
            "inspected_pages": selected,
            "non_a4_pages": non_a4_pages,
            "landscape_pages": landscape_pages,
            "pages": pages_out,
        }
        if not pages_spec and total_pages > 5:
            out["note"] = f"Defaulted to first 5 of {total_pages} pages; pass --pages <spec> for specific pages."
        return out
    finally:
        pdf.close()


def _inspect_single_image(img_path: Path, compact: bool = True) -> dict[str, Any]:
    size_kb = round(img_path.stat().st_size / 1024.0, 1 if compact else 2)
    warnings: list[str] = []
    entry: dict[str, Any] = {
        "filename": img_path.name,
        "size_kb": size_kb,
    }
    if not compact:
        entry["corrupt"] = False
    try:
        with Image.open(img_path) as im_chk:
            im_chk.verify()
        with Image.open(img_path) as im:
            im.load()
            w, h = im.size
            fmt = im.format or img_path.suffix.lstrip(".").upper()
            mode = im.mode
            raw_dpi = im.info.get("dpi")
            dpi_out: list[float] | None = None
            dpi_x: float | None = None
            if isinstance(raw_dpi, (tuple, list)) and len(raw_dpi) >= 2:
                try:
                    dx, dy = float(raw_dpi[0]), float(raw_dpi[1])
                    if dx > 1.0 and dy > 1.0:
                        dpi_out = [round(dx, 1), round(dy, 1)]
                        dpi_x = dx
                except (TypeError, ValueError):
                    dpi_out = None

            # Composite alpha on white before ink/border metrics so transparent PNGs aren't counted as black
            if mode in ("RGBA", "LA") or ("transparency" in im.info):
                rgba = im.convert("RGBA")
                bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                gray = Image.alpha_composite(bg, rgba).convert("L")
            else:
                gray = im.convert("L")

            ink_ratio_pct = _fast_ink_pct(gray, crop_top_frac=0.0)
            # C-level pixel standard deviation catches solid-color/flat blank renders (even non-white)
            pixel_stddev = round(float(ImageStat.Stat(gray).stddev[0]), 2) if (w > 0 and h > 0) else 0.0
            is_blank = (ink_ratio_pct < 0.2) or (pixel_stddev < 2.5)
            is_near_blank = (not is_blank) and ((ink_ratio_pct < 1.0) or (pixel_stddev < 8.0))

            # Fast content bounding box via inverted grayscale getbbox() (C-level)
            inv = ImageOps.invert(gray).point(lambda p: 255 if p > 12 else 0)
            bbox = inv.getbbox()
            border_whitespace_pct = 100.0
            if bbox is not None and w > 0 and h > 0:
                bx0, by0, bx1, by1 = bbox
                content_area = max(0, (bx1 - bx0) * (by1 - by0))
                border_whitespace_pct = round(100.0 * (1.0 - content_area / float(w * h)), 1)

            aspect = round(w / float(h), 3) if h > 0 else 0.0

            # Smart SPVC Word width recommendation (Portrait max 5.77 in; ultra-wide suggests landscape)
            if w <= 0 or h <= 0:
                rec_w_in = 0.0
                warnings.append("zero_dimensions")
            else:
                native_in = (w / dpi_x) if dpi_x and dpi_x >= 72.0 else None
                if aspect >= 2.0 and w >= 1200:
                    rec_w_in = round(min(MAX_PORTRAIT_WIDTH_IN, native_in) if native_in else MAX_PORTRAIT_WIDTH_IN, 2)
                    entry["landscape_candidate_width_in"] = round(
                        min(MAX_LANDSCAPE_WIDTH_IN, native_in) if native_in else MAX_LANDSCAPE_WIDTH_IN, 2
                    )
                elif aspect <= 0.75:
                    # Tall portrait figure: keep comfortable height (~<=6.5 in)
                    max_by_h = 6.5 * aspect
                    rec_w_in = round(min(MAX_PORTRAIT_WIDTH_IN, max_by_h, native_in or MAX_PORTRAIT_WIDTH_IN), 2)
                else:
                    rec_w_in = round(min(MAX_PORTRAIT_WIDTH_IN, native_in) if native_in else min(5.5, MAX_PORTRAIT_WIDTH_IN), 2)
                rec_w_in = max(1.0, min(rec_w_in, MAX_PORTRAIT_WIDTH_IN))

            eff_dpi = round(w / rec_w_in, 1) if rec_w_in > 0 else 0.0
            if is_blank:
                warnings.append(f"blank_image (ink={round(ink_ratio_pct, 2)}%, stddev={pixel_stddev})")
            elif is_near_blank:
                warnings.append(f"near_blank_image (ink={round(ink_ratio_pct, 2)}%, stddev={pixel_stddev})")
            if w < 300 or h < 150:
                warnings.append("tiny_dimensions")
            if eff_dpi < 150.0 and w > 0:
                warnings.append(f"low_resolution ({eff_dpi} DPI at {rec_w_in} in; >=150 DPI recommended)")
            if border_whitespace_pct >= 45.0 and not is_blank:
                warnings.append(f"excessive_border_whitespace ({border_whitespace_pct}%)")

            if compact:
                entry.update(
                    {
                        "format": fmt,
                        "width_px": w,
                        "height_px": h,
                        "aspect_ratio": aspect,
                        "dpi": dpi_out,
                        "ink_ratio_pct": round(ink_ratio_pct, 2),
                        "recommended_word_width_in": rec_w_in,
                        "effective_dpi_at_rec_width": eff_dpi,
                    }
                )
                if is_blank:
                    entry["is_blank"] = True
                if is_near_blank:
                    entry["is_near_blank"] = True
                if border_whitespace_pct >= 25.0:
                    entry["border_whitespace_pct"] = border_whitespace_pct
                if warnings:
                    entry["warnings"] = warnings
            else:
                entry.update(
                    {
                        "format": fmt,
                        "width_px": w,
                        "height_px": h,
                        "aspect_ratio": aspect,
                        "dpi": dpi_out,
                        "color_mode": mode,
                        "ink_ratio_pct": ink_ratio_pct,
                        "pixel_stddev": pixel_stddev,
                        "is_blank": is_blank,
                        "is_near_blank": is_near_blank,
                        "border_whitespace_pct": border_whitespace_pct,
                        "recommended_word_width_in": rec_w_in,
                        "effective_dpi_at_rec_width": eff_dpi,
                        "warnings": warnings,
                    }
                )
    except Exception as exc:
        entry["corrupt"] = True
        entry["error"] = f"{type(exc).__name__}: {exc}"
        entry["warnings"] = ["corrupt_image"]
    return entry


def inspect_images(target: Path, recursive: bool, compact: bool = True) -> dict[str, Any]:
    if target.is_file():
        res = _inspect_single_image(target, compact=compact)
        res["mode"] = "image"
        return res

    globber = target.rglob("*") if recursive else target.glob("*")
    files = sorted(p for p in globber if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
    items = [_inspect_single_image(p, compact=compact) for p in files]
    warn_total = sum(len(it.get("warnings", [])) for it in items)
    return {
        "mode": "image_dir",
        "directory": target.name if compact else str(target),
        "count": len(items),
        "corrupt_count": sum(1 for it in items if it.get("corrupt")),
        "blank_or_near_blank_count": sum(1 for it in items if it.get("is_blank") or it.get("is_near_blank")),
        "warnings_count": warn_total,
        "images": items,
    }


def inspect_docx_outline(docx_path: Path, compact: bool) -> dict[str, Any]:
    if not zipfile.is_zipfile(docx_path):
        raise ValueError(f"Not a valid DOCX/ZIP archive: {docx_path}")

    with zipfile.ZipFile(docx_path, "r") as zf:
        names = set(zf.namelist())
        if "word/document.xml" not in names:
            raise ValueError(f"Missing word/document.xml in {docx_path}")
        doc_xml = etree.fromstring(zf.read("word/document.xml"))
        styles_xml = etree.fromstring(zf.read("word/styles.xml")) if "word/styles.xml" in names else None

        primary_font = None
        if styles_xml is not None:
            rf = styles_xml.find(".//w:docDefaults/w:rPrDefault/w:rPr/w:rFonts", namespaces=NS)
            if rf is not None:
                primary_font = rf.get(_wq("cs")) or rf.get(_wq("ascii"))

        sect_prs = doc_xml.xpath(".//w:sectPr", namespaces=NS)
        landscape_sections = 0
        for sp in sect_prs:
            pg = sp.find("w:pgSz", namespaces=NS)
            if pg is not None:
                orient = (pg.get(_wq("orient")) or "").lower()
                w = int(pg.get(_wq("w")) or 0)
                h = int(pg.get(_wq("h")) or 0)
                if orient == "landscape" or w > h:
                    landscape_sections += 1

        headings: list[dict[str, Any]] = []
        table_captions: list[str] = []
        figure_captions: list[str] = []
        all_texts: list[str] = []
        para_count = 0

        for p in doc_xml.xpath(".//w:body/w:p", namespaces=NS):
            para_count += 1
            txt = "".join(p.xpath(".//w:t/text()", namespaces=NS)).replace("\u200b", "").strip()
            if not txt:
                continue
            all_texts.append(txt)
            ps = p.find("./w:pPr/w:pStyle", namespaces=NS)
            sid = ps.get(_wq("val")) if ps is not None else ""
            if sid in ("Heading1", "Heading2", "Heading3"):
                headings.append({"level": int(sid[-1]), "text": txt[:90]})
            elif sid == "SPVCTableCaption":
                table_captions.append(txt[:90])
            elif sid == "SPVCFigureCaption":
                figure_captions.append(txt[:90])

        tables_info: list[dict[str, Any]] = []
        for idx, tbl in enumerate(doc_xml.xpath(".//w:body/w:tbl", namespaces=NS), start=1):
            rows = tbl.findall("w:tr", namespaces=NS)
            cols = max((len(r.findall("w:tc", namespaces=NS)) for r in rows), default=0)
            has_hdr = bool(rows and rows[0].find("./w:trPr/w:tblHeader", namespaces=NS) is not None)
            first_cell = ""
            if rows:
                tcs = rows[0].findall("w:tc", namespaces=NS)
                if tcs:
                    first_cell = "".join(tcs[0].xpath(".//w:t/text()", namespaces=NS)).replace("\u200b", "").strip()[:40]
            tables_info.append({"idx": idx, "rows": len(rows), "cols": cols, "data_table": has_hdr, "head": first_cell})

        # Collect all text (including table cells) for placeholder inventory
        full_text = "\n".join(doc_xml.xpath(".//w:t/text()", namespaces=NS)).replace("\u200b", "")
        raw_ph = [
            m for m in PLACEHOLDER_RE.findall(full_text)
            if re.sub(r"\s+", "", m.strip().lower()) not in NON_PLACEHOLDER_BRACKETS
        ]
        unique_ph = sorted(set(raw_ph))

        media_files = [n for n in names if n.startswith("word/media/")]
        drawing_count = len(doc_xml.xpath(".//wp:extent", namespaces=NS))

        h_cap = 20 if compact else 200
        t_cap = 12 if compact else 200
        f_cap = 10 if compact else 100
        p_cap = 10 if compact else 200

        headings_fmt: list[Any] = (
            [f"H{h['level']}:{h['text'][:50]}" for h in headings[:h_cap]]
            if compact
            else headings[:h_cap]
        )
        tables_fmt: list[Any] = (
            [f"#{t['idx']}({t['rows']}x{t['cols']}{'*' if t['data_table'] else ''}):{t['head'][:20]}" for t in tables_info[:t_cap]]
            if compact
            else tables_info[:t_cap]
        )
        fig_caps_fmt = [c[:55] for c in figure_captions[:f_cap]] if compact else figure_captions[:f_cap]
        ph_fmt = [x[:48] for x in unique_ph[:p_cap]] if compact else unique_ph[:p_cap]

        out: dict[str, Any] = {
            "mode": "docx_outline",
            "file": docx_path.name,
            "size_kb": round(docx_path.stat().st_size / 1024.0, 1),
            "section_count": len(sect_prs),
            "landscape_sections": landscape_sections,
            "primary_font": primary_font,
            "body_paragraphs": para_count,
            "total_chars": len(full_text),
            "headings_count": len(headings),
            "headings": headings_fmt,
            "tables": {
                "count": len(tables_info),
                "data_tables": sum(1 for t in tables_info if t["data_table"]),
                "captions_count": len(table_captions),
                "items": tables_fmt,
            },
            "figures": {
                "media_files": len(media_files),
                "drawings": drawing_count,
                "captions_count": len(figure_captions),
                "captions": fig_caps_fmt,
            },
            "placeholders": {
                "total_occurrences": len(raw_ph),
                "unique_count": len(unique_ph),
                "unique_items": ph_fmt,
            },
        }
        if len(headings) > h_cap:
            out["headings_truncated"] = len(headings) - h_cap
        if len(tables_info) > t_cap:
            out["tables"]["items_truncated"] = len(tables_info) - t_cap
        if len(figure_captions) > f_cap:
            out["figures"]["captions_truncated"] = len(figure_captions) - f_cap
        if len(unique_ph) > p_cap:
            out["placeholders"]["items_truncated"] = len(unique_ph) - p_cap
        return out


def _detect_mode(target: Path, requested: str) -> str:
    if requested != "auto":
        return requested
    if target.is_dir():
        return "image"
    ext = target.suffix.lower()
    if ext == ".pdf":
        return "pdf"
    if ext == ".docx":
        return "docx"
    if ext in IMAGE_EXTS:
        return "image"
    raise ValueError(f"Unsupported file type '{ext}' for {target}. Specify --mode pdf|image|docx.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Zero-Vision programmatic reader for PDF (pypdfium2), Image (file/dir), and DOCX files. "
            "Replaces direct multimodal Vision / read_file on .pdf and image (.png/.jpg/.webp) files."
        ),
        epilog=(
            "ZERO-VISION GUARDRAIL: AI agents must NEVER call read_file/Vision directly on images or PDFs. "
            "Use --info / --search / --pages / --layout on PDFs, or pass an image file/folder for zero-base64 metadata."
        ),
    )
    parser.add_argument("target", nargs="?", default=None, help="Path to PDF, image, image directory, or DOCX file.")
    parser.add_argument("--input", "-i", dest="input_path", default=None, help="Alias for target path.")
    parser.add_argument(
        "--mode",
        choices=("auto", "pdf", "image", "docx"),
        default="auto",
        help="Force inspection mode (default: auto-detect).",
    )
    # PDF flags
    parser.add_argument("--info", action="store_true", help="PDF: compact overview (pages, sizes, TOC, char stats).")
    parser.add_argument("--pages", default=None, help="PDF: page numbers/ranges (e.g. '1-3,5'). Extracts text unless --layout/--search.")
    parser.add_argument("--search", default=None, help="PDF: search keyword/regex and return matching page numbers + short snippets.")
    parser.add_argument("--regex", action="store_true", help="PDF: treat --search query as a regular expression.")
    parser.add_argument("--layout", action="store_true", help="PDF: page bboxes, ink ratio, margins, whitespace & orphan diagnostics.")
    parser.add_argument("--context-chars", type=int, default=80, help="PDF --search: snippet radius in chars (default: 80).")
    parser.add_argument("--max-matches", type=int, default=20, help="PDF --search: max matching pages with snippets (default: 20).")
    # Image flags
    parser.add_argument("--recursive", action="store_true", help="Image dir: scan subdirectories recursively.")
    # Budget & output controls
    parser.add_argument(
        "--compact",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Emit compact token-efficient JSON (default: True; use --no-compact for verbose).",
    )
    parser.add_argument("--full", action="store_true", help="Alias for --no-compact.")
    parser.add_argument(
        "--max-chars",
        type=int,
        default=4000,
        help="Hard character budget for extracted PDF text / search snippets (default: 4000).",
    )
    parser.add_argument("--json-out", "-o", default=None, help="Optional path to save output JSON.")

    args = parser.parse_args()
    raw_target = args.input_path or args.target
    if not raw_target:
        parser.error("A target path (positional or --input) is required.")

    target = Path(raw_target).resolve()
    if not target.exists():
        print(json.dumps({"error": f"Path not found: {target}"}, ensure_ascii=False), file=sys.stderr)
        return 1

    compact = bool(args.compact) and not bool(args.full)

    try:
        mode = _detect_mode(target, args.mode)
        if mode == "pdf":
            if args.search is not None:
                result = inspect_pdf_search(
                    target,
                    query=args.search,
                    pages_spec=args.pages,
                    use_regex=args.regex,
                    context_chars=args.context_chars,
                    max_matches=args.max_matches,
                    max_chars=args.max_chars,
                )
            elif args.layout:
                result = inspect_pdf_layout(target, pages_spec=args.pages, compact=compact)
            elif args.pages and not args.info:
                result = inspect_pdf_pages_text(target, pages_spec=args.pages, max_chars=args.max_chars, compact=compact)
            else:
                result = inspect_pdf_info(target, compact=compact, max_chars=args.max_chars)
        elif mode == "image":
            result = inspect_images(target, recursive=args.recursive, compact=compact)
        elif mode == "docx":
            result = inspect_docx_outline(target, compact=compact)
        else:
            raise ValueError(f"Unknown mode: {mode}")
    except Exception as exc:
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), file=sys.stderr)
        return 1

    if compact:
        out_str = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    else:
        out_str = json.dumps(result, ensure_ascii=False, indent=2)

    if args.json_out:
        op = Path(args.json_out).resolve()
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(out_str, encoding="utf-8")

    print(out_str)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
