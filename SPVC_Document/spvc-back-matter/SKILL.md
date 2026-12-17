---
name: spvc-back-matter
description: Author, format, and verify the Back Matter (ส่วนท้าย: บรรณานุกรม, ภาคผนวก ก–ค, ประวัติผู้จัดทำ) of SPVC / OVEC Thai vocational graduation project reports (โครงงานพัฒนาสมรรถนะวิชาชีพ ระดับ ปวช./ปวส.) in strict compliance with the Official OVEC Manual (pp. 78–83) and SPVC Formatting Rules.
---

# SPVC / OVEC Back Matter Skill (ส่วนท้ายรายงานโครงงาน)

Use this skill whenever authoring, auditing, or fixing the **Back Matter (ส่วนท้าย)** of a Thai vocational graduation project report (`รายงานโครงงานพัฒนาสมรรถนะวิชาชีพ`):
1. **บรรณานุกรม (Bibliography)** — OVEC Manual pp. 82–83
2. **ภาคผนวก (Appendices ก, ข, ค, ...)** — optional divider page + data dictionary, 3-part satisfaction questionnaire, code/test evidence — OVEC Manual pp. 78, 81–82
3. **ประวัติผู้จัดทำ (Author Biography)** — 1–N authors with optional portrait photos — OVEC Manual p. 78

---

## 1. Global Page Geometry, Margins & Numbering (OVEC pp. 79–80, 82)

| Property | Exact Requirement | OOXML Implementation |
| :--- | :--- | :--- |
| **Paper** | Strict Portrait A4 (`210 × 297 mm` / `8.27 × 11.69 in`) | `w:pgSz w:w="11906" w:h="16838" w:code="9" w:orient="portrait"` |
| **Margins** | Left **`1.50 in`** (`2160 dxa`), Right & Bottom **`1.00 in`** (`1440 dxa`), Standard Top **`1.50 in`** (`2160 dxa`) | Printable width = **`5.77 in`** (`8308 dxa`) |
| **Opening Top Margin** | **`2.00 in`** on the opening page of `บรรณานุกรม`, **each** `ภาคผนวก ก/ข/ค`, and `ประวัติผู้จัดทำ` | `1.50 in` page top + `720 dxa` (`0.50 in`) exact top spacer paragraph |
| **Page Numbering** | Continuous Arabic numerals (`1..N` continuing from Chapter 5), top-right **`1.00 in`** from top & right; **HIDDEN on every opening page** (still counted!) | New section (`kind="body_cont"`) with `<w:titlePg/>`, empty `first` header, `PAGE` field in `default` header |
| **Typography** | `TH Sarabun New 16 pt` (SPVC default) or `Angsana New` / `Cordia New 16 pt` (OVEC p. 79); lock all 4 font slots (`ascii`, `hAnsi`, `eastAsia`, `cs`) + `w:b` & `w:bCs` | Opening heading: **`20 pt Bold`** centered (`Heading 1` → indexed in TOC); Appendix subtitle: **`18 pt Bold`** centered via `<w:br/>` inside same `Heading 1` paragraph |
| **Spacing After Opening Heading** | `บรรณานุกรม` (1-line heading): **2 blank lines** (OVEC p. 82 rule 1); `ภาคผนวก X` + subtitle (2-line heading): **1 blank line** (lands body at uniform `y ≈ 3.00 in`); `ประวัติผู้จัดทำ` (1-line heading): **1–2 blank lines** (never crushed to `< 12 pt`!) | `No Spacing` (`line=240`, `lineRule="auto"`, `0 pt` before/after) |

---

## 2. Bibliography Rules (`บรรณานุกรม` — OVEC Manual pp. 82–83)

### 2.1 Layout & Sorting Rules (Mandatory)
1. **Heading**: Centered `บรรณานุกรม` (`20 pt Bold`), `2.00 in` from top, **2 blank lines** before entry 1, page number hidden on first page (`<w:titlePg/>`).
2. **Alignment**: **ALWAYS `LEFT`** (`settings.bibliography_alignment: "left"`). **NEVER** use `thaiDistribute` or `JUSTIFY` (causes violent Thai letter stretching around long URLs and English titles).
3. **Hanging Indent**: Line 1 flush-left (`1.50 in` from paper edge); wrapped lines indent **7 character spaces = `0.50 in`** (`w:left="720" w:hanging="720"`, landing at `2.00 in`).
4. **Language Order (No Category Headings)**: List **all Thai entries first**, followed immediately by **all English entries** — **DO NOT** insert subheadings like `ภาษาไทย` / `ภาษาต่างประเทศ` or split by document type (OVEC p. 82 rule 3).
5. **Sorting Order (`auto_sort: true`)**:
   - **Thai**: Royal Institute Dictionary order (*พจนานุกรม ฉบับราชบัณฑิตยสถาน*) — reorder leading vowels (`เ แ โ ใ ไ`) behind their base consonant; compare consonants `ก–ฮ` BEFORE vowels (`พระราชบัญญัติ` [พร] precedes `พัชราพร` [พั]; `วรยุทธ` [วร] precedes `วิทยาลัย` [วิ]); tone marks as secondary weight.
   - **English**: Alphabetical A–Z by **first author's surname** (inverted `Surname, Given`) or institutional name (`Sommerville` → `SQLite` → `Suwarno`).
