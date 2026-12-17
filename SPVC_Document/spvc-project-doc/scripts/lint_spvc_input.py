#!/usr/bin/env python3
"""
SPVC Project Report Pre-Build Input Linter & Modular Loader (v2.1 — Zero-Vision Sandbox-Safe)
=============================================================================================
Validates single-file YAML configs and modular project directories (`meta.yaml` +
`chapters/*.md` or `chapters/*.yaml`, plus YAML `!include <rel_path>` tags) BEFORE
generating `.docx` files. Programmatically audits all referenced images via PIL
(dimensions, DPI, aspect ratio, blank/uniform histogram) so agents NEVER need to
read `.png`/`.jpg` files directly.

CLI:
    python scripts/lint_spvc_input.py --input <yaml_or_dir> [--compact] [--verbose]

Exit codes:
    0 -> Valid (0 errors; informational warnings allowed)
    1 -> Invalid (1 or more errors)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

try:
    from PIL import Image
except Exception:
    Image = None  # type: ignore[assignment]

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

MAX_CONTENT_WIDTH_IN = 5.77
MAX_LANDSCAPE_CONTENT_WIDTH_IN = 9.69
MAX_FIGURE_HEIGHT_IN = 7.20
MAX_LANDSCAPE_FIGURE_HEIGHT_IN = 4.95

VALID_BLOCK_TYPES = frozenset({
    "paragraph",
    "subheading",
    "heading",
    "list",
    "quote",
    "table",
    "figure",
    "code",
    "equation",
})

VALID_SETTING_ENUMS: dict[str, frozenset[str]] = {
    "document_mode": frozenset({"report", "proposal", "manual"}),
    "front_matter_page_numbers": frozenset({"thaiLetters", "none"}),
    "numbering_style": frozenset({"continuous", "by_chapter"}),
    "heading_style": frozenset({"numbered", "unnumbered"}),
    "table_border_style": frozenset({"full_grid", "academic_double"}),
    "body_alignment": frozenset({"thai_distribute", "justify", "left"}),
    "bibliography_alignment": frozenset({"left", "thai_distribute", "justify"}),
}

KNOWN_SETTINGS_KEYS = frozenset({
    "font_name",
    "body_font_size",
    "chapter_title_size",
    "chapter_subtitle_size",
    "h1_size",
    "h2_size",
    "h3_size",
    "front_matter_page_numbers",
    "numbering_style",
    "heading_style",
    "table_prefix",
    "table_border_style",
    "body_alignment",
    "bibliography_alignment",
    "include_approval_page",
    "include_english_abstract",
    "include_acknowledgement",
    "include_toc",
    "include_list_of_tables",
    "include_list_of_figures",
    "document_mode",
    "allow_landscape",
})

KNOWN_TOP_LEVEL_KEYS = frozenset({
    "settings",
    "metadata",
    "abstract_th",
    "abstract_en",
    "acknowledgement",
    "chapters",
    "chapters_dir",
    "bibliography",
    "appendices",
    "author_biography_title",
})

VALID_ORIENTATIONS = frozenset({"portrait", "landscape"})
VALID_TABLE_ALIGNS = frozenset({"left", "center", "right"})
VALID_BLOCK_ALIGNS = frozenset({"left", "center", "right", "justify", "thai_distribute", "thaidistribute"})
VALID_LIST_STYLES = frozenset({"bullet", "numbered", "thai_alpha", "paren_num", "paren_thai", "right_paren"})

REQUIRED_METADATA_KEYS = (
    "project_title_th",
    "college_name_th",
    "level_th",
    "department_th",
)

REF_TOKEN_RE = re.compile(r"\{\{ref:([A-Za-z0-9_.\-]+)\}\}")
PLACEHOLDER_RE = re.compile(r"\[(?!\s*(?:ออนไลน์|online)\s*\])[^\[\]\n]{2,120}\]", re.IGNORECASE)
DRAFT_HEADING_RE = re.compile(r"(\(ถ้ามี\)|\(optional\)|\bTODO\b|\bTBD\b|\bFIXME\b)", re.IGNORECASE)
NATURAL_SORT_RE = re.compile(r"(\d+)")
# OVEC parenthetical Author-Year in-text citations: "(Author. 2563 : 57)" / "(Sommerville. 2016 : 30)" / "(Author, 2020)"
IN_TEXT_CITATION_RE = re.compile(
    r"\(([^()\n]{2,90}?)\s*(?:\.|,)\s*((?:25\d{2}|20\d{2}|19\d{2}))(?:\s*[ก-ฮa-z])?(?:\s*[:;]\s*[^()\n]{1,40})?\)"
)

# Fallback Unicode glyphs missing from TH Sarabun New (triggers SegoeUISymbol embedding)
FORBIDDEN_SYMBOLS: dict[str, str] = {
    "\u2713": "CHECK MARK (✓) -> use 'เครื่องหมายถูก (/)' or '/'",
    "\u2714": "HEAVY CHECK MARK (✔)",
    "\u2717": "BALLOT X (✗)",
    "\u2718": "HEAVY BALLOT X (✘)",
    "\u2610": "BALLOT BOX (☐) -> use '[ ]'",
    "\u2611": "BALLOT BOX WITH CHECK (☑)",
    "\u2612": "BALLOT BOX WITH X (☒)",
    "\u2605": "BLACK STAR (★)",
    "\u2606": "WHITE STAR (☆)",
    "\u2794": "ARROW (➔)",
    "\u279C": "ARROW (➜)",
    "\u27A4": "ARROW (➤)",
}
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF]")

# Markdown chapter parsing regexes
MD_H1_CHAPTER_RE = re.compile(r"^#\s+บทที่\s+(\d+)\s*(?:[:\-–—]\s*|\s+)?(.*)$")
MD_H1_GENERIC_RE = re.compile(r"^#\s+(.+)$")
MD_H2_RE = re.compile(r"^##\s+(?:(\d+(?:\.\d+)+)\s+)?(.+)$")
MD_H3_RE = re.compile(r"^###\s+(.+)$")
MD_H4_RE = re.compile(r"^####\s+(.+)$")
MD_FENCE_RE = re.compile(r"^```([A-Za-z0-9_+\-#.]*)\s*$")
MD_FIGURE_RE = re.compile(
    r'^!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)\s*(?:\{#([A-Za-z0-9_.\-]+)\})?\s*$'
)
MD_BULLET_RE = re.compile(r"^\s*[-*]\s+(.+)$")
MD_NUMBERED_RE = re.compile(r"^\s*\d+\.\s+(.+)$")
MD_THAI_ALPHA_RE = re.compile(r"^\s*[ก-ฮ]\.\s+(.+)$")
MD_QUOTE_RE = re.compile(r"^>\s?(.*)$")
MD_PIPE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$")
MD_COMMENT_RE = re.compile(r"^<!--\s*(.*?)\s*-->$")
MD_TABLE_CAPTION_RE = re.compile(r"^(?:\*\*)?(?:ตาราง(?:ที่\s*\d+(?:\.\d+)?)?|Table)\s*[:：]\s*(.+?)(?:\*\*)?$")
EQ_TAG_RE = re.compile(r"\\tag\{([^}]+)\}\s*$")
SUPPORTED_LATEX_CMDS = frozenset({
    "frac", "sqrt", "bar", "overline", "hat", "sum", "prod", "times", "cdot",
    "div", "pm", "leq", "le", "geq", "ge", "neq", "ne", "approx", "infty",
    "alpha", "beta", "sigma", "mu", "pi", "Delta", "Sigma", "left", "right",
    "text", "mathrm", "mathbf", "quad", "qquad", "tag",
})
SAMPLE_HARDCODED_N_RE = re.compile(
    r"(?:กลุ่มตัวอย่าง[^\n]{0,60}?(?:จำนวน|ทั้งหมด)?\s*(\d{2,5})\s*(?:คน|ราย|ฉบับ)"
    r"|แบบสอบถาม[^\n]{0,40}?จำนวน\s*(\d{2,5})\s*(?:ฉบับ|ชุด|คน))"
)
SAMPLE_PLACEHOLDER_N_RE = re.compile(
    r"(?:\[(?:กรอกข้อมูลจริง|Fill(?:\s+in)?)\s*:[^\[\]]*(?:\bN\b|จำนวนกลุ่มตัวอย่าง|ขนาดกลุ่มตัวอย่าง)[^\[\]]*\]"
    r"|\bN\s*=\s*\[(?:กรอกข้อมูลจริง|Fill(?:\s+in)?))",
    re.IGNORECASE,
)


def _lint_equation_latex(formula: str, loc: str, errors: list[str], warnings: list[str]) -> None:
    """Validate LaTeX equation syntax (balanced braces and supported OMML commands)."""
    depth = 0
    for ch in formula:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                errors.append(f"{loc}.formula: unbalanced '}}' brace in equation.")
                return
    if depth != 0:
        errors.append(f"{loc}.formula: unbalanced '{{' brace in equation (missing {depth} closing '}}').")
    unknown = sorted({m.group(1) for m in re.finditer(r"\\([A-Za-z]+)", formula) if m.group(1) not in SUPPORTED_LATEX_CMDS})
    if unknown:
        warnings.append(f"{loc}.formula: unsupported LaTeX command(s) may render verbatim in OMML: {unknown}")


def _natural_sort_key(path: Path) -> list[Any]:
    parts = NATURAL_SORT_RE.split(path.name.lower())
    return [int(p) if p.isdigit() else p for p in parts]


def _parse_kv_directive(raw: str) -> dict[str, Any]:
    """Parse lightweight key=value or key: value directives inside HTML comments."""
    out: dict[str, Any] = {}
    # Match key="quoted value", key='quoted', or unquoted value (allowing commas for col_widths/split_at_rows)
    token_re = re.compile(
        r'([A-Za-z_][A-Za-z0-9_]*)\s*(?:=|:)\s*(?:"([^"]*)"|\'([^\']*)\'|([^;\s]+))'
    )
    for m in token_re.finditer(raw):
        key = m.group(1).strip()
        val: Any = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else m.group(4).rstrip(","))
        if isinstance(val, str):
            low = val.lower()
            if low == "true":
                val = True
            elif low == "false":
                val = False
        out[key] = val
    if "page_break_before" in raw and "page_break_before" not in out:
        out["page_break_before"] = True
    if "compact" in raw and "compact" not in out:
        out["compact"] = True
    return out


def _split_gfm_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    # Respect escaped \| inside cells
    cells = re.split(r"(?<!\\)\|", s)
    return [c.strip().replace(r"\|", "|").replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n") for c in cells]


def _parse_gfm_align(sep_line: str) -> list[str]:
    cols = _split_gfm_row(sep_line)
    aligns: list[str] = []
    for c in cols:
        c = c.strip()
        left_c = c.startswith(":")
        right_c = c.endswith(":")
        if left_c and right_c:
            aligns.append("center")
        elif right_c:
            aligns.append("right")
        else:
            aligns.append("left")
    return aligns


def parse_markdown_chapter(md_path: Path, fallback_num: int = 1) -> dict[str, Any]:
    """
    Parse a clean SPVC Markdown chapter file (`chapters/ch01.md`) into the standard
    SPVC chapter dictionary structure:
      - Optional YAML frontmatter (`--- ... ---`)
      - `# บทที่ N ...` -> chapter number & title
      - `## 1.1 ...` -> section
      - `### 1.1.1 ...` -> level-2 subheading (`####` -> level-3 subheading)
      - Paragraphs, `- ` / `1. ` / `ก. ` lists, `> ` blockquotes
      - GFM pipe tables (with optional `<!-- table: ... -->` or `**ตาราง:** ...` caption)
      - `![caption](rel_img_path)` figures (with optional `{#id}` / `"source"` / `<!-- figure: ... -->`)
      - Fenced ```lang code blocks
      - `$$ ... $$` display equation blocks
    """
    raw_text = md_path.read_text(encoding="utf-8-sig")
    lines = raw_text.splitlines()

    chapter: dict[str, Any] = {
        "number": fallback_num,
        "title": "",
        "intro_paragraphs": [],
        "sections": [],
        "_source_file": str(md_path),
    }

    idx = 0
    n = len(lines)

    # Optional YAML frontmatter
    if n >= 3 and lines[0].strip() == "---":
        end_fm = None
        for j in range(1, n):
            if lines[j].strip() == "---":
                end_fm = j
                break
        if end_fm is not None:
            fm_text = "\n".join(lines[1:end_fm])
            fm_data = yaml.safe_load(fm_text)
            if isinstance(fm_data, dict):
                if "number" in fm_data:
                    chapter["number"] = fm_data["number"]
                if "title" in fm_data and fm_data["title"] is not None:
                    chapter["title"] = str(fm_data["title"]).strip()
                if "title_lines" in fm_data and isinstance(fm_data["title_lines"], list):
                    chapter["title_lines"] = [str(x) for x in fm_data["title_lines"]]
            idx = end_fm + 1

    current_sec: dict[str, Any] | None = None
    pending_meta: dict[str, Any] = {}
    pending_table_title: str = ""
    para_buf: list[str] = []

    def _emit_block(blk: dict[str, Any]) -> None:
        nonlocal current_sec
        if current_sec is None:
            if blk.get("type") == "paragraph" and not chapter["sections"]:
                chapter["intro_paragraphs"].append(blk["text"])
                return
            current_sec = {"id": "", "title": chapter["title"] or f"บทที่ {chapter['number']}", "blocks": []}
            chapter["sections"].append(current_sec)
        current_sec["blocks"].append(blk)

    def _flush_para() -> None:
        nonlocal para_buf, pending_meta
        if not para_buf:
            return
        text = " ".join(s.strip() for s in para_buf if s.strip()).strip()
        para_buf = []
        if not text:
            return
        blk: dict[str, Any] = {"type": "paragraph", "text": text}
        if pending_meta.get("page_break_before"):
            blk["page_break_before"] = True
        if pending_meta.get("align"):
            blk["align"] = pending_meta["align"]
        pending_meta = {}
        _emit_block(blk)

    while idx < n:
        line = lines[idx]
        stripped = line.strip()

        # Blank line flushes paragraph buffer
        if not stripped:
            _flush_para()
            idx += 1
            continue

        # HTML directive comment: <!-- ... -->
        m_cmt = MD_COMMENT_RE.match(stripped)
        if m_cmt:
            _flush_para()
            body_cmt = m_cmt.group(1).strip()
            # Ignore human/agent reference routing notes (e.g. <!-- Ref: references/ch1_intro.md -->)
            if body_cmt.lower().startswith(("ref:", "reference:", "note:", "todo:")):
                idx += 1
                continue
            # Support `<!-- title_lines: line1 | line2 -->`
            if body_cmt.lower().startswith("title_lines:"):
                raw_tl = body_cmt.split(":", 1)[1]
                chapter["title_lines"] = [t.strip() for t in raw_tl.split("|") if t.strip()]
            else:
                # Strip optional leading scope prefix (table:, figure:, eq:, section:)
                for prefix in ("table:", "figure:", "eq:", "equation:", "section:", "code:"):
                    if body_cmt.lower().startswith(prefix):
                        body_cmt = body_cmt[len(prefix):].strip()
                        break
                pending_meta.update(_parse_kv_directive(body_cmt))
            idx += 1
            continue

        # H1 chapter heading
        if stripped.startswith("# ") and not stripped.startswith("## "):
            _flush_para()
            m_ch = MD_H1_CHAPTER_RE.match(stripped)
            if m_ch:
                chapter["number"] = int(m_ch.group(1))
                t = m_ch.group(2).strip()
                if t:
                    chapter["title"] = t
            else:
                m_g = MD_H1_GENERIC_RE.match(stripped)
                if m_g and not chapter["title"]:
                    chapter["title"] = m_g.group(1).strip()
            idx += 1
            continue

        # H2 section heading
        if stripped.startswith("## ") and not stripped.startswith("### "):
            _flush_para()
            m_h2 = MD_H2_RE.match(stripped)
            if m_h2:
                sec_obj: dict[str, Any] = {
                    "id": (m_h2.group(1) or "").strip(),
                    "title": m_h2.group(2).strip(),
                    "blocks": [],
                }
                if pending_meta.get("page_break_before"):
                    sec_obj["page_break_before"] = True
                pending_meta = {}
                chapter["sections"].append(sec_obj)
                current_sec = sec_obj
            idx += 1
            continue

        # H3 / H4 subheading
        if stripped.startswith("#### "):
            _flush_para()
            m_h4 = MD_H4_RE.match(stripped)
            if m_h4:
                blk = {"type": "subheading", "level": 3, "title": m_h4.group(1).strip()}
                if pending_meta.get("page_break_before"):
                    blk["page_break_before"] = True
                pending_meta = {}
                _emit_block(blk)
            idx += 1
            continue

        if stripped.startswith("### "):
            _flush_para()
            m_h3 = MD_H3_RE.match(stripped)
            if m_h3:
                blk = {
                    "type": "subheading",
                    "level": 2,
                    "title": m_h3.group(1).strip(),
                    "in_toc": bool(pending_meta.get("in_toc", True)),
                }
                if pending_meta.get("page_break_before"):
                    blk["page_break_before"] = True
                pending_meta = {}
                _emit_block(blk)
            idx += 1
            continue

        # Fenced code block ```lang (or rich YAML block escape hatch ```spvc-yaml / ```yaml-block)
        m_fence = MD_FENCE_RE.match(stripped)
        if m_fence:
            _flush_para()
            lang = m_fence.group(1).strip()
            fence_start_line = idx + 1
            code_lines: list[str] = []
            idx += 1
            while idx < n and not lines[idx].strip().startswith("```"):
                code_lines.append(lines[idx])
                idx += 1
            if idx < n:
                idx += 1  # consume closing ```
            if lang.lower() in ("spvc-yaml", "yaml-block"):
                raw_yaml = "\n".join(code_lines).strip()
                if raw_yaml:
                    try:
                        parsed_blk = yaml.safe_load(raw_yaml)
                    except Exception as exc:
                        raise ValueError(
                            f"{md_path.name}:{fence_start_line}: invalid YAML in ```{lang} block: {exc}"
                        ) from exc
                    if isinstance(parsed_blk, dict):
                        if pending_meta.get("page_break_before") and "page_break_before" not in parsed_blk:
                            parsed_blk["page_break_before"] = True
                        _emit_block(parsed_blk)
                    elif isinstance(parsed_blk, list):
                        for b_i, item_blk in enumerate(parsed_blk):
                            if not isinstance(item_blk, dict):
                                raise ValueError(
                                    f"{md_path.name}:{fence_start_line}: ```{lang} list item[{b_i}] must be a YAML mapping."
                                )
                            if b_i == 0 and pending_meta.get("page_break_before") and "page_break_before" not in item_blk:
                                item_blk["page_break_before"] = True
                            _emit_block(item_blk)
                    else:
                        raise ValueError(
                            f"{md_path.name}:{fence_start_line}: ```{lang} must contain a YAML mapping or list of block mappings."
                        )
                pending_meta = {}
                continue
            blk = {
                "type": "code",
                "language": lang,
                "code": "\n".join(code_lines),
            }
            if pending_meta.get("caption"):
                blk["caption"] = str(pending_meta["caption"])
            if pending_meta.get("page_break_before"):
                blk["page_break_before"] = True
            pending_meta = {}
            _emit_block(blk)
            continue

        # Display equation block $$ ... $$
        if stripped.startswith("$$"):
            _flush_para()
            eq_num = str(pending_meta.get("number") or pending_meta.get("eq") or "").strip()
            eq_id = str(pending_meta.get("id") or "").strip()
            if stripped.endswith("$$") and len(stripped) > 4:
                formula = stripped[2:-2].strip()
                idx += 1
            else:
                eq_lines: list[str] = []
                first_rem = stripped[2:].strip()
                if first_rem:
                    eq_lines.append(first_rem)
                idx += 1
                while idx < n:
                    cur = lines[idx].strip()
                    if cur.endswith("$$"):
                        rem = cur[:-2].strip()
                        if rem:
                            eq_lines.append(rem)
                        idx += 1
                        break
                    eq_lines.append(lines[idx].rstrip())
                    idx += 1
                formula = "\n".join(eq_lines).strip()
            m_tag = EQ_TAG_RE.search(formula)
            if m_tag:
                if not eq_num:
                    eq_num = m_tag.group(1).strip()
                formula = formula[: m_tag.start()].strip()
            blk = {"type": "equation", "formula": formula}
            if eq_num:
                blk["number"] = eq_num
            if eq_id:
                blk["id"] = eq_id
            if pending_meta.get("page_break_before"):
                blk["page_break_before"] = True
            pending_meta = {}
            _emit_block(blk)
            continue

        # Figure ![caption](path)
        m_fig = MD_FIGURE_RE.match(stripped)
        if m_fig:
            _flush_para()
            blk = {
                "type": "figure",
                "caption": m_fig.group(1).strip(),
                "path": m_fig.group(2).strip(),
            }
            if m_fig.group(3):
                blk["source"] = m_fig.group(3).strip()
            if m_fig.group(4):
                blk["id"] = m_fig.group(4).strip()
            for k in ("id", "source", "orientation", "page_break_before"):
                if k in pending_meta and k not in blk:
                    blk[k] = pending_meta[k]
            if "width_in" in pending_meta:
                try:
                    blk["width_in"] = float(pending_meta["width_in"])
                except ValueError:
                    pass
            elif "width" in pending_meta:
                try:
                    blk["width_in"] = float(pending_meta["width"])
                except ValueError:
                    pass
            pending_meta = {}
            _emit_block(blk)
            continue

        # Optional caption line immediately preceding a GFM pipe table
        m_tcap = MD_TABLE_CAPTION_RE.match(stripped)
        if m_tcap and idx + 2 < n and "|" in lines[idx + 1] and MD_PIPE_SEP_RE.match(lines[idx + 2]):
            _flush_para()
            pending_table_title = m_tcap.group(1).strip()
            idx += 1
            continue

        # GFM pipe table
        if "|" in stripped and idx + 1 < n and MD_PIPE_SEP_RE.match(lines[idx + 1]):
            _flush_para()
            headers = _split_gfm_row(lines[idx])
            aligns = _parse_gfm_align(lines[idx + 1])
            idx += 2
            rows: list[list[str]] = []
            while idx < n and lines[idx].strip() and "|" in lines[idx]:
                rows.append(_split_gfm_row(lines[idx]))
                idx += 1
            title = str(pending_meta.get("title") or pending_table_title or "").strip()
            pending_table_title = ""
            blk = {
                "type": "table",
                "title": title,
                "headers": headers,
                "align": aligns[: len(headers)],
                "rows": rows,
            }
            for k in ("id", "source", "note", "orientation", "compact", "page_break_before", "border_style"):
                if k in pending_meta:
                    blk[k] = pending_meta[k]
            if "summary_rows" in pending_meta:
                raw_sr = str(pending_meta["summary_rows"])
                try:
                    blk["summary_rows"] = [int(x.strip()) for x in raw_sr.split(",") if x.strip()]
                except ValueError:
                    pass
            if "col_widths" in pending_meta or "col_widths_in" in pending_meta:
                raw_cw = str(pending_meta.get("col_widths") or pending_meta.get("col_widths_in"))
                cw_parts = [p.strip() for p in raw_cw.split(",") if p.strip()]
                parsed_cw: list[Any] = []
                for p in cw_parts:
                    if p.endswith("%"):
                        parsed_cw.append(p)
                    else:
                        try:
                            parsed_cw.append(float(p))
                        except ValueError:
                            parsed_cw.append(p)
                blk["col_widths"] = parsed_cw
            if "split_at_rows" in pending_meta:
                raw_sp = str(pending_meta["split_at_rows"]).strip()
                if raw_sp.lower() == "auto":
                    blk["split_at_rows"] = "auto"
                else:
                    try:
                        blk["split_at_rows"] = [int(x.strip()) for x in raw_sp.split(",") if x.strip()]
                    except ValueError:
                        blk["split_at_rows"] = raw_sp
            if "font_size" in pending_meta:
                try:
                    blk["font_size"] = float(pending_meta["font_size"])
                except ValueError:
                    pass
            pending_meta = {}
            _emit_block(blk)
            continue

        # Blockquote > ...
        if MD_QUOTE_RE.match(stripped):
            _flush_para()
            q_lines: list[str] = []
            while idx < n and MD_QUOTE_RE.match(lines[idx].strip()):
                m_q = MD_QUOTE_RE.match(lines[idx].strip())
                if m_q:
                    q_lines.append(m_q.group(1).strip())
                idx += 1
            blk = {"type": "quote", "text": " ".join(x for x in q_lines if x)}
            if pending_meta.get("page_break_before"):
                blk["page_break_before"] = True
            pending_meta = {}
            _emit_block(blk)
            continue

        # Lists (- / * bullet, 1. numbered, ก. thai_alpha)
        list_style = None
        if MD_BULLET_RE.match(line):
            list_style = "bullet"
        elif MD_NUMBERED_RE.match(line):
            list_style = "numbered"
        elif MD_THAI_ALPHA_RE.match(line):
            list_style = "thai_alpha"

        if list_style:
            _flush_para()
            items: list[str] = []
            pat = MD_BULLET_RE if list_style == "bullet" else (MD_NUMBERED_RE if list_style == "numbered" else MD_THAI_ALPHA_RE)
            while idx < n:
                m_li = pat.match(lines[idx])
                if not m_li:
                    break
                items.append(m_li.group(1).strip())
                idx += 1
            blk = {"type": "list", "style": list_style, "items": items}
            if pending_meta.get("align"):
                blk["align"] = pending_meta["align"]
            if pending_meta.get("page_break_before"):
                blk["page_break_before"] = True
            pending_meta = {}
            _emit_block(blk)
            continue

        # Regular paragraph line
        para_buf.append(stripped)
        idx += 1

    _flush_para()

    if not chapter["title"]:
        chapter["title"] = md_path.stem
    return chapter


