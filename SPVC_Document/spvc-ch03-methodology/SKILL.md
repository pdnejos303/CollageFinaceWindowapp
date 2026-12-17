---
name: spvc-ch03-methodology
description: >-
  Standalone authoring, formatting, diagram-legibility, 18-week OVEC Gantt,
  budget table, native OMML statistics equation, Likert attribution, and QA
  skill for Chapter 3 (บทที่ 3 วิธีดำเนินการวิจัย) of SPVC / OVEC Thai
  vocational graduation project reports (ระดับ ปวช./ปวส.). Activate when
  drafting, fixing, formatting, or auditing Chapter 3 methodology, system
  design diagrams (Architecture/Context/Use Case/ER/Workflow), 18-week
  schedules, budgets, statistical formulas, or Likert interpretation tables.
---

# SPVC / OVEC Chapter 3 Methodology Skill (`spvc-ch03-methodology` v1.0)

Author, design, format, and verify **Chapter 3 (`บทที่ 3 วิธีดำเนินการวิจัย`)** of Thai vocational graduation project reports conforming to SPVC's 5-chapter research standard (`SPVC_Doucment.txt` lines 13–19) and the OVEC National Manual (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 72–73, 77, 79–82).

---

## 1. Exact Page Layout & Typography Rules (OVEC pp. 79–82 vs. SPVC Defaults)

| Rule Area | SPVC Default (`settings`) | OVEC Manual (pp. 79–82) | Non-Negotiable Requirement |
| :--- | :--- | :--- | :--- |
| **Paper & Orientation** | Strict Portrait ISO A4 (`11906×16838 dxa`, `w:code="9"`) | Portrait A4 (`210×297 mm`, $\ge 80\text{ gsm}$) | **`allow_landscape: false`** by default (`แนวตั้งทั้งเล่ม`); printable width = **`5.77 in` (`8308 dxa`)** |
| **Margins** | Top `1.5"` (`2.0"` on Ch. 3 opening page), Left `1.5"`, Right `1.0"`, Bottom `1.0"` | Same (p. 79) | Opening page uses `720 dxa` (`0.5"`) top spacer + `<w:titlePg/>` (hides Arabic page no. while counting it) |
| **Page Number** | Continuous Arabic (`13, 14, ...`), top-right `1.0"` from top & right | Same (p. 80) | Hidden on Ch. 3 opening page; shown from Ch. 3 page 2 onward |
| **Chapter Heading** | `บทที่ 3` (`20 pt` Bold) + `วิธีดำเนินการวิจัย` (`18 pt` Bold), centered, no underline | Same, 2 blank lines below (p. 80) | Exactly 2 blank lines between chapter title and intro paragraph |
| **Subheadings** | L1 (`3.1`–`3.6`): `16 pt` Bold flush-left (`before=320 dxa`); L2 (`3.1.1`, `3.4.1`): `16 pt` Bold indented `0.50"` (`720 dxa`) | Unnumbered flush-left L1; L2 indented ~`0.75"` (`1080 dxa`) (p. 80) | Lock `heading_style: "numbered"` (SPVC) or `"unnumbered"` (OVEC); always `keepNext` + `keepLines` |
| **Body & Lists** | `TH Sarabun New 16 pt`, `No Spacing` (`line=240 auto`, `0 pt` before/after), first-line `0.50"`, `thaiDistribute` | `Angsana`/`Cordia 16 pt` (p. 79) | Lists use hanging indent (`left=0.75"`, `hanging=0.25"`); **never** fake numbered lists as plain `firstLine=0.50"` paragraphs when adjacent sections use hanging lists |
| **Table Prefix & Borders** | `ตารางที่ X` (2 spaces before title) + `full_grid` (`6/4`, `#EEF2F7` header) | `ตาราง X` + `academic_double` (double top/bottom, single bottom on non-final split, p. 81 rule 6) | Every `tblHeader` row MUST carry `w:keepNext` on ALL cells; every data row MUST carry `w:cantSplit` |
| **Figures (p. 82)** | Centered image (`<= 5.77"` wide), centered caption below (`ภาพที่ X ...`, bold label + regular title) on **same page** | Same (p. 82 rules 1–3); continuous numbering `1..N` across entire book | **NEVER** emit `add_blank_line(1)` after a figure (causes stray `1.85"` top drops on the next page!); use `space_after_pt=12` on caption/source instead |
| **Citations (p. 81)** | OVEC Author-Year: `(ผู้แต่ง. พ.ศ. : หน้า)` or `ผู้แต่ง (พ.ศ. : หน้า)`; foreign `ซอมเมอร์วิลล์ (Sommerville. 2016 : 30)` | Same (p. 81 rules 3.1–3.3) | 1:1 parity with Bibliography; protect ` : ` with NBSP (`\u00A0: `) |

---

## 2. Required Chapter 3 Subsections (`3.1`–`3.6`) Authoring Spec

Match `SPVC_Doucment.txt` (lines 13–19) verbatim for ปวส. full research reports:

### Intro Paragraph (Below `บทที่ 3 วิธีดำเนินการวิจัย`)
- State research methodology type (e.g., *Research and Development: R&D*), objective summary, and preview the 6 subsections (`3.1`–`3.6`).

### `3.1 ประชากรและกลุ่มตัวอย่าง`
- **`3.1.1 ประชากร` (Population):** Define the **exact** target population that logically matches the system's user domain.
  - **Audit Pitfall to Avoid:** NEVER assign total college student headcount (e.g., `2,500 คน`) to a list that only names finance officers and teachers! If stating total stakeholders, explicitly split staff/operator population vs. student/service-recipient population.
- **`3.1.2 กลุ่มตัวอย่าง` (Sample):** Specify exact sampling technique (e.g., *Purposive Sampling* / การเลือกแบบเจาะจง or *Simple Random Sampling*), explicit inclusion criteria (who qualifies and why), breakdown by role/group, and exact sample size **`N`** (using `[กรอกข้อมูลจริง: N]` if field work is pending — NEVER invent numbers, and keep `N` 100% consistent across Abstract TH/EN, `1.4.3`, `3.1.2`, `3.5`, `4.3`, `5.1`).

