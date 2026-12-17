# Forensic Audit Report — Chapter 3 (บทที่ 3 วิธีดำเนินการวิจัย)

- **Target Document:** `SPVC_Document/output/SPVC_Project_Report_CollegeFinanceGodApp.docx` & `SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf`
- **Source Config & Generators Audited:**
  - `SPVC_Document/output/college_finance_project.yaml` (Lines 326–528)
  - `SPVC_Document/output/figures/generate_diagrams.py` (`fig1`–`fig5`)
  - `SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py` (OMML, Gantt arrows, figures, tables)
- **Audited Page Range:** **PDF Pages 23–32** (Report Arabic Pages **13–22**; 10 pages total)
- **Standards Referenced:**
  - `SPVC_Document/SPVC_Doucment.txt` (Lines 13–19: `3.1`–`3.6`)
  - OVEC Official Manual (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, `ovec_p16_m72.png`, `ovec_p17_m73.png`, `ovec_p21_m77.png`, `ovec_p23_m79.png`–`ovec_p26_m82.png`, and `SPVC_Document/คู่มือการสร้างและฟอรแมท.md`)
  - `SPVC_Document/spvc-project-doc/references/spvc_formatting_rules.md` & `spvc_structure_and_rubric.md`

---

## 1. Executive Summary & Defect Tally

Chapter 3 passes automated structural validation (`validate_spvc_docx.py` → `passed: true`, strict Portrait A4 `11906×16838 dxa` throughout, exact `3.1`–`3.6` sequence, crisp 300-DPI black-arrow 18-week Gantt table with zero wrapped week numbers, native Word OMML equations, and accurate บุญชม ศรีสะอาด 2560 Likert attribution). **However, direct visual inspection of rendered pages P23–P32 paired with OOXML geometry analysis revealed 19 concrete defects (7 `P0` Critical/Missing, 9 `P1` Visual/Format Distortions, 3 `P2` Polish items)** that automated checks missed — most critically **microscopic `3.0–4.0 pt` unreadable text across 4 of 5 diagrams**, **clipped relationship pills (`udent_id`, `stu_cod`) in the ER Diagram**, a **stray `1.85"` page-top drop on P26**, an **orphaned equation `(3.4)` split across P31→P32**, a **methodological population mismatch (`2,500` people)**, and **unfulfilled 5-phase SDLC & IOC rubric descriptions**.

| Severity | Count | Key Issues |
| :--- | :---: | :--- |
| **P0 — Critical / Missing** | **7** | `fig1/2/3/5` microscopic `3.06–4.14 pt` printed text; `fig4` ER diagram clipped pills (`udent_id`, `stu_cod`); orphaned equation `(3.4)` split across P31→P32; `3.1.1` population logic mismatch (`2,500` staff vs students); unfilled `[กรอกข้อมูลจริง]` sample/IOC placeholders; missing 5-phase SDLC enumeration in `3.4`; missing IOC `+1/0/-1` rubric & revision step in `3.3` |
| **P1 — Visual / Format Distortion** | **9** | P26 stray `1.85"` page-top drop from `add_blank_line(1)` after `fig1`; severe `JUSTIFY` rivers on placeholder paragraphs (P23 `3.1.2`, P24 `3.3` item 3); Table 3 column 2 text hugging vertical borders (`left=10 dxa` global); OMML upright variables + `S. D.` spacing + missing `เมื่อ ... แทน ...` blocks below equations + `ดัง สมการที่` double-space bug + fake-paragraph numbering in `3.6`; `0 ชุด`/`0 รายการ` dummy budget rows & missing note in Table 4; P24/P28/P29/P32 whitespace imbalances |
| **P2 — Polish** | **3** | `fig3` UC6 RBAC precision for `AUDITOR`; `fig4` missing cardinality labels on 4 gutter lanes & missing `academic_terms -> student_course_registrations` ref; sequential-only Gantt arrows in Table 3 + consistent `ที่มา:` policy across `ภาพที่ 1`–`5` |

---

## 2. OOXML & PDF Geometry Baseline (P23–P32)

### 2.1 Section & Page Metrics

All Chapter 3 elements (`body[265..337]`) live inside a single Portrait ISO A4 section (`w:pgSz w="11906" h="16838" code="9" orient="portrait"`, `w:pgMar top="2160" left="2160" right="1440" bottom="1440" header="1440" footer="720"`, `<w:titlePg/>` enabled).

