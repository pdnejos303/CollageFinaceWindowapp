# SPVC / OVEC Chapter 1 Reference — บทที่ 1 บทนำ (`ch1_intro.md`)

> **Scope & Progressive Disclosure Rule:** Read `project_context.md` first (for locked `project_title_th`, `level`, `objectives`, `sample_group`, `sample_size_n`, `likert_scale_author`, and `switches`). Read **this file** ONLY when authoring or auditing `chapters/ch01.md`. Do **NOT** read other chapter reference files (`ch2`–`ch6`, `front_matter.md`, `back_matter.md`) unless actively editing them.
>
> **Strict Zero-Vision Policy:** **NEVER** call `read_file` or Vision tools on `.pdf`, `.png`, `.jpg`, `.jpeg`, or `.webp` files — including the raw OVEC PDF (`4. คู่มือฯ.pdf`). Read `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` for OVEC guidelines and inspect any figures via `inspect_source_data.py`.

---

## 1. Chapter 1 Structure: SPVC ปวส. vs. OVEC ปวช.

| Section | SPVC ปวส. (`SPVC_Doucment.txt`, Full Research) | OVEC ปวช. (`คู่มือฯ` p. 78, Condensed) | Cross-Chapter Sync Anchor |
| :---: | :--- | :--- | :--- |
| **Opening** | `# บทที่ 1 บทนำ` | `# บทที่ 1 บทนำ` | Top `2.0 in`, 2 blank lines below |
| **1.1** | `## 1.1 ความเป็นมาและความสำคัญของปัญหา` | `## 1.1 ความเป็นมาและความสำคัญของปัญหา` | Real verified bottlenecks + OVEC citations |
| **1.2** | `## 1.2 วัตถุประสงค์ของการวิจัย` | `## 1.2 วัตถุประสงค์ของโครงงาน` | **1:1 match** with `project_context.md`, Abstract, Ch. 4.4, Ch. 5.1 |
| **1.3** | `## 1.3 สมมติฐานการวิจัย` *(omit entirely if unused!)* | *(Omitted in ปวช. baseline)* | Threshold must match locked Likert scale in Ch. 3.6 |
| **1.4** | `## 1.4 ขอบเขตของการวิจัย` (`1.4.1`–`1.4.4`) | `## 1.3 ขอบเขตของโครงงาน` | Modules/stack/sample `N`/18-wk timeline match Ch. 2.2, 3.1, 3.4, 4.1 |
| **1.5** | `## 1.5 นิยามศัพท์เฉพาะ` | `## 1.5 นิยามศัพท์เฉพาะ` *(note: after 1.4 ผลที่คาดฯ!)* | Domain & system terms used consistently across Ch. 1–5 |
| **1.6** | `## 1.6 ประโยชน์ที่คาดว่าจะได้รับ` | `## 1.4 ผลที่คาดว่าจะได้รับ` | Aligns with OVEC p. 59 learner/college/workplace benefits |
| *(1.7)* | **Not used in SPVC default** — `กรอบแนวคิดในการวิจัย` belongs in **Ch. 2 (`2.4`)** | *(Not used)* | Only add `1.7` if advisor explicitly overrides `SPVC_Doucment.txt` (NEVER duplicate in both Ch. 1 and Ch. 2!) |

---

## 2. Exact Input Syntax for `chapters/ch01.md`

`lint_spvc_input.py` (`parse_markdown_chapter`) parses Markdown directly into SPVC `.docx` blocks:

- **Chapter Heading:** `# บทที่ 1 บทนำ`
- **Level-1 Section (`Heading 2`, flush-left bold `16 pt`):** `## 1.1 ความเป็นมาและความสำคัญของปัญหา`
- **Level-2 Subheading (`Heading 3`, indented `0.50 in` SPVC / `0.75 in` OVEC, bold `16 pt`):** `### 1.4.1 ขอบเขตด้านเนื้อหาและระบบ`
- **Bold Lead-In Excluded from TOC:** Place `<!-- in_toc=false -->` immediately above `### ข้อความนำ` so it renders bold without polluting `สารบัญ`.
- **Level-3 Subheading (indented `0.75 in` SPVC / `1.00 in` OVEC):** `#### หัวข้อย่อยระดับ 3`
- **Paragraphs:** Blank-line separated; auto-indented `0.50 in` first-line (`thaiDistribute`). Add `<!-- align=left -->` above a paragraph or list containing long file paths/URLs.
- **Lists:** `1. ...` (`numbered`), `- ...` (`bullet`), `ก. ...` (`thai_alpha`).
- **Inline Formatting:** `**bold**`, `*italic*`, `^sup^`, `~sub~`, `{{ref:block_id}}`. *(Do NOT wrap code identifiers in raw Markdown backticks `` `...` `` inside body prose — the inline renderer does not strip backticks and they will appear literally in Word!)*
- **Academic Thai Phrasing:** Always use `ผู้จัดทำ` (solo) or `คณะผู้จัดทำ` (group) or `ผู้วิจัย` (ปวส.). **NEVER** use `เรา`, `พวกเรา`, `ผม`, `ดิฉัน`, or `หนู`. Write foreign terms in Thai first with English in parentheses on first mention (OVEC p. 79 rule 6), e.g., `ฐานข้อมูลเชิงสัมพันธ์ (Relational Database)`.

---

## 3. Subsection-by-Subsection Rules & Copy-Ready Thai Examples

### 3.1 `1.1 ความเป็นมาและความสำคัญของปัญหา` (3-Paragraph Funnel)
1. **Paragraph 1 — Macro / Institutional Context:** Why this domain matters in vocational education or industry, supported by at least 1 real OVEC/agency citation in Author-Year format `(ผู้แต่ง. พ.ศ. : หน้า)`.
2. **Paragraph 2 — Verified Local Problem / Bottleneck:** Enumerate 3–4 concrete operational pain points observed in the target workflow (use verified numbers from codebase/organization or honest `[กรอกข้อมูลจริง: ...]` — never invent fake statistics).
3. **Paragraph 3 — Rationale & Proposed Solution:** Connect the problems directly to what `ผู้จัดทำ` / `คณะผู้จัดทำ` will design and build, naming the system, core architecture/approach, and expected operational impact.

```markdown
## 1.1 ความเป็นมาและความสำคัญของปัญหา

การบริหารจัดการงานการเงินและบัญชีในสถานศึกษาอาชีวศึกษาเป็นภารกิจสำคัญที่ต้องอาศัยความถูกต้อง รวดเร็ว และโปร่งใสในการให้บริการนักเรียน นักศึกษา และผู้ปกครอง โดยเฉพาะในช่วงเปิดภาคเรียนที่มีผู้มาชำระค่าบำรุงการศึกษาจำนวนมาก หลักสูตรประกาศนียบัตรวิชาชีพชั้นสูง พุทธศักราช 2563 จึงกำหนดให้ผู้เรียนบูรณาการความรู้และทักษะวิชาชีพมาสร้างหรือพัฒนางานอาชีพอย่างเป็นระบบผ่านรายวิชาโครงงานพัฒนาสมรรถนะวิชาชีพ (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 : 57-58)

จากการศึกษาสภาพการปฏิบัติงานรับชำระค่าธรรมเนียมการศึกษาในรูปแบบเดิม พบข้อจำกัดสำคัญหลายประการ ได้แก่ (1) การออกใบเสร็จรับเงินแบบกรอกข้อมูลด้วยมือทีละรายบุคคลในช่วงเปิดภาคเรียนใช้เวลานานและเสี่ยงต่อความคลาดเคลื่อนในการคำนวณยอดรวมหรือคำอ่านจำนวนเงินภาษาไทย (2) การสืบค้นประวัติใบเสร็จย้อนหลังและการกระทบยอดปิดบัญชีประจำวันทำได้ล่าช้า (3) เมื่อเกิดความผิดพลาดและจำเป็นต้องยกเลิกใบเสร็จรับเงิน การปรับปรุงยอดค้างชำระและตรวจสอบประวัติการแก้ไขย้อนหลังทำได้ยาก และ (4) การเปลี่ยนภาคเรียนใหม่และเลื่อนชั้นปีอาจทำให้ข้อมูลการชำระเงินต่างภาคเรียนปะปนกันหากไม่มีระบบฐานข้อมูลแยกตามภาคเรียน

ด้วยเหตุผลดังกล่าว คณะผู้จัดทำจึงมีแนวคิดในการออกแบบและพัฒนาระบบออกใบเสร็จรับเงินค่าเทอมแบบเดสก์ท็อปสำหรับงานการเงินและบัญชี วิทยาลัยอาชีวศึกษาสุพรรณบุรี ในลักษณะโปรแกรมประยุกต์ที่ทำงานแบบออฟไลน์เป็นหลัก (Offline-First Desktop Application) บนระบบปฏิบัติการวินโดวส์ เพื่อลดความซ้ำซ้อนในการปฏิบัติงาน เพิ่มความถูกต้องในการคำนวณและออกเอกสารทางการ และเสริมความโปร่งใสในการตรวจสอบทางบัญชี
```

