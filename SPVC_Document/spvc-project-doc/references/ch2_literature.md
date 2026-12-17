# SPVC / OVEC Chapter 2 Reference — บทที่ 2 เอกสารและงานวิจัยที่เกี่ยวข้อง (`ch2_literature.md`)

> **Scope & Progressive Disclosure Rule:** Read `project_context.md` first (for locked tech stack, domain scope, citation list, and level ปวช./ปวส.). Read **this file** ONLY when authoring or auditing `chapters/ch02.md`. Do **NOT** read other chapter reference files (`ch1`, `ch3`–`ch6`, `front_matter.md`, `back_matter.md`) unless actively editing them.
>
> **Strict Zero-Vision Policy:** **NEVER** call `read_file` or Vision tools on `.pdf`, `.png`, `.jpg`, `.jpeg`, or `.webp` files — including conceptual framework diagrams or the raw OVEC PDF (`4. คู่มือฯ.pdf`). Read `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` for OVEC citation rules and audit any figure files via `python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <figures_dir>`.

---

## 1. Chapter 2 Structure: SPVC ปวส. vs. OVEC ปวช.

| Section | SPVC ปวส. (`SPVC_Doucment.txt`, Full Research) | OVEC ปวช. (`คู่มือฯ` p. 78, Condensed) | Expected Content |
| :---: | :--- | :--- | :--- |
| **Opening** | `# บทที่ 2 เอกสารและงานวิจัยที่เกี่ยวข้อง` + 1 intro paragraph | `# บทที่ 2 แนวคิดและเอกสารที่เกี่ยวข้อง` + 1 intro paragraph | Top `2.0 in`; paragraph right under `#` becomes `intro_paragraphs` |
| **2.1** | `## 2.1 แนวคิดและทฤษฎีที่เกี่ยวข้อง` (`### 2.1.1`+) | `## 2.1 แนวคิดและหลักการที่ใช้ในการจัดทำโครงงาน` | Domain workflow, SDLC/engineering, DB/security/UI, laws/standards (all cited!) |
| **2.2** | `## 2.2 เทคโนโลยีและเครื่องมือที่ใช้ในการวิจัย` | `## 2.2 วัสดุ อุปกรณ์ และเครื่องมือที่ใช้` | Verified stack table (exact versions from codebase) + rationale/code snippet |
| **2.3** | `## 2.3 งานวิจัยที่เกี่ยวข้อง` | *(Optional / brief in ปวช.)* | **3–5 real studies** (ThaiLIS/TCI/IEEE/ACM; NEVER fabricate) + comparison matrix |
| **2.4** | `## 2.4 กรอบแนวคิดในการวิจัย` | *(Optional in ปวช.)* | Input–Process–Output (IPO) table or Portrait conceptual diagram (`width_in <= 5.6`) |

---

## 2. Complete OVEC Author-Year In-Text Citation Manual (OVEC p. 81 Rule 3)

**HARD RULE — NEVER MIX APA WITH OVEC:** OVEC uses a **period (`.`) after the author**, **space-colon-space (` : `)** before the page number (generator auto-protects with NBSP `\u00A0: ` so `:` never orphans at line start), and **full Thai first + last name** (NOT surname-only for Thai authors!).