6. **Repeated-Author Rule (OVEC p. 82 rule 5)**: When consecutive entries share the exact same author/agency, replace the repeated author name with **7 underscores + period** (`_______.`), keeping same-author works grouped together and ordered chronologically (`2563 ก.`, `2563 ข.`) or alphabetically by title.
7. **1:1 Bidirectional Citation Parity (Zero Orphans)**:
   - Every bibliography entry MUST be cited at least once in Chapters 1–5; every in-text citation MUST appear in the bibliography.
   - **Headword Parity Rule**: The headword cited in-text MUST match the headword sorted in the bibliography!
     - If using OVEC §6.5 inverted agency (`คณะกรรมการการอาชีวศึกษา, สำนักงาน.`, sorted under `ค`), cite `(คณะกรรมการการอาชีวศึกษา, สำนักงาน. 2563 ก)` — OR if citing `(สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 ก)`, use direct order `สำนักงานคณะกรรมการการอาชีวศึกษา.` (sorted under `ส`). Never mismatch!

### 2.2 Exact OVEC Punctuation, Bolding & Pattern Templates (OVEC pp. 82–83)

> **CRITICAL RULE (Caught as `P0` in Audit):**
> - **Books / Monographs / Reports / Web Docs**: The **book/report title** is **BOLD** (`w:b` + `w:bCs`).
> - **Journal Articles (Thai & English)**: The **article title** is in **quotation marks (`“...”`) in REGULAR (non-bold) weight**, while the **JOURNAL NAME** is **BOLD**! Never bold the article title and leave the journal name plain!