---

### 3.2 `1.2 วัตถุประสงค์ของการวิจัย` (or `วัตถุประสงค์ของโครงงาน` for ปวช.)
- Use **2–4 specific, measurable numbered objectives** starting with action verbs (`เพื่อออกแบบและพัฒนา...`, `เพื่อทดสอบประสิทธิภาพและความถูกต้อง...`, `เพื่อประเมินความพึงพอใจ...`).
- **Mandatory TOC Hygiene:** Always put `<!-- in_toc=false -->` before the lead-in `### โครงงานวิจัยฉบับนี้มีวัตถุประสงค์เพื่อ` so it does NOT appear as a chapter subheading in `สารบัญ`.
- **1:1 Cross-Chapter Traceability:** Lock these exact objectives in `project_context.md`; every single objective MUST be answered in Ch. 4.4 and summarized in Ch. 5.1 in the exact same order.

```markdown
## 1.2 วัตถุประสงค์ของการวิจัย

<!-- in_toc=false -->
### โครงงานวิจัยฉบับนี้มีวัตถุประสงค์เพื่อ

1. เพื่อออกแบบและพัฒนาระบบออกใบเสร็จรับเงินค่าเทอมแบบเดสก์ท็อปสำหรับงานการเงินและบัญชี วิทยาลัยอาชีวศึกษาสุพรรณบุรี ที่รองรับการออกใบเสร็จรับเงินรายบุคคล การออกใบเสร็จยกห้องเรียน การจัดทำบัตรลงทะเบียนรายวิชา (อศท.28) การจัดการฐานข้อมูลนักศึกษารายภาคเรียน และการส่งออกเอกสารทางการครบวงจร
2. เพื่อทดสอบประสิทธิภาพ ความถูกต้องเชิงฟังก์ชัน และความมั่นคงปลอดภัยของระบบที่พัฒนาขึ้นด้วยชุดทดสอบอัตโนมัติ (Automated Test Suite)
3. เพื่อประเมินความพึงพอใจของเจ้าหน้าที่งานการเงินและผู้ใช้งานที่เกี่ยวข้องต่อระบบออกใบเสร็จรับเงินค่าเทอมที่พัฒนาขึ้น
```

*(For ปวช. `--level pwch`: use `## 1.2 วัตถุประสงค์ของโครงงาน` and `### โครงงานฉบับนี้มีวัตถุประสงค์เพื่อ` with 2–3 concise objectives.)*

---

### 3.3 `1.3 สมมติฐานการวิจัย`
- **HARD RULE — ZERO `(ถ้ามี)` IN HEADINGS:** Never write `## 1.3 สมมติฐานการวิจัย (ถ้ามี)` (rejected by `lint_spvc_input.py` and `validate_spvc_docx.py`).
- If the project uses hypotheses (standard SPVC ปวส.), state **testable quantitative thresholds** aligned with Ch. 3.6's locked Likert scale (e.g., `3.51` for บุญชม ศรีสะอาด 2560, OR `3.41` for Best & Kahn 2006 — NEVER mix!).
- If the project is non-experimental or ปวช. without hypotheses, **omit `1.3` completely** and renumber `ขอบเขต`, `นิยามศัพท์เฉพาะ`, `ประโยชน์` sequentially (`1.3`, `1.4`, `1.5`).