| Case | Parenthetical Format (ท้ายข้อความ) | Narrative Format (ในประโยค) |
| :--- | :--- | :--- |
| **1. Thai — 1 Author** | `(วชิรางกูล สร้อยเสนา. 2536 : 4)` | `สุทธิลักษณ์ อำพันวงศ์ (2521 : 25) ได้อธิบายถึง...` |
| **2. Thai — 2 Authors** | `(สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา. 2568 : 12)` | `สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา (2568 : 12) พบว่า...` |
| **3. Thai — 3 Authors** | `(วรยุทธ วงศ์ประเสริฐ, นัฎจรี เจริญสุข และชูศักดิ์ เอกเพชร. 2566 : 767-778)` | `วรยุทธ วงศ์ประเสริฐ, นัฎจรี เจริญสุข และชูศักดิ์ เอกเพชร (2566 : 767-778) ศึกษาเรื่อง...` |
| **4. Thai — >3 Authors** | `(สุมน อมรวิวัฒน์ และคนอื่น ๆ. 2524 : 45)` | `สุมน อมรวิวัฒน์ และคนอื่น ๆ (2524 : 45) กล่าวว่า...` |
| **5. Foreign — 1 Author** *(OVEC p. 81 rule 3.3)* | `(Sommerville. 2016 : 30)` | `ซอมเมอร์วิลล์ (Sommerville. 2016 : 30) อธิบายว่า...` |
| **6. Foreign — 2 Authors** | `(Best & Kahn. 2006 : 330)` | `เบสท์ และคาห์น (Best & Kahn. 2006 : 330) กำหนดเกณฑ์ว่า...` |
| **7. Foreign — 3 Authors** | `(Suwarno, Siahaan, and Lim. 2026 : 1417-1424)` | `สุวาร์โน, เซียฮาน และลิม (Suwarno, Siahaan, and Lim. 2026 : 1417-1424) เปรียบเทียบว่า...` |
| **8. Foreign — >3 Authors** | `(Enger and others. 1989 : 22)` | `เอนเจอร์ และคนอื่น ๆ (Enger and others. 1989 : 22) รายงานว่า...` |
| **9. Gov. Agency / Institution** | `(สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 : 57)` | `สำนักงานคณะกรรมการการอาชีวศึกษา (2563 : 57) กำหนดหลักเกณฑ์...` |
| **10. Same Author, Same Year** | `(สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 ก : 72)` / `(สอศ. 2563 ก; 2563 ข)` | `สำนักงานคณะกรรมการการอาชีวศึกษา (2563 ข) ระบุว่า...` |
| **11. Web / Technical Docs (No Pages)** | `(SQLite Consortium. 2026)` / `(Python Software Foundation. 2026)` | `เอสคิวแอลไลต์ (SQLite Consortium. 2026) ระบุว่าโหมด WAL...` |
| **12. Law / Standard** | `(พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562. 2562 : 52-95)` | `มาตรฐาน ISO/IEC 25010:2023 (International Organization for Standardization. 2023)` |
| **13. Thesis / ภาคนิพนธ์** | `(ไวพจน์ มะทะ และคนอื่น ๆ. 2538 : 15)` | `ไวพจน์ มะทะ และคนอื่น ๆ (2538 : 15) พัฒนาชุดช่วยสอน...` |
| **14. Secondary Citation (อ้างอิงทุติยภูมิ)** | `(วิชัย วงษ์ใหญ่. 2550; อ้างถึงใน บุญชม ศรีสะอาด. 2560 : 42)` | `วิชัย วงษ์ใหญ่ (2550; อ้างถึงใน บุญชม ศรีสะอาด. 2560 : 42) ระบุว่า...` *(Put ONLY บุญชม ศรีสะอาด in `bibliography`!)* |

### Block Quote Rule (>3 Lines — OVEC p. 81 Rules 1–2)
When quoting verbatim text longer than 3 lines, use a Markdown blockquote `> ` (rendered indented `0.57 in` left, `0.40 in` right, no quotation marks needed). If omitting words inside a quote, use **three spaced periods `. . .`** (NOT `...`).

```markdown
> การจัดการอาชีวศึกษาและการฝึกอบรมวิชาชีพต้องเป็นการจัดการศึกษาในด้านวิชาชีพที่สอดคล้องกับแผนพัฒนาเศรษฐกิจและสังคมแห่งชาติ . . . เพื่อผลิตและพัฒนากำลังคนในด้านวิชาชีพระดับฝีมือ ระดับเทคนิคและระดับเทคโนโลยี (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 : 57)
```

### Bidirectional 1:1 Citation ↔ Bibliography Parity (Enforced by `lint_spvc_input.py`)
- **Direction A (`unreferenced_bib`):** Every entry in `meta.yaml` / `bibliography.yaml` MUST be cited at least once in Chapters 1–5.
- **Direction B (`uncited_in_text`):** Every `(Author. Year : page)` citation in Chapters 1–5 MUST have a matching entry in `bibliography`.
- **Action Rule:** Whenever you add a citation in `ch02.md`, immediately log it in `project_context.md` (Section: Citation Registry) and add its OVEC entry to `bibliography`.

---

## 3. Section-by-Section Rules & Copy-Ready Examples

