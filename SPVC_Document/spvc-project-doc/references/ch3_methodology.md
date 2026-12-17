# SPVC / OVEC Chapter 3 Reference — บทที่ 3 วิธีดำเนินการวิจัย (`ch3_methodology.md`)

> **Scope & Progressive Disclosure Rule:** Read `project_context.md` first (for locked `level`, `sample_group`, `sample_size_n`, `ioc_experts`, `likert_scale_author`, `objectives`, and `switches`). Read **this file** ONLY when authoring or auditing `chapters/ch03.md`. Do **NOT** read other chapter reference files (`ch1`, `ch2`, `ch4`–`ch6`, `front_matter.md`, `back_matter.md`) unless actively editing them.
>
> **Strict Zero-Vision Policy:** **NEVER** call `read_file` or Vision tools on `.pdf`, `.png`, `.jpg`, `.jpeg`, or `.webp` files — including Architecture, Context/DFD, Use Case, ER, or Workflow diagrams, or the raw OVEC PDF (`4. คู่มือฯ.pdf`). Read `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` for OVEC rules and audit EVERY figure in `figures/` via `python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <figures_dir>`.

---

## 1. Chapter 3 Structure: SPVC ปวส. vs. OVEC ปวช.

| Section | SPVC ปวส. (`SPVC_Doucment.txt`, Full Research) | OVEC ปวช. (`คู่มือฯ` p. 78, Condensed) | Cross-Chapter Sync Anchor |
| :---: | :--- | :--- | :--- |
| **Opening** | `# บทที่ 3 วิธีดำเนินการวิจัย` + 1 intro paragraph | `# บทที่ 3 วิธีดำเนินงานโครงงาน` + 1 intro paragraph | Top `2.0 in`, 2 blank lines below |
| **3.1** | `## 3.1 ประชากรและกลุ่มตัวอย่าง` (`3.1.1`, `3.1.2`) | `## 3.1 แผนการดำเนินงานและวัสดุอุปกรณ์` | `sample_group` & `sample_size_n` match `project_context.md`, Abstract, Ch. 1.4.3, Ch. 4.3 |
| **3.2** | `## 3.2 เครื่องมือที่ใช้ในการวิจัย` | `## 3.2 ขั้นตอนการออกแบบและพัฒนาชิ้นงาน` | Verified software/test tools + 16–20 item questionnaire (4 domains × 4–5 items) |
| **3.3** | `## 3.3 การสร้างและตรวจสอบคุณภาพเครื่องมือ` | `## 3.3 สถิติที่ใช้ในการวิเคราะห์ข้อมูล` | IOC by $\ge 3$ experts (`ioc_experts`), threshold `>= 0.50`, automated test suite |
| **3.4** | `## 3.4 วิธีการดำเนินการวิจัย` (`3.4.1`–`3.4.6`) | *(Merged into 3.1–3.2 in ปวช.)* | Portrait A4 diagrams (`<= 5.77 in`) + **18-week black-arrow Gantt** + Budget table |
| **3.5** | `## 3.5 การเก็บรวบรวมข้อมูล` | *(Merged into 3.2 in ปวช.)* | Technical test protocol + user trial & questionnaire collection (`N` copies) |
| **3.6** | `## 3.6 การวิเคราะห์ข้อมูลและสถิติที่ใช้` | *(In 3.3 in ปวช.)* | **All 4 Native OMML equations** ($P, IOC, \bar{x}, S.D.$) + **exact Likert table** (`likert_scale_author`) |

---

## 2. Section-by-Section Rules & Copy-Ready Examples

### 2.1 `3.1 ประชากรและกลุ่มตัวอย่าง`
- Split cleanly into `### 3.1.1 ประชากร` and `### 3.1.2 กลุ่มตัวอย่าง`.
- State the exact **population**, **sample size `N`**, **sampling method** (e.g., Purposive Sampling / การเลือกแบบเจาะจง or Convenience Sampling), and **inclusion criteria**.
- **Sample-Size `N` Consistency Lock:** Check `sample_size_n` in `project_context.md`. NEVER hardcode a concrete number (`30 คน`) in Ch. 3.1 while leaving `[กรอกข้อมูลจริง: N]` in Abstract or Ch. 4.3 (`lint_spvc_input.py` flags contradictions!).

