---
name: spvc-ch01-intro
description: >-
  Authoring, formatting, OOXML layout, and QA skill exclusively for Chapter 1
  (บทที่ 1 บทนำ) of SPVC / OVEC Thai vocational graduation project reports
  (โครงงานพัฒนาสมรรถนะวิชาชีพ ระดับ ปวช./ปวส.). Enforces exact 2.0-in opening
  top margin, suppressed opening page number (titlePg), 2 blank lines below
  chapter title, SPVC (1.1-1.6) vs OVEC (1.1-1.5) structure, Thai wrapping,
  OVEC Author-Year citations, and programmatic + visual verification.
---

# SPVC / OVEC Chapter 1 Skill: บทที่ 1 บทนำ (`spvc-ch01-intro`)

Use this standalone skill whenever authoring, reviewing, formatting, or auditing **Chapter 1 (บทที่ 1 บทนำ)** of a Thai vocational project report (*รายงานโครงงานพัฒนาสมรรถนะวิชาชีพ*) conforming to **SPVC (`SPVC_Doucment.txt`)** and the **OVEC National Manual (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–81)**.

---

## 1. SPVC (ปวส.) vs. OVEC (ปวช.) Chapter 1 Structure Switch

Always lock the report level before drafting Chapter 1. **Never** leave template markers such as `(ถ้ามี)` in any heading, and **never** mix the SPVC and OVEC subsection order accidentally.

| Order | SPVC Full Research Report (ปวส. — `SPVC_Doucment.txt`) | OVEC Baseline Manual (ปวช. — OVEC p. 78) | Key Differences & Rules |
| :---: | :--- | :--- | :--- |
| **1** | `1.1 ความเป็นมาและความสำคัญของปัญหา` | `1.1 ความเป็นมาและความสำคัญของปัญหา` | Identical title. Context → verified problem/bottleneck → rationale. |
| **2** | `1.2 วัตถุประสงค์ของการวิจัย` | `1.2 วัตถุประสงค์ของโครงงาน` | Use `การวิจัย` (ปวส.) or `โครงงาน` (ปวช.) consistently across Ch. 1–5. |
| **3** | `1.3 สมมติฐานการวิจัย` *(omit if unused)* | *(Omitted)* | **Never** print `(ถ้ามี)`. If omitted in ปวส., renumber `1.4`–`1.6` → `1.3`–`1.5`. |
| **4** | `1.4 ขอบเขตของการวิจัย` | `1.3 ขอบเขตของโครงงาน` | Subdivided into `1.4.1` Content/Modules, `1.4.2` Tech/Env, `1.4.3` Population/Sample/Timeline. |
| **5** | **`1.5 นิยามศัพท์เฉพาะ`** | **`1.4 ผลที่คาดว่าจะได้รับ`** | **ORDER SWAPPED!** SPVC puts Definitions `1.5` before Benefits `1.6`; OVEC puts Benefits `1.4` before Definitions `1.5`. |
| **6** | **`1.6 ประโยชน์ที่คาดว่าจะได้รับ`** | **`1.5 นิยามศัพท์เฉพาะ`** | Match advisor switch (`heading_style: "numbered"` vs `"unnumbered"`). |

---

## 2. Exact Layout, Margins, Page Numbering & Typography (OVEC pp. 79–81)

### A. Paper, Margins & Opening-Page Geometry
- **Paper**: Strict ISO A4 Portrait (`210 × 297 mm` / `8.27 × 11.69 in` / `11906 × 16838 dxa`, `w:code="9"`, `w:orient="portrait"`). Printable width = **`5.77 in` (`8308 dxa`)**.
- **Section Margins (`w:pgMar`)**:
  - **Left**: `1.50 in` (`2160 dxa`)
  - **Right**: `1.00 in` (`1440 dxa`)
  - **Bottom**: `1.00 in` (`1440 dxa`)
  - **Top (Continuation Pages 2+)**: `1.50 in` (`2160 dxa`)
  - **Top (Chapter 1 Opening Page — Page 1)**: **`2.00 in`** total — achieved via `pgMar top="2160"` (`1.50"`) + a dedicated leading empty spacer paragraph (`w:spacing w:line="720" w:lineRule="exact"`, `0.50 in` = `36 pt`, `keep_with_next=True`).