### 3.1 `2.1 แนวคิดและทฤษฎีที่เกี่ยวข้อง`
- Organize into logical Level-2 subheadings (`### 2.1.1`, `### 2.1.2`, `### 2.1.3`, `### 2.1.4`) covering: (1) Domain & institutional rules, (2) System/software engineering process (e.g., SDLC), (3) Database/architecture/security/PDPA principles, and (4) UI/UX & software quality evaluation standards (e.g., ISO/IEC 25010).
- **Every theoretical paragraph MUST carry at least one OVEC Author-Year citation** and conclude by explaining how the concept applies directly to THIS project.

```markdown
## 2.1 แนวคิดและทฤษฎีที่เกี่ยวข้อง

### 2.1.1 วงจรการพัฒนาระบบ (System Development Life Cycle: SDLC)

การพัฒนาระบบสารสนเทศอย่างเป็นระบบอาศัยกระบวนการวิศวกรรมซอฟต์แวร์ตามแนวคิดของซอมเมอร์วิลล์ (Sommerville. 2016 : 29-34) ที่ประกอบด้วยขั้นตอนหลัก ได้แก่ การศึกษาปัญหาและวางแผน (Planning) การวิเคราะห์ความต้องการ (Analysis) การออกแบบสถาปัตยกรรมและฐานข้อมูล (Design) การพัฒนาและทดสอบ (Implementation and Testing) และการติดตั้งใช้งานจริงพร้อมบำรุงรักษา (Deployment and Maintenance) นอกจากนี้ การออกแบบโครงสร้างซอฟต์แวร์แบบแบ่งชั้น (Layered Architecture) ช่วยแยกส่วนติดต่อผู้ใช้ ตรรกะธุรกิจ และชั้นจัดเก็บข้อมูลออกจากกัน ทำให้ทดสอบและบำรุงรักษาได้ง่าย (Sommerville. 2016 : 156-158)

### 2.1.2 ความมั่นคงปลอดภัยสารสนเทศและการคุ้มครองข้อมูลส่วนบุคคล (PDPA)

ข้อมูลทะเบียนนักศึกษาและประวัติธุรกรรมการเงินเป็นข้อมูลส่วนบุคคลที่ต้องได้รับความคุ้มครองตามกฎหมาย (พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562. 2562 : 52-95) โครงงานนี้จึงประยุกต์ใช้การแปลงคีย์รหัสผ่านแบบทางเดียวด้วย PBKDF2-HMAC-SHA-256 ตามข้อแนะนำมาตรฐาน NIST SP 800-132 (National Institute of Standards and Technology. 2010 : 6-8) ร่วมกับการกำหนดสิทธิ์ตามบทบาท (RBAC) และการปกปิดข้อมูลอ่อนไหว (Data Masking)
```

---

### 3.2 `2.2 เทคโนโลยีและเครื่องมือที่ใช้ในการวิจัย`
- Verify **exact versions** directly from the live codebase (`requirements.txt`, `package.json`, `pyproject.toml`, etc.) — never guess versions!
- Present a clean summary table using `<!-- table: ... -->` + GFM pipe table (`col_widths` summing to `100%` or `<= 5.77 in`; use `split_at_rows=auto` if >8 rows) and reference it in prose via `{{ref:tbl_tech_stack}}`.
- Optionally include a concise code/DDL snippet (`<!-- code: caption="..." -->` + fenced ` ```sql ` / ` ```python `) demonstrating a key technical mechanism.

```markdown
## 2.2 เทคโนโลยีและเครื่องมือที่ใช้ในการวิจัย

ระบบพัฒนาด้วยเครื่องมือและไลบรารีมาตรฐานแบบโอเพนซอร์ส ได้แก่ ภาษาไพธอน (Python Software Foundation. 2026) ฐานข้อมูล SQLite 3 โหมด WAL (SQLite Consortium. 2026) และชุดทดสอบอัตโนมัติ Pytest (Pytest Development Team. 2026) ดังสรุปใน {{ref:tbl_tech_stack}}

<!-- table: id=tbl_tech_stack title="เทคโนโลยีและเครื่องมือที่ใช้ในการพัฒนาระบบ" col_widths="20%,24%,14%,42%" font_size=15 split_at_rows=auto source="รวบรวมจากไฟล์ requirements.txt ของระบบ (2569)" -->
| หมวดหมู่ | เทคโนโลยี / เครื่องมือ | เวอร์ชัน | บทบาทและหน้าที่ในระบบ |
| :--- | :--- | :---: | :--- |
| ภาษาพัฒนาหลัก | Python (64-bit) | 3.12.3 | พัฒนาตรรกะธุรกิจ การคำนวณเงิน และคำอ่านบาทไทย |
| ส่วนติดต่อผู้ใช้ | CustomTkinter | 6.0.0 | สร้างหน้าต่างเดสก์ท็อป ตารางข้อมูล และกล่องโต้ตอบ |
| ฐานข้อมูลหลัก | SQLite 3 (WAL Mode) | 3.x | จัดเก็บข้อมูลเชิงสัมพันธ์ รองรับ ACID Transactions |
| สร้างเอกสาร PDF | FPDF2 | 2.8.9 | สร้างใบเสร็จรับเงินฉบับทางการและรายงานประจำวัน |
| การทดสอบอัตโนมัติ | Pytest | 8.3.4 | ทดสอบหน่วยและทดสอบบูรณาการครบทุกโมดูล |

<!-- code: caption="ตัวอย่างการตั้งค่าโหมด WAL และข้อจำกัดคีย์นอกในฐานข้อมูล SQLite" -->
```sql
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;
PRAGMA synchronous = NORMAL;
```
```