```markdown
## 3.1 ประชากรและกลุ่มตัวอย่าง

### 3.1.1 ประชากร

ประชากรที่ใช้ในการวิจัยครั้งนี้ ได้แก่ เจ้าหน้าที่งานการเงินและบัญชี ครูผู้ปฏิบัติหน้าที่รับชำระค่าบำรุงการศึกษา และบุคลากรที่เกี่ยวข้องกับการใช้งานระบบการเงินของวิทยาลัยอาชีวศึกษาสุพรรณบุรี ในภาคเรียนที่ 2 ปีการศึกษา 2569

### 3.1.2 กลุ่มตัวอย่าง

กลุ่มตัวอย่างที่ใช้ในการทดลองใช้งานและประเมินความพึงพอใจ คัดเลือกด้วยวิธีการเลือกแบบเจาะจง (Purposive Sampling) จากผู้ที่มีส่วนเกี่ยวข้องโดยตรงกับการออกใบเสร็จรับเงินและการตรวจสอบทางบัญชี จำนวน [กรอกข้อมูลจริง: N] คน ประกอบด้วย [กรอกข้อมูลจริง: ตำแหน่ง/บทบาทของกลุ่มตัวอย่าง เช่น หัวหน้างานการเงิน เจ้าหน้าที่การเงิน และผู้ตรวจสอบภายใน]
```

---

### 2.2 `3.2 เครื่องมือที่ใช้ในการวิจัย`
List all **3 instrument categories** (verified against live codebase):
1. **เครื่องมือเชิงซอฟต์แวร์ / ชิ้นงาน:** The developed system/product + installer + built-in help/manual.
2. **เครื่องมือทดสอบประสิทธิภาพและความถูกต้อง:** Automated test suite (e.g., Pytest suites & exact test-case count verified live) and performance benchmark.
3. **แบบประเมินความพึงพอใจของผู้ใช้งาน:** 5-point Likert scale questionnaire with **16–20 items evenly balanced across 4 domains (4–5 items/domain)** + open-ended feedback (full form in `ภาคผนวก ข`).

```markdown
## 3.2 เครื่องมือที่ใช้ในการวิจัย

1. **เครื่องมือเชิงซอฟต์แวร์:** ระบบออกใบเสร็จรับเงินค่าเทอมแบบเดสก์ท็อป (SPVC Smart Receipt Desktop System) เวอร์ชัน 2.0.0 พร้อมตัวติดตั้งสำหรับระบบปฏิบัติการวินโดวส์และคู่มือการใช้งาน
2. **เครื่องมือทดสอบประสิทธิภาพและความถูกต้อง:** ชุดทดสอบอัตโนมัติพัฒนาด้วยไลบรารี Pytest 8.3.4 (Pytest Development Team. 2026) จำนวน 8 ชุดทดสอบ รวม 174 กรณีทดสอบ ครอบคลุมการทดสอบหน่วย (Unit Testing) การทดสอบบูรณาการ (Integration Testing) และการวัดเวลาออกใบเสร็จยกห้องเรียน 30 ฉบับ
3. **แบบประเมินความพึงพอใจของผู้ใช้งานระบบ:** แบบสอบถามมาตราส่วนประมาณค่า 5 ระดับ (5-Point Likert Scale) จำนวน 16 ข้อ แบ่งเป็น 4 ด้าน ด้านละ 4 ข้อ ได้แก่ (1) ด้านความถูกต้องและความครบถ้วนของฟังก์ชันการทำงาน (2) ด้านความสะดวกและความง่ายต่อการใช้งาน (UI/UX) (3) ด้านประสิทธิภาพ ความรวดเร็ว และเอกสารส่งออก และ (4) ด้านความมั่นคงปลอดภัยและการสำรองข้อมูล พร้อมข้อเสนอแนะปลายเปิด (แสดงแบบฟอร์มฉบับเต็มในภาคผนวก ข)
```

---

