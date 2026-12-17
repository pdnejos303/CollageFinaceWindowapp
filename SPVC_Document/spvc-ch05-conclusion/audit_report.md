# Forensic Audit Report — Chapter 5 (`บทที่ 5 สรุปผลการวิจัย อภิปรายผล และข้อเสนอแนะ`)

- **Audited Artifact (DOCX):** `SPVC_Document/output/SPVC_Project_Report_CollegeFinanceGodApp.docx` (elements `[389]`–`[413]`)
- **Audited Artifact (PDF / Rendered PNGs):** `SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf`, pages **P45–P47** (document Arabic pages **35–37**; visually inspected `report_p45.png`, `report_p46.png`, `report_p47.png`)
- **Source YAML:** `SPVC_Document/output/college_finance_project.yaml` (`chapters[4]`, cross-checked against `chapters[0..3]` and `bibliography`)
- **Normative Standards:**
  - **OVEC National Manual** (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–81 — visually verified on `ovec_p22_m78.png`–`ovec_p25_m81.png` and `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` lines 686–798)
  - **SPVC Local Standard** (`SPVC_Document/SPVC_Doucment.txt`, ปวส. 5-chapter research report format `5.1`–`5.3`)
  - **Generator / Validator Baseline:** `SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py`, `lint_spvc_input.py`, `validate_spvc_docx.py`

---

## 1. Executive Summary & Defect Scorecard

Although both `lint_spvc_input.py` and `validate_spvc_docx.py` reported `"passed": true, "error_count": 0`, forensic visual + OOXML + cross-chapter inspection uncovered **11 distinct defects** across PDF pages P45–P47, including **3 critical (`P0`)** academic/structural failures and **4 visual/typographic (`P1`)** distortions:

| Severity | Count | Defect IDs | Summary |
| :--- | :---: | :--- | :--- |
| **P0 — Critical / Missing** | **3** | `P0-1`, `P0-2`, `P0-3` | (1) **Zero in-text citations** in `5.2` (total disconnect from Ch. 2 theory & 5 related studies) + omitted Objective 3 discussion; (2) `5.1` omits required population/sample/instruments/statistics summary + 5 unfilled placeholders & raw directive wording; (3) **Generator bug** (`_pop_trailing_blank_paragraph()` at line 2655) deletes 1 of the 2 mandatory blank lines after the Chapter 5 title (OVEC p. 80 rule 1 violation). |
| **P1 — Visual / Format Distortion** | **4** | `P1-1`, `P1-2`, `P1-3`, `P1-4` | (1) Visible `JUSTIFY` (`w:jc="both"`) word-space rivers in `5.1` item 3 on P45; (2) Missing `space_before` above `5.3.2` on P47 (`0 pt` — cramped against `5.3.1` item 3); (3) Mid-word Thai split **`ทัน` / `ที`** on P47 (distorts meaning to `"ทีหลัง"`, OVEC p. 79 rule 4), split identifier `database_` / `url` on P46, untranslated English jargon (OVEC p. 79 rule 6), single-word orphan trailing lines (`องค์กร`, `วันทำการ`), stranded `การ` prefixes, and unsafe ZWSP inside `อะตอมมิ\|ก`; (4) Missing `5.3` lead-in paragraph & non-canonical `5.3.1`/`5.3.2` titles. |
| **P2 — Polish & Tooling Gaps** | **4** | `P2-1`, `P2-2`, `P2-3`, `P2-4` | Colon punctuation consistency, minor Ch. 1.2/4.4 metric parity omissions (`17 ดัชนี`, `PBKDF2`, `SHA-256`, literal `(ตารางที่ 8)` instead of `{{ref:...}}`), optical right-margin micro-overhang (`0.95"` vs `1.00"`), and Chapter 5 blind spots in `lint_spvc_input.py` / `validate_spvc_docx.py`. |

### Verified Passing Controls (Confirmed Compliant)

| Control | Evidence (OOXML / PDF) | Status |
| :--- | :--- | :---: |
| **Portrait ISO A4 Geometry** | `[413]` `pgSz w="11906" h="16838" code="9" orient="portrait"`; PDF P45–P47 = `595.4 × 841.8 pt` (`8.27 × 11.69 in`) | **PASS** |
| **Section Margins** | `[413]` `pgMar top="2160" (1.50") left="2160" (1.50") right="1440" (1.00") bottom="1440" (1.00") header="1440" (1.00")` | **PASS** |
| **Opening Top Margin (`2.00"`)** | `[390]` `720 dxa` (`36 pt` = `0.50"`) exact spacer + `1.50"` top margin → `บทที่ 5` starts at `y = 145.4 pt` (`2.02"` from top edge, OVEC p. 79/80) | **PASS** |
| **Inverted-Triangle 2-Line Title** | `[391]` `Heading1` single paragraph (`<w:br/>` breaks): `บทที่ 5` (`20 pt`, `37.7 pt` wide) → `สรุปผลการวิจัย อภิปรายผล` (`18 pt`, `134.4 pt` wide, 24 chars) → `และข้อเสนอแนะ` (`18 pt`, `80.2 pt` wide, 13 chars); centered, bold+`bCs`, no underline (OVEC p. 80 rule 1) | **PASS** |
| **Page Number Suppression & Sequence** | `[413]` `<w:titlePg/>`: P45 (doc p. 35) has empty `header22.xml` (NO page number); P46 shows **`36`** and P47 shows **`37`** top-right at `1.00"` from top & right | **PASS** |
| **TOC Entry & Page Parity** | PDF p. 8 TOC lists `บทที่ 5 สรุปผลการวิจัย อภิปรายผล และข้อเสนอแนะ` (single line, p. 35), `5.1` (35), `5.2` (36), `5.3` (37), `5.3.1` (37), `5.3.2` (37) — 100% exact | **PASS** |
| **Font & Complex-Script Lock** | `TH Sarabun New` across all runs (`16 pt` body/H2/H3, `18 pt` subtitle, `20 pt` label), `w:b` + `w:bCs` paired on all bold Thai runs | **PASS** |
| **No Orphan Headings** | `Heading1`, `Heading2`, `Heading3` inherit `keepNext` + `keepLines` from `styles.xml`; zero stranded headings on P45–P47 | **PASS** |
| **Page Fill / Trailing Density** | P45 fill `96.2%` (27 lines, bottom `1.31"`), P46 fill `~99%` (31 lines, bottom `1.07"`), P47 fill `78.4%` (24 lines, bottom `2.93"`, `whitespace_bottom_pct: 25.1%`) — no sparse trailing page | **PASS** |