### `3.2 เครื่องมือที่ใช้ในการวิจัย`
List all instruments in a hanging-indent numbered list (`1.`, `2.`, `3.`):
1. **เครื่องมือเชิงซอฟต์แวร์ / ชิ้นงานนวัตกรรม:** Exact product name, version, packaging/installer, and built-in user guide/tutorial.
2. **เครื่องมือทดสอบประสิทธิภาพและความถูกต้อง:** Automated test suites (verified exact file count, test case count, framework version) + operational performance benchmark protocol (e.g., batch size, trial repetitions).
3. **แบบประเมินความพึงพอใจของผู้ใช้งานระบบ:** 5-Point Likert Scale questionnaire, exact item count (**16–20 items** evenly balanced across **4 domains × 4–5 items**), open-ended suggestions, and explicit cross-reference to `ภาคผนวก ข`.

### `3.3 การสร้างและตรวจสอบคุณภาพเครื่องมือ`
Must cover **both** engineering quality and research-instrument validity:
1. **การศึกษาและวิเคราะห์ข้อกำหนด:** Source documents, official forms, regulations, and institutional requirements.
2. **การตรวจสอบความถูกต้องเชิงวิศวกรรมซอฟต์แวร์:** Unit/integration/security/RBAC/export test verification tied to real codebase modules.
3. **การตรวจสอบความเที่ยงตรงเชิงเนื้อหา (Content Validity — IOC):**
   - Specify panel of **3–5 qualified experts** (name/qualification placeholder `[กรอกข้อมูลจริง: ...]` if pending).
   - **MANDATORY:** Explicitly define the **3-level IOC scoring rubric**:
     - `+1` = แน่ใจว่าข้อคำถามสอดคล้องกับวัตถุประสงค์/นิยาม
     - `0` = ไม่แน่ใจว่าข้อคำถามสอดคล้องหรือไม่
     - `-1` = แน่ใจว่าข้อคำถามไม่สอดคล้อง
   - State the selection criterion (`IOC >= 0.50`) and state how items were **revised/refined** based on expert feedback before deployment.
4. **การกำหนดเกณฑ์การให้คะแนนแบบประเมิน:** Explicitly state the 5-point Likert weights (`5 = มากที่สุด`, `4 = มาก`, `3 = ปานกลาง`, `2 = น้อย`, `1 = น้อยที่สุด`) bridging `3.3` to `3.6` and `ภาคผนวก ข`.

### `3.4 วิธีการดำเนินการวิจัย`
- **Opening SDLC Overview (MANDATORY):** If the intro states *"ดำเนินตามวงจรการพัฒนาระบบ (SDLC) แบ่งออกเป็น 5 ระยะ"*, you **MUST immediately enumerate and summarize all 5 SDLC phases** (Planning → Analysis → Design → Implementation & Testing → Deployment & Evaluation) mapped to the 18-week calendar! Never leave an unfulfilled promise.
- **Required System Analysis & Design Subsections (`3.4.1`–`3.4.6`):**
  - `3.4.1` **System Architecture Diagram (`ภาพที่ 1`)** — Layered components, verified module/file/asset counts, exact class inheritance.
  - `3.4.2` **Context Diagram / DFD Level 0 (`ภาพที่ 2`)** — Central process `0` + all external entities + bidirectional labeled data flows.
  - `3.4.3` **Use Case Diagram & RBAC (`ภาพที่ 3`)** — Actors, UML generalization (`ADMIN --|> FINANCE`) to prevent crossing lines, accurate per-role permissions (never connect read-only roles like `AUDITOR` to mutating use cases without explicit read-only distinction).
  - `3.4.4` **Database & ER Diagram Design (`ภาพที่ 4`)** — Verified table count, index count, exact distinction between **Enforced SQL `FOREIGN KEY` (solid line)** vs. **Application-level Logical `Ref` (dashed line)**, complete cardinalities (`1:N`, `1:0..N`), matching Appendix A Data Dictionary 1:1.
  - `3.4.5` **Core Business Rules & Workflow (`ภาพที่ 5`)** — Standard flowchart symbols (Start/End pills, Process rectangles, Decision diamonds with labeled branches).
  - `3.4.6` **18-Week Project Schedule (`ตารางที่ 3`) & Project Budget (`ตารางที่ 4`)** — Detailed rules in §§3–4 below.

### `3.5 การเก็บรวบรวมข้อมูล`
Two clear numbered steps (hanging indent):
1. **การเก็บรวบรวมข้อมูลเชิงเทคนิคและประสิทธิภาพ:** Exact environment (OS, runtime, test command), suite count, benchmark parameters & repetitions.
2. **การเก็บรวบรวมข้อมูลความพึงพอใจภาคสนาม:** Deployment/installation step, demonstration/training protocol, hands-on tasks performed by participants, data collection period/location, number of questionnaires distributed & returned (`[กรอกข้อมูลจริง: N]` ฉบับ, `100%` completeness verification).

### `3.6 การวิเคราะห์ข้อมูลและสถิติที่ใช้`
- State the 3 analysis domains: (1) Efficiency → Percentage ($P$), (2) Content Validity → $IOC$, (3) User Satisfaction → Arithmetic Mean ($\bar{X}$) & Standard Deviation ($S.D.$), citing **บุญชม ศรีสะอาด (2560 : 120-124)**.
- Render all 4 equations (`(3.1)`–`(3.4)`) using **native Word OMML** (`type: "equation"` with LaTeX `formula:`), with **`keep_with_next: true`** on each lead-in line and an aligned **`เมื่อ ... แทน ...` symbol definition block BELOW each equation** defining every symbol on both sides of `=`.
- End with **5-Level Likert Interpretation Table (`ตารางที่ 5`)** with exact author attribution (see §6).

