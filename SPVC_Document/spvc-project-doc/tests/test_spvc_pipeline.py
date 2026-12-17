"""Comprehensive regression & anti-regression test suite for SPVC skill v2.0.

Covers:
1. Generator & Linter (`generate_spvc_docx.py`, `lint_spvc_input.py`, schema & example)
2. QA, Export & Programmatic Reader (`validate_spvc_docx.py`, `export_and_render_pdf.py`, `inspect_source_data.py`)
3. Docs & Anti-Regression Policy Guardrails (`SKILL.md`, `references/*.md`, `user_inputs/README_วิธีกรอกข้อมูล.txt`, lockfile hygiene)

Strict Zero-Vision policy: tests NEVER ask an LLM to view images or PDFs; all checks are programmatic.
"""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

import pytest
import yaml
from lxml import etree
from PIL import Image

SKILL_DIR = Path(__file__).resolve().parent.parent
SPVC_DOC_DIR = SKILL_DIR.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
EXAMPLES_DIR = SKILL_DIR / "examples"
RESOURCES_DIR = SKILL_DIR / "resources"
REFERENCES_DIR = SKILL_DIR / "references"

GEN_SCRIPT = SCRIPTS_DIR / "generate_spvc_docx.py"
LINT_SCRIPT = SCRIPTS_DIR / "lint_spvc_input.py"
VAL_SCRIPT = SCRIPTS_DIR / "validate_spvc_docx.py"
EXP_SCRIPT = SCRIPTS_DIR / "export_and_render_pdf.py"
INSP_SCRIPT = SCRIPTS_DIR / "inspect_source_data.py"

MINIMAL_YAML = EXAMPLES_DIR / "minimal_project_config.yaml"
SCHEMA_YAML = RESOURCES_DIR / "document_schema.yaml"
SKILL_MD = SKILL_DIR / "SKILL.md"
FORMATTING_MD = REFERENCES_DIR / "spvc_formatting_rules.md"
STRUCTURE_MD = REFERENCES_DIR / "spvc_structure_and_rubric.md"

REAL_PDF = SPVC_DOC_DIR / "output" / "verification" / "SPVC_Project_Report_CollegeFinanceGodApp.pdf"
REAL_DOCX = SPVC_DOC_DIR / "output" / "SPVC_Project_Report_CollegeFinanceGodApp.docx"
REAL_FIGURES_DIR = SPVC_DOC_DIR / "output" / "figures"
USER_INPUTS_README = SPVC_DOC_DIR / "user_inputs" / "README_วิธีกรอกข้อมูล.txt"
STALE_LOCKFILE = SPVC_DOC_DIR / "output" / "~$VC_Project_Report_CollegeFinanceGodApp.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
NS = {"w": W_NS, "m": M_NS}


def run_py(script: Path, args: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(script), *args]
    run_env = os.environ.copy()
    run_env["PYTHONIOENCODING"] = "utf-8"
    if env:
        run_env.update(env)
    return subprocess.run(
        cmd,
        cwd=str(cwd or SPVC_DOC_DIR.parent),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=run_env,
        timeout=120,
    )