| Reference Type | OVEC Pattern (pp. 82–83) | Compliant Example |
| :--- | :--- | :--- |
| **TH Book (1 author)** | `ชื่อ นามสกุล. `**`ชื่อหนังสือ.`**` พิมพ์ครั้งที่ X. เมืองที่พิมพ์ : สำนักพิมพ์, พ.ศ.` | บุญชม ศรีสะอาด. **การวิจัยเบื้องต้น.** พิมพ์ครั้งที่ 10. กรุงเทพฯ : สุวีริยาสาส์น, 2560. |
| **TH Book (2 authors)** | `คนที่ 1 และคนที่ 2. `**`ชื่อหนังสือ.`**` เมือง : สำนักพิมพ์, พ.ศ.` | อัครเสน สมุทรผ่อง และจักร พิชัยศรทัด. **ระบบเครือข่ายคอมพิวเตอร์.** กรุงเทพฯ : ซีเอ็ดยูเคชั่น, 2535. |
| **TH Book (3 authors)** | `คนที่ 1, คนที่ 2 และคนที่ 3. `**`ชื่อหนังสือ.`**` เมือง : สำนักพิมพ์, พ.ศ.` | วินัย ตรีไพชยนต์ศักดิ์, สุรชัย จันทร์สุข และอุทิต ศรีประเสริฐ. **แบบฝึกหัดงานฝีมือ : เบื้องต้น 01.** กรุงเทพฯ : สถาบันเทคโนโลยีพระจอมเกล้าพระนครเหนือ, 2530. |
| **TH (>3 authors)** | `คนที่ 1 และคนอื่น ๆ. `**`ชื่อหนังสือ.`**` เมือง : สำนักพิมพ์, พ.ศ.` | สุมน อมรวิวัฒน์ และคนอื่น ๆ. **การอบรมเลี้ยงดูเด็กตามวิถีชีวิตไทย.** กรุงเทพฯ : โครงงานเผยแพร่ผลงานวิจัย จุฬาลงกรณ์มหาวิทยาลัย, 2524. |
| **TH Agency (OVEC §6.5)** | `ชื่อเฉพาะ, กระทรวง/กรม/สำนักงาน. `**`ชื่อเรื่อง.`**` เมือง : สำนักพิมพ์, พ.ศ.` | คณะกรรมการการอาชีวศึกษา, สำนักงาน. **คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ.** กรุงเทพฯ : สำนักมาตรฐานการอาชีวศึกษาและวิชาชีพ, 2563 ก. |
| **TH Journal Article (Online)** | `ผู้แต่ง. “ชื่อบทความ,” `**`ชื่อวารสาร.`**` ปีที่ X ฉบับที่ Y (เดือน พ.ศ.) : หน้า. [ออนไลน์]. สืบค้นเมื่อ วว เดือน พ.ศ., จาก URL` | สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา. “การพัฒนาระบบสารสนเทศสำหรับการจัดสรรเงินค่าธรรมเนียมการศึกษา คณะวิทยาศาสตร์ มหาวิทยาลัยขอนแก่น,” **วารสารวิชาการ ปขมท.** ปีที่ 14 ฉบับที่ 2 (พฤษภาคม–สิงหาคม 2568) : e2047. [ออนไลน์]. สืบค้นเมื่อ 27 พฤศจิกายน 2569, จาก https://so19.tci-thaijo.org/index.php/CUASTJournal/article/view/2047 |
| **TH Law / Royal Gazette** | `ชื่อกฎหมาย พ.ศ. XXXX. `**`ราชกิจจานุเบกษา.`**` เล่ม X ตอนที่ Y ก (วว เดือน พ.ศ.) : หน้า.` | พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562. **ราชกิจจานุเบกษา.** เล่ม 136 ตอนที่ 69 ก (27 พฤษภาคม 2562) : 52-95. |
| **EN Book (1 author)** | `Last, First. `**`Book Title.`**` Edition. City : Publisher, Year.` | Sommerville, Ian. **Software Engineering.** 10th ed. Boston : Pearson Education, 2016. |
| **EN Book (2–3 authors)** | `Last1, First1 and First2 Last2.` (ONLY 1st author inverted! Never `&`!) | Marcus, Abraham and John D. Lenk. **Computers for Technicians.** New Jersey : Prentice-Hall, Inc., 1973. |
| **EN (>3 authors)** | `Last1, First1 and others. `**`Book Title.`**` City : Publisher, Year.` | Enger, Eldon D. and others. **Environmental Science : The Study of Interrelationships.** 3rd ed. Dubuque, IA : Wm. C. Brown, 1989. |
| **EN Journal Article (Online)** | `Last1, First1, First2 Last2, and First3 Last3. “Article Title,” `**`Journal Name.`**` Vol. X, No. Y (Month Year) : pages. [Online]. Available : URL (Accessed : Month Day, Year).` | Suwarno, Mangapul Siahaan, and Vincent Lim. “A Comparative Analysis of the Effectiveness of Hash-Chain-Based and Traditional Logging Audit Trail Systems in Detecting Data Manipulation,” **JOIV : International Journal on Informatics Visualization.** Vol. 10, No. 4 (July 2026) : 1417-1424. [Online]. Available : https://doi.org/10.62527/joiv.10.4.4749 (Accessed : November 27, 2026). |
| **EN Web / Software Docs** | `Organization. `**`Document Title (Version X.Y).`**` Year. [Online]. Available : URL (Accessed : Month Day, Year).` | Python Software Foundation. **Python 3.12 Documentation : Standard Library Reference (sqlite3 and hashlib).** 2026. [Online]. Available : https://docs.python.org/3.12/ (Accessed : November 27, 2026). |

### 2.3 Punctuation & Consistency Rules
- **Colon spacing**: Use consistent ` : ` (`\u00A0: ` NBSP before colon so `:` never orphans at line start) across ALL entries (subtitles, `Place : Publisher`, `Available :`, `Accessed :`, volume/pages).
- **Publication year on web docs**: If cited in-text as `(Author. 2026)`, include the publication/version year `2026.` before `[Online].` (do not rely solely on `Accessed:` date).
- **Clean URLs**: Never append a trailing `.` directly to a URL when nothing follows it (either end with `(Accessed : ...).` or omit the terminal period after a bare Thai URL). Break long URLs before `/` (never `index.\nphp`).
- **Access date parity**: Use the same calendar date across Thai (`27 พฤศจิกายน 2569`) and English (`November 27, 2026`) online entries.

---

## 3. Appendices Rules (`ภาคผนวก ก, ข, ค, ...` — OVEC pp. 78, 81–82)

### 3.1 Section Structure & Optional Divider Page
- **Optional Divider Page (`settings.include_appendix_divider`)**:
  - `false` (SPVC concise default): Starts directly with `ภาคผนวก ก`.
  - `true` (traditional Thai thesis / `Q08_APPENDIX_DIVIDER = 2`): Inserts a single unnumbered-header (`titlePg=True`, still counted in Arabic pagination) page displaying **`ภาคผนวก`** (`22–24 pt Bold`) centered horizontally and vertically (~45% down the page) before `ภาคผนวก ก`.