- **Page Numbering (`w:pgNumType` & `<w:titlePg/>`)**:
  - Chapter 1 **starts a new Next-Page section** resetting Arabic numbering to `1` (`<w:pgNumType w:fmt="decimal" w:start="1"/>`).
  - **Opening Page (Page 1)**: Enable `<w:titlePg/>` (`different_first_page_header_footer = True`) with an **empty** `first_page_header` so **NO page number is printed** on Page 1, while it is still counted as page 1.
  - **Continuation Pages (Pages 2, 3, 4, ...)**: Right-aligned `PAGE` complex field in `default` header (`header_distance = 1.00 in` / `1440 dxa`, right margin `1.00 in`), `TH Sarabun New 16 pt` regular, black `#000000`.

### B. Typography, Spacing & Indents (`No Spacing` Discipline)
Lock **all 4 OOXML font slots** (`w:ascii`, `w:hAnsi`, `w:eastAsia`, `w:cs`), matching `w:sz`/`w:szCs`, `w:lang w:val="en-US" w:bidi="th-TH"`, and set **both** `<w:b/>` and `<w:bCs/>` on every bold Thai run. Base style uses `No Spacing` (`before=0`, `after=0`, `line=240`, `lineRule="auto"`).

| Element | Font & Size | Weight & Align | Spacing & Indent Rule |
| :--- | :--- | :--- | :--- |
| **Chapter Label & Title** (`บทที่ 1` + `<w:br/>` + `บทนำ`) | `TH Sarabun New` `20 pt` / `18 pt` *(or uniform `20 pt`)* | Bold (`w:b`+`w:bCs`), Center, **no underline** | Starts at **`2.00 in`** from top; combine lines with `<w:br/>` inside ONE `Heading 1` paragraph so TOC stays 1 line; **EXACTLY 2 blank lines below** (OVEC p. 80 rule 1 — never pop one!). Multi-line titles use inverted-triangle wrap (`title_lines`). |
| **Major Headings (`1.1`–`1.6`)** | `16 pt` (`Heading 2`) | Bold, Flush-left (`0.00 in`) | `keep_with_next=True`; `space_before = 21–24 pt` (~1 full blank line / OVEC "2 บรรทัด") on `1.2`–`1.6` (0 pt on `1.1` after the 2 blank lines below chapter title). |
| **Level-2 Subheadings (`1.4.1`–`1.4.3`)** | `16 pt` (`Heading 3`) | Bold, Left | `left_indent = 0.50 in` (`720 dxa`) in SPVC numbered mode, or `0.75 in` (`1080 dxa`, 11 chars) in OVEC unnumbered mode (p. 80 rule 3). Set **`space_before = 10 pt`** when following body/list paragraphs (`0 pt` only when directly below `Heading 2`). `keep_with_next=True`. |
| **Level-3 Subheadings** | `16 pt` | Bold, Left | `left_indent = 0.75 in` (SPVC) / `1.00 in` (OVEC), `space_before = 8–10 pt`, `keep_with_next=True`. |
| **Body Paragraphs** | `16 pt` (`Normal`) | Regular, `thaiDistribute` (TH) | `first_line_indent = 0.50 in` (`720 dxa`, 7 chars per OVEC p. 79 rule 3); `0 pt` before/after; `widowControl` ON. Set `keep_with_next=True` on any lead-in paragraph ending in `ดังนี้` / `ดังต่อไปนี้` immediately preceding a list. |
| **Numbered / Nested Lists** | `16 pt` (`Normal`) | Regular prefix (`•` bold), `thaiDistribute` (`LEFT` if URLs/code paths) | Hanging ruler indent via tab stop (NEVER literal spaces): Level 1 `left=0.75 in`, `hanging=0.25 in` (or `0.20 in` for tight 1-digit gap; `0.30 in` for $\ge 10$ items). Follow OVEC p. 80 6-level nesting: `1.` → `1.1` → `1.1.1` → `1)` → `(1)` → `(ก)`. |

