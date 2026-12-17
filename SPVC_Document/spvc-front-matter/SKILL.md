---
name: spvc-front-matter
description: >-
  Authors, formats, and audits the complete Front Matter (ส่วนหน้า: ปกนอก, ปกใน,
  ใบรับรอง/หน้าอนุมัติ, บทคัดย่อ TH, Abstract EN, กิตติกรรมประกาศ, สารบัญ,
  สารบัญตาราง, สารบัญภาพ) of SPVC / OVEC Thai vocational graduation project
  reports (โครงงานพัฒนาสมรรถนะวิชาชีพ ระดับ ปวช./ปวส.). Enforces exact A4
  margins, OVEC vs SPVC switches, TH/EN metadata parity, wet-signature room,
  OOXML TOC/LOT/LOF styles, dot-leader right indents, continuation headers,
  and programmatic + visual QA checks.
---

# SPVC / OVEC Front Matter Skill (`spvc-front-matter`)

Standalone specification for authoring, generating, and verifying **all 9 Front Matter (ส่วนหน้า)** parts of Thai vocational graduation project reports conforming to both the **OVEC National Manual** (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–83) and **SPVC ปวส. full research-report standards**.

---

## 1. Global Page & Typography Contract (Applies to All 9 Parts)

- **Paper:** Strict Portrait ISO A4 (`210 × 297 mm` / `8.268 × 11.693 in` / `11906 × 16838 dxa`, `w:code="9"`, `w:orient="portrait"`), white bond `>= 80 gsm`, single-sided black ink (`#000000`; full-color college emblem permitted on Outer Cover).
- **Margins:** Top **`1.5 in`** (`2160 dxa`; **`2.0 in`** on opening headings via a `0.50 in` / `720 dxa` exact top spacer), Left **`1.5 in`** (`2160 dxa`, binding allowance), Right **`1.0 in`** (`1440 dxa`), Bottom **`1.0 in`** (`1440 dxa`). Printable content width = **`5.77 in`** (`8308 dxa`).
- **Header / Footer Distance:** Header **`1.0 in`** (`1440 dxa`) from top edge; Footer **`0.5 in`** (`720 dxa`, always empty).
- **Font Lock:** Lock all 4 OOXML slots (`w:ascii`, `w:hAnsi`, `w:cs`, `w:eastAsia`) + `w:sz`/`w:szCs` + `w:b`/`w:bCs` + `w:lang w:val="en-US" w:bidi="th-TH"`, stripping all `*Theme` attributes:
  - SPVC Default: **`TH Sarabun New 16 pt`** (Opening titles `20 pt` bold; Cover EN title `18 pt` bold).
  - OVEC Strict: `Angsana New` or `Cordia New 16 pt`.
- **Spacing:** Global Word `No Spacing` (`space_before=0`, `space_after=0`, `line=240 auto` single spacing) on body/tables; **`exact 19.5 pt` (`390 dxa`)** on `TOC 1..3` & LOT/LOF styles only to prevent sparse multi-page spillover without clipping Thai diacritics.

---

## 2. OVEC Manual vs. SPVC Default Option Switches

Confirm these 5 switches with the project advisor in Stage 1 and lock them explicitly in YAML `settings`:

| Rule Area | SPVC ปวส. Default | Official OVEC Manual (pp. 78–83) | YAML Switch (`settings.*`) |
| --- | --- | --- | --- |
| **Front-Matter Page Numbers** | Thai letters `ก, ข, ค, ง, จ, ฉ, ช, ซ` top-right at `1.0"` starting on Approval/Abstract | Unnumbered throughout front matter (p. 80 rule 1) | `front_matter_page_numbers: "thaiLetters"` \| `"none"` |
| **Optional Front Pages** | Include Approval (`ก`), Abstract EN (`ค`), Acknowledgement (`ง`) → **9 parts** | Omit all three (p. 78 baseline) → **6 parts** | `include_approval_page`, `include_english_abstract`, `include_acknowledgement` (`true` \| `false`) |
| **Font Family** | `TH Sarabun New 16 pt` | `Angsana New` or `Cordia New 16 pt` (p. 79 rule 1) | `font_name: "TH Sarabun New"` \| `"Angsana New"` \| `"Cordia New"` |
| **LOT Table Prefix** | `ตารางที่` (`ตารางที่ 1 .. N`) | `ตาราง` (`ตาราง 1 .. N`, p. 81 rule 2) | `table_prefix: "ตารางที่"` \| `"ตาราง"` |
| **TOC Heading Numbering** | Numbered (`1.1`–`5.3`, `1.4.1`–`5.3.2`) | Unnumbered major headings (p. 80 rule 2) | `heading_style: "numbered"` \| `"unnumbered"` |

---