---

## 2. Forensic Page-by-Page Audit (P45–P47)

### Page 45 (Document Page 35 — Chapter 5 Opening & `5.1 สรุปผลการวิจัย`)

**Layout Telemetry (`report_p45.png` + OOXML `[390]`–`[397]` + PDF `595.4 × 841.8 pt`):**
- Header tokens: `[]` (page number properly hidden on opening page via `<w:titlePg/>`).
- Bounding box: `top = 145.4 pt (2.02")`, `bottom = 94.1 pt (1.31")`, `left = 108.4 pt (1.51")`, `right = 68.4 pt (0.95")`, 27 lines, `1,651` chars, body ink `14.62%`.
- Title block (`[391]`): `บทที่ 5` (`y = 145.4..161.6 pt`), `สรุปผลการวิจัย อภิปรายผล` (`y = 174.7..190.7 pt`, `w = 134.4 pt`), `และข้อเสนอแนะ` (`y = 198.4..210.6 pt`, `w = 80.2 pt`).
- Section `5.1` (`[393]`): `y = 243.4..257.6 pt`, flush-left `x = 108.4 pt (1.51")`.

**Defects Observed on Page 45:**

1. **`P0-3` — Only 1 Blank Line After Chapter 5 Title Instead of Mandatory 2 Blank Lines (OVEC p. 80 Rule 1)**
   - **Visual Observation (`report_p45.png`):** `5.1 สรุปผลการวิจัย` sits noticeably closer to `และข้อเสนอแนะ` than the first content block in Chapters 2, 3, and 4.
   - **OOXML Measurement:** Only **1** empty paragraph (`[392]`) exists between `[391]` (`Heading1`) and `[393]` (`Heading2`, `space_before = 0`). Vertical gap from baseline of `และข้อเสนอแนะ` (`y = 210.6 pt`) to top of `5.1` (`y = 243.4 pt`) is **`32.8 pt`** (~1 blank line), versus **2 empty paragraphs** (`~54 pt`) after Chapters 2 (`[233]–[234]`), 3 (`[268]–[269]`), 4 (`[340]–[341]`), and Bibliography (`[416]–[417]`).
   - **Root Cause (`generate_spvc_docx.py:2626, 2655`):** `build_chapters()` calls `add_opening_heading(..., blank_lines_after=2)` at line 2626, then immediately executes `self._pop_trailing_blank_paragraph()` unconditionally at line 2655 inside `for sec_idx, sec in enumerate(sections):`. Because Chapter 5 (and Chapter 1) has **no `intro_paragraphs`**, `_pop_trailing_blank_paragraph()` deletes the 2nd blank line of the chapter title!

2. **`P0-2` — Missing Opening Context in `5.1` (Population/Sample, Instruments, Statistics) & Unresolved Objective 3 Conclusion**
   - **Visual / Content Observation (`report_p45.png`, `[394]`–`[397]`):**
     - Lead-in paragraph `[394]` contains only 3 lines naming the project title and jumping straight to `"สามารถสรุปผลตามวัตถุประสงค์ได้ดังนี้"`. Standard SPVC/OVEC `5.1 สรุปผลการวิจัย` requires a concise 4–6 line contextual lead-in summarizing: **(a)** research objectives, **(b)** population (`2,500` persons, Ch. 3.1.1) & purposive sample (`[กรอกข้อมูลจริง: N]` persons, Ch. 3.1.2), **(c)** research instruments (software v2.0.0, 174-case Pytest suite, 16-item 4-domain 5-level Likert questionnaire, Ch. 3.2), and **(d)** data-analysis statistics (percentage, $\bar{x}$, S.D., บุญชม ศรีสะอาด 2560 criteria, Ch. 3.6) — concisely, without repeating tables.
     - Item 3 (`[397]`) contains **5 unfilled `[กรอกข้อมูลจริง: ...]` placeholders** (`N`, `ระดับ`, `ค่าเฉลี่ย Mean`, `ค่า S.D.`, `ด้านที่สูงสุด`) and terminates with an ungrammatical author-instruction fragment: **`"และเปรียบเทียบผลกับสมมติฐานข้อที่ 2"`** instead of a clean fill-in verdict placeholder (`"[กรอกข้อมูลจริง: ซึ่งเป็นไปตาม/ไม่เป็นไปตามสมมติฐานข้อที่ 2]"`).
     - Placeholder key inconsistency: Ch. 3.1.2 uses `[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]`, Ch. 4.3 Table 8 uses `[กรอกข้อมูลจริง]`, and Ch. 5.1 uses `[กรอกข้อมูลจริง: N]`.

3. **`P1-1` — Visible `JUSTIFY` (`w:jc="both"`) Word-Space Rivers in `5.1` Item 3**
   - **Visual Observation (`report_p45.png`, lines 23–27):** While items 1–2 (`[395]`, `[396]`) distribute smoothly via `thaiDistribute`, item 3 (`[397]`) exhibits stark, wide horizontal gaps between words on lines 23, 25, and 26:
     - Line 23: `ผู้ใช้งาน:      จากการเก็บแบบสอบถามกลุ่มตัวอย่าง` (giant stretched gap after `:`)
     - Line 25: `[กรอกข้อมูลจริง:   ระดับ]   (Mean   =   [กรอกข้อมูลจริง:   ค่าเฉลี่ย   Mean],   S.D.   =`
     - Line 26: `[กรอกข้อมูลจริง:    ค่า    S.D.])    โดยมีด้านที่ได้คะแนนสูงสุดคือ    [กรอกข้อมูลจริง:` (also splits `[กรอกข้อมูลจริง: ด้านที่สูงสุด]` across lines 26–27).
   - **OOXML Measurement:** `[397]` has `pPr.jc = "both"` (auto-switched from `"thaiDistribute"` by `generate_spvc_docx.py:2846-2850` when `_LONG_PLACEHOLDER_RE` matches), whereas `[395]` and `[396]` have `pPr.jc = "thaiDistribute"`. Fallback to `WD_ALIGN_PARAGRAPH.LEFT` (not `JUSTIFY`) avoids justification rivers completely until real survey numbers replace the placeholders.