- **Each Appendix Opens a New Section**: `ภาคผนวก ก`, `ภาคผนวก ข`, `ภาคผนวก ค` each start a new page with `2.00 in` top margin, hidden page number (`titlePg=True`), `20 pt Bold` label + `<w:br/>` + `18 pt Bold` descriptive title (clean formal Thai — **NEVER** append draft tags like `(แบบฟอร์มพร้อมใช้)` or `(ถ้ามี)`!).
- **Continuous Table & Figure Numbering (OVEC pp. 81–82)**: Tables (`ตารางที่ 10, 11, 12...`) and figures (`ภาพที่ 13...`) continue numbering seamlessly from Chapter 4/5. Never restart at 1 unless `settings.numbering_style: "by_chapter"` is explicitly active (`ตารางที่ ก-1`).

### 3.2 Multi-Page Tables in Appendices (OVEC p. 81)
- **Caption**: Flush-left `SPVC Table Caption` (`ตารางที่ 10  ชื่อตาราง...`) with dynamic hanging indent matching label width + **`space_after: 4 pt`** so descenders never clip the top border.
- **Borders**:
  - `full_grid` (SPVC default): Use **`sz="8"` (`1.0 pt`)** for outer borders & header top/bottom borders (`sz="4"` inside grid) so top borders never drop out in `1.5x` previews or PDF viewers.
  - `academic_double` (OVEC p. 81 rule 6): Double top border; single bottom border on non-final split chunks (`is_last_chunk=False`); **double bottom border ONLY on the final chunk** (`is_last_chunk=True`).
- **Continuations**: Manual `split_at_rows` (e.g., `[5, 6]` for 11 rows) or `"auto"` starts each continuation chunk on a new page with plain bold **`ตารางที่ X (ต่อ)`** (excluded from LOT) + repeating `w:tblHeader` row (`keepNext` on all header cell paragraphs). Avoid leaving `>40%` empty whitespace across 3 pages when 2 pages fit cleanly.
- **Column Widths for Technical Data Dictionaries**: Keep `total <= 5.77 in` (`8308 dxa`), `14 pt` compact (`compact: true`), and allocate sufficient width to key/description columns (e.g., `[0.42, 1.55, 1.45, 2.35]`) to minimize mid-identifier `_` wraps.

### 3.3 Standard 3-Part Questionnaire (`ภาคผนวก ข` — Mandatory Structure)
Every usability/satisfaction questionnaire MUST be immediately printable and field-usable with **all 3 standard parts**:
1. **คำชี้แจง (Instructions)**: Explain purpose, target system, and marking instruction using **`เครื่องหมายถูก (/)`** (NEVER forbidden symbols `✓`, `✔`, `☐`, `☑`, `★`).
2. **ตอนที่ 1 ข้อมูลทั่วไปของผู้ตอบแบบประเมิน (Respondent Demographics)**: Use plain ASCII `[ ]` checkboxes for `เพศ`, `สถานภาพ/ตำแหน่ง`, `อายุงาน/ระดับชั้น` (so Ch. 4 demographic tables have real source questions).
3. **ตอนที่ 2 แบบประเมินความพึงพอใจของผู้ใช้งานระบบ (Likert Rating Table)**:
   - Include explicit 5-level rating scale legend matching Ch. 3.6 (`5 = มากที่สุด, 4 = มาก, 3 = ปานกลาง, 2 = น้อย, 1 = น้อยที่สุด`).
   - Use **2-row merged `header_rows`**:
     - Row 1: `ข้อ (rowspan=2)` | `รายการประเมิน (rowspan=2)` | `ระดับความพึงพอใจ (colspan=5)`
     - Row 2: `5 | 4 | 3 | 2 | 1`
   - Group the 16–20 items under **4 merged shaded bold domain rows** (`colspan: 7`, `shading: "F2F4F8"`, `bold: true`) whose wording matches Ch. 4 Table 8 **verbatim** (never repeat abbreviated prefixes like `ด้านที่ 1 ฟังก์ชัน:` inside every row!).
4. **ตอนที่ 3 ข้อเสนอแนะเพิ่มเติม (Open-Ended Suggestions)**: Standalone bold `16 pt` section **below** the table (NEVER buried inside `หมายเหตุ:`!) with 3–4 full-width dotted writing lines (`5.77 in`).

