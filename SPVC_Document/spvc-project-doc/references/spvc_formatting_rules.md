# SPVC / OVEC Formatting, Typography & Zero-Vision QA Rules (v2.3)

Single Source of Truth codifying the **OVEC National Manual** (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–85) and **SPVC Defaults** (`settings` in YAML).
> **Zero-Vision Reference Rule:** Read the pre-extracted Markdown `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` — **NEVER** call `read_file` directly on the raw OVEC `.pdf` (`4. คู่มือการจัดโครงงานฯ.pdf`) or on any `.pdf`/`.png`/`.jpg`/`.jpeg` file. Use `inspect_source_data.py` for any other PDF, image folder, or `.docx`.

---

## 1. SPVC Default vs. OVEC Manual Option Switches

Never guess silently when SPVC local rules (`SPVC_Doucment.txt`) differ from OVEC pp. 78–83 — confirm with the advisor and set explicitly in `settings`:

| Rule Area | SPVC Default | OVEC Manual (pp. 78–83) | YAML Key & Valid Values |
| --- | --- | --- | --- |
| **Font** | `TH Sarabun New 16 pt` | `Angsana New` / `Cordia New 16 pt` (p. 79) | `font_name`: `"TH Sarabun New"` \| `"TH SarabunPSK"` \| `"Angsana New"` \| `"Cordia New"` |
| **Front-Matter Page Nos.** | Thai letters `ก, ข, ค, ...` top-right | None / unnumbered (p. 80 rule 1) | `front_matter_page_numbers`: `"thaiLetters"` \| `"none"` |
| **Optional Front Pages** | Approval + Abstract EN + Ack | Omitted in p. 78 baseline | `include_approval_page`, `include_english_abstract`, `include_acknowledgement` |
| **Table Prefix & Borders** | `ตารางที่ 1` + `full_grid` | `ตาราง 1` + `academic_double` (non-final split = single bottom; final = double, p. 81 rule 6) | `table_prefix`: `"ตารางที่"` \| `"ตาราง"`; `table_border_style`: `"full_grid"` \| `"academic_double"` |
| **Numbering & Headings** | Continuous `1..N`; numbered `1.1`–`5.3` | Continuous `1..N`; unnumbered headings, 2 blank lines above, subheadings ~`0.75 in` (p. 80) | `numbering_style`: `"continuous"` \| `"by_chapter"`; `heading_style`: `"numbered"` \| `"unnumbered"` |
| **Body & Bib Alignment** | Body `thai_distribute` (TH) / `JUSTIFY` (EN); Bib **`left`** | Even justified body; Bib flush-left 7-char hanging (p. 82 rule 2) | `body_alignment`: `"thai_distribute"` \| `"justify"` \| `"left"`; `bibliography_alignment`: **`"left"`** (ALWAYS `"left"`) |

---

## 2. Paper, Margins & Printable Width (OVEC pp. 79–80, 83)

- **Paper & Binding**: Strict Portrait-Only ISO A4 (`210 × 297 mm` / `8.27 × 11.69 in` / `11906 × 16838 dxa`, `w:code="9"`, `w:orient="portrait"` throughout — `แนวตั้งทั้งเล่ม`), white bond $\ge 80\text{ gsm}$, single-sided black ink (`#000000`; color figures permitted per OVEC p. 82 rule 2 if crisp), original wet committee signatures on every bound copy (p. 83). Every DOCX section `<w:pgSz>` and every rendered PDF page (`595.3 × 841.9 pt` ± `2.5 pt`) is validated against strict Portrait A4 by default.
- **Portrait A4 (Mandatory Default — `settings.allow_landscape: false`)**: Top **`1.5 in`** (`2160 dxa`; **`2.0 in`** on opening pages of Ch. 1–5, `บรรณานุกรม`, Appendices, Author Bio via `0.5 in` top spacer + `<w:titlePg/>`), Left **`1.5 in`**, Right & Bottom **`1.0 in`** (`1440 dxa`). Header page number: **`1.0 in`** from top & right. Printable width: **`5.77 in`** (`8308 dxa`). Wide ER diagrams and 18-week schedule/Gantt tables MUST fit cleanly inside Portrait A4 `5.77 in` width, and Gantt schedules MUST use **black arrows (`ลูกศรสีดำ`)** on white cells (NEVER blue cell fill `#8EA9DB`).
- **Opt-In Landscape A4 (`settings.allow_landscape: true` + `--allow-landscape` ONLY when explicitly requested)**: `297 × 210 mm` (`16838 × 11906 dxa`, `w:orient="landscape"`, `w:code="9"`), Top `1.5 in` (binding edge), Left/Right/Bottom `1.0 in`. Printable width: **`9.69 in`** (`13954 dxa`), max figure height **`4.95 in`**. Continuous Arabic page number; auto-returns to Portrait afterward.