### 2.3 `3.3 การสร้างและตรวจสอบคุณภาพเครื่องมือ` (Software Verification + IOC)
- Explain how both the **software/system** and the **questionnaire** were constructed and validated.
- **IOC (Index of Item-Objective Congruence) Rules:**
  - Reviewed by an **odd number of experts $\ge 3$** (typically 3 or 5 experts matching `ioc_experts` in `project_context.md`).
  - Scoring criteria: **`+1`** = แน่ใจว่าข้อคำถามสอดคล้องกับวัตถุประสงค์, **`0`** = ไม่แน่ใจ, **`-1`** = ไม่สอดคล้อง.
  - Acceptance criterion: **`IOC >= 0.50`** per item (typical accepted range `0.67–1.00`; items `< 0.50` must be revised or dropped).
  - If IOC data has not yet been collected, use an honest placeholder `[กรอกข้อมูลจริง: รายชื่อ/วุฒิผู้เชี่ยวชาญและช่วงค่า IOC]` — NEVER invent fake expert names or IOC scores!

```markdown
## 3.3 การสร้างและตรวจสอบคุณภาพเครื่องมือ

คณะผู้จัดทำดำเนินการสร้างและตรวจสอบคุณภาพเครื่องมือวิจัยตามลำดับขั้นตอนทางวิชาการ ดังนี้

1. **การศึกษาข้อกำหนดและการออกแบบระบบ:** ศึกษาแบบฟอร์มใบเสร็จรับเงินต้นแบบ บัตรลงทะเบียนรายวิชา (อศท.28) และระเบียบอัตราค่าธรรมเนียม เพื่อกำหนดข้อกำหนดเชิงฟังก์ชันและสถาปัตยกรรมฐานข้อมูล
2. **การตรวจสอบความถูกต้องเชิงวิศวกรรมซอฟต์แวร์:** จัดทำชุดทดสอบอัตโนมัติ (Pytest) ครอบคลุมการคำนวณเงิน คำอ่านบาทไทย สิทธิ์ตามบทบาท (RBAC) การปกปิดข้อมูลส่วนบุคคล (PDPA) การยกเลิกใบเสร็จแบบรักษาหลักฐาน (Soft-Void) ลูกโซ่แฮช SHA-256 และการส่งออกเอกสาร PDF/DOCX/XLSX/PNG
3. **การตรวจสอบความเที่ยงตรงเชิงเนื้อหาของแบบสอบถาม (Content Validity — IOC):** นำร่างแบบประเมินความพึงพอใจเสนอผู้เชี่ยวชาญจำนวน 3 ท่าน ([กรอกข้อมูลจริง: ตำแหน่งและวุฒิการศึกษาของผู้เชี่ยวชาญ]) เพื่อประเมินดัชนีความสอดคล้อง (Item-Objective Congruence: IOC) โดยให้คะแนน +1 (สอดคล้อง), 0 (ไม่แน่ใจ) และ -1 (ไม่สอดคล้อง) และคัดเลือกข้อคำถามที่มีค่า IOC ตั้งแต่ 0.50 ขึ้นไป [กรอกข้อมูลจริง: ผลการประเมิน IOC เช่น มีค่า IOC อยู่ระหว่าง 0.67–1.00 ผ่านเกณฑ์ทุกข้อ]
```

---

### 2.4 `3.4 วิธีการดำเนินการวิจัย` (Portrait A4 Diagrams, 18-Week Black-Arrow Gantt & Budget)

#### A. Technical Design Subsections & Portrait A4 Diagrams (`3.4.1`–`3.4.5`)
- **Strict Portrait A4 Default (`allow_landscape: false`):** ALL Ch. 3.4 diagrams — including System Architecture, Context Diagram / DFD, Use Case Diagram, **ER Diagram**, and Core Workflow/Flowchart — MUST fit cleanly inside **Portrait A4 (`width_in <= 5.77`, recommended `5.35–5.60 in`, max height `7.20 in`, $\ge 200$–$300$ DPI)**. *(Do NOT add `orientation=landscape` unless the advisor explicitly sets `allow_landscape: true` in `meta.yaml` and `project_context.md`!)*
- **Code-vs-Doc Truth Audit on ER Diagram (`3.4.4`):** Explicitly verify exact table count, index count, and distinguish **Enforced SQL `FOREIGN KEY` constraints** from **Logical Reference Keys** directly from the live database schema!
- **Zero-Vision Figure Audit:** Always run `python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <figures_dir>` to verify resolution, aspect ratio, and non-blank integrity — NEVER call `read_file` on `.png`/`.jpg` files.