### 3.4 Software Test & Benchmark Evidence (`ภาคผนวก ค`)
- Never dump 8 test filenames into a run-on bullet sentence (causes ugly wraps like `test_ui_suite.\npy`).
- Present structured engineering proof:
  1. Brief environment intro paragraph (OS, runtime, test runner version, date).
  2. **`type: "code"` block** (`Consolas 12 pt`, shaded box, `keep_together`) containing the exact CLI command and real console summary output.
  3. **Structured summary table (`ตารางที่ 12`)** listing each test suite file, module covered, total cases, passed count, pass rate, and summary row (`summary_rows: [-1]`), followed by a concise benchmark summary table/list.

---

## 4. Author Biography Rules (`ประวัติผู้จัดทำ` — OVEC p. 78)

| Rule | Specification |
| :--- | :--- |
| **Opening Layout** | New section (`kind="body_cont"`, `titlePg=True`), `2.00 in` top margin, centered **`ประวัติผู้จัดทำ`** (`20 pt Bold`, indexed in TOC), **1 blank line** (`16–20 pt`) before Author 1, **`14–18 pt` gap** between Author 1 and Author 2. |
| **1-Page Target (1–2 Authors)** | Keep `16 pt` body font whenever `est_lines <= 25` (only step to `15 pt` if genuinely overflowing 1 page!). Wrap each author block with `cantSplit` + `keep_together` + `keep_with_next` so no author splits across pages. |
| **Table Column Geometry (`5.77 in`)** | **With photo (3-col borderless)**: **`[1.62 in label | 2.95 in value | 1.20 in photo]`** (`cell pad L/R = 40 dxa`) so `ชื่อ-สกุล (ภาษาอังกฤษ)` never collides with the English name! **Without photo (2-col borderless)**: `[1.75 in | 4.02 in]`. |
| **Mandatory Bio Fields** | `ชื่อ-สกุล` (with prefix นาย/นางสาว), `ชื่อ-สกุล (ภาษาอังกฤษ)`, `รหัสนักศึกษา`, `บทบาทในโครงงาน` (distinct roles if >1 author), `วัน/เดือน/ปีเกิด`, `ที่อยู่` (**full formal Thai**: `บ้านเลขที่ หมู่ ตำบล... อำเภอ... จังหวัด... รหัสไปรษณีย์` — no `ต./อ./จ.` abbreviations!), `ประวัติการศึกษา` (bulleted/year-prefixed list when >1 entry), `ช่องทางติดต่อ` (**Email + Phone**). |
| **Author Portrait Photos (Optional)** | Place clean tightly cropped **`3:4`** portrait JPEGs/PNGs (`≥ 450 × 600 px`, **zero baked-in scan/screenshot borders**, formal student uniform, plain blue/white background) in `02_author_photos/`. Render uniformly at `1.00 in × 1.33 in` (top-right aligned in vertically merged Col 2). |

---

## 5. Complete Back Matter YAML Authoring Template