---

## 3. Typography & OOXML Complex-Script Lock (`w:cs` / `w:bCs`)

- Lock **all 4 OOXML font slots** (`w:ascii`, `w:hAnsi`, `w:eastAsia`, `w:cs`), matching `w:sz`/`w:szCs`, `w:lang w:val="en-US" w:bidi="th-TH"`, strip `*Theme` attributes, and set **both** `<w:b/>` and `<w:bCs/>` on every bold Thai run.

| Element | Size | Weight | Alignment / Indent |
| --- | --- | --- | --- |
| Chapter label (`บทที่ X`) / title | `20 pt` / `18 pt` | Bold (`w:b`+`w:bCs`) | Center, no underline; multi-line inverted triangle (`title_lines`, p. 80) |
| Section headings (`1.1`, L2, L3) | `16 pt` | Bold (`w:b`+`w:bCs`) | Left (L1 flush-left; L2 `0.50 in`/`720 dxa` SPVC or `0.75 in`/`1080 dxa` OVEC; L3 `0.75 in`/`1.00 in`) |
| Body, Abstracts, Ack, Lists, Quotes | `16 pt` | Regular (inline OK) | `thaiDistribute` (TH) / `JUSTIFY` (EN); `LEFT` for `.py`/URL lists |
| **TOC / LOT / LOF (`TOC 1..3`, `TableofFigures`)** | **`16 pt`** | Regular | `LEFT`, `0 pt` before/after, **exact `19.5 pt` (`390 dxa`)**, right dot-leader at `5.77 in` (`8308 dxa`) |
| **Bibliography (`บรรณานุกรม`)** | `16 pt` | Regular (**Bold** titles) | **`LEFT`** (`0.50 in` hanging — NEVER `thaiDistribute`) |
| Bullet (`•`) | `16 pt` | Bold (`w:b`+`w:bCs`) | Hanging (`left=0.75 in`, `first=-0.25 in`, tab `0.75 in`) |
| Tables (standard / dense $\ge 6$ cols) | `15–16 pt` / **`14 pt`** | Header Bold; Body Reg | Header Center; Body per-col `align`; `summary_rows` Bold + `#F2F4F8` |
| Table / Figure source & note | `14 pt` | Regular | Flush-left below table/figure |
| Code (`type: "code"`) | `12–13 pt` | `Consolas`/`Courier New` | Left, shaded box, `keep_together` |
| Page number (header) | `16 pt` | Regular | Top-right (`1.0 in` from top & right) |

*(Approval metadata rows may auto-step to `15 pt` and signatory sub-text to `14.0–14.5 pt` to guarantee a 1-page fit.)*

---

## 4. `No Spacing`, Ruler Indents, Word Wrapping & Pagination

- **Global `No Spacing`**: `line_spacing = 1.0` (`lineRule="auto"`), `0 pt` before/after on Normal, Front Matter, Body, Lists, **all Table Cells** (`.//w:tbl//w:p`), and Bibliography. Prefer Word `space_before` (auto-suppressed at page top — prevents stray `1.72"–1.95"` page-top drops) before headings/tables; insert explicit blank paragraphs only for fixed structural gaps (2 after chapter/bib title; 1 above `คณะกรรมการสอบโครงงาน` & `วันที่อนุมัติ`; 1 above `คณะผู้จัดทำ`/`ผู้จัดทำ`).
- **Ruler Indents (never literal spaces)**: Body first-line `0.50 in` (p. 79 rule 3); L2 `0.50 in` (`720 dxa`) SPVC numbered / `0.75 in` (`1080 dxa`) OVEC unnumbered (`in_toc: false` on bold lead-in sentences), L3 `0.75 in` (`1.00 in` OVEC); Lists `left=0.75 in`, `first=-0.25 in`, tab `0.75 in` (6-level nesting p. 80: `1.` → `1.1` → `1.1.1` → `1)` → `(1)` → `(ก)`); Block quote (>3 lines, p. 81) `left=0.57 in` (omission ellipsis `. . .`); Bibliography `left=0.50 in`, `first=-0.50 in`, **`LEFT`**.
- **Thai Wrapping & Identifier Protection (p. 79 rule 4)**: `add_thai_zwsp()` protects Thai compounds/proper nouns (`ความพึงพอใจ`, `ความปลอดภัย`, `ยกห้องเรียน`, `คลังภาพ`, `ลูกโซ่แฮช`, etc.), disables `ความ`/`การ` prefix splitting in body prose (narrow table cells `< 1.30"` only), never breaks mid-syllable or strands leading vowels (`เ แ โ ใ ไ`), auto-protects ` : ` with NBSP (`\u00A0: `) so `:` never orphans at line start, and skips `[...]` placeholders and `{{ref:...}}` verbatim so Word `Ctrl+F` works (auto-steps font size on narrow `< 1.15"` placeholder cells and uses `JUSTIFY` on long-placeholder paragraphs to prevent `thaiDistribute` letter stretching). `add_identifier_zwsp()` breaks long ASCII identifiers (`>= 11` chars: `database_url`, `receipts.student_id`, `.py`, and `>= 16`-char camelCase `FinanceWebhookDispatcher`) cleanly.
- **Inline Markup & Pagination**: `**bold**`, `*italic*`, `^sup^`, `~sub~`, `{{ref:id}}`; foreign terms in Thai first with English in parentheses (p. 79 rule 6). Enforce `<w:widowControl/>` + `keep_with_next` on headings/captions/figures; `page_break_before: true` is opt-in only.

