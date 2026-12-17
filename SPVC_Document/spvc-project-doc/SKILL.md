---
name: spvc-project-doc
description: >-
  Generates and validates SPVC / OVEC Thai vocational graduation project reports
  (โครงงานพัฒนาสมรรถนะวิชาชีพ ระดับ ปวช./ปวส.) as compliant Microsoft Word (.docx)
  documents from modular Markdown/YAML with strict Zero-Vision programmatic
  OOXML+PDF validation (validate_spvc_docx.py + inspect_source_data.py) and
  structured user_inputs collection. Activate when creating, formatting, auditing,
  or building a Thai vocational 5-chapter report, proposal, or user manual.
---

# SPVC Vocational Project Report Generator (`spvc-project-doc` v2.4)

Generate publication-ready Microsoft Word (`.docx`) reports conforming to SPVC's 5-chapter standard (`SPVC_Doucment.txt`) and the OVEC national manual (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 57–85).

## MANDATORY Progressive Disclosure Routing Rule (HARD REQUIREMENT)

**NEVER read all files in `references/` at once.** Before authoring or editing any section, read **ONLY**:
1. The active project's **`project_context.md`** (cross-chapter single source of truth; template at [resources/project_context_template.md](resources/project_context_template.md))
2. **ONLY the single `references/<target>.md`** matching the active chapter/section below:

| Active Task / Section | Read ONLY This File (`SPVC_Document/spvc-project-doc/...`) |
| :--- | :--- |
| Setup, Global Formatting, 5 Advisor Switches, QA Gates, Rubric | [references/formatting_and_qa.md](references/formatting_and_qa.md) |
| Front Matter (`ปกนอก`, `ปกใน`, `หน้าอนุมัติ`, `บทคัดย่อ` TH/EN, `กิตติกรรมประกาศ`, `สารบัญ`) | [references/front_matter.md](references/front_matter.md) |
| Chapter 1 (`บทที่ 1 บทนำ`: `1.1`–`1.6` / optional `1.7`) | [references/ch1_intro.md](references/ch1_intro.md) |
| Chapter 2 (`บทที่ 2 เอกสารและงานวิจัยที่เกี่ยวข้อง`: `2.1`–`2.4`, OVEC citations) | [references/ch2_literature.md](references/ch2_literature.md) |
| Chapter 3 (`บทที่ 3 วิธีดำเนินการวิจัย`: `3.1`–`3.6`, 18-wk black-arrow schedule, IOC, OMML) | [references/ch3_methodology.md](references/ch3_methodology.md) |
| Chapter 4 (`บทที่ 4 ผลการวิเคราะห์ข้อมูล`: `4.1`–`4.4`, UI screenshots, pytest, Likert) | [references/ch4_results.md](references/ch4_results.md) |
| Chapter 5 (`บทที่ 5 สรุปผล อภิปรายผล และข้อเสนอแนะ`: `5.1`–`5.3`, `title_lines`) | [references/ch5_conclusion.md](references/ch5_conclusion.md) |
| Back Matter (`บรรณานุกรม` OVEC, `ภาคผนวก ก–จ`, `ประวัติผู้จัดทำ`) | [references/back_matter.md](references/back_matter.md) |
| Chapter 6 / Companion User Manual (Rubric 3.3 = 15 pts) & Proposal / ปวช. | [references/ch6_manual.md](references/ch6_manual.md) |

