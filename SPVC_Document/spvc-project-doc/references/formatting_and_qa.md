# SPVC / OVEC Global Formatting, Switches, Syntax, Rubric & Zero-Vision QA (`formatting_and_qa.md`)

> **Scope & Progressive Disclosure Rule:** Read `project_context.md` first, then read **this file** whenever checking global SPVC/OVEC formatting rules, 5 advisor switches, Markdown/`spvc-yaml` input syntax, the 100-point rubric, `user_inputs/` intake, or Zero-Vision QA Gates. Do **NOT** load unrelated chapter reference files (`ch1`–`ch6`, `front_matter.md`, `back_matter.md`) unless actively working on those sections.
>
> **Strict Zero-Vision Policy (HARD BAN):** **NEVER** call `read_file` or any Vision tool on **any** `.pdf`, `.png`, `.jpg`, `.jpeg`, or `.webp` file — including the raw OVEC manual (`4. คู่มือการจัดโครงงานฯ.pdf`), generated report PDFs, rendered page PNGs, or `figures/*.png`. Read the pre-extracted PUA-normalized Markdown `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` for OVEC rules and run `validate_spvc_docx.py` (Gate A) + `inspect_source_data.py` (Gate B) for all PDF/image/DOCX inspection.

---

## 1. SPVC Default vs. OVEC Manual Option Switches (`settings` in `meta.yaml`)

Confirm these switches with the advisor during Stage 1, lock them in `project_context.md` (`switches:`), and set them explicitly in `meta.yaml` (`settings:`). Never guess silently when SPVC defaults (`SPVC_Doucment.txt`) differ from OVEC pp. 78–83:

| # | Rule Area | SPVC Default (`--level pws`) | OVEC Manual (pp. 78–83) | Exact `meta.yaml` Key & Valid Values (`lint_spvc_input.py`) |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Font Family** | `TH Sarabun New` (`16 pt`) | `Angsana New` / `Cordia New` (`16 pt`, p. 79) | `font_name`: `"TH Sarabun New"` \| `"TH SarabunPSK"` \| `"Angsana New"` \| `"Cordia New"` |
| 2 | **Front-Matter Page Nos.** | Thai letters `ก, ข, ค, ...` top-right | None / unnumbered (p. 80 rule 1) | `front_matter_page_numbers`: `"thaiLetters"` \| `"none"` |
| 3 | **Optional Front Pages** | Approval + Abstract EN + Ack (`true`) | Omitted in p. 78 baseline (`false`) | `include_approval_page`, `include_english_abstract`, `include_acknowledgement` (`true` \| `false`) |
| 4 | **Table Prefix & Borders** | `ตารางที่ 1` + `full_grid` | `ตาราง 1` + `academic_double` (non-final split = single bottom; final = double, p. 81 rule 6) | `table_prefix`: `"ตารางที่"` \| `"ตาราง"`; `table_border_style`: `"full_grid"` \| `"academic_double"` |
| 5 | **Headings & Numbering** | Numbered `1.1`–`5.3` (L2 `0.50"`, L3 `0.75"`); continuous `1..N` | Unnumbered headings, 2 blank lines above (L2 `0.75"`, L3 `1.00"`, p. 80); continuous `1..N` | `heading_style`: `"numbered"` \| `"unnumbered"`; `numbering_style`: `"continuous"` \| `"by_chapter"` |
| 6 | **Always Locked** | Body `thai_distribute` (TH) / `JUSTIFY` (EN); Bib **`left`**; Portrait-only A4 | Even body; Bib flush-left 7-char hanging (p. 82 rule 2); Portrait A4 | `body_alignment`: `"thai_distribute"` \| `"justify"` \| `"left"`; `bibliography_alignment`: **`"left"`** *(ALWAYS `"left"`, NEVER `thaiDistribute`)*; `allow_landscape`: **`false`** *(opt-in `true` ONLY if explicitly requested)* |

### Copy-Ready `settings:` Block (`meta.yaml`)
```yaml
settings:
  document_mode: "report"                   # "report" | "proposal" | "manual"
  font_name: "TH Sarabun New"               # "TH Sarabun New" | "TH SarabunPSK" | "Angsana New" | "Cordia New"
  body_font_size: 16
  front_matter_page_numbers: "thaiLetters"  # "thaiLetters" | "none"
  numbering_style: "continuous"             # "continuous" | "by_chapter"
  heading_style: "numbered"                 # "numbered" | "unnumbered"
  table_prefix: "ตารางที่"                  # "ตารางที่" | "ตาราง"
  table_border_style: "full_grid"           # "full_grid" | "academic_double"
  body_alignment: "thai_distribute"         # "thai_distribute" | "justify" | "left"
  bibliography_alignment: "left"            # ALWAYS "left"
  include_approval_page: true
  include_english_abstract: true
  include_acknowledgement: true
  include_toc: true
  include_list_of_tables: true
  include_list_of_figures: true
  allow_landscape: false                    # Strict Portrait ISO A4 throughout by default
```