## 3. Exact Per-Page Format Specifications (Parts 1–9)

### Part 1: ปกนอก (Outer Cover) — Section 1
- **Page Number:** None (unnumbered; empty `header`/`footer`, `titlePg=false`). **1-page hard ceiling.**
- **Vertical Layout (Top → Bottom, all centered within `5.77 in` printable width):**
  1. **College Emblem (`logo_path`):** Centered at `y = 1.50 in`, height **`1.35 in`** (max width `2.20 in`, aspect-ratio preserved). Source raster MUST be **`>= 600 × 600 px`** (`>= 300 DPI` at print size; transparent or pure-white background). If absent, draw a `1.5 × 1.4 in` subtle bordered placeholder box (`#F8F9FA`). Follow with `1` blank line.
  2. **Thai Project Title (`20 pt` bold):** Centered, clean Thai word-wrap (inverted-triangle balance preferred if `>= 2` lines). Follow with `1` blank line.
  3. **English Project Title (`18 pt` bold, optional):** Centered. **Never split a parenthetical system name across lines** (e.g., never strand `(SPVC` at line end); use explicit `project_title_en_lines` for balanced 2–3 line breaks. Follow with `2` blank lines.
  4. **Author Block:** `โดย` (`16 pt`, regular or matching author weight) → `1` blank line → Author full names with Thai honorifics (`นาย`/`นางสาว`), 1 per line (`16 pt`, **no student IDs on Outer Cover**). Follow with `3–4` blank lines so the bottom block rests cleanly at `y ≈ 10.0–10.3 in` (`bottom_gap ≈ 1.4–1.7 in`).
  5. **Institutional Submission Block (`16 pt`, centered, explicit separate lines — never rely on accidental wrapping):**
     - `รายงานโครงงานพัฒนาสมรรถนะวิชาชีพนี้เป็นส่วนหนึ่งของการศึกษา`
     - `รายวิชา <course_code_th>`
     - `<level_th>` (e.g., `ประกาศนียบัตรวิชาชีพชั้นสูง (ปวส.)`)
     - `<department_th>` (e.g., `สาขาวิชาเทคโนโลยีสารสนเทศ สาขางานคอมพิวเตอร์โปรแกรมเมอร์`)
     - **`<college_name_th>`** (bold)
     - `<office_th>` (`สำนักงานคณะกรรมการการอาชีวศึกษา กระทรวงศึกษาธิการ`)
     - **`<semester_th> <academic_year_th>`** (bold; guard against duplicate `ภาคเรียนที่`/`ปีการศึกษา`)
- **Binding Note:** Left margin `1.5 in` intentionally compensates for `~0.5 in` binding spine so the visible bound front cover is visually centered. Only switch to symmetric `L=1.0"/R=1.0"` if a print shop explicitly requests an uncompensated board file.

### Part 2: ปกใน / ปกรอง (Inside Cover) — Section 2
- **Page Number:** None (unnumbered). **1-page hard ceiling.**
- **Differences from Outer Cover:**
  1. **No college emblem** — start with `2` blank lines (`y ≈ 2.1 in`) above the Thai title.
  2. **Authors + Student IDs:** When there are `>= 2` authors, render in a **centered borderless 2-column table** (Col 1: `name_th` left-aligned; Col 2: `รหัสนักศึกษา <student_id>` left-aligned) so both names and IDs form crisp vertical columns (never concatenate with spaces in centered paragraphs).
  3. **Advisor Block (`2` blank lines below authors):** Bold header **`ครูที่ปรึกษาโครงงาน`** (`16 pt` bold) → advisor name(s) (`16 pt` regular). **Suppress parenthetical `(<role>)`** when `role` equals `"ครูที่ปรึกษาโครงงาน"` or when there is only 1 advisor; only append `(<role>)` for distinct secondary roles (e.g., `(ครูที่ปรึกษาร่วม)`, `(ครูประจำวิชาโครงงาน)`). **Never leave `(ถ้ามี)`.**
  4. **Institutional Block:** Identical to Outer Cover (`2` blank lines below advisor block).

