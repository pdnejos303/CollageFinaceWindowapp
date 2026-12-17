# Forensic Audit Report: SPVC/OVEC Back Matter (ส่วนท้าย — PDF Pages 48–57)

**Audited Artifact:** `SPVC_Document/output/SPVC_Project_Report_CollegeFinanceGodApp.docx` (and rendered PDF `SPVC_Project_Report_CollegeFinanceGodApp.pdf`, pages 48–57 / Arabic pages 38–47)  
**Source YAML:** `SPVC_Document/output/college_finance_project.yaml` (lines 46–70, 746–895)  
**Generator Audited:** `SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py` (`build_bibliography` L3646–3730, `build_appendices` L3732–3755, `build_author_biography` L3757–3883, `_render_table` L3468–3581, `set_table_full_grid_borders` L941–975)  
**Standards Benchmarked Against:** Official OVEC Manual (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–83; `ovec_p22_m78.png`, `ovec_p25_m81.png`, `ovec_p26_m82.png`, `ovec_p27_m83.png`, and `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` L707–711, L785–856) + SPVC Formatting Rules v2.3.

---

## 1. Executive Summary & Defect Scorecard

Although `lint_spvc_input.py` (`0 errors, 1 warning`, `unreferenced_bib: 0, uncited_in_text: 0`) and `validate_spvc_docx.py` (`0 errors, 1 warning`) both report `PASS`, direct visual inspection of rendered pages **P48–P57** alongside OOXML and OVEC p. 78–83 cross-checks uncovered **3 `P0` Critical defects**, **9 `P1` Visual/Format/Completeness defects**, and **6 `P2` Polish items**.

| Severity | Count | Key Issues |
| :--- | :---: | :--- |
| **`P0` Critical / Missing** | **3** | (1) All 5 journal bibliography entries invert OVEC bolding/quotes (article title bold instead of `"article title"` + **bold journal name**); (2) EN #10 (`Suwarno...`) breaks OVEC multi-author inversion & omits `(Accessed: ...)` date; (3) Appendix ข questionnaire (P54–P55) omits Part 1 demographics, omits `ระดับความพึงพอใจ` super-header & domain group rows, buries Part 3 open-ended comments inside `หมายเหตุ:`, and retains draft subtitle `(แบบฟอร์มพร้อมใช้)`. |
| **`P1` Visual / Format Distortion** | **9** | (1) Agency headword mismatch between in-text `(สำนักงานคณะกรรมการการอาชีวศึกษา. ...)` vs Bib `คณะกรรมการการอาชีวศึกษา, สำนักงาน.`; (2) Inconsistent `:` spacing + missing publication year on 6 English web entries cited as `(2026)` + trailing `.` appended to URLs; (3) Appendix ค (P56) lacks `type: "code"` pytest output & structured `ตารางที่ 12` and wraps `test_ui_suite.\npy`; (4) Primary table top-border visual dropout at `1.5x` render on P51 & P54 (`SPVCTableCaption` `0 pt` `space_after` + `sz=6` border); (5) `Q08_APPENDIX_DIVIDER` (`include_appendix_divider`) not implemented in generator/schema; (6) `ตารางที่ 10` splits inefficiently across 3 half-empty pages (`41.6%` / `46.1%` whitespace) with ugly `_` identifier wraps; (7) Author Bio (P57) label column too narrow (`1.45 in`), nearly colliding `ชื่อ-สกุล (ภาษาอังกฤษ)` with `Mr. ...`; (8) Author Bio `compact_multi` crushes heading/author gaps (`8 pt` / `6 pt`) and shrinks font to `15 pt` despite `2.48 in` bottom space; (9) Author Bio omits email, postal codes, formal `ตำบล/อำเภอ/จังหวัด`, and distinct project roles. |
| **`P2` Polish** | **6** | (1) Sparse trailing Bib page P50 (`65.0%` whitespace, 9 lines); (2) Jagged URL breaks (`index.\nphp`); (3) 7-day access-date mismatch (TH `27 พ.ย. 2569` vs EN `Nov 20, 2026`) & superfluous city/publisher on EN #10 journal; (4) Appendix opening blank lines (1 vs 2) & stale cached `'PAGE 30'` in unused default headers of Sect 17–18; (5) Author photos (`ภัคพล.jpg`, `พงศ์พัฒน์.jpg`) have baked-in light-gray scan borders & unequal rendered heights (`1.228"` vs `1.266"`); (6) Author Bio multi-line education lacks clear visual bullet/year separation. |

