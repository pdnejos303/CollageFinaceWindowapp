---
name: spvc-ch02-literature
description: >-
  Authors, formats, and audits Chapter 2 (บทที่ 2 เอกสารและงานวิจัยที่เกี่ยวข้อง)
  for SPVC / OVEC Thai vocational graduation project reports (ระดับ ปวช./ปวส.).
  Enforces exact OVEC pp. 78-82 & SPVC layout rules, subsections 2.1-2.4, OVEC
  Author-Year in-text citations (Thai & foreign Rule 3.1-3.3), block quotes,
  academic tables with split continuations & source lines, visual IPO conceptual
  framework diagrams, and programmatic + visual QA verification.
---

# SPVC / OVEC Chapter 2 Skill: Literature Review & Conceptual Framework (`spvc-ch02-literature`)

Use this standalone skill whenever drafting, refactoring, formatting, or auditing **Chapter 2 (`บทที่ 2 เอกสารและงานวิจัยที่เกี่ยวข้อง`)** of a Thai vocational graduation project report (โครงงานพัฒนาสมรรถนะวิชาชีพ ระดับ ปวช./ปวส.).

---

## 1. SPVC Default vs. OVEC National Manual Matrix (Chapter 2)

Never mix SPVC local defaults (`SPVC_Doucment.txt`) and OVEC manual rules (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–82) silently. Lock these 6 switches in `settings:` before authoring:

| Rule Area | SPVC Default (`college_finance_project.yaml`) | OVEC Official Manual (pp. 78–82) | YAML Switch |
| --- | --- | --- | --- |
| **Chapter Title** | `บทที่ 2` / `เอกสารและงานวิจัยที่เกี่ยวข้อง` | `บทที่ 2` / `แนวคิดและเอกสารที่เกี่ยวข้อง` (p. 78) | `chapters[1].title` |
| **Font Family** | `TH Sarabun New 16 pt` | `Angsana New` / `Cordia New 16 pt` (p. 79) | `settings.font_name` |
| **Section Headings** | Numbered `2.1`–`2.4` (L1 flush-left, `space_before=16 pt`); L2 `2.1.1` at `0.50"` (`720 dxa`) | Unnumbered bold L1 flush-left (2 blank lines above = `24 pt`); L2 indented 11 chars / start char 12 (`~0.75"` / `1080 dxa`, p. 80) | `settings.heading_style`: `"numbered"` \| `"unnumbered"` |
| **Table Caption Prefix** | `ตารางที่ 1` + 2 spaces + title | `ตาราง 1` + 2-char gap + title (p. 81 Rules 2–3) | `settings.table_prefix`: `"ตารางที่"` \| `"ตาราง"` |
| **Table Border Style** | `full_grid` (solid outer/header `sz="8"` ≥ `1.0 pt` to prevent 108-DPI dropout, `#EEF2F7` header fill) | `academic_double` (double top rule, single bottom on non-final split chunk, double bottom on final chunk, no outer vertical lines, p. 81 Rule 6) | `settings.table_border_style`: `"full_grid"` \| `"academic_double"` |
| **Numbering Sequence** | Continuous `1..N` across entire report incl. appendices | Continuous `1..N` across entire report incl. appendices (p. 81 Rule 2, p. 82 Rule 3) | `settings.numbering_style`: `"continuous"` |

---

## 2. Exact Page Geometry, Typography & OOXML Rules

### 2.1 Paper, Margins & Opening Page (OVEC pp. 79–80)
- **Paper**: Strict Portrait ISO A4 (`210 × 297 mm` / `8.27 × 11.69 in` / `11906 × 16838 dxa`, `w:code="9"`, `w:orient="portrait"`). Printable width = **`5.77 in` (`8308 dxa`)**.
- **Opening Page of Chapter 2**:
  - Top margin = **`2.0 in`** (implemented as `1.5 in` section top margin + exact `0.5 in` / `720 dxa` `keepNext` top spacer paragraph).
  - Left = `1.5 in`, Right = `1.0 in`, Bottom = `1.0 in`.
  - **Page Number**: **HIDDEN** via `<w:titlePg/>` (still counted continuously in Arabic sequence from Chapter 1!).
  - **Chapter Heading**: Centered, bold (`w:b` + `w:bCs`), **no underline**:
    - Line 1: `บทที่ 2` (`20 pt` bold)
    - Line 2: `เอกสารและงานวิจัยที่เกี่ยวข้อง` (`18 pt` bold). If a custom title exceeds 1 line, split into 2 lines in an **inverted triangle** (longer line on top, shorter line centered below — OVEC p. 80 Rule 1) via `title_lines:`.
  - **Spacing Below Title**: Exactly **2 blank lines** before the Chapter 2 opening intro paragraph.