### Part 3: ใบรับรองโครงงานพัฒนาสมรรถนะวิชาชีพ (Approval Page) — Section 3 *(Optional under OVEC)*
- **Page Number:** First Thai-numbered page **`ก`** (`pgNumType fmt="thaiLetters" start="1"`, top-right at `1.0"`), or unnumbered if `front_matter_page_numbers: "none"`. **1-page hard ceiling.**
- **Opening Heading:** Use `add_opening_heading` (`20 pt` bold, centered at **`y = 2.00 in`** via `0.5 in` top spacer, **`Heading 1`** so **`ใบรับรองโครงงานพัฒนาสมรรถนะวิชาชีพ ...... ก`** appears in TOC!) + `1` blank line below.
- **Metadata Table (Borderless 2-col, `5.77 in`, `[1.55, 4.22]`, `15–16 pt`):**
  - `หัวข้อโครงงาน` | `<project_title_th>`
  - `ชื่อผู้จัดทำ` | Authors stacked 1 per line (optionally with student IDs)
  - `ระดับชั้น / สาขาวิชา` | `<level_th> <department_th>`
  - `ครูที่ปรึกษาโครงงาน` | Advisor(s) stacked 1 per line
  - `สถานศึกษา` | `<college_name_th>`
  - `ภาคเรียน / ปีการศึกษา` | `<semester_th> <academic_year_th>` *(NEVER label `ปีการศึกษา` with value `ภาคเรียนที่ 2 ปีการศึกษา 2569`!)*
- **Approval Statement:** `1` blank line above → **single continuous paragraph** (`16 pt`, `firstLine=0.5"`, `thaiDistribute`, NO forced `\n`):
  > คณะกรรมการสอบโครงงานพัฒนาสมรรถนะวิชาชีพ ได้พิจารณาและเห็นชอบรายงานโครงงานฉบับนี้ เพื่อเป็นส่วนหนึ่งของการศึกษาตามหลักสูตรแล้ว
- **Committee & Approver Signature Blocks (OVEC p. 83 Wet-Signature Mandate):**
  - `1` blank line → bold centered **`คณะกรรมการสอบโครงงาน`** (`16 pt`, `keep_with_next`).
  - **Mandatory wet-signature clearance:** Insert **`24–30 pt` (`0.33–0.42 in` / ~9–11 mm)** of vertical whitespace **above every `ลงชื่อ...` row** so committee members can sign in wet ink without overwriting the bold heading!
  - Use 3-row borderless signature tables (`Row 0: ลงชื่อ...`, `Row 1: (<full_name>)`, `Row 2: <role>`, centered, `cantSplit`, `keep_with_next` on rows 0–1) so role titles stay horizontally aligned even if a name wraps.
  - Keep font sizes uniform across the page (`15–16 pt` — avoid shrinking to `14.0 pt` or mixing 4 different sizes). Keep committee role labels concise (e.g., `กรรมการและเลขานุการ`, not `กรรมการและเลขานุการ (ครูที่ปรึกษาโครงงาน)` which wraps to an orphan word).
  - `1` blank line → bold centered **`ผู้อนุมัติ`** → `24–30 pt` wet-signature clearance → 2-column borderless signature table (`หัวหน้าแผนกวิชา` | `ผู้อำนวยการ<college_name_th>`).
  - `10–12 pt` spacer → centered `วันที่อนุมัติ  <approval_date_th>` (`15–16 pt`; verify B.E. year matches actual defense month — e.g., Term 2/2569 defense in Feb is **พ.ศ. 2570**, not `2569`!).

### Part 4: บทคัดย่อ (Thai Abstract) — Section 4
- **Page Number:** **`ข`** (continuous `thaiLetters`), or unnumbered (`"none"`). **1-page hard ceiling.**
- **Opening Heading:** **`บทคัดย่อ`**, `20 pt` bold, centered at **`y = 2.00 in`**, `Heading 1` (in TOC), `1` blank line below.
- **Metadata Header Table (Borderless 2-col, `5.77 in`, `[1.30, 4.47]`, `16 pt`, `top/bottom=8–10 dxa`):**
  - Must have **6 rows matching Abstract EN 1:1** with zero duplicated prefixes:
    1. `ชื่อโครงงาน` | `<project_title_th>`
    2. `ผู้จัดทำ` | Author names (comma-separated or stacked)
    3. `ครูที่ปรึกษา` | Advisor name(s)
    4. `สาขาวิชา` | `<department_th>` stripped of leading `"สาขาวิชา"`
    5. `สถานศึกษา` | `<college_name_th>`
    6. `ปีการศึกษา` | `<academic_year_th>` stripped of leading `"ปีการศึกษา"` (e.g., `2569`)
- **Body (`8 pt` spacer above):** 1–2 concise paragraphs (`200–350` words total): (1) objectives, scope/modules, tech stack & security; (2) test/benchmark results & user satisfaction evaluation. `16 pt`, `firstLine=0.50"`, `thaiDistribute`. Per OVEC p. 79 rule 6, use Thai academic terms first with English/symbols in parentheses (e.g., `ค่าเฉลี่ย` / `ส่วนเบี่ยงเบนมาตรฐาน`, not bare `Mean =`).
- **Keywords (`8 pt` spacer above):** Flush-left with dynamic hanging indent matching bold **`คำสำคัญ: `** (`~0.62 in`), 3–5 keywords comma-separated, regular `16 pt`.