---

## 5. Page Numbering, Front Matter & TOC / LOT / LOF

- **Numbering**: Cover & Inside Cover = unnumbered (1 page each). Approval → Abstract TH → Abstract EN → Ack → TOC → LOT → LOF = `ก, ข, ค, ...` (or `"none"`). Ch. 1 → Author Bio = continuous Arabic `1..N` (hidden on opening pages via `<w:titlePg/>`, still counted).
- **1-Page Ceilings**: Cover, Inside Cover (no `(ถ้ามี)`), Approval (1 continuous paragraph, blank line above `คณะกรรมการสอบโครงงาน` and `วันที่อนุมัติ`), Abstract TH, Abstract EN, Acknowledgement (bottom-right **`คณะผู้จัดทำ`** or solo **`ผู้จัดทำ`**). Author Bio uses compact `keep_together` layout (+ optional `bio.photo_path`) with zero 1-row orphan spill.
- **TOC / LOT / LOF Engine**: Built-in lowercase styles (`toc 1..3`, `table of figures`, no `w:customStyle="1"` or `autoRedefine`), exact `19.5 pt` (`390 dxa`) spacing, right dot-leader at `5.77 in`, hanging indents LOT `0.78 in` / LOF `0.56 in` (`ภาพที่` & OVEC `ภาพ `, base `0.72 in`). Field codes: `TOC \o "1-3" \h \z \u`, `TOC \h \z \t "SPVC Table Caption,1"`, `TOC \h \z \t "SPVC Figure Caption,1"` (NEVER `\p " "`). Continuation headers `สารบัญ (ต่อ)` / `สารบัญตาราง (ต่อ)` / `สารบัญภาพ (ต่อ)` + `เรื่อง / หน้า` start cleanly at `y >= 1.50 in` (page letter stays at `y = 1.00 in`); compact section-break prevents blank pages.
- **PDF Export (`export_and_render_pdf.py --update-docx --export-only`)**: Safe default exports PDF ONLY (0 PNGs, minified compact JSON summary). Sets `word.AutomationSecurity = 3`, fails fast on stale `~$*.docx` lockfiles (override `--ignore-stale-lock`), runs 2-pass `Repaginate`/Update, runs `_post_com_ooxml_hygiene()` **before** final PDF export, re-injects `<w:updateFields w:val="true"/>`, and supports `--backend libreoffice` fallback.

---

## 6. Tables, Figures, Code & Equation Blocks

