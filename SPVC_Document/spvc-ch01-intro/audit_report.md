# Forensic Audit Report — Chapter 1 (บทที่ 1 บทนำ)

- **Document Audited**: `SPVC_Document/output/SPVC_Project_Report_CollegeFinanceGodApp.docx` & rendered PDF `SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf` (Visual pages `report_p11.png`–`report_p15.png`)
- **YAML Source**: `SPVC_Document/output/college_finance_project.yaml` (lines 123–210; bibliography lines 750–809)
- **Generator Audited**: `SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py` (v2.1) & `SPVC_Document/user_inputs/apply_user_inputs.py`
- **Reference Standards**:
  - Official OVEC Manual (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–81 — `ovec_p22_m78.png`–`ovec_p25_m81.png`, text in `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` lines 685–790)
  - SPVC 5-Chapter Structure (`SPVC_Document/SPVC_Doucment.txt`, lines 1–7)
- **Chapter 1 Span**: PDF Pages **11–15** (Body Pages **1–5**; DOCX Section **9**, Paragraphs `P[183]`–`P[224]`)

---

## 1. Executive Summary & Defect Tally

Although `validate_spvc_docx.py` reported `passed: true, error_count: 0`, forensic visual inspection of `report_p11.png`–`report_p15.png` combined with exact OOXML and PDF geometry measurements uncovered **3 P0 (Critical)**, **9 P1 (Visual/Format Distortion)**, and **5 P2 (Polish)** defects — including a silent generator bug (`generate_spvc_docx.py:2655`) that deletes one of OVEC's two mandatory blank lines below the chapter title, an unfilled `[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]` placeholder that contradicts real student data (`SAMPLE_SIZE_N = 334`) already present in `user_inputs/`, broken Thai compound words (`ค่า / เทอม`, `คำ / อ่าน`, `การแจ้ง / เตือน`), a mid-word broken `.exe` filename, zero vertical spacing above `1.4.2` and `1.4.3`, and missing OVEC citation page numbers.

| Severity | Count | Summary of Defects |
| :--- | :---: | :--- |
| **P0 (Critical / Missing)** | **3** | `P0-01` Unfilled `[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]` + unsynced `N=334` & population logic mismatch (P14); `P0-02` Only 1 blank line after `บทที่ 1 / บทนำ` instead of OVEC's 2 blank lines due to `_pop_trailing_blank_paragraph()` bug (P11); `P0-03` Missing `: หน้า` page numbers + missing NBSP on OVEC in-text citations in `1.1` (P11). |
| **P1 (Visual / Format)** | **9** | `P1-01` 12.6 pt word-gap stretch & stranded en-dash on P14 L17 (`JUSTIFY` fallback); `P1-02` Zero `space_before` above `1.4.2`/`1.4.3` (`dy=18.4–18.9 pt`, P14); `P1-03` Mid-compound Thai splits (`ค่า/เทอม`, `คำ/อ่าน`, `การแจ้ง/เตือน`, stranded `การ`, P11/P13/P15); `P1-04` Mid-token split `(SPVC_Smart` / `Receipt_Setup_v2.0.0.exe)` (P14); `P1-05` Redundant `เพื่อ ... 1. เพื่อ` + bold lead-in paragraph without `keep_with_next` in `1.2` (P12); `P1-06` Heading 2 `space_before = 16 pt` (< 1 full 21.3 pt blank line, P12/P14/P15); `P1-07` Orphaned `"ดังนี้"` intro at bottom of P12 (`bm=1.63"`) separated from list item `1.` on P13; `P1-08` Near-threshold `thaiDistribute` stretch (`avgG=2.05–2.33 pt`) on 5 lines (P11/P13/P14); `P1-09` Bare English terms without Thai-first parentheses (`Dropdown`, `PRAGMA integrity_check`, `audit_logs`) & inconsistent `Excel`/`เอกซ์เซล` (P12–P15). |
| **P2 (Polish)** | **5** | `P2-01` Identical `0.50"` alignment across `1.4.1` heading, paragraph first-line, and list prefix `1.` + wide `11 pt` number-to-text tab gap; `P2-02` Module 6 missing English parenthetical title & bold-colon inconsistency (`1.4.1` vs `1.5`); `P2-03` Missing operational definitions in `1.5` (`ความพึงพอใจของผู้ใช้งาน`, `RBAC`) & academic reusability benefit in `1.6`; `P2-04` Chapter title `20 pt / 18 pt` split option & minor NBSP polish (`วันที่ พ.ศ.`, `อื่น ๆ`); `P2-05` Documented SPVC (`1.1`–`1.6`) vs. OVEC p. 78 (`1.1`–`1.5`) section order switch. |

---

## 2. Exact OOXML & PDF Baseline Compliance Matrix (Section 9, P11–P15)