### Part 5: Abstract (English Abstract) — Section 5 *(Optional under OVEC)*
- **Page Number:** **`ค`** (continuous `thaiLetters`), or unnumbered (`"none"`). **1-page hard ceiling.**
- **Opening Heading:** **`Abstract`**, `20 pt` bold, centered at **`y = 2.00 in`**, `Heading 1` (in TOC), `1` blank line below.
- **Metadata Header Table (Borderless 2-col, `5.77 in`, `[1.35, 4.42]`, `16 pt`, `top/bottom=6 dxa`):**
  - **Strict 1:1 parity with Thai Abstract (ALL 6 rows required!):**
    1. `Project Title` | `<project_title_en>`
    2. `Authors` (or `Author` if solo) | `<authors[].name_en>`
    3. `Advisor` (or `Advisors`) | `<advisors[].name_en>` *(REQUIRED in YAML!)*
    4. `Department` | `<department_en>` stripped of `"Department of"` *(REQUIRED in YAML!)*
    5. `Institution` | `<college_name_en>`
    6. `Academic Year` | `<academic_year_en>` stripped of `"Academic Year"` (e.g., `2026` = `2569 - 543`)
- **Body (`8 pt` spacer above):** 1–2 paragraphs matching Thai Abstract **fact-for-fact** (no extra claims in EN missing from TH, and vice versa), `16 pt`, `firstLine=0.50"`, `JUSTIFY`. Keep total length compact so 6 metadata rows + 2 paragraphs + Keywords fit with `bottom_gap >= 1.15 in`.
- **Keywords (`8 pt` spacer above):** Hanging indent matching bold **`Keywords: `** (`~0.76 in`), 3–5 English keywords matching Thai keywords 1:1.

### Part 6: กิตติกรรมประกาศ (Acknowledgement) — Section 6 *(Optional under OVEC)*
- **Page Number:** **`ง`** (continuous `thaiLetters`), or unnumbered (`"none"`). **1-page hard ceiling.**
- **Opening Heading:** **`กิตติกรรมประกาศ`**, `20 pt` bold, centered at **`y = 2.00 in`**, `Heading 1` (in TOC), `1` blank line below.
- **Body:** 2–3 concise formal paragraphs (`16 pt`, `firstLine=0.50"`, `thaiDistribute`): (1) project advisor; (2) college director, department head, finance staff, IOC experts, family & peers; (3) hope that the work benefits the college and future researchers.
- **Sign-Off:** `2` blank lines below final paragraph → right-aligned `16 pt` regular:
  - Solo (`len(authors) == 1`): **`ผู้จัดทำ`**
  - Group (`len(authors) >= 2`): **`คณะผู้จัดทำ`**

### Part 7: สารบัญ (Table of Contents) — Section 7
- **Page Number:** **`จ`** (and **`ฉ`** on page 2), `titlePg=True` so Page 1 has page letter only (`first_page_header`) while Page 2+ uses continuation `header`.
- **Page 1 Opening:** **`สารบัญ`**, `20 pt` bold, centered at `y = 2.00 in`, **NOT `Heading 1`** (must never list itself!) + `1` blank line → column header row **`เรื่อง`** (left) + right-tab `5.77 in` **`หน้า`** (right), `16 pt` bold, `keep_with_next` → `6 pt` exact spacer.
- **Page 2+ Continuation Header (`header`):**
  1. Right-aligned `PAGE` field (`16 pt`, stays anchored at `y = 1.00 in`).
  2. Exact `18 pt` (`360 dxa`) spacer (pushes continuation title cleanly to `y >= 1.50 in` body top margin).
  3. Centered **`สารบัญ (ต่อ)`** (`20 pt` bold).
  4. **Exact `10–12 pt` (`200–240 dxa`) spacer** *(prevents `เรื่อง / หน้า` from colliding underneath `สารบัญ (ต่อ)`!)*.
  5. **`เรื่อง`** + right-tab `5.77 in` **`หน้า`** (`16 pt` bold).
  6. Exact `6 pt` (`120 dxa`) spacer before body entries.