### C. Thai Word Wrapping, Foreign Terms & OVEC In-Text Citations
1. **No Broken Thai Compounds (OVEC p. 79 rule 4)**: Protect all multi-syllable compounds from mid-word line breaks (`ค่าเทอม`, `คำอ่าน`, `แจ้งเตือน`, `ใบเสร็จรับเงิน`, `ความพึงพอใจ`, `ความปลอดภัย`, `ฐานข้อมูล`, `ยกห้องเรียน`, `รายภาคเรียน`, `ลูกหนี้`, `ค้างชำระ`, `ตัวชี้วัด`). Never strand `การ`, `ความ`, or `ราย` alone at the end of a line.
2. **No Broken Delimited Filenames**: Never apply camelCase `\u200b` splitting inside filenames/paths that already contain `_`, `/`, or `-` (e.g., `SPVC_SmartReceipt_Setup_v2.0.0.exe` must not split into `SPVC_Smart` / `Receipt_Setup_...`).
3. **NBSP Protection (`\u00A0`)**: Always bind ` : ` (`\u00A0: `), `อื่น\u00A0ๆ`, `วันที่\u00A0พ.ศ.`, `2563\u00A0ข`, and date ranges `ตุลาคม\u00A02569–กุมภาพันธ์\u00A02570` so colons, `ๆ`, `พ.ศ.`, and en-dashes never strand at line start/end.
4. **Thai-First + Foreign Term in Parentheses (OVEC p. 79 rule 6)**: Introduce every technical/foreign concept in Thai first with the English term in parentheses on first mention — e.g., `รายการแบบเลื่อนลง (Dropdown)`, `คำสั่งตรวจสอบความสมบูรณ์ของฐานข้อมูล (PRAGMA integrity_check)`, `ตารางบันทึกประวัติ (audit_logs)`. Pick ONE consistent form for repeated product names (e.g., `เอกซ์เซล (Excel)` on first mention, then `เอกซ์เซล` consistently).
5. **Strict OVEC Author-Year In-Text Citations (OVEC p. 81 rules 3.1–3.3 — NEVER Mix APA)**:
   - **Parenthetical (Thai)**: `(วชิรางกูล สร้อยเสนา. 2536\u00A0: 4)` — full name + period + space + B.E. year + NBSP-colon-space + page number(s). Always include `: หน้า` when citing specific regulations, counts, or factual claims!
   - **Narrative (Thai)**: `สุทธิลักษณ์ อำพันวงศ์ (2521\u00A0: 25) ได้อธิบายถึง...`
   - **Foreign Author**: Thai transliterated surname + `(Surname. YYYY\u00A0: pp)` — e.g., `ซอมเมอร์วิลล์ (Sommerville. 2016\u00A0: 30)`.
   - **1:1 Bibliography Parity**: Every citation in Chapter 1 MUST have an exact matching entry in `bibliography` (matching year suffix `ก`/`ข` if multiple works by the same agency/year).

---

## 3. Subsection-by-Subsection Authoring & Traceability Spec (`1.1`–`1.6`)

Every item in Chapter 1 must trace forward cleanly into Chapters 3, 4, and 5:

1. **`1.1 ความเป็นมาและความสำคัญของปัญหา`** *(3–4 funnel paragraphs, no bullets)*
   - **Para 1 (Macro & Institutional Context)**: Role of the domain in Thai vocational education / the college, supported by real OVEC/college citations with page numbers (`: หน้า`).
   - **Para 2 (Current Problems & Quantified Baseline)**: 3–4 concrete operational bottlenecks numbered inline `(1) ... (2) ... (3) ... (4) ...`, grounded in **verified field baseline metrics** (never fabricated; use explicit `[กรอกข้อมูลจริง: ...]` only if unavailable).
   - **Para 3 (Proposed Solution & Rationale)**: Why the chosen architecture/system solves those exact bottlenecks, naming the system (Thai-first + English in parentheses), core platform, database, and compliance highlights.
2. **`1.2 วัตถุประสงค์ของการวิจัย`** *(2–4 measurable objectives)*
   - Use an **unbolded** lead-in sentence with `keep_with_next: true`: `โครงงานวิจัยฉบับนี้มีวัตถุประสงค์ ดังนี้` (NEVER write `...มีวัตถุประสงค์เพื่อ` followed by `1. เพื่อ...` — avoids double `เพื่อ` and prevents bold-lead-in confusion with `Heading 3`!).
   - Follow standard 3-objective IT research arc: (1) Design & develop system, (2) Test functional/performance/security efficiency, (3) Evaluate user satisfaction. Every objective must have a direct result subsection in Ch. 4 and conclusion in Ch. 5.1.
3. **`1.3 สมมติฐานการวิจัย`** *(ปวส. research mode only; omit `(ถ้ามี)`)*
   - State 1–2 quantitative, testable hypotheses mapped to Objective 2 and Objective 3 (e.g., automated test pass rate $\ge 95\%$; user satisfaction at `มาก` level or higher, $\bar{x} \ge 3.51$ under บุญชม ศรีสะอาด 2560 — must match Ch. 3.6 Likert scale!).
4. **`1.4 ขอบเขตของการวิจัย`** *(3 structured `Heading 3` subheadings)*
   - **`1.4.1 ขอบเขตด้านเนื้อหาและฟังก์ชันการทำงานของระบบ`**: Short intro paragraph ending in `ดังนี้` (`keep_with_next: true`), followed by numbered modules. Keep uniform naming across all items (`**ชื่อโมดูลภาษาไทย (English Module Name):** คำอธิบาย...`), verified 100% against the real codebase.
   - **`1.4.2 ขอบเขตด้านเทคโนโลยีและสภาพแวดล้อมการใช้งาน`**: Exact verified language, OS, framework, database, packaging, and storage paths (no unverified claims).
   - **`1.4.3 ขอบเขตด้านประชากร กลุ่มตัวอย่าง และระยะเวลา`**: Define population ($N$) and sample ($n$) **logically consistent with Ch. 3.1** (never describe 2,500 college-wide students/staff as "finance staff", and never claim Purposive Sampling for a 334-person Krejcie-Morgan sample without reconciling!). Always include the unit word `"คน"` and the exact 18-week semester/B.E. timeline (`ตุลาคม\u00A02569–กุมภาพันธ์\u00A02570`).
5. **`1.5 นิยามศัพท์เฉพาะ`** *(5–8 operational definitions)*
   - Format: `**คำศัพท์ภาษาไทย (English Term)** หมายถึง ...` (bold term only; regular `หมายถึง`, NO colon).
   - Write **operational definitions** explaining what each term means *within this project* (not generic dictionary definitions).
   - Always define core domain/technical terms **plus** measured research variables (e.g., `ความพึงพอใจของผู้ใช้งาน` linked to the 4-domain, 16-item 5-level Likert instrument).
6. **`1.6 ประโยชน์ที่คาดว่าจะได้รับ`** *(4–5 concrete benefits)*
   - Numbered list covering: (a) operational speed & accuracy gains, (b) reduced paperwork/duplication, (c) auditability/transparency/security, (d) management decision-making, and (e) academic/institutional transferability to other OVEC colleges.

---

## 4. Complete Authoring Templates (YAML & Modular Markdown)