- **Tables (`type: "table"`, p. 81)**: Flush-left bold `SPVC Table Caption` above (dynamic hanging indent via `_measure_caption_prefix_in`). Every `<w:tblHeader/>` row in every data table MUST set `<w:keepNext/>` on ALL cell paragraphs (including merged cells) so a table header row can NEVER orphan alone at the bottom of a page or repeat unlabelled on the next page. Supports `id`, `col_widths` (`col_widths_in` or `%`, dynamically clamped to exact `<= 8308 dxa` portrait / `13954 dxa` landscape even for 18–20+ column tables), `font_size` (`14 pt` for $\ge 6$ cols; `12 pt` auto-cap & `10 dxa` tight padding for $\ge 18$ cols in Portrait), `compact: true`, `\n`, `summary_rows`, dict cells `{"text": "...", "colspan": 2, "rowspan": 1}` and OVEC black-arrow schedule cells `{"arrow": "both"|"right", "colspan": N}` (renders crisp 300-DPI `#000000` black arrow on white cell — ZERO blue `#8EA9DB` fill, ZERO `SegoeUISymbol`), per-table `border_style`, `orientation: "landscape"` (only when `settings.allow_landscape: true`), `split_at_rows: "auto"` or `[r1, r2]`. Continuation chunks start on a new page with plain bold **`ตารางที่ X (ต่อ)`** (excluded from LOT) + `w:tblHeader`; under `academic_double`, non-final chunks get a **single bottom border** and only the final row of the final chunk gets a **double bottom border** (p. 81 rule 6). `source`/`note` prints once below the final chunk (`14 pt`, left).
- **Figures (`type: "figure"`, p. 82)**: Centered ($\ge 200$–$300\text{ DPI}$), `id`, `width_in` $\le 5.77\text{ in}$ (Landscape $\le 9.69\text{ in}$, max height `4.95 in`), centered bold `SPVC Figure Caption` (`ภาพที่ X ...`) below, flush-left `ที่มา:` (`14 pt`). Ch. 4.1 real UI screenshots must have clean non-temp paths and consistent B.E. dates.
- **Code (`type: "code"`)**: Monospace (`Consolas`/`Courier New`), shaded box, `keep_together`, optional `language` & `caption`.
- **Equation (`type: "equation"`)**: Centered native OMML (`<m:f>`, `<m:rad>`, `<m:sSup>`, `<m:sSub>`) via `formula` (LaTeX like `\bar{x} = \frac{\sum x}{n}`, or plain `text` fallback) + right-aligned `number` `(3.1)` — mandatory for Ch. 3.6 formulas ($P, \bar{x}, S.D., IOC$).

---

## 7. OVEC Citations, Likert Scales & Bibliography (OVEC pp. 81–83)

- **In-Text Citations (1:1 Parity — NEVER Mix APA)**: Parenthetical `(วชิรางกูล สร้อยเสนา. 2536 : 4)`; Narrative `สุทธิลักษณ์ อำพันวงศ์ (2521 : 25)`; Foreign (p. 81 rule 3.3) `ซอมเมอร์วิลล์ (Sommerville. 2016 : 30)` / `เบสท์ และคาห์น (Best & Kahn. 2006 : 330)`. Bidirectional 1:1 parity (`unreferenced_bib` + `uncited_in_text`) is checked by `lint_spvc_input.py`.
- **5-Level Likert Scales (NEVER Misattribute)**:
  - **บุญชม ศรีสะอาด (2560)**: `4.51–5.00` (มากที่สุด), `3.51–4.50` (มาก), `2.51–3.50` (ปานกลาง), `1.51–2.50` (น้อย), `1.00–1.50` (น้อยที่สุด).
  - **Best & Kahn (2006)**: `4.21–5.00` (มากที่สุด), `3.41–4.20` (มาก), `2.61–3.40` (ปานกลาง), `1.81–2.60` (น้อย), `1.00–1.80` (น้อยที่สุด).
- **Bibliography (`บรรณานุกรม`, pp. 82–83)**: `2.0 in` top, 2 blank lines below title, **`LEFT`**, `0.50 in` hanging, bold titles, Thai before English (`auto_sort: true` = Royal Institute + A–Z; consecutive repeat = `_______.` kept grouped on re-sort).
  - **1 Author**: `ยืน ภู่วรวรรณ. `**`อิเล็กทรอนิกส์อุตสาหกรรม.`**` พิมพ์ครั้งที่ 4. กรุงเทพฯ : บริษัทซีเอ็ดยูเคชั่น, 2527.` / `Sommerville, Ian. `**`Software Engineering.`**` 10th ed. Boston : Pearson, 2016.`
  - **2 / 3 / >3 Authors**: `คนที่ 1 และคนที่ 2.` / `A and B.` (NOT `&`); `1, 2 และ 3.`; `ชื่อ และคนอื่น ๆ.` / `Name and others.`
  - **Agency / Journal / Online** (`[ออนไลน์]`/`[Online]` excluded from placeholder warnings): `คณะกรรมการการอาชีวศึกษา, สำนักงาน. ...`; `ผู้แต่ง. “บทความ,” `**`วารสาร.`**` 5 (2) : 9-16; เดือน พ.ศ.`; `ผู้แต่ง. `**`ชื่อเรื่อง.`**` [ออนไลน์]. สืบค้นเมื่อ วว เดือน พ.ศ., จาก URL`.