- **Field Code:** `TOC \o "1-3" \h \z \u` (NEVER `\p " "`).
- **Required Entries & Order:** `ใบรับรองโครงงานพัฒนาสมรรถนะวิชาชีพ (ก)` *(if included)* → `บทคัดย่อ (ข)` → `Abstract (ค)` → `กิตติกรรมประกาศ (ง)` → `สารบัญตาราง (ช)` → `สารบัญภาพ (ซ)` → `บทที่ 1..5` + all L1/L2 headings → `บรรณานุกรม` → `ภาคผนวก ก..ค` → `ประวัติผู้จัดทำ`.
- **Built-In Style Spec (`word/styles.xml`, no `w:customStyle="1"`, no `<w:autoRedefine/>`):**
  - Font: `TH Sarabun New 16 pt`, black `#000000`, `before=0`, `after=0`, **`line=390 exact` (`19.5 pt`)**.
  - **Dot-leader tab stop:** right-aligned, `leader="dot"`, `pos="8308"` (`5.77 in`).
  - **Right indent:** **`0.35 in` (`504 dxa`)** on `TOC1..3` so long titles wrap cleanly before the page-number column and NEVER collide with dots/numbers!
  - **Left / Hanging indents (calibrated for `TH Sarabun New 16 pt`):**
    - `TOC1` (`toc 1`): `left=0.55 in` (`792 dxa`), `hanging=0.55 in` (`792 dxa`) → first-line `0.00 in`
    - `TOC2` (`toc 2`): `left=0.50 in` (`720 dxa`), `hanging=0.25 in` (`360 dxa`) → first-line `0.25 in` (wrapped aligns under title after `X.Y `)
    - `TOC3` (`toc 3`): `left=0.85 in` (`1224 dxa`), `hanging=0.35 in` (`504 dxa`) → first-line `0.50 in` (wrapped aligns under title after `X.Y.Z `)

### Part 8: สารบัญตาราง (List of Tables) — Section 8
- **Page Number:** **`ช`** (continuous `thaiLetters`), `titlePg=True` with continuation header **`สารบัญตาราง (ต่อ)`** + **`<table_prefix> / หน้า`** (with `10–12 pt` spacer between title & column header).
- **Page 1 Opening:** **`สารบัญตาราง`** (`Heading 1`, `20 pt` bold, `y = 2.00 in`) → `1` blank line → **`ตารางที่`** (or **`ตาราง`** per `settings.table_prefix`) + right-tab **`หน้า`** (`16 pt` bold) → `6 pt` exact spacer.
- **Field & Style Isolation (CRITICAL):**
  - Avoid `TOC \h \z \t "SPVC Table Caption,1"` writing `TOC1` onto LOT paragraphs (which breaks whenever a user runs `Update Field` in Word!). Instead bind to a dedicated style level (`TOC \h \z \t "SPVC Table Caption,4"` with `TOC4` configured in `styles.xml`) or native Word `SEQ` captions (`TableofFigures`).
  - **Caption hygiene:** Continuous numbering `1..N` including appendix tables; ZERO `ตารางที่ X (ต่อ)` continuation captions; ZERO `[กรอกข้อมูลจริง]` placeholders in table titles!
  - **Hanging indent:** `2` spaces after table number (`ตารางที่ 1  ...` per OVEC p. 81 rule 3); align wrapped line 2 directly under the first character of the title (`0.71 in` for 1-digit `ตารางที่ 1–9`, `0.79 in` for 2-digit `ตารางที่ 10–99`, or tab-aligned at `0.82 in`) + `right_indent = 0.35 in`.

### Part 9: สารบัญภาพ (List of Figures) — Section 9
- **Page Number:** **`ซ`** (continuous `thaiLetters`), `titlePg=True` with continuation header **`สารบัญภาพ (ต่อ)`** + **`ภาพที่ / หน้า`** (with `10–12 pt` spacer).
- **Page 1 Opening:** **`สารบัญภาพ`** (`Heading 1`, `20 pt` bold, `y = 2.00 in`) → `1` blank line → **`ภาพที่`** + right-tab **`หน้า`** (`16 pt` bold) → `6 pt` exact spacer.
- **Field & Style Isolation:** Bind to dedicated `TOC5` (`TOC \h \z \t "SPVC Figure Caption,5"`) or native `SEQ` (`TableofFigures`), with `right_indent = 0.35 in`.
- **Spacing & Hanging Indent:** Match LOT with `2` spaces after figure number (`ภาพที่ 1  ...`), and set dynamic hanging indent (`0.62 in` for 1-digit `ภาพที่ 1–9`, `0.70 in` for 2-digit `ภาพที่ 10–99` — or `0.56 in`/`0.64 in` if 1-space captions are used). Keep captions concise (`<= 68 chars`) so LOF stays cleanly on 1 page.
- **Compact Section Break:** Compact the trailing section-break carrier paragraph at the end of TOC, LOT, and LOF (`line=20 exact` = `1 pt`) so no trailing blank page ever appears before Chapter 1 (`Section 10`, Arabic `start=1`).

---

## 4. Complete Front-Matter YAML Authoring Schema & Template