```yaml
settings:
  bibliography_alignment: "left"         # ALWAYS "left" (OVEC p. 82)
  include_appendix_divider: false        # true = centered "ภาคผนวก" divider page before ภาคผนวก ก
  table_prefix: "ตารางที่"               # "ตารางที่" (SPVC) | "ตาราง" (OVEC p. 81)
  table_border_style: "full_grid"        # "full_grid" (outer sz=8) | "academic_double" (OVEC p. 81)

metadata:
  authors:
    - name_th: "นายภัคพล แก้วเขียว"
      name_en: "Mr. Phakkaphon Kaeokhiao"
      student_id: "68319030001"
      role: "หัวหน้ากลุ่มผู้จัดทำโครงงาน"
      bio:
        photo_path: "../user_inputs/images/02_author_photos/ภัคพล.jpg"
        birth_date: "30 พฤศจิกายน พ.ศ. 2549"
        address: "231/4 หมู่ 1 ตำบลย่านยาว อำเภอสามชุก จังหวัดสุพรรณบุรี 72130"
        education:
          - "พ.ศ. 2567 ประกาศนียบัตรวิชาชีพ (ปวช.) สาขาคอมพิวเตอร์โปรแกรมเมอร์ วิทยาลัยอาชีวศึกษาสุพรรณบุรี"
          - "ปัจจุบัน กำลังศึกษาระดับ ปวส.2/1 สาขาคอมพิวเตอร์โปรแกรมเมอร์ วิทยาลัยอาชีวศึกษาสุพรรณบุรี"
        contact: "phakkaphon@spvc.ac.th / 062-440-2347"

bibliography:
  auto_sort: true                        # Royal Institute Thai + English A-Z; keeps _______. grouped
  thai:
    # Agency (OVEC p. 83 §6.5 — ensure in-text citations match headword!)
    - author: "คณะกรรมการการอาชีวศึกษา, สำนักงาน."
      title: "คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ."
      rest: "กรุงเทพฯ : สำนักมาตรฐานการอาชีวศึกษาและวิชาชีพ, 2563\u00A0ก."
    # Repeated author (OVEC p. 82 rule 5)
    - author: "_______."
      title: "หลักเกณฑ์และแนวปฏิบัติเกี่ยวกับการจัดการอาชีวศึกษา..."
      rest: "กรุงเทพฯ : กระทรวงศึกษาธิการ, 2563\u00A0ข."
    # Book (OVEC p. 82 §6.1)
    - author: "บุญชม ศรีสะอาด."
      title: "การวิจัยเบื้องต้น."
      rest: "พิมพ์ครั้งที่ 10. กรุงเทพฯ : สุวีริยาสาส์น, 2560."
    # Journal article (OVEC p. 82 §6.1: regular quoted article + BOLD journal name!)
    - entry_type: "journal"
      author: "สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา."
      article_title: "การพัฒนาระบบสารสนเทศสำหรับการจัดสรรเงินค่าธรรมเนียมการศึกษา คณะวิทยาศาสตร์ มหาวิทยาลัยขอนแก่น"
      journal: "วารสารวิชาการ ปขมท."
      rest: "ปีที่ 14 ฉบับที่ 2 (พฤษภาคม–สิงหาคม 2568) : e2047. [ออนไลน์]. สืบค้นเมื่อ 27 พฤศจิกายน 2569, จาก https://so19.tci-thaijo.org/index.php/CUASTJournal/article/view/2047"
  english:
    # Web documentation (include publication year matching in-text citation + consistent ` : `)
    - author: "Python Software Foundation."
      title: "Python 3.12 Documentation : Standard Library Reference (sqlite3 and hashlib)."
      rest: "2026. [Online]. Available : https://docs.python.org/3.12/ (Accessed : November 27, 2026)."
    # English book (OVEC p. 83 §6.1)
    - author: "Sommerville, Ian."
      title: "Software Engineering."
      rest: "10th ed. Boston : Pearson Education, 2016."
    # English multi-author journal (ONLY 1st author inverted; regular quoted article + BOLD journal!)
    - entry_type: "journal"
      author: "Suwarno, Mangapul Siahaan, and Vincent Lim."
      article_title: "A Comparative Analysis of the Effectiveness of Hash-Chain-Based and Traditional Logging Audit Trail Systems in Detecting Data Manipulation"
      journal: "JOIV : International Journal on Informatics Visualization."
      rest: "Vol. 10, No. 4 (July 2026) : 1417-1424. [Online]. Available : https://doi.org/10.62527/joiv.10.4.4749 (Accessed : November 27, 2026)."

appendices:
  - label: "ภาคผนวก ก"
    title: "พจนานุกรมข้อมูลสรุปของระบบฐานข้อมูลทั้ง 11 ตาราง"
    blocks:
      - type: "paragraph"
        text: "ตารางต่อไปนี้สรุปโครงสร้างฐานข้อมูล SQLite 3 ดังแสดงในตารางที่\u00A010"
      - type: "table"
        title: "สรุปพจนานุกรมข้อมูลของฐานข้อมูลระบบ (11 ตาราง)"
        font_size: 14
        compact: true
        split_at_rows: [5, 6]
        headers: ["ลำดับ", "ชื่อตาราง", "คีย์หลัก / คีย์เชื่อมโยง", "หน้าที่และคอลัมน์สำคัญ"]
        col_widths_in: [0.42, 1.55, 1.45, 2.35]
        align: ["center", "left", "left", "left"]
        rows:
          - ["1", "master_options", "PK id\nUQ(category, option_value)", "ตัวเลือก Dropdown 6 หมวด..."]
        note: "ระบุรายละเอียดดัชนีและข้อจำกัด Foreign Key..."

  - label: "ภาคผนวก ข"
    title: "แบบประเมินความพึงพอใจของผู้ใช้งานระบบ"
    blocks:
      - type: "paragraph"
        text: "**คำชี้แจง:** แบบประเมินฉบับนี้จัดทำขึ้นเพื่อสำรวจความพึงพอใจของผู้ใช้งานต่อระบบ โปรดทำเครื่องหมาย / ลงในช่องที่ตรงกับข้อมูลและความคิดเห็นของท่าน"
      - type: "subheading"
        level: 2
        in_toc: false
        title: "ตอนที่ 1 ข้อมูลทั่วไปของผู้ตอบแบบประเมิน"
      - type: "list"
        style: "numbered"
        align: "left"
        items:
          - "เพศ:  [ ] ชาย   [ ] หญิง"
          - "สถานภาพ/ตำแหน่ง:  [ ] เจ้าหน้าที่การเงิน   [ ] ครู/อาจารย์   [ ] นักศึกษา/ผู้เกี่ยวข้อง"
          - "ประสบการณ์ใช้งานระบบสารสนเทศ:  [ ] น้อยกว่า 1 ปี   [ ] 1–3 ปี   [ ] มากกว่า 3 ปี"
      - type: "subheading"
        level: 2
        in_toc: false
        title: "ตอนที่ 2 ความพึงพอใจของผู้ใช้งานต่อระบบ"
      - type: "paragraph"
        text: "โปรดทำเครื่องหมาย / ลงในช่องระดับความพึงพอใจ (5 = มากที่สุด, 4 = มาก, 3 = ปานกลาง, 2 = น้อย, 1 = น้อยที่สุด) ดังตารางที่\u00A011"
      - type: "table"
        title: "แบบประเมินความพึงพอใจของผู้ใช้งานระบบ (4 ด้าน 16 ข้อ)"
        font_size: 14
        compact: true
        split_at_rows: [10, 10]
        header_rows:
          - [{text: "ข้อ", rowspan: 2}, {text: "รายการประเมิน", rowspan: 2}, {text: "ระดับความพึงพอใจ", colspan: 5}]
          - ["5", "4", "3", "2", "1"]
        col_widths_in: [0.45, 3.57, 0.35, 0.35, 0.35, 0.35, 0.35]
        align: ["center", "left", "center", "center", "center", "center", "center"]
        rows:
          - [{text: "ด้านที่ 1 ด้านความถูกต้องและความครบถ้วนของฟังก์ชันการทำงาน", colspan: 7, bold: true, align: "left", shading: "F2F4F8"}]
          - ["1", "การออกใบเสร็จรับเงินรายบุคคลและการออกใบเสร็จยกห้องเรียนมีความถูกต้องครบถ้วน", "", "", "", "", ""]
      - type: "subheading"
        level: 2
        in_toc: false
        title: "ตอนที่ 3 ข้อเสนอแนะเพิ่มเติม"
      - type: "paragraph"
        align: "left"
        text: "1. ........................................................................................................................................................................"
      - type: "paragraph"
        align: "left"
        text: "2. ........................................................................................................................................................................"
      - type: "paragraph"
        align: "left"
        text: "3. ........................................................................................................................................................................"

  - label: "ภาคผนวก ค"
    title: "สรุปผลการทดสอบระบบอัตโนมัติด้วย Pytest และการทดสอบประสิทธิภาพ"
    blocks:
      - type: "paragraph"
        text: "รายละเอียดการรันชุดทดสอบอัตโนมัติฉบับจริง..."
      - type: "code"
        language: "text"
        caption: "ผลลัพธ์การรันชุดทดสอบอัตโนมัติ Pytest 8.3.4"
        code: |
          $ pytest tests/ -p no:cacheprovider -v --tb=short
          ====================== 174 passed in 66.00s ======================
      - type: "table"
        title: "สรุปผลการทดสอบระบบอัตโนมัติรายชุดทดสอบ (8 ชุดทดสอบ 174 กรณี)"
        font_size: 14
        compact: true
        headers: ["ลำดับ", "ชุดทดสอบ", "โมดูลที่ตรวจสอบ", "กรณี", "ผ่าน", "ผลลัพธ์"]
        col_widths_in: [0.42, 1.75, 1.85, 0.55, 0.55, 0.65]
        align: ["center", "left", "left", "center", "center", "center"]
        summary_rows: [-1]
        rows:
          - ["1", "test_core_suite.py", "ฐานข้อมูล, RBAC, PBKDF2, PDPA", "35", "35", "ผ่าน"]
          - [{text: "รวมทั้งหมด (8 ชุดทดสอบ)", colspan: 3, align: "center"}, "174", "174", "100%"]

author_biography_title: "ประวัติผู้จัดทำ"
```