4. **`P1-3` / `P2-3` — Minor `thaiDistribute` Stretch, Unsafe ZWSP Splits & Metric Parity Gaps on P45**
   - Line 10 (`5.1` item 1): Noticeable `thaiDistribute` stretch (`avgAllG = 1.96 pt`, 5 gaps $\ge 4\text{ pt}$) on `การเงิน ระบบออกใบเสร็จรายบุคคล 3 โหมด ระบบจัดใบเสร็จยกห้องเรียน บัตร` because `ลงทะเบียนรายวิชา` wrapped to line 11.
   - OOXML `[394]`: `add_thai_zwsp()` splits `ค่า|เทอม` inside `ใบเสร็จรับเงินค่า|เทอม` (safe here by luck, latent line-break risk).
   - Metric parity vs. Ch. 1.2 & Ch. 4.4 Table 9: item 1 omits `17 ดัชนี` and `Inno Setup 6`; item 2 omits `PBKDF2-HMAC-SHA-256` and `ลูกโซ่แฮช SHA-256` despite Obj. 2 explicitly covering *"ความมั่นคงปลอดภัย...และความสมบูรณ์ของข้อมูลทางบัญชี"*; item 3 hardcodes `(ตารางที่ 8)` instead of `{{ref:tbl_satisfaction}}` and uses English `Mean =` without Thai `ค่าเฉลี่ย`.

---

### Page 46 (Document Page 36 — `5.2 อภิปรายผลการวิจัย`)

**Layout Telemetry (`report_p46.png` + OOXML `[398]`–`[403]` + PDF `595.4 × 841.8 pt`):**
- Header token: `["36"]` at top-right `1.00"` from top & right (PASS).
- Bounding box: `top = 111.4 pt (1.55")`, `bottom = 76.9 pt (1.07")`, `left = 108.4 pt (1.51")`, `right = 68.4 pt (0.95")`, 31 lines, `2,007` chars, body ink `17.92%`.
- `5.2` (`[398]`): `Heading2`, `spacing.before = 320 dxa` (`16 pt`) — cleanly suppressed at page top so `5.2` starts flush at `y = 1.55"` (PASS).

**Defects Observed on Page 46:**

1. **`P0-1` — ZERO In-Text Citations Across Entire `5.2 อภิปรายผลการวิจัย` + Complete Omission of Objective 3 Discussion**
   - **Visual & Source Evidence (`report_p46.png` + `college_finance_project.yaml` `chapters[4].sections[1]`):**
     - Across all 4 numbered discussion points (`[400]`–`[403]`), there are **0 Author-Year citations** (`(ผู้แต่ง. พ.ศ. : หน้า)` or narrative citations). Every point merely re-describes the software's own implementation ("ช่วยแก้ปัญหา...ได้ตรงจุด", "ช่วยยกระดับความน่าเชื่อถือ...", "ช่วยลดระยะเวลาปฏิบัติงาน...") without ever comparing, corroborating, or contrasting findings against the **Chapter 2 theories (`2.1`), standards (`ISO/IEC 25010:2023`, `NIST SP 800-132`, `PDPA พ.ศ. 2562`, `Sommerville 2016`), or 5 related studies (`2.3`)**!
     - Furthermore, Objective 3 (User Satisfaction — Ch. 1.2 item 3 & Ch. 4.3 Table 8) has **zero discussion entry** in `5.2`. Instead, Point 4 discusses unexercised future-readiness hooks (`database_url`, `psycopg2-binary`, `FinanceWebhookDispatcher`), which belong under `5.3.2` or as a brief sub-point rather than replacing Objective 3 discussion.
   - **Required Ch. 2 ↔ Ch. 5 Citation Parity Map (All Already Present in `bibliography`):**
     - Point 1 (8-module design, `student_enrollments` + `snapshot_*`) → cite **ณรงค์ ทารัตน์, วิสุมาลี พรมสวัสดิ์ และธานินทร์ กองลุน (2562 : 14-28)**, **วรยุทธ วงศ์ประเสริฐ, นัฎจรี เจริญสุข และชูศักดิ์ เอกเพชร (2566 : 767-778)**, **สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา (2568)**, and **ซอมเมอร์วิลล์ (Sommerville. 2016 : 29-34)**.
     - Point 2 (3-Role RBAC, PBKDF2 120,000 rounds, PDPA masking, Soft-Void, SHA-256 hash chain) → cite **สุวาร์โน, เซียฮาน และลิม (Suwarno, Siahaan, and Lim. 2026 : 1417-1424)** (100% vs. 67% tamper detection), **สถาบันมาตรฐานและเทคโนโลยีแห่งชาติสหรัฐอเมริกา (National Institute of Standards and Technology. 2010 : 6-8)**, and **พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562 (2562 : 52-95)**.
     - Point 3 (DPI scaling, 100% Pytest 174/174, 0.28 s batch 30 receipts = 9.27 ms/receipt) → contrast with **พัชราพร ด่านธนธรณ์ และนันทวรรณ ชาญวิชา (2569)** (EnPay 100% success, 0% error, 1.5 s avg), **องค์การระหว่างประเทศว่าด้วยการมาตรฐาน (International Organization for Standardization. 2023)** (ISO/IEC 25010:2023), and **SQLite Consortium (2026)** (WAL mode).
     - Point 4 (Objective 3 — User Satisfaction & UI/UX, placeholder-gated) → tie to **บุญชม ศรีสะอาด (2560)** criteria, **พัชราพร ด่านธนธรณ์ และนันทวรรณ ชาญวิชา (2569)**, and **วรยุทธ วงศ์ประเสริฐ, นัฎจรี เจริญสุข และชูศักดิ์ เอกเพชร (2566 : 767-778)**.