```yaml
settings:
  font_name: "TH Sarabun New"               # "TH Sarabun New" | "Angsana New" | "Cordia New"
  body_font_size: 16
  chapter_title_size: 20
  chapter_subtitle_size: 18
  front_matter_page_numbers: "thaiLetters"  # "thaiLetters" (ก, ข, ค...) | "none" (OVEC p. 80)
  numbering_style: "continuous"             # "continuous" (1..N incl. appendices) | "by_chapter"
  heading_style: "numbered"                 # "numbered" (SPVC) | "unnumbered" (OVEC p. 80)
  table_prefix: "ตารางที่"                  # "ตารางที่" (SPVC) | "ตาราง" (OVEC p. 81)
  body_alignment: "thai_distribute"
  include_approval_page: true               # SPVC ปวส.: true | OVEC p. 78 minimal: false
  approval_in_toc: true                     # Include ใบรับรองโครงงาน (ก) as Entry 1 in TOC
  include_english_abstract: true            # SPVC ปวส.: true | OVEC p. 78 minimal: false
  include_acknowledgement: true             # SPVC ปวส.: true | OVEC p. 78 minimal: false
  include_toc: true
  include_list_of_tables: true
  include_list_of_figures: true

metadata:
  college_name_th: "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"
  college_name_en: "Suphanburi Vocational College (SPVC)"
  office_th: "สำนักงานคณะกรรมการการอาชีวศึกษา กระทรวงศึกษาธิการ"
  logo_path: "../user_inputs/images/01_college_logo/spvc_logo_600px.png"  # >= 600x600 px (300 DPI)
  document_type_th: "รายงานโครงงานพัฒนาสมรรถนะวิชาชีพ"
  project_title_th: "การพัฒนาระบบออกใบเสร็จรับเงินค่าเทอมแบบเดสก์ท็อป สำหรับงานการเงินและบัญชี วิทยาลัยอาชีวศึกษาสุพรรณบุรี"
  project_title_en: "Development of a Desktop Tuition Receipt Issuing System for the Finance and Accounting Office, Suphanburi Vocational College (SPVC Smart Receipt Desktop System)"
  # Optional explicit balanced lines for Cover / Inside Cover (prevents splitting parenthetical names):
  project_title_en_lines:
    - "Development of a Desktop Tuition Receipt Issuing System"
    - "for the Finance and Accounting Office, Suphanburi Vocational College"
    - "(SPVC Smart Receipt Desktop System)"
  level_th: "ประกาศนียบัตรวิชาชีพชั้นสูง (ปวส.)"
  department_th: "สาขาวิชาเทคโนโลยีสารสนเทศ สาขางานคอมพิวเตอร์โปรแกรมเมอร์"
  department_en: "Information Technology (Computer Programmer)"  # REQUIRED when include_english_abstract: true
  course_code_th: "31903-2016 โครงงานด้านคอมพิวเตอร์โปรแกรมเมอร์"
  semester_th: "ภาคเรียนที่ 2"
  academic_year_th: "ปีการศึกษา 2569"
  academic_year_en: "Academic Year 2026"                         # B.E. - 543
  authors:
    - name_th: "นายภัคพล แก้วเขียว"
      name_en: "Mr. Phakkaphon Kaeokhiao"
      student_id: "68319030001"
      role: "ผู้จัดทำโครงงาน"
    - name_th: "นายพงศ์พัฒน์ แก้วมูลศิริ"
      name_en: "Mr. Pongpat Kaewmoonsiri"
      student_id: "68319030006"
      role: "ผู้จัดทำโครงงาน"
  advisors:
    - role: "ครูที่ปรึกษาโครงงาน"
      name: "นายณัญ กุลรัตน์"
      name_en: "[Fill: Official English Spelling of Advisor]"    # REQUIRED when include_english_abstract: true
  approval:
    committee:
      - {role: "ประธานกรรมการสอบโครงงาน", name: "[กรอกข้อมูลจริง: ชื่อ–นามสกุล ประธานกรรมการ]"}
      - {role: "กรรมการสอบโครงงาน", name: "[กรอกข้อมูลจริง: ชื่อ–นามสกุล กรรมการคนที่ 1]"}
      - {role: "กรรมการและเลขานุการ", name: "นายณัญ กุลรัตน์"}   # Concise role -> 1 clean line!
    department_head: {role: "หัวหน้าแผนกวิชา", name: "[กรอกข้อมูลจริง: ชื่อ–นามสกุล หัวหน้าแผนกวิชา]"}
    director: {role: "ผู้อำนวยการวิทยาลัยอาชีวศึกษาสุพรรณบุรี", name: "[กรอกข้อมูลจริง: ชื่อ–นามสกุล ผู้อำนวยการวิทยาลัยฯ]"}
    approval_date_th: "[กรอกข้อมูลจริง: วันที่ ... เดือน กุมภาพันธ์ พ.ศ. 2570]"

abstract_th:
  paragraphs:
    - "ย่อหน้าที่ 1: วัตถุประสงค์ ขอบเขต 8 โมดูล เครื่องมือพัฒนา และมาตรการความมั่นคงปลอดภัย (สอดคล้อง 1:1 กับ Abstract EN)"
    - "ย่อหน้าที่ 2: ผลทดสอบอัตโนมัติ ผลทดสอบประสิทธิภาพ และผลประเมินความพึงพอใจ (ค่าเฉลี่ย = ..., ส่วนเบี่ยงเบนมาตรฐาน = ...)"
  keywords:
    - "ระบบออกใบเสร็จรับเงินค่าเทอม"
    - "งานการเงินและบัญชี"
    - "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"
    - "ฐานข้อมูลเอสคิวแอลไลต์โหมด WAL"
    - "ลูกโซ่แฮช SHA-256"

abstract_en:
  paragraphs:
    - "Paragraph 1: Objectives, scope/modules, tech stack, and security controls (exact 1:1 factual parity with abstract_th)."
    - "Paragraph 2: Automated test results, batch benchmark, and field satisfaction evaluation (Mean = ..., S.D. = ...)."
  keywords:
    - "Tuition Receipt System"
    - "College Finance Management"
    - "Suphanburi Vocational College"
    - "SQLite WAL"
    - "SHA-256 Hash Chain"

acknowledgement:
  paragraphs:
    - "ย่อหน้าที่ 1: ขอบคุณครูที่ปรึกษาโครงงาน"
    - "ย่อหน้าที่ 2: ขอบคุณผู้บริหาร ครู เจ้าหน้าที่งานการเงิน ผู้ทรงคุณวุฒิ ครอบครัว และเพื่อนร่วมชั้น"
    - "ย่อหน้าที่ 3: ความมุ่งหวังประโยชน์ของโครงงาน"
  sign_off: "คณะผู้จัดทำ"  # "ผู้จัดทำ" (1 author) | "คณะผู้จัดทำ" (2+ authors)
```