---

## 3. Diagram Legibility & Portrait A4 Engineering Rules (`ภาพที่ 1`–`5`)

Automated DPI checks (`>= 200–300 DPI`) **DO NOT guarantee readability!** A `2240 × 1480 px` image placed at `5.60 in` wide has `400 DPI`, yet `18–20 px` text inside it prints at **`3.1–3.6 pt`** — microscopic blur on Portrait A4 paper!

### Mandatory Printed Point-Size Formula
$$\text{pt}_{\text{print}} = \frac{\text{font\_px}}{\text{canvas\_w\_px}} \times \text{width\_in} \times 72$$

| Diagram Element | Hard Minimum Printed Size | Recommended Printed Size | Canvas `1500 px` @ `5.65"` (`font_px`) |
| :--- | :---: | :---: | :---: |
| **Diagram / Panel Header** | `7.5 pt` | `8.0–9.0 pt` | `28–33 px` |
| **Box / Entity / Table Title** | `6.8 pt` | `7.2–8.0 pt` | `25–29 px` |
| **Body / Flow Label / Column / UC** | **`6.2 pt`** | **`6.5–7.2 pt`** | **`23–26 px`** |
| **Small Badges / Cardinalities / Legend** | **`5.8 pt`** | **`6.0–6.5 pt`** | **`21–24 px`** |

### Strict Diagram Design Rules
1. **Use Portrait-Friendly Canvases (`W = 1400–1550 px`) at `width_in: 5.60–5.65`:** Never cram 4-column horizontal cards or side-by-side dual flowcharts into a `2240 × 1440 px` wide canvas on Portrait A4. Stack dual workflows vertically (`1450 × 1950 px`) and use 2-column card grids (`1500 × 1650 px`) so every label prints at `>= 6.5 pt`!
2. **2× Supersampling + LANCZOS + `300 DPI` Metadata:** Render internally at `2×` canvas dimensions, downsample via `Image.Resampling.LANCZOS`, save with `dpi=(300, 300)`. Use crisp Thai system font (`Leelawadee UI` / `Tahoma`) — verify Thai tone marks/vowels never clip.
3. **Strict Z-Order & Gutter Width (ER Diagram Anti-Clipping Rule):**
   - Draw **connector lines/polylines FIRST**, **entity/table boxes SECOND**, and **all relationship pills/badges LAST (on top)** so boxes can NEVER paint over or clip badge text (prevents `udent_id` / `stu_cod` truncation!).
   - In 2-column Portrait ER diagrams, reserve a **`>= 280–320 px` center gutter** (`>= 70–80 px` per vertical lane) and stagger badge `y`-coordinates so no pill overlaps another line or box border.
4. **Zero Redundant Top Title Banners Inside PNG:** Word prints `ภาพที่ X ...` centered below each figure; omit duplicate dark top title bars inside the PNG.
5. **Caption & Source Discipline:** `p_img` MUST have `keep_with_next = True` so image + caption stay on the same page (OVEC p. 82 rule 1). Never emit a trailing empty paragraph (`add_blank_line(1)`) after a figure; use `space_after_pt = 12` on caption/source to prevent stray `1.85"` page-top drops.

---

## 4. 18-Week OVEC Schedule Table (`ตารางที่ 3`) & Budget Table (`ตารางที่ 4`)

### 4.1 18-Week Schedule Table Rules (OVEC pp. 72–73, 77)
- **3 Official OVEC Phases (18 Weeks Total):**
  - **Phase 1 — เตรียมการจัดทำโครงงาน (Weeks 1–4, 4 wks):** Problem survey, literature/requirements, proposal & advisor approval.
  - **Phase 2 — ดำเนินงานโครงงาน (Weeks 5–14, 10 wks):** System design, build, automated testing, bug fixes, weekly advisor logs, drafting.
  - **Phase 3 — นำเสนอผลการดำเนินงาน (Weeks 15–18, 4 wks):** Field try-out/evaluation, report finalization, defense presentation, revisions.
- **Strict Portrait A4 Fit (`<= 5.77 in` / `8308 dxa`):**
  - 20-column geometry: `col_widths_in: [0.33, 2.02, 0.19×18]` = exact `5.77 in`.
  - Keep week numbers `1..18` on **1 crisp line** (`font_size: 11.5–12.0 pt`).
  - **Per-Cell Margin Rule (Anti-Border-Hugging):** Apply narrow `left=10, right=10 dxa` ONLY to the 18 narrow week cells (`col_w < 0.30"`), while preserving `left=50, right=50 dxa` on `ลำดับ` and `ขั้นตอน/กิจกรรม` so Thai text never hugs the vertical border!
- **Crisp Black Arrows ONLY (`ลูกศรสีดำ`):** Use `{arrow: both, colspan: K}` (renders 300-DPI `#000000` double-headed PNG arrow on white cell). **FORBIDDEN:** Blue cell fills (`#8EA9DB`), Unicode arrow glyphs (`SegoeUISymbol` leak).
- **Mandatory Header & Footer Hygiene:** All 3 merged header rows MUST set `w:tblHeader` + `w:keepNext`; include `source:` citing `สำนักงานคณะกรรมการการอาชีวศึกษา (2563 ก : 72-73, 77)` and `note:` explaining the black arrow symbol.

### 4.2 Project Budget Table Rules (`ตารางที่ 4`, OVEC p. 77 #9)
- Standard 4 columns (`ลำดับ`, `รายการค่าใช้จ่าย`, `จำนวน / หน่วย`, `จำนวนเงิน (บาท)`), widths `[0.55, 2.80, 1.25, 1.17]` = `5.77 in`, right-aligned amounts (`0.00` two decimals), bold shaded summary row (`summary_rows: [-1]`, `#F2F4F8`).
- **Audit Pitfall — Zero-Quantity Dummy Rows:** NEVER write `0 ชุด` or `0 รายการ`! Either remove unused rows, or enter the actual quantity (`1 ชุด`) with clear transparent explanation (`ซอฟต์แวร์โอเพนซอร์ส / แบบฟอร์มออนไลน์ — ไม่มีค่าใช้จ่าย`, `0.00`), plus a `note:` below the table stating funding source and open-source stack policy.