---

## 6. Real Pitfalls Caught in Forensic Audit (Never Repeat!)

1. **Inverted Journal Bolding (`P0`)**: Passing a journal article into `{author, title, rest}` makes the article title **bold** and the journal name plain — directly violating OVEC pp. 82–83. Always quote the article title in regular weight and **bold** the journal name.
2. **Inverting 2nd/3rd English Authors (`P0`)**: Writing `Suwarno, Siahaan, Mangapul, and Lim, Vincent.` violates OVEC p. 83 §6.2–6.3 (only the 1st author is inverted; subsequent authors use `First Last`).
3. **Incomplete Questionnaire (`P0`)**: Omitting Part 1 demographics, omitting the merged `ระดับความพึงพอใจ` super-header, repeating abbreviated domain labels (`ด้านที่ 1 ฟังก์ชัน:`) that diverge from Ch. 4 Table 8, burying Part 3 suggestions inside `หมายเหตุ:`, or leaving `(แบบฟอร์มพร้อมใช้)` in the Appendix title.
4. **Agency Citation Mismatch (`P1`)**: Sorting `คณะกรรมการการอาชีวศึกษา, สำนักงาน.` under `ค` while citing `(สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 ก)` under `ส`.
5. **Undated Online Docs Cited With Year (`P1`)**: Citing `(Python Software Foundation. 2026)` while putting `2026` ONLY inside `(Accessed: November 20, 2026).` without a publication year.
6. **Table Top-Border Visual Dropout (`P1`)**: `SPVC Table Caption` with `space_after=0 pt` sitting flush on a `sz="6"` (`0.75 pt`) table top border drops out visually at `1.5x` preview. Use `space_after=4 pt` + `sz="8"` outer borders.
7. **Half-Empty 3-Page Table Splits (`P1`)**: Splitting 11 data-dictionary rows `[4, 4, 3]` wastes `41.6%` and `46.1%` on pages 2–3; use `[5, 6]` and allocate wider Col 3/Col 4 widths to curb `_` identifier breaks.
8. **Cramped Author Bio Label Column & Over-Compact Mode (`P1`)**: Setting Col 0 to `1.45 in` makes `ชื่อ-สกุล (ภาษาอังกฤษ)` collide with `Mr. ...`; triggering `compact_multi` too early crushes heading gaps to `8 pt` / `6 pt` and drops font to `15 pt` while leaving `2.48 in` empty at the bottom.
9. **Uncropped Scan Borders on Author Photos (`P2`)**: Baked-in gray/white photo borders and mismatched aspect ratios make Author Bio look unpolished; crop to exact `3:4` with clean edges.