---

## 5. Real Pitfalls Caught in Forensic Audit (Never Repeat!)

1. **Approval Page (`ก`) Missing from TOC & Starting at `y = 1.55"`:** Rendering the Approval title as plain `18 pt` text instead of `add_opening_heading(..., include_in_toc=True)` caused page `ก` to disappear from `สารบัญ` and sit `0.51 in` higher than P04–P10.
2. **Unsignable `1.5–2.8 mm` Wet-Signature Clearance:** Placing `_sig_row()` directly beneath `คณะกรรมการสอบโครงงาน` and `ผู้อนุมัติ` left only `0.06"–0.11"` above `ลงชื่อ...` — always inject `24–30 pt` vertical room above every signature line.
3. **English Abstract Silently Dropping `Advisor` & `Department`:** Omitting `metadata.department_en` and `metadata.advisors[].name_en` caused `build_abstract_en()` to silently shrink the metadata table from 6 rows to 4 rows, breaking TH/EN parity.
4. **Redundant Inside-Cover Advisor Role (`ครูที่ปรึกษาโครงงาน` / `ชื่อ (ครูที่ปรึกษาโครงงาน)`):** Always suppress parenthetical `({role})` when it repeats the heading directly above.
5. **Staggered Inside-Cover Author IDs:** Joining `name_th + "   " + student_id` in centered paragraphs misaligns multi-author blocks; always use a centered borderless 2-column table.
6. **Awkward Parenthetical Wrap on Cover EN Title:** Long English titles ending in `(SPVC Smart Receipt Desktop System)` split `(SPVC` onto line 2; use `project_title_en_lines`.
7. **Low-DPI Cover Logo (`200×200 px` = `148 DPI`):** Always audit `logo_path` dimensions before build (`>= 600×600 px` / `>= 300 DPI`).
8. **LOT/LOF Style Hijack (`st=TOC1`) & Static Hanging Indents:** `TOC \t "SPVC Table Caption,1"` emits `TOC1` paragraphs, breaking on Word `Update Field`; furthermore, fixed hanging indents overshoot 1-digit tables (`0.78"` vs `0.71"`) and undershoot 2-digit figures (`0.56"` vs `0.64"`). Always use dedicated style levels + 1-digit/2-digit calibrated indents + `right_indent = 0.35 in` to stop dot-leader collisions.
9. **Cramped Continuation Header (`สารบัญ (ต่อ)` → `เรื่อง / หน้า` = `0.09"`):** Always add a `10–12 pt` spacer between `<Title> (ต่อ)` and column headers.
10. **Placeholders Leaking into LOT Captions & Wrong Defense Year:** Never put `[กรอกข้อมูลจริง]` inside a table/figure caption (it propagates directly into LOT/LOF!), and verify Term 2 defense year (`2569` Term 2 → Feb **`2570`**).

