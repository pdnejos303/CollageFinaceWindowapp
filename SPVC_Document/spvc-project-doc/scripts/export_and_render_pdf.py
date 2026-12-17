#!/usr/bin/env python3
"""
SPVC Word -> PDF Export (MS Word COM / LibreOffice Fallback) & Opt-in Human-Preview PNG Renderer (v2.1 Zero-Vision)
====================================================================================================================
Shared CLI Contract:
  - Default Zero-Vision PDF Export ONLY (0 PNGs rendered by default!):
      python scripts/export_and_render_pdf.py --docx <report.docx> --pdf <report.pdf> --update-docx [--export-only] [--summary-json <path>]
  - LibreOffice headless fallback (non-Windows or machines without MS Word):
      python scripts/export_and_render_pdf.py --docx <report.docx> --pdf <report.pdf> --backend libreoffice
  - Opt-in HUMAN PREVIEW ONLY (NEVER for agent QA; supports --changed-only SHA-256 diff):
      python scripts/export_and_render_pdf.py --docx <report.docx> --pdf <report.pdf> --render-pngs --out-dir <pages_dir> [--changed-only] [--scale 1.5] [--pages 1-5]
  - Sandbox-safe render-only from an existing PDF (opt-in human preview):
      python scripts/export_and_render_pdf.py --pdf <report.pdf> --render-only --out-dir <pages_dir> [--changed-only] [--scale 1.5] [--pages 1-5]

Word COM Hardening & Hygiene Ordering (--update-docx):
  1. Pre-checks for active/stale Word lockfiles (~$<stem>.docx or ~$<stem[2:]>.docx)
     and fails fast with an actionable error (override stale lockfiles only with --ignore-stale-lock).
  2. Sets word.AutomationSecurity = 3 (msoAutomationSecurityForceDisable) to prevent
     macro dialogs/hazards.
  3. Runs a 2-pass Repaginate + TOC/LOT/LOF + StoryRanges field update while locking
     TOC 1..3 and Table of Figures styles to the document's target SPVC font/size/19.5pt-exact/dot-leaders.
  4. Saves the updated .docx, closes the document (keeping Word alive), runs
     _post_com_ooxml_hygiene() to re-inject <w:updateFields w:val="true"/>, strip any
     Word theme-font leaks (preserving intentional monospace code/math fonts), and lock
     TOC styles in word/styles.xml.
  5. Re-opens the repaired .docx in ReadOnly mode in the same Word instance and exports
     the PDF so the exported PDF matches the hygienically repaired .docx 100% without
     Word stripping <w:updateFields/> on save.
  6. Falls back automatically to LibreOffice headless (`soffice --headless --convert-to pdf`)
     when running on non-Windows or when MS Word / win32com is unavailable.
  7. Logs every COM warning in structured `com_warnings` instead of swallowing exceptions.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from lxml import etree

try:
    import pypdfium2 as pdfium
except ImportError:
    pdfium = None

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

WD_EXPORT_FORMAT_PDF = 17
WD_EXPORT_OPTIMIZE_PRINT = 0
WD_CREATE_HEADING_BOOKMARKS = 1
MSO_AUTOMATION_SECURITY_FORCE_DISABLE = 3
E_ACCESSDENIED_HR = -2147024891

# Word VBA WdBuiltinStyle integer constants
WD_STYLE_TOC1 = -20
WD_STYLE_TOC2 = -21
WD_STYLE_TOC3 = -22
WD_STYLE_TABLE_OF_FIGURES = -35

# Word VBA paragraph/tab constants
WD_LINE_SPACE_EXACTLY = 4
WD_ALIGN_TAB_RIGHT = 2
WD_TAB_LEADER_DOTS = 1
WD_ALIGN_PARAGRAPH_LEFT = 0

A4_W_DXA = 11906
A4_H_DXA = 16838
A4_W_PT = 595.28
A4_H_PT = 841.89
A4_TOL_PT = 2.5
MAX_CONTENT_WIDTH_IN = 5.77
MAX_CONTENT_WIDTH_PT = MAX_CONTENT_WIDTH_IN * 72.0
MAX_CONTENT_WIDTH_DXA = 8308

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
NS = {"w": W_NS, "m": M_NS}

# Intentional secondary fonts (code blocks & math equations) preserved during OOXML hygiene
PRESERVED_SECONDARY_FONT_KEYS = {"consolas", "couriernew", "courier", "lucidaconsole", "cambriamath", "symbol"}


def _wq(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def _norm_font_key(name: str) -> str:
    return re.sub(r"[\s\-_]+", "", (name or "").strip()).lower()


def _append_warn(com_warnings: list[str], msg: str) -> None:
    if msg not in com_warnings:
        com_warnings.append(msg)


def _find_word_lockfiles(docx_path: Path) -> list[Path]:
    """
    Detect active or stale MS Word lockfiles in the same directory as docx_path.
    On Windows, Word creates '~$<name>' or drops the first 2 characters ('~$<name[2:]>')
    for longer filenames.
    """
    parent = docx_path.parent
    if not parent.is_dir():
        return []
    name = docx_path.name
    candidates = {f"~${name}"}
    if len(docx_path.stem) >= 3:
        candidates.add(f"~${name[2:]}")
    found: list[Path] = []
    for p in parent.glob("~$*.docx"):
        if p.name in candidates or (len(name) > 6 and p.name.endswith(name[2:])):
            found.append(p)
    return sorted(set(found))


def _check_docx_lock_state(
    docx_path: Path,
    update_docx: bool,
    com_warnings: list[str],
    ignore_stale_lock: bool = False,
) -> None:
    """
    Pre-check for active/stale ~$ lockfiles before invoking Word COM or LibreOffice
    so we fail fast with an actionable error instead of hanging on a locked document.
    """
    lockfiles = _find_word_lockfiles(docx_path)
    is_locked = False
    if update_docx:
        try:
            with open(docx_path, "r+b"):
                pass
        except (PermissionError, OSError):
            is_locked = True

    if is_locked:
        lf_str = ", ".join(p.name for p in lockfiles) if lockfiles else "(OS file handle lock)"
        raise RuntimeError(
            f"DOCX file is actively locked by another process ({lf_str}): {docx_path}. "
            "Close Microsoft Word (or any viewer locking this file) and re-run."
        )

    if lockfiles:
        lf_paths = ", ".join(str(p) for p in lockfiles)
        if not ignore_stale_lock:
            raise RuntimeError(
                f"Word lockfile(s) detected for {docx_path.name}: {lf_paths}. "
                "Close Microsoft Word if the document is open, or delete the stale ~$*.docx lockfile "
                "(or pass --ignore-stale-lock if confirmed stale) and re-run."
            )
        warn_msg = (
            f"Stale Word lockfile(s) bypassed via --ignore-stale-lock: {lf_paths}. "
            "Deleting stale ~$*.docx lockfiles is recommended."
        )
        _append_warn(com_warnings, warn_msg)
        print(f"[WARN] {warn_msg}", file=sys.stderr)


def _detect_docx_target_font(docx_path: Path, com_warnings: list[str]) -> tuple[str, float]:
    """Read target font name and body font size (pt) from word/styles.xml docDefaults."""
    font_name = "TH Sarabun New"
    body_sz = 16.0
    try:
        with zipfile.ZipFile(docx_path, "r") as zf:
            if "word/styles.xml" in zf.namelist():
                styles_xml = etree.fromstring(zf.read("word/styles.xml"))
                rPr = styles_xml.find(".//w:docDefaults/w:rPrDefault/w:rPr", namespaces=NS)
                if rPr is not None:
                    rf = rPr.find("w:rFonts", namespaces=NS)
                    if rf is not None:
                        detected = rf.get(_wq("cs")) or rf.get(_wq("ascii"))
                        if detected:
                            font_name = detected
                    sz = rPr.find("w:szCs", namespaces=NS)
                    if sz is None:
                        sz = rPr.find("w:sz", namespaces=NS)
                    if sz is not None and sz.get(_wq("val")):
                        try:
                            body_sz = int(sz.get(_wq("val"))) / 2.0
                        except ValueError as exc:
                            _append_warn(com_warnings, f"Invalid docDefaults font size value: {exc}")
    except Exception as exc:
        _append_warn(com_warnings, f"Failed to detect target font from styles.xml (using default '{font_name}'): {exc}")
    return font_name, body_sz


def _apply_com_font_safe(font_obj, font_name: str, body_sz: float, *, reset_italic: bool = False) -> None:
    """
    Set Word COM Font properties safely attribute-by-attribute so optional BiDi/FarEast
    properties (which raise OLE 0x800a16d4 when EastAsian/RTL language packs are not enabled)
    never abort setting Name, Size, Bold, and Color.
    """
    font_obj.Name = font_name
    for attr in ("NameBi", "NameFarEast", "NameAscii", "NameOther"):
        try:
            setattr(font_obj, attr, font_name)
        except Exception:
            pass
    font_obj.Size = body_sz
    try:
        font_obj.SizeBi = body_sz
    except Exception:
        pass
    font_obj.Bold = False
    try:
        font_obj.BoldBi = False
    except Exception:
        pass
    if reset_italic:
        font_obj.Italic = False
        try:
            font_obj.ItalicBi = False
        except Exception:
            pass
    font_obj.Color = 0  # wdColorBlack


def _enforce_toc_styles_com(doc, font_name: str, body_sz: float, com_warnings: list[str]) -> None:
    """
    Explicitly enforce target font/size/No-Spacing/19.5pt-exact/dot-leader tab stops
    on Word's built-in TOC 1..3 and Table of Figures styles via COM, disabling
    AutomaticallyUpdate so Thai Normal.dotm never overrides them with Angsana New 20 pt.
    """
    style_specs = [
        (WD_STYLE_TOC1, "TOC 1", 0.35 * 72.0, -0.35 * 72.0),
        (WD_STYLE_TOC2, "TOC 2", 0.65 * 72.0, -0.40 * 72.0),
        (WD_STYLE_TOC3, "TOC 3", 1.00 * 72.0, -0.50 * 72.0),
        (WD_STYLE_TABLE_OF_FIGURES, "Table of Figures", 0.72 * 72.0, -0.72 * 72.0),
    ]
    for builtin_id, fallback_name, left_pt, first_pt in style_specs:
        st = None
        last_err: Exception | None = None
        for key in (builtin_id, fallback_name, fallback_name.lower()):
            try:
                st = doc.Styles(key)
                break
            except Exception as exc:
                last_err = exc
                continue
        if st is None:
            _append_warn(com_warnings, f"Could not resolve Word built-in style '{fallback_name}': {last_err}")
            continue
        try:
            st.AutomaticallyUpdate = False
        except Exception as exc:
            _append_warn(com_warnings, f"Style '{fallback_name}': failed to disable AutomaticallyUpdate: {exc}")
        try:
            _apply_com_font_safe(st.Font, font_name, body_sz, reset_italic=True)
        except Exception as exc:
            _append_warn(com_warnings, f"Style '{fallback_name}': failed to enforce font properties: {exc}")
        try:
            pf = st.ParagraphFormat
            pf.Alignment = WD_ALIGN_PARAGRAPH_LEFT
            pf.SpaceBefore = 0
            pf.SpaceAfter = 0
            pf.LineSpacingRule = WD_LINE_SPACE_EXACTLY
            pf.LineSpacing = 19.5
            pf.LeftIndent = left_pt
            pf.FirstLineIndent = first_pt
            pf.TabStops.ClearAll()
            pf.TabStops.Add(
                Position=MAX_CONTENT_WIDTH_PT,
                Alignment=WD_ALIGN_TAB_RIGHT,
                Leader=WD_TAB_LEADER_DOTS,
            )
        except Exception as exc:
            _append_warn(com_warnings, f"Style '{fallback_name}': failed to enforce paragraph/tab properties: {exc}")


def _clean_toc_range_paragraphs_com(doc, font_name: str, body_sz: float, com_warnings: list[str]) -> None:
    """
    Strip any paragraph/run-level theme font or spacing overrides that Word injects
    into populated TOC/LOT/LOF entries during toc.Update() / tof.Update().
    """
    ranges = []
    try:
        for toc in doc.TablesOfContents:
            ranges.append(("TOC", toc.Range))
    except Exception as exc:
        _append_warn(com_warnings, f"Failed enumerating TablesOfContents: {exc}")
    try:
        for tof in doc.TablesOfFigures:
            ranges.append(("TOF", tof.Range))
    except Exception as exc:
        _append_warn(com_warnings, f"Failed enumerating TablesOfFigures: {exc}")

    for kind, rng in ranges:
        try:
            _apply_com_font_safe(rng.Font, font_name, body_sz, reset_italic=False)
        except Exception as exc:
            _append_warn(com_warnings, f"{kind} range font cleanup warning: {exc}")

        para_fmt_errs = 0
        para_font_errs = 0
        try:
            for para in rng.Paragraphs:
                try:
                    pf = para.Format
                    pf.SpaceBefore = 0
                    pf.SpaceAfter = 0
                    pf.LineSpacingRule = WD_LINE_SPACE_EXACTLY
                    pf.LineSpacing = 19.5
                    # Align wrapped 2nd line of LOT ('ตารางที่ X  ') / LOF ('ภาพที่ X ') directly under first title char
                    ptxt = (para.Range.Text or "").lstrip()
                    if ptxt.startswith("ตารางที่") or ptxt.startswith("ตาราง "):
                        pf.LeftIndent = 0.78 * 72.0
                        pf.FirstLineIndent = -0.78 * 72.0
                    elif ptxt.startswith("ภาพที่") or ptxt.startswith("ภาพ "):
                        pf.LeftIndent = 0.56 * 72.0
                        pf.FirstLineIndent = -0.56 * 72.0
                    pf.TabStops.ClearAll()
                    pf.TabStops.Add(
                        Position=MAX_CONTENT_WIDTH_PT,
                        Alignment=WD_ALIGN_TAB_RIGHT,
                        Leader=WD_TAB_LEADER_DOTS,
                    )
                except Exception:
                    para_fmt_errs += 1
                try:
                    _apply_com_font_safe(para.Range.Font, font_name, body_sz, reset_italic=False)
                except Exception:
                    para_font_errs += 1
        except Exception as exc:
            _append_warn(com_warnings, f"{kind} paragraph iteration warning: {exc}")

        if para_fmt_errs > 0:
            _append_warn(com_warnings, f"{kind}: failed to lock paragraph format on {para_fmt_errs} entry paragraph(s).")
        if para_font_errs > 0:
            _append_warn(com_warnings, f"{kind}: failed to lock font on {para_font_errs} entry paragraph(s).")


def _update_all_stories_and_tocs(doc, font_name: str, body_sz: float, com_warnings: list[str]) -> None:
    """Run one complete TOC/TOF + StoryRanges field update while preserving SPVC styling."""
    _enforce_toc_styles_com(doc, font_name, body_sz, com_warnings)
    doc.Repaginate()
    for toc in doc.TablesOfContents:
        toc.Update()
    for tof in doc.TablesOfFigures:
        tof.Update()
    _enforce_toc_styles_com(doc, font_name, body_sz, com_warnings)
    _clean_toc_range_paragraphs_com(doc, font_name, body_sz, com_warnings)
    doc.Fields.Update()
    story_errs = 0
    for story in doc.StoryRanges:
        rng = story
        while rng is not None:
            try:
                rng.Fields.Update()
            except Exception:
                story_errs += 1
            rng = rng.NextStoryRange
    if story_errs > 0:
        _append_warn(com_warnings, f"StoryRanges field update raised {story_errs} warning(s).")
    doc.Repaginate()


def _set_xml_rfonts(rPr: etree._Element, font_name: str, size_half_pts: str | None = None) -> None:
    rf = rPr.find("w:rFonts", namespaces=NS)
    if rf is None:
        rf = etree.SubElement(rPr, _wq("rFonts"))
    for ta in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme"):
        if _wq(ta) in rf.attrib:
            del rf.attrib[_wq(ta)]
    rf.set(_wq("ascii"), font_name)
    rf.set(_wq("hAnsi"), font_name)
    rf.set(_wq("cs"), font_name)
    rf.set(_wq("eastAsia"), font_name)
    if size_half_pts is not None:
        for tag in ("sz", "szCs"):
            el = rPr.find(f"w:{tag}", namespaces=NS)
            if el is None:
                el = etree.SubElement(rPr, _wq(tag))
            el.set(_wq("val"), size_half_pts)


def _is_preserved_secondary_rfonts(rf: etree._Element) -> bool:
    """Preserve intentional monospace code-block fonts and math/symbol fonts during hygiene."""
    vals = [rf.get(_wq(slot)) for slot in ("ascii", "hAnsi", "cs", "eastAsia") if rf.get(_wq(slot))]
    if not vals:
        return False
    return all(_norm_font_key(v) in PRESERVED_SECONDARY_FONT_KEYS for v in vals)


def _post_com_ooxml_hygiene(
    docx_path: Path,
    font_name: str,
    body_sz: float,
    com_warnings: list[str] | None = None,
) -> None:
    """
    Post-process Word-saved .docx to:
    1. Re-inject <w:updateFields w:val="true"/> into word/settings.xml (Word COM strips it on Save).
    2. Strip any theme-font attributes (*Theme) and autoRedefine/wrong fonts that Word COM
       may have written into word/styles.xml or word/document.xml, while preserving
       authorized monospace code fonts (Consolas/Courier New) and math fonts (Cambria Math).
    3. Ensure TOC1..3 and TableofFigures styles exist with right dot-leader tab stop at 5.77 in,
       0 pt before/after spacing, and target font/size.
    """
    half_pts = str(int(round(body_sz * 2)))
    toc_specs = {
        "TOC1": ("toc 1", 504, 504),
        "TOC2": ("toc 2", 936, 576),
        "TOC3": ("toc 3", 1440, 720),
        "TableofFigures": ("table of figures", 1037, 1037),
    }

    tmp_fd, tmp_name = tempfile.mkstemp(suffix=".docx", dir=str(docx_path.parent))
    os.close(tmp_fd)
    tmp_path = Path(tmp_name)
    try:
        with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                raw = zin.read(item.filename)

                if item.filename == "word/settings.xml":
                    root = etree.fromstring(raw)
                    uf = root.find("w:updateFields", namespaces=NS)
                    if uf is None:
                        uf = etree.SubElement(root, _wq("updateFields"))
                    uf.set(_wq("val"), "true")
                    raw = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

                elif item.filename == "word/styles.xml":
                    root = etree.fromstring(raw)
                    seen_toc_ids: set[str] = set()
                    for st in root.findall("w:style", namespaces=NS):
                        sid = st.get(_wq("styleId")) or ""
                        if sid in toc_specs:
                            seen_toc_ids.add(sid)
                            ar = st.find("w:autoRedefine", namespaces=NS)
                            if ar is not None:
                                st.remove(ar)
                            pPr = st.find("w:pPr", namespaces=NS)
                            if pPr is None:
                                pPr = etree.SubElement(st, _wq("pPr"))
                            sp = pPr.find("w:spacing", namespaces=NS)
                            if sp is None:
                                sp = etree.SubElement(pPr, _wq("spacing"))
                            sp.set(_wq("before"), "0")
                            sp.set(_wq("after"), "0")
                            sp.set(_wq("line"), "390")
                            sp.set(_wq("lineRule"), "exact")
                            tabs = pPr.find("w:tabs", namespaces=NS)
                            if tabs is not None:
                                pPr.remove(tabs)
                            tabs = etree.SubElement(pPr, _wq("tabs"))
                            tab = etree.SubElement(tabs, _wq("tab"))
                            tab.set(_wq("val"), "right")
                            tab.set(_wq("leader"), "dot")
                            tab.set(_wq("pos"), str(MAX_CONTENT_WIDTH_DXA))
                            rPr = st.find("w:rPr", namespaces=NS)
                            if rPr is None:
                                rPr = etree.SubElement(st, _wq("rPr"))
                            _set_xml_rfonts(rPr, font_name, half_pts)
                        elif sid in ("Normal", "Heading1", "Heading2", "Heading3", "Header", "Footer", "Hyperlink"):
                            ar = st.find("w:autoRedefine", namespaces=NS)
                            if ar is not None:
                                st.remove(ar)
                            rPr = st.find("w:rPr", namespaces=NS)
                            if rPr is not None and rPr.find("w:rFonts", namespaces=NS) is not None:
                                _set_xml_rfonts(rPr, font_name, None)

                    for sid, (bname, left_dxa, hang_dxa) in toc_specs.items():
                        if sid not in seen_toc_ids:
                            st = etree.SubElement(root, _wq("style"))
                            st.set(_wq("type"), "paragraph")
                            st.set(_wq("styleId"), sid)
                            nm = etree.SubElement(st, _wq("name"))
                            nm.set(_wq("val"), bname)
                            bo = etree.SubElement(st, _wq("basedOn"))
                            bo.set(_wq("val"), "Normal")
                            pPr = etree.SubElement(st, _wq("pPr"))
                            sp = etree.SubElement(pPr, _wq("spacing"))
                            sp.set(_wq("before"), "0")
                            sp.set(_wq("after"), "0")
                            sp.set(_wq("line"), "390")
                            sp.set(_wq("lineRule"), "exact")
                            ind = etree.SubElement(pPr, _wq("ind"))
                            ind.set(_wq("left"), str(left_dxa))
                            ind.set(_wq("hanging"), str(hang_dxa))
                            tabs = etree.SubElement(pPr, _wq("tabs"))
                            tab = etree.SubElement(tabs, _wq("tab"))
                            tab.set(_wq("val"), "right")
                            tab.set(_wq("leader"), "dot")
                            tab.set(_wq("pos"), str(MAX_CONTENT_WIDTH_DXA))
                            rPr = etree.SubElement(st, _wq("rPr"))
                            _set_xml_rfonts(rPr, font_name, half_pts)

                    raw = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

                elif item.filename == "word/document.xml":
                    root = etree.fromstring(raw)
                    # Enforce exact TH Sarabun New body_sz / black / 0-0-390-exact (19.5 pt) on populated TOC/LOT/LOF paragraphs
                    toc_style_ids = {"TOC1", "TOC2", "TOC3", "TableofFigures"}
                    for p in root.xpath(".//w:p", namespaces=NS):
                        pPr = p.find("w:pPr", namespaces=NS)
                        if pPr is None:
                            continue
                        ps = pPr.find("w:pStyle", namespaces=NS)
                        sid = ps.get(_wq("val")) if ps is not None else ""
                        if sid in toc_style_ids:
                            sp = pPr.find("w:spacing", namespaces=NS)
                            if sp is None:
                                sp = etree.SubElement(pPr, _wq("spacing"))
                            sp.set(_wq("before"), "0")
                            sp.set(_wq("after"), "0")
                            sp.set(_wq("line"), "390")
                            sp.set(_wq("lineRule"), "exact")
                            for rPr in p.xpath(".//w:rPr", namespaces=NS):
                                _set_xml_rfonts(rPr, font_name, half_pts)
                                col = rPr.find("w:color", namespaces=NS)
                                if col is not None:
                                    col.set(_wq("val"), "000000")

                    for rPr in root.xpath(".//w:rPr[w:rFonts]", namespaces=NS):
                        rf = rPr.find("w:rFonts", namespaces=NS)
                        if rf is None:
                            continue
                        has_theme = any(
                            rf.get(_wq(ta)) for ta in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme")
                        )
                        if not has_theme and _is_preserved_secondary_rfonts(rf):
                            continue
                        has_other_font = any(
                            rf.get(_wq(slot)) and rf.get(_wq(slot)).lower() != font_name.lower()
                            for slot in ("ascii", "hAnsi", "cs", "eastAsia")
                        )
                        if has_theme or has_other_font:
                            _set_xml_rfonts(rPr, font_name, None)

                    # Guard & lock ISO A4 <w:pgSz> (w:code='9', exact twips, explicit w:orient) across all sections
                    for s_idx, sectPr in enumerate(root.xpath(".//w:sectPr", namespaces=NS), start=1):
                        pgSz = sectPr.find("w:pgSz", namespaces=NS)
                        if pgSz is None:
                            continue
                        try:
                            sw = int(pgSz.get(_wq("w")) or 0)
                            sh = int(pgSz.get(_wq("h")) or 0)
                        except ValueError:
                            sw, sh = 0, 0
                        orient = (pgSz.get(_wq("orient")) or "").lower()
                        is_land_a4 = abs(sw - A4_H_DXA) <= 40 and abs(sh - A4_W_DXA) <= 40
                        is_port_a4 = abs(sw - A4_W_DXA) <= 40 and abs(sh - A4_H_DXA) <= 40
                        if is_land_a4:
                            pgSz.set(_wq("w"), str(A4_H_DXA))
                            pgSz.set(_wq("h"), str(A4_W_DXA))
                            pgSz.set(_wq("orient"), "landscape")
                            pgSz.set(_wq("code"), "9")
                        elif is_port_a4:
                            pgSz.set(_wq("w"), str(A4_W_DXA))
                            pgSz.set(_wq("h"), str(A4_H_DXA))
                            pgSz.set(_wq("orient"), "portrait")
                            pgSz.set(_wq("code"), "9")
                        else:
                            if com_warnings is not None:
                                _append_warn(
                                    com_warnings,
                                    f"Post-COM section {s_idx} had non-A4 pgSz ({sw}x{sh} dxa, orient={orient!r}); clamped back to A4.",
                                )
                            if orient == "landscape" or sw > sh:
                                pgSz.set(_wq("w"), str(A4_H_DXA))
                                pgSz.set(_wq("h"), str(A4_W_DXA))
                                pgSz.set(_wq("orient"), "landscape")
                            else:
                                pgSz.set(_wq("w"), str(A4_W_DXA))
                                pgSz.set(_wq("h"), str(A4_H_DXA))
                                pgSz.set(_wq("orient"), "portrait")
                            pgSz.set(_wq("code"), "9")

                    raw = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

                elif item.filename.startswith(("word/header", "word/footer")) and item.filename.endswith(".xml"):
                    root = etree.fromstring(raw)
                    changed = False
                    for rPr in root.xpath(".//w:rPr[w:rFonts]", namespaces=NS):
                        rf = rPr.find("w:rFonts", namespaces=NS)
                        if rf is None:
                            continue
                        has_theme = any(
                            rf.get(_wq(ta)) for ta in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme")
                        )
                        has_other_font = any(
                            rf.get(_wq(slot)) and rf.get(_wq(slot)).lower() != font_name.lower()
                            for slot in ("ascii", "hAnsi", "cs", "eastAsia")
                        )
                        if has_theme or has_other_font:
                            _set_xml_rfonts(rPr, font_name, None)
                            changed = True
                    if changed:
                        raw = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

                zout.writestr(item, raw)

        shutil.move(str(tmp_path), str(docx_path))
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError as exc:
                print(f"[WARN] Could not delete temp file {tmp_path}: {exc}", file=sys.stderr)


def _find_libreoffice_binary() -> str | None:
    """Locate LibreOffice `soffice` / `libreoffice` binary for cross-platform headless fallback."""
    for name in ("soffice", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found
    candidates = [
        Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
        Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
        Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
        Path("/usr/bin/soffice"),
        Path("/usr/bin/libreoffice"),
    ]
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


def export_docx_via_libreoffice(
    docx_path: Path,
    pdf_path: Path,
    update_docx: bool = False,
    ignore_stale_lock: bool = False,
) -> dict[str, Any]:
    """
    Cross-platform headless fallback: convert .docx to .pdf via LibreOffice
    (`soffice --headless --convert-to pdf`).
    """
    com_warnings: list[str] = []
    if not docx_path.is_file():
        raise FileNotFoundError(f"Input .docx not found: {docx_path}")

    _check_docx_lock_state(
        docx_path,
        update_docx=update_docx,
        com_warnings=com_warnings,
        ignore_stale_lock=ignore_stale_lock,
    )

    soffice = _find_libreoffice_binary()
    if not soffice:
        raise RuntimeError(
            "LibreOffice (`soffice`) binary not found. Install LibreOffice for headless fallback "
            "or run with Microsoft Word on Windows (--backend word)."
        )

    if update_docx:
        _append_warn(
            com_warnings,
            "LibreOffice headless fallback exported PDF without saving updated Word TOC/LOT/LOF fields back into .docx.",
        )

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="spvc_lo_") as tmp_dir:
        tmp_dir_p = Path(tmp_dir)
        profile_dir = tmp_dir_p / "profile"
        out_dir = tmp_dir_p / "out"
        out_dir.mkdir(parents=True, exist_ok=True)
        profile_uri = profile_dir.resolve().as_uri()

        cmd = [
            soffice,
            "--headless",
            "--norestore",
            "--nolockcheck",
            f"-env:UserInstallation={profile_uri}",
            "--convert-to",
            "pdf",
            "--outdir",
            str(out_dir),
            str(docx_path.resolve()),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
        if proc.returncode != 0:
            err_tail = (proc.stderr or proc.stdout or "").strip()[:400]
            raise RuntimeError(f"LibreOffice headless PDF export failed (rc={proc.returncode}): {err_tail}")

        produced = out_dir / f"{docx_path.stem}.pdf"
        if not produced.is_file():
            pdfs = list(out_dir.glob("*.pdf"))
            if not pdfs:
                raise RuntimeError("LibreOffice finished with rc=0 but produced no PDF file.")
            produced = pdfs[0]
        shutil.move(str(produced), str(pdf_path))

    pdf_pages, non_a4_pages, landscape_pages = _audit_pdf_page_sizes(pdf_path, com_warnings)
    return {
        "backend": "libreoffice",
        "docx": str(docx_path.resolve()),
        "pdf": str(pdf_path.resolve()),
        "pdf_pages": pdf_pages,
        "non_a4_pages": non_a4_pages,
        "landscape_pages": landscape_pages,
        "com_warnings": com_warnings,
        "hygiene_applied": False,
        "pngs_rendered": 0,
    }


def _audit_pdf_page_sizes(
    pdf_path: Path,
    com_warnings: list[str],
) -> tuple[int | None, list[dict[str, Any]], list[int]]:
    """Count PDF pages and verify every page conforms to ISO A4 (595.3x841.9 pt portrait or 841.9x595.3 pt landscape)."""
    non_a4: list[dict[str, Any]] = []
    landscape: list[int] = []
    if not pdf_path.is_file() or pdfium is None:
        return None, non_a4, landscape
    try:
        pdf = pdfium.PdfDocument(str(pdf_path))
        try:
            total = len(pdf)
            for idx in range(total):
                page = pdf[idx]
                try:
                    w = round(float(page.get_width()), 1)
                    h = round(float(page.get_height()), 1)
                finally:
                    page.close()
                if abs(w - A4_W_PT) <= A4_TOL_PT and abs(h - A4_H_PT) <= A4_TOL_PT:
                    continue
                if abs(w - A4_H_PT) <= A4_TOL_PT and abs(h - A4_W_PT) <= A4_TOL_PT:
                    landscape.append(idx + 1)
                else:
                    non_a4.append({"page": idx + 1, "width_pt": w, "height_pt": h})
            if non_a4:
                _append_warn(
                    com_warnings,
                    f"Exported PDF contains {len(non_a4)} non-A4 page(s): {non_a4[:5]}",
                )
            return total, non_a4, landscape
        finally:
            pdf.close()
    except Exception as exc:
        _append_warn(com_warnings, f"Could not audit PDF page sizes via pypdfium2: {exc}")
        return None, non_a4, landscape


def _count_pdf_pages(pdf_path: Path, com_warnings: list[str]) -> int | None:
    total, _, _ = _audit_pdf_page_sizes(pdf_path, com_warnings)
    return total


def export_docx_via_word_com(
    docx_path: Path,
    pdf_path: Path,
    update_docx: bool = False,
    ignore_stale_lock: bool = False,
) -> dict[str, Any]:
    """
    Open .docx in Microsoft Word via COM with hardened settings (AutomationSecurity=3,
    lockfile pre-check), run 2-pass TOC/LOT/LOF updates, apply OOXML hygiene BEFORE
    final PDF export when --update-docx is enabled so the exported PDF matches the
    repaired .docx 100%, and return structured status + com_warnings.
    """
    import pythoncom
    import pywintypes
    import win32com.client

    com_warnings: list[str] = []
    hygiene_applied = False

    if not docx_path.is_file():
        raise FileNotFoundError(f"Input .docx not found: {docx_path}")

    _check_docx_lock_state(
        docx_path,
        update_docx=update_docx,
        com_warnings=com_warnings,
        ignore_stale_lock=ignore_stale_lock,
    )
    font_name, body_sz = _detect_docx_target_font(docx_path, com_warnings)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    pythoncom.CoInitialize()
    word = None
    doc = None
    try:
        try:
            word = win32com.client.DispatchEx("Word.Application")
        except pywintypes.com_error as exc:
            if exc.hresult == E_ACCESSDENIED_HR:
                raise PermissionError(
                    "Microsoft Word COM activation was denied (E_ACCESSDENIED / -2147024891). "
                    "This happens inside the Windows AppContainer sandbox. "
                    "Re-run this script outside the sandbox (BypassSandbox: true), use --backend libreoffice, "
                    "or use --render-only on an existing PDF."
                ) from exc
            raise

        word.Visible = False
        word.DisplayAlerts = 0  # wdAlertsNone
        try:
            word.AutomationSecurity = 3  # MSO_AUTOMATION_SECURITY_FORCE_DISABLE: disable all macros
        except Exception as exc:
            _append_warn(com_warnings, f"Failed to set word.AutomationSecurity=3: {exc}")

        doc = word.Documents.Open(
            FileName=str(docx_path.resolve()),
            ConfirmConversions=False,
            ReadOnly=not update_docx,
            AddToRecentFiles=False,
        )

        # Pass 1 & Pass 2: Full TOC/LOT/LOF + StoryRanges updates with SPVC style lock
        _update_all_stories_and_tocs(doc, font_name, body_sz, com_warnings)
        _update_all_stories_and_tocs(doc, font_name, body_sz, com_warnings)

        # Final page-number sync & style lock
        for toc in doc.TablesOfContents:
            try:
                toc.UpdatePageNumbers()
            except Exception as exc:
                _append_warn(com_warnings, f"toc.UpdatePageNumbers failed (fell back to Update): {exc}")
                toc.Update()
        for tof in doc.TablesOfFigures:
            try:
                tof.UpdatePageNumbers()
            except Exception as exc:
                _append_warn(com_warnings, f"tof.UpdatePageNumbers failed (fell back to Update): {exc}")
                tof.Update()
        _enforce_toc_styles_com(doc, font_name, body_sz, com_warnings)
        _clean_toc_range_paragraphs_com(doc, font_name, body_sz, com_warnings)
        doc.Repaginate()

        if update_docx:
            # Save updated .docx, close document handle (keeping Word process alive),
            # run OOXML hygiene on closed .docx, then re-open ReadOnly to export the
            # exact repaired .docx to PDF without Word re-stripping <w:updateFields/>!
            doc.Save()
            doc.Close(SaveChanges=0)
            doc = None

            _post_com_ooxml_hygiene(docx_path, font_name, body_sz, com_warnings=com_warnings)
            hygiene_applied = True

            doc = word.Documents.Open(
                FileName=str(docx_path.resolve()),
                ConfirmConversions=False,
                ReadOnly=True,
                AddToRecentFiles=False,
            )
            doc.Repaginate()

        doc.ExportAsFixedFormat(
            OutputFileName=str(pdf_path.resolve()),
            ExportFormat=WD_EXPORT_FORMAT_PDF,
            OpenAfterExport=False,
            OptimizeFor=WD_EXPORT_OPTIMIZE_PRINT,
            CreateBookmarks=WD_CREATE_HEADING_BOOKMARKS,
        )
    finally:
        if doc is not None:
            try:
                doc.Close(SaveChanges=0)
            except Exception as exc:
                _append_warn(com_warnings, f"doc.Close warning: {exc}")
        if word is not None:
            try:
                word.Quit(SaveChanges=0)
            except Exception as exc:
                _append_warn(com_warnings, f"word.Quit warning: {exc}")
        pythoncom.CoUninitialize()

    pdf_pages, non_a4_pages, landscape_pages = _audit_pdf_page_sizes(pdf_path, com_warnings)
    return {
        "backend": "word_com",
        "docx": str(docx_path.resolve()),
        "pdf": str(pdf_path.resolve()),
        "pdf_pages": pdf_pages,
        "non_a4_pages": non_a4_pages,
        "landscape_pages": landscape_pages,
        "com_warnings": com_warnings,
        "hygiene_applied": hygiene_applied,
        "pngs_rendered": 0,
    }


def render_pdf_to_pngs(
    pdf_path: Path,
    out_dir: Path,
    scale: float = 1.5,
    pages_filter: list[int] | None = None,
    compact_summary: bool = True,
    changed_only: bool = False,
) -> dict[str, Any]:
    """
    Opt-in HUMAN PREVIEW ONLY renderer: renders PDF pages to PNGs using pypdfium2 + Pillow.
    NEVER invoked in Zero-Vision --export-only mode or for automated agent QA.
    Supports --changed-only SHA-256 bitmap diff against .render_hashes.json so unchanged
    preview pages are not rewritten.
    """
    if pdfium is None:
        raise RuntimeError("pypdfium2 is required for --render-pngs / --render-only. Install via: pip install pypdfium2")
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    print(
        "[HUMAN PREVIEW ONLY] Rendering PNG preview(s) for human viewing only. "
        "AI agents MUST NEVER inspect PNGs with read_file/Vision; use validate_spvc_docx.py --pdf and inspect_source_data.py.",
        file=sys.stderr,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    hashes_path = out_dir / ".render_hashes.json"
    prev_hashes: dict[str, str] = {}
    if changed_only and hashes_path.is_file():
        try:
            loaded = json.loads(hashes_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                prev_hashes = {str(k): str(v) for k, v in loaded.items()}
        except Exception:
            prev_hashes = {}

    pdf = pdfium.PdfDocument(str(pdf_path))
    total_pages = len(pdf)
    rendered: list[dict[str, Any]] = []
    changed_pages: list[int] = []
    skipped_unchanged = 0
    new_hashes: dict[str, str] = dict(prev_hashes) if (changed_only or pages_filter) else {}

    # Clean stale page_*.png files:
    # - On full non-diff render: wipe all page_*.png so old pages never linger
    # - On --changed-only full render: wipe only trailing pages > total_pages
    if not pages_filter:
        for stale in out_dir.glob("page_*.png"):
            remove_it = not changed_only
            if changed_only:
                m_pg = re.match(r"^page_(\d+)\.png$", stale.name)
                if m_pg and int(m_pg.group(1)) > total_pages:
                    remove_it = True
                    new_hashes.pop(stale.name, None)
            if remove_it:
                try:
                    stale.unlink()
                except OSError as exc:
                    print(f"[WARN] Could not remove stale preview PNG {stale}: {exc}", file=sys.stderr)

    try:
        target_indices = (
            [p - 1 for p in pages_filter if 1 <= p <= total_pages]
            if pages_filter
            else list(range(total_pages))
        )
        for idx in target_indices:
            page = pdf[idx]
            try:
                pil_img = page.render(scale=scale).to_pil()
                fname = f"page_{idx + 1:03d}.png"
                out_png = out_dir / fname
                h = hashlib.sha256()
                h.update(f"{pil_img.size[0]}x{pil_img.size[1]}:{pil_img.mode}:".encode("ascii"))
                h.update(pil_img.tobytes())
                digest = h.hexdigest()

                if changed_only and prev_hashes.get(fname) == digest and out_png.is_file():
                    skipped_unchanged += 1
                    new_hashes[fname] = digest
                    continue

                pil_img.save(str(out_png), format="PNG")
                new_hashes[fname] = digest
                changed_pages.append(idx + 1)
                rendered.append(
                    {
                        "page": idx + 1,
                        "path": str(out_png),
                        "width_px": pil_img.size[0],
                        "height_px": pil_img.size[1],
                        "sha256": digest[:16],
                    }
                )
            finally:
                page.close()
    finally:
        pdf.close()

    try:
        hashes_path.write_text(
            json.dumps(new_hashes, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
    except OSError as exc:
        print(f"[WARN] Could not write render hash cache {hashes_path}: {exc}", file=sys.stderr)

    summary: dict[str, Any] = {
        "human_preview_only": True,
        "agent_policy": "DO_NOT_INSPECT_PNGS_WITH_VISION",
        "pdf": pdf_path.name if compact_summary else str(pdf_path.resolve()),
        "out_dir": str(out_dir.resolve()),
        "pdf_pages": total_pages,
        "pngs_rendered": len(rendered),
        "scale": scale,
    }
    if changed_only:
        summary["changed_only"] = True
        summary["pngs_skipped_unchanged"] = skipped_unchanged
        summary["changed_pages"] = changed_pages
    if not compact_summary:
        summary["pages"] = rendered

    summary_json_text = (
        json.dumps(summary, ensure_ascii=False, separators=(",", ":"))
        if compact_summary
        else json.dumps(summary, ensure_ascii=False, indent=2)
    )
    (out_dir / "render_summary.json").write_text(summary_json_text, encoding="utf-8")
    return summary


def _parse_pages_arg(raw: str | None) -> list[int] | None:
    if not raw:
        return None
    out: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return sorted(set(out))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Export SPVC .docx to PDF via Microsoft Word COM / LibreOffice fallback (Zero-Vision --export-only default). "
            "PNG rendering is strictly opt-in for human preview via --render-pngs or --render-only."
        ),
        epilog=(
            "ZERO-VISION GUARDRAIL: Default mode exports PDF ONLY (0 PNGs rendered). "
            "--render-pngs / --render-only are strictly for human preview; AI agents must NEVER inspect PNGs with Vision."
        ),
    )
    parser.add_argument(
        "--docx",
        "--input",
        "-i",
        dest="docx",
        default=None,
        help="Path to input .docx file (required unless --render-only).",
    )
    parser.add_argument(
        "--pdf",
        "-p",
        required=True,
        help="Path to output (or existing, if --render-only) .pdf file.",
    )
    parser.add_argument(
        "--update-docx",
        action="store_true",
        help="Save updated TOC/LOT/LOF fields & OOXML hygiene back into the .docx before PDF export.",
    )
    parser.add_argument(
        "--export-only",
        action="store_true",
        help="Explicit Zero-Vision mode (already the default): PDF export ONLY (0 PNGs rendered).",
    )
    parser.add_argument(
        "--backend",
        choices=("auto", "word", "libreoffice"),
        default="auto",
        help="PDF export engine: 'auto' (MS Word COM on Windows, fallback to LibreOffice headless), 'word', or 'libreoffice'.",
    )
    parser.add_argument(
        "--ignore-stale-lock",
        action="store_true",
        help="Proceed with warning if a stale ~$*.docx lockfile exists and the .docx is writable.",
    )
    parser.add_argument(
        "--render-pngs",
        action="store_true",
        help="Opt-in HUMAN PREVIEW ONLY (NEVER for agent QA): render PDF pages to --out-dir PNGs.",
    )
    parser.add_argument(
        "--render-only",
        action="store_true",
        help="Opt-in HUMAN PREVIEW ONLY (sandbox-safe): skip export and render existing --pdf to --out-dir PNGs.",
    )
    parser.add_argument(
        "--out-dir",
        "--img-dir",
        "-d",
        dest="out_dir",
        default=None,
        help="Directory for opt-in human preview page_XXX.png images (used ONLY with --render-pngs or --render-only).",
    )
    parser.add_argument(
        "--scale",
        type=float,
        default=1.5,
        help="Render scale factor for opt-in PNG previews (default: 1.5).",
    )
    parser.add_argument(
        "--pages",
        default=None,
        help="Optional page list/ranges for opt-in PNG previews, e.g. '1-5,10,12'.",
    )
    parser.add_argument(
        "--changed-only",
        action="store_true",
        help="Opt-in human preview: compare rendered page SHA-256 bitmap hashes against .render_hashes.json and write only changed PNGs.",
    )
    parser.add_argument(
        "--summary-json",
        default=None,
        help="Optional path to write compact JSON execution summary.",
    )
    parser.add_argument(
        "--summary-compact",
        action="store_true",
        default=True,
        help="Write compact JSON summary (default: True).",
    )
    parser.add_argument(
        "--full-summary",
        action="store_true",
        help="Include verbose per-page list in render_summary.json (opt-in).",
    )
    args = parser.parse_args()

    if args.export_only and (args.render_pngs or args.render_only):
        print(
            "[ERROR] --export-only cannot be combined with --render-pngs or --render-only.",
            file=sys.stderr,
        )
        return 2

    do_export = not args.render_only
    do_render_pngs = bool(args.render_pngs or args.render_only) and not args.export_only
    compact_summary = not args.full_summary

    pdf_path = Path(args.pdf).resolve()
    pages_filter = _parse_pages_arg(args.pages)

    summary: dict[str, Any] = {
        "backend": "render_only" if args.render_only else args.backend,
        "docx": str(Path(args.docx).resolve()) if args.docx else None,
        "pdf": str(pdf_path),
        "pdf_pages": None,
        "com_warnings": [],
        "hygiene_applied": False,
        "pngs_rendered": 0,
    }

    if do_export:
        if not args.docx:
            print("[ERROR] --docx <file.docx> (or --input) is required unless --render-only is specified.", file=sys.stderr)
            return 2
        docx_path = Path(args.docx).resolve()

        use_lo = args.backend == "libreoffice"
        if args.backend == "auto" and sys.platform != "win32":
            use_lo = True

        if use_lo:
            try:
                lo_res = export_docx_via_libreoffice(
                    docx_path,
                    pdf_path,
                    update_docx=args.update_docx,
                    ignore_stale_lock=args.ignore_stale_lock,
                )
                summary.update(lo_res)
            except Exception as exc:
                print(f"[ERROR] LibreOffice PDF export failed: {type(exc).__name__}: {exc}", file=sys.stderr)
                return 1
        else:
            try:
                com_res = export_docx_via_word_com(
                    docx_path,
                    pdf_path,
                    update_docx=args.update_docx,
                    ignore_stale_lock=args.ignore_stale_lock,
                )
                summary.update(com_res)
            except PermissionError as exc:
                print(f"[SANDBOX BLOCKED] {exc}", file=sys.stderr)
                return 3
            except ImportError as exc:
                if args.backend == "auto" and _find_libreoffice_binary():
                    print(f"[WARN] win32com unavailable ({exc}); falling back to LibreOffice headless.", file=sys.stderr)
                    try:
                        lo_res = export_docx_via_libreoffice(
                            docx_path,
                            pdf_path,
                            update_docx=args.update_docx,
                            ignore_stale_lock=args.ignore_stale_lock,
                        )
                        summary.update(lo_res)
                    except Exception as lo_exc:
                        print(f"[ERROR] LibreOffice fallback failed: {type(lo_exc).__name__}: {lo_exc}", file=sys.stderr)
                        return 1
                else:
                    print(f"[ERROR] Word COM unavailable ({exc}) and LibreOffice not found.", file=sys.stderr)
                    return 1
            except Exception as exc:
                # Auto-fallback to LibreOffice only when Word COM class is not installed on the machine
                err_txt = str(exc).lower()
                word_missing = "invalid class string" in err_txt or "-2147221005" in err_txt or "-2147221164" in err_txt
                if args.backend == "auto" and word_missing and _find_libreoffice_binary():
                    print(f"[WARN] Microsoft Word unavailable ({exc}); falling back to LibreOffice headless.", file=sys.stderr)
                    try:
                        lo_res = export_docx_via_libreoffice(
                            docx_path,
                            pdf_path,
                            update_docx=args.update_docx,
                            ignore_stale_lock=args.ignore_stale_lock,
                        )
                        summary.update(lo_res)
                    except Exception as lo_exc:
                        print(f"[ERROR] LibreOffice fallback failed: {type(lo_exc).__name__}: {lo_exc}", file=sys.stderr)
                        return 1
                else:
                    print(f"[ERROR] Word COM export failed: {type(exc).__name__}: {exc}", file=sys.stderr)
                    return 1

    if do_render_pngs:
        if not args.out_dir:
            print("[ERROR] --out-dir <pages_dir> (or --img-dir) is required with --render-pngs / --render-only.", file=sys.stderr)
            return 2
        out_dir = Path(args.out_dir).resolve()
        try:
            render_res = render_pdf_to_pngs(
                pdf_path,
                out_dir,
                scale=args.scale,
                pages_filter=pages_filter,
                compact_summary=compact_summary,
                changed_only=args.changed_only,
            )
            summary["human_preview_only"] = True
            summary["agent_policy"] = "DO_NOT_INSPECT_PNGS_WITH_VISION"
            summary["pdf_pages"] = render_res["pdf_pages"]
            summary["pngs_rendered"] = render_res["pngs_rendered"]
            summary["out_dir"] = render_res["out_dir"]
            summary["scale"] = render_res["scale"]
            if args.changed_only:
                summary["changed_only"] = True
                summary["pngs_skipped_unchanged"] = render_res.get("pngs_skipped_unchanged", 0)
                summary["changed_pages"] = render_res.get("changed_pages", [])
        except Exception as exc:
            print(f"[ERROR] PDF rendering failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1

    if compact_summary:
        # Minified single-line JSON saves tokens vs verbose pretty-printed summaries
        out_summary = {k: v for k, v in summary.items() if v is not None or k in ("pdf_pages",)}
        summary_text = json.dumps(out_summary, ensure_ascii=False, separators=(",", ":"))
    else:
        summary_text = json.dumps(summary, ensure_ascii=False, indent=2)

    if args.summary_json:
        sp = Path(args.summary_json).resolve()
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(summary_text, encoding="utf-8")

    print(summary_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