---

## 8. Forbidden Symbols & Strict Zero-Vision Verification Gate

- **Forbidden Symbols**: Never emit `✓`, `✔`, `✗`, `✘`, `☐`, `☑`, `☒`, `★`, `☆`, `➔`, `➜`, `➤`, or emojis (`SegoeUISymbol` leaks). Use `เครื่องหมายถูก (/)`, `/`, or `[ ]`.
- **Airtight Zero-Vision Rule**: AI agents MUST **NEVER** call `read_file` or Vision tools on `.png`, `.jpg`, `.jpeg`, `.webp`, or `.pdf` files (generated reports, rendered pages, figure assets, or reference PDFs). Pass all programmatic gates:
  - **Pre-Flight (`lint_spvc_input.py --input <yaml_or_dir> --compact`)**: Validates top-level keys, `allow_landscape`, wide-table widths, `split_at_rows`, `orientation`/`align`/`summary_rows`, equation LaTeX braces/commands, sample-size `N` consistency, forbidden symbols, `(ถ้ามี)`, solo/group sign-off, PIL image integrity, and bidirectional 1:1 citations (omits ok-only image dicts unless `--verbose`).
  - **Gate A — OOXML + PDF Validator (`validate_spvc_docx.py --input <docx> --pdf <pdf> --compact`)**: Compact minified JSON is the default (`--full`/`--verbose`/`--no-compact` opt-out); strict Portrait-only A4 is ON by default (`--allow-landscape` opt-in); fails closed if `pypdfium2`/`fitz` are missing. Verifies strict ISO A4 `<w:pgSz>` (`w:code="9"`, `w:orient`, twips) AND every PDF page `rect` (`595.3×841.9 pt` ± `2.5 pt`, `non_a4_pages: []`, `landscape_pages: []`), SPVC margins, `styles.xml` + TOC runs + headers/footers (`TH Sarabun New 16 pt`, zero `Angsana`/`Cambria`/`SegoeUISymbol`, math fonts allowed only with math blocks), `No Spacing` (`lineRule="auto"`) in body + table cells, L2 (`X.Y.Z`) left indent (`>= 650 dxa`), native OMML `<m:oMath>` count (`omml_equation_count`), `<w:updateFields w:val="true"/>`, zero raw Markdown / `{{ref:...}}` leaks, `<w:tblW>`/`w:gridCol`/`w:tcW`/`w:tblInd` + `<w:keepNext/>` on every `tblHeader` row + zero banned blue Gantt fills (`#8EA9DB`), image `cx`/`cy` (body + tables), TOC/LOT/LOF PDF + cached `.docx` parity, `(ต่อ)` continuation header top-margin (`y >= 1.45"`), blank/sparse/1–2 line orphan pages, stray page-top drops (`1.72"–1.95"`), text margin overflow (`<64 pt` right / `<96 pt` left / `<60 pt` bottom) + image bbox overflow + PIL outer-margin ink scan, orphan table-header & unlabelled `tblHeader` repeat detection, over-stretched `thaiDistribute` lines (`avg >= 2.50 pt`), orphan leading `:`, table-cell mid-word Thai placeholder chops, front-matter 1-page ceilings, Approval spacer above `วันที่อนุมัติ`, orphan headings, Thai mid-word wraps, `(ต่อ)` continuations, `academic_double` borders, solo `"ผู้จัดทำ"` / group `"คณะผู้จัดทำ"`, and `[ออนไลน์]` exclusion.
  - **Gate B — Programmatic Inspector (`inspect_source_data.py`)**: Compact JSON default (`--no-compact`/`--full` opt-out, `--max-chars 4000`). Run `--info`, `--search "<kw>"`, `--pages <range>`, `--layout --pages <range>` on PDFs (reports `non_a4_pages`, `landscape_pages`, and tight left/right/bottom margins); pass `<figures_dir>` / `<image>` for header-only dimensions, DPI, aspect ratio, integrity & blank/solid-color `stddev` heuristics (zero base64); pass `<out.docx>` for compact outline, tables, media metadata & placeholders.
  - **Opt-In Human Preview Only**: `export_and_render_pdf.py --pdf <out.pdf> --render-only --out-dir <pages_dir> --scale 1.5 --changed-only` (SHA-256 bitmap diff, emits `human_preview_only:true` + `agent_policy`) is strictly for explicit human viewing — never for automated agent QA.