| PDF Page | Arabic Page | Header | Rendered Margins (in) `T / B / L / R` | Lines / Chars | Images | Bottom WS % | Visual Verdict |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **P23** | 13 | *(hidden)* | `2.02 / 1.22 / 1.50 / 0.95` | 25 / 1,498 | 0 | 10.4% | Top `2.0"` OK; `3.1.1` logic error; `3.1.2` placeholder + `JUSTIFY` rivers |
| **P24** | 14 | `14` | `1.55 / 2.62 / 1.50 / 0.95` | 25 / 1,593 | 0 | 22.4% | Severe `JUSTIFY` rivers in `3.3` #3; missing IOC `+1/0/-1`; forced break leaves 22.4% gap |
| **P25** | 15 | `15` | `1.55 / 1.14 / 1.50 / 0.95` | 17 / 1,251 | 1 (`ภาพที่ 1`) | 9.7% | Missing 5 SDLC phases in `3.4`; `fig1` text microscopic (`3.3–4.0 pt`) |
| **P26** | 16 | `16` | **`1.85`** `/ 1.13 / 1.50 / 0.95` | 16 / 1,180 | 1 (`ภาพที่ 2`) | 9.7% | **STRAY `1.85"` TOP DROP** from `[P 291]` blank line; `fig2` labels microscopic (`3.5 pt`) |
| **P27** | 17 | `17` | `1.55 / 1.34 / 1.50 / 0.95` | 16 / 1,107 | 1 (`ภาพที่ 3`) | 11.4% | `fig3` text microscopic (`3.06–3.96 pt`); UC6 RBAC ambiguity |
| **P28** | 18 | `18` | `8.70* / 2.51 / 1.52 / 0.97` | 2 / 122 | 1 (`ภาพที่ 4`) | 21.5% | Font readable (`6.0–6.9 pt`), **BUT** 4 gutter badges clipped (`udent_id`, `stu_cod`) |
| **P29** | 19 | `19` | `1.55 / 2.33 / 1.50 / 0.95` | 13 / 809 | 1 (`ภาพที่ 5`) | 19.9% | `fig5` text microscopic (`3.42–4.14 pt`); `3.4.6` split from Table 3 |
| **P30** | 20 | `20` | `1.51 / 1.61 / 1.50 / 1.04` | 32 / 1,207 | 7 (arrows) | 13.8% | Gantt arrows & week `1..18` crisp! Col 2 hugs border (`10 dxa`); Table 4 has `0 ชุด`/`0 รายการ` |
| **P31** | 21 | `21` | `1.53 / 1.24 / 1.50 / 0.95` | 34 / 1,612 | 0 | 10.6% | **Eq `(3.4)` lead-in orphaned at bottom**; `ดัง สมการที่` space; upright OMML; fake list in `3.6` |
| **P32** | 22 | `22` | `1.54 / 5.66 / 1.50 / 0.95` | 16 / 665 | 0 | 48.4% | Detached Eq `(3.4)` at top (`S. D.`, spacing); Table 5 Likert accurate; 48.4% bottom WS |

*\*On P28, `top = 8.70"` measures the first text line (the centered caption below the `7.184"` tall ER image).*

### 2.2 Diagram Printed Font-Size Audit (`fig1`–`fig5`)

Printed point size on paper is mathematically exact: $\text{pt}_{\text{print}} = \frac{\text{font\_px}}{\text{canvas\_w\_px}} \times \text{width\_in} \times 72$. For Thai text with stacked vowels/tone marks (`ิ ี ึ ื ุ ู ่ ้ ๊ ๋`) on Portrait A4, **minimum legible print size is `6.5 pt` (body) and `8.0 pt` (headers)**.

| Figure | Media / Source | Canvas (px) | Placed Size (in) | Eff. DPI | Title / Header (pt) | Body / Sub-label (pt) | Smallest Text (pt) | Legibility Verdict |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **ภาพที่ 1** (P25) | `image2.png` / `fig1` | `2200 × 1520` | `5.60 × 3.87` | `393` | `4.58–4.95 pt` | `3.48–4.03 pt` | **`3.30 pt`** | **FAIL (P0)** — Microscopic |
| **ภาพที่ 2** (P26) | `image3.png` / `fig2` | `2300 × 1460` | `5.60 × 3.55` | `411` | `4.56 pt` | `3.51–3.86 pt` | **`3.51 pt`** | **FAIL (P0)** — Microscopic |
| **ภาพที่ 3** (P27) | `image4.png` / `fig3` | `2240 × 1480` | `5.60 × 3.70` | `400` | `4.86 pt` | `3.42–3.96 pt` | **`3.06 pt`** | **FAIL (P0)** — Unreadable legend |
| **ภาพที่ 4** (P28) | `image5.png` / `fig4` | `1400 × 1880` | `5.35 × 7.18` | `262` | `6.88 pt` | `5.78–6.05 pt` | **`4.68 pt`** (clipped) | **MIXED** — Tables readable, **pills clipped (P0)** |
| **ภาพที่ 5** (P29) | `image6.png` / `fig5` | `2240 × 1440` | `5.60 × 3.60` | `400` | `4.14–5.04 pt` | `3.60 pt` | **`3.42 pt`** | **FAIL (P0)** — Microscopic |

### 2.3 Table OOXML Audit (`ตารางที่ 3, 4, 5`)