```markdown
## 1.3 สมมติฐานการวิจัย

1. ระบบออกใบเสร็จรับเงินค่าเทอมแบบเดสก์ท็อปที่พัฒนาขึ้นสามารถทำงานได้ครบถ้วนตามข้อกำหนดเชิงฟังก์ชันและผ่านชุดทดสอบอัตโนมัติไม่น้อยกว่าร้อยละ 95
2. ผู้ใช้งานมีความพึงพอใจต่อระบบออกใบเสร็จรับเงินค่าเทอมที่พัฒนาขึ้นอยู่ในระดับมากขึ้นไป (มีค่าเฉลี่ยตั้งแต่ 3.51 ขึ้นไป จากมาตราส่วนประมาณค่า 5 ระดับตามเกณฑ์ของบุญชม ศรีสะอาด)
```

---

### 3.4 `1.4 ขอบเขตของการวิจัย` (`1.4.1`–`1.4.4`)
Break scope into clear Level-2 subheadings (`### 1.4.1`–`1.4.4`, indented `0.50 in` in SPVC mode):
1. **`1.4.1 ขอบเขตด้านเนื้อหาและฟังก์ชันการทำงานของระบบ`:** Enumerate verified modules, user roles (RBAC), inputs, and outputs — verified 100% against the live codebase!
2. **`1.4.2 ขอบเขตด้านเทคโนโลยีและสภาพแวดล้อมการใช้งาน`:** Exact verified language, framework, database, OS, and packaging tools (matching Ch. 2.2).
3. **`1.4.3 ขอบเขตด้านประชากรและกลุ่มตัวอย่าง`:** Population, sample size `N`, and sampling method — **MUST match `project_context.md`, Abstract, Ch. 3.1, and Ch. 4.3 identically** (never hardcode `N = 30` here while writing `[กรอกข้อมูลจริง: N]` elsewhere!).
4. **`1.4.4 ขอบเขตด้านสถานที่และระยะเวลาดำเนินการ`:** Institution/department and exact 18-week semester dates (matching Ch. 3.4 Gantt schedule).

```markdown
## 1.4 ขอบเขตของการวิจัย

### 1.4.1 ขอบเขตด้านเนื้อหาและฟังก์ชันการทำงานของระบบ

ระบบที่พัฒนาขึ้นครอบคลุมโมดูลการทำงานหลักจำนวน 8 โมดูล พร้อมระบบควบคุมสิทธิ์ผู้ใช้งานตามบทบาท (Role-Based Access Control: RBAC) จำนวน 3 บทบาท ได้แก่ ผู้ดูแลระบบ (ADMIN) เจ้าหน้าที่การเงิน (FINANCE) และผู้ตรวจสอบภายใน (AUDITOR) ดังนี้

1. **ระบบยืนยันตัวตนและกำหนดสิทธิ์ (Authentication & RBAC):** เข้ารหัสรหัสผ่านด้วยอัลกอริทึม PBKDF2-HMAC-SHA-256 จำนวน 120,000 รอบ พร้อมกำหนดสิทธิ์การเข้าถึงเมนูและข้อมูลตามบทบาท
2. **แดชบอร์ดภาพรวมการเงิน (Executive Financial Dashboard):** แสดงตัวชี้วัดสำคัญ (KPI) รายภาคเรียน ระดับชั้น และแผนกวิชา พร้อมส่งออกรายงานสรุปเป็นไฟล์เอกซ์เซล (.xlsx)
3. **ระบบออกใบเสร็จรับเงินรายบุคคลและยกห้องเรียน (POS & Batch Classroom):** รองรับการคำนวณค่าธรรมเนียมอัตโนมัติ การนำเข้ารายชื่อจากไฟล์ Excel/CSV และการส่งออกเอกสารทางการรูปแบบ PDF, DOCX และ PNG
4. **ระบบจัดทำบัตรลงทะเบียนรายวิชา (อศท.28) และทะเบียนนักศึกษา:** จัดเก็บรายวิชาสูงสุด 15 รายวิชาต่อภาคเรียน แยกประวัติการชำระเงินรายภาคเรียน และเลื่อนชั้นปีอัตโนมัติ
5. **ทะเบียนประวัติใบเสร็จ การยกเลิกแบบรักษาหลักฐาน (Soft-Void) และคลังภาพ:** บันทึกประวัติธุรกรรมด้วยลูกโซ่แฮช SHA-256 คืนยอดค้างชำระอัตโนมัติเมื่อยกเลิก และสำรอง/กู้คืนฐานข้อมูลได้ในโปรแกรม

### 1.4.2 ขอบเขตด้านเทคโนโลยีและสภาพแวดล้อมการใช้งาน

ระบบพัฒนาด้วยภาษาไพธอน (Python 3.12) ส่วนติดต่อผู้ใช้ CustomTkinter 6.0.0 และฐานข้อมูลเอสคิวแอลไลต์ (SQLite 3) โหมดการบันทึกแบบเขียนล่วงหน้า (WAL) ทำงานบนระบบปฏิบัติการไมโครซอฟท์วินโดวส์ 10 หรือใหม่กว่า (สถาปัตยกรรม 64 บิต) และจัดทำชุดติดตั้งมาตรฐานวินโดวส์ด้วย PyInstaller และ Inno Setup

### 1.4.3 ขอบเขตด้านประชากรและกลุ่มตัวอย่าง

ประชากรในการวิจัย ได้แก่ บุคลากร เจ้าหน้าที่งานการเงิน และผู้ที่เกี่ยวข้องในวิทยาลัยอาชีวศึกษาสุพรรณบุรี กลุ่มตัวอย่างที่ใช้ในการทดลองใช้งานและประเมินความพึงพอใจจำนวน [กรอกข้อมูลจริง: N] คน คัดเลือกด้วยวิธีการเลือกแบบเจาะจง (Purposive Sampling)

### 1.4.4 ขอบเขตด้านสถานที่และระยะเวลาดำเนินการ

ดำเนินการวิจัยและพัฒนา ณ งานการเงินและบัญชี วิทยาลัยอาชีวศึกษาสุพรรณบุรี ระหว่างเดือนตุลาคม 2569 ถึงเดือนกุมภาพันธ์ 2570 รวมระยะเวลา 18 สัปดาห์ (ภาคเรียนที่ 2 ปีการศึกษา 2569)
```