- **Schema & Templates**: [resources/document_schema.yaml](resources/document_schema.yaml) | [resources/project_context_template.md](resources/project_context_template.md) | [examples/minimal_project_config.yaml](examples/minimal_project_config.yaml)
- **Content vs. Layout Separation**: AI authors **ONLY** structured Markdown (`chapters/*.md`, with ```` ```spvc-yaml ```` escape hatch for complex tables/nested lists) + `project_context.md` + `meta.yaml`. **NEVER** write ad-hoc `python-docx` formatting code — `scripts/generate_spvc_docx.py` owns all Word OOXML layout, styles, captions, OMML equations, and A4 locks.

## Strict Zero-Vision & Token-Efficiency Policy (HARD BAN)

**NEVER** call `read_file` or any Vision/multimodal viewer on **any** `.png`, `.jpg`, `.jpeg`, `.webp`, or `.pdf` file — including generated report PDFs, rendered page PNGs, `figures/*.png`, `user_inputs/images/*`, and reference PDFs (`4. คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ.pdf`). Always use programmatic tools:

| Target Data | Forbidden Action | Required Token-Efficient Method |
| :--- | :--- | :--- |
| OVEC Reference Manual | `read_file` on `4. คู่มือฯ.pdf` | Read PUA-normalized UTF-8 `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` |
| Any `.pdf` (report/ref) | `read_file` / Vision on `.pdf` | `inspect_source_data.py <file.pdf> --info` → `--search` / `--pages` / `--layout` (`--compact` default) |
| Any `.png`/`.jpg` or folder | `read_file` / Vision on images | `inspect_source_data.py <image_or_dir>` (dimensions, DPI, aspect ratio, blank/solid check) |
| Generated `.docx` / `.pdf` QA | Rendering/opening page PNGs | Gate A: `validate_spvc_docx.py --input <docx> --pdf <pdf> --compact` + Gate B: `inspect_source_data.py` |
| PDF Export | Auto-rendering 50+ PNGs | `export_and_render_pdf.py --docx <docx> --pdf <pdf> --update-docx --export-only --summary-compact` |

## Mandatory Anti-Regression Guardrails (All 12 Non-Negotiable)

1. **Zero-Vision Programmatic Gate**: Never call `read_file` on `.pdf`/`.png`/`.jpg`/`.jpeg`. Pass BOTH **Gate A** (`validate_spvc_docx.py --input <out.docx> --pdf <out.pdf> --compact` → `passed: true`, `error_count: 0`, `flagged_pages: []`, `toc_mismatches: 0`, `non_a4_pages: []`, `landscape_pages: []`, `orphan_table_headers: []`) AND **Gate B** (`inspect_source_data.py` on `<out.pdf>`, `<figures_dir>`, `<out.docx>`). Opt-in `--render-pngs`/`--render-only` is strictly for human preview only.
2. **Explicit SPVC-vs-OVEC Option Lock**: Confirm the 5 advisor switches (`font_name`, `front_matter_page_numbers`, optional front pages, `table_prefix`/`table_border_style`, `heading_style` — see `references/formatting_and_qa.md`) in Stage 1 and record them in `project_context.md`, `meta.yaml`, and `สิ่งที่ยังไม่ชัดเจนและข้อมูลที่ต้องการ.md` (`allow_landscape: false` default).
3. **Strict Portrait-Only ISO A4 & Margin-Bounds Lock**: Lock every `<w:sectPr><w:pgSz>` to Portrait ISO A4 (`w:code="9"`, `11906×16838 dxa`, `w:orient="portrait"`, `5.77 in` printable width; `--allow-landscape` ONLY when advisor explicitly opts in) with zero table/image/text/margin overflow.
4. **TOC / LOT / LOF Style Lock**: `TOC 1..3` & `Table of Figures` strictly `TH Sarabun New 16 pt`, `0 pt` before/after, exact `19.5 pt` (`390 dxa`), right dot-leader `5.77 in`, `(ต่อ)` continuation headers at `y >= 1.50 in`, `<w:updateFields w:val="true"/>`.
5. **Zero Layout/Wrap/Orphan Defects**: 1-page ceilings on Cover, Inside Cover, Approval, Abstract TH/EN (no duplicated prefixes, hanging indent on `คำสำคัญ:`/`Keywords:`), and Acknowledgement (solo `"ผู้จัดทำ"` vs group `"คณะผู้จัดทำ"`). Every `<w:tblHeader/>` carries `<w:keepNext/>`. Clean Thai wrapping (`\u00A0: `, no `ความ*`/`การ*` split, no over-stretched `thaiDistribute`, no mid-word placeholder chops). Zero blank/sparse pages, zero raw Markdown/`{{ref:...}}` leaks, proper L2 indent (`0.50"`/`0.75"`), zero `(ถ้ามี)` in headings/covers; `in_toc: false` on bold lead-ins.
6. **Left-Aligned Continuous OVEC Bibliography**: Always `bibliography_alignment: "left"`, `auto_sort: true` (Thai Royal Institute continuously into English A–Z, `_______.` on repeats, NBSP before ` : `), zero APA mixing; `align: "left"` on `.py`/URL lists.
7. **1:1 Author-Year In-Text Citations**: Every claim uses OVEC Author-Year (`(ผู้แต่ง. พ.ศ. : หน้า)`, `ซอมเมอร์วิลล์ (Sommerville. 2016 : 30)`) matching `bibliography` 1:1 (enforced by `lint_spvc_input.py`).
8. **Exact Statistical Attribution & OMML Equations**: Lock ONE Likert scale in `project_context.md` (**บุญชม ศรีสะอาด 2560** = `4.51–5.00` vs **Best & Kahn 2006** = `4.21–5.00`; never mix) and render Ch. 3.6 formulas ($P, IOC, \bar{x}, S.D.$) via native OMML `$$ ... $$` / `equation` blocks.
9. **Balanced 16–20 Item Questionnaire & Clean Symbols**: 4 domains × 4–5 items evenly. Never emit `SegoeUISymbol`-triggering Unicode (`✓ ✔ ✗ ✘ ☐ ☑ ☒ ★ ☆ ➔ ➜ ➤`, emojis); use `เครื่องหมายถูก (/)`, `/`, `[ ]`.
10. **Portrait A4 Diagrams, Black-Arrow OVEC Schedule & Real UI Screenshots**: Fit ER diagrams and 20-col 18-week Gantt tables inside Portrait A4 (`5.77 in`). 18-week Gantt MUST use crisp **black arrows** (`{arrow: both, colspan: N}`) on white cells — NEVER blue shading (`#8EA9DB`) or Unicode arrows. Ch. 4.1 needs real UI screenshots with Thai B.E. dates, matching receipt headers, zero temp paths.
11. **Code-vs-Doc Truth Audit**: Verify RBAC roles, PDPA masking, exact `.py`/LOC counts, DB tables/indexes/SQL FKs vs logical refs, and **100% passing `pytest`** directly against the live codebase before drafting Ch. 3–5.
12. **Honest Placeholders & `user_inputs/` Intake Kit**: Never fabricate committee, admin, or survey data; never contradict concrete `N` with `[กรอกข้อมูลจริง: N]`. Keep `[กรอกข้อมูลจริง: ...]`/`[Fill: ...]` placeholders (`[ออนไลน์]`/`[Online]` excluded) and provide `SPVC_Document/user_inputs/` (`apply_user_inputs.py --dry-run --compact`) + `สิ่งที่ยังไม่ชัดเจนและข้อมูลที่ต้องการ.md`.

## 5-Stage Gated Workflow

Invoke scripts from workspace root via `python SPVC_Document/spvc-project-doc/scripts/...`:

### Stage 1: Intake, Scope Lock & Scaffold (HITL Gate #1)
1. Read `references/formatting_and_qa.md`, confirm level (`pws`/`pwch`/`pwc`), `document_mode` (`report`|`proposal`|`manual`), 5 switches, author count, and companion User Manual (Rubric 3.3 = 15 pts).
2. Run live codebase + `pytest` truth audit (Guardrail #11).
3. Initialize modular project (`project_context.md` + `meta.yaml` + `chapters/*.md` + `figures/`):
   ```powershell
   python SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py --init-scaffold <out_dir> --level pws --mode report
   ```
4. Lock all cross-chapter facts (Title, Objectives 1..N, Scope, Tech Stack, Sample `N`, Likert author, Citation keys) in `<out_dir>/project_context.md` and set up `SPVC_Document/user_inputs/`.

### Stage 2: Chapter-by-Chapter Modular Authoring & Figure Audit
For each chapter/section, read `<out_dir>/project_context.md` + **ONLY** its single `references/<target>.md`. Author clean Markdown in `chapters/ch01..05.md` (use ```` ```spvc-yaml ```` for 20-col black-arrow Gantt or nested lists). Audit images programmatically (**never** `read_file` on `.png`/`.jpg`):
```powershell
python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <figures_dir>
```

### Stage 3: Pre-Flight Lint → Build → Pre-COM OOXML Check (Sandbox-Safe)
Iterate fast per chapter with `--chapter <N|chXX.md>`, then validate the full book:
```powershell
python SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py --input <yaml_or_dir> --chapter 3 --compact
python SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py --input <yaml_or_dir> --chapter 3 --output <ch03_preview.docx>
python SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py --input <yaml_or_dir> --compact
python SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py --input <yaml_or_dir> --output <out.docx>
python SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py --input <out.docx> --compact
```
*(Pass `--verbose` to `lint_spvc_input.py` only when debugging per-image PIL metadata.)*

### Stage 4: Safe PDF Export → Gate A (OOXML+PDF) → Gate B (Zero-Vision Inspector)
1. **PDF Export** *(outside sandbox on Windows for Word COM; `--backend libreoffice` fallback; `--export-only` & `--summary-compact` = 0 PNGs; `--ignore-stale-lock` if needed)*:
   ```powershell
   python SPVC_Document/spvc-project-doc/scripts/export_and_render_pdf.py --docx <out.docx> --pdf <out.pdf> --update-docx --export-only --summary-compact
   ```
2. **Gate A — Programmatic OOXML + PDF Gate** *(sandbox-safe; `--compact` default, `--full` opt-out; `--allow-landscape` only if opted in)*:
   ```powershell
   python SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py --input <out.docx> --pdf <out.pdf> --report <validation_report.json> --compact
   ```
3. **Gate B — Zero-Vision Programmatic Audit** *(sandbox-safe; NEVER `read_file` on `.pdf`/`.png`/`.jpg`)*:
   ```powershell
   python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <out.pdf> --info
   python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <out.pdf> --layout --pages 1-12
   python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <figures_dir>
   python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <out.docx>
   ```
4. **Opt-In Human Preview Only** *(ONLY on explicit human request — never for agent QA; never combine `--export-only` with `--render-pngs`)*:
   ```powershell
   python SPVC_Document/spvc-project-doc/scripts/export_and_render_pdf.py --pdf <out.pdf> --render-only --out-dir <pages_dir> --scale 1.5 --changed-only
   ```

### Stage 5: Final Delivery & Companion User Manual
Deliver verified `.docx`, `.pdf`, `validation_report.json`, plus `user_inputs/` kit + `สิ่งที่ยังไม่ชัดเจนและข้อมูลที่ต้องการ.md` (if placeholders remain), and deliver the companion **User Manual (`คู่มือการใช้งาน`)** using [references/ch6_manual.md](references/ch6_manual.md) (OVEC Rubric 3.3 = 15 pts).