---

## 2. Paper, Margins, Typography & Global `No Spacing` (OVEC pp. 79–83)

### A. Paper Size & Margins (Strict Portrait ISO A4 Default)
- **Paper & Print:** ISO A4 (`210 × 297 mm` / `8.27 × 11.69 in` / `11906 × 16838 dxa`, `w:code="9"`, `w:orient="portrait"` throughout — `แนวตั้งทั้งเล่ม`), white bond $\ge 80\text{ gsm}$, single-sided black ink (`#000000`; crisp color figures permitted per OVEC p. 82 rule 2), original wet committee signatures on every bound copy (p. 83).
- **Portrait A4 Margins (`allow_landscape: false`):** Top **`1.5 in`** (`2160 dxa`; **`2.0 in`** on opening pages of Ch. 1–5, `บรรณานุกรม`, Appendices, and Author Bio via `0.5 in` top spacer + `<w:titlePg/>`), Left **`1.5 in`**, Right & Bottom **`1.0 in`** (`1440 dxa`), Header page number **`1.0 in`** from top & right. **Printable width = `5.77 in` (`8308 dxa`)**; max Portrait figure height = **`7.20 in`**.
- **Opt-In Landscape A4 (`allow_landscape: true` + `--allow-landscape` ONLY when explicitly requested):** `297 × 210 mm` (`16838 × 11906 dxa`), Top `1.5 in` (binding), L/R/B `1.0 in`, printable width **`9.69 in`** (`13954 dxa`), max figure height **`4.95 in`**.

### B. Typography & OOXML Complex-Script Lock
`generate_spvc_docx.py` automatically locks all 4 OOXML font slots (`w:ascii`, `w:hAnsi`, `w:eastAsia`, `w:cs`), matching `w:sz`/`w:szCs`, `w:lang` (`en-US` / `th-TH`), and sets both `<w:b/>` + `<w:bCs/>` on bold Thai runs.

| Element | Size | Weight | Alignment / Indent / Spacing |
| :--- | :---: | :---: | :--- |
| Chapter label (`บทที่ X`) / title | `20 pt` / `18 pt` | Bold | Center, no underline, 2 blank lines below; inverted-triangle `title_lines` if >1 line (p. 80) |
| Section headings (`1.1`, L2, L3) | `16 pt` | Bold | Left: L1 flush-left; L2 `0.50 in` (`720 dxa`) SPVC or `0.75 in` (`1080 dxa`) OVEC; L3 `0.75 in` / `1.00 in` |
| Body, Abstracts, Ack, Lists, Quotes | `16 pt` | Regular | `thaiDistribute` (TH) / `JUSTIFY` (EN); `LEFT` for `.py`/URL lists; first-line `0.50 in` |
| **TOC / LOT / LOF (`TOC 1..3`, `TableofFigures`)** | **`16 pt`** | Regular | `LEFT`, `0 pt` before/after, **exact `19.5 pt` (`390 dxa`)**, right dot-leader at `5.77 in`, `(ต่อ)` header `y >= 1.50 in` |
| **Bibliography (`บรรณานุกรม`)** | `16 pt` | Regular (**Bold** titles) | **`LEFT`** (`0.50 in` hanging — NEVER `thaiDistribute` or justify) |
| Bullet (`•`) | `16 pt` | Bold | Hanging (`left=0.75 in`, `first=-0.25 in`, tab `0.75 in`) |
| Tables (standard / $\ge 6$ cols / $\ge 12$ cols Portrait) | `15–16 pt` / `14 pt` / `12 pt` | Header Bold; Body Reg | Header Center (`<w:tblHeader/>` + `<w:keepNext/>`); `summary_rows` Bold + `#F2F4F8` |
| Table / Figure `source` & `note` | `14 pt` | Regular | Flush-left below table/figure |
| Code (`type: "code"`) | `12 pt` | `Consolas` | Left, `#F6F8FA` shaded box, `keep_together` |
| Equations (`type: "equation"`) | `14 pt` | `Cambria Math` (OMML) | Centered native `<m:oMath>` + right-aligned `(X.Y)` |
| Page number (header) | `16 pt` | Regular | Top-right (`1.0 in` from top & right); hidden on opening pages (`<w:titlePg/>`) |