---

### 3.5 `1.5 นิยามศัพท์เฉพาะ`
- Define **5–10 operational terms** specifically as used in THIS project (domain workflows, custom modules, technical mechanisms, evaluation metrics).
- Use formal Thai syntax: `**คำศัพท์ภาษาไทย (English Term)** หมายถึง ...` (numbered list `1.`–`N.` or bullet list `- `).

```markdown
## 1.5 นิยามศัพท์เฉพาะ

1. **ระบบออกใบเสร็จรับเงินค่าเทอม (Tuition Receipt Desktop System)** หมายถึง โปรแกรมคอมพิวเตอร์แบบเดสก์ท็อปที่พัฒนาขึ้นด้วยภาษาไพธอน เพื่อใช้รับชำระค่าบำรุงการศึกษา ออกใบเสร็จรับเงินฉบับทางการ จัดเก็บข้อมูลนักศึกษารายภาคเรียน และจัดทำรายงานปิดยอดประจำวันของวิทยาลัยอาชีวศึกษาสุพรรณบุรี
2. **การออกใบเสร็จยกห้องเรียน (Batch Classroom Receipts)** หมายถึง กระบวนการออกใบเสร็จรับเงินให้แก่นักศึกษาหลายคนในกลุ่มเรียนเดียวกันพร้อมกันภายใต้ธุรกรรมฐานข้อมูลเดียวแบบอะตอมมิก (Atomic Transaction) โดยรันเลขที่ใบเสร็จต่อเนื่องอัตโนมัติ
3. **การยกเลิกใบเสร็จแบบรักษาหลักฐาน (Soft-Void)** หมายถึง การเปลี่ยนสถานะใบเสร็จจากปกติเป็นยกเลิกแล้วพร้อมบันทึกสาเหตุ วันเวลา และผู้ดำเนินการ โดยไม่ลบระเบียนออกจากฐานข้อมูล และคืนยอดค้างชำระให้นักศึกษาอัตโนมัติ
4. **ลูกโซ่ประวัติการตรวจสอบ (SHA-256 Hash Chain Audit Log)** หมายถึง กลไกบันทึกประวัติธุรกรรมทุกขั้นตอนโดยคำนวณค่าแฮช SHA-256 ผูกเชื่อมกับรายการก่อนหน้าอย่างต่อเนื่อง เพื่อตรวจจับการแก้ไขดัดแปลงข้อมูลย้อนหลัง
5. **ความพึงพอใจของผู้ใช้งาน (User Satisfaction)** หมายถึง ระดับความรู้สึกและความคิดเห็นของเจ้าหน้าที่และผู้ทดลองใช้งานที่มีต่อระบบที่พัฒนาขึ้น วัดจากแบบสอบถามมาตราส่วนประมาณค่า 5 ระดับ ครอบคลุม 4 ด้าน
```