class _SPVCSafeLoader(yaml.SafeLoader):
    """YAML SafeLoader supporting `!include <relative_path>` for modular YAML/Markdown composition."""

    def __init__(self, stream, base_dir: Path, seen: frozenset[Path] | None = None):
        self._base_dir = base_dir
        self._seen = seen or frozenset()
        super().__init__(stream)


def _construct_include(loader: _SPVCSafeLoader, node: yaml.Node) -> Any:
    rel = loader.construct_scalar(node)
    if not isinstance(rel, str) or not rel.strip():
        raise ValueError("!include requires a non-empty relative or absolute file path.")
    target = Path(rel.strip())
    if not target.is_absolute():
        target = (loader._base_dir / target).resolve()
    else:
        target = target.resolve()

    if not target.is_file():
        raise FileNotFoundError(f"!include target not found: {rel!r} (resolved: {target})")
    if target in loader._seen:
        raise ValueError(f"Circular !include detected: {target}")

    suffix = target.suffix.lower()
    if suffix == ".md":
        return parse_markdown_chapter(target)
    if suffix in (".yaml", ".yml"):
        return _load_yaml_file(target, seen=loader._seen | {target})
    return target.read_text(encoding="utf-8-sig").strip()


_SPVCSafeLoader.add_constructor("!include", _construct_include)