| Parameter | OVEC / SPVC Target | Measured OOXML (`docx`) | Measured PDF (`P11–P15`) | Status |
| :--- | :--- | :--- | :--- | :---: |
| **Page Size & Orientation** | ISO A4 Portrait (`210×297 mm`, `11906×16838 dxa`, `code=9`) | `w:w="11906" w:h="16838" w:code="9" w:orient="portrait"` | `8.269 × 11.692 in` (all 5 pages) | **PASS** |
| **Opening Top Margin (P11)** | `2.00 in` (`1.50"` margin + `0.50"` spacer) | `pgMar top="2160"` (`1.50"`) + `P[183]` `line="720" exact` (`0.50"`) | `บทที่ 1` top glyph `y0=2.108"`, line box top = `2.000"` | **PASS** |
| **Continuation Top Margin (P12–P15)** | `1.50 in` (`2160 dxa`) | `pgMar top="2160"` (`1.500 in`) | First body line `y0=1.546–1.575"`, line box top = `1.500"` | **PASS** |
| **Left / Right / Bottom Margins** | `1.50"` / `1.00"` / `1.00"` (`2160` / `1440` / `1440 dxa`) | `left="2160" right="1440" bottom="1440"` | `x0=1.491–1.516"`, `rm=1.001–1.019"`, `bm>=1.05"` | **PASS** |
| **Opening Page Number (P11)** | Suppressed (`<w:titlePg/>`), still counted as `1` | `<w:titlePg/>`, `<w:pgNumType w:start="1"/>`, `first_page_header` empty | No number on P11; P12 starts at `2` | **PASS** |
| **Continuation Page Nos. (P12–P15)** | Arabic `2, 3, 4, 5` at `1.00"` from top & right | `header="1440"` (`1.00"`), `Header` style `jc="right"`, `PAGE` field | `2, 3, 4, 5` at `y0=1.086–1.089"` (box `1.00"`), `rm=1.001–1.007"` | **PASS** |
| **Font & Complex-Script Lock** | `TH Sarabun New 16 pt` all 4 slots + `sz`/`szCs` + `b`/`bCs` | `docDefaults`: `TH Sarabun New`, `sz=32`/`szCs=32`, `bidi="th-TH"`, `000000` | Zero non-Sarabun font leaks | **PASS** |
| **Chapter Title (`P[184]`)** | Centered, bold, no underline, 2 blank lines below | `Heading 1`: `บทที่ 1` (`20 pt`) + `<w:br/>` + `บทนำ` (`18 pt`), **only 1 blank line (`P[185]`)** | Center `4.377"` (target `4.385"`), `dy=46.6 pt` (1 blank line) | **FAIL (`P0-02`)** |
| **Major Headings (`Heading 2`, `1.1`–`1.6`)** | Flush-left bold `16 pt`, 2-line pitch (`~21–24 pt` before) | `space_before=16.0 pt` (`w:before="320"`) on `1.2`–`1.6` | `x0=1.516"`, `dy=33.8–40.8 pt` (0.75 blank line) | **WARN (`P1-06`)** |
| **Subheadings (`Heading 3`, `1.4.1`–`1.4.3`)** | Indented `0.50"` (SPVC) / `0.75"` (OVEC), bold `16 pt`, clean gap above | `w:ind w:left="720"` (`0.50"`), **`space_before=0 pt`** | `x0=2.016"`, `1.4.2`/`1.4.3` `dy=18.4–18.9 pt` (cramped!) | **FAIL (`P1-02`)** |
| **Body Paragraph First-Line Indent** | 7 chars / `0.50 in` (`720 dxa`), `No Spacing` | `w:ind w:firstLine="720"`, `No Spacing` (`line=240 auto`) | `x0=2.004–2.009"` (`0.50"` from `1.50"` left margin) | **PASS** |
| **Numbered Lists (`1.2`, `1.3`, `1.4.1`, `1.5`, `1.6`)** | Hanging indent, ruler tabs (no spaces) | `left="1080"` (`0.75"`), `hanging="360"` (`0.25"`), tab `1080` | Number at `2.006–2.017"`, wrap at `2.254–2.263"`, gap `10.5–11.2 pt` | **PASS / `P2-01`** |
| **Section Structure (`1.1`–`1.6`)** | SPVC ปวส. (`1.1`–`1.6`) vs OVEC ปวช. (`1.1`–`1.5`) | Exact SPVC `1.1`–`1.6` (no `(ถ้ามี)` suffix on `1.3`) | All 6 headings present in TOC & body | **PASS (`P2-05`)** |

---

## 3. Page-by-Page Forensic Audit (`report_p11.png` – `report_p15.png`)

### Page 11 (`report_p11.png` — Body Page 1: Chapter Opening & §1.1)