### Option A: Single-File YAML Template (`chapters:` item)
```yaml
  - number: 1
    title: "บทนำ"
    sections:
      - id: "1.1"
        title: "ความเป็นมาและความสำคัญของปัญหา"
        blocks:
          - type: "paragraph"
            text: "บริบทระดับมหภาคและภาระงานของหน่วยงาน... และค่าธรรมเนียมอื่น\u00A0ๆ (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563\u00A0ข\u00A0: 12-15) รวมรายการมาตรฐาน 35 รายการ (วิทยาลัยอาชีวศึกษาสุพรรณบุรี. 2569\u00A0: 1-4)"
          - type: "paragraph"
            text: "จากการศึกษาสภาพปัญหาการปฏิบัติงานในรูปแบบเดิม พบข้อจำกัดสำคัญ ได้แก่ (1) ... (2) ... (3) ... และ (4) ... ทั้งนี้ จากข้อมูลสภาพการปฏิบัติงานจริงพบว่า ..."
          - type: "paragraph"
            text: "ด้วยเหตุผลดังกล่าว คณะผู้จัดทำจึงออกแบบและพัฒนาระบบ... (System English Name) เวอร์ชัน X.Y.Z ... รองรับการส่งออกเอกสารในรูปแบบไฟล์พีดีเอฟ (PDF) และเอกซ์เซล (Excel) ..."

      - id: "1.2"
        title: "วัตถุประสงค์ของการวิจัย"
        blocks:
          - type: "paragraph"
            keep_with_next: true
            text: "โครงงานวิจัยฉบับนี้มีวัตถุประสงค์ ดังนี้"
          - type: "list"
            style: "numbered"
            items:
              - "เพื่อออกแบบและพัฒนาระบบ... ให้รองรับ..."
              - "เพื่อทดสอบประสิทธิภาพ ความถูกต้องเชิงฟังก์ชัน และความมั่นคงปลอดภัยของระบบด้วยชุดทดสอบอัตโนมัติ (Automated Test Suite)"
              - "เพื่อประเมินความพึงพอใจของผู้ใช้งานที่มีต่อระบบที่พัฒนาขึ้น"

      - id: "1.3"
        title: "สมมติฐานการวิจัย"
        blocks:
          - type: "list"
            style: "numbered"
            items:
              - "ระบบที่พัฒนาขึ้นสามารถทำงานได้ครบถ้วนตามข้อกำหนดเชิงฟังก์ชัน โดยมีอัตราการผ่านการทดสอบอัตโนมัติไม่น้อยกว่าร้อยละ 95"
              - "ผู้ใช้งานมีความพึงพอใจต่อระบบที่พัฒนาขึ้นอยู่ในระดับมากขึ้นไป (ค่าเฉลี่ยตั้งแต่ 3.51 ขึ้นไป จากมาตราส่วนประมาณค่า 5 ระดับ)"

      - id: "1.4"
        title: "ขอบเขตของการวิจัย"
        blocks:
          - type: "subheading"
            level: 2
            title: "1.4.1 ขอบเขตด้านเนื้อหาและฟังก์ชันการทำงานของระบบ"
          - type: "paragraph"
            keep_with_next: true
            text: "ระบบที่พัฒนาขึ้นประกอบด้วยโมดูลการทำงานหลักจำนวน N โมดูล ดังนี้"
          - type: "list"
            style: "numbered"
            items:
              - "**ชื่อโมดูลที่ 1 (Module One English Name):** รายละเอียดฟังก์ชันที่ตรวจสอบจากซอร์สโค้ดจริง..."
              - "**ชื่อโมดูลที่ 2 (Module Two English Name):** รายละเอียดฟังก์ชัน..."
          - type: "subheading"
            level: 2
            title: "1.4.2 ขอบเขตด้านเทคโนโลยีและสภาพแวดล้อมการใช้งาน"
          - type: "paragraph"
            text: "พัฒนาด้วยภาษาไพธอน (Python 3.12) บนระบบปฏิบัติการไมโครซอฟท์วินโดวส์ 10 หรือใหม่กว่า (64 บิต) ใช้ฐานข้อมูลเอสคิวแอลไลต์ (SQLite 3) ..."
          - type: "subheading"
            level: 2
            title: "1.4.3 ขอบเขตด้านประชากร กลุ่มตัวอย่าง และระยะเวลา"
          - type: "paragraph"
            text: "ประชากรที่ใช้ในการวิจัย คือ ... จำนวน [N] คน และกลุ่มตัวอย่างที่ใช้ในการประเมินความพึงพอใจจำนวน [n] คน ดำเนินการวิจัยและพัฒนาในช่วงเดือนตุลาคม\u00A02569–กุมภาพันธ์\u00A02570 (18 สัปดาห์ ภาคเรียนที่ 2/2569)"

      - id: "1.5"
        title: "นิยามศัพท์เฉพาะ"
        blocks:
          - type: "list"
            style: "numbered"
            items:
              - "**ชื่อระบบภาษาไทย (English System Name)** หมายถึง โปรแกรมคอมพิวเตอร์ที่พัฒนาขึ้นเพื่อ..."
              - "**ความพึงพอใจของผู้ใช้งาน (User Satisfaction)** หมายถึง ระดับความคิดเห็นของกลุ่มตัวอย่างต่อการใช้งานระบบใน 4 ด้าน วัดด้วยแบบสอบถามมาตราส่วนประมาณค่า 5 ระดับ"

      - id: "1.6"
        title: "ประโยชน์ที่คาดว่าจะได้รับ"
        blocks:
          - type: "list"
            style: "numbered"
            items:
              - "หน่วยงานมีระบบปฏิบัติงานที่รวดเร็ว แม่นยำ และลดข้อผิดพลาด..."
              - "ลดภาระงานเอกสารซ้ำซ้อน..."
              - "เพิ่มความโปร่งใสและความเชื่อมั่นในการตรวจสอบ..."
              - "ผู้บริหารสามารถติดตามข้อมูลสรุปเพื่อประกอบการตัดสินใจได้อย่างทันท่วงที"
              - "เป็นแนวทางและต้นแบบสำหรับการพัฒนาระบบสารสนเทศในสถานศึกษาอาชีวศึกษาอื่น"
```