---

### 3.6 `1.6 ประโยชน์ที่คาดว่าจะได้รับ`
- Write **3–5 concrete, realistic numbered outcomes** spanning operational efficiency, institutional governance/decision-making, and vocational/academic value (per OVEC p. 59: ด้านผู้เรียน / ด้านสถานศึกษา / ด้านสถานประกอบการหรือหน่วยงาน).

```markdown
## 1.6 ประโยชน์ที่คาดว่าจะได้รับ

1. งานการเงินและบัญชีของสถานศึกษามีระบบออกใบเสร็จรับเงินค่าเทอมที่รวดเร็ว ถูกต้อง และลดข้อผิดพลาดจากการคำนวณยอดเงินและการเขียนคำอ่านจำนวนเงินภาษาไทย
2. ลดภาระงานเอกสารซ้ำซ้อนในช่วงเปิดภาคเรียนด้วยความสามารถในการนำเข้ารายชื่อจากไฟล์ Excel/CSV การออกใบเสร็จยกห้องเรียน และการสรุปยอดปิดบัญชีประจำวันอัตโนมัติ
3. เพิ่มความโปร่งใสและความน่าเชื่อถือในการตรวจสอบทางบัญชีผ่านระบบสิทธิ์ตามบทบาท (RBAC) การปกปิดข้อมูลส่วนบุคคล (PDPA) การยกเลิกใบเสร็จแบบรักษาหลักฐาน และลูกโซ่แฮช SHA-256
4. ผู้เรียนได้บูรณาการความรู้ด้านวิศวกรรมซอฟต์แวร์และฐานข้อมูลสู่การแก้ปัญหาในสถานศึกษาจริง และเป็นต้นแบบสำหรับการพัฒนาต่อยอดในอนาคต
```

---

## 4. Complete Copy-Ready `chapters/ch01.md` Skeleton

```markdown
# บทที่ 1 บทนำ

## 1.1 ความเป็นมาและความสำคัญของปัญหา

[ย่อหน้าที่ 1: บริบทระดับมหภาคและความสำคัญของงาน พร้อมอ้างอิง สอศ. แบบนาม-ปี] (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 : 57)

[ย่อหน้าที่ 2: สภาพปัญหาจริงในหน่วยงาน/หน้างาน ระบุ 3–4 ประเด็นพร้อมข้อมูลที่ตรวจสอบได้จริง]

[ย่อหน้าที่ 3: แนวทางแก้ไขและเหตุผลในการพัฒนาโครงงานโดยใช้สรรพนาม "ผู้จัดทำ" หรือ "คณะผู้จัดทำ"]

## 1.2 วัตถุประสงค์ของการวิจัย

<!-- in_toc=false -->
### โครงงานวิจัยฉบับนี้มีวัตถุประสงค์เพื่อ

1. [วัตถุประสงค์ข้อที่ 1 — ตรงกับ project_context.md, บทคัดย่อ, บทที่ 4.4 และ 5.1]
2. [วัตถุประสงค์ข้อที่ 2 — การทดสอบประสิทธิภาพ/ความถูกต้อง]
3. [วัตถุประสงค์ข้อที่ 3 — การประเมินความพึงพอใจของผู้ใช้งาน]

## 1.3 สมมติฐานการวิจัย

1. [สมมติฐานเชิงปริมาณด้านประสิทธิภาพระบบ เช่น ผ่านชุดทดสอบไม่น้อยกว่าร้อยละ 95]
2. [สมมติฐานด้านความพึงพอใจ เช่น ค่าเฉลี่ยตั้งแต่ 3.51 ขึ้นไปตามเกณฑ์บุญชม ศรีสะอาด]

## 1.4 ขอบเขตของการวิจัย

### 1.4.1 ขอบเขตด้านเนื้อหาและฟังก์ชันการทำงานของระบบ
- [โมดูลและสิทธิ์ RBAC ที่ตรวจสอบจริงจากซอร์สโค้ด]

### 1.4.2 ขอบเขตด้านเทคโนโลยีและสภาพแวดล้อมการใช้งาน
- [ภาษา เฟรมเวิร์ก ฐานข้อมูล และระบบปฏิบัติการที่ใช้งานจริง]

### 1.4.3 ขอบเขตด้านประชากรและกลุ่มตัวอย่าง
- [ประชากรและกลุ่มตัวอย่างจำนวน N คน — ตรงกับ project_context.md และบทที่ 3.1]

### 1.4.4 ขอบเขตด้านสถานที่และระยะเวลาดำเนินการ
- [สถานที่และระยะเวลา 18 สัปดาห์ — ตรงกับแผนงานบทที่ 3.4]

## 1.5 นิยามศัพท์เฉพาะ

1. **[คำศัพท์เฉพาะ 1 (English Term)]** หมายถึง [นิยามเชิงปฏิบัติการในโครงงานนี้]
2. **[คำศัพท์เฉพาะ 2 (English Term)]** หมายถึง [นิยามเชิงปฏิบัติการในโครงงานนี้]

## 1.6 ประโยชน์ที่คาดว่าจะได้รับ

1. [ประโยชน์ด้านการปฏิบัติงานของหน่วยงาน/ผู้ใช้]
2. [ประโยชน์ด้านการบริหารจัดการ/ความโปร่งใสของสถานศึกษา]
3. [ประโยชน์ด้านวิชาการและการนำไปประยุกต์ต่อยอด]
```