| Table | PDF Page | Grid (`cols × rows`) | Total Width | Cell Margins `T/B/L/R` (dxa) | Font (`sz`) | Header Flags | Borders | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **ตารางที่ 3** (18-Wk Gantt) | P30 | `20 × 10` (`475, 2901, 18×274`) | `8308 dxa` (`5.769"`) | `20 / 20 / 10 / 10` | `11.5 pt` (`23`) | 3 rows `tblHeader` + `kn=True` | `full_grid` (`6/4`) | Arrows & `1..18` crisp; **Col 2 hugs border (P1)** |
| **ตารางที่ 4** (Budget) | P30 | `4 × 6` (`792, 4031, 1800, 1685`) | `8308 dxa` (`5.769"`) | `36 / 36 / 75 / 75` | `16 pt` (default) | 1 row `tblHeader` + `kn=True` | `full_grid` (`6/4`) | Layout crisp; **`0 ชุด`/`0 รายการ` dummy rows (P1)** |
| **ตารางที่ 5** (Likert Scale) | P32 | `3 × 6` (`2088, 2376, 3844`) | `8308 dxa` (`5.769"`) | `14 / 14 / 50 / 50` | `14 pt` (`28`) | 1 row `tblHeader` + `kn=True` | `full_grid` (`6/4`) | **PASS** — Exact บุญชม ศรีสะอาด (2560:121) |

---

## 3. Page-by-Page Forensic Findings & Fix Specifications

### Page 23 (Arabic p. 13) — Opening Page, `3.1`, `3.2` (Items 1–2)

- **[P0-1] Population Definition Contradicts Number `2,500 คน` (`3.1.1 ประชากร`)**
  - **Visual / Text Evidence:** `[P 273]` defines the population as *"เจ้าหน้าที่งานการเงินและบัญชี ครูผู้ปฏิบัติหน้าที่รับชำระค่าบำรุงการศึกษา บุคลากรฝ่ายบริหารทรัพยากร และผู้ที่เกี่ยวข้องกับการใช้งานระบบการเงินของวิทยาลัยอาชีวศึกษาสุพรรณบุรี จำนวน 2,500 คน"*. A vocational college has ~10–30 finance/admin staff and ~150–250 faculty, NOT 2,500 finance staff; `2,500` only makes sense if students (`นักเรียน นักศึกษา`) are included, yet students do not operate the desktop receipt software.
  - **Fix Spec (YAML `3.1.1` & `1.4.3`):** Separate clearly: either state the exact staff population directly involved in tuition receipting/finance administration (`เจ้าหน้าที่งานการเงินและบัญชี ครูผู้รับชำระเงิน และบุคลากรฝ่ายบริหารทรัพยากร จำนวน [กรอกข้อมูลจริง: จำนวนบุคลากรทั้งหมด] คน` — matching `user_inputs/01_ข้อมูลโครงงานและผู้จัดทำ.txt`), OR if keeping `2,500 คน` as total college stakeholders, explicitly break it down (`ประกอบด้วยบุคลากรและเจ้าหน้าที่ที่เกี่ยวข้องจำนวน ... คน และนักเรียนนักศึกษาผู้รับบริการจำนวน ... คน รวมประมาณ 2,500 คน`) so `3.1.1` and `1.4.3` remain 100% logically defensible.
- **[P0-2] Unfilled Empirical Placeholders (`3.1.2`, `3.3`, `3.5`)**
  - **Evidence:** P23 `[P 275]` contains `[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]` and `[กรอกข้อมูลจริง: เช่น หัวหน้างานการเงินและผู้ตรวจสอบ]`; P24 `[P 284]` has `[กรอกข้อมูลจริง: 3 ท่านและวุฒิการศึกษา]` and `[กรอกข้อมูลจริง: ช่วงค่า IOC]`; P31 `[P 322]` has `[กรอกข้อมูลจริง: N]`.
  - **Fix Spec:** Populate via `SPVC_Document/user_inputs/apply_user_inputs.py` once actual field numbers are confirmed; ensure `N` is synchronized identically across Abstract TH/EN, `1.4.3`, `3.1.2`, `3.5`, `4.3`, `5.1`, and add explicit Purposive Sampling inclusion criteria in `3.1.2`.
- **[P1-1] Irregular Word-Spacing Rivers on `3.1.2` (`jc="both"`)**
  - **Visual / OOXML Evidence:** `[P 275]` switches from `thaiDistribute` to `jc="both"` due to unbreakable `[กรอกข้อมูลจริง: ...]` tokens, producing wide horizontal gaps on lines 1–3 of `report_p23.png`.
  - **Fix Spec (`generate_spvc_docx.py`):** When falling back from `thaiDistribute` on paragraphs containing long `[กรอกข้อมูลจริง: ...]` placeholders (`>= 20` chars), fall back to `WD_ALIGN_PARAGRAPH.LEFT` (or keep short placeholders like `[กรอกข้อมูลจริง: N]`) instead of `JUSTIFY` (`both`), eliminating rivers in draft builds.

### Page 24 (Arabic p. 14) — `3.2` (Item 3), `3.3`