### Verified Passing Controls (Baseline Strengths)
- **Strict Portrait A4 & Margins**: All 5 Back Matter sections (`Sect 14–18`) use exact Portrait A4 (`11906 × 16838 dxa`, `w:code="9"`), Left `1.50 in` (`2160 dxa`), Right/Bottom `1.00 in` (`1440 dxa`), Header distance `1.00 in` (`1440 dxa`), and `2.00 in` opening top margin (`1.50 in` + `720 dxa` spacer → PDF `L0 top = 2.056–2.128 in`).
- **Opening-Page Number Suppression & TOC/LOT Parity**: `titlePg=True` cleanly hides page numbers on P48 (p. 38), P51 (p. 41), P54 (p. 44), P56 (p. 46), and P57 (p. 47) while displaying Arabic `39, 40, 42, 43, 45` on continuation pages. Cached TOC (`38, 41, 44, 46, 47`) and LOT (`ตารางที่ 10 → 41`, `ตารางที่ 11 → 44`) match 100%, with `(ต่อ)` captions properly excluded from LOT.
- **Bibliography Alignment, Hanging Indent, Sorting & Repeat Rule**: All 19 entries use `LEFT` alignment (never `thaiDistribute`), exact `0.50 in` (`720 dxa`) hanging indent (PDF line 1 `x=1.507 in`, wrapped lines `x=2.007 in`), continuous Thai-before-English sorting without category headers (OVEC p. 82 rule 3), valid Royal Institute Thai order (`ค → ณ → บ → พร → พั → วร → วิ → ส`) + English A–Z (`C → F → I → N → O → Pytest → Python → So → SQ → Su`), and `_______.` repeated-author rule on TH #2 (`2563 ก.` / `2563 ข.`).
- **Author Photos Confirmed Rendered**: Both `ภัคพล.jpg` (`word/media/image17.jpg`, `1183×1383 px`) and `พงศ์พัฒน์.jpg` (`word/media/image18.jpg`, `1165×1405 px`) are visibly embedded and unclipped on P57.
- **Zero Forbidden Symbols**: Appendix ข questionnaire uses `/` instead of `✓`/`☐`.
- **1:1 Bidirectional Citation Coverage**: All 19 bibliography entries are cited in Chapters 1–3, and all in-text citations map to an entry.

---

## 2. Quantitative OOXML & Rendered PDF Measurements (P48–P57)