---

### 3.3 `2.3 งานวิจัยที่เกี่ยวข้อง` (3–5 Real Studies — ZERO Fabrication!)
- **Strict Academic Integrity Rule:** Include **3–5 real, verifiable studies** (from ThaiLIS, TCI journals, IEEE, ACM, or `user_inputs/03_งานวิจัยที่เกี่ยวข้อง.txt`). **NEVER fabricate fake authors, titles, journals, years, or Mean/S.D. values.** If real studies have not yet been supplied, insert honest `[กรอกข้อมูลจริง: ...]` templates and prompt via `user_inputs/03_งานวิจัยที่เกี่ยวข้อง.txt`.
- **Mandatory 5-Part Synthesis Formula per Study:**
  1. **Author + Year : page** (OVEC narrative citation)
  2. **Title** inside Thai/English curly quotes `“...”`
  3. **Objective** (`โดยมีวัตถุประสงค์เพื่อ...`)
  4. **Methodology & Tech Stack** (`ใช้กระบวนการ... พัฒนาด้วย...`)
  5. **Key Empirical Findings + Explicit Link/Gap vs. Our Project** (`ผลการวิจัยพบว่า... ซึ่งสอดคล้องกับแนวคิดการออกแบบ...ในโครงงานนี้`)
- **Bonus Best Practice:** Follow the 3–5 paragraphs with a compact comparison matrix table (`{{ref:tbl_related_studies}}`) contrasting prior works with our system's advantages!