---

## 5. Native Word OMML Equations (`(3.1)`–`(3.4)`) Spec

- **Always use `type: "equation"` with LaTeX `formula:`** (never plain text `P = f/N x 100` or screenshot images).
- **Mandatory Anti-Orphan Rule:** Every paragraph introducing an equation MUST set **`keep_with_next: true`** so a lead-in like `4. ส่วนเบี่ยงเบนมาตรฐาน...` can NEVER orphan at the bottom of a page while `(3.4)` jumps to the next page!
- **No Space Before `{{ref:...}}` After `ดัง`:** Write **`ดัง{{ref:eq_pct}}`** → resolves cleanly to **`ดังสมการที่ (3.1)`** (NEVER `ดัง สมการที่ (3.1)`).
- **Consistent Symbol Case & Complete `เมื่อ ... แทน ...` Block BELOW Each Equation:**
  - Use consistent `\bar{X}` (uppercase) with `X` in `(3.3)` and `(3.4)`.
  - Place an indented `เมื่อ` definition block **below** every equation defining EVERY symbol on both LHS and RHS (including `P, f, N`, `IOC, \sum R, N`, `\bar{X}, \sum X, N`, and `S.D., \sum X^2, (\sum X)^2, N`).
- **OMML Generator Typography Hygiene (`generate_spvc_docx.py`):**
  - Render single-letter algebraic variables (`P, f, N, R, X`) in math italic (omit `<m:sty m:val="p"/>`), while keeping multi-letter labels (`IOC`, `S.D.`) and digits/operators upright (`<m:sty m:val="p"/>`) with no spurious gap inside `S.D.`.
  - Normalize binary minus `-` to Unicode minus `−` (`\u2212`) and use consistent spacing after `\sum` (`N \sum X^2 − (\sum X)^2`).

---

## 6. Exact Statistical Scale Attribution (`ตารางที่ 5` — NEVER Misattribute!)

| Author / Citation | 5 (มากที่สุด) | 4 (มาก) | 3 (ปานกลาง) | 2 (น้อย) | 1 (น้อยที่สุด) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **บุญชม ศรีสะอาด (2560 : 121)** *(SPVC Default)* | `4.51 – 5.00` | `3.51 – 4.50` | `2.51 – 3.50` | `1.51 – 2.50` | `1.00 – 1.50` |
| **Best & Kahn (2006 : 330)** | `4.21 – 5.00` | `3.41 – 4.20` | `2.61 – 3.40` | `1.81 – 2.60` | `1.00 – 1.80` |

- **Zero Cross-Contamination:** Verify that `1.3 สมมติฐานการวิจัย` (e.g., `>= 3.51` for บุญชม vs `>= 3.41` for Best & Kahn), `3.6 ตารางที่ 5`, `4.3` interpretation labels, and `บรรณานุกรม` ALL match the EXACT same author and interval table!

---

## 7. Complete Chapter 3 Authoring Templates

### 7.1 YAML Template (`college_finance_project.yaml` / `!include`)