def _load_yaml_file(yaml_path: Path, seen: frozenset[Path] | None = None) -> Any:
    resolved = yaml_path.resolve()
    text = resolved.read_text(encoding="utf-8-sig")
    loader = _SPVCSafeLoader(text, base_dir=resolved.parent, seen=(seen or frozenset()) | {resolved})
    try:
        return loader.get_single_data()
    finally:
        loader.dispose()


def _load_chapters_from_dir(ch_dir: Path) -> list[dict[str, Any]]:
    chapters: list[dict[str, Any]] = []
    files = sorted(
        [p for p in ch_dir.iterdir() if p.is_file() and p.suffix.lower() in (".md", ".yaml", ".yml")],
        key=_natural_sort_key,
    )
    for idx, fp in enumerate(files):
        if fp.suffix.lower() == ".md":
            chapters.append(parse_markdown_chapter(fp, fallback_num=idx + 1))
        else:
            loaded = _load_yaml_file(fp)
            if isinstance(loaded, list):
                for item in loaded:
                    if isinstance(item, dict):
                        item.setdefault("_source_file", str(fp))
                        chapters.append(item)
            elif isinstance(loaded, dict):
                loaded.setdefault("_source_file", str(fp))
                chapters.append(loaded)
            else:
                raise ValueError(f"Chapter YAML file must contain a mapping or list: {fp}")
    return chapters


def load_spvc_input(input_path: Path) -> tuple[dict[str, Any], Path]:
    """
    Load either a single YAML file (with `!include` support) OR a modular project
    directory containing `meta.yaml` + `chapters/*.md` (or `chapters/*.yaml`).
    Returns `(data, base_dir)`.
    """
    resolved = input_path.resolve()
    if resolved.is_dir():
        meta_path: Path | None = None
        for cand in ("meta.yaml", "meta.yml", "project.yaml", "project.yml"):
            p = resolved / cand
            if p.is_file():
                meta_path = p
                break
        if meta_path is None:
            raise FileNotFoundError(
                f"Modular project directory missing meta.yaml (or project.yaml): {resolved}"
            )
        data = _load_yaml_file(meta_path)
        if not isinstance(data, dict):
            raise ValueError(f"Root of {meta_path.name} must be a YAML mapping/dictionary.")

        base_dir = resolved
        ch_dir_spec = data.get("chapters_dir")
        ch_dir = (base_dir / str(ch_dir_spec)).resolve() if ch_dir_spec else (base_dir / "chapters")
        if not data.get("chapters") and ch_dir.is_dir():
            data["chapters"] = _load_chapters_from_dir(ch_dir)

        # Optional bibliography.yaml auto-load if not already in meta.yaml
        bib_file = base_dir / "bibliography.yaml"
        if not data.get("bibliography") and bib_file.is_file():
            data["bibliography"] = _load_yaml_file(bib_file)

        return data, base_dir

    if not resolved.is_file():
        raise FileNotFoundError(f"Input file or directory not found: {resolved}")

    data = _load_yaml_file(resolved)
    if not isinstance(data, dict):
        raise ValueError(f"Input YAML root must be a mapping/dictionary: {resolved}")

    base_dir = resolved.parent
    ch_dir_spec = data.get("chapters_dir")
    if ch_dir_spec and not data.get("chapters"):
        ch_dir = (base_dir / str(ch_dir_spec)).resolve()
        if not ch_dir.is_dir():
            raise FileNotFoundError(f"Configured chapters_dir not found: {ch_dir}")
        data["chapters"] = _load_chapters_from_dir(ch_dir)

    return data, base_dir


def _resolve_asset_path(raw_path: str, base_dir: Path, extra_dir: Path | None = None) -> Path | None:
    s = raw_path.strip()
    if not s:
        return None
    p = Path(s)
    if p.is_absolute():
        return p if p.is_file() else None
    for d in (extra_dir, base_dir, Path.cwd()):
        if d is not None:
            cand = d / p
            if cand.is_file():
                return cand
    return None


def inspect_image_file(
    img_path: Path,
    loc: str,
    errors: list[str],
    warnings: list[str],
    *,
    kind: str = "figure",
    requested_width_in: float | None = None,
    max_height_in: float | None = None,
) -> dict[str, Any]:
    """
    Programmatically inspect an image with PIL.Image (zero LLM vision needed):
    verifies readability/integrity, dimensions, DPI, aspect ratio, blank/uniform
    histogram check, and tiny/low-DPI warnings.
    """
    meta: dict[str, Any] = {"loc": loc, "file": img_path.name, "ok": False}
    if Image is None:
        warnings.append(f"{loc}: Pillow (PIL) unavailable; skipped image quality inspection for {img_path.name}.")
        meta["ok"] = True
        return meta

    try:
        with Image.open(img_path) as im:
            im.load()
            w, h = im.size
            fmt = str(im.format or img_path.suffix.lstrip(".").upper())
            mode = str(im.mode)
            raw_dpi = im.info.get("dpi")
            dpi_pair: list[int] | None = None
            if isinstance(raw_dpi, (tuple, list)) and len(raw_dpi) >= 2:
                try:
                    dx, dy = int(round(float(raw_dpi[0]))), int(round(float(raw_dpi[1])))
                    if dx > 0 and dy > 0:
                        dpi_pair = [dx, dy]
                except (TypeError, ValueError):
                    dpi_pair = None
            elif isinstance(raw_dpi, (int, float)) and raw_dpi > 0:
                d_int = int(round(float(raw_dpi)))
                dpi_pair = [d_int, d_int]

            # Fast C-level grayscale histogram for blank/solid-color & ink ratio detection
            gray = im.convert("L")
            if max(w, h) > 400:
                scale = 400.0 / float(max(w, h))
                gray = gray.resize((max(1, int(w * scale)), max(1, int(h * scale))))
            hist = gray.histogram()
            total_px = max(sum(hist), 1)
            dominant_ratio = max(hist) / total_px
            ink_px = sum(hist[:245])
            ink_pct = round((ink_px / total_px) * 100.0, 1)
    except Exception as exc:
        errors.append(f"{loc}: invalid or unreadable image '{img_path.name}': {exc}")
        return meta

    if w <= 0 or h <= 0:
        errors.append(f"{loc}: image '{img_path.name}' has invalid dimensions {w}x{h}.")
        return meta

    aspect = round(w / max(h, 1), 3)
    size_kb = round(img_path.stat().st_size / 1024.0, 1)
    meta.update(
        {
            "ok": True,
            "fmt": fmt,
            "w": w,
            "h": h,
            "mode": mode,
            "size_kb": size_kb,
            "aspect": aspect,
            "dpi": dpi_pair,
            "ink_pct": ink_pct,
        }
    )

    min_w, min_h = (200, 100) if kind == "figure" else (80, 80)
    if w < min_w or h < min_h:
        warnings.append(f"{loc}: tiny image '{img_path.name}' ({w}x{h} px) may look blurry in print.")

    if dominant_ratio >= 0.995:
        warnings.append(
            f"{loc}: image '{img_path.name}' appears blank or single solid color ({dominant_ratio * 100:.1f}% uniform)."
        )

    if aspect > 6.0 or aspect < 0.2:
        warnings.append(f"{loc}: extreme image aspect ratio ({aspect}:1) on '{img_path.name}'.")

    if dpi_pair and min(dpi_pair) < 150:
        warnings.append(f"{loc}: low embedded DPI ({dpi_pair[0]}x{dpi_pair[1]}) on '{img_path.name}' (recommend >=150 DPI).")

    if requested_width_in and requested_width_in > 0:
        eff_dpi = w / requested_width_in
        if eff_dpi < 120.0:
            warnings.append(
                f"{loc}: low effective print resolution (~{int(round(eff_dpi))} DPI at {requested_width_in:.2f} in) for '{img_path.name}'."
            )
        if max_height_in and (requested_width_in * (h / max(w, 1))) > max_height_in + 0.05:
            warnings.append(
                f"{loc}: tall figure '{img_path.name}' exceeds max height {max_height_in:.2f} in at width {requested_width_in:.2f} in (generator will auto-scale)."
            )

    return meta