```markdown
## 2.3 งานวิจัยที่เกี่ยวข้อง

ในการทบทวนวรรณกรรมด้านระบบสารสนเทศทางการเงินในสถานศึกษาและกลไกตรวจสอบความสมบูรณ์ของข้อมูล คณะผู้จัดทำได้ศึกษางานวิจัยที่เกี่ยวข้องจำนวน 3 เรื่อง ดังรายละเอียดต่อไปนี้

สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา (2568) ได้ศึกษาวิจัยเรื่อง “การพัฒนาระบบสารสนเทศสำหรับการจัดสรรเงินค่าธรรมเนียมการศึกษา คณะวิทยาศาสตร์ มหาวิทยาลัยขอนแก่น” โดยมีวัตถุประสงค์เพื่อพัฒนาระบบสารสนเทศและประยุกต์ใช้หลักการลีน (LEAN) เพื่อเพิ่มประสิทธิภาพการจัดสรรเงินค่าธรรมเนียมการศึกษา พัฒนาเป็นเว็บแอปพลิเคชันด้วยภาษา PHP, Laravel Framework และฐานข้อมูล MySQL ผลการศึกษาพบว่าระบบสามารถคำนวณรายรับค่าธรรมเนียมการศึกษาอัตโนมัติ ลดความซ้ำซ้อนและเวลาปฏิบัติงานได้อย่างชัดเจน ซึ่งสอดคล้องกับแนวคิดการออกแบบคลังค่าธรรมเนียมและการคำนวณยอดรับชำระอัตโนมัติของโครงงานนี้

ณรงค์ ทารัตน์, วิสุมาลี พรมสวัสดิ์ และธานินทร์ กองลุน (2562 : 14-28) ได้ศึกษาวิจัยเรื่อง “การพัฒนาระบบการจัดทำและนำส่งข้อมูลใบกำกับภาษีอิเล็กทรอนิกส์ และใบรับอิเล็กทรอนิกส์” โดยมีวัตถุประสงค์เพื่อวิเคราะห์ ออกแบบ พัฒนา และประเมินประสิทธิภาพระบบใบรับอิเล็กทรอนิกส์ ออกแบบโครงสร้าง 8 โมดูลหลักและฐานข้อมูลเชิงสัมพันธ์ ผลการประเมินประสิทธิภาพโดยผู้เชี่ยวชาญจำนวน 5 คน อยู่ในระดับดี (ค่าเฉลี่ย 4.16, ส่วนเบี่ยงเบนมาตรฐาน 0.44) ซึ่งเป็นแนวทางสำคัญในการวางโครงสร้างโมดูล การกำหนดสิทธิ์ตามบทบาท และการบันทึกประวัติตรวจสอบของระบบที่พัฒนาขึ้น

สุวาร์โน, เซียฮาน และลิม (Suwarno, Siahaan, and Lim. 2026 : 1417-1424) ได้ศึกษาวิจัยเรื่อง “A Comparative Analysis of the Effectiveness of Hash-Chain-Based and Traditional Logging Audit Trail Systems in Detecting Data Manipulation” เพื่อเปรียบเทียบประสิทธิผลของบันทึกประวัติแบบลูกโซ่แฮชกับแบบดั้งเดิมกับข้อมูลจำลอง 100,000 รายการ ผลการศึกษาพบว่าระบบลูกโซ่แฮชตรวจจับการดัดแปลงข้อมูลได้ครบถ้วนร้อยละ 100 สูงกว่าระบบดั้งเดิมที่ตรวจจับได้ร้อยละ 67 ใช้เวลาตรวจสอบเพียง 59.15 มิลลิวินาที ซึ่งสนับสนุนการเลือกใช้ลูกโซ่แฮช SHA-256 ในฐานข้อมูลของโครงงานนี้

<!-- table: id=tbl_related_studies title="ตารางเปรียบเทียบงานวิจัยที่เกี่ยวข้องกับโครงงานที่พัฒนาขึ้น" col_widths="24%,24%,24%,28%" font_size=14 -->
| ผู้วิจัย (ปี) | รูปแบบ / เทคโนโลยี | จุดเด่นสำคัญ | ความแตกต่างของโครงงานนี้ |
| :--- | :--- | :--- | :--- |
| สุคนธ์ และฉัตรปรินท์ (2568) | Web (PHP / MySQL) | คำนวณค่าธรรมเนียมอัตโนมัติ | ทำงานออฟไลน์บนเดสก์ท็อปและออกใบเสร็จยกห้องได้ |
| ณรงค์ และคณะ (2562) | ระบบใบรับอิเล็กทรอนิกส์ 8 โมดูล | โครงสร้าง RBAC และบันทึกประวัติ | เพิ่มคลังภาพใบเสร็จและ Soft-Void คืนยอดอัตโนมัติ |
| Suwarno et al. (2026) | Hash-Chain Audit Trail | ตรวจจับการแก้ไขได้ 100% | ประยุกต์ใช้ SHA-256 Hash Chain ใน SQLite สำหรับงานการเงิน |
```

*(If studies are not yet provided, replace each paragraph with `[กรอกข้อมูลจริง: งานวิจัยที่เกี่ยวข้องเรื่องที่ 1 จาก ThaiLIS/TCI — ผู้แต่ง (พ.ศ. : หน้า) ชื่อเรื่อง วัตถุประสงค์ วิธีวิจัย ผลลัพธ์ และความเชื่อมโยงกับโครงงานนี้]`.)*

---

### 3.4 `2.4 กรอบแนวคิดในการวิจัย`
- Present the conceptual framework as an **Input–Process–Output (IPO) table** (recommended for software/engineering projects) OR an **Independent → Dependent Variable diagram** (`![แผนภาพกรอบแนวคิดในการวิจัย](figures/fig_framework.png){#fig_framework}` with `<!-- figure: width_in=5.5 source="ผู้จัดทำ" -->`, strict Portrait A4 `<= 5.77 in`, audited via `inspect_source_data.py`).
- Always introduce the table/figure in the paragraph above using `{{ref:tbl_framework}}` or `{{ref:fig_framework}}`.