```yaml
- number: 3
  title: "วิธีดำเนินการวิจัย"
  intro_paragraphs:
    - "การดำเนินโครงงานวิจัยฉบับนี้เป็นการวิจัยและพัฒนา (Research and Development: R&D) เพื่อออกแบบ พัฒนา ทดสอบประสิทธิภาพ และประเมินความพึงพอใจของระบบ... โดยมีรายละเอียดวิธีดำเนินการวิจัย 6 หัวข้อดังต่อไปนี้"
  sections:
    - id: "3.1"
      title: "ประชากรและกลุ่มตัวอย่าง"
      blocks:
        - type: "subheading"
          level: 2
          title: "3.1.1 ประชากร"
        - type: "paragraph"
          text: "ประชากรที่ใช้ในการวิจัยครั้งนี้ ได้แก่ เจ้าหน้าที่งานการเงินและบัญชี และบุคลากรที่เกี่ยวข้องกับการรับชำระค่าบำรุงการศึกษาของวิทยาลัยอาชีวศึกษาสุพรรณบุรี ภาคเรียนที่ 2 ปีการศึกษา 2569 จำนวน [กรอกข้อมูลจริง: จำนวนประชากรบุคลากร] คน"
        - type: "subheading"
          level: 2
          title: "3.1.2 กลุ่มตัวอย่าง"
        - type: "paragraph"
          text: "กลุ่มตัวอย่างคัดเลือกด้วยวิธีการเลือกแบบเจาะจง (Purposive Sampling) จากบุคลากรผู้ปฏิบัติงานด้านการออกใบเสร็จรับเงินและตรวจสอบบัญชีโดยตรง จำนวน [กรอกข้อมูลจริง: N] คน ประกอบด้วย [กรอกข้อมูลจริง: ตำแหน่ง/จำนวนแต่ละกลุ่ม]"

    - id: "3.2"
      title: "เครื่องมือที่ใช้ในการวิจัย"
      blocks:
        - type: "list"
          style: "numbered"
          items:
            - "**เครื่องมือเชิงซอฟต์แวร์:** ระบบ... (เวอร์ชัน ...) พร้อมชุดติดตั้งและคู่มือการใช้งาน"
            - "**เครื่องมือทดสอบประสิทธิภาพและความถูกต้อง:** ชุดการทดสอบอัตโนมัติ (Automated Test Suite) จำนวน ... ชุดทดสอบ รวม ... กรณีทดสอบ และชุดจับเวลาทดสอบการประมวลผล"
            - "**แบบประเมินความพึงพอใจของผู้ใช้งานระบบ:** แบบสอบถามมาตราส่วนประมาณค่า 5 ระดับ (5-Point Likert Scale) จำนวน 16 ข้อ 4 ด้าน ด้านละ 4 ข้อ พร้อมข้อเสนอแนะปลายเปิด (ภาคผนวก ข)"

    - id: "3.3"
      title: "การสร้างและตรวจสอบคุณภาพเครื่องมือ"
      blocks:
        - type: "paragraph"
          text: "คณะผู้จัดทำดำเนินการสร้างและตรวจสอบคุณภาพเครื่องมือวิจัยตามขั้นตอนดังนี้"
        - type: "list"
          style: "numbered"
          items:
            - "**การศึกษาและวิเคราะห์ข้อกำหนด:** รวบรวมแบบฟอร์มต้นแบบและระเบียบอัตราค่าธรรมเนียมเพื่อกำหนดข้อกำหนดเชิงฟังก์ชันและโครงสร้างฐานข้อมูล"
            - "**การตรวจสอบความถูกต้องเชิงวิศวกรรมซอฟต์แวร์:** พัฒนาและรันชุดทดสอบอัตโนมัติครบทุกโมดูลหลักจนผ่านร้อยละ 100"
            - "**การตรวจสอบความเที่ยงตรงเชิงเนื้อหา (Content Validity — IOC):** นำร่างแบบประเมินเสนอผู้เชี่ยวชาญจำนวน [กรอกข้อมูลจริง: 3 ท่าน] ประเมินดัชนีความสอดคล้อง (IOC) โดยกำหนดเกณฑ์การให้คะแนน +1 (สอดคล้อง), 0 (ไม่แน่ใจ) และ -1 (ไม่สอดคล้อง) คัดเลือกข้อคำถามที่มีค่า IOC ตั้งแต่ 0.50 ขึ้นไป [กรอกข้อมูลจริง: ช่วงค่า IOC] และปรับปรุงภาษาตามข้อเสนอแนะก่อนนำไปใช้จริง"
            - "**การกำหนดเกณฑ์การให้คะแนนแบบประเมิน:** กำหนดน้ำหนักคะแนนแบบมาตราส่วนประมาณค่า 5 ระดับ ได้แก่ 5 = มากที่สุด, 4 = มาก, 3 = ปานกลาง, 2 = น้อย และ 1 = น้อยที่สุด (บุญชม ศรีสะอาด. 2560\u00A0: 121)"

    - id: "3.4"
      title: "วิธีการดำเนินการวิจัย"
      blocks:
        - type: "paragraph"
          text: "การออกแบบและพัฒนาระบบดำเนินตามวงจรการพัฒนาระบบ (SDLC) แบ่งออกเป็น 5 ระยะตามแนวคิดของซอมเมอร์วิลล์ (Sommerville. 2016\u00A0: 29-34) ดังนี้"
        - type: "list"
          style: "numbered"
          items:
            - "**ระยะที่ 1 การวางแผนและศึกษาปัญหา (Planning — สัปดาห์ที่ 1–2):** สำรวจสภาพปัญหา เก็บเอกสารต้นแบบ กำหนดขอบเขต และจัดทำแบบเสนอโครงงาน"
            - "**ระยะที่ 2 การวิเคราะห์ความต้องการ (Analysis — สัปดาห์ที่ 3–4):** วิเคราะห์กระบวนการทำงาน แผนภาพบริบท (Context Diagram) และบทบาทผู้ใช้งาน (Use Case & RBAC)"
            - "**ระยะที่ 3 การออกแบบระบบ (Design — สัปดาห์ที่ 3–4):** ออกแบบสถาปัตยกรรมแบบแบ่งชั้น โครงสร้างฐานข้อมูล (ER Diagram) ผังงานหลัก และส่วนติดต่อผู้ใช้"
            - "**ระยะที่ 4 การพัฒนาและทดสอบระบบ (Implementation & Testing — สัปดาห์ที่ 5–14):** พัฒนาซอฟต์แวร์ครบทุกโมดูลและทดสอบอัตโนมัติพร้อมแก้ไขข้อบกพร่อง"
            - "**ระยะที่ 5 การติดตั้ง ประเมินผล และสรุปรายงาน (Deployment & Evaluation — สัปดาห์ที่ 15–18):** ติดตั้งทดลองใช้งานจริง เก็บแบบประเมิน จัดทำรายงานฉบับสมบูรณ์ และนำเสนอสอบโครงงาน"
        - type: "subheading"
          level: 2
          title: "3.4.1 การออกแบบสถาปัตยกรรมระบบ (System Architecture Design)"
        - type: "paragraph"
          text: "... ดังแสดงใน{{ref:fig_arch}}"
        - type: "figure"
          id: "fig_arch"
          path: "figures/fig1_system_architecture.png"
          caption: "สถาปัตยกรรมระบบแบบแบ่งชั้น 4 ชั้น (4-Layer System Architecture) ของระบบ..."
          width_in: 5.65
        # Repeat 3.4.2 Context (fig2), 3.4.3 Use Case (fig3), 3.4.4 ER Diagram (fig4), 3.4.5 Workflow (fig5)
        - type: "subheading"
          level: 2
          title: "3.4.6 แผนการดำเนินงานและงบประมาณโครงการ"
        - type: "paragraph"
          text: "กำหนดการดำเนินงานตลอด 18 สัปดาห์ตามแนวปฏิบัติของสำนักงานคณะกรรมการการอาชีวศึกษา (2563 ก\u00A0: 72-73, 77) และประมาณการงบประมาณ แสดงใน{{ref:tbl_gantt}}และ{{ref:tbl_budget}}"
        - type: "table"
          id: "tbl_gantt"
          title: "แผนการดำเนินงานโครงงาน (ตุลาคม 2569 – กุมภาพันธ์ 2570 : 18 สัปดาห์)"
          font_size: 12
          compact: true
          cell_padding_v: 20
          header_rows:
            - - {text: "ลำดับ", rowspan: 3}
              - {text: "ขั้นตอน / กิจกรรมการดำเนินงาน", rowspan: 3}
              - {text: "ระยะเวลาดำเนินการ (18 สัปดาห์ : ตุลาคม 2569 – กุมภาพันธ์ 2570)", colspan: 18}
            - - {text: "ต.ค. 69", colspan: 2}
              - {text: "พ.ย. 69", colspan: 4}
              - {text: "ธ.ค. 69", colspan: 4}
              - {text: "ม.ค. 70", colspan: 4}
              - {text: "ก.พ. 70", colspan: 4}
            - ["1","2","3","4","5","6","7","8","9","10","11","12","13","14","15","16","17","18"]
          col_widths_in: [0.33, 2.02, 0.19,0.19,0.19,0.19,0.19,0.19,0.19,0.19,0.19,0.19,0.19,0.19,0.19,0.19,0.19,0.19,0.19,0.19]
          align: ["center","left","center","center","center","center","center","center","center","center","center","center","center","center","center","center","center","center","center","center"]
          rows:
            - ["1", "ศึกษาปัญหา เก็บข้อมูล และจัดทำแบบเสนอโครงงาน", {arrow: both, colspan: 2}, "","","","","","","","","","","","","","","",""]
            # ... rows 2..7 spanning weeks 3..18 with {arrow: both, colspan: K}
          source: "ปรับปรุงกรอบระยะเวลา 18 สัปดาห์จากสำนักงานคณะกรรมการการอาชีวศึกษา (2563 ก\u00A0: 72-73, 77)"
          note: "ลูกศรสีดำแสดงช่วงสัปดาห์ที่ดำเนินการจริง (รับผิดชอบร่วมกันโดยคณะผู้จัดทำ)"
        - type: "table"
          id: "tbl_budget"
          title: "ประมาณการงบประมาณและค่าใช้จ่ายในการจัดทำโครงงาน"
          summary_rows: [-1]
          headers: ["ลำดับ", "รายการค่าใช้จ่าย", "จำนวน / หน่วย", "จำนวนเงิน (บาท)"]
          col_widths_in: [0.55, 2.80, 1.25, 1.17]
          align: ["center", "left", "center", "right"]
          rows:
            - ["1", "ซอฟต์แวร์และไลบรารีพัฒนา (Open Source)", "1 ชุด", "0.00"]
            - ["2", "ค่ากระดาษ พิมพ์เอกสาร และเข้าเล่มรายงานโครงงานฉบับสมบูรณ์", "1 เล่ม", "200.00"]
            - ["3", "แบบสอบถามประเมินระบบ (จัดทำในรูปแบบออนไลน์/ไม่เสียค่าใช้จ่าย)", "1 ชุด", "0.00"]
            - ["", "รวมงบประมาณทั้งสิ้น", "", "200.00"]
          note: "งบประมาณจริงดำเนินการโดยคณะผู้จัดทำ โดยใช้ซอฟต์แวร์โอเพนซอร์สทั้งหมด"

    - id: "3.5"
      title: "การเก็บรวบรวมข้อมูล"
      blocks:
        - type: "list"
          style: "numbered"
          items:
            - "**การเก็บรวบรวมข้อมูลเชิงเทคนิคและผลการทดสอบระบบ:** รันชุดทดสอบอัตโนมัติบนสภาพแวดล้อมจริงพร้อมบันทึกผลและจับเวลาประมวลผล 3 รอบ"
            - "**การเก็บรวบรวมข้อมูลความพึงพอใจของผู้ใช้งาน:** ติดตั้งโปรแกรม สาธิตการใช้งาน ให้กลุ่มตัวอย่างทดลองปฏิบัติจริง เก็บแบบสอบถามจำนวน [กรอกข้อมูลจริง: N] ฉบับ ระหว่าง [กรอกข้อมูลจริง: ช่วงวันที่เก็บข้อมูล] และตรวจสอบความครบถ้วนร้อยละ 100"

    - id: "3.6"
      title: "การวิเคราะห์ข้อมูลและสถิติที่ใช้"
      blocks:
        - type: "paragraph"
          text: "การวิเคราะห์ข้อมูลใช้สถิติพรรณนาตามสูตรของบุญชม ศรีสะอาด (2560\u00A0: 120-124) ดังนี้"
        - type: "paragraph"
          keep_with_next: true
          text: "1. **ค่าร้อยละ (Percentage)** ดัง{{ref:eq_pct}}"
        - type: "equation"
          id: "eq_pct"
          formula: "P = \\frac{f}{N} \\times 100"
          number: "(3.1)"
        - type: "paragraph"
          text: "เมื่อ P แทน ค่าร้อยละ, f แทน ความถี่ที่ต้องการแปลงเป็นร้อยละ และ N แทน จำนวนความถี่ทั้งหมด"
        - type: "paragraph"
          keep_with_next: true
          text: "2. **ดัชนีความสอดคล้อง (IOC)** ดัง{{ref:eq_ioc}}"
        - type: "equation"
          id: "eq_ioc"
          formula: "IOC = \\frac{\\sum R}{N}"
          number: "(3.2)"
        - type: "paragraph"
          text: "เมื่อ IOC แทน ดัชนีความสอดคล้อง, ΣR แทน ผลรวมคะแนนความคิดเห็นของผู้เชี่ยวชาญทุกท่าน และ N แทน จำนวนผู้เชี่ยวชาญ"
        - type: "paragraph"
          keep_with_next: true
          text: "3. **ค่าเฉลี่ยเลขคณิต (Arithmetic Mean)** ดัง{{ref:eq_mean}}"
        - type: "equation"
          id: "eq_mean"
          formula: "\\bar{X} = \\frac{\\sum X}{N}"
          number: "(3.3)"
        - type: "paragraph"
          text: "เมื่อ X̄ แทน ค่าเฉลี่ยเลขคณิต, ΣX แทน ผลรวมของคะแนนทั้งหมด และ N แทน จำนวนกลุ่มตัวอย่าง"
        - type: "paragraph"
          keep_with_next: true
          text: "4. **ส่วนเบี่ยงเบนมาตรฐาน (Standard Deviation: S.D.)** ดัง{{ref:eq_sd}}"
        - type: "equation"
          id: "eq_sd"
          formula: "S.D. = \\sqrt{\\frac{N \\sum X^2 - (\\sum X)^2}{N(N - 1)}}"
          number: "(3.4)"
        - type: "paragraph"
          text: "เมื่อ S.D. แทน ส่วนเบี่ยงเบนมาตรฐาน, X แทน คะแนนแต่ละรายการ, ΣX^2^ แทน ผลรวมของคะแนนแต่ละตัวยกกำลังสอง, (ΣX)^2^ แทน ผลรวมของคะแนนทั้งหมดยกกำลังสอง และ N แทน จำนวนกลุ่มตัวอย่าง"
        - type: "paragraph"
          text: "การแปลความหมายค่าเฉลี่ยความพึงพอใจจากแบบสอบถาม 5 ระดับ ยึดเกณฑ์ของบุญชม ศรีสะอาด (2560\u00A0: 121) ดังแสดงใน{{ref:tbl_likert}}"
        - type: "table"
          id: "tbl_likert"
          title: "เกณฑ์การแปลความหมายค่าเฉลี่ยระดับความพึงพอใจของผู้ใช้งานระบบ"
          font_size: 14
          compact: true
          cell_padding_v: 14
          headers: ["ช่วงคะแนนเฉลี่ย", "ระดับความพึงพอใจ", "ความหมายเชิงคุณภาพ"]
          col_widths_in: [1.45, 1.65, 2.67]
          align: ["center", "center", "left"]
          rows:
            - ["4.51 – 5.00", "มากที่สุด", "ระบบมีความสมบูรณ์และตอบสนองการใช้งานได้อย่างดีเยี่ยม"]
            - ["3.51 – 4.50", "มาก", "ระบบมีคุณภาพดีและเหมาะสมต่อการใช้งานจริง"]
            - ["2.51 – 3.50", "ปานกลาง", "ระบบใช้งานได้ตามมาตรฐานพื้นฐานแต่ควรปรับปรุงบางจุด"]
            - ["1.51 – 2.50", "น้อย", "ระบบยังมีข้อจำกัดในการใช้งาน ควรปรับปรุงแก้ไข"]
            - ["1.00 – 1.50", "น้อยที่สุด", "ระบบยังไม่เหมาะสมต่อการใช้งาน ต้องปรับปรุงอย่างเร่งด่วน"]
          source: "บุญชม ศรีสะอาด (2560\u00A0: 121)"
```