---

## 5. Mandatory Do / Don't Pitfalls

| ✅ DO | ❌ DON'T |
| :--- | :--- |
| Put `<!-- in_toc=false -->` before `### โครงงานวิจัยฉบับนี้มีวัตถุประสงค์เพื่อ`. | Let bold lead-in sentences enter `สารบัญ` as fake subsections. |
| Omit `## 1.3 สมมติฐานการวิจัย` completely (and renumber `1.3`–`1.5`) when unused. | Leave `"(ถ้ามี)"` in `## 1.3 สมมติฐานการวิจัย (ถ้ามี)` (hard linter error!). |
| Keep `กรอบแนวคิดในการวิจัย` in Ch. 2 (`2.4`) per `SPVC_Doucment.txt`. | Duplicate `กรอบแนวคิดในการวิจัย` in both Ch. 1 (`1.7`) and Ch. 2 (`2.4`). |
| Match `1.2` objectives, `1.3` Likert cutoff, and `1.4.3` sample size `N` to `project_context.md`. | Contradict hardcoded `N = 30` in Ch. 1.4 with `[กรอกข้อมูลจริง: N]` in Ch. 3.1/4.3. |
| Use `ผู้จัดทำ`/`คณะผู้จัดทำ` and Thai-first foreign terms `ชื่อไทย (English)`. | Use `เรา`/`ผม`/`ดิฉัน`, raw backticks `` `code` ``, or forbidden symbols (`✓`, `☐`, emojis). |

---

## 6. Pre-Flight Self-Check Checklist (`ch1_intro.md`)

- [ ] Structure matches level: `1.1`–`1.6` for SPVC ปวส. (`SPVC_Doucment.txt`) or `1.1`–`1.5` for OVEC ปวช. (p. 78).
- [ ] `1.1` follows the 3-paragraph funnel with verified facts/citations (zero fabricated problem stats).
- [ ] `1.2` has `<!-- in_toc=false -->` on its lead-in and matches `project_context.md` objectives 1-to-1.
- [ ] `1.3` has ZERO `(ถ้ามี)` markers and its satisfaction cutoff matches the locked Likert author in `project_context.md`.
- [ ] `1.4` scope modules, tech versions, sample size `N`, and 18-week timeline are verified against codebase and `project_context.md`.
- [ ] Every in-text citation uses OVEC Author-Year `(ผู้แต่ง. พ.ศ. : หน้า)` and has a matching entry in `bibliography`.
- [ ] Single-chapter pre-flight lint (`lint_spvc_input.py --input <dir> --chapter 1 --compact`) passes with `error_count: 0`.