2. **`P1-3` — Split Code Identifier `database_` / `url`, Untranslated Foreign Terms, Stranded `การ` Prefixes, Single-Word Trailing Orphan `องค์กร`, and Unsafe ZWSP `อะตอมมิ|ก`**
   - **Line 29–30 (`5.2` item 4, `[403]`):** `database_url` splits awkwardly across lines: `พร้อมเตรียมค่าคอนฟิก database_` (line 29) / `url และไลบรารี psycopg2-binary...` (line 30).
   - **Line 19 (`5.2` item 2, `[401]`):** Single-word orphan trailing line **`องค์กร`** (`w = 27.5 pt`, 6 chars alone on line 19). Similarly line 27 (`5.2` item 3, `[402]`): short trailing line **`อย่างชัดเจน`** (`w = 48.9 pt`).
   - **Lines 4 & 14 (`5.2` items 1 & 2):** Stranded 3-char Thai nominalization prefix **`การ`** at the very end of line 4 (`...ในใบเสร็จ: การ` / `สร้างตาราง...`) and line 14 (`...120,000 รอบ การ` / `ปกปิดเลขประจำตัว...`), visually detaching `การ` from its verb stem across lines.
   - **Line 5 (`5.2` item 1):** Long snake_case token `student_enrollments` causes visibly stretched gaps on `สร้างตาราง  student_enrollments  แยกออกจากตาราง  students  พร้อมเก็บ`.
   - **OOXML `[402]` run 3 (ticking time bomb):** `add_thai_zwsp()` emitted `'...ประสิทธิภาพ|แบบ|อะตอมมิ|ก:'` — placing a ZWSP *mid-word* before the final consonant `ก` of `อะตอมมิก`!
   - **OVEC p. 79 Rule 6 violations (untranslated foreign terms without Thai first):** `Snapshot`, `SQL FOREIGN KEY`, `Cascade`, `Soft-Void`, `Windows DPI Scaling`, `Per-Monitor DPI Awareness`, `database_url`, `psycopg2-binary`.

---

### Page 47 (Document Page 37 — End of `5.2` + `5.3 ข้อเสนอแนะ`)

**Layout Telemetry (`report_p47.png` + OOXML `[403]`–`[413]` + PDF `595.4 × 841.8 pt`):**
- Header token: `["37"]` at top-right `1.00"` from top & right (PASS).
- Bounding box: `top = 111.4 pt (1.55")`, `bottom = 211.2 pt (2.93")`, `left = 108.4 pt (1.51")`, `right = 68.4 pt (0.95")`, 24 lines, `1,424` chars, fill `78.4%` (`whitespace_bottom_pct: 25.1%`).
- `5.2` item 4 carryover (lines 1–3, `y = 111.4..164.8 pt`): 3 lines — legal split (4 lines on P46 + 3 lines on P47; no 1-line widow). `FinanceWebhookDispatcher` (line 1) and `notify_event_async()` (line 2) both render intact without mid-token splits (because `add_identifier_zwsp()` did not need to break them on these lines), though raw class/method identifiers in Thai prose still read overly code-heavy for an academic conclusion.

**Defects Observed on Page 47:**

1. **`P1-3` (Severe Typographic Bug) — Mid-Word Thai Split `ทัน` / `ที` Distorting Meaning (OVEC p. 79 Rule 4 Violation!)**
   - **Visual Observation (`report_p47.png`, lines 9–10, `5.3.1` item 2, `[407]`):**
     - Line 9 ends: `2. ควรเปลี่ยนรหัสผ่านบัญชีเริ่มต้นทั้ง 3 บทบาท (admin, finance และ auditor) ทัน`
     - Line 10 starts: `ทีหลังติดตั้งผ่านวิซาร์ดตั้งค่าเริ่มต้นครั้งแรก และกำหนดการเข้าใช้งานแยกตามบทบาท`
   - **Why It Matters:** Splitting **`ทันที`** ("immediately") leaves **`ทีหลัง`** ("later / afterward") at the start of line 10 — literally inverting the meaning at first glance! This directly violates **OVEC p. 79 rule 4**: *"ไม่ควรตัดส่วนท้ายของคำไปพิมพ์ในบรรทัดใหม่ เพราะอาจทำให้ความหมายเปลี่ยนไปหรือไม่ถูกต้องตามหลักภาษา"*.
   - **OOXML Cause:** `add_thai_zwsp()` emitted `ทัน|ที|หลัง|ติดตั้ง` because `ทันที` is not in the protected indivisible Thai word list.
   - **Related Latent ZWSP Splits on P47:** `[412]` (`5.3.2` item 3) contains `จัด|การบัญชี` (splitting `จัดการ` + `บัญชี` instead of `จัดการ|บัญชี`).

2. **`P1-2` — Missing Vertical `space_before` Above `5.3.2` Subheading (Visual Cramping)**
   - **Visual Observation (`report_p47.png`, lines 14–15):** `5.3.2 ข้อเสนอแนะสำหรับการวิจัยและพัฒนาต่อยอดในอนาคต` sits tightly pressed directly underneath `วันทำการ` (the last line of `5.3.1` item 3) with zero extra vertical separation.
   - **OOXML & PDF Measurement:**
     - `[404]` (`5.3 ข้อเสนอแนะ`, `Heading2`): `spacing.before = 320 dxa` (`16 pt`) → clean `26.1 pt` baseline-to-top separation from `5.2`.
     - `[409]` (`5.3.2`, `Heading3`): **`spacing.before = 0`** (`pPr={"style": "Heading3"}`) → only `10.6 pt` clear gap (`21.4 pt` baseline-to-baseline = 1 normal line) below `5.3.1` item 3!
   - **Root Cause (`generate_spvc_docx.py:2744-2753`):** `render_blocks()` renders `subheading` (`lvl <= 2`) without passing `space_before_pt` even when `blk_idx > 0` (sibling subheading following content).

3. **`P1-4` — Missing Lead-In Sentence Under `5.3` & Non-Canonical Subheading Wording**
   - `5.1` and `5.2` both open with a brief introductory paragraph before their lists, while `5.3 ข้อเสนอแนะ` jumps directly to `5.3.1` with zero lead-in sentence.
   - Current subheadings use `"5.3.1 ข้อเสนอแนะสำหรับการนำผลการวิจัยไปใช้งาน"` and `"5.3.2 ข้อเสนอแนะสำหรับการวิจัยและพัฒนาต่อยอดในอนาคต"`. While understandable, canonical SPVC/Thai research phrasing is:
     - `5.3.1 ข้อเสนอแนะในการนำผลการวิจัยไปใช้`
     - `5.3.2 ข้อเสนอแนะในการทำวิจัยครั้งต่อไป`

4. **`P1-3` / `P2-1` — Single-Word Trailing Orphan `วันทำการ` & Short Trailing `API ธนาคาร` + Stretch on Preceding Lines**
   - Line 13–14 (`5.3.1` item 3, `[408]`): Line 13 (`และตรวจสอบรายงานปิดยอดประจำวันเทียบกับยอดเงินสด/เงินโอนจริงทุกสิ้น`) stretches visibly (`avgAllG = 1.76 pt`) to strand a single word **`วันทำการ`** (`w = 39.6 pt`) on line 14.
   - Line 19–20 (`5.3.2` item 2, `[411]`): Short trailing line **`API ธนาคาร`** (`w = 51.2 pt`), with raw untranslated `API` (prefer `ส่วนต่อประสานโปรแกรมประยุกต์ (API) ของธนาคาร`).