```markdown
## 3.4 วิธีการดำเนินการวิจัย

### 3.4.1 การออกแบบสถาปัตยกรรมระบบ (System Architecture Design)

ระบบออกแบบเป็นสถาปัตยกรรมแบบแบ่งชั้น 4 ชั้น แยกส่วนติดต่อผู้ใช้ (ui/) ตรรกะธุรกิจและความปลอดภัย (core/) ชั้นส่งออกเอกสารและการแจ้งเตือน (exporters/) และชั้นจัดเก็บข้อมูลถาวร (SQLite 3 โหมด WAL) ดังแสดงใน {{ref:fig_arch}}

<!-- figure: width_in=5.6 source="คณะผู้จัดทำ" -->
![สถาปัตยกรรมระบบแบบแบ่งชั้น 4 ชั้น (4-Layer System Architecture)](figures/fig1_system_architecture.png){#fig_arch}

### 3.4.2 แผนภาพบริบทของระบบ (Context Diagram / DFD Level 0)

แผนภาพบริบทแสดงขอบเขตและกระแสข้อมูลเข้า–ออกระหว่างระบบกับหน่วยงานภายนอกทั้งหมด ดังแสดงใน {{ref:fig_context}}

<!-- figure: width_in=5.6 source="คณะผู้จัดทำ" -->
![แผนภาพบริบทของระบบ (Context Diagram / DFD Level 0)](figures/fig2_context_diagram.png){#fig_context}

### 3.4.3 แผนภาพยูสเคสและการกำหนดสิทธิ์ตามบทบาท (Use Case & RBAC)

ระบบบังคับใช้สิทธิ์ตามบทบาท (RBAC) จำนวน 3 บทบาท ได้แก่ ADMIN, FINANCE และ AUDITOR ดังแสดงใน {{ref:fig_usecase}}

<!-- figure: width_in=5.6 source="คณะผู้จัดทำ" -->
![แผนภาพยูสเคสของระบบ (Use Case Diagram) แสดงบทบาทผู้ใช้งานทั้ง 3 กลุ่ม](figures/fig3_use_case_diagram.png){#fig_usecase}

### 3.4.4 การออกแบบฐานข้อมูล (Database & ER Diagram Design)

ฐานข้อมูล SQLite 3 โหมด WAL ประกอบด้วย 11 ตารางหลักและ 17 ดัชนีสืบค้น โดยบังคับใช้คีย์นอกระดับ SQL (Enforced SQL FOREIGN KEY) จำนวน 2 จุด ได้แก่ student_enrollments.student_id อ้างอิง students(id) และ receipt_items.receipt_id อ้างอิง receipts(id) ส่วนการอ้างอิงข้ามตารางอื่นออกแบบเป็นคีย์อ้างอิงเชิงตรรกะ (Logical Reference Keys) เพื่อรักษาภาพบันทึกข้อมูลย้อนหลัง (Snapshot) ของใบเสร็จทุกฉบับ ดังแสดงใน {{ref:fig_er}}

<!-- figure: width_in=5.35 source="คณะผู้จัดทำ" -->
![แผนภาพความสัมพันธ์ของข้อมูล (Entity-Relationship Diagram) ฐานข้อมูล SQLite](figures/fig4_er_diagram.png){#fig_er}
```

#### B. `3.4.6` 18-Week OVEC Black-Arrow Schedule Table (OVEC pp. 72–73, 77)
- **3-Phase OVEC Framework:** Phase 1 เตรียมการ (Wks 1–4) → Phase 2 ดำเนินงาน (Wks 5–14) → Phase 3 นำเสนอ (Wks 15–18).
- **Mandatory Visual Rules:**
  - Fit cleanly in **Portrait A4 (`5.77 in` total width)**: 20 columns = `[0.33, 2.02, 0.19 × 18]` = `5.77 in`, `font_size: 11.5`, `compact: true`, `cell_padding_v: 20`.
  - Use **`{arrow: both, colspan: N}`** (or `right` / `bar`) on white cells — renders crisp 300-DPI pure-black `#000000` arrows (`ลูกศรสีดำ`) with ZERO `SegoeUISymbol` leaks!
  - **NEVER** use blue cell shading (`#8EA9DB` / `#4472C4`) and **NEVER** emit Unicode arrow symbols (`➔`, `➜`, `➤`).