| PDF Page | Arabic No. | Section (DOCX) | Opening Heading / Content | Top Y (`L0`) | Left / Right Margin | Bottom Margin (WS%) | Lines / Chars | Images | Header Token |
| :---: | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **P48** | 38 (hidden) | Sect 14 (`titlePg=T`) | `บรรณานุกรม` (+2 blank lines, TH #1–#7) | `2.126 in` | `1.50"` / `0.95"` | `1.73"` (`14.7%`) | 26 / 1,584 | 0 | `[]` |
| **P49** | 39 | Sect 14 (cont.) | TH #8–#9, EN #1–#8 | `1.537 in` | `1.50"` / `1.00"` | `1.68"` (`14.4%`) | 29 / 1,907 | 0 | `['39']` |
| **P50** | 40 | Sect 14 (cont.) | EN #9–#10 (`SQLite`, `Suwarno`) | `1.578 in` | `1.51"` / `1.14"` | **`7.60"` (`65.0%`)** | **9** / 560 | 0 | `['40']` |
| **P51** | 41 (hidden) | Sect 15 (`titlePg=T`) | `ภาคผนวก ก` + `ตารางที่ 10` (rows 1–4) | `2.128 in` | `1.50"` / `0.95"` | `2.18"` (`18.7%`) | 25 / 1,114 | 0 | `[]` |
| **P52** | 42 | Sect 15 (cont.) | `ตารางที่ 10 (ต่อ)` (rows 5–8) | `1.517 in` | `1.51"` / `1.04"` | **`4.87"` (`41.6%`)** | 20 / 845 | 0 | `['42']` |
| **P53** | 43 | Sect 15 (cont.) | `ตารางที่ 10 (ต่อ)` (rows 9–11) + `หมายเหตุ:` | `1.517 in` | `1.50"` / `1.13"` | **`5.38"` (`46.1%`)** | 18 / 857 | 0 | `['43']` |
| **P54** | 44 (hidden) | Sect 16 (`titlePg=T`) | `ภาคผนวก ข` + `ตารางที่ 11` (items 1–8) | `2.128 in` | `1.51"` / `0.95"` | `2.08"` (`17.8%`) | 25 / 1,293 | 0 | `[]` |
| **P55** | 45 | Sect 16 (cont.) | `ตารางที่ 11 (ต่อ)` (items 9–16) + `หมายเหตุ:` | `1.517 in` | `1.50"` / `1.15"` | `4.48"` (`38.3%`) | 21 / 1,230 | 0 | `['45']` |
| **P56** | 46 (hidden) | Sect 17 (`titlePg=T`) | `ภาคผนวก ค` (1 para + 4 bullets) | `2.128 in` | `1.50"` / `0.95"` | `3.71"` (`31.8%`) | 19 / 1,112 | 0 | `[]` |
| **P57** | 47 (hidden) | Sect 18 (`titlePg=T`) | `ประวัติผู้จัดทำ` (2 authors + 2 photos) | `2.056 in` | `1.51"` / `2.36"` | `2.48"` (`21.2%`) | 25 / 897 | **2** | `[]` |

---

## 3. Forensic Page-by-Page Audit (P48–P57)

### 3.1 Bibliography (`บรรณานุกรม`) — Pages P48–P50 (Arabic pp. 38–40)

#### Visual & OOXML Observations
- **P48 (`report_p48.png`)**: `บรรณานุกรม` is centered (`20 pt Bold`, `y=2.126 in`) followed by 2 blank paragraphs (`[416]`, `[417]`), first entry at `y=3.008 in`. Displays Thai entries #1–#7. All hanging indents align cleanly at `2.007 in`.
- **P49 (`report_p49.png`)**: Header `39` top-right. Displays Thai entries #8–#9 followed seamlessly (no extra blank line or subheading) by English entries #1–#8 (`CustomTkinter` through `Sommerville, Ian.`).
- **P50 (`report_p50.png`)**: Header `40` top-right. Contains only EN #9 (`SQLite Consortium.`) and EN #10 (`Suwarno...`) — 9 lines total, leaving `65.0%` of the page blank.

#### Entry-by-Entry OVEC pp. 82–83 Audit Matrix (All 19 Entries)

| # | Lang | Entry Headword (Page) | OVEC pp. 82–83 Compliance Status | Specific Defects Found |
| :-: | :-: | :--- | :--- | :--- |
| 1 | TH | `คณะกรรมการการอาชีวศึกษา, สำนักงาน.` (P48) | ⚠️ `P1` Agency parity | Format matches OVEC p. 83 §6.5 (`2563 ก.`), **but** in-text citations in Ch. 1–3 cite `(สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 ก)` under `ส` instead of matching headword `ค`. |
| 2 | TH | `_______.` (P48) | ✅ Pass | Correct 7-char underscore + period (`2563 ข.`), grouped under TH #1. |
| 3 | TH | `ณรงค์ ทารัตน์, วิสุมาลี พรมสวัสดิ์ และธานินทร์ กองลุน.` (P48) | ❌ **`P0` Journal format** | **Article title bold without `“...”`, journal name (`วารสารวิทยาการจัดการ...`) plain** — opposite of OVEC p. 82 §6.1! Trailing `.` attached to URL (`...261073.`); URL wraps awkwardly at `index.\nphp`. |
| 4 | TH | `บุญชม ศรีสะอาด.` (P48) | ✅ Pass | Exact OVEC p. 82 §6.1 book format (`พิมพ์ครั้งที่ 10. กรุงเทพฯ : สุวีริยาสาส์น, 2560.`). |
| 5 | TH | `พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562.` (P48) | ✅ Pass | Correct Royal Gazette format (`**ราชกิจจานุเบกษา.** เล่ม 136 ตอนที่ 69 ก (27 พฤษภาคม 2562) : 52-95.`). |
| 6 | TH | `พัชราพร ด่านธนธรณ์ และนันทวรรณ ชาญวิชา.` (P48) | ❌ **`P0` Journal format** | **Article title bold without `“...”`, journal name (`วารสารวิชาการ ปขมท.`) plain.** Trailing `.` attached to URL (`...2613.`); wraps at `index.\nphp`. |
| 7 | TH | `วรยุทธ วงศ์ประเสริฐ, นัฎจรี เจริญสุข และชูศักดิ์ เอกเพชร.` (P48) | ❌ **`P0` Journal format** | **Article title bold without `“...”`, journal name (`วารสาร มจร อุบลปริทรรศน์.`) plain.** Trailing `.` attached to URL (`...261905.`). |
| 8 | TH | `วิทยาลัยอาชีวศึกษาสุพรรณบุรี.` (P49) | ✅ Pass | Clean institutional monograph (`สุพรรณบุรี : งานการเงินและบัญชี วิทยาลัยอาชีวศึกษาสุพรรณบุรี, 2569.`). |
| 9 | TH | `สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา.` (P49) | ❌ **`P0` Journal format** | **Article title bold without `“...”`, journal name (`วารสารวิชาการ ปขมท.`) plain.** Trailing `.` attached to URL (`...2047.`). |
| 10 | EN | `CustomTkinter.` (P49) | ⚠️ `P1` Year & `:` | Cited in-text as `(CustomTkinter. 2026)` but **no publication year** in entry (only `Accessed: November 20, 2026`); no space before `:` (`CustomTkinter:`, `Available:`, `Accessed:`). |
| 11 | EN | `FPDF2 Development Team.` (P49) | ⚠️ `P1` Year & `:` | Same as EN #1 (missing publication year `2026.`; no space before `:`). |
| 12 | EN | `International Organization for Standardization.` (P49) | ✅ Pass (`P2` minor) | Clean monograph format (`Geneva : ISO, 2023.`). Em-dashes in ISO title match official standard title. |
| 13 | EN | `National Institute of Standards and Technology.` (P49) | ✅ Pass | Clean monograph (`Gaithersburg, MD : U.S. Department of Commerce, 2010.`). |
| 14 | EN | `OpenPyXL Development Team.` (P49) | ⚠️ `P1` Year & `:` | Same as EN #1 (missing publication year `2026.`; no space before `:`). |
| 15 | EN | `Pytest Development Team.` (P49) | ⚠️ `P1` Year & `:` | Same as EN #1 (missing publication year `2026.`; no space before `:`). |
| 16 | EN | `Python Software Foundation.` (P49) | ⚠️ `P1` Year & `:` | Same as EN #1 (missing publication year `2026.`; no space before `:`). |
| 17 | EN | `Sommerville, Ian.` (P49) | ✅ Pass | Exact OVEC p. 83 §6.1 English book format (`10th ed. Boston : Pearson Education, 2016.`). |
| 18 | EN | `SQLite Consortium.` (P50) | ⚠️ `P1` Year & `:` | Same as EN #1 (missing publication year `2026.`; no space before `:`). |
| 19 | EN | `Suwarno, Siahaan, Mangapul, and Lim, Vincent.` (P50) | ❌ **`P0` Author & Journal** | (a) **Improper 2nd/3rd author inversion** (`Lim, Vincent` inverted; ambiguous `Suwarno, Siahaan, Mangapul` — OVEC p. 83 §6.2–6.3 inverts ONLY 1st author); (b) **Article title bold without `“...”`, journal name (`JOIV...`) plain**; (c) **Missing `(Accessed: ...)` date** unlike EN #1,2,5,6,7,9; (d) Trailing `.` on DOI URL; (e) Superfluous `Padang, Indonesia : Politeknik Negeri Padang.` inside journal citation; (f) Mixed colon spacing (`JOIV:` & `Available:` vs `(July 2026) :` & `Indonesia :`). |

#### Concrete Bibliography Fix Specs
- **`generate_spvc_docx.py` (`build_bibliography`, L3685–3726)**:
  1. Extend entry schema to support `entry_type: "journal"` (with `article_title` rendered regular inside Thai/English quotes `“...”` and `journal` rendered **bold** with `w:b`+`w:bCs`) **OR** enable `add_formatted_runs()` inline `**bold**` parsing on `rest` when `title` is quoted (allowing `title: ""` or `article_title: "..."` + `rest: "**วารสาร...** ..."`).
  2. In `add_identifier_zwsp()` / bibliography URL helper, insert `\u200b` **before** `/` rather than after `.` inside URLs so `index.php` never splits as `index.\nphp`.
- **`college_finance_project.yaml` (L749–808)**:
  1. Convert TH #3, #6, #7, #9 and EN #10 to proper OVEC journal syntax: `ผู้แต่ง. “ชื่อบทความ,” **ชื่อวารสาร.** ปีที่ X ฉบับที่ Y (เดือน พ.ศ.) : หน้า. [ออนไลน์]. สืบค้นเมื่อ 27 พฤศจิกายน 2569, จาก <URL>` (no trailing period touching URL).
  2. Fix EN #10 authors to OVEC English multi-author order (1st author inverted only, verify exact author list from DOI `10.62527/joiv.10.4.4749`, e.g., `Suwarno, Mangapul Siahaan, and Vincent Lim.`), remove publisher city from journal citation, and add `(Accessed: November 27, 2026).` to match TH access date.
  3. Add publication/version year (e.g., `2026.`) to the 6 English software-documentation entries (`CustomTkinter.`, `FPDF2...`, `OpenPyXL...`, `Pytest...`, `Python Software Foundation.`, `SQLite Consortium.`) so they match in-text `(Author. 2026)`, and unify ` : ` spacing across all English entries.
  4. Align agency citations: either update Ch. 1–3 in-text citations to `(คณะกรรมการการอาชีวศึกษา, สำนักงาน. 2563 ก)` OR set `Q09_BIB_AGENCY_STYLE = 1` (`สำนักงานคณะกรรมการการอาชีวศึกษา.`, re-sorted under `ส`) so in-text headword matches bibliography headword 1:1.

---

### 3.2 Appendix ก (`ภาคผนวก ก` — Data Dictionary) — Pages P51–P53 (Arabic pp. 41–43)

#### Visual & OOXML Observations
- **P51 (`report_p51.png`)**: `ภาคผนวก ก` (`20 pt Bold`, `y=2.128 in`) + subtitle `พจนานุกรมข้อมูลสรุปของระบบฐานข้อมูลทั้ง 11 ตาราง` (`18 pt Bold`) + 1 blank line (`[440]`) + intro paragraph (`y=3.004 in`) + `ตารางที่ 10` (rows 1–4, `14 pt`, `compact: true`, `grid=[648, 2765, 1872, 3023] = 8308 dxa = 5.769 in`).
- **Visual Defect (`P1` — Top Border Dropout on P51)**: In `report_p51.png`, the top horizontal border of `ตารางที่ 10` row 0 (`ลำดับ | ชื่อตาราง | ...`) visually vanishes at `1.5x` render while vertical borders stick up open-ended. Pixel & OOXML verification proved the border IS present in OOXML (`w:top val="single" sz="6"`) and at `2.0x` PDF render (`y=719`, `mean=0.0`), **but** `SPVCTableCaption` has `space_after=0 pt` directly touching the `0.75 pt` (`sz=6`) hairline border, causing sub-pixel dropout.
- **P52 (`report_p52.png`) & P53 (`report_p53.png`)**: `ตารางที่ 10 (ต่อ)` repeats cleanly at `y=1.517 in` with shaded `tblHeader` row and crisp top border. **However**, `split_at_rows: [4, 4, 3]` wastes `41.6%` (`4.87 in`) at the bottom of P52 and `46.1%` (`5.38 in`) at the bottom of P53!
- **Mid-Identifier Wraps (`P1`)**: Col 3 (`1.30 in`) and Col 4 (`2.10 in`) suffer ugly underscore wraps: `FIXED/PER_\nCREDIT`, `default_\nprice`, `discount_\namount`, `payment_\nstatus`, `curriculum_\nname`, `course_\nname`, `practice_\nhours`, `course_\ncode`. Meanwhile Col 2 (`ชื่อตาราง`, `1.92 in`) has ~`0.40 in` of unused horizontal slack on every row except row 11.

#### Concrete Appendix ก Fix Specs
- **`generate_spvc_docx.py`**:
  1. In `set_table_full_grid_borders()` (L953–974), bump outer border & header top/bottom border from `sz="6"` (`0.75 pt`) to **`sz="8"` (`1.0 pt`)**, AND add `space_after=Pt(4)` (`w:after="80"`) on `SPVC Table Caption` (L3530) and continuation captions (L3545) to eliminate `1.5x`/PDF-viewer top-border dropout.
  2. Add `settings.include_appendix_divider` (`false` default / `true` when `Q08_APPENDIX_DIVIDER = 2`) in `build_appendices()` (L3732) and `apply_user_inputs.py` to emit a centered `ภาคผนวก` divider page (`titlePg=True`, vertically centered at ~45% page height, excluded from or top-level in TOC) when enabled.
- **`college_finance_project.yaml` (L820–826)**:
  1. Rebalance `col_widths_in` from `[0.45, 1.92, 1.30, 2.10]` → **`[0.42, 1.55, 1.45, 2.35]`** (`= 5.77 in`) to cut mid-identifier wraps in Col 3 and Col 4.
  2. Change `split_at_rows: [4, 4, 3]` → **`[5, 6]`** (or `[4, 7]` if needed) so all 11 tables fit cleanly across **2 balanced pages** instead of 3 sparse pages.

---

### 3.3 Appendix ข (`ภาคผนวก ข` — Satisfaction Questionnaire) — Pages P54–P55 (Arabic pp. 44–45)

#### Visual & OOXML Observations
- **P54 (`report_p54.png`)**: `ภาคผนวก ข` + `แบบประเมินความพึงพอใจของผู้ใช้งานระบบ (แบบฟอร์มพร้อมใช้)` + `คำชี้แจง:` paragraph + `ตารางที่ 11` (items 1–8). Same `P1` top-border visual dropout at `1.5x` as P51 (with a stray pixel dot above `ข้อ`).
- **P55 (`report_p55.png`)**: `ตารางที่ 11 (ต่อ)` (items 9–16) + `หมายเหตุ: ข้อเสนอแนะเพิ่มเติม:\n1. ....\n2. ....`, bottom margin `4.48 in` (`38.3%` whitespace).

#### Defects Found (`P0` Critical Academic Usability)
1. **Missing Part 1 (`ตอนที่ 1 ข้อมูลทั่วไปของผู้ตอบแบบประเมิน`)**: No respondent demographic checkboxes (`เพศ`, `สถานภาพ/บทบาทการใช้งาน`, `อายุงาน/ระดับชั้น`), making the printed form unusable for collecting the demographic breakdown required in Ch. 3 & Ch. 4.
2. **Missing Part 2 Structure, Merged `ระดับความพึงพอใจ` Super-Header & Official Domain Rows**:
   - Column headers `5 | 4 | 3 | 2 | 1` lack a merged super-header row (`header_rows`: Row 1 `ข้อ (rowspan=2)` | `รายการประเมิน (rowspan=2)` | `ระดับความพึงพอใจ (colspan=5)`; Row 2 `5 | 4 | 3 | 2 | 1` — note `generate_spvc_docx.py` L3469 **already supports `header_rows`!**).
   - Every row redundantly prefixes abbreviated domain labels (`ด้านที่ 1 ฟังก์ชัน:`, `ด้านที่ 2 UI/UX:`, `ด้านที่ 3 ประสิทธิภาพ/เอกสาร:`, `ด้านที่ 4 ความปลอดภัย:`) that contradict the official full domain names in Ch. 4 Table 8 (`ด้านความถูกต้องและความครบถ้วนของฟังก์ชันการทำงาน`, `ด้านความสะดวกและความง่ายต่อการใช้งาน (UI/UX)`, `ด้านประสิทธิภาพ ความรวดเร็ว และรูปแบบเอกสารส่งออก`, `ด้านความมั่นคงปลอดภัยและการสำรองข้อมูล`). Using 4 merged bold shaded domain-group sub-rows (`colspan: 7`, `shading: "F2F4F8"`, `bold: true`) makes the questionnaire vastly cleaner and 100% consistent with Table 8!
3. **Part 3 Open-Ended Suggestions Buried in `หมายเหตุ:`**: Rendering `หมายเหตุ: ข้อเสนอแนะเพิ่มเติม:` inside the `14 pt` table footnote with 2 partial dotted lines breaks standard Thai questionnaire layout. Must be a standalone bold `ตอนที่ 3 ข้อเสนอแนะเพิ่มเติม` paragraph (`16 pt`) with 3–4 full-width writing lines (`5.77 in`).
4. **Draft Parenthetical in Heading**: Remove `(แบบฟอร์มพร้อมใช้)` from `appendices[1].title` (also cleans up TOC `[146]`).

#### Concrete Appendix ข Fix Specs
- **`college_finance_project.yaml` (L842–879)**:
  1. Rename title to `"แบบประเมินความพึงพอใจของผู้ใช้งานระบบ"`.
  2. Add `ตอนที่ 1 ข้อมูลทั่วไปของผู้ตอบแบบประเมิน` (using plain ASCII `[ ]` checkboxes, NEVER `☐`).
  3. Add `ตอนที่ 2 แบบประเมินความพึงพอใจของผู้ใช้งานระบบ` + Likert legend (`5 = มากที่สุด ... 1 = น้อยที่สุด`, matching บุญชม ศรีสะอาด 2560).
  4. Upgrade `ตารางที่ 11` to use `header_rows` (2-row merged header with `ระดับความพึงพอใจ` spanning `5–1`) and 4 merged domain-group rows matching Ch. 4 Table 8 verbatim; remove `note:` from `ตารางที่ 11`.
  5. Add standalone `ตอนที่ 3 ข้อเสนอแนะเพิ่มเติม` block below `ตารางที่ 11` with 3–4 full-width dotted lines.

---

### 3.4 Appendix ค (`ภาคผนวก ค` — Pytest & Benchmark Summary) — Page P56 (Arabic p. 46)

#### Visual & OOXML Observations
- **P56 (`report_p56.png`)**: `ภาคผนวก ค` + `สรุปผลการทดสอบระบบอัตโนมัติด้วย Pytest และการทดสอบประสิทธิภาพ` + 1 intro paragraph + 4 bullet paragraphs (`[464]–[467]`, `left=1080 dxa`, `hanging=360 dxa`, `LEFT`).
- **Defects (`P1`)**:
  1. **No structured evidence table (`ตารางที่ 12`)**: Dumping all 8 test files into a single comma-separated bullet (`test_core_suite.py (35/35), ...`) forces readers to scan dense inline prose and causes an ugly mid-filename wrap `test_ui_suite.\npy (40/40)`!
  2. **No `type: "code"` console block**: `generate_spvc_docx.py` already supports shaded monospace `type: "code"` blocks (`Consolas 12–13 pt`, `keep_together`), yet `lint_spvc_input.py` stats show `code_blocks: 0` across the entire report! Including the real `pytest tests/ -p no:cacheprovider -v --tb=short` summary output block makes Appendix ค verifiable engineering evidence.
  3. **Underfilled page**: Leaves `3.71 in` (`31.8%` reported, ~45% visually) empty.
  4. **Stale cached page number in `header29.xml` (`P2`)**: Default header caches `'PAGE 30'` (invisible on 1-page Sect 17 due to `titlePg=True`, but should be cleared/updated if Appendix ค expands to 2 pages).

#### Concrete Appendix ค Fix Specs
- **`college_finance_project.yaml` (L881–893)**:
  1. Add `type: "code"` block (`language: "text"`, `caption: "ตัวอย่างผลลัพธ์การรันชุดทดสอบอัตโนมัติ Pytest 8.3.4"`) showing the actual command and `174 passed in 66.00s` console summary.
  2. Add `ตารางที่ 12` (`สรุปผลการทดสอบระบบอัตโนมัติรายโมดูลด้วย Pytest 8.3.4 (8 ชุดทดสอบ 174 กรณี)`) with columns `ลำดับ | ชื่อไฟล์ชุดทดสอบ | ขอบเขตการทดสอบ | จำนวนกรณี | ผ่าน | ผลลัพธ์` + bold summary row (`รวมทั้งหมด | 174 | 174 | ผ่าน 100.00%`).
  3. Add compact benchmark summary (3-run average table or concise bullet block: SQLite WAL `34.09 ms`, PDF 30 pages `244.09 ms`, total `278.19 ms` / `9.27 ms/ฉบับ`, SHA-256 Hash Chain `100%`).

---

### 3.5 Author Biography (`ประวัติผู้จัดทำ`) — Page P57 (Arabic p. 47)

#### Visual & OOXML Observations
- **P57 (`report_p57.png`)**: Centered `ประวัติผู้จัดทำ` (`20 pt Bold`, `y=2.056 in`), followed by `ผู้จัดทำคนที่ 1` (8-row borderless 3-column table `[473]`, `grid=[2088, 4493, 1728] = 8309 dxa = 5.770 in`, photo `ภัคพล.jpg` rendered `1.050" × 1.228"` top-right) and `ผู้จัดทำคนที่ 2` (8-row table `[476]`, photo `พงศ์พัฒน์.jpg` rendered `1.050" × 1.266"` top-right). Both fit cleanly on 1 page with `2.48 in` (`21.2%`) bottom whitespace and zero clipping.

#### Defects Found (`P1` Visual/Data + `P2` Photo Polish)
1. **`[P1]` Label Column Collision (`1.45 in` too narrow)**: On both authors, `ชื่อ-สกุล (ภาษาอังกฤษ)` fills virtually 100% of Col 0 (`2088 dxa = 1.45 in`), leaving only ~1 mm before `Mr. Phakkaphon Kaeokhiao` / `Mr. Pongpat Kaewmoonsiri`.
2. **`[P1]` Over-Aggressive `compact_multi` Crushes Spacing & Shrinks Font Unnecessarily**: Because `est_lines >= 16` (`L3792`), the generator sets `blank_lines_after=0` + `8 pt` spacer below `ประวัติผู้จัดทำ`, `6 pt` spacer before `ผู้จัดทำคนที่ 2`, `pad_v=4 dxa`, and `bio_sz=15 pt` (`L3802`), producing a cramped top half while leaving **`2.48 in` unused at the bottom**!
3. **`[P1]` Incomplete / Informal Bio Fields**:
   - Missing email address in `ช่องทางติดต่อ` (phone number only).
   - Addresses use informal abbreviations (`ต.ย่านยาว อ.สามชุก จ.สุพรรณบุรี`, `ต.สนามชัย อ.เมือง จ.สุพรรณบุรี`) and **omit postal codes** (`72130`, `72000`).
   - `บทบาทในโครงงาน` is identically generic (`ผู้จัดทำโครงงาน`) for both authors.
4. **`[P2]` Photo Scan Borders & Unequal Height**: Both `ภัคพล.jpg` (`ratio=0.855`) and `พงศ์พัฒน์.jpg` (`ratio=0.829`) have thick light-gray outer scan margins baked into the JPEG files and render at slightly different heights (`1.228 in` vs `1.266 in`).
5. **`[P2]` Education Lines Lack Visual Separation**: Multi-line education entries (`ระดับ ปวช. ...` and `กำลังศึกษาระดับ ปวส.2/1 ...`) share identical flush-left alignment with wrapped continuation lines, making the boundary between the 2 credentials slightly indistinct.

#### Concrete Author Biography Fix Specs
- **`generate_spvc_docx.py` (`build_author_biography`, L3792–3874)**:
  1. Widen Col 0 from `1.45 in` → **`1.62 in`**, Col 1 `3.12 in` → **`2.95 in`**, keep Col 2 **`1.20 in`** (`[1.62, 2.95, 1.20] = 5.77 in`), and increase cell left/right margin from `25 dxa` → **`40 dxa`**.
  2. Relax `compact_multi`: trigger `bio_sz = 15.0` only when `est_lines >= 26` (keep `16 pt` for standard 2-author bios!), keep **`blank_lines_after=1`** (`~18–20 pt`) below `ประวัติผู้จัดทำ`, and use **`14 pt`–`18 pt` spacer** between Author 1 and Author 2 so vertical rhythm matches the rest of the report while still fitting comfortably on 1 page.
  3. Render `education` list items with clean hanging/bullet prefix (`- ` or `• `) when `len(edu_list) > 1` so wrapped lines are visually distinct from new items.
- **Author Photos & `college_finance_project.yaml` (L47–70)**:
  1. Crop `ภัคพล.jpg` and `พงศ์พัฒน์.jpg` tightly to remove baked-in light-gray borders and standardize both to `3:4` aspect ratio (e.g., `450 × 600 px` or `900 × 1200 px`) so both render at identical `1.00 in × 1.33 in` dimensions.
  2. Complete `metadata.authors[].bio`: add email addresses (`อีเมล / เบอร์โทร`), spell out full Thai addresses with postal codes (`231/4 หมู่ 1 ตำบลย่านยาว อำเภอสามชุก จังหวัดสุพรรณบุรี 72130` and `52/6 หมู่ 5 ตำบลสนามชัย อำเภอเมืองสุพรรณบุรี จังหวัดสุพรรณบุรี 72000`), and distinguish `role` (e.g., `หัวหน้ากลุ่มผู้จัดทำโครงงาน` / `ผู้จัดทำโครงงาน`).

---

## 4. Prioritized Remediation Roadmap

| Priority | Target File(s) | Action | Fixes Defect(s) |
| :---: | :--- | :--- | :--- |
| **1 (P0)** | `generate_spvc_docx.py` + `college_finance_project.yaml` | Add journal bibliography formatting (`“article title,” **Journal Name.**`) & fix EN #10 authors + `(Accessed: ...)` date. | Bib P0-1, P0-2 |
| **2 (P0)** | `college_finance_project.yaml` | Rebuild Appendix ข into formal 3-part questionnaire (Part 1 demographics, Part 2 2-row `header_rows` + 4 official domain group rows matching Table 8, Part 3 standalone open-ended lines); remove `(แบบฟอร์มพร้อมใช้)`. | App ข P0-3 |
| **3 (P1)** | `generate_spvc_docx.py` | Bump `full_grid` outer/header borders to `sz=8` + add `space_after=4 pt` on table captions; implement `settings.include_appendix_divider`; widen Author Bio Col 0 to `1.62 in` & relax `compact_multi` thresholds. | Table P1-4, App P1-5, Bio P1-7, P1-8 |
| **4 (P1)** | `college_finance_project.yaml` | Align OVEC agency in-text/bib headword; add `2026.` & uniform ` : ` to 6 EN web entries; remove trailing `.` on URLs; optimize `ตารางที่ 10` widths `[0.42, 1.55, 1.45, 2.35]` & `split_at_rows: [5, 6]`; add `type: "code"` + `ตารางที่ 12` to Appendix ค; complete Bio emails, full addresses + postal codes, and roles. | Bib P1-1, P1-2, App ก P1-6, App ค P1-3, Bio P1-9 |
| **5 (P2)** | `02_author_photos/*.jpg` + `generate_spvc_docx.py` | Crop gray borders on both author photos to uniform `3:4`; refine URL `\u200b` breaks before `/`; unify TH/EN access date; add bullet separation to multi-line Bio education. | P2-1..6 |