---

## 3. Cross-Chapter Parity Audit Matrix (Ch. 1, 2, 3, 4 ↔ Ch. 5)

| Upstream Source | Expected in Chapter 5 | Actual in Chapter 5 | Parity Verdict |
| :--- | :--- | :--- | :---: |
| **Ch. 1.2 Obj. 1** (Design & develop offline desktop receipt system: POS 3 modes, batch, อศท.28, per-term student DB, official doc export) | `5.1` item 1 covers all capabilities + verified DB/installer counts from Ch. 4.4 Table 9 | Covers 8 modules, SQLite WAL 11 tables, PDF/DOCX/XLSX/PNG; omits `17 ดัชนี`, `Webhook`, `Inno Setup 6` | **PARTIAL (`P2-3`)** |
| **Ch. 1.2 Obj. 2 & Ch. 1.3 Hyp. 1** (Test efficiency, functionality, security, accounting integrity; pass rate $\ge 95\%$) | `5.1` item 2 reports 174/174 (100.00%, 66.00 s), 0.28 s batch (9.27 ms/receipt), security + audit integrity, Hyp. 1 verdict | Reports 174/174 (100.00%, 66.00 s), RBAC/PDPA, 0.28 s, Hyp. 1 PASS; omits `PBKDF2` & `SHA-256 hash chain` integrity verification | **PARTIAL (`P2-3`)** |
| **Ch. 1.2 Obj. 3 & Ch. 1.3 Hyp. 2** (Evaluate user satisfaction; target Mean $\ge 3.51$) | `5.1` item 3 summarizes survey $N$, overall $\bar{x}$/S.D./level, top domain, Hyp. 2 verdict; `5.2` discusses Obj. 3 | `5.1` has 5 unfilled placeholders + raw directive `"และเปรียบเทียบผลกับสมมติฐานข้อที่ 2"`; **`5.2` completely omits Obj. 3** | **FAIL (`P0-1`, `P0-2`)** |
| **Ch. 2.1–2.3 Literature & 5 Studies** (SDLC, ISO/IEC 25010, NIST 800-132, PDPA 2562, บุญชม 2560, สุคนธ์ฯ 2568, พัชราพรฯ 2569, วรยุทธฯ 2566, ณรงค์ฯ 2562, Suwarno et al. 2026) | `5.2` ties every discussion point back to Ch. 2 theories & studies using OVEC Author-Year citations `(ผู้แต่ง. พ.ศ. : หน้า)` | **0 citations in `5.2`** — zero references to any Ch. 2 concept, standard, or study | **FAIL (`P0-1`)** |
| **Ch. 3.1, 3.2, 3.6 Methods** (Pop 2,500; purposive sample $N$; 3 instruments; %, $\bar{x}$, S.D., บุญชม 2560) | `5.1` opening paragraph summarizes purpose, population/sample, instruments, and statistics concisely | Completely omitted in `[394]` (only states project title) | **FAIL (`P0-2`)** |
| **Ch. 4.3 Table 8 & Ch. 4.4 Table 9** | Cross-referenced cleanly via `{{ref:...}}`; placeholder keys match `apply_user_inputs.py` | Hardcoded `(ตารางที่ 8)`; placeholder key mismatch (`[กรอกข้อมูลจริง: N]` vs `[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]`) | **PARTIAL (`P0-2`, `P2-3`)** |

---

## 4. Concrete Fix Specifications

### 4.1 Generator Fixes (`SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py`)

1. **Fix `P0-3` — Preserve 2 Blank Lines After Chapter Titles Without `intro_paragraphs` (Line 2655):**
   ```python
   # generate_spvc_docx.py (around line 2653-2659)
   # BEFORE (bug: deletes 2nd blank line after Ch. 1 and Ch. 5 titles!)
   self._pop_trailing_blank_paragraph()
   sec_space_before = 0.0
   if not pbb and (sec_idx > 0 or intro_paras):
       sec_space_before = 24.0 if heading_style == "unnumbered" else 16.0

   # AFTER (keep 2 structural blank lines after chapter title when sec_idx == 0 and no intro_paras)
   sec_space_before = 0.0
   if sec_idx > 0 or intro_paras:
       self._pop_trailing_blank_paragraph()
       if not pbb:
           sec_space_before = 24.0 if heading_style == "unnumbered" else 16.0
   ```

2. **Fix `P1-2` — Add `space_before_pt` on Sibling L2 Subheadings (`5.3.2`) (Line 2744):**
   ```python
   # generate_spvc_docx.py (around line 2739-2754)
   if lvl <= 2:
       l2_indent = 0.75 if is_unnumbered else 0.50
       # Give sibling subheadings (e.g. 5.3.2 following 5.3.1's list) clean breathing room;
       # Word automatically suppresses space_before if the subheading lands at the top of a page.
       prev_is_heading = (
           blk_idx > 0
           and isinstance(blocks[blk_idx - 1], dict)
           and str(blocks[blk_idx - 1].get("type") or "").strip().lower() in ("subheading", "heading")
       )
       sub_space_before = 10.0 if (blk_idx > 0 and not pbb and not prev_is_heading) else 0.0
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
   ```

3. **Fix `P1-1` — Use `LEFT` Instead of `JUSTIFY` Fallback on Unfilled Long-Placeholder Paragraphs/Lists (Lines 1864 & 2847):**
   ```python
   # generate_spvc_docx.py:1864 (add_p) and :2847 (_render_list_items)
   # BEFORE: WD_ALIGN_PARAGRAPH.JUSTIFY  -> creates wide word-space rivers around [กรอกข้อมูลจริง: ...]
   # AFTER:  WD_ALIGN_PARAGRAPH.LEFT     -> clean ragged-right until real data replaces placeholders
   eff_list_align = (
       WD_ALIGN_PARAGRAPH.LEFT
       if (list_align == "thaiDistribute" and _LONG_PLACEHOLDER_RE.search(item_text))
       else list_align
   )
   ```