### 7.2 Modular Markdown Template (`chapters/ch03.md`)

```markdown
# บทที่ 3 วิธีดำเนินการวิจัย

การดำเนินโครงงานวิจัยฉบับนี้เป็นการวิจัยและพัฒนา (Research and Development: R&D) ...

## 3.1 ประชากรและกลุ่มตัวอย่าง

### 3.1.1 ประชากร
ประชากรที่ใช้ในการวิจัยครั้งนี้ ได้แก่ ...

### 3.1.2 กลุ่มตัวอย่าง
กลุ่มตัวอย่างคัดเลือกด้วยวิธีการเลือกแบบเจาะจง (Purposive Sampling) ...

## 3.2 เครื่องมือที่ใช้ในการวิจัย
1. **เครื่องมือเชิงซอฟต์แวร์:** ...
2. **เครื่องมือทดสอบประสิทธิภาพและความถูกต้อง:** ...
3. **แบบประเมินความพึงพอใจของผู้ใช้งานระบบ:** ...

## 3.3 การสร้างและตรวจสอบคุณภาพเครื่องมือ
1. **การศึกษาและวิเคราะห์ข้อกำหนด:** ...
2. **การตรวจสอบความถูกต้องเชิงวิศวกรรมซอฟต์แวร์:** ...
3. **การตรวจสอบความเที่ยงตรงเชิงเนื้อหา (IOC):** กำหนดเกณฑ์ +1 / 0 / -1 คัดเลือกค่า IOC >= 0.50 ...
4. **การกำหนดเกณฑ์การให้คะแนนแบบประเมิน:** 5 = มากที่สุด ... 1 = น้อยที่สุด

## 3.4 วิธีการดำเนินการวิจัย
ดำเนินตามวงจรการพัฒนาระบบ (SDLC) 5 ระยะ (Planning, Analysis, Design, Implementation & Testing, Deployment & Evaluation)...

### 3.4.1 การออกแบบสถาปัตยกรรมระบบ (System Architecture Design)
![สถาปัตยกรรมระบบแบบแบ่งชั้น 4 ชั้น](figures/fig1_system_architecture.png){#fig_arch width=5.65in}

## 3.5 การเก็บรวบรวมข้อมูล
1. **การเก็บรวบรวมข้อมูลเชิงเทคนิค:** ...
2. **การเก็บรวบรวมข้อมูลความพึงพอใจ:** ...

## 3.6 การวิเคราะห์ข้อมูลและสถิติที่ใช้
$$P = \frac{f}{N} \times 100 \tag{3.1}$$
$$IOC = \frac{\sum R}{N} \tag{3.2}$$
$$\bar{X} = \frac{\sum X}{N} \tag{3.3}$$
$$S.D. = \sqrt{\frac{N \sum X^2 - (\sum X)^2}{N(N - 1)}} \tag{3.4}$$
```