### C. Global `No Spacing`, Indents, Thai Wrapping & Forbidden Symbols
- **Global `No Spacing`:** `line_spacing = 1.0` (`lineRule="auto"`), `0 pt` before/after across Normal, Front Matter, Body, Lists, **ALL Table Cells**, and Bibliography.
- **6-Level List Nesting (OVEC p. 80):** `1.` → `1.1` → `1.1.1` → `1)` → `(1)` → `(ก)` (supported in YAML `list` blocks via `style`: `numbered`, `bullet`, `thai_alpha`, `right_paren`, `paren_num`, `paren_thai` + `children`).
- **Block Quotes (>3 lines, OVEC p. 81):** `> ...` renders indented `left=0.57 in`, `right=0.40 in`; use three spaced dots `. . .` for omissions.
- **Thai Wrapping & Foreign Terms (OVEC p. 79 rules 4 & 6):** Write foreign terms in Thai first followed by English in parentheses, e.g., `ฐานข้อมูลเชิงสัมพันธ์ (Relational Database)`. Engine protects Thai compounds (`ความพึงพอใจ`, `ความปลอดภัย`, etc.), locks ` : ` with NBSP (`\u00A0: `), and keeps `[...]` placeholders verbatim. Always add `<!-- align=left -->` above lists with `.py` filenames or URLs, and **never** use raw Markdown backticks `` `...` `` in body prose.
- **Forbidden Symbols (triggers `SegoeUISymbol` fallback — HARD LINTER ERROR):** NEVER emit `✓`, `✔`, `✗`, `✘`, `☐`, `☑`, `☒`, `★`, `☆`, `➔`, `➜`, `➤`, or any emoji (`U+1F300..U+1FAFF`). Always use **`เครื่องหมายถูก (/)`**, **`/`**, or **`[ ]`**, and use `{arrow: both, colspan: N}` for OVEC black-arrow schedule tables.

---

## 3. Modular Input Syntax Reference (`chapters/*.md` + `spvc-yaml`)

Authors write clean content in `chapters/ch01..05.md` and metadata/front/back matter in `meta.yaml` — **NO python-docx formatting code ever!**

```text
<project_dir>/
  project_context.md      # Cross-chapter single source of truth (title, switches, objectives, N, Likert author)
  meta.yaml               # settings, metadata, abstracts, ack, bibliography, appendices
  chapters/ch01..05.md    # Modular Markdown chapters (natural-sorted; or .yaml via !include)
  figures/                # Portrait-fitted PNG/JPG diagrams & real UI screenshots (>=200-300 DPI)
```