4. **Fix `P1-3` — Protect Indivisible Thai Words & Prevent Stranded `การ` in `add_thai_zwsp()` (Line 343+):**
   - Add `"ทันที"`, `"อะตอมมิก"`, `"ค่าเทอม"`, `"จัดการ"`, `"วันทำการ"`, `"ทุกประการ"`, `"อย่างชัดเจน"`, `"ใบเสร็จรับเงิน"`, `"สถานศึกษา"`, `"การสร้าง"`, `"การปกปิด"`, `"การจัดการ"` to the indivisible protected-token table in `add_thai_zwsp()` so PyThaiNLP/regex never emits `ทัน|ที`, `อะตอมมิ|ก`, `ค่า|เทอม`, `จัด|การบัญชี`, or strands standalone `การ` at line end.

### 4.2 Validator & Linter Hardening (`lint_spvc_input.py` & `validate_spvc_docx.py`)

| Tool | New Chapter 5 Gate to Add | Prevents |
| :--- | :--- | :--- |
| `lint_spvc_input.py` | Check `chapters[4]` (`5.2 อภิปรายฯ`): emit **ERROR** (or strict warning) if `5.2` contains `< 2` OVEC Author-Year in-text citations (`\([^()]*\d{4}[^()]*\)` or narrative `\(\d{4}`), and check that `5.1` item count $\ge$ `1.2` objective count. | `P0-1`, `P0-2` |
| `validate_spvc_docx.py` | Verify EVERY chapter `Heading1` (`บทที่ 1`–`บทที่ 5`) has exactly **2** empty paragraphs before the first `Heading2` or `intro_paragraph` (measured gap $\ge 45\text{ pt}$ in PDF). | `P0-3` |
| `validate_spvc_docx.py` | Add PDF line-pair check for forbidden Thai splits across adjacent lines (`ทัน` + `ที`, `ค่า` + `เทอม`, `จัด` + `การ`, standalone trailing `การ` / `ความ`) and flag 1-word trailing lines `< 32 pt` (`องค์กร`). | `P1-3` |
| `validate_spvc_docx.py` | Verify sibling `Heading3` paragraphs (`blk_idx > 0`, e.g., `5.3.2`) have `w:spacing/@w:before >= 160` (`8 pt`). | `P1-2` |

### 4.3 Source YAML Fix (`SPVC_Document/output/college_finance_project.yaml` — `chapters[4]`)

Replace `chapters[4]` with the fully compliant, literature-grounded structure below (preserving all verified metrics, fixing `P0-1`, `P0-2`, `P1-3`, `P1-4`, `P2-3`, using `{{ref:tbl_satisfaction}}` after adding `id: tbl_satisfaction` on Table 8, and keeping honest `[กรอกข้อมูลจริง: ...]` placeholders where empirical survey data is pending):