- **[P0-3] Missing IOC Scoring Criteria (`+1 / 0 / -1`), Revision Step, and Likert Scoring Weights in `3.3`**
  - **Evidence:** `[P 284]` jumps straight to *"คัดเลือกข้อคำถามที่มีค่า IOC ตั้งแต่ 0.50 ขึ้นไป"* without explaining how experts score each item (`+1 = แน่ใจว่าข้อคำถามสอดคล้องกับวัตถุประสงค์`, `0 = ไม่แน่ใจว่าสอดคล้องหรือไม่`, `-1 = แน่ใจว่าไม่สอดคล้อง`), nor how questionnaire items were revised per expert feedback, nor how the 5-point Likert scale is scored (`5 = มากที่สุด ... 1 = น้อยที่สุด`).
  - **Fix Spec (YAML `3.3`):** Add explicit sub-points or a 4th numbered step under `3.3`: (a) define the `+1 / 0 / -1` IOC scoring rubric (citing บุญชม ศรีสะอาด 2560), (b) state the `IOC >= 0.50` retention threshold and revision of phrasing per expert comments, and (c) define the 5-level Likert scoring weights (`5` down to `1`) linking directly to `ภาคผนวก ข` and `ตารางที่ 5`.
- **[P1-2] Severe `JUSTIFY` Rivers in `3.3` Item 3 (`[P 284]`)**
  - **Visual Evidence:** On `report_p24.png` lines 2–3 of item 3, `ท่านและวุฒิการศึกษา]` and `Congruence: IOC)` create massive blank rivers across the line.
  - **Fix Spec:** Same as `P1-1` (`LEFT` fallback when long `[...]` placeholders exist, and shorten placeholder text to `[กรอกข้อมูลจริง: 3 ท่าน]`).
- **[P1-3] Excessive Bottom Whitespace (`22.4%`, `2.62"`) Due to Hard `page_break_before: true` on `3.4`**
  - **OOXML Evidence:** `[P 285]` (`3.4 วิธีการดำเนินการวิจัย`) sets `w:pageBreakBefore` unconditionally (`college_finance_project.yaml:372`).
  - **Fix Spec:** Once `3.3` is expanded with the missing IOC `+1/0/-1` rubric and revision steps (`P0-3`), P24 will naturally fill to ~`1.3"–1.5"` bottom margin; remove `page_break_before: true` on `3.4` if P24 still exceeds `2.0"` bottom whitespace.

### Page 25 (Arabic p. 15) — `3.4`, `3.4.1`, `ภาพที่ 1`