- **Exact Input Syntax Inside `chapters/ch03.md`:** Use the **` ```spvc-yaml `** rich YAML block fence (canonical; alias ` ```yaml-block `) so `header_rows` + `{arrow: both, colspan: N}` work cleanly inside a Markdown chapter without converting the chapter to `.yaml`!

````markdown
### 3.4.6 แผนการดำเนินงานและงบประมาณโครงการ

แผนการดำเนินงานตลอดระยะเวลา 18 สัปดาห์ตามแนวปฏิบัติของสำนักงานคณะกรรมการการอาชีวศึกษา (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 : 72-73, 77) แสดงใน {{ref:tbl_gantt}} และประมาณการงบประมาณแสดงใน {{ref:tbl_budget}}

```spvc-yaml
type: "table"
id: "tbl_gantt"
title: "แผนการดำเนินงานโครงงาน (ตุลาคม 2569 – กุมภาพันธ์ 2570 : 18 สัปดาห์)"
font_size: 11.5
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
  - ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18"]
col_widths_in: [0.33, 2.02, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19, 0.19]
align: ["center", "left", "center", "center", "center", "center", "center", "center", "center", "center", "center", "center", "center", "center", "center", "center", "center", "center", "center", "center"]
rows:
  - ["1", "ศึกษาปัญหา เก็บข้อมูล และจัดทำแบบเสนอโครงงาน", {arrow: both, colspan: 2}, "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""]
  - ["2", "วิเคราะห์ระบบ ออกแบบฐานข้อมูล และหน้าจอ UI", "", "", {arrow: both, colspan: 2}, "", "", "", "", "", "", "", "", "", "", "", "", "", ""]
  - ["3", "พัฒนาโมดูลแกนหลักและระบบการทำงานหลัก", "", "", "", "", {arrow: both, colspan: 3}, "", "", "", "", "", "", "", "", "", "", ""]
  - ["4", "พัฒนาโมดูลเสริม การส่งออก และความปลอดภัย", "", "", "", "", "", "", "", {arrow: both, colspan: 5}, "", "", "", "", "", ""]
  - ["5", "ทดสอบระบบอัตโนมัติ (Pytest) และแก้ไขข้อบกพร่อง", "", "", "", "", "", "", "", "", "", "", "", "", {arrow: both, colspan: 2}, "", "", "", ""]
  - ["6", "ทดลองใช้จริงกับกลุ่มตัวอย่างและเก็บแบบสอบถาม", "", "", "", "", "", "", "", "", "", "", "", "", "", "", {arrow: both, colspan: 2}, "", ""]
  - ["7", "สรุปผล จัดทำเล่มรายงาน และนำเสนอสอบโครงงาน", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", {arrow: both, colspan: 2}]
source: "ปรับปรุงกรอบระยะเวลา 18 สัปดาห์จากสำนักงานคณะกรรมการการอาชีวศึกษา (2563 : 72-73, 77)"
note: "ลูกศรสีดำแสดงช่วงสัปดาห์ที่ดำเนินการจริง"
```

<!-- table: id=tbl_budget title="ประมาณการงบประมาณและค่าใช้จ่ายในการจัดทำโครงงาน" col_widths="10%,48%,22%,20%" summary_rows=-1 -->
| ลำดับ | รายการค่าใช้จ่าย | จำนวน / หน่วย | จำนวนเงิน (บาท) |
| :---: | :--- | :---: | :---: |
| 1 | ซอฟต์แวร์และไลบรารีพัฒนา (Open Source) | 1 ชุด | 0.00 |
| 2 | ค่ากระดาษ พิมพ์เอกสาร และเข้าเล่มรายงานโครงงาน | 1 เล่ม | 200.00 |
| 3 | ค่าวัสดุสำนักงานและแบบสอบถามประเมินระบบ | [กรอกข้อมูลจริง: จำนวน] | [กรอกข้อมูลจริง: บาท] |
| | รวมงบประมาณทั้งสิ้น | | [กรอกข้อมูลจริง: ยอดรวม] |
````