---

## 7. Programmatic & Visual Verification Checklists

### 7.1 Programmatic Verification (Run After Every Build)
1. **Input Lint**: `python SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py --input <yaml> --compact`
   - Must report `error_count: 0`, `unreferenced_bib: 0`, `uncited_in_text: 0`, zero forbidden symbols (`✓`, `☐`, etc.), and all `bio.photo_path` images valid.
2. **OOXML + PDF Gate A**: `python SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py --input <docx> --pdf <pdf> --compact`
   - Must pass Portrait A4 (`non_a4_pages: []`), `2.0 in` opening margins, `<w:titlePg/>` on every Back Matter section, `LEFT` bibliography with `720 dxa` hanging indent, TOC/LOT exact page parity, `tblW <= 8308 dxa`, `keepNext` on all `tblHeader` rows, and zero orphan pages.
3. **Layout Geometry Gate B**: `python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <pdf> --layout --pages <bib_start>-<last_page>`
   - Verify opening pages have `header_tokens: []` and `L0 top ≈ 2.05–2.15 in`.
   - Flag any trailing page with `whitespace_bottom_pct > 55%` (rebalance splits or spacing).
   - Verify Author Bio page has `image_count == len(authors_with_photo)` and fits cleanly on 1 page.

### 7.2 Human Visual Inspection Checklist (Final Sign-Off)
- [ ] **Bibliography**: `บรรณานุกรม` centered at `2.0 in` + 2 blank lines; no page number on first page; all journal articles use `"regular title,"` + **bold journal name**; all books/reports use **bold title**; Thai before English with no subheadings; `_______.` used for repeated author; consistent ` : ` spacing; no awkward `index.\nphp` URL splits; no trailing `.` fused to URLs.
- [ ] **Appendices**: Optional `ภาคผนวก` divider (if advisor requires); clean formal titles (no `(แบบฟอร์มพร้อมใช้)`); crisp visible top borders on primary & continuation tables; `ตารางที่ X (ต่อ)` repeats shaded header; continuous table numbers (`ตารางที่ 10, 11, 12`) match LOT; Appendix ข has Parts 1, 2 (`ระดับความพึงพอใจ` super-header + 4 matching domain rows), and standalone Part 3 writing lines; Appendix ค includes shaded monospace `code` output + `ตารางที่ 12`.
- [ ] **Author Biography**: `ประวัติผู้จัดทำ` at `2.0 in` with comfortable breathing room (`≥ 1 blank line`); `ชื่อ-สกุล (ภาษาอังกฤษ)` cleanly separated from English name; complete formal Thai addresses with postal codes, emails + phones, bulleted education, and crisp borderless `3:4` portrait photos aligned identically on 1 single page.