### Option B: Modular Markdown Template (`chapters/ch01_intro.md`)
```markdown
# บทที่ 1 บทนำ

## 1.1 ความเป็นมาและความสำคัญของปัญหา

บริบทและภาระงานของหน่วยงาน... (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 ข : 12-15) ...

จากการศึกษาสภาพปัญหาการปฏิบัติงานเดิม พบข้อจำกัดสำคัญ ได้แก่ (1) ... (2) ... (3) ... และ (4) ...

ด้วยเหตุผลดังกล่าว คณะผู้จัดทำจึงออกแบบและพัฒนาระบบ...

## 1.2 วัตถุประสงค์ของการวิจัย

โครงงานวิจัยฉบับนี้มีวัตถุประสงค์ ดังนี้

1. เพื่อออกแบบและพัฒนาระบบ...
2. เพื่อทดสอบประสิทธิภาพและความถูกต้องเชิงฟังก์ชัน...
3. เพื่อประเมินความพึงพอใจของผู้ใช้งาน...

## 1.3 สมมติฐานการวิจัย

1. ระบบที่พัฒนาขึ้นมีอัตราการผ่านการทดสอบอัตโนมัติไม่น้อยกว่าร้อยละ 95
2. ผู้ใช้งานมีความพึงพอใจอยู่ในระดับมากขึ้นไป (ค่าเฉลี่ยตั้งแต่ 3.51 ขึ้นไป)

## 1.4 ขอบเขตของการวิจัย

### 1.4.1 ขอบเขตด้านเนื้อหาและฟังก์ชันการทำงานของระบบ

ระบบประกอบด้วยโมดูลการทำงานหลักจำนวน N โมดูล ดังนี้

1. **ชื่อโมดูลที่ 1 (Module One):** ...
2. **ชื่อโมดูลที่ 2 (Module Two):** ...

### 1.4.2 ขอบเขตด้านเทคโนโลยีและสภาพแวดล้อมการใช้งาน

พัฒนาด้วยภาษาไพธอน (Python 3.12) ...

### 1.4.3 ขอบเขตด้านประชากร กลุ่มตัวอย่าง และระยะเวลา

ประชากร คือ ... จำนวน N คน กลุ่มตัวอย่างจำนวน n คน ระยะเวลาดำเนินการเดือนตุลาคม 2569–กุมภาพันธ์ 2570 (18 สัปดาห์)

## 1.5 นิยามศัพท์เฉพาะ

1. **ระบบ... (English Name)** หมายถึง ...
2. **ความพึงพอใจของผู้ใช้งาน (User Satisfaction)** หมายถึง ...

## 1.6 ประโยชน์ที่คาดว่าจะได้รับ

1. ...
2. ...
```