- **[P0-4] Unfulfilled Promise: 5 SDLC Phases Mentioned But Never Listed or Explained (`3.4`)**
  - **Evidence:** `[P 286]` states *"การออกแบบและพัฒนาระบบดำเนินตามวงจรการพัฒนาระบบ (SDLC) แบ่งออกเป็น 5 ระยะ โดยมีแผนการดำเนินงานและรายละเอียดการวิเคราะห์และออกแบบระบบดังนี้"* — then skips immediately to `3.4.1 การออกแบบสถาปัตยกรรมระบบ`, never listing what the 5 SDLC phases are or what activities occurred in each phase!
  - **Fix Spec (YAML `3.4`):** Immediately after `[P 286]`, add a concise 5-item numbered list (aligned with Ch. 2.1.2 Sommerville 2016 and Table 3's 18-week plan): (1) การวางแผนและศึกษาปัญหา (Planning — Wks 1–2), (2) การวิเคราะห์ระบบและความต้องการ (Analysis — Wks 3–4), (3) การออกแบบระบบ ฐานข้อมูล และส่วนติดต่อผู้ใช้ (Design — Wks 3–4, referencing ภาพที่ 1–5), (4) การพัฒนาและทดสอบระบบ (Implementation & Testing — Wks 5–14), and (5) การติดตั้ง ทดลองใช้งานจริง และประเมินผล (Deployment & Evaluation — Wks 15–18).
- **[P0-5a] Microscopic Unreadable Text in `ภาพที่ 1` (`fig1_system_architecture.png`, `3.30–4.03 pt`)**
  - **Visual & Metric Evidence:** Placed at `5.60 × 3.87 in` from a `2200 × 1520 px` canvas; card descriptions (`18–19 px`) print at **`3.30–3.48 pt`**, titles (`22 px`) at **`4.03 pt`**. Visually blurry/unreadable at 100% print scale on `report_p25.png`.
  - **Fix Spec (`generate_diagrams.py:build_fig1`):** Redesign canvas to **`1500 × 1650 px`** (taller Portrait-friendly ratio → placed at `5.65 × 6.22 in`, eff `265 DPI`), use 2-column card grids instead of 3–4 cramped columns per layer, and set font sizes to **Header `28–30 px` (`7.6–8.1 pt`)**, **Card Title `25 px` (`6.8 pt`)**, **Body/File `22–23 px` (`6.0–6.2 pt` minimum — target `24 px` = `6.5 pt`)**! Also set `width_in: 5.65` in YAML.

### Page 26 (Arabic p. 16) — `3.4.2`, `ภาพที่ 2`, `3.4.3` (Start)

- **[P1-6] Stray Page-Top Drop (`y = 1.85"` vs Required `1.50"`) Caused by Post-Figure Blank Paragraph**
  - **Visual & OOXML Proof:** Visually on `report_p26.png`, `3.4.2` starts visibly lower (`1.85"` from top edge) than `3.4` on P25 (`1.55"`) or `3.4.5` on P29 (`1.55"`). In OOXML, `[P 291]` is an explicit empty paragraph injected by `generate_spvc_docx.py:3642` (`self.add_blank_line(1)`) after `ภาพที่ 1`. When P25 ended at `bottom = 1.14"`, `[P 291]` spilled onto line 1 of P26!
  - **Fix Spec (`generate_spvc_docx.py:3641–3642`):** Delete `self.add_blank_line(1)` after figures! Instead, apply `space_after_pt = 12.0` (`240 dxa`) to `p_cap` (or `p_src` when `source` is present), OR rely on `space_before_pt = 16.0` on the following heading/paragraph — Word automatically suppresses `space_before`/`space_after` across page breaks, making stray `1.85"` page-top drops structurally impossible! Also tighten `validate_spvc_docx.py` so `top_in > 1.72"` triggers even on pages containing images/Heading3.
- **[P0-5b] Microscopic Unreadable Flow Labels in `ภาพที่ 2` (`fig2_context_diagram.png`, `3.51 pt`)**
  - **Visual & Metric Evidence:** `2300 × 1460 px` placed at `5.60 × 3.55 in`; all 10 flow labels (`20 px`) print at **`3.51 pt`**, while ~45% of the canvas is empty white margin between boxes.
  - **Fix Spec (`generate_diagrams.py:build_fig2`):** Shrink canvas to **`1500 × 1250 px`** (placed at `5.65 × 4.71 in`, eff `265 DPI`), tighten wasted central whitespace, shorten flow labels to punchy 2-line phrases, and raise font sizes to **Entity Title `28 px` (`7.6 pt`)**, **Central Circle `28–32 px` (`7.6–8.7 pt`)**, **Flow Labels `23–24 px` (`6.2–6.5 pt`)**.

### Page 27 (Arabic p. 17) — `3.4.3` (End), `ภาพที่ 3`, `3.4.4` (Prose)

- **[P0-5c] Microscopic Unreadable Use-Case Ovals & Legend in `ภาพที่ 3` (`fig3_use_case_diagram.png`, `3.06–3.96 pt`)**
  - **Visual & Metric Evidence:** `2240 × 1480 px` placed at `5.60 × 3.70 in`; Legend text (`17 px`) prints at **`3.06 pt`**, Generalization box (`18 px`) at **`3.24 pt`**, UC1–UC9 (`22 px`) at **`3.96 pt`**. Completely illegible on printed A4!
  - **Fix Spec (`generate_diagrams.py:build_fig3`):** Redesign to Portrait-friendly **`1500 × 1450 px`** (`5.65 × 5.46 in`, eff `265 DPI`), wrap long UC titles onto 2 concise lines inside taller ovals (`uc_ry = 62`), place the Legend cleanly across the full bottom bar (`width = 1420 px`), and raise font sizes to **Boundary Header `28 px` (`7.6 pt`)**, **UC Labels `24 px` (`6.5 pt`)**, **Actors & Legend `22–24 px` (`6.0–6.5 pt`)**.
- **[P2-1] Use Case UC6 RBAC Precision for `AUDITOR`**
  - **Visual Evidence:** `ภาพที่ 3` connects `AUDITOR` to `UC6: จัดการฐานข้อมูลนักศึกษา (PDPA Masking), เปิดภาค & เลื่อนชั้นปี`, implying `AUDITOR` can open terms / promote students.
  - **Fix Spec:** Split `UC6` or annotate the `AUDITOR` line/label explicitly as `ดูทะเบียนนักศึกษา (อ่านอย่างเดียว / PDPA Masking)` vs `ADMIN/FINANCE` mutation actions.

### Page 28 (Arabic p. 18) — `ภาพที่ 4` (ER Diagram)

- **[P0-6] Clipped & Overlapping Relationship Badges in `ภาพที่ 4` (`fig4_er_diagram.png`)**
  - **Visual & Code Evidence (`report_p28.png` & `generate_diagrams.py:860–869`):**
    1. `lane()` draws 4 badges in the `120 px` center gutter (`x = 640..760`) **before** `draw_table()` paints the left (`40..640`) and right (`760..1360`) table boxes over them.
    2. **`student_id`** (centered at `x = 665`) is clipped on the left by `students` → visibly reads **`udent_id`**!
    3. **`stu_code`** (centered at `x = 735`) is clipped on the right by `receipts` → visibly reads **`stu_cod`**!
    4. **`term_code`** (at `x = 715`) collides with vertical dashed lines and grazes adjacent table borders; **`term`** (at `x = 690`) is crossed by the `x = 715` dashed line!
  - **Fix Spec (`generate_diagrams.py:build_fig4`):**
    1. Widen canvas to `1520 × 1980 px` (placed at `width_in: 5.65`, height `7.36 in`, eff `269 DPI`) and narrow each column slightly (`TW = 570`, `LX = 30`, `RX = 920`) → opens a generous **`320 px` center gutter** (`x = 600..920`, `80 px` per lane!).
    2. Draw all `lane()` **polylines first** (behind tables), draw all `draw_table()` boxes second, and **draw ALL relationship badges LAST (z-order on top)** with staggered `y` coordinates so zero badges touch a box or another line!
    3. Bump `lane_badge` font from `17 px` (`4.68 pt`) to `22 px` (`5.9–6.2 pt`) and table body from `22 px` to `24 px` (`6.4 pt`).
- **[P2-2] ER Diagram Relationship Completeness & Cardinality Labels**
  - **Evidence:** The 4 gutter lanes omit `1 : N` / `1 : 0..N` cardinality notation (unlike the vertical links), and the logical ref `academic_terms (1) --- (N) student_course_registrations (term_code)` (documented in Appendix A Table 10 row 11) is omitted from the diagram.
  - **Fix Spec:** Append `1:N` / `1:0..N` to the 4 gutter badges (e.g., `Ref: student_id (1:0..N)`), add the `term_code` ref to `student_course_registrations` (updating legend count from `8 Logical Ref` to `9 Logical Ref` if added, or align Appendix A verbatim).

### Page 29 (Arabic p. 19) — `3.4.5`, `ภาพที่ 5`, `3.4.6` (Intro)

- **[P0-5d] Microscopic Unreadable Workflow Text & Formulas in `ภาพที่ 5` (`fig5_pos_workflow.png`, `3.42–3.60 pt`)**
  - **Visual & Metric Evidence:** `2240 × 1440 px` placed at `5.60 × 3.60 in`; step body bullets (`20 px`) print at **`3.60 pt`**, hash formula & decision pills (`19 px`) print at **`3.42 pt`**. Visually unreadable without zooming 300%!
  - **Fix Spec (`generate_diagrams.py:build_fig5`):** Either (A) **stack Panel ก above Panel ข vertically** on a Portrait canvas (`1450 × 1950 px` → `5.65 × 7.60 in`, eff `257 DPI`) so EVERY step box has full `1350 px` width and **`24–28 px` (`6.7–7.9 pt`)** crisp text, OR (B) split into two clean figures (`ภาพที่ 5` POS Issuance Workflow and `ภาพที่ 6` Soft-Void & SHA-256 Audit Workflow, updating downstream figure references). Option (A) preserves existing figure numbering `ภาพที่ 1`–`12` with zero ripple!
- **[P1-12] `3.4.6` Prose Split Across Page Break from Table 3 (19.9% Bottom WS on P29)**
  - **Visual Evidence:** `3.4.6` heading + 3-line intro sit near the bottom of P29 (`bottom = 2.33"`), while `ตารางที่ 3` starts at the top of P30. If `ภาพที่ 5` uses the taller Portrait stack (Option A), `ภาพที่ 5` fills P29 cleanly and `3.4.6` naturally starts together with `ตารางที่ 3` at the top of P30 — eliminating the split completely!

### Page 30 (Arabic p. 20) — `ตารางที่ 3` (18-Week Gantt) & `ตารางที่ 4` (Budget)

- **Strengths Confirmed:** `ตารางที่ 3` fits strictly inside Portrait A4 (`8308 dxa` = `5.769"`), week numbers `1`–`18` sit cleanly on single lines without vertical wrapping, all 7 arrows are crisp 300-DPI `#000000` black arrows on white cells (zero `#8EA9DB` blue shading, zero `SegoeUISymbol`), and phases match OVEC pp. 72–73 (`4 + 10 + 4 = 18` weeks).
- **[P1-13] Table 3 Activity Column (`Col 1`) Text Hugs Vertical Borders (`left=10 dxa` Applied Globally)**
  - **Visual & OOXML Evidence:** `[TBL 315]` sets `tblCellMar left="10" right="10"` (`0.5 pt`) across ALL 20 columns to keep week columns `10`–`18` (`274 dxa`) from wrapping. Visually on `report_p30.png`, Col 1 (`ขั้นตอน / กิจกรรมการดำเนินงาน`) touches the left and right cell borders (`ศ`, `วิ`, `พั`, `หน้าจอ`).
  - **Fix Spec (`generate_spvc_docx.py`):** Keep `tblCellMar left="50" right="50"` for wide text columns (`col_w_in >= 0.30"`), and apply `<w:tcMar><w:left w:w="10"/><w:right w:w="10"/></w:tcMar>` **per-cell ONLY on narrow columns (`col_w_in < 0.30"`)**! Also bump Table 3 `font_size` from `11.5` to `12.0 pt` (`sz=24`, still single-line for `10..18`).
- **[P1-16] `ตารางที่ 4` Budget Contains Unconvincing `0 ชุด` / `0 รายการ` Dummy Rows & Lacks Explanatory Note**
  - **Visual Evidence:** Rows 3–4 display `0 ชุด | 0.00` and `0 รายการ | 0.00` (contradicting printing/conducting a 16-item evaluation questionnaire in `3.5`), and no `note:`/`source:` explains open-source / zero-cost items.
  - **Fix Spec (YAML `ตารางที่ 4`):** Replace `0 ชุด` / `0 รายการ` with realistic non-zero quantities + transparent cost explanation (e.g., `1 ชุด (แบบฟอร์มออนไลน์ / พิมพ์ด้วยทรัพยากรวิทยาลัยฯ) | 0.00` or actual copy cost; remove `0 รายการ` travel row if unused), and add `note: "งบประมาณจริงดำเนินการโดยคณะผู้จัดทำ โดยใช้ซอฟต์แวร์โอเพนซอร์สทั้งหมด (ไม่มีค่าลิขสิทธิ์)"`.
- **[P2-3] Table 3 Waterfall-Only Arrows & `ที่มา:` Policy Across `ภาพที่ 1`–`5`**
  - **Observation:** All 7 rows in Table 3 are strictly sequential without realistic overlap (e.g., automated unit testing during Wks 7–14 or report drafting starting Wk 15); also `ภาพที่ 1`–`5` omit `ที่มา:` while `ภาพที่ 6` includes it. Consider adding realistic overlapping test/report bars (keeping OVEC 4/10/4 phase alignment) and documenting self-created figure `ที่มา:` convention consistently.

### Page 31 (Arabic p. 21) — `3.5`, `3.6`, OMML Equations `(3.1)`–`(3.3)` & `(3.4)` Lead-In

- **[P0-7] Equation `(3.4)` Lead-In Orphaned at Bottom of P31 While Formula Breaks to Top of P32**
  - **Visual & OOXML Proof:** `[P 331]` (`4. ส่วนเบี่ยงเบนมาตรฐาน ... ดัง สมการที่ (3.4) ...`) has **`keepNext = False`**, leaving the 2-line intro stranded at the bottom of `report_p31.png` while `[TBL 332]` (`S.D. = ... (3.4)`) lands detached at the top of `report_p32.png`!
  - **Fix Spec (`generate_spvc_docx.py`):** In `render_blocks()`, whenever block `i + 1` is `type == "equation"`, automatically force `keep_with_next = True` on block `i` (the immediately preceding paragraph/list item)! This guarantees no equation can ever detach from its lead-in line.
- **[P1-17a] Spurious Extra Space in `ดัง สมการที่ (3.1)`–`(3.4)`**
  - **Evidence:** `[P 325, 327, 329, 331]` render **`ดัง สมการที่ (3.1)`** (extra space between `ดัง` and `สมการที่`) because YAML wrote `"ดัง {{ref:eq_pct}}"`.
  - **Fix Spec (YAML `3.6`):** Write `"ดัง{{ref:eq_pct}}"` (no space before `{{ref:...}}`) so it resolves to proper Thai **`ดังสมการที่ (3.1)`**.
- **[P1-17b] Missing `เมื่อ ... แทน ...` Aligned Definitions Below Equations & Undefined LHS/Summation Symbols**
  - **Evidence:** Variable definitions are crammed inline *before* the equations, and omit `IOC`, `\sum R`, `\bar{x}`, `S.D.`, `\sum X^2`, and `(\sum X)^2` (plus `(3.3)` mixes lowercase `\bar{x}` with uppercase `X`).
  - **Fix Spec (YAML `3.6`):** Follow Thai academic convention: place `1. ค่าร้อยละ (Percentage) ดังสมการที่ (3.1)` above the equation, and add an aligned `เมื่อ` block immediately **below** each equation defining EVERY symbol appearing in that formula (e.g., for `(3.4)`: `S.D.`, `X`, `\sum X^2`, `(\sum X)^2`, `N`; use consistent `\bar{X}` with `X` in `(3.3)`).
- **[P1-17c] OMML Math Typography (`<m:sty m:val="p"/>` Forces Upright Variables, `S. D.` Extra Spacing, Asymmetric `∑` Spacing)**
  - **Visual & OOXML Proof:** On `report_p31.png` & `report_p32.png`, the stacked fractions and tall square-root vinculum render cleanly (the messy text dump `S. D. = √ | N ∑X | 2` was purely a PDF text-extraction artifact, NOT a visual break). **However**:
    1. `_make_omml_run()` (`generate_spvc_docx.py:1221`) hardcodes `<m:sty m:val="p"/>` on ALL runs → variables `P, f, N, R, X` appear upright Roman instead of standard italic math variables, and `S.D.` renders with an awkward gap **`S. D.`**!
    2. In `(3.4)`, `<m:t>N ∑</m:t>` + `X^2` vs `<m:t>(∑ X)</m:t>` produces visibly uneven spacing **`N ∑X² − (∑ X)²`** (space after `∑` in second term, no space in first term!).
    3. `-` in `N(N - 1)` is ASCII hyphen-minus instead of Unicode minus `−` (`\u2212`).
  - **Fix Spec (`generate_spvc_docx.py:_make_omml_run` & `_normalize_math_text`):**
    - Use `<m:sty m:val="p"/>` ONLY for digits, operators, punctuation, and multi-letter function/acronym runs (`IOC`, `S.D.`); omit `<m:sty m:val="p"/>` (default OMML math italic) for single-letter algebraic variables (`P, f, N, R, X, x`).
    - Emit `S.D.` with hair/zero space (`\text{S.D.}` or plain run without internal break), normalize `-` inside math expressions to `\u2212`, and normalize `\sum X` consistently (`\sum X^2` and `(\sum X)^2` both with thin space `\u2009`).
- **[P1-17d] Inconsistent Numbered-List Indentation Between `3.5` and `3.6` on the Same Page**
  - **Visual & OOXML Evidence:** On `report_p31.png`, `3.5` uses hanging-indent numbered list (`left=1080, hanging=360`), while `3.6` uses plain paragraphs (`firstLine=720`, wrapping back to `0"`), visibly misaligned on the same page.
  - **Fix Spec:** Keep `3.6` items `1.`–`4.` either as proper `subheading` level 2 (`3.6.1`–`3.6.4`) or hanging-indent numbered items (`left=1080, hanging=360`).

### Page 32 (Arabic p. 22) — Orphaned Eq `(3.4)` & `ตารางที่ 5` (Likert Scale)

- **Strengths Confirmed:** `ตารางที่ 5` has exact บุญชม ศรีสะอาด (2560 : 121) 5-level intervals (`4.51–5.00` down to `1.00–1.50`), crisp `14 pt` table typography, flush-left `ที่มา: บุญชม ศรีสะอาด (2560 : 121)`, and 1:1 bibliography match.
- **[P1-19] 48.4% Bottom Whitespace & Detached Formula at Top of P32**
  - **Evidence:** Directly caused by `P0-7` (Eq `(3.4)` detaching from its lead-in) and `P1-17b` (missing `เมื่อ ... แทน ...` blocks). Fixing `P0-7` + `P1-17b` pulls `4. ส่วนเบี่ยงเบนมาตรฐาน...` and its `เมื่อ ... แทน ...` block onto P32 cleanly, balancing P32 to ~65% page fill.

---

## 4. Prioritized Remediation Roadmap

1. **Immediate (`P0`) — Diagram Legibility & ER Clipping (`generate_diagrams.py`):** Rebuild `fig1`, `fig2`, `fig3`, `fig5` to Portrait-optimized canvases (`1450–1520 px` wide, `>= 6.5 pt` printed body font) and widen `fig4` center gutter to `320 px` with z-ordered badges drawn last (`zero` clipped `udent_id`/`stu_cod`).
2. **Immediate (`P0`) — Generator Fixes (`generate_spvc_docx.py`):**
   - Auto-set `keep_with_next=True` on paragraphs immediately before `type: "equation"` blocks (`P0-7`).
   - Replace post-figure `self.add_blank_line(1)` (line 3642) with `space_after_pt=12` to eliminate P26's `1.85"` top drop (`P1-6`).
   - Apply narrow `10 dxa` horizontal cell margins per-cell (`col_w_in < 0.30"`) instead of globally on 20-col Gantt tables (`P1-13`).
   - Upgrade `_make_omml_run()` for proper italic algebraic variables, upright `IOC`/`S.D.`, Unicode minus `−`, and consistent `∑` spacing (`P1-17c`).
   - Use `LEFT` instead of `JUSTIFY` (`both`) on draft paragraphs containing long unbreakable `[กรอกข้อมูลจริง: ...]` tokens (`P1-1`, `P1-2`).
3. **Immediate (`P0`) — Content & Methodology Fixes (`college_finance_project.yaml` + `user_inputs/`):**
   - Fix `3.1.1` population logic (`2,500` staff vs students) and populate real `N` & IOC expert data via `apply_user_inputs.py` (`P0-1`, `P0-2`).
   - Add `+1 / 0 / -1` IOC scoring rubric + revision steps in `3.3` (`P0-3`).
   - Enumerate all 5 SDLC phases in `3.4` (`P0-4`).
   - Clean up Table 4's `0 ชุด`/`0 รายการ` dummy budget rows and add explanatory note (`P1-16`).
   - Fix `ดัง{{ref:...}}` spacing, add aligned `เมื่อ ... แทน ...` blocks below `(3.1)`–`(3.4)`, and align `3.6` numbering style (`P1-17a/b/d`).
4. **Verification:** Re-run `generate_diagrams.py` → `lint_spvc_input.py` → `generate_spvc_docx.py` → `export_and_render_pdf.py --update-docx` → `validate_spvc_docx.py` (refreshing stale `validation_report.json` from 58→actual page count) + visually spot-check P23–P32.