*(Check every row's column sum in the 20-col Gantt table: `1 (ลำดับ) + 1 (กิจกรรม) + empty cells + arrow colspan` MUST equal `20` exactly, or `lint_spvc_input.py` will report a column mismatch error!)*

---

### 2.5 `3.5 การเก็บรวบรวมข้อมูล`
Present a clear numbered procedure covering both technical benchmark collection and field user-satisfaction collection:

```markdown
## 3.5 การเก็บรวบรวมข้อมูล

1. **การเก็บรวบรวมข้อมูลผลการทดสอบระบบ:** ดำเนินการรันชุดทดสอบอัตโนมัติครบทุกชุดทดสอบบนสภาพแวดล้อมเป้าหมาย พร้อมบันทึกจำนวนกรณีที่ผ่าน/ไม่ผ่านและจับเวลาการทำงานซ้ำ 3 รอบเพื่อหาค่าเฉลี่ย
2. **การเก็บรวบรวมข้อมูลความพึงพอใจของผู้ใช้งาน:** ติดตั้งโปรแกรมบนเครื่องคอมพิวเตอร์ทดสอบ สาธิตการใช้งานฟังก์ชันหลัก ให้กลุ่มตัวอย่างจำนวน [กรอกข้อมูลจริง: N] คน ทดลองใช้งานจริงตามสถานการณ์จำลอง จากนั้นแจกแบบประเมินความพึงพอใจ ตรวจสอบความครบถ้วนของแบบสอบถามทุกฉบับ และนำคะแนนไปวิเคราะห์ทางสถิติ
```

---

### 2.6 `3.6 การวิเคราะห์ข้อมูลและสถิติที่ใช้` (4 Native OMML Equations + Exact Likert Attribution)

#### A. All 4 Mandatory Native OMML Equations
Every statistical formula MUST be rendered as a **native Word OMML equation (`<m:oMath>`)** using `<!-- equation: id=... number=(3.x) -->` + `$$ ... $$` — NEVER write plain-text fractions like `x = sum(X)/N` (caught by Gate A `omml_equation_count`!).
- **Allowed LaTeX Commands (`SUPPORTED_LATEX_CMDS`):** `\frac`, `\sqrt`, `\bar`, `\overline`, `\hat`, `\sum`, `\prod`, `\times`, `\cdot`, `\div`, `\pm`, `\leq`/`\le`, `\geq`/`\ge`, `\neq`/`\ne`, `\approx`, `\infty`, `\alpha`, `\beta`, `\sigma`, `\mu`, `\pi`, `\Delta`, `\Sigma`, `\left`, `\right`, `\text`, `\mathrm`, `\mathbf`, `\quad`, `\qquad`, `\tag`. *(Avoid unsupported commands like `\dfrac`, `\displaystyle`, or `\overline{xy}` with >1 char inside `\bar{}`.)*
- Always follow each equation with a clear variable legend (`เมื่อ ... แทน ...`).

```markdown
## 3.6 การวิเคราะห์ข้อมูลและสถิติที่ใช้

การวิเคราะห์ข้อมูลใช้สถิติเชิงพรรณนาประกอบด้วยค่าร้อยละ ดัชนีความสอดคล้อง (IOC) ค่าเฉลี่ยเลขคณิต และส่วนเบี่ยงเบนมาตรฐาน ตามแนวทางของบุญชม ศรีสะอาด (2560 : 120-124) ดังนี้

1. **ค่าร้อยละ (Percentage):** คำนวณจาก {{ref:eq_pct}}

<!-- equation: id=eq_pct number=(3.1) -->
$$P = \frac{f}{N} \times 100$$

เมื่อ P แทน ค่าร้อยละ, f แทน ความถี่หรือจำนวนที่ผ่านเกณฑ์ และ N แทน จำนวนรายการทั้งหมด

2. **ดัชนีความสอดคล้อง (Index of Item-Objective Congruence: IOC):** คำนวณจาก {{ref:eq_ioc}}

<!-- equation: id=eq_ioc number=(3.2) -->
$$IOC = \frac{\sum R}{N}$$

เมื่อ IOC แทน ดัชนีความสอดคล้อง, ∑R แทน ผลรวมคะแนนความคิดเห็นของผู้เชี่ยวชาญ และ N แทน จำนวนผู้เชี่ยวชาญทั้งหมด

3. **ค่าเฉลี่ยเลขคณิต (Arithmetic Mean):** คำนวณจาก {{ref:eq_mean}}

<!-- equation: id=eq_mean number=(3.3) -->
$$\bar{x} = \frac{\sum X}{N}$$

เมื่อ x̄ แทน ค่าเฉลี่ย, ∑X แทน ผลรวมของคะแนนทั้งหมด และ N แทน จำนวนกลุ่มตัวอย่าง

4. **ส่วนเบี่ยงเบนมาตรฐาน (Standard Deviation: S.D.):** คำนวณจาก {{ref:eq_sd}}

<!-- equation: id=eq_sd number=(3.4) -->
$$S.D. = \sqrt{\frac{N \sum X^2 - (\sum X)^2}{N(N - 1)}}$$

เมื่อ S.D. แทน ส่วนเบี่ยงเบนมาตรฐาน, ∑X^2^ แทน ผลรวมของคะแนนแต่ละตัวยกกำลังสอง, (∑X)^2^ แทน ผลรวมของคะแนนทั้งหมดยกกำลังสอง และ N แทน จำนวนกลุ่มตัวอย่าง
```
*(Note: In body prose outside `$$ ... $$`, write plain Unicode symbols `P`, `IOC`, `x̄`, `S.D.`, `N`, `∑R` — do NOT wrap inline variables in `$...$`, because `parse_markdown_chapter` only renders display `$$ ... $$` blocks as OMML!)*

#### B. Exact 5-Level Likert Scale Attribution (NEVER Mix Authors!)
Lock ONE scale in `project_context.md` (`likert_scale_author`) and use it identically across Ch. 1.3, Ch. 3.6, Ch. 4.3, Ch. 5, and `bibliography`:

**Option A — บุญชม ศรีสะอาด (2560 : 121) *(SPVC Default)*:**
```markdown
การแปลความหมายค่าเฉลี่ยระดับความพึงพอใจยึดเกณฑ์มาตราส่วนประมาณค่า 5 ระดับของบุญชม ศรีสะอาด (2560 : 121) ดังแสดงใน {{ref:tbl_likert}}

<!-- table: id=tbl_likert title="เกณฑ์การแปลความหมายค่าเฉลี่ยระดับความพึงพอใจของผู้ใช้งานระบบ" col_widths="25%,28%,47%" font_size=14 compact=true source="บุญชม ศรีสะอาด (2560 : 121)" -->
| ช่วงคะแนนเฉลี่ย | ระดับความพึงพอใจ | ความหมายเชิงคุณภาพ |
| :---: | :---: | :--- |
| 4.51 – 5.00 | มากที่สุด | ระบบมีความสมบูรณ์และตอบสนองการใช้งานได้อย่างดีเยี่ยม |
| 3.51 – 4.50 | มาก | ระบบมีคุณภาพดีและเหมาะสมต่อการใช้งานจริง |
| 2.51 – 3.50 | ปานกลาง | ระบบใช้งานได้ตามมาตรฐานพื้นฐานแต่ควรปรับปรุงบางจุด |
| 1.51 – 2.50 | น้อย | ระบบยังมีข้อจำกัดในการใช้งาน ควรปรับปรุงแก้ไข |
| 1.00 – 1.50 | น้อยที่สุด | ระบบยังไม่เหมาะสมต่อการใช้งาน ต้องปรับปรุงอย่างเร่งด่วน |
```

**Option B — เบสท์ และคาห์น (Best & Kahn. 2006 : 330):**
```markdown
การแปลความหมายค่าเฉลี่ยระดับความพึงพอใจยึดเกณฑ์ของเบสท์ และคาห์น (Best & Kahn. 2006 : 330) ดังแสดงใน {{ref:tbl_likert}}

<!-- table: id=tbl_likert title="เกณฑ์การแปลความหมายค่าเฉลี่ยระดับความพึงพอใจของผู้ใช้งานระบบ" col_widths="25%,28%,47%" font_size=14 compact=true source="Best & Kahn (2006 : 330)" -->
| ช่วงคะแนนเฉลี่ย | ระดับความพึงพอใจ | ความหมายเชิงคุณภาพ |
| :---: | :---: | :--- |
| 4.21 – 5.00 | มากที่สุด | ระบบมีความสมบูรณ์และตอบสนองการใช้งานได้อย่างดีเยี่ยม |
| 3.41 – 4.20 | มาก | ระบบมีคุณภาพดีและเหมาะสมต่อการใช้งานจริง |
| 2.61 – 3.40 | ปานกลาง | ระบบใช้งานได้ตามมาตรฐานพื้นฐานแต่ควรปรับปรุงบางจุด |
| 1.81 – 2.60 | น้อย | ระบบยังมีข้อจำกัดในการใช้งาน ควรปรับปรุงแก้ไข |
| 1.00 – 1.80 | น้อยที่สุด | ระบบยังไม่เหมาะสมต่อการใช้งาน ต้องปรับปรุงอย่างเร่งด่วน |
```

---

## 3. Single-Chapter Validation Loop for Ch. 3

Before moving to Ch. 4, lint and preview-build Ch. 3 in isolation:
```powershell
python SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py --input <project_dir> --chapter 3 --compact
python SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py --input <project_dir> --chapter 3 --output <ch3_preview.docx>
python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <project_dir>/figures
```

---

## 4. Mandatory Do / Don't Pitfalls

| ✅ DO | ❌ DON'T |
| :--- | :--- |
| Fit ALL Ch. 3.4 diagrams (including ER) and the 20-col Gantt table inside **Portrait A4 (`<= 5.77 in`)**. | Claim ER diagrams must be Landscape or use `orientation: "landscape"` when `allow_landscape: false`. |
| Use ```` ```spvc-yaml ```` + `{arrow: both, colspan: N}` for crisp black OVEC schedule arrows on white cells. | Shade Gantt cells blue (`#8EA9DB`) or emit Unicode arrows (`➔`, `➜`, `➤`) that leak `SegoeUISymbol`. |
| Render ALL 4 statistical formulas ($P, IOC, \bar{x}, S.D.$) with `$$ ... $$` OMML blocks (`SUPPORTED_LATEX_CMDS` only). | Write plain-text formulas (`SD = sqrt(...)`) or wrap inline prose variables in raw `$P$` dollar signs! |
| Match Likert intervals 100% to `likert_scale_author` in `project_context.md` (บุญชม `4.51–5.00` vs. Best & Kahn `4.21–5.00`). | Cite บุญชม ศรีสะอาด with Best & Kahn's `4.21–5.00` intervals (or vice versa). |
| Audit every figure via `inspect_source_data.py <figures_dir>` (Zero-Vision). | Call `read_file` on `.png`/`.jpg` diagrams or `.pdf` files, or fabricate IOC scores/expert names. |

---

## 5. Pre-Flight Self-Check Checklist (`ch3_methodology.md`)

- [ ] Structure matches level: `3.1`–`3.6` for SPVC ปวส. (`SPVC_Doucment.txt`) or `3.1`–`3.3` for OVEC ปวช.
- [ ] `sample_group` and `sample_size_n` in `3.1` and `3.5` match `project_context.md`, Abstract, Ch. 1.4.3, and Ch. 4.3 identically.
- [ ] `3.2`–`3.3` document the 16–20 item questionnaire (4 domains × 4–5 items) and IOC validation ($\ge 3$ experts, `IOC >= 0.50`) honestly.
- [ ] `3.4` diagrams are Portrait A4 (`width_in <= 5.77`), pass `inspect_source_data.py`, and ER SQL `FOREIGN KEY` vs. logical refs match the live database schema.
- [ ] `3.4.6` 18-week Gantt table uses ```` ```spvc-yaml ```` with 20 columns summing to `5.77 in`, `{arrow: both, colspan: N}` black arrows, zero blue `#8EA9DB`, and exact 20-column row totals.
- [ ] `3.6` renders all 4 equations (`(3.1)`–`(3.4)`) as native OMML (`$$ ... $$`), uses plain Unicode in variable legends (NO raw `$...$` in prose!), and matches `likert_scale_author` in `project_context.md`.
- [ ] `lint_spvc_input.py --input <dir> --chapter 3 --compact` passes with `error_count: 0`.