def _validate_table_grid(
    headers: list[Any],
    rows: list[Any],
    blk: dict[str, Any],
    loc: str,
    errors: list[str],
    warnings: list[str],
    refs_found: list[tuple[str, str]] | None = None,
    placeholders_found: list[str] | None = None,
    *,
    allow_landscape: bool = True,
) -> None:
    raw_header_rows = blk.get("header_rows")
    if raw_header_rows is not None:
        if not isinstance(raw_header_rows, list) or len(raw_header_rows) == 0:
            errors.append(f"{loc}: header_rows must be a non-empty list of header row lists.")
            return
        first_hr = raw_header_rows[0]
        if not isinstance(first_hr, list) or len(first_hr) == 0:
            errors.append(f"{loc}: header_rows[0] must be a non-empty list.")
            return
        num_cols = sum(
            max(1, int(c.get("colspan", 1))) if isinstance(c, dict) else 1
            for c in first_hr
        )
        num_hdr_rows = len(raw_header_rows)
        hdr_occ: list[list[bool]] = [[False] * num_cols for _ in range(num_hdr_rows)]
        for hr_idx, hrow in enumerate(raw_header_rows):
            if not isinstance(hrow, list):
                errors.append(f"{loc}: header_rows[{hr_idx}] must be a list.")
                continue
            c_cur = 0
            for item_idx, h_spec in enumerate(hrow):
                while c_cur < num_cols and hdr_occ[hr_idx][c_cur]:
                    c_cur += 1
                if c_cur >= num_cols:
                    errors.append(f"{loc}: header_rows[{hr_idx}] overflows table width ({num_cols} cols) at item[{item_idx}].")
                    break
                if isinstance(h_spec, dict):
                    h_txt = h_spec.get("text")
                    if h_txt is None:
                        errors.append(f"{loc}: header_rows[{hr_idx}][{item_idx}].text is null/None.")
                    elif str(h_txt).strip() == "None":
                        errors.append(f"{loc}: header_rows[{hr_idx}][{item_idx}].text has stray literal 'None'.")
                    elif isinstance(h_txt, str):
                        if DRAFT_HEADING_RE.search(h_txt):
                            errors.append(f"{loc}: header_rows[{hr_idx}][{item_idx}] contains draft/template marker: {h_txt!r}")
                        _scan_text_refs_and_nones(
                            h_txt,
                            f"{loc}.header_rows[{hr_idx}][{item_idx}]",
                            refs_found if refs_found is not None else [],
                            errors,
                            placeholders_found,
                            allow_null=True,
                        )
                    try:
                        cspan = int(h_spec.get("colspan", 1))
                        rspan = int(h_spec.get("rowspan", 1))
                    except (TypeError, ValueError):
                        errors.append(f"{loc}: header_rows[{hr_idx}][{item_idx}] has invalid colspan/rowspan.")
                        cspan, rspan = 1, 1
                else:
                    if h_spec is None:
                        errors.append(f"{loc}: header_rows[{hr_idx}][{item_idx}] is null/None.")
                    elif str(h_spec).strip() == "None":
                        errors.append(f"{loc}: header_rows[{hr_idx}][{item_idx}] has stray literal 'None'.")
                    elif isinstance(h_spec, str):
                        if DRAFT_HEADING_RE.search(h_spec):
                            errors.append(f"{loc}: header_rows[{hr_idx}][{item_idx}] contains draft/template marker: {h_spec!r}")
                        _scan_text_refs_and_nones(
                            h_spec,
                            f"{loc}.header_rows[{hr_idx}][{item_idx}]",
                            refs_found if refs_found is not None else [],
                            errors,
                            placeholders_found,
                            allow_null=True,
                        )
                    cspan, rspan = 1, 1
                if cspan < 1 or rspan < 1:
                    errors.append(f"{loc}: header_rows[{hr_idx}][{item_idx}] colspan/rowspan must be >= 1.")
                    cspan, rspan = max(1, cspan), max(1, rspan)
                if c_cur + cspan > num_cols:
                    errors.append(f"{loc}: header_rows[{hr_idx}][{item_idx}] colspan={cspan} exceeds table width ({num_cols} cols).")
                    cspan = num_cols - c_cur
                if hr_idx + rspan > num_hdr_rows:
                    errors.append(f"{loc}: header_rows[{hr_idx}][{item_idx}] rowspan={rspan} exceeds header_rows height ({num_hdr_rows} rows).")
                    rspan = num_hdr_rows - hr_idx
                for dr in range(rspan):
                    for dc in range(cspan):
                        if hdr_occ[hr_idx + dr][c_cur + dc]:
                            errors.append(f"{loc}: header_rows[{hr_idx}][{item_idx}] overlaps an existing merged header cell.")
                        hdr_occ[hr_idx + dr][c_cur + dc] = True
                c_cur += cspan
            missing_hc = [c for c in range(num_cols) if not hdr_occ[hr_idx][c]]
            if missing_hc:
                errors.append(f"{loc}: header_rows[{hr_idx}] fills {num_cols - len(missing_hc)} columns != {num_cols}.")
    else:
        num_cols = len(headers)
        if num_cols == 0:
            errors.append(f"{loc}: table has no headers.")
            return

    tbl_title = blk.get("title")
    if isinstance(tbl_title, str) and DRAFT_HEADING_RE.search(tbl_title):
        errors.append(f"{loc}.title: contains draft/template marker: {tbl_title!r}")

    for h_idx, h in enumerate(headers):
        if h is None:
            errors.append(f"{loc}: header[{h_idx}] is null/None.")
        elif str(h).strip() == "None":
            errors.append(f"{loc}: header[{h_idx}] has stray literal 'None'.")
        elif isinstance(h, str):
            if DRAFT_HEADING_RE.search(h):
                errors.append(f"{loc}: header[{h_idx}] contains draft/template marker: {h!r}")
            _scan_text_refs_and_nones(
                h,
                f"{loc}.headers[{h_idx}]",
                refs_found if refs_found is not None else [],
                errors,
                placeholders_found,
                allow_null=True,
            )

    # Validate optional per-table border_style override
    if blk.get("border_style") is not None:
        bs_val = str(blk.get("border_style")).strip().lower()
        if bs_val not in ("full_grid", "academic_double"):
            errors.append(
                f"{loc}: invalid border_style {bs_val!r} (expected 'full_grid' or 'academic_double')."
            )

    # Validate optional align list
    raw_align = blk.get("align")
    if raw_align is not None:
        if not isinstance(raw_align, list):
            errors.append(f"{loc}: align must be a list of 'left'|'center'|'right'.")
        else:
            for a_idx, al in enumerate(raw_align):
                al_s = "" if al is None else str(al).strip().lower()
                if al_s and al_s not in VALID_TABLE_ALIGNS:
                    errors.append(
                        f"{loc}: align[{a_idx}] has invalid value {al!r} (expected 'left', 'center', or 'right')."
                    )

    # Validate orientation & col_widths / col_widths_in
    raw_orient = blk.get("orientation")
    orient_val = "portrait" if raw_orient is None else str(raw_orient).strip().lower()
    if orient_val not in VALID_ORIENTATIONS:
        errors.append(
            f"{loc}: invalid orientation {raw_orient!r} (expected 'portrait' or 'landscape')."
        )
        orient_val = "portrait"
    is_landscape = orient_val == "landscape"
    if is_landscape and not allow_landscape:
        warnings.append(
            f"{loc}: orientation='landscape' overridden by allow_landscape=false (auto-clamped to Portrait 5.77 in)."
        )
    eff_landscape = is_landscape and allow_landscape
    max_w = MAX_LANDSCAPE_CONTENT_WIDTH_IN if eff_landscape else MAX_CONTENT_WIDTH_IN
    # Allow legacy landscape col_widths_in <= 9.69 in (with warning above) since generator scales to Portrait 5.77 in
    check_max_w = MAX_LANDSCAPE_CONTENT_WIDTH_IN if is_landscape else MAX_CONTENT_WIDTH_IN
    if raw_header_rows is not None and headers and len(headers) != num_cols:
        errors.append(f"{loc}: headers length ({len(headers)}) != header_rows column count ({num_cols}).")
    if not eff_landscape and num_cols >= 12 and not (is_landscape and not allow_landscape):
        warnings.append(
            f"{loc}: wide {num_cols}-column table in Portrait ({max_w / num_cols:.2f} in/col); verify readability at 11-12 pt."
        )
    explicit_inches = blk.get("col_widths") is None and blk.get("col_widths_in") is not None
    raw_widths = blk.get("col_widths") if blk.get("col_widths") is not None else blk.get("col_widths_in")
    if raw_widths is not None:
        if not isinstance(raw_widths, list):
            errors.append(f"{loc}: col_widths/col_widths_in must be a list.")
        elif len(raw_widths) != num_cols:
            errors.append(
                f"{loc}: col_widths length ({len(raw_widths)}) != headers length ({num_cols})."
            )
        else:
            is_pct = any(isinstance(w, str) and "%" in w for w in raw_widths)
            nums: list[float] = []
            bad_w = False
            for w in raw_widths:
                if w is None:
                    errors.append(f"{loc}: col_widths contains null/None.")
                    bad_w = True
                    continue
                try:
                    val = float(str(w).strip().rstrip("%").strip())
                    if val <= 0:
                        errors.append(f"{loc}: col_widths value must be > 0 (got {w!r}).")
                        bad_w = True
                    nums.append(val)
                except ValueError:
                    errors.append(f"{loc}: col_widths has non-numeric value {w!r}.")
                    bad_w = True
            if not bad_w and nums:
                total_w = sum(nums)
                if is_pct and not explicit_inches:
                    if total_w > 100.5:
                        errors.append(f"{loc}: percentage col_widths sum to {total_w:.2f}% (> 100%).")
                elif explicit_inches:
                    if total_w > check_max_w + 1e-3:
                        orient = "landscape" if is_landscape else "portrait"
                        errors.append(
                            f"{loc}: sum(col_widths_in)={total_w:.3f} in exceeds {orient} max {check_max_w:.2f} in."
                        )
                else:
                    # Un-suffixed col_widths: allow ~100% (99.0..100.5); otherwise enforce inch cap
                    if not (99.0 <= total_w <= 100.5) and total_w > check_max_w + 1e-3:
                        orient = "landscape" if is_landscape else "portrait"
                        errors.append(
                            f"{loc}: sum(col_widths)={total_w:.3f} exceeds {orient} max {check_max_w:.2f} in (use '%' for percentages)."
                        )

    # Validate rows accounting for colspan and rowspan
    if not isinstance(rows, list):
        errors.append(f"{loc}: table rows must be a list.")
        return

    num_rows = len(rows)
    occupied: list[list[bool]] = [[False] * num_cols for _ in range(num_rows)]
    rowspan_spans: list[tuple[int, int]] = []  # (start_row, end_row_inclusive)
    blue_gantt_cells = 0

    for r_idx, row in enumerate(rows):
        if not isinstance(row, list):
            errors.append(f"{loc}: row[{r_idx}] must be a list.")
            continue
        c_cursor = 0
        for item_idx, cell_spec in enumerate(row):
            while c_cursor < num_cols and occupied[r_idx][c_cursor]:
                c_cursor += 1
            if c_cursor >= num_cols:
                errors.append(
                    f"{loc}: row[{r_idx}] overflows headers length ({num_cols}) at item[{item_idx}] (accounting for colspan/rowspan)."
                )
                break

            if isinstance(cell_spec, dict):
                has_arrow = cell_spec.get("arrow") is not None or cell_spec.get("gantt_arrow") is not None
                if has_arrow:
                    raw_arr = cell_spec.get("arrow") if cell_spec.get("arrow") is not None else cell_spec.get("gantt_arrow")
                    if raw_arr is not True and str(raw_arr).strip().lower() not in ("both", "right", "bar", "true"):
                        errors.append(
                            f"{loc}: row[{r_idx}][{item_idx}].arrow invalid value {raw_arr!r} (expected 'both', 'right', 'bar', or true)."
                        )
                txt = cell_spec.get("text")
                if txt is None and not has_arrow:
                    errors.append(f"{loc}: row[{r_idx}][{item_idx}].text is null/None.")
                elif txt is not None and str(txt).strip() == "None":
                    errors.append(f"{loc}: row[{r_idx}][{item_idx}].text has stray literal 'None'.")
                shd_v = str(cell_spec.get("shading") or "").strip().lstrip("#").upper()
                if shd_v in {"8EA9DB", "4472C4", "5B9BD5", "2F5597", "1F4E79", "305496", "9BC2E6", "BDD7EE"}:
                    blue_gantt_cells += 1
                try:
                    colspan = int(cell_spec.get("colspan", 1))
                    rowspan = int(cell_spec.get("rowspan", 1))
                except (TypeError, ValueError):
                    errors.append(f"{loc}: row[{r_idx}][{item_idx}] has invalid colspan/rowspan.")
                    colspan, rowspan = 1, 1
            else:
                if cell_spec is None:
                    errors.append(f"{loc}: row[{r_idx}][{item_idx}] is null/None (use empty string '' instead).")
                elif str(cell_spec).strip() == "None":
                    errors.append(f"{loc}: row[{r_idx}][{item_idx}] has stray literal 'None'.")
                colspan, rowspan = 1, 1

            if colspan < 1 or rowspan < 1:
                errors.append(f"{loc}: row[{r_idx}][{item_idx}] colspan/rowspan must be >= 1.")
                colspan = max(1, colspan)
                rowspan = max(1, rowspan)

            if c_cursor + colspan > num_cols:
                errors.append(
                    f"{loc}: row[{r_idx}][{item_idx}] colspan={colspan} exceeds table width ({num_cols} cols)."
                )
                colspan = num_cols - c_cursor

            if r_idx + rowspan > num_rows:
                errors.append(
                    f"{loc}: row[{r_idx}][{item_idx}] rowspan={rowspan} extends past end of table ({num_rows} rows)."
                )
                rowspan = num_rows - r_idx

            if rowspan > 1:
                rowspan_spans.append((r_idx, r_idx + rowspan - 1))

            overlap = False
            for dr in range(rowspan):
                for dc in range(colspan):
                    if occupied[r_idx + dr][c_cursor + dc]:
                        overlap = True
                    occupied[r_idx + dr][c_cursor + dc] = True
            if overlap:
                errors.append(f"{loc}: row[{r_idx}][{item_idx}] overlaps an existing merged cell.")
            c_cursor += colspan

        # Verify every column in this row was filled (no short rows!)
        missing_cols = [c for c in range(num_cols) if not occupied[r_idx][c]]
        if missing_cols:
            filled = num_cols - len(missing_cols)
            errors.append(
                f"{loc}: row[{r_idx}] fills {filled} columns != headers length ({num_cols})."
            )

    if blue_gantt_cells > 0:
        warnings.append(
            f"{loc}: {blue_gantt_cells} blue Gantt cell(s); use arrow='both' on white merged cells."
        )

    # Validate split_at_rows
    split_spec = blk.get("split_at_rows")
    if split_spec is not None and split_spec != "auto":
        if not isinstance(split_spec, list):
            errors.append(f"{loc}: split_at_rows must be a list of positive integers (or 'auto').")
        elif len(split_spec) == 0:
            warnings.append(f"{loc}: split_at_rows is an empty list (ignored).")
        else:
            parsed_splits: list[int] = []
            for s_idx, cnt in enumerate(split_spec):
                try:
                    v = int(cnt)
                    if v <= 0:
                        errors.append(f"{loc}: split_at_rows[{s_idx}] must be > 0 (got {cnt!r}).")
                    else:
                        parsed_splits.append(v)
                except (TypeError, ValueError):
                    errors.append(f"{loc}: split_at_rows[{s_idx}] is not an integer: {cnt!r}.")
            if sum(parsed_splits) > num_rows:
                errors.append(
                    f"{loc}: sum(split_at_rows)={sum(parsed_splits)} > len(rows)={num_rows}."
                )
            # Ensure no rowspan crosses a split boundary
            boundary = 0
            for cnt in parsed_splits:
                boundary += cnt
                if boundary < num_rows:
                    for rs_start, rs_end in rowspan_spans:
                        if rs_start < boundary <= rs_end:
                            errors.append(
                                f"{loc}: rowspan rows {rs_start}..{rs_end} crosses split_at_rows boundary at row {boundary}."
                            )

    # Validate optional summary_rows indices
    summary_spec = blk.get("summary_rows")
    if summary_spec is not None:
        if not isinstance(summary_spec, list):
            errors.append(f"{loc}: summary_rows must be a list of row indices.")
        else:
            for sr_i, sr_val in enumerate(summary_spec):
                try:
                    sr_int = int(sr_val)
                except (TypeError, ValueError):
                    errors.append(f"{loc}: summary_rows[{sr_i}] is not an integer: {sr_val!r}.")
                    continue
                resolved_sr = sr_int if sr_int >= 0 else num_rows + sr_int
                if num_rows > 0 and not (0 <= resolved_sr < num_rows):
                    errors.append(
                        f"{loc}: summary_rows[{sr_i}]={sr_int} out of bounds for {num_rows} rows."
                    )