### Supported Markdown Syntax (`lint_spvc_input.py` `parse_markdown_chapter`)
| Element | Exact Markdown Input Syntax | Notes |
| :--- | :--- | :--- |
| **Frontmatter** | `---` `number: 5`, `title: "..."`, `title_lines: ["บรรทัดบนยาวกว่า", "บรรทัดล่างสั้นกว่า"]` `---` | Optional; also supports `<!-- title_lines: L1 \| L2 -->` |
| **Comments** | `<!-- Ref: references/ch1_intro.md -->` / `<!-- Note: ... -->` | Safely ignored by parser |
| **Headings** | `# บทที่ N ชื่อบท` · `## 1.1 ชื่อหัวข้อ` · `### 1.4.1 หัวข้อย่อย` · `#### ระดับ 3` | Put `<!-- in_toc=false -->` before bold lead-in `###` |
| **Paragraphs** | Blank-line separated text; optional `<!-- align=left -->` or `<!-- page_break_before=true -->` | Inline: `**bold**`, `*italic*`, `^sup^`, `~sub~`, `{{ref:id}}` |
| **Flat Lists** | `- item` (`bullet`) · `1. item` (`numbered`) · `ก. item` (`thai_alpha`) | Supports `<!-- align=left -->` above list |
| **Blockquote** | `> ข้อความคัดลอกยาวเกิน 3 บรรทัด . . .` | Indented `0.57 in` left, `0.40 in` right |
| **GFM Table** | `<!-- table: id=tbl_x title="ชื่อตาราง" col_widths="30%,70%" font_size=15 summary_rows=-1 split_at_rows=auto compact=true border_style=academic_double source="ที่มา" note="หมายเหตุ" -->` followed by pipe table | Cell `<br>` → newline `\n`; escaped `\|` → `|` |
| **Figure** | `<!-- figure: width_in=5.5 source="ผู้จัดทำ" -->` followed by `![คำอธิบายภาพ](figures/fig1.png){#fig_1}` | Portrait `width_in <= 5.77` |
| **Code Block** | `<!-- code: caption="คำอธิบายโค้ด" -->` followed by fenced ```` ```sql ... ``` ```` | Normal ```` ```yaml ```` stays a code block |
| **OMML Equation** | `<!-- equation: id=eq_mean number=(3.3) -->` followed by `$$\bar{x} = \frac{\sum X}{N}$$` | Allowed LaTeX: `frac, sqrt, bar, overline, hat, sum, prod, times, cdot, div, pm, leq/le, geq/ge, neq/ne, approx, infty, alpha, beta, sigma, mu, pi, Delta, Sigma, left, right, text, mathrm, mathbf, quad, qquad, tag` |
| **Rich YAML Block Escape Hatch** | Fenced ```` ```spvc-yaml ```` (alias ```` ```yaml-block ````) containing 1 YAML block dict or a YAML list of block dicts | Use for 20-col OVEC black-arrow Gantt (`header_rows` + `{arrow: both, colspan: N}`) or 6-level nested lists (`children`) right inside `.md`! |

---

## 4. Curriculum Context (ปวช. vs. ปวส.) & Official 100-Point Rubric (OVEC pp. 58, 65–75, 84–85)

| Aspect | ปวช. (หลักสูตร 2562) (`--level pwch\|pwc`) | ปวส. (หลักสูตร 2563) (`--level pws`) |
| :--- | :--- | :--- |
| **Course Codes** | `2xxxx-8501` (`*-*-4`), `2xxxx-8502`/`8503` (`*-*-2`) | `3xxxx-8501` (`*-*-4`), `3xxxx-8502`/`8503` (`*-*-2`) |
| **Semesters & Hours** | Sem 5/6; 1 cr $\ge 54$ hrs (**4 cr = 216 hrs = 12 hrs/wk**: 4 in-class + 8 outside; **2 cr = 108 hrs = 6 hrs/wk**: 2 + 4) | Sem 3/4; same credit/hour rule |
| **Report Scope** | Condensed 5-chapter report (OVEC p. 78) | Full 5-chapter research report (`1.1`–`5.3`, p. 75) |
| **18-Week Phases** | Phase 1 เตรียมการ (Wks 1–4) → Phase 2 ดำเนินงาน (Wks 5–14) → Phase 3 นำเสนอ (Wks 15–18) | Same 18-week 3-phase breakdown |

### Official OVEC 100-Point Evaluation Rubric (pp. 84–85)
| Phase | Pts | Detailed Assessment Criteria |
| :--- | :---: | :--- |
| **1. ขั้นเตรียมการจัดทำโครงงาน** | **20** | (1.1) Major/branch fit, (1.2) Title ↔ objectives alignment, (1.3) Difficulty vs. team size, (1.4) Data credibility & plan feasibility, (1.5) Proposal format accuracy, (1.6) Work habits |
| **2. ขั้นดำเนินงานโครงงาน** | **30** | (2.1) Schedule adherence, (2.2) Team participation, (2.3) Progress/issue logs & expense accounts, (2.4) Weekly class reporting, (2.5) Advisor consults & research logs, (2.6) Gantt progress, (2.7) Work habits |
| **3. ขั้นนำเสนอผลการดำเนินงาน** | **50** | **3.1** Presentation & Q&A (**15** pts: readiness, sequence, accuracy, communication) · **3.2** Product/output quality & ROI (**15** pts) · **3.3** **5-Chapter Report + Companion User Manual** (**15** pts) · **3.4** Work habits (**5** pts) |
| **รวม (Total)** | **100** | *(Colleges may adjust rubric weights per field with prior student notice.)* |

---

## 5. Structured `user_inputs/` HITL Intake & Honest Placeholder Policy

When administrative, committee, image, or empirical survey data is unavailable, **NEVER** fabricate data. Keep explicit `[กรอกข้อมูลจริง: ...]` / `[Fill: ...]` placeholders (`[ออนไลน์]`/`[Online]` excluded from placeholder counts), maintain 100% `sample_size_n` consistency (never mix concrete `N` with `[กรอกข้อมูลจริง: N]`), and provide:
- `SPVC_Document/user_inputs/`: `README_วิธีกรอกข้อมูล.txt`, `01_ข้อมูลโครงงานและผู้จัดทำ.txt`, `02_ผลแบบสอบถามและIOC.txt` (16–20 items, raw counts or direct Mean/S.D.), `03_งานวิจัยที่เกี่ยวข้อง.txt` (3–5 ThaiLIS/TCI studies), `images/` (`01_college_logo/`, `02_author_photos/`, `03_extra_evidence/`), and `apply_user_inputs.py --yaml <yaml_or_dir> --dry-run --compact`.
- `SPVC_Document/สิ่งที่ยังไม่ชัดเจนและข้อมูลที่ต้องการ.md`: Tracks confirmed 5 switches, remaining placeholders, and User Manual confirmation.

---

## 6. Dual Zero-Vision QA Gates & Exact CLI Reference

Run all scripts from workspace root (`python SPVC_Document/spvc-project-doc/scripts/...`):

```powershell
# 1. Scaffold modular project (creates project_context.md, meta.yaml, chapters/*.md, figures/)
python SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py --init-scaffold <out_dir> --level pws --mode report

# 2. Fast Single-Chapter Loop (lint + preview build ONLY the active chapter)
python SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py --input <out_dir> --chapter 3 --compact
python SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py --input <out_dir> --chapter 3 --output <ch3_preview.docx>

# 3. Full-Book Pre-Flight Lint -> Build -> Pre-COM OOXML Check (Sandbox-Safe)
python SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py --input <out_dir> --compact
python SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py --input <out_dir> --output <out.docx>
python SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py --input <out.docx> --compact

# 4. Safe PDF Export (0 PNGs, compact 1-line JSON; Windows Word COM outside sandbox or --backend libreoffice)
python SPVC_Document/spvc-project-doc/scripts/export_and_render_pdf.py --docx <out.docx> --pdf <out.pdf> --update-docx --export-only --summary-compact

# 5. Gate A — Programmatic OOXML + PDF Layout Validator (Sandbox-Safe)
python SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py --input <out.docx> --pdf <out.pdf> --report <validation_report.json> --compact

# 6. Gate B — Zero-Vision Programmatic PDF, Figure & DOCX Audit (Sandbox-Safe)
python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <out.pdf> --info
python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <out.pdf> --layout --pages 1-12
python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <figures_dir>
python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <out.docx>
```

### Mandatory Gate A & Gate B Pass Criteria
- **Gate A (`validate_spvc_docx.py`):** `passed: true`, `error_count: 0`, `flagged_pages: []`, `toc_mismatches: 0`, `non_a4_pages: []`, `landscape_pages: []` *(unless `--allow-landscape` explicitly requested)*, `orphan_table_headers: []`, `stray_top_drop_pages: []`, `toc_header_margin_issues: 0`, `omml_equation_count >= 1` (for Ch. 3.6 reports), `hf_font_leaks: 0`, `toc_wrong_size_runs: 0`, zero blue Gantt fill `#8EA9DB`, zero `SegoeUISymbol`, zero over-stretched `thaiDistribute` (`avg >= 2.50 pt`), zero orphan leading `:`.
- **Gate B (`inspect_source_data.py`):** Zero blank/solid/low-DPI images, clean page-count/margin geometry, zero raw Markdown or unresolved `{{ref:...}}` leaks.
- **Opt-In Human Preview Only** *(ONLY on explicit human request — NEVER for automated agent QA)*: `export_and_render_pdf.py --pdf <out.pdf> --render-only --out-dir <pages_dir> --scale 1.5 --changed-only`.

---

## 7. Mandatory Do / Don't Pitfalls & Pre-Flight Checklist

| ✅ DO | ❌ DON'T |
| :--- | :--- |
| Keep `bibliography_alignment: "left"` and `allow_landscape: false` (strict Portrait ISO A4) by default. | Mix APA citations, use `thaiDistribute` on bibliography, or force Landscape without explicit advisor approval. |
| Use ```` ```spvc-yaml ```` for complex tables (20-col black-arrow Gantt, `header_rows`, `colspan`/`rowspan`) inside `.md`. | Use blue cell shading `#8EA9DB` or Unicode arrows (`➔`, `✓`, `☐`, emojis) in tables or questionnaires. |
| Run `--chapter <N>` lint during single-chapter drafting and full Gate A + Gate B after full build. | Call `read_file` on `.pdf`, `.png`, `.jpg`, or `.jpeg` files, or combine `--export-only` with `--render-pngs`. |

- [ ] All 5 advisor switches locked in `project_context.md` and `meta.yaml`.
- [ ] Zero forbidden symbols, zero `(ถ้ามี)` markers, zero raw backticks in prose, zero fabricated data.
- [ ] `lint_spvc_input.py --compact` (`error_count: 0`), Gate A (`passed: true`), and Gate B all pass cleanly.