---

## 8. Real Pitfalls Caught in Forensic Audit (Anti-Regression List)

| # | Defect Caught in Audit | Why Automated QA Missed It | Mandatory Prevention Rule |
| :---: | :--- | :--- | :--- |
| 1 | `fig1/2/3/5` printed text was **`3.06–4.14 pt`** (microscopic blur) | `validate_spvc_docx.py` checks DPI (`>= 200`), not font px ÷ canvas width | Compute `(min_font_px / canvas_w_px) * width_in * 72 >= 6.2 pt` for EVERY diagram |
| 2 | `fig4` ER Diagram gutter pills clipped (`udent_id`, `stu_cod`) | PIL integrity check only checks file header & non-blank `stddev` | Reserve `>= 280 px` center gutter AND draw badges **last** (z-order above table boxes) |
| 3 | P26 stray **`1.85"` page-top drop** (`3.4.2` pushed down 1 blank line) | `generate_spvc_docx.py:3642` emitted `add_blank_line(1)` after `fig1` | NEVER insert blank paragraph after figures; use `space_after_pt=12` on caption/source |
| 4 | Eq `(3.4)` lead-in orphaned at P31 bottom, formula alone at P32 top | Lead-in paragraph lacked `w:keepNext` | Force `keep_with_next: true` on every paragraph immediately preceding `type: "equation"` |
| 5 | `ดัง สมการที่ (3.1)` spurious double space + missing `เมื่อ...แทน...` | Valid Thai characters; no grammar check | Write `ดัง{{ref:eq_id}}` (no space) and place complete `เมื่อ ... แทน ...` below every equation |
| 6 | OMML upright variables (`<m:sty m:val="p"/>`) & `S. D.` gap | Valid OMML XML (`omml_equation_count == 4`) | Keep single-letter math variables italic; upright only for `IOC`/`S.D.`/digits/operators; use `\u2212` |
| 7 | `3.1.1` called finance staff `2,500 คน` (total college headcount!) | Valid integer; no domain plausibility check | Cross-check population text vs. number (operators vs. total students) |
| 8 | `3.4` promised "5 SDLC phases" then never listed them; `3.3` omitted `+1/0/-1` IOC rubric | Heading structure `3.1`–`3.6` matched | Verify every promised list count and IOC rubric explicitly in Ch. 3 checklist |
| 9 | Table 3 Col 2 text hugged vertical borders (`left=10 dxa` global) | Table width `8308 dxa` passed bounds check | Apply `10 dxa` horizontal margins ONLY to narrow `< 0.30"` week columns via `<w:tcMar>` |
| 10 | Table 4 showed `0 ชุด` / `0 รายการ` dummy budget rows | Valid table cells & arithmetic sum `200.00` | Never put `0 ชุด`/`0 รายการ` in budgets; show real unit + transparent `0.00` note |
| 11 | `JUSTIFY` (`both`) rivers on long `[กรอกข้อมูลจริง: ...]` paragraphs | Triggered fallback from `thaiDistribute` | Use `LEFT` alignment fallback on draft paragraphs containing `>= 20`-char placeholders |