def _scan_text_refs_and_nones(
    val: Any,
    loc: str,
    refs_found: list[tuple[str, str]],
    errors: list[str],
    placeholders_found: list[str] | None = None,
    *,
    allow_null: bool = False,
) -> None:
    if val is None:
        if not allow_null:
            errors.append(f"{loc}: unexpected null/None value.")
        return
    if isinstance(val, str):
        if val.strip() == "None":
            errors.append(f"{loc}: stray literal 'None' string.")
        for sym, reason in FORBIDDEN_SYMBOLS.items():
            if sym in val:
                errors.append(f"{loc}: forbidden fallback symbol U+{ord(sym):04X}: {reason}")
        if EMOJI_RE.search(val):
            errors.append(f"{loc}: emoji character(s) found (triggers fallback font).")
        for m in REF_TOKEN_RE.finditer(val):
            refs_found.append((m.group(1), loc))
        if placeholders_found is not None:
            for pm in PLACEHOLDER_RE.finditer(val):
                placeholders_found.append(pm.group(0))


def _is_placeholder_value(val: Any) -> bool:
    """Return True if value is empty or an unfilled SPVC placeholder like [กรอกข้อมูลจริง: ...]."""
    if val is None:
        return True
    s = str(val).strip()
    if not s:
        return True
    if s.startswith("[") and s.endswith("]"):
        return True
    if "กรอกข้อมูลจริง" in s or "Fill:" in s or "Fill in:" in s:
        return True
    return False


def select_chapters(chapters: list[dict[str, Any]], chapter_spec: str) -> list[dict[str, Any]]:
    """
    Filter a chapter list by comma-separated chapter numbers (e.g. '1', '3', '1,4')
    or filenames/stems (e.g. 'ch03.md', 'chapters/ch03.md', 'ch06_manual.md').
    Preserves original chapter order and deduplicates matches.
    """
    tokens = [t.strip() for t in str(chapter_spec).split(",") if t.strip()]
    if not tokens:
        return list(chapters)

    selected: list[dict[str, Any]] = []
    seen_indices: set[int] = set()
    for ch_idx, ch in enumerate(chapters):
        if not isinstance(ch, dict):
            continue
        ch_num_s = str(ch.get("number", ch_idx + 1)).strip()
        src_raw = str(ch.get("_source_file") or "").strip()
        src_path = Path(src_raw) if src_raw else None
        src_name = src_path.name.lower() if src_path else ""
        src_stem = src_path.stem.lower() if src_path else ""
        src_posix = src_path.as_posix().lower() if src_path else ""

        matched = False
        for tok in tokens:
            tok_low = tok.replace("\\", "/").lower()
            if tok == ch_num_s:
                matched = True
                break
            if src_path and (
                tok_low == src_name
                or tok_low == src_stem
                or src_posix.endswith("/" + tok_low)
                or src_posix == tok_low
            ):
                matched = True
                break
            # Also allow matching 'ch3' / 'ch03' against chapter number even for single-file YAML
            m_ch = re.fullmatch(r"ch0*(\d+)(?:\.md)?", tok_low)
            if m_ch and m_ch.group(1) == ch_num_s:
                matched = True
                break
        if matched and ch_idx not in seen_indices:
            seen_indices.add(ch_idx)
            selected.append(ch)
    return selected


def parse_project_context(ctx_path: Path) -> dict[str, Any]:
    """Parse YAML frontmatter from project_context.md (cross-chapter consistency anchor)."""
    raw_text = ctx_path.read_text(encoding="utf-8-sig")
    lines = raw_text.splitlines()
    parsed: dict[str, Any] = {}
    if len(lines) >= 3 and lines[0].strip() == "---":
        end_fm = None
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                end_fm = j
                break
        if end_fm is not None:
            fm_data = yaml.safe_load("\n".join(lines[1:end_fm]))
            if isinstance(fm_data, dict):
                parsed = fm_data
    parsed["_raw_text"] = raw_text
    parsed["_path"] = str(ctx_path)
    return parsed


def lint_project_context(
    ctx_path: Path,
    data: dict[str, Any],
    chapters_to_lint: list[dict[str, Any]],
    full_narrative: str,
    hardcoded_ns: list[str],
    has_placeholder_n: bool,
    errors: list[str],
    warnings: list[str],
) -> dict[str, Any]:
    """Cross-check project_context.md against meta.yaml and chapter content (non-breaking warnings + symbol errors)."""
    try:
        ctx = parse_project_context(ctx_path)
    except Exception as exc:
        errors.append(f"project_context.md: failed to parse YAML frontmatter: {exc}")
        return {"found": True, "ok": False}

    raw_text = str(ctx.get("_raw_text") or "")
    for sym, reason in FORBIDDEN_SYMBOLS.items():
        if sym in raw_text:
            errors.append(f"project_context.md: forbidden fallback symbol U+{ord(sym):04X}: {reason}")
    if EMOJI_RE.search(raw_text):
        errors.append("project_context.md: emoji character(s) found (triggers fallback font).")

    meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    settings = data.get("settings") if isinstance(data.get("settings"), dict) else {}

    # 1. Title TH / EN parity
    for fld in ("project_title_th", "project_title_en"):
        c_val = ctx.get(fld)
        m_val = meta.get(fld)
        if not _is_placeholder_value(c_val) and not _is_placeholder_value(m_val):
            if str(c_val).strip() != str(m_val).strip():
                warnings.append(
                    f"project_context.md.{fld}: differs from meta.yaml metadata.{fld}."
                )

    # 2. Level parity (ปวส. vs ปวช.)
    c_lvl = str(ctx.get("level") or "").strip().lower()
    m_lvl = str(meta.get("level_th") or "").strip()
    if c_lvl and m_lvl and not _is_placeholder_value(m_lvl):
        if c_lvl in ("pws", "ปวส.") and "ปวช." in m_lvl and "ปวส." not in m_lvl:
            warnings.append("project_context.md.level: 'pws' (ปวส.) mismatches meta.yaml metadata.level_th (ปวช.).")
        elif c_lvl in ("pwch", "pwc", "ปวช.") and "ปวส." in m_lvl:
            warnings.append("project_context.md.level: 'pwch' (ปวช.) mismatches meta.yaml metadata.level_th (ปวส.).")

    # 3. Document mode parity
    c_mode = str(ctx.get("document_mode") or "").strip().lower()
    m_mode = str(settings.get("document_mode") or "report").strip().lower()
    if c_mode and not _is_placeholder_value(c_mode) and c_mode != m_mode:
        warnings.append(
            f"project_context.md.document_mode: {c_mode!r} differs from meta.yaml settings.document_mode={m_mode!r}."
        )

    # 4. Advisor option switches parity
    c_switches = ctx.get("switches")
    if isinstance(c_switches, dict):
        for sk, sv in c_switches.items():
            if sk in settings and settings[sk] is not None and sv is not None and not _is_placeholder_value(sv):
                if isinstance(sv, bool) or isinstance(settings[sk], bool):
                    if bool(sv) != bool(settings[sk]):
                        warnings.append(
                            f"project_context.md.switches.{sk}: {sv!r} differs from meta.yaml settings.{sk}={settings[sk]!r}."
                        )
                elif str(sv).strip() != str(settings[sk]).strip():
                    warnings.append(
                        f"project_context.md.switches.{sk}: {sv!r} differs from meta.yaml settings.{sk}={settings[sk]!r}."
                    )

    # 5. Sample size N parity
    raw_ctx_n = ctx.get("sample_size_n")
    if not _is_placeholder_value(raw_ctx_n):
        try:
            ctx_n = int(str(raw_ctx_n).strip())
        except ValueError:
            ctx_n = None
        if ctx_n is not None and ctx_n > 0:
            ctx_n_s = str(ctx_n)
            mismatched_ns = [n_val for n_val in hardcoded_ns if n_val != ctx_n_s]
            if mismatched_ns:
                warnings.append(
                    f"project_context.md.sample_size_n={ctx_n}: chapters hardcode different N={','.join(mismatched_ns[:3])}."
                )
            if has_placeholder_n:
                warnings.append(
                    f"project_context.md.sample_size_n={ctx_n}: narrative still contains unfilled [N] placeholder."
                )

    # 6. Likert scale author vs cutoffs in narrative
    c_likert = str(ctx.get("likert_scale_author") or "").strip().lower()
    if c_likert and not _is_placeholder_value(c_likert):
        has_boonchom_cutoff = "4.51" in full_narrative
        has_best_cutoff = "4.21" in full_narrative
        if ("บุญชม" in c_likert or "boonchom" in c_likert) and has_best_cutoff and not has_boonchom_cutoff:
            warnings.append(
                "project_context.md.likert_scale_author: specifies Boonchom (2560) (4.51-5.00), but chapters use 4.21 (Best & Kahn)."
            )
        elif ("best" in c_likert or "kahn" in c_likert) and has_boonchom_cutoff and not has_best_cutoff:
            warnings.append(
                "project_context.md.likert_scale_author: specifies Best & Kahn (2006) (4.21-5.00), but chapters use 4.51 (Boonchom)."
            )

    # 7. Objectives count parity against Ch.1 section 1.2 (when concrete objectives declared)
    raw_objs = ctx.get("objectives")
    if isinstance(raw_objs, list):
        concrete_objs = [o for o in raw_objs if not _is_placeholder_value(o)]
        if concrete_objs:
            for ch in chapters_to_lint:
                if isinstance(ch, dict) and str(ch.get("number")) == "1":
                    for sec in ch.get("sections") or []:
                        if not isinstance(sec, dict):
                            continue
                        sid = str(sec.get("id") or "").strip()
                        stitle = str(sec.get("title") or "").strip()
                        if sid == "1.2" or "วัตถุประสงค์" in stitle:
                            list_counts = [
                                len(b.get("items") or [])
                                for b in (sec.get("blocks") or [])
                                if isinstance(b, dict) and b.get("type") == "list"
                            ]
                            if list_counts and sum(list_counts) != len(concrete_objs):
                                warnings.append(
                                    f"project_context.md.objectives: declares {len(concrete_objs)} objective(s), "
                                    f"but Ch.1 ({sid or stitle}) lists {sum(list_counts)} item(s)."
                                )
                            break

    return {"found": True, "ok": True, "file": ctx_path.name}