**Verified Compliant**:
- Opening top margin lands at exact `2.00 in` (`1.50"` page margin + `P[183]` exact `36 pt`/`720 dxa` spacer); `บทที่ 1` (`20 pt` bold) and `บทนำ` (`18 pt` bold) are perfectly centered (`x_mid = 4.377"` vs printable center `4.385"`) with no underline.
- Page number is cleanly suppressed via `<w:titlePg/>` (empty `first_page_header`).
- Body paragraphs `P[187]`–`P[189]` have exact `0.50 in` first-line indent (`x0 = 2.006–2.009"`), flush margins (`rm = 1.002–1.025"`), and bottom margin `bm = 1.05 in` (no overflow, no 1-line widow/orphan).
- Real operational baseline stat (`เดิมสามารถพิมพ์ใบเสร็จรับเงินได้ไม่เกินวันละ 100 ฉบับ...`) is properly integrated in formal Thai prose from `user_inputs/00_ตอบคำถามและกรอกข้อมูลจริง.txt`.

**Defects Found on P11**:
1. **[P0-02] Missing 2nd Blank Line Below Chapter Title (`บทที่ 1 / บทนำ` → `1.1`)**:
   - **Visual**: On `report_p11.png`, the whitespace between `บทนำ` and `1.1 ความเป็นมาและความสำคัญของปัญหา` is visually only **one** blank line (`dy = 46.6 pt`, `บทนำ yb = 2.591"`, `1.1 y0 = 3.049"`), violating OVEC p. 80 rule 1 (*"พิมพ์ชื่อบทกลางหน้ากระดาษ โดยไม่ต้องขีดเส้นใต้ และเว้นระยะบรรทัด 2 บรรทัด"*).
   - **OOXML Proof**: Between `P[184]` (`Heading 1`) and `P[186]` (`Heading 2`), there is only **1** empty paragraph (`P[185]`).
   - **Root Cause**: `generate_spvc_docx.py:2626` emits `blank_lines_after=2`, creating two empty paragraphs — but immediately afterward at `generate_spvc_docx.py:2655`, the section loop calls `self._pop_trailing_blank_paragraph()` unconditionally on `sec_idx == 0` (because Chapter 1 has no `intro_paragraphs`), silently deleting the 2nd blank line!
2. **[P0-03] Incomplete OVEC In-Text Citations Missing Page Numbers (` : หน้า`) & NBSP (`P[187]`, L10 & L12)**:
   - **Visual/Text**:
     - L10: `(สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 ข)` — cites specific curriculum/fee categories ("6 หมวดหลักสูตร") without ` : เลขหน้า` required by OVEC p. 81 rule 3.1 (`(ผู้แต่ง. พ.ศ. : หน้า)`). Also lacks NBSP (`\u00A0`) between `2563` and `ข` (bibliography line 755 uses `2563\u00A0ข.`) and between `อื่น` and `ๆ`.
     - L12: `(วิทยาลัยอาชีวศึกษาสุพรรณบุรี. 2569)` — cites exact fee count ("35 รายการ") without ` : เลขหน้า` (e.g., `: 1-4`).
3. **[P1-03a] Stranded Thai Prefix `"การ"` at Line End (L13→L14) & Split `"ราย / ภาคเรียน"` (L20→L21)**:
   - L13 ends with `...ได้แก่ (1) การ` and L14 starts with `ออกใบเสร็จรับเงินรายบุคคล...`, stranding the noun-forming prefix `การ` alone at the right edge. L20→L21 splits `ราย` / `ภาคเรียน`.
4. **[P1-08a] Mild `thaiDistribute` Looseness on L21 (`avgG = 2.08 pt`, `maxG = 6.3 pt`)**:
   - L21 (`ภาคเรียน ทั้งนี้ จากข้อมูลสภาพการปฏิบัติงานจริงของงานการเงินพบว่า เดิมสามารถพิมพ์`) stretches slightly because `ใบเสร็จรับเงิน` (14 chars, protected compound) wrapped to L22. Still under the `2.50 pt` hard threshold, but visibly looser than neighboring lines (`avgG = 1.35–1.73 pt`).

---

### Page 12 (`report_p12.png` — Body Page 2: End of §1.1, §1.2, §1.3, Start of §1.4 & §1.4.1)

**Verified Compliant**:
- Page number **`2`** renders cleanly at top-right (`y0 = 1.089"`, `rm = 1.004"`), and body text resumes at exact `1.50"` top margin (`L02 y0 = 1.575"`).
- §1.3 (`สมมติฐานการวิจัย`) properly omits the template suffix `(ถ้ามี)` and states two quantitative, testable hypotheses (`>= 95%` automated test pass rate; satisfaction `Mean >= 3.51` on 5-level scale matching บุญชม ศรีสะอาด 2560).