---

## 5. Real Pitfalls Caught in Forensic Audit (Avoid Every One!)

1. **Popped 2nd Blank Line After Chapter Title (`P0-02`)**: Calling `_pop_trailing_blank_paragraph()` before Section `1.1` when `intro_paragraphs` is empty silently deletes the 2nd OVEC blank line below `บทที่ 1 / บทนำ`. Always verify **2** empty paragraphs sit between `Heading 1` and `1.1`.
2. **Unsynced `user_inputs` & Logical Population/Sample Mismatch (`P0-01`)**: Leaving `[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]` unreplaced when `00_ตอบคำถามและกรอกข้อมูลจริง.txt` already has `SAMPLE_SIZE_N`, omitting `"คน"` after the placeholder, or labeling 2,500 college-wide students+staff as "finance office personnel" while claiming Purposive Sampling in Ch. 3.1.
3. **`JUSTIFY` Fallback River on Long Placeholders (`P1-01`)**: A long `[กรอกข้อมูลจริง: ...]` token triggers `w:jc="both"` fallback and creates `>12 pt` word-gap rivers + stranded en-dashes (`2569 –`). Replace placeholders or keep them short (`[กรอก: N] คน`).
4. **Zero Spacing Above `1.4.2` / `1.4.3` (`P1-02`)**: `Heading 3` with `space_before = 0 pt` jams subheadings directly against the previous list/paragraph (`dy = 18.4 pt`, tighter than normal body lines!). Always set `space_before = 10 pt` on `Heading 3` whenever `blk_idx > 0`.
5. **Broken Thai Compounds & Mid-Filename Splits (`P1-03`, `P1-04`)**: Missing `ค่าเทอม`, `คำอ่าน`, `แจ้งเตือน`, `รายภาคเรียน` from `_THAI_PROTECTED_WORDS` caused visible line-end chops (`ค่า / เทอม`, `คำ / อ่าน`, `การแจ้ง / เตือน`), and camelCase-splitting snake_case filenames broke `(SPVC_Smart` / `Receipt_Setup_v2.0.0.exe)`.
6. **Double `"เพื่อ"` & Bold Lead-In in `1.2` (`P1-05`)**: Writing `**โครงงานวิจัยฉบับนี้มีวัตถุประสงค์เพื่อ**` before `1. เพื่อ...` duplicates `"เพื่อ"`, looks identical to a Level-2 subheading, and lacks `keep_with_next`.
7. **Orphaned `"ดังนี้"` at Page Bottom (`P1-07`)**: Ending a page with `... ดังนี้` while list item `1.` starts on the next page. Always set `keep_with_next=True` on list intro paragraphs.
8. **Missing `: หน้า` on OVEC In-Text Citations (`P0-03`)**: Citing specific counts from official regulations without `: เลขหน้า` violates OVEC p. 81 rule 3.1.
9. **Bare Foreign Terms & Mixed Transliterations (`P1-09`)**: Mixing `Excel`, `ไฟล์เอกซ์เซล (.xlsx)`, `รายงาน Excel`, and `รายงานเอกซ์เซล` across 4 pages, or writing bare `Dropdown`, `PRAGMA integrity_check`, `audit_logs` without Thai-first terms.