def lint_spvc_data(
    data: dict[str, Any],
    base_dir: Path,
    input_label: str = "",
    *,
    chapter_filter: str | None = None,
    project_context_path: Path | None = None,
) -> dict[str, Any]:
    """Run all pre-build lint validations on loaded SPVC data dict (Zero-Vision PIL image audit included)."""
    errors: list[str] = []
    warnings: list[str] = []
    inspected_images: list[dict[str, Any]] = []
    placeholders_found: list[str] = []

    if not isinstance(data, dict):
        errors.append("Root document must be a YAML mapping/dictionary.")
        return {
            "passed": False,
            "input": input_label,
            "error_count": len(errors),
            "warning_count": len(warnings),
            "stats": {},
            "images": [],
            "errors": errors,
            "warnings": warnings,
        }

    # 0. Unknown top-level keys check
    for top_k in data.keys():
        if top_k not in KNOWN_TOP_LEVEL_KEYS:
            warnings.append(f"top-level key '{top_k}': unknown key (possible typo; ignored by generator).")

    # 1. Settings check
    settings = data.get("settings") or {}
    if not isinstance(settings, dict):
        errors.append("settings must be a mapping/dictionary.")
    else:
        for k, v in settings.items():
            if k not in KNOWN_SETTINGS_KEYS:
                warnings.append(f"settings.{k}: unknown setting key (ignored by generator).")
            elif k == "allow_landscape" and v is not None and not isinstance(v, bool):
                errors.append(f"settings.allow_landscape: must be a boolean (true/false), got {v!r}.")
            elif k in VALID_SETTING_ENUMS and v is not None:
                sval = str(v).strip()
                if sval not in VALID_SETTING_ENUMS[k]:
                    errors.append(
                        f"settings.{k}: invalid value {v!r} (allowed: {', '.join(sorted(VALID_SETTING_ENUMS[k]))})."
                    )

    # 2. Metadata checks
    meta = data.get("metadata")
    if not isinstance(meta, dict):
        errors.append("metadata section is missing or not a mapping.")
        meta = {}
    else:
        for req_k in REQUIRED_METADATA_KEYS:
            v = meta.get(req_k)
            if v is None or not str(v).strip():
                errors.append(f"metadata.{req_k}: required metadata field is missing or empty.")
            elif str(v).strip() == "None":
                errors.append(f"metadata.{req_k}: stray literal 'None'.")
            elif isinstance(v, str):
                for sym, reason in FORBIDDEN_SYMBOLS.items():
                    if sym in v:
                        errors.append(f"metadata.{req_k}: forbidden fallback symbol U+{ord(sym):04X}: {reason}")
                if EMOJI_RE.search(v):
                    errors.append(f"metadata.{req_k}: emoji character(s) found (triggers fallback font).")
                if DRAFT_HEADING_RE.search(v):
                    errors.append(f"metadata.{req_k}: contains draft/template marker: {v!r}")
                for pm in PLACEHOLDER_RE.finditer(v):
                    placeholders_found.append(pm.group(0))

        for opt_mk in ("project_title_en", "document_type_th", "course_code_th", "office_th"):
            mv = meta.get(opt_mk)
            if isinstance(mv, str):
                if mv.strip() == "None":
                    errors.append(f"metadata.{opt_mk}: stray literal 'None'.")
                if DRAFT_HEADING_RE.search(mv):
                    errors.append(f"metadata.{opt_mk}: contains draft/template marker: {mv!r}")
                for sym, reason in FORBIDDEN_SYMBOLS.items():
                    if sym in mv:
                        errors.append(f"metadata.{opt_mk}: forbidden fallback symbol U+{ord(sym):04X}: {reason}")
                if EMOJI_RE.search(mv):
                    errors.append(f"metadata.{opt_mk}: emoji character(s) found (triggers fallback font).")

        for adv_idx, adv in enumerate(meta.get("advisors") or []):
            if isinstance(adv, dict):
                for ak in ("role", "name"):
                    av = adv.get(ak)
                    if isinstance(av, str):
                        if DRAFT_HEADING_RE.search(av):
                            errors.append(f"metadata.advisors[{adv_idx}].{ak}: contains draft/template marker: {av!r}")
                        for sym, reason in FORBIDDEN_SYMBOLS.items():
                            if sym in av:
                                errors.append(f"metadata.advisors[{adv_idx}].{ak}: forbidden symbol U+{ord(sym):04X}: {reason}")
                        if EMOJI_RE.search(av):
                            errors.append(f"metadata.advisors[{adv_idx}].{ak}: emoji character(s) found.")

        logo_str = "" if meta.get("logo_path") is None else str(meta.get("logo_path")).strip()
        if logo_str:
            logo_resolved = _resolve_asset_path(logo_str, base_dir)
            if logo_resolved is None:
                errors.append(f"metadata.logo_path: image file not found: {logo_str!r}")
            else:
                inspected_images.append(
                    inspect_image_file(logo_resolved, "metadata.logo_path", errors, warnings, kind="logo")
                )

        authors = meta.get("authors")
        if not isinstance(authors, list) or len(authors) == 0:
            errors.append("metadata.authors: at least 1 author entry is required.")
        else:
            for a_idx, a in enumerate(authors):
                if not isinstance(a, dict):
                    errors.append(f"metadata.authors[{a_idx}]: must be a mapping.")
                    continue
                if not a.get("name_th") or not str(a.get("name_th")).strip():
                    errors.append(f"metadata.authors[{a_idx}].name_th: missing author name.")
                else:
                    for pm in PLACEHOLDER_RE.finditer(str(a.get("name_th"))):
                        placeholders_found.append(pm.group(0))
                bio = a.get("bio")
                if isinstance(bio, dict):
                    photo = "" if bio.get("photo_path") is None else str(bio.get("photo_path")).strip()
                    if photo:
                        photo_resolved = _resolve_asset_path(photo, base_dir)
                        if photo_resolved is None:
                            errors.append(f"metadata.authors[{a_idx}].bio.photo_path: image file not found: {photo!r}")
                        else:
                            inspected_images.append(
                                inspect_image_file(
                                    photo_resolved,
                                    f"metadata.authors[{a_idx}].bio.photo_path",
                                    errors,
                                    warnings,
                                    kind="photo",
                                )
                            )

    # Check solo vs group author acknowledgement sign-off consistency
    ack_obj = data.get("acknowledgement")
    if isinstance(ack_obj, dict) and isinstance(meta.get("authors"), list):
        n_auth = len(meta["authors"])
        so = "" if ack_obj.get("sign_off") is None else str(ack_obj.get("sign_off")).strip()
        if n_auth == 1 and so == "คณะผู้จัดทำ":
            warnings.append("acknowledgement.sign_off: solo author (1) uses 'คณะผู้จัดทำ'; recommend 'ผู้จัดทำ'.")
        elif n_auth > 1 and so == "ผู้จัดทำ":
            warnings.append(f"acknowledgement.sign_off: group of {n_auth} authors uses 'ผู้จัดทำ'; recommend 'คณะผู้จัดทำ'.")

    # Collect IDs & references across front matter, chapters, appendices
    defined_ids: dict[str, str] = {}
    refs_found: list[tuple[str, str]] = []

    for fm_key in ("abstract_th", "abstract_en", "acknowledgement"):
        fm = data.get(fm_key)
        if isinstance(fm, dict):
            for p_idx, p in enumerate(fm.get("paragraphs") or []):
                _scan_text_refs_and_nones(
                    p, f"{fm_key}.paragraphs[{p_idx}]", refs_found, errors, placeholders_found
                )

    all_chapters = data.get("chapters") or []
    appendices = data.get("appendices") or []

    if not isinstance(all_chapters, list) or len(all_chapters) == 0:
        errors.append("chapters: at least 1 chapter is required (or populate chapters/*.md in modular dir).")

    chapters: list[Any]
    if chapter_filter:
        chapters = select_chapters(all_chapters if isinstance(all_chapters, list) else [], chapter_filter)
        if not chapters:
            avail = [
                f"{ch.get('number', i + 1)} ({Path(ch['_source_file']).name})" if isinstance(ch, dict) and ch.get("_source_file") else str(ch.get("number", i + 1) if isinstance(ch, dict) else i + 1)
                for i, ch in enumerate(all_chapters if isinstance(all_chapters, list) else [])
            ]
            errors.append(
                f"chapter_filter {chapter_filter!r}: no matching chapter found (available: {', '.join(avail) or 'none'})."
            )
    else:
        chapters = all_chapters if isinstance(all_chapters, list) else []

    total_sections = 0
    total_blocks = 0
    total_tables = 0
    total_figures = 0
    total_codes = 0
    total_equations = 0

    def _register_id(blk: dict[str, Any], loc: str, *, allow_duplicate_skip: bool = False) -> None:
        raw_id = blk.get("id")
        if raw_id is None:
            return
        bid = str(raw_id).strip()
        if not bid:
            return
        if bid in defined_ids:
            if not allow_duplicate_skip:
                errors.append(f"{loc}: duplicate block id '{bid}' (already defined at {defined_ids[bid]}).")
        else:
            defined_ids[bid] = loc

    # When linting a single chapter, pre-register IDs from non-selected chapters & appendices
    # so cross-chapter {{ref:...}} links resolve cleanly without false-positive errors.
    if chapter_filter and isinstance(all_chapters, list):
        selected_obj_ids = {id(c) for c in chapters}
        for o_idx, och in enumerate(all_chapters):
            if not isinstance(och, dict) or id(och) in selected_obj_ids:
                continue
            och_num = och.get("number", o_idx + 1)
            for os_idx, osec in enumerate(och.get("sections") or []):
                if isinstance(osec, dict):
                    for ob_idx, oblk in enumerate(osec.get("blocks") or []):
                        if isinstance(oblk, dict):
                            _register_id(
                                oblk,
                                f"chapters[{o_idx}](บทที่ {och_num}).sections[{os_idx}].blocks[{ob_idx}]",
                                allow_duplicate_skip=True,
                            )
        for oa_idx, oapp in enumerate(appendices if isinstance(appendices, list) else []):
            if isinstance(oapp, dict):
                for ob_idx, oblk in enumerate(oapp.get("blocks") or []):
                    if isinstance(oblk, dict):
                        _register_id(oblk, f"appendices[{oa_idx}].blocks[{ob_idx}]", allow_duplicate_skip=True)

    def _lint_list_items(items: list[Any], list_loc: str) -> None:
        for i_idx, item in enumerate(items):
            item_loc = f"{list_loc}[{i_idx}]"
            if isinstance(item, dict):
                _scan_text_refs_and_nones(
                    item.get("text"), f"{item_loc}.text", refs_found, errors, placeholders_found
                )
                children = item.get("children")
                if children is not None:
                    if not isinstance(children, list):
                        errors.append(f"{item_loc}.children: must be a list.")
                    else:
                        _lint_list_items(children, f"{item_loc}.children")
            else:
                _scan_text_refs_and_nones(item, item_loc, refs_found, errors, placeholders_found)

    def _lint_blocks(blocks: Any, prefix: str, extra_dir: Path | None) -> None:
        nonlocal total_blocks, total_tables, total_figures, total_codes, total_equations
        if not isinstance(blocks, list):
            errors.append(f"{prefix}.blocks: must be a list.")
            return
        for b_idx, blk in enumerate(blocks):
            loc = f"{prefix}.blocks[{b_idx}]"
            if not isinstance(blk, dict):
                errors.append(f"{loc}: block must be a mapping.")
                continue
            total_blocks += 1
            btype = "" if blk.get("type") is None else str(blk.get("type")).strip().lower()
            if btype not in VALID_BLOCK_TYPES:
                errors.append(
                    f"{loc}: invalid block type {btype!r} (valid: {', '.join(sorted(VALID_BLOCK_TYPES))})."
                )
                continue

            _register_id(blk, loc)

            if blk.get("orientation") is not None and btype != "table":
                ov = str(blk.get("orientation")).strip().lower()
                if ov not in VALID_ORIENTATIONS:
                    errors.append(f"{loc}: invalid orientation {blk.get('orientation')!r} (expected 'portrait' or 'landscape').")

            if btype in ("paragraph", "quote"):
                if btype == "paragraph" and blk.get("align") is not None:
                    av = str(blk.get("align")).strip().lower()
                    if av not in VALID_BLOCK_ALIGNS:
                        errors.append(f"{loc}: invalid paragraph align {blk.get('align')!r}.")
                _scan_text_refs_and_nones(blk.get("text"), f"{loc}.text", refs_found, errors, placeholders_found)
            elif btype in ("subheading", "heading"):
                title = blk.get("title")
                _scan_text_refs_and_nones(title, f"{loc}.title", refs_found, errors, placeholders_found)
                if isinstance(title, str) and DRAFT_HEADING_RE.search(title):
                    errors.append(f"{loc}.title: contains draft/template marker in heading: {title!r}")
            elif btype == "list":
                if blk.get("style") is not None:
                    ls = str(blk.get("style")).strip().lower()
                    if ls not in VALID_LIST_STYLES:
                        errors.append(
                            f"{loc}: invalid list style {blk.get('style')!r} (allowed: {', '.join(sorted(VALID_LIST_STYLES))})."
                        )
                if blk.get("align") is not None:
                    av = str(blk.get("align")).strip().lower()
                    if av not in VALID_BLOCK_ALIGNS:
                        errors.append(f"{loc}: invalid list align {blk.get('align')!r}.")
                items = blk.get("items")
                if not isinstance(items, list) or len(items) == 0:
                    warnings.append(f"{loc}: list block has no items.")
                else:
                    _lint_list_items(items, f"{loc}.items")
            elif btype == "table":
                total_tables += 1
                headers = blk.get("headers") or []
                rows = blk.get("rows") or []
                _scan_text_refs_and_nones(
                    blk.get("title", ""), f"{loc}.title", refs_found, errors, placeholders_found, allow_null=True
                )
                _scan_text_refs_and_nones(
                    blk.get("source", ""), f"{loc}.source", refs_found, errors, placeholders_found, allow_null=True
                )
                _scan_text_refs_and_nones(
                    blk.get("note", ""), f"{loc}.note", refs_found, errors, placeholders_found, allow_null=True
                )
                if not headers and not blk.get("header_rows") and rows and isinstance(rows[0], list):
                    warnings.append(f"{loc}: table missing explicit headers (inferred from row[0]).")
                    headers = [f"col_{i+1}" for i in range(len(rows[0]))]
                allow_land = bool(settings.get("allow_landscape", False)) if isinstance(settings, dict) else False
                _validate_table_grid(
                    headers, rows, blk, loc, errors, warnings, refs_found, placeholders_found, allow_landscape=allow_land
                )
                # Scan refs & placeholders inside table cells
                for r_idx, row in enumerate(rows if isinstance(rows, list) else []):
                    if isinstance(row, list):
                        for c_idx, cell in enumerate(row):
                            ctext = cell.get("text") if isinstance(cell, dict) else cell
                            _scan_text_refs_and_nones(
                                ctext,
                                f"{loc}.rows[{r_idx}][{c_idx}]",
                                refs_found,
                                errors,
                                placeholders_found,
                                allow_null=True,
                            )
            elif btype == "figure":
                total_figures += 1
                is_land = str(blk.get("orientation") or "portrait").strip().lower() == "landscape"
                max_w = MAX_LANDSCAPE_CONTENT_WIDTH_IN if is_land else MAX_CONTENT_WIDTH_IN
                max_h = MAX_LANDSCAPE_FIGURE_HEIGHT_IN if is_land else MAX_FIGURE_HEIGHT_IN
                req_w_in: float | None = 9.20 if is_land else 5.50
                if blk.get("width_in") is not None:
                    try:
                        w_val = float(blk["width_in"])
                        req_w_in = min(max(w_val, 1.0), max_w)
                        if w_val > max_w + 1e-3:
                            warnings.append(
                                f"{loc}: width_in={w_val} exceeds max {max_w} in (will be clamped)."
                            )
                    except (TypeError, ValueError):
                        errors.append(f"{loc}: width_in is not numeric: {blk['width_in']!r}")
                        req_w_in = None

                raw_path = "" if blk.get("path") is None else str(blk.get("path")).strip()
                if not raw_path:
                    errors.append(f"{loc}: figure block missing required 'path'.")
                else:
                    resolved_fig = _resolve_asset_path(raw_path, base_dir, extra_dir=extra_dir)
                    if resolved_fig is None:
                        errors.append(f"{loc}: figure image not found: {raw_path!r}")
                    else:
                        inspected_images.append(
                            inspect_image_file(
                                resolved_fig,
                                loc,
                                errors,
                                warnings,
                                kind="figure",
                                requested_width_in=req_w_in,
                                max_height_in=max_h,
                            )
                        )
                _scan_text_refs_and_nones(
                    blk.get("caption", ""), f"{loc}.caption", refs_found, errors, placeholders_found, allow_null=True
                )
                _scan_text_refs_and_nones(
                    blk.get("source", ""), f"{loc}.source", refs_found, errors, placeholders_found, allow_null=True
                )
            elif btype == "code":
                total_codes += 1
                code_val = blk.get("code") if "code" in blk else blk.get("text")
                if code_val is None or not str(code_val).strip():
                    errors.append(f"{loc}: code block has empty 'code'.")
                elif str(code_val).strip() == "None":
                    errors.append(f"{loc}: code block has stray literal 'None'.")
                else:
                    _scan_text_refs_and_nones(
                        code_val, f"{loc}.code", [], errors, None, allow_null=True
                    )
                _scan_text_refs_and_nones(
                    blk.get("caption", ""), f"{loc}.caption", refs_found, errors, placeholders_found, allow_null=True
                )
            elif btype == "equation":
                total_equations += 1
                eq_val = blk.get("formula") if "formula" in blk else blk.get("text")
                if eq_val is None or not str(eq_val).strip():
                    errors.append(f"{loc}: equation block has empty 'formula'.")
                elif str(eq_val).strip() == "None":
                    errors.append(f"{loc}: equation block has stray literal 'None'.")
                else:
                    _scan_text_refs_and_nones(
                        eq_val, f"{loc}.formula", [], errors, None, allow_null=True
                    )
                    if isinstance(eq_val, str):
                        _lint_equation_latex(eq_val, loc, errors, warnings)
                _scan_text_refs_and_nones(
                    blk.get("number", ""), f"{loc}.number", [], errors, None, allow_null=True
                )

    # Lint chapters
    for ch_idx, ch in enumerate(chapters if isinstance(chapters, list) else []):
        if not isinstance(ch, dict):
            errors.append(f"chapters[{ch_idx}]: chapter entry must be a mapping.")
            continue
        ch_num = ch.get("number", ch_idx + 1)
        ch_loc = f"chapters[{ch_idx}](บทที่ {ch_num})"
        src_file = ch.get("_source_file")
        extra_dir = Path(src_file).parent if src_file else None
        ch_title = ch.get("title")
        if ch_title is not None and DRAFT_HEADING_RE.search(str(ch_title)):
            errors.append(f"{ch_loc}.title: contains draft/template marker: {ch_title!r}")
        for ip_idx, ip in enumerate(ch.get("intro_paragraphs") or []):
            _scan_text_refs_and_nones(
                ip, f"{ch_loc}.intro_paragraphs[{ip_idx}]", refs_found, errors, placeholders_found
            )
        sections = ch.get("sections") or []
        if not isinstance(sections, list):
            errors.append(f"{ch_loc}.sections: must be a list.")
            continue
        for s_idx, sec in enumerate(sections):
            total_sections += 1
            if not isinstance(sec, dict):
                errors.append(f"{ch_loc}.sections[{s_idx}]: must be a mapping.")
                continue
            s_id = "" if sec.get("id") is None else str(sec.get("id")).strip()
            s_title = "" if sec.get("title") is None else str(sec.get("title")).strip()
            if s_title and DRAFT_HEADING_RE.search(s_title):
                errors.append(f"{ch_loc}.sections[{s_idx}]({s_id}): draft/template marker in heading: {s_title!r}")
            _lint_blocks(sec.get("blocks") or [], f"{ch_loc}.sections[{s_idx}]({s_id or s_title[:20]})", extra_dir)

    # Lint appendices (skip when single-chapter filter is active)
    if not chapter_filter:
        for a_idx, app in enumerate(appendices if isinstance(appendices, list) else []):
            if not isinstance(app, dict):
                errors.append(f"appendices[{a_idx}]: must be a mapping.")
                continue
            a_loc = f"appendices[{a_idx}]"
            for afld in ("label", "title"):
                av = app.get(afld)
                if isinstance(av, str):
                    if DRAFT_HEADING_RE.search(av):
                        errors.append(f"{a_loc}.{afld}: contains draft/template marker: {av!r}")
                    _scan_text_refs_and_nones(av, f"{a_loc}.{afld}", refs_found, errors, placeholders_found, allow_null=True)
            src_file = app.get("_source_file")
            extra_dir = Path(src_file).parent if src_file else None
            _lint_blocks(app.get("blocks") or [], a_loc, extra_dir)

    # Collect body text for bidirectional bibliography <-> citation cross-check
    body_text_chunks: list[str] = []

    def _collect_text(obj: Any) -> None:
        if isinstance(obj, str):
            body_text_chunks.append(obj)
        elif isinstance(obj, list):
            for it in obj:
                _collect_text(it)
        elif isinstance(obj, dict):
            for k, v in obj.items():
                if k not in ("id", "path", "orientation", "col_widths", "col_widths_in", "align", "type"):
                    _collect_text(v)

    _collect_text(chapters)
    body_text_joined = "\n".join(body_text_chunks)
    body_text_lower = body_text_joined.lower()

    # Lint bibliography & cross-check unreferenced entries (Direction A: bib -> body)
    # and collect normalized bibliography searchable corpus for Direction B (body -> bib)
    unreferenced_bib: list[str] = []
    bib_corpus_parts: list[str] = []
    bib = data.get("bibliography")
    if isinstance(bib, dict):
        for lang_k in ("thai", "english"):
            entries = bib.get(lang_k) or []
            if not isinstance(entries, list):
                errors.append(f"bibliography.{lang_k}: must be a list.")
                continue
            for e_idx, entry in enumerate(entries):
                if not isinstance(entry, dict):
                    errors.append(f"bibliography.{lang_k}[{e_idx}]: must be a mapping.")
                    continue
                for fld in ("author", "title", "rest"):
                    v = entry.get(fld)
                    if v is not None and str(v).strip() == "None":
                        errors.append(f"bibliography.{lang_k}[{e_idx}].{fld}: stray literal 'None'.")
                    elif isinstance(v, str):
                        for sym, reason in FORBIDDEN_SYMBOLS.items():
                            if sym in v:
                                errors.append(f"bibliography.{lang_k}[{e_idx}].{fld}: forbidden symbol U+{ord(sym):04X}: {reason}")
                        if EMOJI_RE.search(v):
                            errors.append(f"bibliography.{lang_k}[{e_idx}].{fld}: emoji character(s) found.")
                author_s = "" if entry.get("author") is None else str(entry.get("author")).strip()
                title_s = "" if entry.get("title") is None else str(entry.get("title")).strip()
                rest_s = "" if entry.get("rest") is None else str(entry.get("rest")).strip()
                bib_corpus_parts.append(f"{author_s} {title_s} {rest_s}".lower())
                if not (author_s or title_s):
                    warnings.append(f"bibliography.{lang_k}[{e_idx}]: both author and title are empty.")
                    continue
                # Skip placeholder entries and repeat-author shorthand
                if author_s.startswith("[") or author_s.startswith("___"):
                    continue
                # Build candidate reference tokens (surname / Thai name / org keyword / title acronym)
                cands: list[str] = []
                clean_a = author_s.rstrip(".")
                if "," in clean_a:
                    cands.append(clean_a.split(",", 1)[0].strip())
                else:
                    cands.append(clean_a)
                    parts_a = [p.strip() for p in re.split(r"[\s/]+", clean_a) if len(p.strip()) >= 3]
                    if parts_a:
                        cands.append(parts_a[0])
                # Also allow matching acronyms in title/author (e.g. NIST, ISO, SQLite, Pytest, FPDF2, OpenPyXL, CustomTkinter, Python, สอศ., พ.ร.บ.)
                for ac in re.findall(r"\b(?:ISO(?:/IEC)?\s*\d+|NIST|SQLite|Python|Pytest|FPDF2?|OpenPyXL|CustomTkinter|PDPA)\b", f"{author_s} {title_s}", re.IGNORECASE):
                    cands.append(ac.strip())
                if "อาชีวศึกษา" in author_s:
                    cands.extend(["อาชีวศึกษา", "สอศ."])
                if "คุ้มครองข้อมูลส่วนบุคคล" in author_s:
                    cands.extend(["คุ้มครองข้อมูลส่วนบุคคล", "PDPA"])
                if not chapter_filter and not any(c.lower() in body_text_lower for c in cands if len(c) >= 3):
                    unreferenced_bib.append(f"bibliography.{lang_k}[{e_idx}] ({author_s[:45]})")
                    warnings.append(
                        f"bibliography.{lang_k}[{e_idx}]: entry '{author_s[:45]}' does not appear to be cited in chapters 1-5."
                    )

    # Direction B: check in-text OVEC Author-Year citations match a bibliography entry
    doc_mode = str(settings.get("document_mode") or "report").strip().lower() if isinstance(settings, dict) else "report"
    uncited_in_text: list[str] = []
    if bib_corpus_parts or doc_mode == "report":
        bib_corpus = "\n".join(bib_corpus_parts)
        seen_in_text: set[str] = set()
        for cm in IN_TEXT_CITATION_RE.finditer(body_text_joined):
            raw_author = cm.group(1).strip().rstrip(".,;")
            year_s = cm.group(2).strip()
            if not raw_author or "[" in raw_author or "]" in raw_author:
                continue
            # Ignore example/explanatory parenthetical phrases like "(เช่น ..., 2569)"
            if raw_author.startswith(("เช่น", "e.g.", "พ.ศ.")):
                continue
            norm_key = f"{raw_author.lower()}|{year_s}"
            if norm_key in seen_in_text:
                continue
            seen_in_text.add(norm_key)

            # Build matching tokens for the cited author (handling inverted Thai org names & "&" / "และ")
            c_tokens: list[str] = [raw_author.lower()]
            if "อาชีวศึกษา" in raw_author or "สอศ" in raw_author:
                c_tokens.append("อาชีวศึกษา")
            if "คุ้มครองข้อมูลส่วนบุคคล" in raw_author or "pdpa" in raw_author.lower():
                c_tokens.append("คุ้มครองข้อมูลส่วนบุคคล")
            # Split multi-author ("Best & Kahn", "A และ B") or comma-inverted forms
            for seg in re.split(r"\s*(?:&|and|และ|,|;)\s*", raw_author, flags=re.IGNORECASE):
                seg_c = seg.strip().rstrip(".")
                if len(seg_c) >= 3:
                    c_tokens.append(seg_c.lower())
                    first_tok = seg_c.split()[0].rstrip(".")
                    if len(first_tok) >= 4:
                        c_tokens.append(first_tok.lower())

            if not any(tok in bib_corpus for tok in c_tokens if len(tok) >= 3):
                label_cit = f"({raw_author}. {year_s})"
                uncited_in_text.append(label_cit)
                warnings.append(
                    f"citation {label_cit}: in-text citation has no matching entry in bibliography."
                )

    # Verify all {{ref:...}} targets exist
    for ref_id, ref_loc in refs_found:
        if ref_id not in defined_ids:
            errors.append(f"{ref_loc}: unresolved cross-reference '{{{{ref:{ref_id}}}}}' (no block with id='{ref_id}').")

    # Cross-check sample-size N consistency (hardcoded concrete N vs unfilled [กรอกข้อมูลจริง: N] placeholder)
    full_narrative_chunks = list(body_text_chunks)
    for fm_k in ("abstract_th", "abstract_en"):
        fm_obj = data.get(fm_k)
        if isinstance(fm_obj, dict):
            for p_item in fm_obj.get("paragraphs") or []:
                if isinstance(p_item, str):
                    full_narrative_chunks.append(p_item)
    full_narrative = "\n".join(full_narrative_chunks)
    hardcoded_ns = sorted({
        (m.group(1) or m.group(2))
        for m in SAMPLE_HARDCODED_N_RE.finditer(full_narrative)
        if (m.group(1) or m.group(2))
    })
    has_placeholder_n = bool(SAMPLE_PLACEHOLDER_N_RE.search(full_narrative))
    if hardcoded_ns and has_placeholder_n:
        warnings.append(
            f"sample_size_N: hardcoded N={','.join(hardcoded_ns[:3])} contradicts unfilled [N] placeholder."
        )

    # Cross-check project_context.md if present (modular project cross-chapter bridge; optional & 100% backward compatible)
    ctx_path = project_context_path
    if ctx_path is None:
        cand_ctx = base_dir / "project_context.md"
        if cand_ctx.is_file():
            ctx_path = cand_ctx
    ctx_summary: dict[str, Any] | None = None
    if ctx_path is not None and ctx_path.is_file():
        ctx_summary = lint_project_context(
            ctx_path,
            data,
            chapters,
            full_narrative,
            hardcoded_ns,
            has_placeholder_n,
            errors,
            warnings,
        )

    stats: dict[str, Any] = {
        "chapters": len(chapters) if isinstance(chapters, list) else 0,
        "sections": total_sections,
        "blocks": total_blocks,
        "tables": total_tables,
        "figures": total_figures,
        "code_blocks": total_codes,
        "equations": total_equations,
        "ref_ids_defined": len(defined_ids),
        "refs_used": len(refs_found),
        "images_checked": len(inspected_images),
        "placeholders": len(placeholders_found),
        "unreferenced_bib": len(unreferenced_bib),
        "uncited_in_text": len(uncited_in_text),
    }
    if chapter_filter:
        stats["chapter_filter"] = chapter_filter
    if ctx_summary is not None:
        stats["project_context"] = ctx_summary.get("ok", False)

    return {
        "passed": len(errors) == 0,
        "input": input_label,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "stats": stats,
        "images": inspected_images,
        "errors": errors,
        "warnings": warnings,
    }