**Defects Found on P12**:
1. **[P1-05] Redundant `"เพื่อ ... 1. เพื่อ"` Phrasing + Bold Lead-In Paragraph Without `keep_with_next` (`P[191]`, L07–L17)**:
   - **Visual**: `P[191]` renders as **`โครงงานวิจัยฉบับนี้มีวัตถุประสงค์เพื่อ`** in full bold at `0.50 in` indent (`x0 = 1.994"`), visually mimicking a Level-2 subheading (`1.4.1` has the exact same `16 pt` bold + `0.50 in` indent!), whereas `1.3`, `1.5`, and `1.6` have no lead-in and `1.4.1` has an *unbolded* lead-in.
   - **Grammar**: `"โครงงานวิจัยฉบับนี้มีวัตถุประสงค์เพื่อ"` followed by `"1. เพื่อออกแบบ..."`, `"2. เพื่อทดสอบ..."`, `"3. เพื่อประเมิน..."` duplicates `"เพื่อ"` on every item.
   - **OOXML**: `P[191]` is a plain `Normal` paragraph with `keep_with_next = None`, so future text shifts can orphan it at a page bottom separated from item `1.`.
2. **[P1-06] Under-Spaced `Heading 2` (`1.2`, `1.3`, `1.4`)**:
   - `generate_spvc_docx.py:2658` assigns `space_before = 16.0 pt` (`w:before="320"`) in numbered mode, yielding `dy = 33.8 pt` (`1.2`), `40.8 pt` (`1.3`), and `36.4 pt` (`1.4`) vs. normal line pitch `21.3 pt`. This leaves only ~`0.6–0.9` of a blank line instead of a clean full blank line (`21.3–24.0 pt` `space_before`, matching OVEC p. 79/80's *"เว้นห่างกัน 2 บรรทัด"*).
3. **[P1-07] Orphaned `"ดังนี้"` Intro Paragraph at Page Bottom (`P[200]`, L26–L28 → P13 L02)**:
   - **Visual**: `1.4 ขอบเขตของการวิจัย` → `1.4.1 ...` → 3-line intro ending with `... (Interactive Tutorial) ดังนี้` sits at the bottom of P12 (`yb = 10.065"`, `bm = 1.63"` — leaving `0.63 in` unused white space), while item `1.` jumps to the top of P13. Adding `keep_with_next` on intro paragraphs ending in `ดังนี้` (and/or restoring P0-02's 2nd blank line) prevents `"ดังนี้"` from terminating a page with no list items beneath it.
4. **[P1-09a] Bare Foreign Acronyms/Terms on L03–L04 (`1.1` para 3)**:
   - Writes `Excel/CSV`, `PDF, DOCX, XLSX และ PNG` — standard file extensions are acceptable, but `Excel` here conflicts with Thai transliteration `ไฟล์เอกซ์เซล (.xlsx)` on P13 L09 and `รายงานเอกซ์เซล` on P15 L26.
5. **[P2-01] Shared `0.50 in` Vertical Axis Across Subheading, Paragraph Indent & List Number**:
   - On P12 bottom, `1.4.1` (`x0 = 2.016"`), paragraph first-line (`x0 = 2.006"`), and numbered items `1.`–`3.` (`x0 = 2.006–2.017"`) all align on the exact same `2.00 in` axis, slightly muting structural hierarchy compared to OVEC p. 80 rule 3 (`0.75 in` subheadings).

---

### Page 13 (`report_p13.png` — Body Page 3: §1.4.1 Modules 1–7)

**Verified Compliant**:
- Page number **`3`** (`y0 = 1.089"`, `rm = 1.005"`) and continuation top margin (`L02 y0 = 1.552"`) are exact.
- All 7 modules shown on P13 accurately reflect the live codebase (3 RBAC roles, PBKDF2 120,000 iterations, 5 KPIs, 3 POS modes, UTF-8/CP874/TIS-620 CSV/XLSX import, 15 courses / 11 base courses OST.28, auto-promotion, Soft-Void + SHA-256 hash chain).

**Defects Found on P13**:
1. **[P1-08b] Visible `thaiDistribute` Stretching on L06 & L27**:
   - **L06 (`item 2`)**: `2. แดชบอร์ดภาพรวมการเงินและตัวชี้วัดผู้บริหาร (Executive Financial` — **`avgG = 2.33 pt`** (highest in Ch. 1, right below the `2.50 pt` validator cap!) because `Dashboard):` wrapped to L07, visibly pulling apart Thai characters in the bold lead-in.
   - **L27 (`item 7`)**: `7. ทะเบียนประวัติใบเสร็จ รายงานปิดยอดประจำวัน การยกเลิกใบเสร็จ และ` — **`avgG = 2.25 pt`** because `ประวัติการทำงาน` wrapped to L28.
2. **[P1-03b] Mid-Compound Thai Split `"การแจ้ง / เตือน"` (L13→L14) & Stranded `"การ"` (L23→L24)**:
   - L13 ends with `...และการแจ้ง` and L14 starts with `เตือนผ่านเว็บฮุก (Webhook)` — splits the compound word `แจ้งเตือน` across lines (OVEC p. 79 rule 4 violation).
   - L23 ends with `รองรับการ` and L24 starts with `เพิ่ม แก้ไข ลบ...`, stranding `การ` at line end.
3. **[P1-09b] Inconsistent `เอกซ์เซล` vs. `Excel` on the Same Page (L09 vs L30)**:
   - L09 (`item 2`) writes `ไฟล์เอกซ์เซล (.xlsx)` while L30 (`item 7`) writes `รายงาน Excel`. Pick one consistent form (`ไฟล์เอกซ์เซล (.xlsx)` / `รายงานเอกซ์เซล (Excel)`) throughout Ch. 1.
4. **[P2-02] Module 6 Missing English Parenthetical Name (`L23`) & Bold-Colon Style**:
   - Modules 1, 2, 3, 4, 7, 8 all include English parenthetical names (`(Authentication & RBAC)`, `(Executive Financial Dashboard)`, etc.) and Module 5 includes `(อศท.28)`, whereas Module 6 (`ระบบจัดการฐานข้อมูลนักศึกษา ภาคเรียน และการเลื่อนชั้นปีอัตโนมัติ:`) omits an English equivalent (e.g., `(Student & Academic Term Management)`).
5. **[P2-04a] Split Date Era Phrase `ช่วงวันที่ / พ.ศ.` (L28→L29)**:
   - Use NBSP (`วันที่\u00A0พ.ศ.`) so `พ.ศ.` never orphans at the start of L29.

---

### Page 14 (`report_p14.png` — Body Page 4: §1.4.1 Module 8, §1.4.2, §1.4.3, §1.5 Items 1–3)

*Page 14 has the highest defect density in Chapter 1.*

**Verified Compliant**:
- Page number **`4`** (`y0 = 1.086"`, `rm = 1.001"`) and continuation top margin (`L02 y0 = 1.546"`) are exact.
- `1.5 นิยามศัพท์เฉพาะ` uses clean SPVC operational definition formatting (`**Term (English)** หมายถึง ...`, bold term only, regular `หมายถึง`).

**Defects Found on P14**:
1. **[P0-01] Unfilled Placeholder `[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]` + Unsynced Real `SAMPLE_SIZE_N = 334` + Population Logic Mismatch (`P[212]`, L15–L18)**:
   - **Visual**: L17 literally prints `[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]` in the report body!
   - **Data Discrepancy**: `SPVC_Document/user_inputs/00_ตอบคำถามและกรอกข้อมูลจริง.txt` already contains `POPULATION_DESC = 2,500 คน ในภาคเรียนที่ 2 ปีการศึกษา 2569` (line 172) and `SAMPLE_SIZE_N = 334` (line 174), yet `college_finance_project.yaml` line 185 applied `2,500 คน` while leaving `[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]` unreplaced.
   - **Missing Classifier Word `"คน"`**: `...จำนวน [กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง] ดำเนินการวิจัย...` omits `"คน"` outside the bracket (if manually replaced with `334` without `apply_user_inputs.py`, it reads `จำนวน 334 ดำเนินการวิจัย`).
   - **Academic Logic Issue**: `1.4.3` (and `3.1.1`) states *"บุคลากร เจ้าหน้าที่ และผู้ที่เกี่ยวข้องของวิทยาลัยอาชีวศึกษาสุพรรณบุรี จำนวน 2,500 คน"*. SPVC does not employ 2,500 finance staff — `2,500` is the college-wide population (students + personnel, where Krejcie & Morgan gives $n \approx 333\text{–}335 \rightarrow 334$). The text must clarify whether the population is (a) *นักศึกษาและบุคลากรทั้งหมด 2,500 คน* ($n = 334$) or (b) *เจ้าหน้าที่การเงินและผู้เกี่ยวข้องโดยตรง* (e.g., $N = 15\text{–}30$, Purposive Sampling — note `3.1.2` currently claims `Purposive Sampling` while using `2,500`!), and synchronize `1.4.3`, `3.1.1`, `3.1.2`, `abstract_th`, and `abstract_en`.
2. **[P1-01] Severe `12.6 pt` Word-Gap Stretching & Stranded En-Dash on L17 (`P[212]`)**:
   - **Visual & PDF Proof**: Because `P[212]` contains a 38-char `[...]` placeholder, `generate_spvc_docx.py:1864` switched it from `thaiDistribute` to `w:jc="both"` (`JUSTIFY`). On L17 (`[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]  ดำเนินการวิจัยและพัฒนาในช่วงเดือนตุลาคม  2569  –`), Word dumped all horizontal slack into 4 ASCII spaces, producing a **`12.6 pt`** chasm after `]` and stranding `–` at the end of L17 before `กุมภาพันธ์ 2570` on L18!
3. **[P1-02] Zero `space_before` Above Subheadings `1.4.2` (L07) & `1.4.3` (L14)**:
   - **Visual & PDF Proof**:
     - `1.4.2` (`L07`, `y0 = 3.024"`) sits **`dy = 18.4 pt`** below L06 (`ตรวจสอบ PRAGMA integrity_check`) — *tighter* than normal body lines (`21.2 pt`), visually colliding with item 8!
     - `1.4.3` (`L14`, `y0 = 5.120"`) sits **`dy = 18.9 pt`** below L13 (`...การขยายระบบในอนาคต`) with zero visual separation!
   - **Root Cause**: `generate_spvc_docx.py:2744` emits `Heading 3` with `space_before_pt = 0.0` even when `blk_idx > 0`.
4. **[P1-04] Mid-Token Broken Installer Filename `(SPVC_Smart` / `Receipt_Setup_v2.0.0.exe)` (`P[210]`, L09→L10)**:
   - **Visual**: L09 ends with `(SPVC_Smart` and L10 starts with `Receipt_Setup_v2.0.0.exe)` — breaking `SmartReceipt` mid-token with no hyphen or underscore!
   - **Root Cause**: `add_identifier_zwsp()` (`generate_spvc_docx.py:458`) blindly injects `\u200b` at every camelCase boundary (`(?<=[a-z])(?=[A-Z])`) whenever `len(tok) >= 16`, even when the token ALREADY has `_` delimiters (`SPVC_SmartReceipt_Setup_v2.0.0.exe`).
5. **[P1-08c] Mild `thaiDistribute` Stretching on L03 (`avgG = 2.05 pt`) & L05 (`avgG = 2.16 pt`)**:
   - Caused by long unbreakable English/numeric tokens (`150 DPI`, `Dropdown`, `(.db และ .zip)`) pushing following Thai words to the next line.
6. **[P1-09c] Bare Foreign Technical Terms Without Thai-First Parentheses (OVEC p. 79 rule 6)**:
   - L05: `ตัวเลือก Dropdown 6 หมวด` → should be `ตัวเลือกรายการแบบเลื่อนลง (Dropdown) 6 หมวด`.
   - L06: `พร้อมตรวจสอบ PRAGMA integrity_check` → should be `พร้อมตรวจสอบความสมบูรณ์ของฐานข้อมูล (PRAGMA integrity_check)`.
   - L10–L12 (`1.4.2`): `%LocalAppData%\CollegeFinanceGodApp`, `portable.flag` are acceptable literal paths, though prefixing `แฟ้มพกพา (portable.flag)` improves OVEC compliance.

---

### Page 15 (`report_p15.png` — Body Page 5: §1.5 Items 4–6 & §1.6)

**Verified Compliant**:
- Page number **`5`** (`y0 = 1.089"`, `rm = 1.007"`) and continuation top margin (`L02 y0 = 1.547"`) are exact.
- Chapter ends cleanly at `yb = 9.020"` (`bm = 2.67"`, ~77% page fill — no sparse trailing page).

**Defects Found on P15**:
1. **[P1-03c] TWO Back-to-Back Mid-Compound Thai Word Splits on L15→L16 & L16→L17 (`P[221]`, §1.6 Item 1)**:
   - **Visual**:
     - L15 ends with `...มีระบบออกใบเสร็จรับเงินค่า` / L16 starts with `เทอมที่รวดเร็ว...` → **splits `ค่าเทอม` (`ค่า` | `เทอม`)**!
     - L16 ends with `...และการเขียนคำ` / L17 starts with `อ่านจำนวนเงินภาษาไทย` → **splits `คำอ่าน` (`คำ` | `อ่าน`)**!
   - **Root Cause**: Both `ค่าเทอม` and `คำอ่าน` are missing from `_THAI_PROTECTED_WORDS` in `generate_spvc_docx.py:273–317`, so `pythainlp newmm` inserted `\u200b` inside `ค่า\u200bเทอม` and `คำ\u200bอ่าน`, directly violating OVEC p. 79 rule 4 (*"ไม่ควรตัดส่วนท้ายของคำไปพิมพ์ในบรรทัดใหม่ เพราะอาจทำให้ความหมายเปลี่ยนไปหรือไม่ถูกต้องตามหลักภาษา"*).
2. **[P1-09d] Bare Table Name `audit_logs` in Formal Definition (L03, §1.5 Item 4) & `รายงานเอกซ์เซล` Inconsistency (L26)**:
   - L03: `ในตาราง audit_logs` → better as `ในตารางบันทึกประวัติ (audit_logs)`.
   - L26: `รายงานเอกซ์เซล` (consistent with Thai-first rule, contrast with bare `Excel` on P12 L03 & P13 L30).
3. **[P2-03] Content Completeness Polish in §1.5 & §1.6**:
   - **§1.5 (`นิยามศัพท์เฉพาะ`)**: Should add an operational definition for **ความพึงพอใจของผู้ใช้งาน** (explicitly measured in Objective 3 and Hypothesis 2 via the 4-domain, 16-item 5-level Likert questionnaire) and optionally **การกำหนดสิทธิ์ตามบทบาท (RBAC)**.
   - **§1.6 (`ประโยชน์ที่คาดว่าจะได้รับ`)**: Currently lists 4 operational/managerial benefits for SPVC; adding a 5th item covering **academic/institutional transferability** (e.g., เป็นต้นแบบและแนวทางในการพัฒนาระบบสารสนเทศงานการเงินสำหรับสถานศึกษาอาชีวศึกษาอื่น) strengthens alignment with OVEC Rubric 3.2/3.3.

---

## 4. Concrete Fix Specifications

### A. Generator Fixes (`SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py`)

#### Fix 1 (`P0-02`): Preserve Both Blank Lines Below Chapter Title (`line 2655`)
```python
# BEFORE (lines 2655-2658):
self._pop_trailing_blank_paragraph()
sec_space_before = 0.0
if not pbb and (sec_idx > 0 or intro_paras):
    sec_space_before = 24.0 if heading_style == "unnumbered" else 16.0

# AFTER:
# Never pop the 2 mandatory OVEC p. 80 blank lines emitted after the chapter title!
if pbb or sec_idx > 0 or intro_paras:
    self._pop_trailing_blank_paragraph()
sec_space_before = 0.0
if not pbb and (sec_idx > 0 or intro_paras):
    # Full 1-blank-line pitch (~21.5 pt) in numbered mode; 24 pt in OVEC unnumbered mode
    sec_space_before = 24.0 if heading_style == "unnumbered" else 21.0
```
*(Resolves both `P0-02` and `P1-06`.)*

#### Fix 2 (`P1-02`): Add Vertical Breathing Room Above Level-2/3 Subheadings (`lines 2732-2765`)
```python
elif btype in ("subheading", "heading"):
    lvl = int(blk.get("level") or 2)
    title = _safe_str(blk.get("title")).strip()
    in_toc = blk.get("in_toc", True)
    is_unnumbered = _safe_str(self.cfg.get("heading_style"), "numbered").strip().lower() == "unnumbered"
    if pbb:
        self._pop_trailing_blank_paragraph()
    # Add Word-suppressed space_before when subheading follows content (not immediately after H2)
    prev_is_heading = blk_idx > 0 and isinstance(blocks[blk_idx - 1], dict) and str(blocks[blk_idx - 1].get("type") or "").lower() in ("subheading", "heading")
    sub_space_before = 0.0 if (pbb or blk_idx == 0 or prev_is_heading) else 10.0
    if lvl <= 2:
        l2_indent = 0.75 if is_unnumbered else 0.50
        self.add_p(
            title,
            size_pt=float(self.cfg["h2_size"]),
            bold=True,
            align=WD_ALIGN_PARAGRAPH.LEFT,
            left_in=l2_indent,
            space_before_pt=sub_space_before,
            keep_with_next=True,
            page_break_before=pbb,
            style="Heading 3" if in_toc else None,
        )
    else:
        l3_indent = 1.00 if is_unnumbered else 0.75
        self.add_p(
            title,
            size_pt=float(self.cfg["h3_size"]),
            bold=True,
            align=WD_ALIGN_PARAGRAPH.LEFT,
            left_in=l3_indent,
            space_before_pt=sub_space_before,
            keep_with_next=True,
            page_break_before=pbb,
        )
```

#### Fix 3 (`P1-03`): Protect Thai Compounds & Prevent Stranded `การ`/`ความ` Prefixes (`lines 273-388`)
1. Add missing compounds to `_THAI_PROTECTED_WORDS`:
   ```python
   "ค่าเทอม", "คำอ่าน", "แจ้งเตือน", "การแจ้งเตือน", "รายภาคเรียน",
   "ผู้ใช้งาน", "ผู้จัดทำ", "วันเวลา", "ตัวชี้วัด", "ลูกหนี้", "ค้างชำระ",
   "ใบเสร็จรับเงินค่าเทอม", "การออกใบเสร็จ", "การเพิ่ม", "เอสคิวแอลไลต์",
   ```
2. In `add_thai_zwsp()` merge loop (around line 381), also fuse a bare `"การ"` or `"ความ"` token onto the immediately following token when `not allow_compound_split` so `การ` can never strand alone at line end (`(1) การ / ออกใบเสร็จ...`):
   ```python
   or (not allow_compound_split and merged[-1] in ("การ", "ความ", "ราย"))
   ```

#### Fix 4 (`P1-04`): Do Not Split PascalCase Inside Delimited Filenames (`line 457`)
```python
# BEFORE:
if len(tok.replace("\u200b", "")) >= 16 and not tok.startswith(("http://", "https://")):
    tok = re.sub(r"(?<=[a-z])(?=[A-Z])(?!\u200b)", "\u200b", tok)

# AFTER:
# Only camelCase-split pure undelimited identifiers (e.g. FinanceWebhookDispatcher),
# NOT snake_case filenames (e.g. SPVC_SmartReceipt_Setup_v2.0.0.exe) that already have '_' breaks!
raw_tok = tok.replace("\u200b", "")
if len(raw_tok) >= 16 and not raw_tok.startswith(("http://", "https://")) and not any(sep in raw_tok for sep in ("_", "/", "-")):
    tok = re.sub(r"(?<=[a-z])(?=[A-Z])(?!\u200b)", "\u200b", tok)
```

#### Fix 5 (`P1-05` & `P1-07`): Support `keep_with_next: true` on Paragraph Blocks (`line 2721`)
```python
if btype == "paragraph":
    text = str(blk.get("text") or "")
    if text:
        # Auto-keep lead-in paragraphs ending with 'ดังนี้' / 'ดังต่อไปนี้' / 'เพื่อ' attached to the following list
        kwn_para = bool(blk.get("keep_with_next", False))
        if not kwn_para and blk_idx + 1 < total_blks and isinstance(blocks[blk_idx + 1], dict):
            nxt_type = str(blocks[blk_idx + 1].get("type") or "").strip().lower()
            clean_end = text.strip().rstrip("*").strip()
            if nxt_type == "list" and clean_end.endswith(("ดังนี้", "ดังต่อไปนี้", "มีวัตถุประสงค์เพื่อ", "มีดังนี้")):
                kwn_para = True
        self.add_p(
            text,
            align=self._resolve_block_align(blk.get("align"), "th"),
            first_line_in=0.5,
            keep_with_next=kwn_para,
            page_break_before=pbb,
            parse_inline_bold=True,
        )
```

---

### B. YAML Content Fixes (`SPVC_Document/output/college_finance_project.yaml`)

1. **§1.1 (`line 130` — `P0-03`, `P2-04`)**:
   - Add page numbers and NBSPs to OVEC citations:
     - `ค่าธรรมเนียมอื่น\u00A0ๆ (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563\u00A0ข\u00A0: [หน้าจริง])`
     - `(วิทยาลัยอาชีวศึกษาสุพรรณบุรี. 2569\u00A0: [หน้าจริง])`
   - Standardize `Excel` to `เอกซ์เซล (Excel)` on first mention (`line 134`) and consistently use `เอกซ์เซล` or `Excel` throughout Ch. 1 (`P1-09`).
2. **§1.2 (`lines 139–146` — `P1-05`)**:
   - Change bold paragraph lead-in `**โครงงานวิจัยฉบับนี้มีวัตถุประสงค์เพื่อ**` to unbolded lead-in `โครงงานวิจัยฉบับนี้มีวัตถุประสงค์ ดังนี้` (with `keep_with_next: true`) so `"เพื่อ"` is NOT duplicated before `"1. เพื่อออกแบบ..."`, `"2. เพื่อทดสอบ..."`, `"3. เพื่อประเมิน..."`.
3. **§1.4.1 (`lines 173–175` — `P1-09`, `P2-02`, `P2-04`)**:
   - Item 6: Add English parenthetical `(Student & Academic Term Management)` for parity across all 8 modules.
   - Item 7: Use `ช่วงวันที่\u00A0พ.ศ.` and `รายงานเอกซ์เซล (.xlsx)`.
   - Item 8: Replace bare `Dropdown` with `รายการแบบเลื่อนลง (Dropdown)` and `PRAGMA integrity_check` with `คำสั่งตรวจสอบความสมบูรณ์ของฐานข้อมูล (PRAGMA integrity_check)`.
4. **§1.4.3 (`line 185` — `P0-01`, `P1-01`)**:
   - Confirm population scope with advisor & replace `[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]` cleanly with verified `N คน` (e.g., sync `334 คน` from `00_ตอบคำถามและกรอกข้อมูลจริง.txt` if college-wide population = 2,500 students + staff, OR revise both `1.4.3` and `3.1` to finance-office personnel count if Purposive Sampling is intended), always keeping the unit word `"คน"` and NBSP around date range `ตุลาคม\u00A02569–กุมภาพันธ์\u00A02570`.
5. **§1.5 & §1.6 (`lines 193–209` — `P1-09`, `P2-03`)**:
   - §1.5 Item 4: `ในตารางบันทึกประวัติ (audit_logs)`.
   - §1.5 Add Item 7: `**ความพึงพอใจของผู้ใช้งาน (User Satisfaction)** หมายถึง ระดับความคิดเห็นของเจ้าหน้าที่งานการเงินและผู้ใช้งานที่มีต่อระบบออกใบเสร็จรับเงินค่าเทอมใน 4 ด้าน ... วัดด้วยแบบสอบถามมาตราส่วนประมาณค่า 5 ระดับ`.
   - §1.6 Add Item 5: Academic/transferability benefit for other vocational colleges under OVEC.