---

## 6. Programmatic & Visual Verification Checklists

### A. Programmatic OOXML + PDF Gate (Run After Every Build)
1. **Standard Pipeline**:
   - `lint_spvc_input.py --input <yaml_or_dir> --compact` → `0` errors, 1:1 citation parity for Ch. 1, zero `(ถ้ามี)`, zero `N` contradiction.
   - `validate_spvc_docx.py --input <out.docx> --pdf <out.pdf> --compact` → `passed: true`, `error_count: 0`, zero `flagged_pages` in Ch. 1.
2. **Chapter 1 Forensic OOXML Check (Python Assertions)**:
   - Section `sectPr`: `w:pgSz` = `11906 × 16838` (`code="9"`, `portrait`), `pgMar` = `top:2160 left:2160 right:1440 bottom:1440 header:1440`, `<w:titlePg/>` present, `<w:pgNumType w:start="1"/>` present, `first_page_header` has NO `PAGE` field, `default` header has right-aligned `PAGE` field.
   - Opening spacer right before `Heading 1` (`บทที่ 1`): exact `w:line="720" w:lineRule="exact"` (`0.50 in`).
   - Blank lines between `Heading 1` (`บทที่ 1\nบทนำ`) and first body/section paragraph (`1.1`): **count == 2** (never 1!).
   - `Heading 2` (`1.2`–`1.6`): `space_before >= 20 pt` (`>= 400 dxa`) and `keep_with_next = True`.
   - `Heading 3` (`1.4.2`, `1.4.3`): `left_indent == 720 dxa` (SPVC) or `1080 dxa` (OVEC), `space_before >= 8 pt` when `blk_idx > 0`, `keep_with_next = True`.
   - Zero `[กรอกข้อมูลจริง:` placeholders remaining for finalized submission; zero double `เพื่อ` in `1.2`; every OVEC citation in `1.1` matches `(ผู้แต่ง. พ.ศ.\u00A0: หน้า)` when citing specific paginated facts.

### B. Visual QA Checklist (Human Preview / Rendered Ch. 1 Pages)
- [ ] **Opening Page (Body p. 1)**: `บทที่ 1` / `บทนำ` starts at `2.00 in` from top, centered, bold, no underline, **2 full blank lines** above `1.1`, **no page number** at top-right.
- [ ] **Continuation Pages (Body pp. 2+)**: Arabic numbers `2, 3, 4, ...` cleanly at `1.00 in` from top & right; body starts at `1.50 in` from top.
- [ ] **Subheading Rhythm**: `1.2`–`1.6` have uniform 1-blank-line breathing room above; `1.4.2` and `1.4.3` have crisp half-line (`~10 pt`) breathing room above and never look glued to preceding text.
- [ ] **Line Wraps & `thaiDistribute`**: Scan right edge of every line — zero split Thai compounds (`ค่า/เทอม`, `คำ/อ่าน`, `แจ้ง/เตือน`), zero stranded `การ`/`ความ`/en-dash/`พ.ศ.`, zero broken filenames (`SPVC_Smart / Receipt_...`), and zero stretched lines (`avgG >= 2.20 pt` or `maxSpace >= 10 pt`).
- [ ] **No Orphan Lead-Ins**: No `"ดังนี้"` or `1.2` lead-in stranded at a page bottom without at least 1–2 lines of item `1.` below it.
- [ ] **Language & Citations**: Every foreign term uses Thai-first + `(English)`, Excel/technical terms are spelled consistently, and every citation in `1.1` follows exact OVEC Author-Year format with page numbers.