def lint_spvc_input(input_path: Path, *, chapter_filter: str | None = None) -> dict[str, Any]:
    """Load and lint an SPVC YAML file or modular project directory (optionally filtered to specific chapter(s))."""
    try:
        data, base_dir = load_spvc_input(input_path)
    except Exception as exc:
        return {
            "passed": False,
            "input": str(input_path),
            "error_count": 1,
            "warning_count": 0,
            "stats": {},
            "images": [],
            "errors": [f"Load/parse error: {exc}"],
            "warnings": [],
        }
    return lint_spvc_data(data, base_dir=base_dir, input_label=str(input_path), chapter_filter=chapter_filter)


def format_lint_report(report: dict[str, Any], *, compact: bool = False, verbose: bool = False) -> str:
    imgs = report.get("images") or []
    failed_imgs = [im for im in imgs if not im.get("ok")]
    if compact:
        compact_obj: dict[str, Any] = {
            "passed": report["passed"],
            "input": Path(report["input"]).name if report.get("input") else "",
            "error_count": report["error_count"],
            "warning_count": report["warning_count"],
            "stats": report.get("stats") or {},
            "errors": report.get("errors") or [],
            "warnings": report.get("warnings") or [],
        }
        if verbose and imgs:
            compact_obj["images"] = imgs
        elif failed_imgs:
            compact_obj["images_failed"] = failed_imgs
        return json.dumps(compact_obj, ensure_ascii=False, separators=(",", ":"))
    status = "PASS" if report["passed"] else "FAIL"
    lines = [
        f"[{status}] SPVC Input Lint: {report['input']}",
        f"Errors: {report['error_count']} | Warnings: {report['warning_count']}",
    ]
    st = report.get("stats") or {}
    if st:
        lines.append(
            f"Stats: {st.get('chapters', 0)} ch, {st.get('sections', 0)} sec, "
            f"{st.get('blocks', 0)} blk ({st.get('tables', 0)} tbl, {st.get('figures', 0)} fig, "
            f"{st.get('code_blocks', 0)} code, {st.get('equations', 0)} eq, "
            f"{st.get('refs_used', 0)} refs, {st.get('images_checked', 0)} img, {st.get('placeholders', 0)} placeholders)"
        )
    if imgs:
        ok_cnt = len(imgs) - len(failed_imgs)
        if verbose or failed_imgs:
            lines.append(f"Images (PIL programmatic audit — {ok_cnt}/{len(imgs)} ok):")
            for im in (imgs if verbose else failed_imgs):
                if im.get("ok"):
                    dpi_s = f"{im['dpi'][0]}x{im['dpi'][1]}" if im.get("dpi") else "n/a"
                    lines.append(
                        f"  - {im['loc']}: {im['file']} ({im['fmt']} {im['w']}x{im['h']}px, aspect={im['aspect']}, dpi={dpi_s}, ink={im['ink_pct']}%)"
                    )
                else:
                    lines.append(f"  - {im['loc']}: {im['file']} [INVALID]")
        else:
            lines.append(f"Images (PIL programmatic audit): {ok_cnt}/{len(imgs)} ok (pass --verbose for per-image details)")
    if report["errors"]:
        lines.append("Errors:")
        for e in report["errors"]:
            lines.append(f"  - [ERROR] {e}")
    if report["warnings"]:
        lines.append("Warnings:")
        for w in report["warnings"]:
            lines.append(f"  - [WARN]  {w}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Zero-Vision pre-build linter for SPVC project report YAML or modular project directory (v2.1)."
    )
    parser.add_argument(
        "--input",
        "-i",
        required=True,
        help="Path to input YAML file or modular project directory (meta.yaml + chapters/*.md|*.yaml).",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Output ultra-compact single-line JSON summary (omits redundant ok-only image dicts unless --verbose).",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Include full per-image PIL metadata for every valid image.",
    )
    parser.add_argument(
        "--chapter",
        "-c",
        default=None,
        help="Optional chapter filter (number like '1' or filename like 'ch03.md', comma-separated) for single-chapter linting.",
    )
    args = parser.parse_args()

    report = lint_spvc_input(Path(args.input), chapter_filter=args.chapter)
    print(format_lint_report(report, compact=args.compact, verbose=args.verbose))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