```yaml
- number: 5
  title: สรุปผลการวิจัย อภิปรายผล และข้อเสนอแนะ
  title_lines:
  - สรุปผลการวิจัย อภิปรายผล
  - และข้อเสนอแนะ
  sections:
  - id: '5.1'
    title: สรุปผลการวิจัย
    blocks:
    - type: paragraph
      text: การวิจัยเรื่องการพัฒนาระบบออกใบเสร็จรับเงินค่าเทอมแบบเดสก์ท็อปสำหรับงานการเงินและบัญชี
        วิทยาลัยอาชีวศึกษาสุพรรณบุรี (SPVC Smart Receipt Desktop System เวอร์ชัน 2.0.0)
        มีวัตถุประสงค์เพื่อออกแบบและพัฒนาระบบ ทดสอบประสิทธิภาพและความถูกต้อง และประเมินความพึงพอใจของผู้ใช้งาน
        ประชากรคือบุคลากรและผู้เกี่ยวข้องกับงานการเงินของวิทยาลัยอาชีวศึกษาสุพรรณบุรี
        จำนวน 2,500 คน กลุ่มตัวอย่างเลือกแบบเจาะจงจำนวน [กรอกข้อมูลจริง: N] คน
        เครื่องมือที่ใช้ในการวิจัยประกอบด้วยระบบซอฟต์แวร์ที่พัฒนาขึ้น ชุดทดสอบอัตโนมัติ
        Pytest จำนวน 174 กรณีทดสอบ และแบบประเมินความพึงพอใจมาตราส่วนประมาณค่า 5 ระดับ
        จำนวน 16 ข้อ วิเคราะห์ข้อมูลด้วยค่าร้อยละ ค่าเฉลี่ย และส่วนเบี่ยงเบนมาตรฐาน
        ตามเกณฑ์ของบุญชม ศรีสะอาด (2560 : 121) สามารถสรุปผลการวิจัยตามวัตถุประสงค์ได้ดังนี้
    - type: list
      style: numbered
      items:
      - '**ด้านการออกแบบและพัฒนาระบบ** ระบบสามารถทำงานแบบออฟไลน์ได้อย่างสมบูรณ์บนระบบปฏิบัติการวินโดวส์พร้อมตัวติดตั้ง
        Inno Setup 6 ประกอบด้วย 8 โมดูลหลัก ได้แก่ แดชบอร์ดภาพรวมการเงิน ระบบออกใบเสร็จรายบุคคล
        3 โหมด ระบบจัดใบเสร็จยกห้องเรียน บัตรลงทะเบียนรายวิชา (อศท.28) ฐานข้อมูลนักศึกษารายภาคเรียนพร้อมเปิดภาคเรียนใหม่และเลื่อนชั้นปีอัตโนมัติ
        ทะเบียนประวัติใบเสร็จพร้อมการยกเลิกแบบไม่ลบข้อมูล (Soft-Void) และบันทึกประวัติตรวจสอบ
        (Audit Log) คลังภาพใบเสร็จในโปรแกรม และหน้าตั้งค่าระบบพร้อมสำรองและกู้คืนข้อมูล
        โดยจัดเก็บข้อมูลในฐานข้อมูลเอสคิวไลต์ (SQLite 3) โหมด WAL จำนวน 11 ตาราง 17
        ดัชนี และส่งออกเอกสารราชการที่มีตราครุฑได้ครบ 5 ช่องทาง ได้แก่ PDF, DOCX, XLSX,
        PNG และเว็บฮุก (Webhook)'
      - '**ด้านการทดสอบประสิทธิภาพ ความถูกต้อง และความมั่นคงปลอดภัย** ผลการทดสอบอัตโนมัติด้วยชุดทดสอบ
        Pytest 8.3.4 จำนวน 8 ชุดทดสอบ รวม 174 กรณีทดสอบ ผ่านครบทั้ง 174 กรณี (ร้อยละ
        100.00) ภายในเวลา 66.00 วินาที ครอบคลุมฐานข้อมูล การเข้ารหัสรหัสผ่าน PBKDF2-HMAC-SHA-256
        สิทธิ์ผู้ใช้งาน 3 บทบาท (RBAC) การปกปิดข้อมูลส่วนบุคคลตามกฎหมายคุ้มครองข้อมูลส่วนบุคคล
        (PDPA) การตรวจสอบความสมบูรณ์ของลูกโซ่แฮช SHA-256 ตัวส่งออกเอกสาร คลังภาพ การเชื่อมโยงข้อมูล
        การเลื่อนชั้นปี ระบบสอนใช้งาน และส่วนติดต่อผู้ใช้ พร้อมผลการทดสอบเชิงปฏิบัติงานในการออกใบเสร็จยกห้องเรียน
        30 ฉบับและส่งออกเอกสาร PDF 30 หน้าเสร็จสิ้นภายในเวลาเฉลี่ย 0.28 วินาที (9.27
        มิลลิวินาทีต่อฉบับ) สูงกว่าเกณฑ์ร้อยละ 95 ซึ่งเป็นไปตามสมมติฐานข้อที่ 1'
      - '**ด้านการประเมินความพึงพอใจของผู้ใช้งาน** จากการเก็บรวบรวมแบบสอบถามกลุ่มตัวอย่างจำนวน
        [กรอกข้อมูลจริง: N] คน ({{ref:tbl_satisfaction}}) พบว่าผู้ใช้งานมีความพึงพอใจโดยรวมอยู่ในระดับ
        [กรอกข้อมูลจริง: ระดับ] (ค่าเฉลี่ย = [กรอกข้อมูลจริง: ค่าเฉลี่ย Mean], ส่วนเบี่ยงเบนมาตรฐาน
        = [กรอกข้อมูลจริง: ค่า S.D.]) โดยมีด้านที่ได้คะแนนเฉลี่ยสูงสุดคือ [กรอกข้อมูลจริง:
        ด้านที่สูงสุด] [กรอกข้อมูลจริง: ซึ่งเป็นไปตาม/ไม่เป็นไปตามสมมติฐานข้อที่ 2]'
  - id: '5.2'
    title: อภิปรายผลการวิจัย
    blocks:
    - type: paragraph
      text: จากผลการพัฒนาระบบ การทดสอบประสิทธิภาพ และการประเมินความพึงพอใจ เมื่อนำมาเปรียบเทียบกับแนวคิด ทฤษฎี และงานวิจัยที่เกี่ยวข้องในบทที่ 2 มีประเด็นสำคัญที่อภิปรายผลได้ 4 ประการ ดังนี้
    - type: list
      style: numbered
      items:
      - '**ด้านสถาปัตยกรรม 8 โมดูลและการออกแบบฐานข้อมูลแยกยอดรายภาคเรียน** การพัฒนาระบบตามกระบวนการวงจรการพัฒนาระบบของซอมเมอร์วิลล์
        (Sommerville. 2016 : 29-34) ร่วมกับการแยกตารางลงทะเบียนรายภาคเรียนออกจากทะเบียนนักศึกษาหลักและบันทึกภาพข้อมูลผู้ชำระ
        (Snapshot) ไว้ในใบเสร็จทุกฉบับ ช่วยป้องกันข้อมูลประวัติย้อนหลังคลาดเคลื่อนเมื่อเปิดภาคเรียนใหม่หรือเลื่อนชั้นปี
        ซึ่งสอดคล้องกับงานวิจัยของณรงค์ ทารัตน์, วิสุมาลี พรมสวัสดิ์ และธานินทร์ กองลุน
        (2562 : 14-28) ที่ออกแบบระบบใบรับอิเล็กทรอนิกส์เชิงโครงสร้าง 8 โมดูล และสอดคล้องกับสุคนธ์
        บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา (2568) รวมถึงวรยุทธ วงศ์ประเสริฐ, นัฎจรี เจริญสุข
        และชูศักดิ์ เอกเพชร (2566 : 767-778) ที่ยืนยันว่าการรวมศูนย์คลังอัตราค่าธรรมเนียมและระบบรายงานปิดยอดประจำวันช่วยลดความซ้ำซ้อนและความผิดพลาดในงานการเงินสถานศึกษาได้จริง'
      - '**ด้านความโปร่งใสและความมั่นคงปลอดภัยทางบัญชีครบวงจร** การบังคับใช้สิทธิ์ผู้ใช้งาน
        3 บทบาททั้งในชั้นฐานข้อมูลและส่วนติดต่อผู้ใช้ การเข้ารหัสรหัสผ่านด้วยอัลกอริทึม
        PBKDF2-HMAC-SHA-256 จำนวน 120,000 รอบตามข้อแนะนำของสถาบันมาตรฐานและเทคโนโลยีแห่งชาติสหรัฐอเมริกา
        (National Institute of Standards and Technology. 2010 : 6-8) การปกปิดเลขประจำตัวประชาชนและเลขบัญชีธนาคารตามพระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล
        พ.ศ. 2562 (2562 : 52-95) ควบคู่กับการยกเลิกใบเสร็จแบบไม่ลบข้อมูลและลูกโซ่แฮช
        SHA-256 ช่วยยกระดับความน่าเชื่อถือของระบบเดสก์ท็อปให้ตรวจสอบย้อนหลังได้ครบถ้วน
        ซึ่งสอดคล้องกับผลการศึกษาของสุวาร์โน, เซียฮาน และลิม (Suwarno, Siahaan, and Lim.
        2026 : 1417-1424) ที่พิสูจน์ว่าบันทึกประวัติการตรวจสอบแบบลูกโซ่แฮชสามารถตรวจจับการแก้ไขดัดแปลงข้อมูลได้ครบถ้วนร้อยละ
        100 สูงกว่าระบบบันทึกประวัติแบบดั้งเดิมอย่างมีนัยสำคัญ'
      - '**ด้านประสิทธิภาพการประมวลผล ความแม่นยำของการทดสอบ และคุณภาพตามมาตรฐานสากล**
        ผลการทดสอบอัตโนมัติผ่านครบทั้ง 174 กรณีทดสอบ (ร้อยละ 100.00) และการประมวลผลออกใบเสร็จยกห้องเรียน
        30 ฉบับพร้อมส่งออกเอกสาร PDF ภายในเวลาเฉลี่ย 0.28 วินาที (9.27 มิลลิวินาทีต่อฉบับ)
        บนฐานข้อมูลเอสคิวไลต์โหมด WAL (SQLite Consortium. 2026) ร่วมกับการรองรับการขยายหน้าจอความละเอียดสูง
        (Per-Monitor DPI Awareness) สะท้อนคุณภาพด้านความถูกต้องเชิงฟังก์ชัน สมรรถนะ และความสามารถในการใช้งานตามกรอบมาตรฐาน
        ISO/IEC 25010:2023 (International Organization for Standardization. 2023)
        และสอดคล้องกับงานวิจัยของพัชราพร ด่านธนธรณ์ และนันทวรรณ ชาญวิชา (2569) ที่พบว่าระบบออกใบเสร็จอิเล็กทรอนิกส์ที่มีอัตราความสำเร็จร้อยละ
        100 และอัตราข้อผิดพลาดร้อยละ 0 ช่วยลดระยะเวลาปฏิบัติงานของเจ้าหน้าที่การเงินในช่วงรับชำระค่าธรรมเนียมได้อย่างชัดเจน
        โดยสถาปัตยกรรมฐานข้อมูลและตัวส่งการแจ้งเตือนแบบอะซิงโครนัสยังเตรียมความพร้อมสำหรับการขยายสู่ระบบเครือข่ายในอนาคต'
      - '**ด้านความพึงพอใจของผู้ใช้งานต่อระบบที่พัฒนาขึ้น** ผลการประเมินความพึงพอใจจากกลุ่มตัวอย่างจำนวน
        [กรอกข้อมูลจริง: N] คน ซึ่งมีคะแนนเฉลี่ยรวมอยู่ในระดับ [กรอกข้อมูลจริง: ระดับ]
        ([กรอกข้อมูลจริง: ค่าเฉลี่ย Mean], ส่วนเบี่ยงเบนมาตรฐาน [กรอกข้อมูลจริง: ค่า S.D.])
        [กรอกข้อมูลจริง: อธิบายเหตุผลที่ด้านที่ได้คะแนนสูงสุดได้รับการประเมินดี เช่น ความรวดเร็วในการออกใบเสร็จยกห้องเรียนและคำอ่านจำนวนเงินภาษาไทยอัตโนมัติ]
        ซึ่งสอดคล้องกับเกณฑ์การแปลความหมายของบุญชม ศรีสะอาด (2560 : 121) และเป็นไปในทิศทางเดียวกับผลการศึกษาของพัชราพร
        ด่านธนธรณ์ และนันทวรรณ ชาญวิชา (2569) และวรยุทธ วงศ์ประเสริฐ, นัฎจรี เจริญสุข
        และชูศักดิ์ เอกเพชร (2566 : 767-778) ที่พบว่าบุคลากรสถานศึกษามีความพึงพอใจและความต้องการใช้ระบบสารสนเทศทางการเงินที่ใช้งานง่ายและลดภาระงานเอกสารซ้ำซ้อนอยู่ในระดับมากถึงมากที่สุด'
  - id: '5.3'
    title: ข้อเสนอแนะ
    blocks:
    - type: paragraph
      text: จากผลการวิจัยและการอภิปรายผล คณะผู้จัดทำมีข้อเสนอแนะแบ่งออกเป็น 2 ด้าน ดังนี้
    - type: subheading
      level: 2
      title: 5.3.1 ข้อเสนอแนะในการนำผลการวิจัยไปใช้
    - type: list
      style: numbered
      items:
      - งานการเงินและบัญชีควรกำหนดนโยบายการสำรองข้อมูลชุดเต็มรูปแบบ (.zip) ลงในสื่อจัดเก็บข้อมูลภายนอกหรือพื้นที่คลาวด์ของวิทยาลัยฯ
        อย่างน้อยสัปดาห์ละ 1 ครั้ง ควบคู่กับระบบสำรองอัตโนมัติเมื่อปิดโปรแกรม
      - ผู้ดูแลระบบควรเปลี่ยนรหัสผ่านบัญชีเริ่มต้นทั้ง 3 บทบาท (admin, finance และ auditor)
        ในทันทีหลังติดตั้งผ่านวิซาร์ดตั้งค่าเริ่มต้นครั้งแรก พร้อมกำหนดสิทธิ์การเข้าใช้งานแยกตามบทบาทอย่างเคร่งครัดก่อนใช้งานจริง
      - งานการเงินควรตั้งค่าช่วงเลขที่ใบเสร็จและเล่มที่ใบเสร็จให้ตรงกับทะเบียนคุมใบเสร็จของวิทยาลัยฯ
        และตรวจสอบรายงานปิดยอดประจำวันเทียบกับยอดเงินสดและเงินโอนจริงทุกสิ้นวันทำงาน
    - type: subheading
      level: 2
      title: 5.3.2 ข้อเสนอแนะในการทำวิจัยครั้งต่อไป
    - type: list
      style: numbered
      items:
      - ควรพัฒนาชั้นการเข้าถึงฐานข้อมูลแบบรองรับโพสต์เกรสคิวแอล (PostgreSQL) เต็มรูปแบบ
        เพื่อให้เครื่องรับชำระเงินหลายเคาน์เตอร์สามารถออกใบเสร็จพร้อมกันบนฐานข้อมูลกลางภายในเครือข่ายท้องถิ่น
        (LAN) ของวิทยาลัยฯ ได้
      - ควรพัฒนาการสร้างคิวอาร์โค้ดพร้อมเพย์มาตรฐาน EMVCo (PromptPay QR Code) แบบไดนามิกตามยอดเงินสุทธิในใบเสร็จ
        พร้อมระบบตรวจสอบหลักฐานการโอนเงินอัตโนมัติผ่านส่วนต่อประสานโปรแกรมประยุกต์
        (API) ของธนาคาร
      - ควรพัฒนาหน้าจอจัดการบัญชีผู้ใช้งาน (User Management UI) สำหรับเพิ่ม ระงับ และรีเซ็ตรหัสผ่านเจ้าหน้าที่แต่ละรายโดยตรงในระบบ
        รวมถึงพัฒนาระบบใบเสร็จรับเงินอิเล็กทรอนิกส์พร้อมลายมือชื่อดิจิทัล (e-Receipt)
```