---

## 9. Chapter 3 Verification Checklists

### A. Programmatic Verification (Run Before Any Human Preview)
```powershell
# 1. Pre-flight lint (citations 1:1, LaTeX braces, N consistency, image integrity, forbidden symbols)
python SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py --input <yaml_or_dir> --compact

# 2. Build DOCX & export PDF via Word COM
python SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py --input <yaml_or_dir> --output <out.docx>
python SPVC_Document/spvc-project-doc/scripts/export_and_render_pdf.py --docx <out.docx> --pdf <out.pdf> --update-docx --export-only --summary-compact

# 3. Gate A (OOXML + PDF layout) & Gate B (PDF layout for Ch. 3 pages)
python SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py --input <out.docx> --pdf <out.pdf> --compact
python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <out.pdf> --layout --pages <ch3_start>-<ch3_end>
```
Pass criteria:
- [ ] `passed: true`, `error_count: 0`, `non_a4_pages: []`, `landscape_pages: []`, `omml_equation_count >= 4`, `toc_mismatches: 0`.
- [ ] Opening page of Ch. 3 has `margins_in.top` in `1.95"–2.08"` and `header_tokens: []`; all subsequent Ch. 3 pages have `margins_in.top` in `1.48"–1.60"` (zero `1.72"–1.95"` stray drops!) and sequential Arabic headers.
- [ ] Every table in Ch. 3 has `gridSum <= 8308 dxa` (`5.77"`), `tblHeader` + `keepNext` on header rows, `cantSplit` on data rows, zero `#8EA9DB` blue fills.
- [ ] Every diagram passes printed font-size check: `(min_font_px / canvas_w_px) * width_in * 72 >= 6.0 pt`.

### B. Visual & Methodological Sign-Off Checklist (Human / Pre-Binding Review)
- [ ] **`3.1`–`3.6` Exact Match:** All 6 headings match `SPVC_Doucment.txt`; population number (`3.1.1`) logically matches described group; sample `N` (`3.1.2`) matches Abstract, `1.4.3`, `3.5`, `4.3`, `5.1`.
- [ ] **`3.3` Validity Complete:** IOC `+1 / 0 / -1` rubric, expert count, `IOC >= 0.50` cutoff, revision step, and 5-level Likert weights all stated.
- [ ] **`3.4` SDLC Complete:** All 5 SDLC phases explicitly listed and mapped to the 18-week Gantt table.
- [ ] **`ภาพที่ 1`–`5` Legible on Printed A4:** Readable at 100% print scale without zooming; zero clipped badges/arrows (especially ER gutter!); captions centered below on the same page; RBAC lines match real code.
- [ ] **`ตารางที่ 3` (18-Week Gantt):** Weeks `1..18` single-line (no `1\n0` wrap), crisp black arrows on white cells, activity text padded cleanly from vertical borders, 4 + 10 + 4 OVEC phase alignment.
- [ ] **`ตารางที่ 4` (Budget):** Zero `0 ชุด` / `0 รายการ` dummy rows; arithmetic sum matches; funding/open-source note included.
- [ ] **`3.6` Equations & `ตารางที่ 5`:** Zero orphaned equation lead-ins; `ดังสมการที่ (3.x)` (no extra space); clean italic variables & stacked radical/fractions; complete `เมื่อ ... แทน ...` below each formula; Likert intervals match exact cited author (บุญชม ศรีสะอาด 2560 = `4.51–5.00`).