def load_json_output(proc: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    out = proc.stdout.strip()
    assert out, f"Expected JSON on stdout, got empty. stderr={proc.stderr!r}"
    # Some scripts may print JSON starting at the first '{'
    idx = out.find("{")
    assert idx >= 0, f"No JSON object found in stdout: {out!r} | stderr: {proc.stderr!r}"
    return json.loads(out[idx:])


def read_docx_xml(docx_path: Path, part: str = "word/document.xml") -> etree._Element:
    with zipfile.ZipFile(docx_path, "r") as zf:
        return etree.fromstring(zf.read(part))


def load_minimal_data() -> dict[str, Any]:
    with open(MINIMAL_YAML, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def make_test_png(path: Path, size: tuple[int, int] = (400, 300), color: tuple[int, int, int] = (40, 90, 160)) -> Path:
    img = Image.new("RGB", size, (255, 255, 255))
    # Draw a non-blank rectangle so ink ratio > 0
    for x in range(40, size[0] - 40):
        for y in range(40, size[1] - 40):
            if (x + y) % 3 == 0:
                img.putpixel((x, y), color)
    img.save(path, format="PNG", dpi=(150, 150))
    return path


def assert_no_base64_blobs(text: str) -> None:
    assert "data:image/" not in text.lower(), "Found embedded data:image URI in output"
    assert not re.search(r'"[A-Za-z0-9+/=]{200,}"', text), "Found suspected base64 blob in JSON output"


def make_minimal_pdf(path: Path, pages_spec: list[dict[str, Any]]) -> Path:
    """Build a valid multi-page A4 PDF (595x842 pt) in pure Python for deterministic Zero-Vision PDF tests.

    Each entry in pages_spec may contain:
      - lines: list of (x_pt, y_pt, text_ascii) tuples (or plain str placed down from y=720)
      - font_name: PDF BaseFont name (default 'Helvetica'; e.g. 'SegoeUISymbol' to simulate font leak)
    """
    objects: list[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    # Reserve object 1 (Catalog) and 2 (Pages)
    add_obj(b"")
    add_obj(b"")

    font_objs: dict[str, int] = {}
    for spec in pages_spec:
        fname = spec.get("font_name", "Helvetica")
        if fname not in font_objs:
            font_objs[fname] = add_obj(
                f"<< /Type /Font /Subtype /Type1 /BaseFont /{fname} >>".encode("ascii")
            )

    page_ids: list[int] = []
    for spec in pages_spec:
        fname = spec.get("font_name", "Helvetica")
        f_obj = font_objs[fname]
        lines = spec.get("lines", [])
        rects = spec.get("rects", [])
        mb_w, mb_h = spec.get("media_box", (595, 842))
        stream_parts: list[str] = []
        for rx, ry, rw, rh in rects:
            stream_parts.append(f"0 0 0 rg {rx} {ry} {rw} {rh} re f")
        y_cursor = int(mb_h - 122)
        for item in lines:
            if isinstance(item, str):
                x_pt, y_pt, txt = 108, y_cursor, item
                y_cursor -= 22
            else:
                x_pt, y_pt, txt = item
            esc = txt.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream_parts.append(f"BT /F1 14 Tf 1 0 0 1 {x_pt} {y_pt} Tm ({esc}) Tj ET")
        stream_bytes = "\n".join(stream_parts).encode("latin-1")
        content_id = add_obj(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        page_id = add_obj(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {mb_w} {mb_h}] "
            f"/Resources << /Font << /F1 {f_obj} 0 R >> >> /Contents {content_id} 0 R >>".encode("ascii")
        )
        page_ids.append(page_id)

    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Kids [{kids_str}] /Count {len(page_ids)} >>".encode("ascii")

    buf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for idx, body in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf.extend(f"{idx} 0 obj\n".encode("ascii"))
        buf.extend(body)
        buf.extend(b"\nendobj\n")

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    path.write_bytes(bytes(buf))
    return path


# =============================================================================
# 1. GENERATOR & LINTER TESTS (scripts-gen)
# =============================================================================

class TestLinter:
    def test_lint_minimal_config_compact_passes(self) -> None:
        proc = run_py(LINT_SCRIPT, ["--input", str(MINIMAL_YAML), "--compact"])
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
        data = load_json_output(proc)
        assert data.get("passed") is True
        assert data.get("error_count", 0) == 0
        assert data.get("warning_count", 0) == 0
        # Compact output must be single-line and genuinely small
        out = proc.stdout.strip()
        assert len(out.splitlines()) == 1
        assert len(out) < 1000

    def test_lint_schema_yaml_passes(self) -> None:
        proc = run_py(LINT_SCRIPT, ["--input", str(SCHEMA_YAML), "--compact"])
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
        data = load_json_output(proc)
        assert data.get("passed") is True
        assert data.get("error_count", 0) == 0
        assert data.get("warning_count", 0) == 0

    def test_lint_catches_schema_citations_symbols_draft_markers_and_solo_signoff(self, tmp_path: Path) -> None:
        cfg = load_minimal_data()
        # 1. Unknown top-level key
        cfg["unknown_rogue_key"] = True
        # 2. Invalid table orientation & align
        tbl = cfg["chapters"][2]["sections"][0]["blocks"][1]
        tbl["orientation"] = "diagonal_invalid"
        tbl["align"] = ["left", "invalid_align", "right"]
        # 3. Forbidden SegoeUISymbol character & (ถ้ามี) draft marker & uncited in-text citation
        cfg["chapters"][0]["sections"][2]["title"] = "สมมติฐานการวิจัย (ถ้ามี)"
        cfg["chapters"][0]["sections"][0]["blocks"].append(
            {"type": "paragraph", "text": "ทดสอบสัญลักษณ์ต้องห้าม ✓ และ ★ พร้อมอ้างอิงที่ไม่มีในบรรณานุกรม (สมมติ ไร้บรรณานุกรม. 2568 : 99)"}
        )
        # 4. Unreferenced bibliography entry
        cfg["bibliography"]["thai"].append(
            {"author": "ไม่เคยอ้างอิง ในเนื้อหา.", "title": "หนังสือทดสอบ.", "rest": "กรุงเทพฯ, 2567."}
        )
        # 5. Solo author mismatched with group sign-off 'คณะผู้จัดทำ'
        cfg["acknowledgement"]["sign_off"] = "คณะผู้จัดทำ"

        p = tmp_path / "lint_all_defects.yaml"
        p.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

        proc = run_py(LINT_SCRIPT, ["--input", str(p), "--compact"])
        assert proc.returncode != 0, f"Expected lint failure on injected defects, got: {proc.stdout}"
        data = load_json_output(proc)
        assert data.get("passed") is False
        assert data.get("error_count", 0) >= 4
        assert data.get("warning_count", 0) >= 2

        err_txt = json.dumps(data.get("errors", []), ensure_ascii=False).lower()
        warn_txt = json.dumps(data.get("warnings", []), ensure_ascii=False).lower()
        all_txt = err_txt + "\n" + warn_txt
        assert "unknown_rogue_key" in all_txt
        assert "orientation" in err_txt
        assert "align" in err_txt
        assert "✓" in all_txt or "forbidden" in all_txt or "segoe" in all_txt or "symbol" in all_txt
        assert "ถ้ามี" in all_txt
        assert "ไม่เคยอ้างอิง" in all_txt or "unreferenced" in all_txt or "bibliography" in all_txt
        assert "สมมติ ไร้บรรณานุกรม" in all_txt or "uncited" in all_txt or "citation" in all_txt
        assert "ผู้จัดทำ" in warn_txt or "sign_off" in warn_txt

    def test_lint_compact_omits_ok_images_and_verbose_includes_them(self) -> None:
        real_yaml = SPVC_DOC_DIR / "output" / "college_finance_project.yaml"
        assert real_yaml.exists()

        proc_c = run_py(LINT_SCRIPT, ["--input", str(real_yaml), "--compact"])
        assert proc_c.returncode == 0, f"stdout={proc_c.stdout}\nstderr={proc_c.stderr}"
        out_c = proc_c.stdout.strip()
        assert len(out_c.splitlines()) == 1
        dc = json.loads(out_c)
        assert dc.get("passed") is True and dc.get("error_count") == 0
        byte_cap = 600 if dc.get("warning_count", 0) == 0 else 1200
        assert len(out_c.encode("utf-8")) < byte_cap, f"Compact lint too verbose ({len(out_c)} B): {out_c}"
        # Compact omits redundant ok-only image dicts
        assert "images" not in dc or len(dc["images"]) == 0

        proc_v = run_py(LINT_SCRIPT, ["--input", str(real_yaml), "--verbose"])
        assert proc_v.returncode == 0, f"stdout={proc_v.stdout}\nstderr={proc_v.stderr}"
        assert len(proc_v.stdout) > len(out_c) + 500

    def test_lint_invalid_col_widths_fails(self, tmp_path: Path) -> None:
        cfg = load_minimal_data()
        # Inject table with overflowing col_widths_in (> 5.77 in portrait)
        cfg["chapters"][2]["sections"][0]["blocks"][1]["col_widths_in"] = [3.5, 3.5, 3.5]
        cfg["chapters"][2]["sections"][0]["blocks"][1].pop("col_widths", None)
        p = tmp_path / "bad_widths.yaml"
        p.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

        proc = run_py(LINT_SCRIPT, ["--input", str(p), "--compact"])
        assert proc.returncode != 0, f"Expected failure on overflowing col_widths_in, got: {proc.stdout}"
        data = load_json_output(proc)
        assert data.get("passed") is False
        assert data.get("error_count", 0) >= 1

    def test_lint_missing_image_fails(self, tmp_path: Path) -> None:
        cfg = load_minimal_data()
        cfg["chapters"][0]["sections"][0]["blocks"].append(
            {
                "type": "figure",
                "id": "fig_missing",
                "path": "does_not_exist_image.png",
                "caption": "ภาพที่ไม่มีอยู่จริง",
                "width_in": 4.5,
            }
        )
        p = tmp_path / "missing_img.yaml"
        p.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

        proc = run_py(LINT_SCRIPT, ["--input", str(p), "--compact"])
        assert proc.returncode != 0, f"Expected failure on missing image, got: {proc.stdout}"
        data = load_json_output(proc)
        assert data.get("passed") is False

    def test_lint_valid_and_corrupt_image_pil_inspection(self, tmp_path: Path) -> None:
        good_img = make_test_png(tmp_path / "good.png", size=(600, 400))
        cfg = load_minimal_data()
        cfg["chapters"][0]["sections"][0]["blocks"].append(
            {"type": "figure", "id": "fig_good", "path": str(good_img), "caption": "ภาพทดสอบ", "width_in": 4.0}
        )
        p_good = tmp_path / "good_img.yaml"
        p_good.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        proc_good = run_py(LINT_SCRIPT, ["--input", str(p_good), "--compact"])
        assert proc_good.returncode == 0, f"stdout={proc_good.stdout}\nstderr={proc_good.stderr}"

        bad_img = tmp_path / "corrupt.png"
        bad_img.write_bytes(b"not a valid png file")
        cfg["chapters"][0]["sections"][0]["blocks"][-1]["path"] = str(bad_img)
        p_bad = tmp_path / "corrupt_img.yaml"
        p_bad.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        proc_bad = run_py(LINT_SCRIPT, ["--input", str(p_bad), "--compact"])
        assert proc_bad.returncode != 0

    def test_lint_bad_split_at_rows_fails(self, tmp_path: Path) -> None:
        cfg = load_minimal_data()
        # Table has 4 rows, set invalid split_at_rows summing to 99
        cfg["chapters"][2]["sections"][0]["blocks"][1]["split_at_rows"] = [50, 49]
        p = tmp_path / "bad_split.yaml"
        p.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

        proc = run_py(LINT_SCRIPT, ["--input", str(p), "--compact"])
        assert proc.returncode != 0, f"Expected failure on bad split_at_rows, got: {proc.stdout}"
        data = load_json_output(proc)
        assert data.get("passed") is False

    def test_generate_check_only_compact(self) -> None:
        proc = run_py(GEN_SCRIPT, ["--input", str(MINIMAL_YAML), "--check-only", "--compact"])
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
        data = load_json_output(proc)
        assert data.get("passed") is True

    def test_lint_catches_wide_table_bad_latex_and_sample_n_contradiction(self, tmp_path: Path) -> None:
        cfg = load_minimal_data()
        # 1. Wide 14-column table in Portrait
        cfg["chapters"][2]["sections"][0]["blocks"].append(
            {
                "type": "table",
                "title": "ตารางกว้าง 14 คอลัมน์ในแนวตั้ง",
                "headers": [f"C{i}" for i in range(1, 15)],
                "rows": [[str(i) for i in range(1, 15)]],
            }
        )
        # 2. Bad LaTeX: unbalanced brace (error) + unsupported \unknowncmd (warning)
        cfg["chapters"][2]["sections"][0]["blocks"].append(
            {"type": "equation", "formula": r"\frac{x}{n + \unknowncmd{y}", "number": "(3.9)"}
        )
        # 3. Sample-size N contradiction: concrete 334 vs [กรอกข้อมูลจริง: N]
        cfg["chapters"][0]["sections"][0]["blocks"].append(
            {"type": "paragraph", "text": "กลุ่มตัวอย่างจำนวน 334 คน แต่ผลการประเมินรอ [กรอกข้อมูลจริง: N]"}
        )

        p = tmp_path / "lint_v23_checks.yaml"
        p.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        proc = run_py(LINT_SCRIPT, ["--input", str(p), "--compact"])
        assert proc.returncode != 0, f"Expected error on unbalanced LaTeX brace: {proc.stdout}"
        data = load_json_output(proc)
        err_txt = json.dumps(data.get("errors", []), ensure_ascii=False).lower()
        warn_txt = json.dumps(data.get("warnings", []), ensure_ascii=False).lower()
        assert "unbalanced" in err_txt
        assert "14-column" in warn_txt
        assert "unknowncmd" in warn_txt
        assert "sample_size_n" in warn_txt and "334" in warn_txt

    def test_project_context_consistency_and_legacy_optionality(self, tmp_path: Path) -> None:
        """project_context.md catches title/level/switch/N/Likert/objective drift & forbidden symbols without breaking YAML-only projects."""
        scaf_dir = tmp_path / "ctx_proj"
        p_init = run_py(GEN_SCRIPT, ["--init-scaffold", str(scaf_dir), "--level", "pws", "--mode", "report"])
        assert p_init.returncode == 0, p_init.stderr
        assert (scaf_dir / "project_context.md").is_file()

        # Mutate meta.yaml & project_context.md with intentional cross-file drift
        meta_path = scaf_dir / "meta.yaml"
        meta_txt = meta_path.read_text(encoding="utf-8")
        meta_txt = meta_txt.replace("[กรอกข้อมูลจริง: ชื่อโครงงานภาษาไทย]", "ระบบจัดการการเงินจริง")
        meta_path.write_text(meta_txt, encoding="utf-8")

        ch1_path = scaf_dir / "chapters" / "ch01.md"
        ch1_txt = ch1_path.read_text(encoding="utf-8")
        ch1_txt += "\nกลุ่มตัวอย่างจำนวน 30 คน\n"
        ch1_path.write_text(ch1_txt, encoding="utf-8")

        ctx_path = scaf_dir / "project_context.md"
        ctx_path.write_text(
            "---\n"
            'project_title_th: "ชื่อโครงงานที่ไม่ตรงกัน"\n'
            'level: "pwch"\n'
            'document_mode: "proposal"\n'
            "switches:\n"
            '  table_border_style: "academic_double"\n'
            "objectives:\n"
            '  - "วัตถุประสงค์ที่ 1"\n'
            '  - "วัตถุประสงค์ที่ 2"\n'
            '  - "วัตถุประสงค์ที่ 3"\n'
            "sample_size_n: 50\n"
            'likert_scale_author: "Best & Kahn (2006)"\n'
            "---\n"
            "# Project Context\n",
            encoding="utf-8",
        )

        proc = run_py(LINT_SCRIPT, ["--input", str(scaf_dir), "--compact"])
        assert proc.returncode == 0, f"Drift warnings should not hard-fail: {proc.stdout}"
        ldata = load_json_output(proc)
        assert ldata["stats"].get("project_context") is True
        warn_joined = "\n".join(ldata.get("warnings") or [])
        assert "project_context.md.project_title_th" in warn_joined
        assert "project_context.md.level" in warn_joined
        assert "project_context.md.document_mode" in warn_joined
        assert "project_context.md.switches.table_border_style" in warn_joined
        assert "project_context.md.sample_size_n=50" in warn_joined
        assert "project_context.md.likert_scale_author" in warn_joined
        assert "project_context.md.objectives" in warn_joined

        # Forbidden symbol inside project_context.md must fail as an error
        ctx_path.write_text(ctx_path.read_text(encoding="utf-8") + "\n✓ forbidden check\n", encoding="utf-8")
        proc_bad = run_py(LINT_SCRIPT, ["--input", str(scaf_dir), "--compact"])
        assert proc_bad.returncode != 0
        bad_data = load_json_output(proc_bad)
        assert any("project_context.md" in e and "forbidden" in e.lower() for e in bad_data.get("errors") or [])

        # Legacy single-file YAML without project_context.md remains 100% unaffected
        proc_legacy = run_py(LINT_SCRIPT, ["--input", str(MINIMAL_YAML), "--compact"])
        assert proc_legacy.returncode == 0
        leg_data = load_json_output(proc_legacy)
        assert "project_context" not in (leg_data.get("stats") or {})

    def test_single_chapter_lint_filter_and_cross_chapter_refs(self, tmp_path: Path) -> None:
        """--chapter filters lint cleanly, resolves cross-chapter {{ref:...}}, avoids false unreferenced_bib warnings, and rejects unknown chapters."""
        starter_dir = EXAMPLES_DIR / "modular_starter"
        assert starter_dir.is_dir()

        # Lint Chapter 4 alone: references {{ref:tbl_gantt_arrow}} & {{ref:tbl_likert}} defined in Ch.3!
        proc_ch4 = run_py(LINT_SCRIPT, ["--input", str(starter_dir), "--chapter", "4", "--compact"])
        assert proc_ch4.returncode == 0, f"Ch.4 single lint failed: {proc_ch4.stdout}\n{proc_ch4.stderr}"
        d4 = load_json_output(proc_ch4)
        assert d4["passed"] is True
        assert d4["error_count"] == 0
        assert d4["stats"]["chapters"] == 1
        assert d4["stats"]["chapter_filter"] == "4"
        assert d4["stats"]["unreferenced_bib"] == 0

        # Lint Chapter 3 by filename
        proc_ch3 = run_py(LINT_SCRIPT, ["--input", str(starter_dir), "--chapter", "ch03.md", "--compact"])
        assert proc_ch3.returncode == 0, f"ch03.md single lint failed: {proc_ch3.stdout}"
        d3 = load_json_output(proc_ch3)
        assert d3["passed"] is True
        assert d3["stats"]["chapters"] == 1
        assert d3["stats"]["tables"] == 2
        assert d3["stats"]["equations"] == 2

        # Unknown chapter fails cleanly with exit code 1
        proc_bad = run_py(LINT_SCRIPT, ["--input", str(starter_dir), "--chapter", "99", "--compact"])
        assert proc_bad.returncode != 0
        dbad = load_json_output(proc_bad)
        assert dbad["passed"] is False
        assert any("chapter_filter" in e for e in dbad.get("errors") or [])


class TestGenerator:
    def test_generate_minimal_and_validate_zero_errors(self, tmp_path: Path) -> None:
        out_docx = tmp_path / "minimal.docx"
        proc = run_py(GEN_SCRIPT, ["--input", str(MINIMAL_YAML), "--output", str(out_docx)])
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
        assert out_docx.exists() and out_docx.stat().st_size > 10_000

        val = run_py(VAL_SCRIPT, ["--input", str(out_docx), "--compact"])
        assert val.returncode == 0, f"Validation failed: {val.stdout}\n{val.stderr}"
        vdata = load_json_output(val)
        assert vdata.get("passed") is True
        assert vdata.get("error_count", 0) == 0

    def test_solo_student_signoff_passes_validation(self, tmp_path: Path) -> None:
        cfg = load_minimal_data()
        assert len(cfg["metadata"]["authors"]) == 1
        cfg["acknowledgement"]["sign_off"] = "ผู้จัดทำ"
        in_yaml = tmp_path / "solo.yaml"
        out_docx = tmp_path / "solo.docx"
        in_yaml.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

        proc = run_py(GEN_SCRIPT, ["--input", str(in_yaml), "--output", str(out_docx)])
        assert proc.returncode == 0, proc.stderr
        val = run_py(VAL_SCRIPT, ["--input", str(out_docx), "--compact"])
        assert val.returncode == 0, f"Solo student failed validation: {val.stdout}"
        vdata = load_json_output(val)
        assert vdata.get("passed") is True

    @pytest.mark.parametrize("level", ["pws", "pwch", "pwc"])
    @pytest.mark.parametrize("mode", ["report", "proposal", "manual"])
    def test_init_scaffold_lint_and_build(self, tmp_path: Path, level: str, mode: str) -> None:
        scaf_dir = tmp_path / f"scaf_{level}_{mode}"
        proc_init = run_py(GEN_SCRIPT, ["--init-scaffold", str(scaf_dir), "--level", level, "--mode", mode])
        assert proc_init.returncode == 0, f"init-scaffold failed: {proc_init.stdout}\n{proc_init.stderr}"
        assert (scaf_dir / "meta.yaml").exists()
        assert (scaf_dir / "chapters").is_dir()
        md_files = list((scaf_dir / "chapters").glob("*.md"))
        assert len(md_files) >= 1

        proc_lint = run_py(LINT_SCRIPT, ["--input", str(scaf_dir), "--compact"])
        assert proc_lint.returncode == 0, f"Scaffold lint failed ({level}/{mode}): {proc_lint.stdout}\n{proc_lint.stderr}"
        ldata = load_json_output(proc_lint)
        assert ldata.get("passed") is True
        assert ldata.get("error_count", 0) == 0
        assert ldata.get("warning_count", 0) == 0, f"Expected 0 warnings on scaffold ({level}/{mode}): {ldata}"

        out_docx = tmp_path / f"out_{level}_{mode}.docx"
        proc_gen = run_py(GEN_SCRIPT, ["--input", str(scaf_dir), "--output", str(out_docx)])
        assert proc_gen.returncode == 0, f"Scaffold build failed ({level}/{mode}): {proc_gen.stdout}\n{proc_gen.stderr}"
        assert out_docx.exists() and out_docx.stat().st_size > 5_000

        if mode == "report":
            val = run_py(VAL_SCRIPT, ["--input", str(out_docx)])
            assert val.returncode == 0, f"Scaffold report validation failed ({level}): {val.stdout}\n{val.stderr}"
            vdata = load_json_output(val)
            assert vdata.get("passed") is True and vdata.get("error_count") == 0

    def test_zwsp_never_inside_placeholders_and_none_never_rendered(self, tmp_path: Path) -> None:
        cfg = load_minimal_data()
        # Add Thai placeholder & None table cell & None source
        cfg["chapters"][0]["sections"][0]["blocks"].append(
            {"type": "paragraph", "text": "ทดสอบข้อความไทยปกติและ [กรอกข้อมูลจริง: ภาคเรียนที่ 2 ปีการศึกษา 2569] ครบถ้วน"}
        )
        cfg["chapters"][2]["sections"][0]["blocks"][1]["rows"][0][1] = None
        cfg["chapters"][2]["sections"][0]["blocks"][1]["source"] = None
        in_yaml = tmp_path / "zwsp_none.yaml"
        out_docx = tmp_path / "zwsp_none.docx"
        in_yaml.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

        proc = run_py(GEN_SCRIPT, ["--input", str(in_yaml), "--output", str(out_docx)])
        assert proc.returncode == 0, proc.stderr

        root = read_docx_xml(out_docx)
        # Reconstruct paragraph text to check brackets across runs
        for p in root.findall(".//w:p", NS):
            p_text = "".join(t.text or "" for t in p.findall(".//w:t", NS))
            for m in re.finditer(r"\[[^\[\]]+\]", p_text):
                assert "\u200b" not in m.group(0), f"ZWSP found inside placeholder: {m.group(0)!r}"

        # Ensure literal "None" does NOT appear inside any table cell
        for tc in root.findall(".//w:tc", NS):
            cell_text = "".join(t.text or "" for t in tc.findall(".//w:t", NS)).strip()
            assert cell_text != "None", "YAML null cell rendered as literal 'None'"
            assert "ที่มา: None" not in cell_text

    def test_academic_double_split_table_borders(self, tmp_path: Path) -> None:
        """OVEC p.81 rule 6: non-final split chunks have single bottom border; final chunk has double."""
        cfg = load_minimal_data()
        cfg["settings"]["table_border_style"] = "academic_double"
        # Ensure table splits into 3 chunks (2, 2, 2 = 6 rows)
        cfg["chapters"][2]["sections"][0]["blocks"][1] = {
            "type": "table",
            "id": "tbl_split_border",
            "title": "ตารางทดสอบเส้นขอบแบ่งหน้า",
            "headers": ["รายการ", "ค่า", "หมายเหตุ"],
            "col_widths": ["40%", "20%", "40%"],
            "split_at_rows": [2, 2, 2],
            "rows": [
                ["แถวที่ 1", "10", "ชิ้นแรก"],
                ["แถวที่ 2", "20", "ชิ้นแรก"],
                ["แถวที่ 3", "30", "ชิ้นกลาง"],
                ["แถวที่ 4", "40", "ชิ้นกลาง"],
                ["แถวที่ 5", "50", "ชิ้นสุดท้าย"],
                ["รวมทั้งหมด", "150", "สรุป"],
            ],
        }
        in_yaml = tmp_path / "split_borders.yaml"
        out_docx = tmp_path / "split_borders.docx"
        in_yaml.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

        proc = run_py(GEN_SCRIPT, ["--input", str(in_yaml), "--output", str(out_docx)])
        assert proc.returncode == 0, proc.stderr

        root = read_docx_xml(out_docx)
        # Find the 3 chunks of our data table by checking header text "รายการ"
        chunks = []
        for tbl in root.findall(".//w:tbl", NS):
            first_row_txt = "".join(t.text or "" for t in tbl.findall("./w:tr[1]//w:t", NS))
            if "รายการ" in first_row_txt and "หมายเหตุ" in first_row_txt:
                chunks.append(tbl)
        assert len(chunks) == 3, f"Expected 3 split table chunks, found {len(chunks)}"

        def get_bottom_border_vals(tbl: etree._Element) -> set[str]:
            vals: set[str] = set()
            tbl_b = tbl.find("./w:tblPr/w:tblBorders/w:bottom", NS)
            if tbl_b is not None and tbl_b.get(f"{{{W_NS}}}val"):
                vals.add(tbl_b.get(f"{{{W_NS}}}val"))
            last_tr = tbl.findall("./w:tr", NS)[-1]
            for tc in last_tr.findall("./w:tc", NS):
                b = tc.find("./w:tcPr/w:tcBorders/w:bottom", NS)
                if b is not None and b.get(f"{{{W_NS}}}val"):
                    vals.add(b.get(f"{{{W_NS}}}val"))
            return vals

        for idx in (0, 1):
            bvals = get_bottom_border_vals(chunks[idx])
            assert "double" not in bvals, f"Non-final chunk {idx} must NOT have double bottom border: {bvals}"
            assert "single" in bvals, f"Non-final chunk {idx} should have single bottom border: {bvals}"

        final_bvals = get_bottom_border_vals(chunks[2])
        assert "double" in final_bvals, f"Final chunk must have double bottom border: {final_bvals}"

    def test_bibliography_auto_sort_and_prev_author_edge_cases(self, tmp_path: Path) -> None:
        cfg = load_minimal_data()
        cfg["bibliography"] = {
            "auto_sort": True,
            "thai": [
                # Leading vowel เ / แ tests: เกษม (ก) must come BEFORE เขมร (ข) and ก่อน บุญชม (บ)
                {"author": "บุญชม ศรีสะอาด.", "title": "การวิจัยเบื้องต้น.", "rest": "กรุงเทพฯ : สุวีริยาสาส์น, 2560."},
                {"author": "เขมร พัฒนา.", "title": "ระบบฐานข้อมูล.", "rest": "กรุงเทพฯ : ซีเอ็ด, 2565."},
                {"author": "เกษม สุขใจ.", "title": "โครงสร้างข้อมูล.", "rest": "กรุงเทพฯ : ซีเอ็ด, 2564."},
                # Same author with slight whitespace/period difference -> should use _______ .
                {"author": "เกษม สุขใจ", "title": "อัลกอริทึมประยุกต์.", "rest": "กรุงเทพฯ : ซีเอ็ด, 2566."},
                # Empty author entry followed by another entry must NOT inherit prev_author
                {"author": "", "title": "พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562.", "rest": "ราชกิจจานุเบกษา, 2562."},
                {"author": "", "title": "ระเบียบกระทรวงศึกษาธิการ.", "rest": "กรุงเทพฯ, 2563."},
            ],
            "english": [
                {"author": "Sommerville, Ian.", "title": "Software Engineering.", "rest": "2016."},
                {"author": "Best, John W.", "title": "Research in Education.", "rest": "2006."},
            ],
        }
        in_yaml = tmp_path / "bib_sort.yaml"
        out_docx = tmp_path / "bib_sort.docx"
        in_yaml.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

        proc = run_py(GEN_SCRIPT, ["--input", str(in_yaml), "--output", str(out_docx)])
        assert proc.returncode == 0, proc.stderr

        root = read_docx_xml(out_docx)
        paras = ["".join(t.text or "" for t in p.findall(".//w:t", NS)).replace("\u200b", "").strip() for p in root.findall(".//w:p", NS)]
        bib_idx = next(i for i, txt in enumerate(paras) if txt == "บรรณานุกรม")
        bib_lines = [txt for txt in paras[bib_idx + 1 :] if txt and not txt.startswith("ภาคผนวก")]
        bib_slice = bib_lines[:8]
        joined = "\n".join(bib_slice)

        # Thai Royal Institute order: เกษม (ก) < เขมร (ข) < บุญชม (บ)
        pos_kasem = next(i for i, l in enumerate(bib_slice) if "เกษม สุขใจ" in l)
        pos_khamen = next(i for i, l in enumerate(bib_slice) if "เขมร พัฒนา" in l)
        pos_boonchom = next(i for i, l in enumerate(bib_slice) if "บุญชม ศรีสะอาด" in l)
        assert pos_kasem < pos_khamen < pos_boonchom, f"Bad Thai dictionary sort:\n{joined}"

        # Second เกษม สุขใจ entry should be deduplicated with underscores (______)
        pos_algo = next(i for i, l in enumerate(bib_slice) if "อัลกอริทึมประยุกต์" in l)
        assert pos_algo == pos_kasem + 1
        assert "______" in bib_slice[pos_algo], f"Expected prev_author replacement on normalized match: {bib_slice[pos_algo]!r}"

        # Empty-author entries must NOT get replaced by ______
        for l in bib_slice:
            if "พระราชบัญญัติ" in l or "ระเบียบกระทรวงศึกษาธิการ" in l:
                assert not l.startswith("______"), f"Empty author falsely got prev_author underscore: {l!r}"

        # English A-Z: Best before Sommerville
        pos_best = next(i for i, l in enumerate(bib_slice) if "Best, John W." in l)
        pos_som = next(i for i, l in enumerate(bib_slice) if "Sommerville, Ian." in l)
        assert pos_best < pos_som, f"Bad English A-Z sort:\n{joined}"

    def test_landscape_and_rich_blocks_and_refs(self, tmp_path: Path) -> None:
        fig_img = make_test_png(tmp_path / "arch.png", size=(800, 500))
        portrait_img = make_test_png(tmp_path / "author.png", size=(300, 400))

        cfg = load_minimal_data()
        cfg["settings"]["allow_landscape"] = True
        cfg["metadata"]["authors"][0]["bio"]["photo_path"] = str(portrait_img)
        # Update Ch.4 reference from tbl_plan to tbl_wide since we replace Ch.3's blocks
        cfg["chapters"][3]["sections"][0]["blocks"][0]["text"] = (
            "ผลการทดสอบตาม {{ref:tbl_wide}} ผ่าน 100% ส่วนแบบประเมินรอเก็บข้อมูลจริง [กรอกข้อมูลจริง: ค่าเฉลี่ยและ S.D.]"
        )
        cfg["chapters"][2]["sections"][0]["blocks"] = [
            {"type": "paragraph", "text": "อ้างอิง {{ref:tbl_wide}} และ {{ref:fig_wide}} รวมถึง **ตัวหนา** *ตัวเอียง* H~2~O และ x^2^"},
            {
                "type": "table",
                "id": "tbl_wide",
                "title": "ตารางแนวนอนพร้อมผสานเซลล์",
                "orientation": "landscape",
                "headers": ["หัวข้อ", "Q1", "Q2", "Q3", "Q4"],
                "col_widths": ["40%", "15%", "15%", "15%", "15%"],
                "split_at_rows": "auto",
                "rows": [
                    [{"text": "ระยะที่ 1", "rowspan": 2}, {"text": "วิเคราะห์", "colspan": 2}, "ออกแบบ", "รีวิว"],
                    ["พัฒนา", "ทดสอบ", "ปรับปรุง", "ส่งมอบ"],
                ],
            },
            {
                "type": "figure",
                "id": "fig_wide",
                "path": str(fig_img),
                "caption": "แผนภาพสถาปัตยกรรมทดสอบ",
                "width_in": 4.5,
                "source": "ผู้จัดทำ",
            },
            {"type": "code", "language": "python", "caption": "โค้ดตัวอย่าง", "code": "def mean(xs):\n    return sum(xs) / len(xs)"},
            {"type": "equation", "id": "eq_avg", "formula": r"\bar{x} = \frac{\sum x}{n}", "number": "(3.1)"},
            {"type": "equation", "id": "eq_sd", "formula": r"S.D. = \sqrt{\frac{\sum (x_i - \bar{x})^2}{n - 1}}", "number": "(3.2)"},
            {
                "type": "list",
                "style": "numbered",
                "items": [
                    {"text": "หัวข้อหลัก 1", "children": ["ข้อย่อย 1.1", "ข้อย่อย 1.2"]},
                    "หัวข้อหลัก 2",
                ],
            },
        ]
        in_yaml = tmp_path / "rich.yaml"
        out_docx = tmp_path / "rich.docx"
        in_yaml.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

        proc = run_py(GEN_SCRIPT, ["--input", str(in_yaml), "--output", str(out_docx)])
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"

        root = read_docx_xml(out_docx)
        full_text = "".join(t.text or "" for t in root.findall(".//w:t", NS)).replace("\u200b", "")
        # Cross-refs resolved, no raw {{ref:...}} left
        assert "{{ref:" not in full_text
        assert "ตารางที่ 1" in full_text
        assert "ภาพที่ 1" in full_text

        # Landscape section present
        landscapes = root.xpath(".//w:pgSz[@w:orient='landscape']", namespaces=NS)
        assert len(landscapes) >= 1, "Expected at least 1 landscape section"

        # Colspan & rowspan XML present
        assert len(root.findall(".//w:gridSpan", NS)) >= 1
        assert len(root.findall(".//w:vMerge", NS)) >= 1

        # OMML equations present (fraction, radical, superscript, subscript)
        assert len(root.findall(".//m:oMath", NS)) >= 2
        assert len(root.findall(".//m:f", NS)) >= 1  # \frac rendered as OMML fraction
        assert len(root.findall(".//m:rad", NS)) >= 1  # \sqrt rendered as OMML radical
        assert len(root.findall(".//m:sSup", NS)) >= 1  # ^2 rendered as OMML superscript
        assert len(root.findall(".//m:sSub", NS)) >= 1  # _i rendered as OMML subscript

        # Code block Consolas font present
        consolas = root.xpath(".//w:rFonts[@w:ascii='Consolas']", namespaces=NS)
        assert len(consolas) >= 1

        # Embedded images (figure + author bio photo = >=2 media files)
        with zipfile.ZipFile(out_docx, "r") as zf:
            media = [n for n in zf.namelist() if n.startswith("word/media/")]
        assert len(media) >= 2, f"Expected >=2 embedded images (figure + bio photo), found {media}"

    def test_l2_subheading_indent_and_space_before_and_toc_cont_spacer(self, tmp_path: Path) -> None:
        """Verify L2 indent (0.50 in numbered / 0.75 in unnumbered), Word space_before on H2, and TOC (ต่อ) spacer."""
        for style_mode, expected_dxa in (("numbered", "720"), ("unnumbered", "1080")):
            cfg = load_minimal_data()
            cfg["settings"]["heading_style"] = style_mode
            cfg["chapters"][0]["sections"][0]["blocks"].append(
                {"type": "subheading", "level": 2, "title": "1.1.1 หัวข้อย่อยทดสอบระยะเยื้อง"}
            )
            in_yaml = tmp_path / f"l2_{style_mode}.yaml"
            out_docx = tmp_path / f"l2_{style_mode}.docx"
            in_yaml.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

            proc = run_py(GEN_SCRIPT, ["--input", str(in_yaml), "--output", str(out_docx)])
            assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"

            styles_root = read_docx_xml(out_docx, "word/styles.xml")
            h3_style = next(
                (s for s in styles_root.findall("w:style", NS) if s.get(f"{{{W_NS}}}styleId") == "Heading3"),
                None,
            )
            assert h3_style is not None
            h3_ind = h3_style.find("./w:pPr/w:ind", NS)
            assert h3_ind is not None and h3_ind.get(f"{{{W_NS}}}left") == expected_dxa, (
                f"Heading3 left indent mismatch for {style_mode}: expected {expected_dxa}, got {h3_ind.attrib if h3_ind is not None else None}"
            )

            # Verify TOC continuation header has spacer separating page letter (1.0") from สารบัญ (ต่อ) (>=1.5")
            with zipfile.ZipFile(out_docx, "r") as zf:
                toc_hdr_found = False
                for name in zf.namelist():
                    if name.startswith("word/header") and name.endswith(".xml"):
                        hdr_xml = zf.read(name).decode("utf-8", errors="replace")
                        if "สารบัญ (ต่อ)" in hdr_xml:
                            toc_hdr_found = True
                            hroot = etree.fromstring(zf.read(name))
                            # Must contain >=2 paragraphs before/with สารบัญ (ต่อ) or explicit spacing pushing it >=1.5"
                            assert len(hroot.findall(".//w:p", NS)) >= 3
                assert toc_hdr_found, "Expected สารบัญ (ต่อ) continuation header XML"

    def test_table_header_keep_next_20col_portrait_clamping_a4_lock_and_omml_sum_bar(self, tmp_path: Path) -> None:
        """Anti-regression: tblHeader keepNext, strict A4 w:code='9', 20-col Gantt clamping under allow_landscape=false, OMML \\sum/\\bar{x}."""
        cfg = load_minimal_data()
        cfg["settings"]["allow_landscape"] = False
        # 20-column 18-week Gantt table marked landscape -> forced to Portrait A4 (<= 8308 dxa)
        gantt_headers = ["กิจกรรม"] + [f"W{i}" for i in range(1, 19)] + ["ผลลัพธ์"]
        gantt_row = ["พัฒนาและทดสอบ"] + ["/" if 5 <= i <= 12 else "" for i in range(1, 19)] + ["ระบบสมบูรณ์"]
        cfg["chapters"][2]["sections"][0]["blocks"].extend(
            [
                {
                    "type": "table",
                    "id": "tbl_gantt_20",
                    "title": "แผนการดำเนินงาน 18 สัปดาห์ (20 คอลัมน์)",
                    "orientation": "landscape",
                    "headers": gantt_headers,
                    "rows": [gantt_row],
                },
                {"type": "equation", "formula": r"\sum_{i=1}^{n} x_i + \bar{x}^2", "number": "(3.2)"},
            ]
        )
        in_yaml = tmp_path / "strict_portrait_gantt.yaml"
        out_docx = tmp_path / "strict_portrait_gantt.docx"
        in_yaml.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

        proc = run_py(GEN_SCRIPT, ["--input", str(in_yaml), "--output", str(out_docx)])
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"

        root = read_docx_xml(out_docx)
        # 1. Every section has strict Portrait A4 w:code='9', exact 11906x16838, w:orient='portrait'
        sect_prs = root.xpath(".//w:sectPr", namespaces=NS)
        assert len(sect_prs) >= 5
        for sp in sect_prs:
            pg = sp.find("w:pgSz", namespaces=NS)
            assert pg is not None
            assert pg.get(f"{{{W_NS}}}w") == "11906"
            assert pg.get(f"{{{W_NS}}}h") == "16838"
            assert pg.get(f"{{{W_NS}}}code") == "9"
            assert pg.get(f"{{{W_NS}}}orient") == "portrait"

        # 2. 20-col Gantt table grid & cell widths stay strictly <= 8308 dxa and header has <w:keepNext/>
        gantt_tbl = None
        for tbl in root.findall(".//w:tbl", NS):
            gcs = tbl.findall("./w:tblGrid/w:gridCol", NS)
            if len(gcs) == 20:
                gantt_tbl = tbl
                grid_sum = sum(int(gc.get(f"{{{W_NS}}}w") or 0) for gc in gcs)
                assert grid_sum <= 8308, f"20-col Gantt overflowed Portrait printable width: {grid_sum} dxa"
            # Every data table with tblHeader + body rows must have <w:keepNext/> on all header paragraphs
            trs = tbl.findall("./w:tr", NS)
            hdrs = [r for r in trs if r.find("./w:trPr/w:tblHeader", NS) is not None]
            if hdrs and len(trs) > len(hdrs):
                for hr in hdrs:
                    for p_el in hr.findall("./w:tc/w:p", NS):
                        assert p_el.find("./w:pPr/w:keepNext", NS) is not None, "Header row paragraph missing <w:keepNext/>"
        assert gantt_tbl is not None, "Expected 20-column Gantt table in DOCX"

        # 3. OMML \sum_{i=1}^{n} and \bar{x}^2 must NOT mangle into literal '\su' or stray '}'
        omml_texts = "".join(t.text or "" for t in root.findall(".//m:t", NS))
        assert "\\su" not in omml_texts and "}" not in omml_texts, f"Mangled OMML text: {omml_texts!r}"
        assert "∑" in omml_texts and "x\u0304" in omml_texts

        # 4. Passes validate_spvc_docx.py (strict Portrait A4 default) with 0 errors
        val = run_py(VAL_SCRIPT, ["--input", str(out_docx), "--compact"])
        assert val.returncode == 0, f"Strict portrait DOCX failed validation: {val.stdout}\n{val.stderr}"
        vdata = load_json_output(val)
        assert vdata.get("passed") is True and vdata.get("error_count") == 0

    def test_black_arrow_gantt_portrait_a4_and_blue_fill_ban(self, tmp_path: Path) -> None:
        """OVEC 18-week Gantt must fit Portrait A4 (5.77 in) with 300-DPI black arrows (ZERO #8EA9DB blue fill, ZERO SegoeUISymbol)."""
        cfg = load_minimal_data()
        # 20-col Portrait A4 Gantt using merged black-arrow cells
        col_w = [0.33, 2.02] + [0.19] * 18
        cfg["chapters"][2]["sections"][0]["blocks"].append(
            {
                "type": "table",
                "id": "tbl_ovec_arrow_gantt",
                "title": "แผนการดำเนินงานโครงงาน 18 สัปดาห์ (ลูกศรสีดำ)",
                "col_widths_in": col_w,
                "font_size": 11.5,
                "header_rows": [
                    [
                        {"text": "ที่", "rowspan": 2},
                        {"text": "ขั้นตอนการดำเนินงาน", "rowspan": 2},
                        {"text": "สัปดาห์ที่", "colspan": 18},
                    ],
                    [str(i) for i in range(1, 19)],
                ],
                "rows": [
                    ["1", "ศึกษาปัญหาและเสนอหัวข้อ", {"arrow": "both", "colspan": 4}, *([""] * 14)],
                    ["2", "ออกแบบและพัฒนาระบบ", *([""] * 4), {"arrow": "both", "colspan": 8}, *([""] * 6)],
                    ["3", "ทดสอบและจัดทำเล่มรายงาน", *([""] * 12), {"arrow": "right", "colspan": 6}],
                ],
            }
        )
        in_yaml = tmp_path / "arrow_gantt.yaml"
        out_docx = tmp_path / "arrow_gantt.docx"
        in_yaml.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")

        # Linter must pass cleanly (0 errors) on arrow cells without text
        lint = run_py(LINT_SCRIPT, ["--input", str(in_yaml), "--compact"])
        assert lint.returncode == 0, f"Arrow Gantt failed lint: {lint.stdout}\n{lint.stderr}"

        # Generator builds valid Portrait A4 DOCX with 3 embedded pure-black arrow PNGs and 0 blue fills
        gen = run_py(GEN_SCRIPT, ["--input", str(in_yaml), "--output", str(out_docx)])
        assert gen.returncode == 0, f"Arrow Gantt failed build: {gen.stdout}\n{gen.stderr}"
        val = run_py(VAL_SCRIPT, ["--input", str(out_docx), "--compact"])
        assert val.returncode == 0, f"Arrow Gantt failed validation: {val.stdout}\n{val.stderr}"

        # Explicit col_widths_in [0.33, 2.02] + [0.19]*18 must be preserved verbatim (activity col ~2909 dxa, week cols ~274 dxa)
        arrow_root = read_docx_xml(out_docx)
        gantt_cols = next(
            ([int(gc.get(f"{{{W_NS}}}w") or 0) for gc in t.findall("./w:tblGrid/w:gridCol", NS)]
             for t in arrow_root.findall(".//w:tbl", NS)
             if len(t.findall("./w:tblGrid/w:gridCol", NS)) == 20),
            None,
        )
        assert gantt_cols is not None and len(gantt_cols) == 20
        assert 2850 <= gantt_cols[1] <= 2950, f"Activity column width was crushed instead of preserving 2.02 in: {gantt_cols}"
        assert all(260 <= w <= 290 for w in gantt_cols[2:]), f"Week column widths were inflated instead of preserving 0.19 in: {gantt_cols}"
        assert sum(gantt_cols) <= 8308

        with zipfile.ZipFile(out_docx, "r") as zf:
            media = [n for n in zf.namelist() if n.startswith("word/media/")]
            assert len(media) == 3, f"Expected 3 embedded black arrow PNGs, found {media}"
            for mf in media:
                with Image.open(zf.open(mf)) as im:
                    raw_rgb = im.convert("RGB").tobytes()
                    pxs = [(raw_rgb[i], raw_rgb[i + 1], raw_rgb[i + 2]) for i in range(0, len(raw_rgb), 3)]
                    assert any(r < 20 and g < 20 and b < 20 for r, g, b in pxs), f"Arrow PNG {mf} missing black ink"
                    assert not any(b > r + 30 for r, g, b in pxs), f"Arrow PNG {mf} contains blue tint!"

        # Negative test: blue #8EA9DB Gantt shading MUST fail validate_spvc_docx.py
        cfg["chapters"][2]["sections"][0]["blocks"][-1]["rows"][0][2] = {"text": "", "colspan": 4, "shading": "8EA9DB"}
        bad_yaml = tmp_path / "blue_gantt.yaml"
        bad_docx = tmp_path / "blue_gantt.docx"
        bad_yaml.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        assert run_py(GEN_SCRIPT, ["--input", str(bad_yaml), "--output", str(bad_docx)]).returncode == 0
        val_bad = run_py(VAL_SCRIPT, ["--input", str(bad_docx), "--compact"])
        assert val_bad.returncode != 0, f"Validator failed to ban #8EA9DB blue Gantt fill: {val_bad.stdout}"
        assert "8ea9db" in val_bad.stdout.lower() or "blue gantt" in val_bad.stdout.lower()

    def test_thai_wrapping_nbsp_colon_identifiers_abstract_metadata_and_continuous_bib(self, tmp_path: Path) -> None:
        """Anti-regression (#22/#23): no body ความ/การ split, protected compounds, camelCase/11-char ZWSP, NBSP colon, dedup abstract labels, continuous bib."""
        cfg = load_minimal_data()
        cfg["metadata"]["department_th"] = "สาขาวิชาเทคโนโลยีสารสนเทศ"
        cfg["metadata"]["academic_year_th"] = "ปีการศึกษา 2569"
        cfg["metadata"]["academic_year_en"] = "Academic Year 2026"
        cfg["metadata"]["department_en"] = "Department of Information Technology"
        cfg["metadata"]["advisors"][0]["name_en"] = "Advisor Example"
        cfg["chapters"][0]["sections"][0]["blocks"].append(
            {
                "type": "paragraph",
                "text": (
                    "ประเมินความพึงพอใจและความปลอดภัย ยกห้องเรียน คลังภาพ ลูกโซ่แฮช "
                    "สืบทอด FinanceWebhookDispatcher และ database_url พร้อม receipts.student_id "
                    "(บุญชม ศรีสะอาด. 2560 : 120-124)"
                ),
            }
        )
        # Narrow table cell (< 1.15") with unbreakable placeholder -> auto-steps cell font size, 0 ZWSP inside [...]
        cfg["chapters"][2]["sections"][0]["blocks"].append(
            {
                "type": "table",
                "title": "ตารางทดสอบคอลัมน์แคบ",
                "headers": ["หัวข้อ", "ค่าเฉลี่ย"],
                "col_widths_in": [4.87, 0.90],
                "font_size": 15,
                "rows": [["ด้านความถูกต้อง", "[กรอกข้อมูลจริง]"]],
            }
        )

        in_yaml = tmp_path / "wrap_abs_bib.yaml"
        out_docx = tmp_path / "wrap_abs_bib.docx"
        in_yaml.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        assert run_py(GEN_SCRIPT, ["--input", str(in_yaml), "--output", str(out_docx)]).returncode == 0

        root = read_docx_xml(out_docx)
        full_raw = "".join(t.text or "" for t in root.findall(".//w:t", NS))

        # 1. Body compounds MUST NOT be split by ZWSP
        for compound in ("ความพึงพอใจ", "ความปลอดภัย", "ยกห้องเรียน", "คลังภาพ", "ลูกโซ่แฮช"):
            assert compound in full_raw, f"Compound word {compound!r} was split by ZWSP in body prose!"

        # 2. Identifier ZWSP: camelCase (>=16 chars), 11-char snake_case, and dotted identifier
        assert "Finance\u200bWebhook\u200bDispatcher" in full_raw
        assert "database_\u200burl" in full_raw
        assert "receipts.\u200bstudent_\u200bid" in full_raw

        # 3. NBSP before ' : ' in citations & bibliography
        assert "2560\u00a0: 120-124" in full_raw
        assert "\u00a0: สุวีริยา" in full_raw and "กรุงเทพฯ\u00a0: สุวีริยาสาส์น" in full_raw.replace("\u200b", "")

        # 4. Abstract TH/EN duplicate label prefixes stripped + Keywords hanging indent
        assert "สาขาวิชาเทคโนโลยีสารสนเทศ" not in "".join(
            t.text or "" for tbl in root.findall(".//w:tbl", NS)[:2] for t in tbl.findall(".//w:t", NS)
        ) or "สาขาวิชา" in full_raw
        # Check exact value cell text in Abstract TH/EN KV tables
        kv_vals = [
            "".join(t.text or "" for t in tr.findall("./w:tc[2]//w:t", NS)).replace("\u200b", "").strip()
            for tbl in root.findall(".//w:tbl", NS)
            for tr in tbl.findall("./w:tr", NS)
            if len(tr.findall("./w:tc", NS)) == 2
        ]
        assert "เทคโนโลยีสารสนเทศ" in kv_vals
        assert "2569" in kv_vals
        assert "2026" in kv_vals
        assert "Information Technology" in kv_vals
        assert "Advisor Example" in kv_vals
        # Verify Keywords / คำสำคัญ have hanging indent
        for p in root.findall(".//w:body/w:p", NS):
            ptxt = "".join(t.text or "" for t in p.findall(".//w:t", NS)).strip()
            if ptxt.startswith(("คำสำคัญ:", "Keywords:")):
                ind = p.find("./w:pPr/w:ind", NS)
                assert ind is not None and int(ind.get(f"{{{W_NS}}}hanging") or 0) >= 600

        # 5. Bibliography Thai -> English continuous (0 blank paragraph separator between them)
        body_ps = root.findall("./w:body/w:p", NS)
        texts = ["".join(t.text or "" for t in p.findall(".//w:t", NS)).replace("\u200b", "").strip() for p in body_ps]
        idx_boon = next(i for i, s in enumerate(texts) if s.startswith("บุญชม ศรีสะอาด."))
        idx_som = next(i for i, s in enumerate(texts) if s.startswith("Sommerville, Ian."))
        assert idx_som == idx_boon + 1, f"Unexpected blank separator between Thai & English bib: {texts[idx_boon:idx_som+1]}"

        # 6. Narrow placeholder cell stepped down < 15 pt and kept 0 ZWSP inside [...]
        for p in root.findall(".//w:tbl//w:p", NS):
            pt = "".join(t.text or "" for t in p.findall(".//w:t", NS))
            if "[กรอกข้อมูลจริง]" in pt:
                assert "\u200b" not in pt
                sz_el = p.find(".//w:rPr/w:sz", NS)
                assert sz_el is not None and int(sz_el.get(f"{{{W_NS}}}val") or 32) < 30

        # 7. Generated DOCX passes validate_spvc_docx.py cleanly
        val = run_py(VAL_SCRIPT, ["--input", str(out_docx), "--compact"])
        assert val.returncode == 0, f"DOCX failed validation: {val.stdout}"

    def test_init_scaffold_creates_project_context_ref_pointers_and_ch06_manual(self, tmp_path: Path) -> None:
        """Verify --init-scaffold generates project_context.md, Ref routing comments, 4 OMML equations in PWS ch03, and ch06_manual.md in manual mode."""
        pws_dir = tmp_path / "scaf_pws"
        assert run_py(GEN_SCRIPT, ["--init-scaffold", str(pws_dir), "--level", "pws", "--mode", "report"]).returncode == 0
        assert (pws_dir / "project_context.md").is_file()
        for ch_name, ref_name in (
            ("ch01.md", "references/ch1_intro.md"),
            ("ch02.md", "references/ch2_literature.md"),
            ("ch03.md", "references/ch3_methodology.md"),
            ("ch04.md", "references/ch4_results.md"),
            ("ch05.md", "references/ch5_conclusion.md"),
        ):
            ch_txt = (pws_dir / "chapters" / ch_name).read_text(encoding="utf-8")
            assert ref_name in ch_txt, f"{ch_name} missing routing pointer {ref_name}"
        ch3_txt = (pws_dir / "chapters" / "ch03.md").read_text(encoding="utf-8")
        for eq_id in ("eq_pct", "eq_ioc", "eq_mean", "eq_sd"):
            assert eq_id in ch3_txt

        man_dir = tmp_path / "scaf_manual"
        assert run_py(GEN_SCRIPT, ["--init-scaffold", str(man_dir), "--level", "pws", "--mode", "manual"]).returncode == 0
        assert (man_dir / "project_context.md").is_file()
        assert (man_dir / "chapters" / "ch06_manual.md").is_file()
        assert "references/ch6_manual.md" in (man_dir / "chapters" / "ch06_manual.md").read_text(encoding="utf-8")

    def test_modular_starter_spvc_yaml_and_single_chapter_preview_build(self, tmp_path: Path) -> None:
        """Build full modular_starter (with ```spvc-yaml 20-col black-arrow Gantt) AND single-chapter preview DOCX."""
        starter_dir = EXAMPLES_DIR / "modular_starter"
        full_docx = tmp_path / "modular_full.docx"
        proc_full = run_py(GEN_SCRIPT, ["--input", str(starter_dir), "--output", str(full_docx)])
        assert proc_full.returncode == 0, f"Full modular build failed: {proc_full.stdout}\n{proc_full.stderr}"
        val_full = run_py(VAL_SCRIPT, ["--input", str(full_docx), "--compact"])
        assert val_full.returncode == 0, f"Full modular validation failed: {val_full.stdout}"
        vdata = load_json_output(val_full)
        assert vdata.get("passed") is True and vdata.get("error_count") == 0

        # Verify ```spvc-yaml 20-col black-arrow Gantt rendered as 20-col Portrait table with arrow PNGs
        root_full = read_docx_xml(full_docx)
        gantt_tbls = [t for t in root_full.findall(".//w:tbl", NS) if len(t.findall("./w:tblGrid/w:gridCol", NS)) == 20]
        assert len(gantt_tbls) == 1
        assert len(gantt_tbls[0].findall(".//w:drawing", NS)) >= 4

        # Single-chapter preview build for Ch.4 (verifies cross-chapter {{ref:...}} resolves & 0 blank opening section)
        ch4_docx = tmp_path / "ch04_preview.docx"
        proc_ch4 = run_py(GEN_SCRIPT, ["--input", str(starter_dir), "--chapter", "4", "--output", str(ch4_docx)])
        assert proc_ch4.returncode == 0, f"Ch.4 preview build failed: {proc_ch4.stdout}\n{proc_ch4.stderr}"
        assert "ChapterFilter: 4" in proc_ch4.stdout
        root_ch4 = read_docx_xml(ch4_docx)
        assert len(root_ch4.xpath(".//w:sectPr", namespaces=NS)) == 1, "Single-chapter preview must not leave blank cover section"
        ch4_text = "".join(t.text or "" for t in root_ch4.findall(".//w:t", NS)).replace("\u200b", "")
        assert "บทที่ 4" in ch4_text
        assert "บทที่ 1" not in ch4_text
        assert "{{ref:" not in ch4_text
        assert "ตารางที่ 1" in ch4_text and "ตารางที่ 2" in ch4_text

        # Single-chapter preview build for Ch.3 by filename
        ch3_docx = tmp_path / "ch03_preview.docx"
        proc_ch3 = run_py(GEN_SCRIPT, ["--input", str(starter_dir), "--chapter", "ch03.md", "--output", str(ch3_docx)])
        assert proc_ch3.returncode == 0, proc_ch3.stderr
        root_ch3 = read_docx_xml(ch3_docx)
        assert len(root_ch3.findall(".//m:oMath", NS)) >= 2
        assert len([t for t in root_ch3.findall(".//w:tbl", NS) if len(t.findall("./w:tblGrid/w:gridCol", NS)) == 20]) == 1


# =============================================================================
# 2. QA, EXPORT & PROGRAMMATIC READER TESTS (scripts-qa)
# =============================================================================

class TestValidateDocx:
    def test_online_tag_not_flagged_as_placeholder(self, tmp_path: Path) -> None:
        out_docx = tmp_path / "online_test.docx"
        proc = run_py(GEN_SCRIPT, ["--input", str(MINIMAL_YAML), "--output", str(out_docx)])
        assert proc.returncode == 0, proc.stderr

        rep_path = tmp_path / "report.json"
        val = run_py(VAL_SCRIPT, ["--input", str(out_docx), "--report", str(rep_path)])
        assert val.returncode == 0, val.stdout
        report = json.loads(rep_path.read_text(encoding="utf-8"))
        all_msgs = json.dumps(report, ensure_ascii=False)
        assert "[ออนไลน์]" not in all_msgs and "[Online]" not in all_msgs

    def test_no_spacing_inside_table_cell_and_line_rule_auto_caught(self, tmp_path: Path) -> None:
        out_docx = tmp_path / "bad_spacing.docx"
        proc = run_py(GEN_SCRIPT, ["--input", str(MINIMAL_YAML), "--output", str(out_docx)])
        assert proc.returncode == 0, proc.stderr

        # Tamper with DOCX: inject bad line="360" lineRule="auto" inside a table cell paragraph
        tampered = tmp_path / "tampered_spacing.docx"
        with zipfile.ZipFile(out_docx, "r") as zin, zipfile.ZipFile(tampered, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "word/document.xml":
                    root = etree.fromstring(data)
                    tbl_p = root.find(".//w:tbl//w:tc/w:p", NS)
                    assert tbl_p is not None
                    pPr = tbl_p.find("./w:pPr", NS)
                    if pPr is None:
                        pPr = etree.SubElement(tbl_p, f"{{{W_NS}}}pPr")
                    sp = pPr.find("./w:spacing", NS)
                    if sp is None:
                        sp = etree.SubElement(pPr, f"{{{W_NS}}}spacing")
                    sp.set(f"{{{W_NS}}}line", "360")
                    sp.set(f"{{{W_NS}}}lineRule", "auto")
                    sp.set(f"{{{W_NS}}}after", "160")
                    data = etree.tostring(root, xml_declaration=True, encoding="UTF-8")
                zout.writestr(item, data)

        val = run_py(VAL_SCRIPT, ["--input", str(tampered), "--compact"])
        vdata = load_json_output(val)
        all_findings = json.dumps(vdata.get("errors", []) + vdata.get("warnings", []), ensure_ascii=False).lower()
        assert "table-cell" in all_findings or "table" in all_findings, f"Expected table-cell No Spacing diagnostic, got: {vdata}"
        assert "linerule" in all_findings and "auto" in all_findings, f"Expected lineRule='auto' diagnostic, got: {vdata}"

    def test_chapter_10_not_misdetected_as_chapter_1(self) -> None:
        src = VAL_SCRIPT.read_text(encoding="utf-8")
        # Verify exact regex/boundary check instead of naive startswith("บทที่ 1")
        assert 'startswith("บทที่ 1")' not in src and "startswith('บทที่ 1')" not in src
        m = re.search(r"CH1_RE\s*=\s*re\.compile\((.+?)\)", src)
        assert m is not None, "Expected CH1_RE boundary regex in validate_spvc_docx.py"
        # Evaluate CH1_RE in an isolated subprocess (avoids loading pypdfium2 DLL inside pytest process)
        chk = subprocess.run(
            [
                sys.executable,
                "-c",
                f"import sys; sys.path.insert(0, {str(SCRIPTS_DIR)!r}); import validate_spvc_docx as v; "
                "assert v.CH1_RE.match('บทที่ 1'); assert v.CH1_RE.match('บทที่ 1 บทนำ'); "
                "assert not v.CH1_RE.match('บทที่ 10'); assert not v.CH1_RE.match('บทที่ 10 สรุป'); print('OK')",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )
        assert chk.returncode == 0 and "OK" in chk.stdout, f"CH1_RE check failed: {chk.stdout}\n{chk.stderr}"

    def test_validate_compact_output_is_tiny(self, tmp_path: Path) -> None:
        out_docx = tmp_path / "compact_chk.docx"
        run_py(GEN_SCRIPT, ["--input", str(MINIMAL_YAML), "--output", str(out_docx)])
        val = run_py(VAL_SCRIPT, ["--input", str(out_docx), "--compact"])
        assert val.returncode == 0
        out = val.stdout.strip()
        assert len(out) < 1500, f"Compact JSON too large ({len(out)} chars): {out}"
        vdata = json.loads(out)
        assert vdata.get("passed") is True
        assert vdata.get("error_count") == 0
        assert "checks_summary" in vdata

    def test_validate_pdf_fail_closed_when_engines_missing(self, tmp_path: Path) -> None:
        """If neither pypdfium2 nor fitz is available, validate_pdf MUST fail closed (never PASS)."""
        assert REAL_DOCX.exists() and REAL_PDF.exists()
        blocker = tmp_path / "block_pdf_engines.py"
        blocker.write_text(
            "import sys\n"
            "class BlockFinder:\n"
            "    def find_spec(self, fullname, path, target=None):\n"
            "        if fullname in ('pypdfium2', 'fitz') or fullname.startswith(('pypdfium2.', 'fitz.')):\n"
            "            raise ImportError(f'Blocked {fullname} for fail-closed test')\n"
            "sys.meta_path.insert(0, BlockFinder())\n"
            "import runpy\n"
            f"sys.argv = [{str(VAL_SCRIPT)!r}, '--input', {str(REAL_DOCX)!r}, '--pdf', {str(REAL_PDF)!r}, '--compact']\n"
            f"runpy.run_path({str(VAL_SCRIPT)!r}, run_name='__main__')\n",
            encoding="utf-8",
        )
        proc = subprocess.run(
            [sys.executable, str(blocker)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        assert proc.returncode != 0, f"Expected fail-closed non-zero exit when PDF engines missing! stdout={proc.stdout}"
        data = load_json_output(proc)
        assert data.get("passed") is False

    def test_validate_real_report_and_pdf_with_fast_histogram(self, tmp_path: Path) -> None:
        assert REAL_DOCX.exists() and REAL_PDF.exists()
        src = VAL_SCRIPT.read_text(encoding="utf-8")
        assert ".histogram()" in src, "Expected C-level PIL .histogram() in validate_spvc_docx.py"
        assert "sum(1 for v in pixels" not in src, "Old slow pure-Python pixel loop still present!"

        # Check whether REAL_DOCX has been rebuilt with v2.3.1 (strict A4 w:code='9' + NBSP colon lock '\u00a0:')
        real_root = read_docx_xml(REAL_DOCX)
        first_pg = real_root.find(".//w:pgSz", NS)
        all_real_txt = "".join(t.text or "" for t in real_root.findall(".//w:t", NS))
        is_v23_rebuilt = (
            first_pg is not None
            and first_pg.get(f"{{{W_NS}}}code") == "9"
            and all_real_txt.count("\u00a0:") >= 4
        )

        rep_path = tmp_path / "live_report_val.json"
        t0 = time.perf_counter()
        val = run_py(VAL_SCRIPT, ["--input", str(REAL_DOCX), "--pdf", str(REAL_PDF), "--compact"])
        elapsed = time.perf_counter() - t0
        assert elapsed < 30.0, f"PDF validation too slow ({elapsed:.2f}s)"
        assert len(val.stdout.strip().splitlines()) == 1
        assert_no_base64_blobs(val.stdout)
        vdata = load_json_output(val)

        if not is_v23_rebuilt:
            # Pre-v2.3.1 report in output/: verify new gates catch live defects
            assert val.returncode != 0 and vdata.get("passed") is False
            flagged_issues = {fp.get("issue") for fp in vdata.get("flagged_pages", [])}
            assert any(
                k in flagged_issues
                for k in ("orphan_table_header", "orphan_leading_colon", "stretched_thai_distribute", "table_cell_mid_word_chop")
            ), f"Expected live spacing/layout defects caught: {vdata}"
            return

        assert val.returncode == 0, f"Live rebuilt report failed validation: {val.stdout}\n{val.stderr}"
        assert vdata.get("passed") is True and vdata.get("error_count") == 0
        assert vdata.get("pdf_pages", 0) >= 50
        assert vdata.get("checks_summary", {}).get("pdf_verification") == "PASS"
        for k in ("ooxml_integrity", "page_layout", "typography", "sections_and_pagination", "auto_fields", "academic_hygiene", "tables", "images"):
            assert vdata["checks_summary"].get(k) == "PASS", f"OOXML check {k} failed: {vdata}"
        assert len(val.stdout.strip()) < 2500

        # Verify v2.3 anti-regression metrics in full JSON report
        val_full = run_py(VAL_SCRIPT, ["--input", str(REAL_DOCX), "--pdf", str(REAL_PDF), "--full", "--report", str(rep_path)])
        assert val_full.returncode == 0
        full = json.loads(rep_path.read_text(encoding="utf-8"))
        checks = full.get("checks", {})
        assert checks["sections_and_pagination"].get("l2_subheadings_checked", 0) >= 15
        assert checks["sections_and_pagination"].get("l2_indent_issues") == 0
        assert checks["academic_hygiene"].get("omml_equation_count", 0) >= 4
        pdf_chk = checks["pdf_verification"]
        assert pdf_chk.get("non_a4_pages") == []
        assert pdf_chk.get("landscape_pages") == []
        assert pdf_chk.get("orphan_table_headers") == []
        assert pdf_chk.get("unlabelled_table_repeats") == []
        assert pdf_chk.get("stray_top_drop_pages") == []
        assert pdf_chk.get("toc_header_margin_issues") == 0
        assert pdf_chk.get("toc_entries_verified", 0) >= 70 and pdf_chk.get("toc_mismatches") == 0
        assert pdf_chk.get("cached_toc_entries_verified", 0) >= 70 and pdf_chk.get("cached_toc_mismatches") == 0

    def test_validate_catches_l2_flush_left_indent_and_stray_top_drop(self, tmp_path: Path) -> None:
        """Validator must catch flush-left L2 (X.Y.Z) subheadings and stray page-top blank drops (1.72\"-1.95\")."""
        cfg = load_minimal_data()
        cfg["chapters"][0]["sections"][0]["blocks"].append(
            {"type": "subheading", "level": 2, "title": "1.1.1 หัวข้อย่อยทดสอบการตรวจเยื้อง"}
        )
        in_yaml = tmp_path / "l2_val.yaml"
        clean_docx = tmp_path / "l2_val.docx"
        in_yaml.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        assert run_py(GEN_SCRIPT, ["--input", str(in_yaml), "--output", str(clean_docx)]).returncode == 0

        # Tamper DOCX: strip left indent from Heading3 style AND the 1.1.1 paragraph
        tampered_docx = tmp_path / "l2_flush_left.docx"
        with zipfile.ZipFile(clean_docx, "r") as zin, zipfile.ZipFile(tampered_docx, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "word/styles.xml":
                    root = etree.fromstring(data)
                    for st in root.findall("w:style", NS):
                        if st.get(f"{{{W_NS}}}styleId") == "Heading3":
                            for ind in st.findall("./w:pPr/w:ind", NS):
                                ind.getparent().remove(ind)
                    data = etree.tostring(root, xml_declaration=True, encoding="UTF-8")
                elif item.filename == "word/document.xml":
                    root = etree.fromstring(data)
                    for p in root.findall(".//w:body/w:p", NS):
                        txt = "".join(t.text or "" for t in p.findall(".//w:t", NS)).replace("\u200b", "").strip()
                        if txt.startswith("1.1.1 "):
                            for ind in p.findall("./w:pPr/w:ind", NS):
                                ind.getparent().remove(ind)
                    data = etree.tostring(root, xml_declaration=True, encoding="UTF-8")
                zout.writestr(item, data)

        val_l2 = run_py(VAL_SCRIPT, ["--input", str(tampered_docx), "--compact"])
        assert val_l2.returncode != 0, f"Expected failure on flush-left L2 subheading: {val_l2.stdout}"
        dl2 = load_json_output(val_l2)
        assert dl2.get("checks_summary", {}).get("sections_and_pagination") == "FAIL"

        # Synthetic PDF with stray page-top blank drop (first body line at y = 1.82" = 131 pt from top -> y_pt = 711)
        drop_pdf = make_minimal_pdf(
            tmp_path / "stray_drop.pdf",
            [
                {"lines": ["Cover Page Title", "Vocational College", "Year 2026"]},
                {"lines": ["Inside Cover Title", "Student Name", "Advisor Name"]},
                {"lines": ["Normal Body Page", "Line 2 normal", "Line 3 normal", "Line 4 normal", "Line 5 normal"]},
                {
                    "lines": [
                        (108, 700, "2.4 Section Heading Dropped By Stray Blank Line"),
                        (108, 678, "Body paragraph line one continuing normally on page four."),
                        (108, 656, "Body paragraph line two continuing normally on page four."),
                        (108, 634, "Body paragraph line three continuing normally on page four."),
                        (108, 612, "Body paragraph line four continuing normally on page four."),
                    ]
                },
            ],
        )
        rep_drop = tmp_path / "drop_rep.json"
        run_py(VAL_SCRIPT, ["--input", str(clean_docx), "--pdf", str(drop_pdf), "--report", str(rep_drop)])
        dfull = json.loads(rep_drop.read_text(encoding="utf-8"))
        issues = {fp.get("issue") for fp in dfull.get("flagged_pages", [])}
        assert "stray_top_blank_drop" in issues, f"Did not catch stray top-of-page blank drop: {dfull.get('flagged_pages')}"

    def test_validate_compact_is_default_and_full_opt_out(self, tmp_path: Path) -> None:
        out_docx = tmp_path / "default_compact.docx"
        proc_g = run_py(GEN_SCRIPT, ["--input", str(MINIMAL_YAML), "--output", str(out_docx)])
        assert proc_g.returncode == 0, proc_g.stderr

        # Default (NO --compact flag) must emit single-line minified JSON
        val_def = run_py(VAL_SCRIPT, ["--input", str(out_docx)])
        assert val_def.returncode == 0, val_def.stdout
        out_def = val_def.stdout.strip()
        assert len(out_def.splitlines()) == 1
        assert len(out_def.encode("utf-8")) < 1000
        vdata = json.loads(out_def)
        assert vdata.get("passed") is True and vdata.get("error_count") == 0

        # --full opts out to verbose human-readable output
        val_full = run_py(VAL_SCRIPT, ["--input", str(out_docx), "--full"])
        assert val_full.returncode == 0
        assert len(val_full.stdout) > len(out_def) + 200

    def test_validate_catches_ooxml_forbidden_symbols_and_hf_font_leaks(self, tmp_path: Path) -> None:
        out_docx = tmp_path / "clean_for_tamper.docx"
        proc_g = run_py(GEN_SCRIPT, ["--input", str(MINIMAL_YAML), "--output", str(out_docx)])
        assert proc_g.returncode == 0, proc_g.stderr

        tampered = tmp_path / "tampered_sym_hf.docx"
        with zipfile.ZipFile(out_docx, "r") as zin, zipfile.ZipFile(tampered, "w", zipfile.ZIP_DEFLATED) as zout:
            hf_tampered = False
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "word/document.xml":
                    root = etree.fromstring(data)
                    first_t = root.find(".//w:body//w:p//w:t", NS)
                    assert first_t is not None
                    first_t.text = (first_t.text or "") + " ✓"
                    data = etree.tostring(root, xml_declaration=True, encoding="UTF-8")
                elif item.filename.startswith("word/header") and item.filename.endswith(".xml") and not hf_tampered:
                    root = etree.fromstring(data)
                    rpr = root.find(".//w:rPr", NS)
                    if rpr is not None:
                        rfonts = rpr.find("./w:rFonts", NS)
                        if rfonts is None:
                            rfonts = etree.SubElement(rpr, f"{{{W_NS}}}rFonts")
                        rfonts.set(f"{{{W_NS}}}ascii", "Angsana New")
                        rfonts.set(f"{{{W_NS}}}cs", "Angsana New")
                        data = etree.tostring(root, xml_declaration=True, encoding="UTF-8")
                        hf_tampered = True
                zout.writestr(item, data)
        assert hf_tampered, "Expected at least one header XML part with w:rPr to tamper"

        val = run_py(VAL_SCRIPT, ["--input", str(tampered), "--compact"])
        assert val.returncode != 0, f"Expected validation failure on ✓ + header font leak: {val.stdout}"
        vdata = load_json_output(val)
        assert vdata.get("passed") is False
        assert vdata.get("checks_summary", {}).get("typography") == "FAIL"
        err_blob = json.dumps(vdata.get("errors", []), ensure_ascii=False).lower()
        assert "forbidden" in err_blob or "✓" in err_blob or "symbol" in err_blob
        assert "angsana" in err_blob or "header" in err_blob

    def test_validate_pdf_catches_blank_sparse_orphan_overflow_segoe_and_toc_mismatch(self, tmp_path: Path) -> None:
        """Programmatic Zero-Vision PDF gate must catch blank, sparse, orphan trailing, overflow, SegoeUISymbol & TOC mismatches."""
        assert REAL_DOCX.exists()
        synth_pdf = make_minimal_pdf(
            tmp_path / "defective_layout.pdf",
            [
                # p.1 Cover (normal)
                {"lines": ["Project Report Title", "Vocational College", "Academic Year 2026"]},
                # p.2 Inside Cover (normal)
                {"lines": ["Inside Cover Title", "By Student Name", "Advisor Name"]},
                # p.3 100% BLANK page -> blank_page
                {"lines": []},
                # p.4 Sparse middle page + right-margin overflow (<36 pt remaining on 595 pt A4)
                {"lines": [(520, 700, "RightMarginOverflowTextPast559Pt")]},
                # p.5 Final 1-line orphan page with SegoeUISymbol font leak -> orphan_last_page + SegoeUISymbol
                {"lines": [(108, 700, "Single orphan final line")], "font_name": "SegoeUISymbol"},
            ],
        )

        # Pair synthetic 5-page PDF with REAL_DOCX (whose cached TOC points to 55 pages -> triggers cached TOC mismatch)
        val = run_py(VAL_SCRIPT, ["--input", str(REAL_DOCX), "--pdf", str(synth_pdf), "--compact"])
        assert val.returncode != 0, f"Expected fail on defective synthetic PDF, got: {val.stdout}"
        out = val.stdout.strip()
        assert len(out.splitlines()) == 1, "Compact JSON must be single-line minified"
        assert_no_base64_blobs(out)
        vdata = json.loads(out)
        assert vdata.get("passed") is False
        assert vdata.get("checks_summary", {}).get("pdf_verification") == "FAIL"

        err_blob = json.dumps(vdata.get("errors", []) + vdata.get("flagged_pages", []), ensure_ascii=False).lower()
        assert "blank" in err_blob, f"Did not catch blank page: {vdata}"
        assert "orphan" in err_blob, f"Did not catch orphan trailing page: {vdata}"
        assert "right_margin_overflow" in err_blob or "overflow" in err_blob, f"Did not catch right-margin overflow: {vdata}"
        assert "segoeuisymbol" in err_blob, f"Did not catch SegoeUISymbol font leak: {vdata}"
        assert "toc" in err_blob or "mismatch" in err_blob, f"Did not catch TOC mismatch: {vdata}"

        # Also verify sparse_orphan_page is caught on a non-final sparse page via full report
        rep_path = tmp_path / "synth_report.json"
        run_py(VAL_SCRIPT, ["--input", str(REAL_DOCX), "--pdf", str(synth_pdf), "--full", "--report", str(rep_path)])
        full_rep = json.loads(rep_path.read_text(encoding="utf-8"))
        flagged_issues = {fp.get("issue") for fp in full_rep.get("flagged_pages", [])}
        assert "blank_page" in flagged_issues
        assert "orphan_last_page" in flagged_issues
        assert "sparse_orphan_page" in flagged_issues
        assert "right_margin_overflow" in flagged_issues

    def test_validate_catches_non_a4_pdf_portrait_only_and_outer_margin_ink(self, tmp_path: Path) -> None:
        """Validator & inspector must reject non-A4 PDF pages, disallow landscape under --portrait-only, and catch outer-margin ink."""
        clean_docx = tmp_path / "clean_min.docx"
        assert run_py(GEN_SCRIPT, ["--input", str(MINIMAL_YAML), "--output", str(clean_docx)]).returncode == 0

        bad_pdf = make_minimal_pdf(
            tmp_path / "non_a4_and_ink.pdf",
            [
                # p.1 US Letter (612 x 792 pt) -> non_a4_page_size
                {"media_box": (612, 792), "lines": ["US Letter Cover Page", "Vocational College", "Year 2026"]},
                # p.2 A4 Landscape (842 x 595 pt) -> allowed normally, rejected by --portrait-only
                {"media_box": (842, 595), "lines": ["Landscape A4 Diagram Page", "Content line two", "Content line three", "Content line four"]},
                # p.3 A4 Portrait with dark table/box drawn into outer right margin (x=560..585 on 595 pt page)
                {
                    "media_box": (595, 842),
                    "rects": [(560, 400, 25, 40)],
                    "lines": ["Normal Portrait Body Line 1", "Normal Portrait Body Line 2", "Normal Portrait Body Line 3", "Normal Portrait Body Line 4"],
                },
            ],
        )

        rep_path = tmp_path / "non_a4_rep.json"
        val = run_py(VAL_SCRIPT, ["--input", str(clean_docx), "--pdf", str(bad_pdf), "--full", "--report", str(rep_path)])
        assert val.returncode != 0
        full = json.loads(rep_path.read_text(encoding="utf-8"))
        issues = {fp.get("issue") for fp in full.get("flagged_pages", [])}
        assert "non_a4_page_size" in issues, f"Did not catch US Letter page: {issues}"
        assert "landscape_page_disallowed" in issues, f"Did not reject landscape by default: {issues}"
        assert "outer_margin_ink_overflow" in issues, f"Did not catch outer-margin ink box: {issues}"
        pdf_chk = full["checks"]["pdf_verification"]
        assert len(pdf_chk["non_a4_pages"]) == 1 and pdf_chk["non_a4_pages"][0]["pdf_page"] == 1
        assert pdf_chk["landscape_pages"] == [2]

        # Opt-in --allow-landscape permits page 2 while still rejecting US Letter p.1 and ink overflow p.3
        rep_al = tmp_path / "allow_land_rep.json"
        val_al = run_py(VAL_SCRIPT, ["--input", str(clean_docx), "--pdf", str(bad_pdf), "--allow-landscape", "--full", "--report", str(rep_al)])
        assert val_al.returncode != 0
        issues_al = {fp.get("issue") for fp in json.loads(rep_al.read_text(encoding="utf-8")).get("flagged_pages", [])}
        assert "landscape_page_disallowed" not in issues_al
        assert "non_a4_page_size" in issues_al and "outer_margin_ink_overflow" in issues_al

        # inspect_source_data.py --info and --layout must also surface non_a4_pages and landscape_pages
        p_info = run_py(INSP_SCRIPT, [str(bad_pdf), "--info"])
        assert p_info.returncode == 0
        d_info = load_json_output(p_info)
        assert len(d_info["non_a4_pages"]) == 1 and d_info["non_a4_pages"][0]["page"] == 1
        assert d_info["landscape_pages"] == [2]

        p_lay = run_py(INSP_SCRIPT, [str(bad_pdf), "--layout", "--pages", "1-3"])
        assert p_lay.returncode == 0
        d_lay = load_json_output(p_lay)
        assert any("non_a4_page" in d for d in d_lay["pages"][0].get("diagnostics", []))

    def test_validate_catches_orphan_table_header_p21_regression_ooxml_and_pdf(self, tmp_path: Path) -> None:
        """Direct regression test for PDF p.21/22 defect: missing tblHeader <w:keepNext/> in OOXML AND stranded header row in PDF."""
        clean_docx = tmp_path / "clean_tbl.docx"
        assert run_py(GEN_SCRIPT, ["--input", str(MINIMAL_YAML), "--output", str(clean_docx)]).returncode == 0

        # 1. OOXML regression: strip <w:keepNext/> from first data table's tblHeader row
        tampered = tmp_path / "no_keepnext_hdr.docx"
        with zipfile.ZipFile(clean_docx, "r") as zin, zipfile.ZipFile(tampered, "w", zipfile.ZIP_DEFLATED) as zout:
            stripped_any = False
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "word/document.xml":
                    root = etree.fromstring(data)
                    for hr in root.xpath(".//w:tr[w:trPr/w:tblHeader]", namespaces=NS):
                        for kn in hr.xpath(".//w:pPr/w:keepNext", namespaces=NS):
                            kn.getparent().remove(kn)
                            stripped_any = True
                    data = etree.tostring(root, xml_declaration=True, encoding="UTF-8")
                zout.writestr(item, data)
        assert stripped_any, "Expected <w:keepNext/> on tblHeader rows in generated DOCX"

        val_ooxml = run_py(VAL_SCRIPT, ["--input", str(tampered), "--compact"])
        assert val_ooxml.returncode != 0, f"Validator failed to catch missing tblHeader keepNext: {val_ooxml.stdout}"
        d_ox = load_json_output(val_ooxml)
        assert d_ox.get("checks_summary", {}).get("tables") == "FAIL"
        assert "keepnext" in json.dumps(d_ox.get("errors", []), ensure_ascii=False).lower()

        # 2. PDF regression: replicate exact p.21/p.22 orphan table header (header stranded at bottom of p.3, repeated unlabelled at top of p.4)
        p21_pdf = make_minimal_pdf(
            tmp_path / "orphan_tbl_hdr_p21.pdf",
            [
                {"lines": ["Cover Page", "College", "2026"]},
                {"lines": ["Inside Cover", "Student", "Advisor"]},
                {
                    # p.3: body + Table 2 caption + ONLY header row with horizontal border rules at bottom (y=260..220), 0 data rows
                    "rects": [(108, 275, 415, 2), (108, 225, 415, 2)],
                    "lines": [
                        (108, 700, "2.4 Research Conceptual Framework"),
                        (108, 675, "Intro paragraph describing Input Process Output model."),
                        (108, 285, "Table 2 Conceptual Framework (Input-Process-Output)"),
                        (115, 245, "Input Factors   |   Process Steps   |   Output Outcome"),
                    ],
                },
                {
                    # p.4: repeated exact same header row at top (y=720..680) WITHOUT '(ต่อ)' + single data row
                    "rects": [(108, 735, 415, 2), (108, 685, 415, 2), (108, 560, 415, 2)],
                    "lines": [
                        (115, 705, "Input Factors   |   Process Steps   |   Output Outcome"),
                        (115, 650, "Row 1 actual data content spanning multiple lines"),
                        (115, 625, "Row 1 continued detail in column one and two"),
                        (115, 600, "Row 1 summary result metric"),
                    ],
                },
            ],
        )
        rep_p21 = tmp_path / "p21_rep.json"
        val_p21 = run_py(VAL_SCRIPT, ["--input", str(clean_docx), "--pdf", str(p21_pdf), "--full", "--report", str(rep_p21)])
        assert val_p21.returncode != 0
        full_p21 = json.loads(rep_p21.read_text(encoding="utf-8"))
        issues_p21 = {fp.get("issue") for fp in full_p21.get("flagged_pages", [])}
        assert "orphan_table_header" in issues_p21, f"Did not catch p.21 orphan table header: {full_p21.get('flagged_pages')}"
        assert "unlabelled_table_repeat" in issues_p21, f"Did not catch p.22 unlabelled repeat: {full_p21.get('flagged_pages')}"

    def test_validate_catches_pgsz_code_tblgrid_overflow_and_raw_markdown(self, tmp_path: Path) -> None:
        """OOXML gate must catch missing A4 w:code='9', inflated w:gridCol sum, and raw Markdown / {{ref:...}} leaks."""
        clean_docx = tmp_path / "clean_ooxml.docx"
        assert run_py(GEN_SCRIPT, ["--input", str(MINIMAL_YAML), "--output", str(clean_docx)]).returncode == 0

        tampered = tmp_path / "tampered_ooxml_bounds.docx"
        with zipfile.ZipFile(clean_docx, "r") as zin, zipfile.ZipFile(tampered, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "word/document.xml":
                    root = etree.fromstring(data)
                    pg = root.find(".//w:pgSz", NS)
                    assert pg is not None
                    del pg.attrib[f"{{{W_NS}}}code"]
                    gc = root.find(".//w:tbl/w:tblGrid/w:gridCol", NS)
                    assert gc is not None
                    gc.set(f"{{{W_NS}}}w", "9500")
                    first_t = root.find(".//w:body/w:p//w:t", NS)
                    assert first_t is not None
                    first_t.text = (first_t.text or "") + " **raw markdown** {{ref:broken_id}}"
                    data = etree.tostring(root, xml_declaration=True, encoding="UTF-8")
                zout.writestr(item, data)

        val = run_py(VAL_SCRIPT, ["--input", str(tampered), "--compact"])
        assert val.returncode != 0
        d = load_json_output(val)
        assert d["checks_summary"]["page_layout"] == "FAIL"
        assert d["checks_summary"]["tables"] == "FAIL"
        assert d["checks_summary"]["academic_hygiene"] == "FAIL"
        err_blob = json.dumps(d.get("errors", []), ensure_ascii=False).lower()
        assert "code" in err_blob
        assert "gridcol" in err_blob
        assert "markdown" in err_blob or "unresolved" in err_blob

    def test_validate_catches_orphan_leading_colon_and_table_mid_word_chop(self, tmp_path: Path) -> None:
        """PDF gate must catch orphan leading ':' at line start and mid-word chopped '[...]' tokens."""
        clean_docx = tmp_path / "clean_colon.docx"
        assert run_py(GEN_SCRIPT, ["--input", str(MINIMAL_YAML), "--output", str(clean_docx)]).returncode == 0

        colon_pdf = make_minimal_pdf(
            tmp_path / "orphan_colon.pdf",
            [
                {"lines": ["Cover Title", "College", "2026"]},
                {"lines": ["Inside Cover", "Student", "Advisor"]},
                {
                    "lines": [
                        (108, 725, "2.1 Literature review citation ending line"),
                        (108, 700, ": 120-124) continued after orphan leading colon"),
                        (108, 675, "Normal line three on page three"),
                        (108, 650, "Normal line four on page three"),
                    ]
                },
            ],
        )
        rep = tmp_path / "colon_rep.json"
        val = run_py(VAL_SCRIPT, ["--input", str(clean_docx), "--pdf", str(colon_pdf), "--full", "--report", str(rep)])
        assert val.returncode != 0
        full = json.loads(rep.read_text(encoding="utf-8"))
        issues = {fp.get("issue") for fp in full.get("flagged_pages", [])}
        assert "orphan_leading_colon" in issues, f"Did not catch orphan leading colon: {full.get('flagged_pages')}"


class TestExportScript:
    def test_export_cli_flags_and_hardening(self) -> None:
        proc = run_py(EXP_SCRIPT, ["--help"])
        assert proc.returncode == 0
        help_txt = proc.stdout
        for flag in ("--export-only", "--update-docx", "--backend", "--ignore-stale-lock", "--summary-compact", "--render-pngs", "--render-only", "--changed-only"):
            assert flag in help_txt, f"Missing CLI flag {flag} in export_and_render_pdf.py"
        assert "zero-vision" in help_txt.lower()

        src = EXP_SCRIPT.read_text(encoding="utf-8")
        assert "AutomationSecurity = 3" in src, "Missing word.AutomationSecurity = 3 hardening"
        assert "do_render_pngs = bool(args.render_pngs or args.render_only) and not args.export_only" in src
        assert '"--summary-compact"' in src and "default=True" in src
        # Verify _post_com_ooxml_hygiene runs before ExportAsFixedFormat
        hyg_pos = src.find("_post_com_ooxml_hygiene(docx_path")
        exp_pos = src.find("doc.ExportAsFixedFormat(")
        assert 0 < hyg_pos < exp_pos, "_post_com_ooxml_hygiene must run BEFORE final PDF ExportAsFixedFormat"

    def test_export_lockfile_detection_fails_fast(self, tmp_path: Path) -> None:
        dummy_docx = tmp_path / "Report_Test.docx"
        dummy_docx.write_bytes(b"PK\x03\x04dummy")
        out_pdf = tmp_path / "Report_Test.pdf"

        # Case 1: exact ~$<name> lockfile
        lock1 = tmp_path / "~$Report_Test.docx"
        lock1.write_bytes(b"lock")
        proc1 = run_py(EXP_SCRIPT, ["--docx", str(dummy_docx), "--pdf", str(out_pdf)])
        assert proc1.returncode != 0, "Expected fail-fast on exact ~$ lockfile"
        assert "lock" in (proc1.stdout + proc1.stderr).lower()
        lock1.unlink()

        # Case 2: Word 2-char truncated ~$<name[2:]> lockfile
        lock2 = tmp_path / "~$port_Test.docx"
        lock2.write_bytes(b"lock")
        proc2 = run_py(EXP_SCRIPT, ["--docx", str(dummy_docx), "--pdf", str(out_pdf)])
        assert proc2.returncode != 0, "Expected fail-fast on Word truncated ~$ lockfile"
        assert "lock" in (proc2.stdout + proc2.stderr).lower()
        lock2.unlink()

    def test_export_default_mode_creates_zero_pngs_with_summary_compact(self, tmp_path: Path) -> None:
        """Verify default mode is export-only (0 PNGs created) and incompatible flags fail fast."""
        out_dir = tmp_path / "should_stay_empty"
        out_dir.mkdir()
        # Combining --export-only with --render-pngs must fail fast with code 2
        proc_conflict = run_py(
            EXP_SCRIPT,
            ["--docx", str(tmp_path / "x.docx"), "--pdf", str(tmp_path / "x.pdf"), "--export-only", "--render-pngs", "--out-dir", str(out_dir)],
        )
        assert proc_conflict.returncode == 2
        assert list(out_dir.glob("*.png")) == []

        # Passing --out-dir without --render-pngs on missing docx produces 0 PNGs
        proc = run_py(
            EXP_SCRIPT,
            ["--docx", str(tmp_path / "missing.docx"), "--pdf", str(tmp_path / "x.pdf"), "--out-dir", str(out_dir), "--summary-compact"],
        )
        assert proc.returncode != 0
        assert list(out_dir.glob("*.png")) == []

    def test_export_render_only_changed_only_human_preview_guardrails(self, tmp_path: Path) -> None:
        """Opt-in human preview (--render-only --changed-only) must emit guardrails, compact summary, and skip unchanged pages."""
        assert REAL_PDF.exists()
        out_dir = tmp_path / "human_preview"
        summary_path = tmp_path / "render_summary.json"
        common_args = [
            "--pdf", str(REAL_PDF),
            "--render-only",
            "--pages", "1-2",
            "--out-dir", str(out_dir),
            "--scale", "1.0",
            "--changed-only",
            "--summary-json", str(summary_path),
        ]

        # Pass 1: renders 2 PNGs with human-preview guardrail metadata & stderr warning
        p1 = run_py(EXP_SCRIPT, common_args)
        assert p1.returncode == 0, f"stdout={p1.stdout}\nstderr={p1.stderr}"
        assert "[HUMAN PREVIEW ONLY]" in p1.stderr
        assert len(p1.stdout.strip().splitlines()) == 1
        assert len(p1.stdout.strip().encode("utf-8")) < 800
        d1 = load_json_output(p1)
        assert d1.get("human_preview_only") is True
        assert d1.get("agent_policy") == "DO_NOT_INSPECT_PNGS_WITH_VISION"
        assert d1.get("pngs_rendered") == 2
        assert d1.get("pngs_skipped_unchanged") == 0
        assert summary_path.exists() and len(summary_path.read_text(encoding="utf-8").strip().splitlines()) == 1
        assert len(summary_path.read_bytes()) < 800

        # Pass 2: unchanged pages are skipped via SHA-256 hash cache
        p2 = run_py(EXP_SCRIPT, common_args)
        assert p2.returncode == 0, f"stdout={p2.stdout}\nstderr={p2.stderr}"
        d2 = load_json_output(p2)
        assert d2.get("pngs_rendered") == 0
        assert d2.get("pngs_skipped_unchanged") == 2


class TestInspectSourceData:
    def test_pdf_info_search_pages_layout_on_real_pdf(self) -> None:
        assert REAL_PDF.exists(), f"Missing real PDF: {REAL_PDF}"

        # --help guardrail
        p_help = run_py(INSP_SCRIPT, ["--help"])
        assert p_help.returncode == 0
        assert "zero-vision" in p_help.stdout.lower()

        # --info (compact single-line, bounded size, zero base64)
        p_info = run_py(INSP_SCRIPT, [str(REAL_PDF), "--info"])
        assert p_info.returncode == 0, p_info.stderr
        assert len(p_info.stdout.strip().splitlines()) == 1
        assert len(p_info.stdout.strip().encode("utf-8")) < 3500
        assert_no_base64_blobs(p_info.stdout)
        d_info = load_json_output(p_info)
        assert d_info["mode"] == "pdf_info"
        assert d_info["pages"] >= 50
        assert "toc_headings" in d_info and len(d_info["toc_headings"]) >= 5
        assert "page_chars" not in d_info  # omitted in compact mode

        # --search "บรรณานุกรม"
        p_search = run_py(INSP_SCRIPT, [str(REAL_PDF), "--search", "บรรณานุกรม"])
        assert p_search.returncode == 0, p_search.stderr
        assert len(p_search.stdout.strip().splitlines()) == 1
        assert len(p_search.stdout.strip().encode("utf-8")) < 2000
        assert_no_base64_blobs(p_search.stdout)
        d_search = load_json_output(p_search)
        assert d_search["mode"] == "pdf_search"
        assert d_search["total_hits"] >= 1
        assert len(d_search["matching_pages"]) >= 1

        # --pages 1 --max-chars 800
        p_pages = run_py(INSP_SCRIPT, [str(REAL_PDF), "--pages", "1", "--max-chars", "800"])
        assert p_pages.returncode == 0, p_pages.stderr
        assert len(p_pages.stdout.strip().splitlines()) == 1
        assert_no_base64_blobs(p_pages.stdout)
        d_pages = load_json_output(p_pages)
        assert d_pages["mode"] == "pdf_text"
        assert d_pages["chars_returned"] <= 800
        assert len(d_pages["pages"]) == 1

        # --layout --pages 1-12 (must stay ultra-compact < 6500 B)
        p_layout = run_py(INSP_SCRIPT, [str(REAL_PDF), "--layout", "--pages", "1-12"])
        assert p_layout.returncode == 0, p_layout.stderr
        assert len(p_layout.stdout.strip().splitlines()) == 1
        assert len(p_layout.stdout.strip().encode("utf-8")) < 6500
        assert_no_base64_blobs(p_layout.stdout)
        d_layout = load_json_output(p_layout)
        assert d_layout["mode"] == "pdf_layout"
        assert len(d_layout["pages"]) == 12
        pg1 = d_layout["pages"][0]
        assert "ink_ratio_pct" in pg1 or "body_ink_pct" in pg1 or any("ink" in k for k in pg1)

    def test_image_dir_metadata_on_real_figures(self) -> None:
        assert REAL_FIGURES_DIR.is_dir()
        p_img = run_py(INSP_SCRIPT, [str(REAL_FIGURES_DIR)])
        assert p_img.returncode == 0, p_img.stderr
        assert len(p_img.stdout.strip().splitlines()) == 1
        assert len(p_img.stdout.strip().encode("utf-8")) < 4500
        assert_no_base64_blobs(p_img.stdout)
        d_img = load_json_output(p_img)
        assert "image" in d_img["mode"]
        images = d_img.get("images", [])
        assert len(images) >= 6, f"Expected real figures in {REAL_FIGURES_DIR}, got {len(images)}"
        for item in images:
            assert item.get("corrupt") is not True
            assert item.get("width_px", item.get("w", 0)) > 0
            assert item.get("height_px", item.get("h", 0)) > 0
            assert "recommended_word_width_in" in item

    def test_inspect_blank_and_solid_images_detected_and_zero_base64(self, tmp_path: Path) -> None:
        img_dir = tmp_path / "img_check"
        img_dir.mkdir()
        # 1. All-white blank PNG
        Image.new("RGB", (400, 300), (255, 255, 255)).save(img_dir / "blank_white.png", format="PNG", dpi=(150, 150))
        # 2. All-black solid PNG (caught by stddev heuristic even though ink ratio is 100%)
        Image.new("RGB", (400, 300), (0, 0, 0)).save(img_dir / "solid_black.png", format="PNG", dpi=(150, 150))
        # 3. Normal patterned PNG
        make_test_png(img_dir / "normal_chart.png", size=(400, 300))

        proc = run_py(INSP_SCRIPT, [str(img_dir)])
        assert proc.returncode == 0, proc.stderr
        assert len(proc.stdout.strip().splitlines()) == 1
        assert_no_base64_blobs(proc.stdout)
        data = load_json_output(proc)
        assert data.get("count") == 3
        assert data.get("corrupt_count") == 0
        assert data.get("blank_or_near_blank_count") == 2, f"Expected 2 blank/solid images detected, got: {data}"

    def test_docx_inspection_on_real_report(self) -> None:
        assert REAL_DOCX.exists()
        p_docx = run_py(INSP_SCRIPT, [str(REAL_DOCX)])
        assert p_docx.returncode == 0, p_docx.stderr
        assert len(p_docx.stdout.strip().splitlines()) == 1
        assert len(p_docx.stdout.strip().encode("utf-8")) < 6500
        assert_no_base64_blobs(p_docx.stdout)
        d_docx = load_json_output(p_docx)
        assert d_docx["mode"] in ("docx", "docx_outline")
        assert d_docx.get("tables", {}).get("count", 0) >= 5 or d_docx.get("table_count", 0) >= 5
        # [ออนไลน์] must not be reported as placeholder
        ph_items = d_docx.get("placeholders", {}).get("unique_items", [])
        assert "[ออนไลน์]" not in ph_items and "[Online]" not in ph_items

    def test_inspect_ovec_pdf_thai_pua_normalization(self) -> None:
        """inspect_source_data.py must normalize legacy Thai PUA glyphs (U+F700..U+F71A) when searching OVEC PDF."""
        ovec_pdf = SPVC_DOC_DIR / "4. คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ.pdf"
        assert ovec_pdf.exists(), f"Missing OVEC manual PDF: {ovec_pdf}"
        for kw, min_hits in (("ตัวอย่าง", 15), ("สำคัญ", 8)):
            proc = run_py(INSP_SCRIPT, [str(ovec_pdf), "--search", kw])
            assert proc.returncode == 0, proc.stderr
            assert len(proc.stdout.strip().splitlines()) == 1
            assert not re.search(r"[\uf700-\uf71a]", proc.stdout), f"Legacy PUA glyph leaked in output for {kw!r}"
            data = load_json_output(proc)
            assert data.get("total_hits", 0) >= min_hits, f"Expected >={min_hits} hits for {kw!r}, got {data}"


# =============================================================================
# 3. DOCS & ANTI-REGRESSION POLICY GUARDRAILS (skill-docs)
# =============================================================================

class TestDocsAndPolicyGuardrails:
    def test_ovec_preextracted_markdown_zero_pua_and_searchable(self) -> None:
        ovec_md = SPVC_DOC_DIR / "คู่มือการสร้างและฟอรแมท.md"
        assert ovec_md.exists(), f"Missing pre-extracted OVEC manual Markdown: {ovec_md}"
        txt = ovec_md.read_text(encoding="utf-8")
        assert not re.search(r"[\uf700-\uf71a]", txt), "Legacy Thai PUA glyphs found in คู่มือการสร้างและฟอรแมท.md"
        assert "\u0e4d\u0e32" not in txt, "Decomposed สระอำ found in คู่มือการสร้างและฟอรแมท.md"
        for kw in ("เป็น", "สำคัญ", "ตัวอย่าง", "ผู้จัดทำ", "อ้างอิง"):
            assert kw in txt, f"Standard Thai keyword {kw!r} missing from คู่มือการสร้างและฟอรแมท.md"
    def test_docs_explicitly_forbid_image_and_pdf_direct_reads(self) -> None:
        skill_txt = SKILL_MD.read_text(encoding="utf-8")
        fmt_txt = FORMATTING_MD.read_text(encoding="utf-8")
        struct_txt = STRUCTURE_MD.read_text(encoding="utf-8")
        schema_txt = SCHEMA_YAML.read_text(encoding="utf-8")
        minimal_txt = MINIMAL_YAML.read_text(encoding="utf-8")
        readme_txt = USER_INPUTS_README.read_text(encoding="utf-8")

        # (a) Explicit Zero-Vision prohibition across SKILL.md, both references/*.md, schema, and minimal config
        for doc_name, txt in (
            ("SKILL.md", skill_txt),
            ("spvc_formatting_rules.md", fmt_txt),
            ("spvc_structure_and_rubric.md", struct_txt),
            ("document_schema.yaml", schema_txt),
            ("minimal_project_config.yaml", minimal_txt),
        ):
            assert re.search(r"NEVER|ห้าม|forbidden|forbid", txt, re.I), f"{doc_name} must state explicit prohibition"
            assert re.search(r"read_file|Vision", txt, re.I), f"{doc_name} must reference read_file/Vision ban"
            assert re.search(r"\.?pdf|PDF", txt), f"{doc_name} must forbid reading PDFs directly"
            assert re.search(r"\.?png|\.?jpg|image", txt, re.I), f"{doc_name} must forbid reading images directly"

        # README must explicitly document Zero-Vision workflow & programmatic gates
        assert "Zero-Vision" in readme_txt
        assert "--export-only" in readme_txt
        assert "validate_spvc_docx.py" in readme_txt
        assert "inspect_source_data.py" in readme_txt

        # (b) NO stale instructions telling agents to visually inspect PNGs/contact sheets/PDFs across ALL 6 files
        all_docs = {
            "SKILL.md": skill_txt,
            "spvc_formatting_rules.md": fmt_txt,
            "spvc_structure_and_rubric.md": struct_txt,
            "document_schema.yaml": schema_txt,
            "minimal_project_config.yaml": minimal_txt,
            "README_วิธีกรอกข้อมูล.txt": readme_txt,
        }
        stale_patterns = [
            r"view\s+page_\d+\.png",
            r"open\s+.*page_001\.png",
            r"contact[- ]sheet.*vision",
            r"read_file.*page_\d+\.png",
            r"inspect\s+PNGs?\s+visually",
            r"Visual\s+QA.*PNG",
        ]
        for doc_name, txt in all_docs.items():
            for pat in stale_patterns:
                assert not re.search(pat, txt, re.I), f"Stale Vision-QA instruction matched {pat!r} in {doc_name}"

        # Regression guard: document_schema.yaml Gate B must NOT tell agents to run --render-only
        for line in schema_txt.splitlines():
            if "Gate B" in line:
                assert "--render-only" not in line and "--render-pngs" not in line, (
                    f"Vision loophole in document_schema.yaml Gate B: {line!r}"
                )
                assert "inspect_source_data.py" in line

        # (c) Compact & export-only defaults documented in SKILL.md & formatting rules
        for req_tok in ("inspect_source_data.py", "validate_spvc_docx.py", "export_and_render_pdf.py", "--export-only", "--pdf", "--compact", "--summary-compact"):
            assert req_tok in skill_txt, f"SKILL.md missing required token-efficient default/flag {req_tok!r}"

    def test_gitignore_and_skills_json_hygiene(self) -> None:
        repo_root = SPVC_DOC_DIR.parent
        gitignore = repo_root / ".gitignore"
        assert gitignore.exists()
        gi_txt = gitignore.read_text(encoding="utf-8")
        assert "SPVC_Document/output/verification/pages/" in gi_txt
        assert "~$*.docx" in gi_txt

        skills_json = repo_root / ".agents" / "skills.json"
        assert skills_json.exists()
        sdata = json.loads(skills_json.read_text(encoding="utf-8"))
        entries = sdata.get("entries", [])
        assert any(
            e.get("path") == "SPVC_Document" and "spvc-project-doc" in e.get("include_only", [])
            for e in entries
        ), f".agents/skills.json missing spvc-project-doc entry: {sdata}"

    def test_no_bibliography_alignment_contradiction(self) -> None:
        fmt_txt = FORMATTING_MD.read_text(encoding="utf-8")
        # Check every clause mentioning bibliography/บรรณานุกรม specifies LEFT, never thaiDistribute/JUSTIFY
        for line in fmt_txt.splitlines():
            for clause in line.split(";"):
                low = clause.lower()
                if "บรรณานุกรม" in clause or "bibliography" in low:
                    if any(neg in low for neg in ("never", "not ", "ห้าม", "ไม่ใช่", "avoid", "no justify", "prevents")):
                        continue
                    assert "thaidistribute" not in low, f"Contradictory bibliography alignment in formatting rules: {clause!r}"
                    assert "justify" not in low or "left" in low, f"Contradictory bibliography alignment: {clause!r}"

    def test_all_documented_cli_flags_in_skill_md_exist_in_help(self) -> None:
        """Extract script invocations from SKILL.md, references/*.md, and document_schema.yaml; verify every --flag exists in --help."""
        apply_script = SPVC_DOC_DIR / "user_inputs" / "apply_user_inputs.py"
        scripts_map = {
            "generate_spvc_docx.py": GEN_SCRIPT,
            "lint_spvc_input.py": LINT_SCRIPT,
            "export_and_render_pdf.py": EXP_SCRIPT,
            "validate_spvc_docx.py": VAL_SCRIPT,
            "inspect_source_data.py": INSP_SCRIPT,
            "apply_user_inputs.py": apply_script,
        }
        help_cache: dict[str, str] = {}
        for name, path in scripts_map.items():
            proc = run_py(path, ["--help"])
            assert proc.returncode == 0, f"{name} --help failed"
            help_cache[name] = proc.stdout

        checked_count = 0
        for doc_path in (SKILL_MD, FORMATTING_MD, STRUCTURE_MD, SCHEMA_YAML):
            doc_txt = doc_path.read_text(encoding="utf-8")
            for line in doc_txt.splitlines():
                for name, help_out in help_cache.items():
                    if name in line:
                        # Stop scanning flags if another script is mentioned later on the same prose line
                        after = line.split(name, 1)[1]
                        for other in help_cache:
                            if other != name and other in after:
                                after = after.split(other, 1)[0]
                        flags = re.findall(r"--[a-z][a-z0-9-]*", after)
                        for fl in flags:
                            assert fl in help_out, (
                                f"{doc_path.name} documents unknown flag {fl!r} for {name} (line: {line.strip()!r})"
                            )
                            checked_count += 1
        assert checked_count >= 25, f"Expected to verify >=25 documented CLI flags across skill docs, checked {checked_count}"

    def test_user_inputs_readme_uses_named_flags_and_no_stale_lockfile(self) -> None:
        readme_txt = USER_INPUTS_README.read_text(encoding="utf-8")
        assert "generate_spvc_docx.py" in readme_txt
        gen_lines = [l for l in readme_txt.splitlines() if "generate_spvc_docx.py" in l]
        assert gen_lines
        for l in gen_lines:
            assert "--input" in l and "--output" in l, f"README still uses positional args: {l!r}"

        assert not STALE_LOCKFILE.exists(), f"Stale Word lockfile still exists: {STALE_LOCKFILE}"
        remaining_locks = list((SPVC_DOC_DIR / "output").glob("~$*.docx"))
        assert remaining_locks == [], f"Stale Word lockfiles found: {remaining_locks}"

    def test_cli_flags_in_readme_and_clarification_doc_exist_in_help(self) -> None:
        """Verify every documented --flag in user_inputs README and สิ่งที่ยังไม่ชัดเจนฯ.md exists in script --help."""
        clar_doc = SPVC_DOC_DIR / "สิ่งที่ยังไม่ชัดเจนและข้อมูลที่ต้องการ.md"
        assert clar_doc.exists()
        apply_script = SPVC_DOC_DIR / "user_inputs" / "apply_user_inputs.py"
        scripts_map = {
            "generate_spvc_docx.py": GEN_SCRIPT,
            "lint_spvc_input.py": LINT_SCRIPT,
            "export_and_render_pdf.py": EXP_SCRIPT,
            "validate_spvc_docx.py": VAL_SCRIPT,
            "apply_user_inputs.py": apply_script,
        }
        help_cache = {name: run_py(path, ["--help"]).stdout for name, path in scripts_map.items()}
        for doc_path in (USER_INPUTS_README, clar_doc):
            txt = doc_path.read_text(encoding="utf-8")
            # Collapse PowerShell backtick line continuations
            joined = re.sub(r"`\r?\n\s*", " ", txt)
            for line in joined.splitlines():
                if line.strip().startswith("#") or line.strip().startswith("(หมายเหตุ"):
                    continue
                for name, help_out in help_cache.items():
                    if name in line:
                        after = line.split(name, 1)[1]
                        flags = re.findall(r"--[a-z][a-z0-9-]*", after)
                        for fl in flags:
                            assert fl in help_out, f"{doc_path.name} documents unknown flag {fl!r} for {name}"
                        if name == "export_and_render_pdf.py":
                            assert not ("--export-only" in flags and "--render-pngs" in flags), (
                                f"{doc_path.name} combines mutually exclusive --export-only and --render-pngs"
                            )


class TestUserInputsKit:
    def test_apply_user_inputs_dry_run_is_non_mutating(self) -> None:
        apply_script = SPVC_DOC_DIR / "user_inputs" / "apply_user_inputs.py"
        real_yaml = SPVC_DOC_DIR / "output" / "college_finance_project.yaml"
        assert apply_script.exists() and real_yaml.exists()
        before = real_yaml.read_bytes()
        proc = run_py(apply_script, ["--dry-run"])
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
        assert "[DRY-RUN]" in proc.stdout
        assert real_yaml.read_bytes() == before, "--dry-run must NOT mutate college_finance_project.yaml"

    def test_apply_user_inputs_full_fill_reaches_zero_placeholders_and_lints_cleanly(self, tmp_path: Path) -> None:
        import shutil

        src_inputs = SPVC_DOC_DIR / "user_inputs"
        real_yaml = SPVC_DOC_DIR / "output" / "college_finance_project.yaml"
        inp = tmp_path / "user_inputs"
        shutil.copytree(src_inputs, inp)
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        target_yaml = out_dir / "college_finance_project.yaml"
        shutil.copy2(real_yaml, target_yaml)
        shutil.copytree(SPVC_DOC_DIR / "output" / "figures", out_dir / "figures")

        make_test_png(inp / "images" / "01_college_logo" / "spvc_logo.png", size=(600, 600))
        make_test_png(inp / "images" / "02_author_photos" / "author1.png", size=(450, 600))
        make_test_png(inp / "images" / "02_author_photos" / "author2.png", size=(450, 600))

        kv01 = {
            "NUM_AUTHORS": "2",
            "LEVEL_TH": "ประกาศนียบัตรวิชาชีพชั้นสูง (ปวส.)",
            "DEPARTMENT_TH": "สาขาวิชาเทคโนโลยีธุรกิจดิจิทัล",
            "MAJOR_WORK_TH": "สาขางานระบบสำนักงานดิจิทัล",
            "COURSE_CODE_TH": "30204-8501 โครงงาน",
            "SEMESTER_TH": "ภาคเรียนที่ 2",
            "ACADEMIC_YEAR_TH": "ปีการศึกษา 2569",
            "ACADEMIC_YEAR_EN": "Academic Year 2026",
            "AUTHOR1_NAME_TH": "นายธนภัทร ศรีสุพรรณ",
            "AUTHOR1_NAME_EN": "Mr. Thanapat Srisuphan",
            "AUTHOR1_STUDENT_ID": "67302040001",
            "AUTHOR1_CLASS_LEVEL": "ปวส.2/1 สาขาวิชาเทคโนโลยีธุรกิจดิจิทัล",
            "AUTHOR1_BIRTH_DATE": "15 มกราคม 2549",
            "AUTHOR1_ADDRESS": "99/1 หมู่ 2 อ.เมือง จ.สุพรรณบุรี 72000",
            "AUTHOR1_PREV_EDUCATION": "ระดับ ปวช. สาขาวิชาเทคโนโลยีธุรกิจดิจิทัล วอศ.สุพรรณบุรี (2567)",
            "AUTHOR1_CONTACT": "thanapat@spvc.ac.th / 081-234-5678",
            "AUTHOR2_NAME_TH": "นางสาวณัฐธิดา สุขใจ",
            "AUTHOR2_NAME_EN": "Miss Natthida Sukjai",
            "AUTHOR2_STUDENT_ID": "67302040002",
            "AUTHOR2_CLASS_LEVEL": "ปวส.2/1 สาขาวิชาเทคโนโลยีธุรกิจดิจิทัล",
            "AUTHOR2_BIRTH_DATE": "20 กุมภาพันธ์ 2549",
            "AUTHOR2_ADDRESS": "88/2 หมู่ 3 อ.เมือง จ.สุพรรณบุรี 72000",
            "AUTHOR2_PREV_EDUCATION": "ระดับ ปวช. สาขาวิชาเทคโนโลยีธุรกิจดิจิทัล วอศ.สุพรรณบุรี (2567)",
            "AUTHOR2_CONTACT": "natthida@spvc.ac.th / 089-876-5432",
            "ADVISOR1_NAME": "นางสาวสมหญิง รักเรียน",
            "ADVISOR2_NAME": "นายสมชาย เก่งมาก",
            "COMMITTEE_CHAIR_NAME": "นายประเสริฐ ดีเลิศ",
            "COMMITTEE_MEMBER1_NAME": "นางวิไลวรรณ ชำนาญการ",
            "DEPARTMENT_HEAD_NAME": "นางสาวกัลยา หัวหน้าแผนก",
            "DIRECTOR_NAME": "นายสุรศักดิ์ ผู้อำนวยการ",
            "APPROVAL_DATE_TH": "วันที่ 25 กุมภาพันธ์ พ.ศ. 2570",
            "EXTRA_ACKNOWLEDGEMENT": "ขอขอบคุณเจ้าหน้าที่งานการเงินและบัญชีทุกท่าน",
            "PROBLEM_STATS_TEXT": "วิทยาลัยฯ มีนักศึกษา 2,400 คน ออกใบเสร็จเฉลี่ยวันละ 200 ฉบับ ใช้เวลาเขียนฉบับละ 4 นาที",
            "POPULATION_DESC": "จำนวนทั้งหมด 25 คน ในภาคเรียนที่ 2 ปีการศึกษา 2569",
            "SAMPLE_SIZE_N": "15",
            "SAMPLE_BREAKDOWN": "หัวหน้างานการเงิน 1 คน เจ้าหน้าที่การเงิน 4 คน ครูผู้ช่วย 5 คน และผู้เกี่ยวข้อง 5 คน",
            "STUDY_PERIOD_TH": "เดือนตุลาคม 2569 – กุมภาพันธ์ 2570 (18 สัปดาห์ ภาคเรียนที่ 2/2569)",
            "IOC_EXPERT_1": "ครูผู้สอนสาขาวิชาเทคโนโลยีธุรกิจดิจิทัล 1 ท่าน",
            "IOC_EXPERT_2": "หัวหน้างานการเงินและบัญชี 1 ท่าน",
            "IOC_EXPERT_3": "ผู้เชี่ยวชาญด้านเทคโนโลยีสารสนเทศ 1 ท่าน",
            "IOC_RANGE_TH": "0.67–1.00 (ผ่านเกณฑ์ทั้ง 16 ข้อ)",
            "SCHEDULE_1": "สัปดาห์ที่ 1–2 (ต.ค. 69)",
            "SCHEDULE_2": "สัปดาห์ที่ 3–4 (พ.ย. 69)",
            "SCHEDULE_3": "สัปดาห์ที่ 5–7 (พ.ย.–ธ.ค. 69)",
            "SCHEDULE_4": "สัปดาห์ที่ 8–12 (ธ.ค. 69–ม.ค. 70)",
            "SCHEDULE_5": "สัปดาห์ที่ 13–14 (ม.ค. 70)",
            "SCHEDULE_6": "สัปดาห์ที่ 15–16 (ก.พ. 70)",
            "SCHEDULE_7": "สัปดาห์ที่ 17–18 (ก.พ. 70)",
            "BUDGET_PRINT_QTY": "3 เล่ม",
            "BUDGET_PRINT_AMOUNT": "600.00",
            "BUDGET_OFFICE_QTY": "1 ชุด",
            "BUDGET_OFFICE_AMOUNT": "250.00",
            "BUDGET_MISC_QTY": "1 รายการ",
            "BUDGET_MISC_AMOUNT": "150.00",
            "BUDGET_TOTAL_AMOUNT": "1,000.00",
            "CONFIRM_RECEIPT_HEADER": "สำนักงานคณะกรรมการการอาชีวศึกษา",
            "CONFIRM_SPVC_STYLE": "ใช่",
            "CONFIRM_USER_MANUAL": "ใช่",
        }
        (inp / "01_ข้อมูลโครงงานและผู้จัดทำ.txt").write_text("\n".join(f"{k}: {v}" for k, v in kv01.items()), encoding="utf-8")

        kv02 = {"SURVEY_SAMPLE_N": "15", "IOC_TOTAL_ITEMS": "16", "IOC_PASSED_ITEMS": "16", "IOC_MIN_SCORE": "0.67", "IOC_MAX_SCORE": "1.00"}
        for i in range(1, 17):
            kv02[f"Q{i:02d}_COUNTS"] = "11, 4, 0, 0, 0"
        (inp / "02_ผลแบบสอบถามและIOC.txt").write_text("\n".join(f"{k}: {v}" for k, v in kv02.items()), encoding="utf-8")

        kv03 = {
            "AUTO_FILL_VERIFIED_STUDIES": "NO",
            "STUDY1_LANG": "TH",
            "STUDY1_AUTHOR": "เขมร พัฒนา",
            "STUDY1_YEAR": "2566",
            "STUDY1_TITLE": "ระบบฐานข้อมูลใบเสร็จรับเงิน",
            "STUDY1_SOURCE": "วารสารวิชาการอาชีวศึกษา",
            "STUDY1_CITY": "กรุงเทพฯ",
            "STUDY1_FINDINGS": "พบว่าช่วยลดความผิดพลาดลงร้อยละ 80",
            "STUDY2_LANG": "TH",
            "STUDY2_AUTHOR": "เกษม สุขใจ",
            "STUDY2_YEAR": "2567",
            "STUDY2_TITLE": "การประยุกต์ใช้ลูกโซ่แฮชในระบบการเงิน",
            "STUDY2_SOURCE": "วิทยานิพนธ์ มหาวิทยาลัยทดสอบ",
            "STUDY2_CITY": "นนทบุรี",
            "STUDY2_FINDINGS": "พบว่าสามารถตรวจสอบการแก้ไขย้อนหลังได้ 100%",
        }
        (inp / "03_งานวิจัยที่เกี่ยวข้อง.txt").write_text("\n".join(f"{k}: {v}" for k, v in kv03.items()), encoding="utf-8")

        proc = run_py(inp / "apply_user_inputs.py", ["--inputs-dir", str(inp), "--yaml", str(target_yaml)])
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
        assert "Remaining [กรอกข้อมูลจริง / Fill in] placeholders in YAML: 0" in proc.stdout

        patched_txt = target_yaml.read_text(encoding="utf-8")
        assert not re.search(r"\[กรอกข้อมูลจริง[^\]]*\]|\[Fill in[^\]]*\]", patched_txt)
        assert "ผู้จัดทำระบุวันที่และยอดค่าใช้จ่ายตามจริงก่อนส่งเล่ม" not in patched_txt

        # Verify Thai Royal Institute bibliography sort: เกษม (ก) comes BEFORE เขมร (ข)
        patched_doc = yaml.safe_load(patched_txt)
        th_authors = [e.get("author", "") for e in patched_doc["bibliography"]["thai"]]
        assert th_authors.index("เกษม สุขใจ.") < th_authors.index("เขมร พัฒนา."), f"Bad Thai bib sort: {th_authors}"

        # Patched YAML must pass lint_spvc_input.py cleanly (0 errors)
        lint_proc = run_py(LINT_SCRIPT, ["--input", str(target_yaml), "--compact"])
        assert lint_proc.returncode == 0, f"Patched YAML failed lint: {lint_proc.stdout}\n{lint_proc.stderr}"

    def test_apply_user_inputs_solo_method_b_and_ovec_switch(self, tmp_path: Path) -> None:
        import shutil

        src_inputs = SPVC_DOC_DIR / "user_inputs"
        real_yaml = SPVC_DOC_DIR / "output" / "college_finance_project.yaml"
        inp = tmp_path / "user_inputs"
        shutil.copytree(src_inputs, inp)
        target_yaml = tmp_path / "college_finance_project.yaml"
        shutil.copy2(real_yaml, target_yaml)

        (inp / "01_ข้อมูลโครงงานและผู้จัดทำ.txt").write_text(
            "NUM_AUTHORS: 1\n"
            "AUTHOR1_NAME_TH: นายเอกชัย ทำเดี่ยว\n"
            "ADVISOR1_NAME: นางสาวสมหญิง รักเรียน\n"
            "ADVISOR2_NAME: ไม่มี\n"
            "BUDGET_PRINT_AMOUNT: 500.00\n"
            "BUDGET_OFFICE_AMOUNT: 200.00\n"
            "BUDGET_MISC_AMOUNT: 100.00\n"
            "CONFIRM_SPVC_STYLE: ปรับเป็นคู่มือสอศ_100%\n",
            encoding="utf-8",
        )
        (inp / "02_ผลแบบสอบถามและIOC.txt").write_text(
            "SURVEY_SAMPLE_N: 20\n"
            "DIM1_MEAN: 4.70\nDIM1_SD: 0.45\n"
            "DIM2_MEAN: 4.55\nDIM2_SD: 0.50\n"
            "DIM3_MEAN: 4.65\nDIM3_SD: 0.48\n"
            "DIM4_MEAN: 4.60\nDIM4_SD: 0.49\n",
            encoding="utf-8",
        )
        proc = run_py(inp / "apply_user_inputs.py", ["--inputs-dir", str(inp), "--yaml", str(target_yaml)])
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
        patched = yaml.safe_load(target_yaml.read_text(encoding="utf-8"))
        assert len(patched["metadata"]["authors"]) == 1
        assert len(patched["metadata"]["advisors"]) == 1
        assert patched["acknowledgement"]["sign_off"] == "ผู้จัดทำ"
        assert patched["settings"]["front_matter_page_numbers"] == "none"
        assert patched["settings"]["table_border_style"] == "academic_double"
        # Auto-summed budget total = 800.00
        sec34 = next(s for s in patched["chapters"][2]["sections"] if s["id"] == "3.4")
        budget_tbl = next(b for b in sec34["blocks"] if b.get("type") == "table" and "งบประมาณ" in b.get("title", ""))
        assert budget_tbl["rows"][-1][3] == "800.00"

    def test_apply_user_inputs_dry_run_compact_on_live_and_modular_scaffold(self, tmp_path: Path) -> None:
        apply_script = SPVC_DOC_DIR / "user_inputs" / "apply_user_inputs.py"
        real_yaml = SPVC_DOC_DIR / "output" / "college_finance_project.yaml"
        assert apply_script.exists() and real_yaml.exists()

        # 1. Live single-file YAML with --dry-run --compact
        before = real_yaml.read_bytes()
        proc_live = run_py(apply_script, ["--dry-run", "--compact"])
        assert proc_live.returncode == 0, f"stdout={proc_live.stdout}\nstderr={proc_live.stderr}"
        out_live = proc_live.stdout.strip()
        assert len(out_live.splitlines()) == 1
        assert len(out_live.encode("utf-8")) < 400
        dlive = json.loads(out_live)
        assert dlive.get("mode") == "dry_run"
        assert dlive.get("modular") is False
        assert dlive.get("saved") is False
        assert real_yaml.read_bytes() == before

        # 2. Modular scaffold directory with --yaml <scaf_dir> --dry-run --compact
        scaf_dir = tmp_path / "modular_scaf"
        p_init = run_py(GEN_SCRIPT, ["--init-scaffold", str(scaf_dir), "--level", "pws", "--mode", "report"])
        assert p_init.returncode == 0, p_init.stderr
        meta_before = (scaf_dir / "meta.yaml").read_bytes()
        proc_mod = run_py(apply_script, ["--yaml", str(scaf_dir), "--dry-run", "--compact"])
        assert proc_mod.returncode == 0, f"stdout={proc_mod.stdout}\nstderr={proc_mod.stderr}"
        out_mod = proc_mod.stdout.strip()
        assert len(out_mod.splitlines()) == 1
        assert len(out_mod.encode("utf-8")) < 400
        dmod = json.loads(out_mod)
        assert dmod.get("mode") == "dry_run"
        assert dmod.get("modular") is True
        assert dmod.get("saved") is False
        assert (scaf_dir / "meta.yaml").read_bytes() == meta_before