---

## 6. Verification Checklists (Programmatic + Visual)

### A. Programmatic OOXML & PDF Geometry Checklist (Zero-Vision Gate)
Run `lint_spvc_input.py`, `validate_spvc_docx.py --input <docx> --pdf <pdf> --compact`, and `inspect_source_data.py <pdf> --layout --pages 1-10`:
- [ ] All front-matter sections (Sections 1–9) lock Portrait ISO A4 (`11906 × 16838 dxa`, `w:code="9"`, `595.3 × 841.9 pt ± 2.5 pt`) and exact SPVC margins (`T=1.5"`, `L=1.5"`, `R=1.0"`, `B=1.0"`, `header=1.0"`).
- [ ] Sections 1–2 (`Cover`, `Inside Cover`) have empty headers/footers and `pgNumType = None`.
- [ ] Sections 3–9 honor `front_matter_page_numbers` (`thaiLetters` starting `start="1"` on Section 3 → `ก, ข, ค, ง, จ, ฉ, ช, ซ`, OR empty headers if `"none"`).
- [ ] Every opening heading on P03–P10 (`ใบรับรองฯ`, `บทคัดย่อ`, `Abstract`, `กิตติกรรมประกาศ`, `สารบัญ`, `สารบัญตาราง`, `สารบัญภาพ`) starts at `y = 2.00 ± 0.12 in` (`20 pt` bold).
- [ ] 1-page ceiling passes for Cover, Inside Cover, Approval, Abstract TH, Abstract EN, Acknowledgement (`bottom_gap >= 1.00 in`).
- [ ] Logo asset (`logo_path`) passes `inspect_source_data.py`: `>= 600 × 600 px` (`>= 250–300 DPI` at rendered `1.35 in`), non-corrupt, non-blank.
- [ ] Zero duplicated metadata prefixes (`สาขาวิชา สาขาวิชา`, `ปีการศึกษา ปีการศึกษา`, `ภาคเรียนที่ ภาคเรียนที่`) and zero `(ถ้ามี)` markers.
- [ ] P04 TH and P05 EN metadata tables have identical 6-row parity (`Title, Authors, Advisor, Department, Institution, Academic Year`).
- [ ] `TOC1..3` & LOT/LOF styles in `word/styles.xml` lock target font (`16 pt`, `0/0`, `exact 19.5 pt`, `right_indent=0.35"`, dot-leader at `5.77"`), zero `autoRedefine`, `<w:updateFields w:val="true"/>` present, zero `Angsana`/`Cambria`/`SegoeUISymbol` leaks.
- [ ] **0 TOC/LOT/LOF page-number mismatches** against actual PDF pages; 0 broken fields (`Error!`, `??`); 0 `(ต่อ)` captions leaked into LOT; 0 `[กรอกข้อมูลจริง]` leaked into LOT/LOF.
- [ ] `validation_report.json` `pdf_pages` equals the actual exported PDF page count (never stale).

### B. Human Visual Preview Checklist (Opt-In Rendered Pages P01–P10)
- [ ] **P01 Cover:** Crisp high-DPI crest; balanced TH/EN title lines (no broken parentheticals); clean vertical distribution from top crest to bottom term/year.
- [ ] **P02 Inside Cover:** No emblem; razor-aligned 2-column author names + student IDs; single clean advisor role (no duplicate `(ครูที่ปรึกษาโครงงาน)`).
- [ ] **P03 Approval:** Comfortable `~10 mm` (`0.35–0.45 in`) white space above EVERY `ลงชื่อ...` line for real wet ink signatures; uniform font sizing; 1-line clean committee roles; real names & exact B.E. defense date before final printing.
- [ ] **P04–P05 Abstracts:** Matching 6-row headers; even justification without stretched rivers; crisp hanging indents on `คำสำคัญ:` / `Keywords:`; Thai academic metric phrasing on P04; 1:1 factual parity between TH and EN.
- [ ] **P06 Acknowledgement:** Clean 3-paragraph flow; proper solo (`ผู้จัดทำ`) vs group (`คณะผู้จัดทำ`) bottom-right sign-off.
- [ ] **P07–P08 TOC:** Includes `ใบรับรองโครงงานฯ (ก)` (when enabled); clean breathing gap between `สารบัญ (ต่อ)` and `เรื่อง / หน้า`; wrapped `TOC2`/`TOC3` lines align directly beneath first title character; clean dot leaders with zero collision against page numbers.
- [ ] **P09–P10 LOT & LOF:** Consistent `2-space` caption separators; wrapped line 2 aligns cleanly under first title character for both 1-digit (`1–9`) and 2-digit (`10–99`) entries; zero raw placeholders or dot-leader cramping.