- **Continuation Pages (2nd page of Chapter 2 onward)**:
  - Top = `1.5 in`, Left = `1.5 in`, Right = `1.0 in`, Bottom = `1.0 in`.
  - **Page Number**: Continuous Arabic (`7, 8, 9, ...`), `16 pt` regular, top-right at **`1.0 in` from top and right edges**.

### 2.2 Body Typography, Indents & Wrapping
- **Global `No Spacing`**: `line_spacing = 1.0` (`lineRule="auto"`), `0 pt` before/after on body prose and all table cells.
- **Complex-Script OOXML Lock**: Every run sets all 4 font slots (`w:ascii`, `w:hAnsi`, `w:eastAsia`, `w:cs`), matching `w:sz`/`w:szCs`, `w:lang w:val="en-US" w:bidi="th-TH"`, and **both** `<w:b/>` + `<w:bCs/>` on bold Thai runs.
- **Paragraph Indent**: First-line indent = **`0.50 in` (`720 dxa`)** (approx. 7 characters, starting at char 8 — OVEC p. 79 Rule 3). Alignment = `thaiDistribute` for Thai prose (`JUSTIFY` for English).
- **Heading Spacing & Indents**:
  - **L1 (`2.1`–`2.4`, `Heading 2`)**: `16 pt` bold, flush-left (`0.0"`), `space_before = 16 pt` (`320 dxa`; `24 pt` in OVEC unnumbered mode), `keep_with_next=True`, `keep_lines=True`. Never stack L1 directly onto L2 without a 1–2 sentence lead-in.
  - **L2 (`2.1.1`–`2.1.4`, `Heading 3`)**: `16 pt` bold, `left_indent = 0.50 in` (`720 dxa` SPVC) / `0.75 in` (`1080 dxa` OVEC), **`space_before = 8 pt` (`160 dxa`)** (auto-suppressed by Word at top of page — prevents visual crowding against the previous subsection's last line!), `keep_with_next=True`. Keep titles concise (1 line preferred); if 2 lines, apply hanging indent matching the numeric prefix width.
  - **L3 (`2.1.1.1`)**: `16 pt` bold, `left_indent = 0.75 in` (SPVC) / `1.00 in` (OVEC), `space_before = 6 pt`.
- **Thai Word Wrapping & Foreign Terms (OVEC p. 79 Rules 4 & 6)**:
  - **NEVER** break Thai words, loanwords (`อะซิงโครนัส`, `เดสก์ท็อป`, `ไลบรารี`), or personal names (`วรยุทธ`, `นัฎจรี`, `สุวาร์โน`) mid-word across line wraps.
  - Introduce every foreign technical term in **Thai first, followed by English in parentheses**, e.g., `วงจรการพัฒนาระบบ (System Development Life Cycle: SDLC)` (OVEC p. 79 Rule 6).
  - Protect ` : ` in citations with NBSP (`\u00A0: `) so a colon never orphans at the start of a line.

---

## 3. Mandatory Structure & Content Blueprints (`2.1`–`2.4`)

Chapter 2 MUST open with a 3–5 line **introductory lead-in paragraph (`intro_paragraphs`)** naming the project and previewing the 4 subsections (`...คณะผู้จัดทำได้ศึกษาค้นคว้าเอกสาร แนวคิด ทฤษฎี เทคโนโลยี และงานวิจัยที่เกี่ยวข้อง ... โดยมีรายละเอียดดังต่อไปนี้`), followed by all 4 mandatory SPVC subsections:

### `2.1 แนวคิดและทฤษฎีที่เกี่ยวข้อง` (Concepts & Theories)
- Start with a brief **1–2 sentence lead-in** introducing the theoretical pillars (never stack `2.1` directly onto `2.1.1`).
- Organize into 3–5 focused `2.1.x` subheadings directly tied to the project domain:
  - `2.1.1` Domain / institutional workflow & regulations (e.g., school finance/accounting regulations, OVEC standards)
  - `2.1.2` Software engineering / SDLC & architecture theory (e.g., Sommerville SDLC & Layered Architecture)
  - `2.1.3` Security, compliance, or algorithmic foundation (e.g., PDPA, NIST SP 800-132, RBAC, SHA-256 Hash Chain)
  - `2.1.4` UI/UX design principles & software quality evaluation standards (e.g., ISO/IEC 25010:2023)
- Every theoretical claim MUST be grounded in a properly formatted OVEC in-text citation matching `bibliography` **1-to-1**.

### `2.2 เทคโนโลยีและเครื่องมือที่ใช้ในการวิจัย` (Technologies & Tools)
- Open with a concise narrative overview introducing the primary stack, citing official documentation/maintainers in OVEC format, and cross-referencing the summary table via `{{ref:tbl_tech_stack}}`.
- Present a structured **Technology Summary Table** (`หมวดหมู่` | `เทคโนโลยี / เครื่องมือ` | `เวอร์ชัน` | `บทบาทและหน้าที่ในระบบ`):
  - **Code-vs-Doc Truth Lock**: Every version number, file count, table count, index count, and test count MUST match the live repository (`requirements.txt`, `package.json`, `pytest` output) 100%.
  - **No raw dev artifacts** in academic prose or table cells (never leak local folder names like `EXofBill`, temp paths, or internal scratch filenames).
  - Always include a `source:` (`ที่มา:`) line below the table.

### `2.3 งานวิจัยที่เกี่ยวข้อง` (Related Research Studies)
- Open with a 2–4 line lead-in stating the number of studies reviewed (recommended **4–6 real, verifiable studies** from ThaiLIS / TCI / IEEE / Scopus / JOIV: e.g., 3–4 Thai + 1–2 international).
- Write **1 cohesive paragraph per study** (never bullet fragments) covering 5 elements in order:
  1. **Author(s) & Year (+ Pages/Article ID)** — single narrative OVEC citation (NEVER duplicate inside parentheses!)
  2. **Exact study title** inside Thai/English smart quotes (`“...”`)
  3. **Objective & methodology/tech stack**
  4. **Quantitative/qualitative findings** (exact accuracy, error rate, mean/SD, or speed metrics)
  5. **Explicit synthesis tie-back** (`ซึ่งสอดคล้องกับ...` / `ซึ่งเป็นแนวทางในการออกแบบ...`) linking that study directly to this project.
- **Mandatory Closing Synthesis Paragraph** *(frequently missed!)*: Conclude `2.3` with a 4–6 line synthesis paragraph (`จากการทบทวนงานวิจัยที่เกี่ยวข้องทั้ง X เรื่อง สามารถสรุปได้ว่า...`) summarizing common architectural patterns, identifying the **research gap** (e.g., web-only vs offline desktop, lack of tamper-evident audit trails), and justifying the proposed system.

### `2.4 กรอบแนวคิดในการวิจัย` (Conceptual Framework)
- Open with a 2–3 line narrative introducing the framework model (typically **Input–Process–Output (IPO)** for system development projects, or **Independent → Dependent Variables** for survey/experimental studies) and referencing the visual figure (`{{ref:fig_conceptual_framework}}`).
- **Mandatory Visual Diagram (`type: "figure"`)**:
  - Render a clean **300 DPI Portrait diagram** (`width_in: 5.50–5.70`, max height `4.50"`, `TH Sarabun New`, crisp black directional arrows `→`, `#EEF2F7`/`#FFFFFF` high-contrast boxes, zero `SegoeUISymbol`).
  - Place centered bold caption **below** the figure (`ภาพที่ X กรอบแนวคิดในการวิจัย...`) per OVEC p. 82 Rule 1, plus flush-left `ที่มา:` (`14 pt`).
- **Optional Supporting IPO Table** *(if also included)*:
  - Must fit cleanly on **ONE single page** (NEVER split a 4-row table `1+3` across pages!).
  - Must include a `source:` (`ที่มา:`) line and zero raw local filenames.
- **Mandatory Closing Narrative**: End §2.4 with a 3–4 line concluding paragraph explaining how the Input factors flow through the Process stages to produce the Output & Outcome, bridging cleanly to Chapter 3 (`วิธีดำเนินการวิจัย`).

---

## 4. OVEC Citation & Block Quote Specification (OVEC p. 81)

### 4.1 In-Text Citations (Author-Year System — ZERO APA Mixing)
**NEVER** use APA comma-before-year `(Author, 2020)` or `et al.` in OVEC mode. Always use **period after author + space-colon-space before pages (`\u00A0: `)**:

| Pattern | Exact OVEC p. 81 Format | Example |
| --- | --- | --- |
| **Parenthetical — Thai (1 author)** | `(ชื่อ ชื่อสกุล. พ.ศ.\u00A0: หน้า)` | `(วชิรางกูล สร้อยเสนา. 2536 : 4)` |
| **Narrative — Thai (Rule 3.2)** | `ชื่อ ชื่อสกุล (พ.ศ.\u00A0: หน้า) ...` *(DO NOT repeat author in parens!)* | `สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา (2568 : e2047) ได้ศึกษาวิจัยเรื่อง...` |
| **2 Thai Authors** | `ชื่อ1 นามสกุล1 และชื่อ2 นามสกุล2 (พ.ศ.\u00A0: หน้า)` | `พัชราพร ด่านธนธรณ์ และนันทวรรณ ชาญวิชา (2569 : e2613)` |
| **3 Thai Authors (narrative)** | `ชื่อ1 นามสกุล1 ชื่อ2 นามสกุล2 และชื่อ3 นามสกุล3 (พ.ศ.\u00A0: หน้า)` *(avoid English `,` in Thai prose)* | `ณรงค์ ทารัตน์ วิสุมาลี พรมสวัสดิ์ และธานินทร์ กองลุน (2562 : 14-28)` |
| **>3 Thai Authors** | `ชื่อ1 นามสกุล1 และคนอื่น ๆ (พ.ศ.\u00A0: หน้า)` | `สมชาย ใจดี และคนอื่น ๆ (2567 : 12-15)` |
| **Corporate / Agency (named in prose)** | `ชื่อหน่วยงาน (พ.ศ. ก; พ.ศ. ข)` *(DO NOT repeat agency inside parens!)* | `สำนักงานคณะกรรมการการอาชีวศึกษา (2563 ก; 2563 ข)` |
| **Statute / Act (named in prose)** | `พระราชบัญญัติ... พ.ศ. XXXX (XXXX\u00A0: หน้า)` *(DO NOT repeat Act title!)* | `พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562 (2562 : 52-95)` |
| **Foreign Individual (Rule 3.3)** | `นามสกุลภาษาไทย (Surname. YYYY\u00A0: pp)` *(surname ONLY, Thai transliteration first!)* | `ซอมเมอร์วิลล์ (Sommerville. 2016 : 29-34)` |
| **Foreign 2–3 Authors (Rule 3.3)** | `สกุล1 และสกุล2 (S1 and S2. YYYY\u00A0: pp)` / `สกุล1 สกุล2 และสกุล3 (S1, S2, and S3. YYYY\u00A0: pp)` | `สุวาร์โน เซียฮาน และลิม (Suwarno, Siahaan, and Lim. 2026 : 1417-1424)` |
| **Foreign Organization / Standards (Rule 3.3 + p. 79 Rule 6)** | `ชื่อหน่วยงานภาษาไทย (English Organization. YYYY\u00A0: pp)` | `สถาบันมาตรฐานและเทคโนโลยีแห่งชาติสหรัฐอเมริกา (National Institute of Standards and Technology. 2010 : 6-8)` |

### 4.2 Direct Block Quotes & Ellipses (OVEC p. 81 Rules 1–2)
- **Short quotes ($\le 3$ lines)**: Integrate inline inside `“...”` with OVEC citation immediately following.
- **Long block quotes ($> 3$ lines)**: Separate onto a new paragraph, **indented 8 characters from left margin (start at char 9 = `0.57 in` / `820 dxa` left indent throughout)**, no quotation marks, `No Spacing`.
- **Omitted text**: Use three spaced periods `. . .` (not `...` or `…`).

---

## 5. Academic Table Rules for Chapter 2 (OVEC p. 81 Rules 1–6)

1. **Four Mandatory Components (Rule 1)**: (a) Table number, (b) Title, (c) Table body, (d) **Source line (`ที่มา:`)** — NEVER omit `source:`!
2. **Caption Placement & Hanging Alignment (Rules 2–3)**:
   - Flush-left **above** table, bold prefix (`ตารางที่ 1  ` or OVEC `ตาราง 1  ` with 2-space gap), regular title text.
   - Wrapped 2nd line MUST hang directly beneath the 1st character of the title (`_measure_caption_prefix_in`, tolerance $\le 0.02\text{"}$).
3. **Single-Page Rule & Clean Splitting (Rules 1 & 5)**:
   - Keep tables $\le 6$ rows intact on **one page** (use `page_break_before: true` rather than splitting `1+3`!).
   - Split ONLY when a table genuinely exceeds one page height (e.g., $\ge 10$ rows). On continuation pages: print bold **`ตารางที่ X (ต่อ)`** (or `ตาราง X (ต่อ)`) flush-left (excluded from LOT), repeat `<w:tblHeader/>` with `keepNext` on all header cell paragraphs, and balance chunks so no page has $>35\%$ awkward whitespace.
4. **Borders (Rule 6 + Anti-Dropout Spec)**:
   - **OVEC `academic_double`**: Double top border (`w:val="double" sz="4"`), single border under header (`sz="6"`), **single bottom border (`sz="6"`) on non-final split chunks**, **double bottom border (`w:val="double" sz="4"`) on final chunk only**, zero vertical borders.
   - **SPVC `full_grid`**: Outer & header `top`/`bottom` MUST be **`sz="8"` (`1.0 pt`)** (NEVER `sz="6"`, which drops out invisibly at 108 DPI PDF render when paired with `#EEF2F7` shading!).
5. **Column Widths & Wrapping**:
   - Exact sum $\le 5.77\text{"}$ (`8308 dxa`). Give narrow metadata columns like `เวอร์ชัน` at least **`0.90"`** so values like `3.x (Built-in)` or `Standard Lib` do not wrap awkwardly.
   - Use `15 pt` for 4-column tables, `14 pt` for $\ge 6$ columns.
6. **Source Line (`ที่มา:`) Formatting**:
   - Print once below the final chunk (`14 pt`, bold `ที่มา: `, regular body), with `space_before = 4 pt` and hanging indent `0.40 in` so wrapped line 2 aligns under the source text.

---

## 6. Authoring Template (YAML — Drop-In Ready)

```yaml
  - number: 2
    title: "เอกสารและงานวิจัยที่เกี่ยวข้อง"
    intro_paragraphs:
      - "ในการดำเนินโครงงานวิจัยเรื่อง<ชื่อโครงงานภาษาไทย> คณะผู้จัดทำได้ศึกษาค้นคว้าเอกสาร แนวคิด ทฤษฎี เทคโนโลยี และงานวิจัยที่เกี่ยวข้อง เพื่อใช้เป็นกรอบแนวทางในการออกแบบและพัฒนาระบบ โดยมีรายละเอียดดังต่อไปนี้"
    sections:
      - id: "2.1"
        title: "แนวคิดและทฤษฎีที่เกี่ยวข้อง"
        blocks:
          - type: "paragraph"
            text: "การศึกษาแนวคิดและทฤษฎีที่เกี่ยวข้องกับโครงงานฉบับนี้ครอบคลุม 4 ด้านหลัก ได้แก่ ระบบสารสนเทศเฉพาะทาง วงจรการพัฒนาระบบ ความมั่นคงปลอดภัยสารสนเทศ และการออกแบบส่วนติดต่อผู้ใช้ ดังรายละเอียดต่อไปนี้"
          - type: "subheading"
            level: 2
            title: "2.1.1 <แนวคิดเฉพาะทาง / ระเบียบปฏิบัติ>"
          - type: "paragraph"
            text: "...สอดคล้องกับแนวปฏิบัติของสำนักงานคณะกรรมการการอาชีวศึกษา (2563 ก; 2563 ข)..."
          - type: "subheading"
            level: 2
            title: "2.1.2 วงจรการพัฒนาระบบ (System Development Life Cycle: SDLC)"
          - type: "paragraph"
            text: "...ตามแนวคิดของซอมเมอร์วิลล์ (Sommerville. 2016 : 29-34)..."
          - type: "subheading"
            level: 2
            title: "2.1.3 แนวคิดความมั่นคงปลอดภัยสารสนเทศและการคุ้มครองข้อมูลส่วนบุคคล (PDPA)"
          - type: "paragraph"
            text: "...ตามพระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562 (2562 : 52-95) และข้อแนะนำมาตรฐาน NIST SP 800-132 ของสถาบันมาตรฐานและเทคโนโลยีแห่งชาติสหรัฐอเมริกา (National Institute of Standards and Technology. 2010 : 6-8)..."
          - type: "subheading"
            level: 2
            title: "2.1.4 การออกแบบส่วนติดต่อผู้ใช้ (UI/UX) และมาตรฐานคุณภาพซอฟต์แวร์"
          - type: "paragraph"
            text: "...อ้างอิงกรอบมาตรฐาน ISO/IEC 25010:2023 ขององค์การระหว่างประเทศว่าด้วยการมาตรฐาน (International Organization for Standardization. 2023 : 10-18)..."

      - id: "2.2"
        title: "เทคโนโลยีและเครื่องมือที่ใช้ในการวิจัย"
        blocks:
          - type: "paragraph"
            text: "...พัฒนาด้วยภาษาไพธอนของมูลนิธิซอฟต์แวร์ไพธอน (Python Software Foundation. 2026) ... ดังสรุปไว้ใน{{ref:tbl_tech_stack}}"
          - type: "table"
            id: "tbl_tech_stack"
            title: "เทคโนโลยี ไลบรารี และเครื่องมือที่ใช้ในการพัฒนาระบบ <ชื่อระบบ>"
            font_size: 15
            split_at_rows: [8, 4]   # Omit split_at_rows if <= 7 rows!
            headers: ["หมวดหมู่", "เทคโนโลยี / เครื่องมือ", "เวอร์ชัน", "บทบาทและหน้าที่ในระบบ"]
            col_widths_in: [1.10, 1.42, 0.90, 2.35]
            align: ["left", "left", "center", "left"]
            rows:
              - ["ภาษาพัฒนาหลัก", "Python (64-bit)", "3.12.3", "..."]
            source: "รวบรวมจากไฟล์ requirements.txt และโครงสร้างซอร์สโค้ดของระบบ (2569)"

      - id: "2.3"
        title: "งานวิจัยที่เกี่ยวข้อง"
        blocks:
          - type: "paragraph"
            text: "ในการทบทวนวรรณกรรมด้าน... คณะผู้จัดทำได้ศึกษางานวิจัยที่เกี่ยวข้องจำนวน 5 เรื่อง ดังรายละเอียดต่อไปนี้"
          - type: "paragraph"
            text: "สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา (2568 : e2047) ได้ศึกษาวิจัยเรื่อง “...” โดยมีวัตถุประสงค์เพื่อ... ผลการศึกษาพบว่า... ซึ่งสอดคล้องกับ..."
          - type: "paragraph"
            text: "สุวาร์โน เซียฮาน และลิม (Suwarno, Siahaan, and Lim. 2026 : 1417-1424) ได้ศึกษาวิจัยเรื่อง “...” ผลการศึกษาพบว่า... ซึ่งสนับสนุนการเลือกใช้..."
          - type: "paragraph"
            text: "จากการทบทวนงานวิจัยที่เกี่ยวข้องทั้ง 5 เรื่อง สามารถสรุปได้ว่า... อย่างไรก็ตาม งานวิจัยส่วนใหญ่ยังเน้น... โครงงานนี้จึงบูรณาการแนวคิดดังกล่าวมาพัฒนาเป็น..."

      - id: "2.4"
        title: "กรอบแนวคิดในการวิจัย"
        blocks:
          - type: "paragraph"
            text: "จากการศึกษาสภาพปัญหา แนวคิด ทฤษฎี และงานวิจัยที่เกี่ยวข้องข้างต้น สามารถกำหนดกรอบแนวคิดในการวิจัยรูปแบบปัจจัยนำเข้า กระบวนการ และผลผลิต (Input–Process–Output: IPO) ดังแสดงใน{{ref:fig_conceptual_framework}}"
          - type: "figure"
            id: "fig_conceptual_framework"
            path: "figures/fig_ch2_conceptual_framework.png"
            width_in: 5.65
            caption: "กรอบแนวคิดในการวิจัย (Input–Process–Output) ของระบบ <ชื่อระบบ>"
            source: "สังเคราะห์จากแนวคิดทฤษฎีและสภาพปัญหาของหน่วยงาน (2569)"
          - type: "paragraph"
            text: "จาก{{ref:fig_conceptual_framework}} แสดงให้เห็นความเชื่อมโยงตั้งแต่ปัจจัยนำเข้า... ผ่านกระบวนการวิเคราะห์ ออกแบบ พัฒนา และทดสอบระบบ จนได้ผลผลิตและผลลัพธ์ที่นำไปใช้กำหนดวิธีดำเนินการวิจัยในบทที่ 3 ต่อไป"
```

---

## 7. Real Pitfalls Caught in Forensic Audits (Never Repeat)

| # | Real Failure Seen in Audit | Why It Fails | Exact Fix |
| --- | --- | --- | --- |
| 1 | `สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา (2568) ได้ศึกษาวิจัยเรื่อง “...” (สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา. 2568)` | Violates OVEC p. 81 Rule 3.2 (repeats author+year already in narrative) | `สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา (2568 : e2047) ได้ศึกษาวิจัยเรื่อง “...”` |
| 2 | `พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562 (พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562. 2562 : 52-95)` | Duplicates full Act name + awkward `2562. 2562` | `พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562 (2562 : 52-95)` |
| 3 | `มาตรฐาน NIST SP 800-132 (National Institute of Standards and Technology. 2010 : 6-8)` | Violates OVEC p. 81 Rule 3.3 & p. 79 Rule 6 (no Thai org name before foreign parens) | Add Thai name first: `สถาบันมาตรฐานและเทคโนโลยีแห่งชาติสหรัฐอเมริกา (National Institute of Standards and Technology. 2010 : 6-8)` |
| 4 | `§2.4` has only a split text table (`split_at_rows: [1]` → 1 row on P21, 3 rows on P22, 52.9% blank) and NO diagram | Missing expected visual IPO conceptual framework diagram; violates OVEC p. 81 Rules 1 & 5 | Embed 300-DPI IPO diagram (`type: "figure"`); keep any $\le 6$-row summary table intact on 1 page |
| 5 | `(เอกสารตัวอย่างอ้างอิงภายใน EXofBill)` inside Table 2 | Leaks raw local folder name into formal graduation report | Replace with formal academic wording `(ต้นแบบใบเสร็จรับเงินของหน่วยงาน)` |
| 6 | Table 2 omits `source:` (`ที่มา:`) | Violates OVEC p. 81 Rule 1 (4 mandatory table parts) | Always provide `source:` on every Chapter 2 table & figure |
| 7 | `full_grid` top border `sz="6"` (`0.75 pt`) vanishes above `#EEF2F7` header at 1.5× PDF render | Sub-pixel raster dropout at top-of-page tables (P18, P19, P22) | Bump outer/header `top`/`bottom` to `sz="8"` (`1.0 pt`) or use OVEC `academic_double` |
| 8 | `อะซิงโค / รนัส` and `(วร / ยุทธ` mid-word line breaks | Violates OVEC p. 79 Rule 4; caused by aggressive ZWSP insertion | Add loanwords & author names to protected dictionary; eliminate duplicate parens |
| 9 | `2.1.2`, `2.1.4` (`Heading 3`) have `space_before = 0 pt` | Subheadings visually collide with preceding paragraph's bottom line | Set `space_before_pt = 8.0` on L2 subheadings (auto-suppressed at page top) |
| 10 | `2.3` ends abruptly after Study 5; `2.1` jumps straight to `2.1.1` | Weak academic synthesis & stacked headings | Add 1–2 line lead-in under `2.1` and closing synthesis paragraphs under `2.3` and `2.4` |

---

## 8. Verification Checklists (Programmatic + Visual)

### A. Programmatic Pre-Flight & OOXML/PDF Gate
1. **Input Lint**: `python SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py --input <yaml_or_dir> --compact` → `errors: 0`, `unreferenced_bib: 0`, `uncited_in_text: 0`.
2. **Duplicate Citation Regex Audit**: Verify ZERO matches for `\(\d{4}\)[^.\n]{0,220}\([^()]{10,}\.\s*\d{4}` in Chapter 2 YAML/MD.
3. **Raw Dev Artifact & Placeholder Scan**: Verify ZERO local folder/temp leaks (`EXofBill`, `C:\`, `/tmp`, `TODO`) and ZERO forbidden symbols (`✓`, `✗`, `☐`, `➔`, emojis).
4. **DOCX + PDF Validator**: `validate_spvc_docx.py --input <out.docx> --pdf <out.pdf> --compact` → `passed: true`, `non_a4_pages: []`, `landscape_pages: []`, `orphan_table_headers: []`.
5. **Chapter 2 OOXML Spot-Check**:
   - Opening page top margin = `2.00" ± 0.05"` (`P` spacer `720 dxa` + `1.5"` margin), `<w:titlePg/>` hides opening page no., 2 blank lines below `Heading 1`.
   - `Heading 3` (`2.1.x`) has `space_before >= 160 dxa` (`8 pt`) and `left_indent = 720 dxa` (SPVC) or `1080 dxa` (OVEC).
   - Every `<w:tbl>` width `<= 8308 dxa`, header row has `w:tblHeader` + `cantSplit` + `keepNext`, border `top`/`bottom` `sz >= 8` (or `double` for `academic_double`), and every table is followed by a `ที่มา:` paragraph.
   - `§2.4` contains at least 1 embedded `<w:drawing>` (300 DPI IPO Conceptual Framework diagram).

### B. Visual QA Checklist (Human / Rendered Page Review)
- [ ] **Opening page**: `บทที่ 2` centered at `2.0"` top, no underline, no page number, 2 crisp blank lines, intro paragraph, no stacked `2.1`/`2.1.1` headings.
- [ ] **Heading rhythm**: Clear visual gap above every `2.1`–`2.4` and `2.1.1`–`2.1.4`; no orphaned heading at bottom of page; no awkward unhung 2-line subheadings.
- [ ] **Citations**: Zero duplicated author+year parens; every foreign author/org has Thai name/transliteration before parentheses; zero APA `(Author, YYYY)` leaks; zero orphan `:` at line starts.
- [ ] **Thai wrapping**: Scan every line end/start for zero mid-word or mid-name splits and zero over-stretched `thaiDistribute` gaps.
- [ ] **Tables**: Top border clearly crisp at 100–150% zoom; caption line 2 aligns directly under title's 1st character; `(ต่อ)` header repeats column headers cleanly; split chunks balanced (no $>40\%$ empty trailing page); `ที่มา:` spaced cleanly below final chunk with hanging indent.
- [ ] **§2.4 Conceptual Framework**: Crisp IPO box-and-arrow diagram centered with caption below + `ที่มา:` + closing narrative bridging to Chapter 3.