```markdown
## 2.4 กรอบแนวคิดในการวิจัย

จากการศึกษาสภาพปัญหา แนวคิดทฤษฎี เทคโนโลยี และงานวิจัยที่เกี่ยวข้องข้างต้น คณะผู้จัดทำสามารถกำหนดกรอบแนวคิดในการวิจัยในรูปแบบปัจจัยนำเข้า กระบวนการ และผลผลิต (Input–Process–Output: IPO) ดังแสดงใน {{ref:tbl_framework}}

<!-- table: id=tbl_framework title="กรอบแนวคิดในการวิจัย (Input–Process–Output)" col_widths="32%,36%,32%" font_size=15 -->
| ปัจจัยนำเข้า (Input) | กระบวนการพัฒนาระบบ (Process) | ผลผลิตและผลลัพธ์ (Output & Outcome) |
| :--- | :--- | :--- |
| 1. แบบฟอร์มใบเสร็จรับเงินต้นแบบและอัตราค่าธรรมเนียม<br>2. ข้อมูลรายชื่อนักศึกษาและไฟล์ Excel/CSV<br>3. ข้อกำหนดความปลอดภัย (RBAC, PDPA, Audit Trail) | 1. วิเคราะห์และออกแบบระบบ (Architecture, DFD, Use Case, ER)<br>2. พัฒนาด้วย Python 3.12, CustomTkinter และ SQLite WAL<br>3. ทดสอบอัตโนมัติ (Pytest) และประเมินความพึงพอใจ | 1. ระบบออกใบเสร็จรับเงินค่าเทอมพร้อมใช้งานออฟไลน์<br>2. เอกสารทางการ (PDF/DOCX/PNG) และรายงานปิดยอดวัน<br>3. ผลทดสอบประสิทธิภาพและผลประเมินความพึงพอใจ |
```

---

## 4. Mandatory Do / Don't Pitfalls

| ✅ DO | ❌ DON'T |
| :--- | :--- |
| Use OVEC Author-Year `(ผู้แต่ง. พ.ศ. : หน้า)` and Thai-phonetic foreign format `ซอมเมอร์วิลล์ (Sommerville. 2016 : 30)`. | Mix APA syntax `(Sommerville, 2016, p. 30)` or `et al.` into OVEC documents. |
| Maintain **1:1 bidirectional parity** between every citation in Ch. 2 and `bibliography` (log every source in `project_context.md`). | Cite works missing from `bibliography`, or pad `bibliography` with uncited books. |
| Verify every tech version in `2.2` against the actual codebase (`requirements.txt` / `package.json`). | Invent version numbers or list libraries not actually used by the app. |
| Include 3–5 real studies in `2.3` (or honest `[กรอกข้อมูลจริง]` placeholders) and explicitly connect each study to THIS project. | Fabricate fake Thai/English research papers, journals, or Mean/S.D. numbers. |
| Use Markdown `> ` with `. . .` for direct quotes >3 lines (OVEC p. 81) and `{{ref:id}}` for every table/figure. | Hardcode table numbers (`ตารางที่ 1`) when `{{ref:tbl_...}}` keeps numbering synchronized automatically. |

---

## 5. Pre-Flight Self-Check Checklist (`ch2_literature.md`)

- [ ] Structure matches level (`2.1`–`2.4` for SPVC ปวส.; `2.1`–`2.2` for OVEC ปวช.) with an opening intro paragraph under `# บทที่ 2`.
- [ ] Every theoretical concept in `2.1` has real OVEC Author-Year citations (`(ผู้แต่ง. พ.ศ. : หน้า)` — ZERO APA syntax).
- [ ] Every technology & version in `2.2` matches `project_context.md` and the live codebase 100%.
- [ ] `2.3` synthesizes 3–5 real studies (or honest placeholders) with explicit comparison/linkage to our project.
- [ ] `2.4` presents a clear IPO table or Portrait-fitted conceptual diagram referenced via `{{ref:...}}`.
- [ ] Every citation in `ch02.md` is registered in `project_context.md` and `bibliography` (0 `uncited_in_text` warnings).
- [ ] Zero raw backticks `` `...` ``, zero forbidden symbols (`✓`, `☐`, emojis), any figure in `2.4` passes `inspect_source_data.py` (Zero-Vision), and `lint_spvc_input.py --input <dir> --chapter 2 --compact` passes with `error_count: 0`.
