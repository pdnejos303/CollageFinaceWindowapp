# รายงานการตรวจสอบเชิงลึกและข้อเสนอแนวทางปรับปรุงสกิล `spvc-project-doc` (SPVC / OVEC Graduation Project Report Skill)

> **วันที่ตรวจสอบ:** 25 พฤศจิกายน 2026  
> **ขอบเขตการตรวจสอบ:** Workspace `D:\111Work\1111111\CollegeFinanceGodApp` (`SPVC_Document/`, `.agents/skills.json`, และ Global Skill Paths ที่เข้าถึงได้)  
> **สถานะไฟล์บนดิสก์:** **Reconciled Live v1.2 Snapshot** (ตรวจสอบจากไฟล์จริงทั้งหมดในโหมด Read-Only โดยไม่มีการแก้ไขไฟล์สกิลหรือไฟล์ผลลัพธ์เดิม)

> [!IMPORTANT]
> **บันทึกการเปลี่ยนแปลงระหว่างตรวจสอบ (v1.1 → v1.2 Live Reconciliation):**  
> ระหว่างดำเนินการตรวจสอบ มีการอัปเดตไฟล์ภายใน `SPVC_Document/spvc-project-doc/` จาก **v1.1** (`218,783 bytes / 3,946 lines`) เป็น **v1.2** (`297,020 bytes / 5,378 lines`, เวลา `18:36–18:48`) ครบทั้ง 8 ไฟล์แล้ว ซึ่งแก้ไขบั๊กสำคัญหลายจุดของ v1.1 (เช่น เปิดใช้งาน Landscape, ปรับขนาดจุดหัวข้อย่อยเป็น 16 pt, ลบ `p_end` หลังสารบัญ, และย้าย `validate_spvc_docx.py --pdf` ไปรันหลัง Word COM) **อย่างไรก็ตาม:**
> 1. ไฟล์ผลลัพธ์จริงใน `SPVC_Document/output/` (`SPVC_Project_Report_CollegeFinanceGodApp.docx`, `.pdf`, `validation_report.json` และภาพ PNG 57 หน้า เวลา `16:05–16:09`) **ยังไม่ได้ถูกสร้างใหม่ด้วย v1.2** จึงยังคงมีข้อบกพร่องด้านการจัดหน้าของ v1.1 อยู่ครบ
> 2. การอัปเกรดเป็น v1.2 ทำให้ขนาดเอกสารอ้างอิงที่เอเจนต์ต้องอ่านล่วงหน้า **เพิ่มขึ้นอีก +16.0%** (`24,415 → 28,322 Mid tokens`) โดยเฉพาะ `SKILL.md` ที่ขยายจาก 99 เป็น 141 บรรทัด (+76%) และยังไม่ได้แก้ปัญหาการสิ้นเปลือง Token หลัก (Vision QA + Monolithic YAML) รวมถึงยังมีบั๊กในสคริปต์และช่องว่างตามมาตรฐาน สอศ. ค้างอยู่อีกหลายจุด  
> รายงานฉบับนี้แสดงข้อมูล **สถานะจริงปัจจุบัน (v1.2)** พร้อมเทียบกับฐานเดิม **(v1.1)** อย่างชัดเจนในทุกหัวข้อ

---

## 1. บทสรุปผู้บริหาร (Executive Summary)

### คำตอบตรงประเด็นต่อคำถามสำคัญทั้ง 5 ข้อ

| คำถามหลัก | คำตอบสรุป (Executive Verdict) | หลักฐานเชิงประจักษ์ |
|---|---|---|
| **1. มีสกิลเกี่ยวกับเอกสารโปรเจคจบ SPVC กี่สกิล?** | **มีเพียง 1 สกิลเท่านั้น** คือ `spvc-project-doc` (ไม่มีสกิลซ้ำซ้อนหรือเวอร์ชันเก่าใน Workspace, Git History หรือ Global Paths) แต่มีชุดเครื่องมือกรอกข้อมูลเสริม `SPVC_Document/user_inputs/` แยกอยู่นอกสกิลและไม่ได้ถูกเชื่อมเข้าใน `SKILL.md` | ประกาศผ่าน `.agents/skills.json` ชี้ไปยัง `SPVC_Document/spvc-project-doc/SKILL.md` (ตรวจสอบครบทั้ง `.agents/`, `.gemini/`, `.codex/`, `.claude/` และ built-in skills 16 ตัว) |
| **2. ลำดับการทำงาน (Workflow) เป็นอย่างไร และดีหรือไม่?** | **โครงสร้างแกนกลางดี (คะแนน 7.0/10)** ใช้แนวคิด YAML → Deterministic `.docx` → Word COM Update/PDF → OOXML+PDF Validate → Visual QA **แต่มีจุดอ่อนเชิงระบบ 5 จุด:** Step 3 ตรวจแค่ YAML syntax, การจัดแบ่งตารางข้ามหน้า (`split_at_rows`) ต้องวนแก้ด้วยมือ, ไม่มี Human-in-the-Loop (HITL) Gate, Word COM ผูกติดกับ PNG render ในคำสั่งเดียว, และยังต้องเปิดดู PNG ทีละหน้า | จากเอกสารจริง v1.1 (`57 หน้า`) รายงาน `validation_report.json` ผ่าน `0 errors` แต่มีหน้าว่าง 100% (`page_012.png`, 8.6 KB), บรรทัดตกค้างหน้าสุดท้าย (`page_057.png`), และหน้าว่างเกือบหมด (`page_020.png`, `page_035.png`); v1.2 เพิ่ม `--pdf` gate แล้วแต่ยังขาด Pre-build YAML Linter และ Auto-pagination |
| **3. เนื้อหาดีและครอบคลุมตามมาตรฐาน SPVC/OVEC หรือไม่?** | **แกนรายงาน 5 บทระดับ ปวส. ดีมาก (คะแนน 7.5/10)** ตรงตาม `SPVC_Doucment.txt` (`1.1`–`5.3`) และเกณฑ์ สอศ. หน้า 57–85 (ฟอนต์ `TH Sarabun New` ครบ 4 ช่อง XML + `w:bCs`, `No Spacing`, `thaiDistribute`, เลขหน้า `ก ข ค`, นโยบายไม่เมคข้อมูล) **แต่ยังขาดองค์ประกอบสำคัญของรายงานสายอาชีพจริงหลายรายการ** | ขาดโหมด **คู่มือการใช้งาน** (ครึ่งหนึ่งของเกณฑ์ข้อ 3.3 = 15 คะแนน!), **แบบเสนอโครงงานฯ**, ชุดมาตรฐาน **ปวช.**, บล็อก **สมการคณิตศาสตร์/สถิติ (OMML)** สำหรับหัวข้อ 3.6, บล็อก **Code/SQL**, ตาราง **ผสานเซลล์ (`colspan`/`rowspan`)**, รายการซ้อนหลายระดับ, และการเรียงบรรณานุกรมอัตโนมัติ |
| **4. ใช้ Token เปลืองโดยไม่จำเป็นหรือไม่?** | **เปลืองมากอย่างมีนัยสำคัญ (ใช้จริง ~151,000 – 352,000+ tokens/เล่ม** หรือ ~155k–356k+ เมื่อรวม JSON diagnostics) โดยมากกว่า **80%** สูญเปล่าไปกับ 2 จุดใหญ่: (1) การเปิดอ่านภาพ PNG เต็มหน้าความละเอียดสูง (`scale=2.0`) ครบทุกหน้าซ้ำ 1.5–2 รอบ และ (2) การสร้าง/แก้ไฟล์ YAML ขนาดมหึมา 147 KB ในไฟล์เดียว รวมกับการอ่านเอกสารสกิลที่เขียนกฎซ้ำซ้อนกัน 4–5 ที่ | สามารถ **ลดการใช้ Token ลงได้ ~76–85%** (เหลือเพียง **~37,000 – 54,000 tokens/เล่ม**) พร้อมเพิ่มความแม่นยำในการตรวจมาตรฐานให้สูงขึ้นด้วย |
| **5. มีวิธีที่ดีกว่าหรือไม่?** | **มี — และปรับปรุงได้ทันทีโดยต่อยอดจากเอนจินเดิม** ไม่ต้องรื้อทิ้ง ด้วยการยกระดับ 5 แกนหลัก: (1) Programmatic PDF Gate + Contact Sheet/Changed-Only Visual QA, (2) แยกไฟล์เนื้อหาแบบ Modular (`meta.yaml` + `chapters/*.md` หรือ `!include`), (3) Pre-build Linter + Auto-Pagination/Bib-Sort/Scaffold, (4) ลดความซ้ำซ้อนของเอกสารสกิล + ย้ายไป `.agents/skills/`, และ (5) ผนวก `user_inputs/` เป็น HITL Intake พร้อมเติมฟีเจอร์ สอศ. ให้ครบ | ดูสถาปัตยกรรม **5-Stage Gated Workflow** และแผนดำเนินงาน **P0 → P1 → P2** ในหัวข้อที่ 6 |

---

## 2. คลังสกิลและโครงสร้างไฟล์ทั้งหมด (Skill Inventory & Discovery Audit)

### 2.1 สรุปผลการค้นหาสกิลและกลไก Discovery

- **จำนวนสกิล SPVC ทั้งหมดที่พบ:** **1 สกิล** (`spvc-project-doc`)
- **ตำแหน่งปัจจุบัน:** [SKILL.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/SKILL.md)
- **กลไกการลงทะเบียน:** ผ่าน [skills.json](file:///D:/111Work/1111111/CollegeFinanceGodApp/.agents/skills.json) (109 B, 8 บรรทัด) โดยตั้งค่า `path: "SPVC_Document"` และกรองด้วย `include_only: ["spvc-project-doc"]`
- **ผลการตรวจซ้ำซ้อน (Workspace & Global):**
  - **Workspace Dot-Directories:** พบเฉพาะ `.agents/skills.json` (ไม่พบ `.agent/`, `.gemini/`, `.claude/`, `.codex/`, `.cursor/`, `.github/`, `.vscode/`)
  - **Global / Machine Paths (Read-Only):** ตรวจสอบ `C:\Users\ASUS\.gemini\config`, `antigravity`, `antigravity-ide`, `antigravity-cli\builtin\skills` (16 built-in skills), `C:\Users\ASUS\.codex\skills\.system` (5 skills), `C:\Users\ASUS\.claude` — **ไม่พบสกิล SPVC ซ้ำซ้อนหรือเวอร์ชันตกค้างใดๆ**
  - **ไฟล์เอกสารอื่นของโปรเจคแอป (`docs/DOCUMENTATION.md`, `docs/generate_doc_html.py`, `exporters/docx_exporter.py`):** เป็นเอกสารและโค้ดส่งออกของตัวแอป `CollegeFinanceGodApp` เอง ไม่มีการอ้างอิงถึง `spvc-project-doc`
- **ความเสี่ยงด้าน Git และ `.gitignore`:**
  - ทั้ง `.agents/` และ `SPVC_Document/` ปัจจุบันอยู่ในสถานะ **Untracked (`??`)** ยังไม่เคยถูก commit เข้า Git (0 commits)
  - ไฟล์ `.gitignore` ของโปรเจค **ไม่ได้กัน** `SPVC_Document/output/verification/pages/`, `~$*.docx`, หรือไฟล์ไบนารีผลลัพธ์ (~17 MB) หากผู้ใช้ `git add SPVC_Document/` เพื่อเก็บเวอร์ชันสกิล จะเผลอ commit ไฟล์ภาพ PNG 57 หน้า, ไฟล์ `.docx`/`.pdf`, และไฟล์ lock ของ MS Word เข้าคลังโค้ดโดยไม่ตั้งใจ

### 2.2 โครงสร้างไฟล์ทั้งหมดพร้อมขนาดจริงบนดิสก์ (Live v1.2 vs v1.1 Baseline)

#### ก. ไฟล์สกิลหลัก (`SPVC_Document/spvc-project-doc/`) — 8 ไฟล์ | **297,020 B (~290.1 KB) | 5,378 บรรทัด**

| ไฟล์ใน `spvc-project-doc/` | ขนาด v1.1 (B / บรรทัด) | **ขนาดปัจจุบัน v1.2 (B / บรรทัด)** | การเปลี่ยนแปลง | บทบาทหน้าที่ |
|---|---:|---:|---:|---|
| [SKILL.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/SKILL.md) | 10,224 / 99 | **18,004 / 141** | +76.1% | จุดเข้าหลักของสกิล: Frontmatter, แผนผัง Progressive Disclosure, กฎ v1.2, Workflow 6 ขั้นตอน, Checklist 8 ข้อ, บทเรียน 11 ข้อ, นโยบาย Placeholder |
| [references/spvc_formatting_rules.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/references/spvc_formatting_rules.md) | 18,304 / 189 | **23,753 / 211** | +29.8% | กฎฟอนต์, ระยะขอบ, `No Spacing`, `thaiDistribute`, Dot Leaders, ตาราง, Landscape, การอ้างอิง/บรรณานุกรม สอศ. |
| [references/spvc_structure_and_rubric.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/references/spvc_structure_and_rubric.md) | 15,515 / 105 | **16,154 / 105** | +4.1% | โครงสร้าง ปวช./ปวส., ตารางแผน 18 สัปดาห์, โครงสร้าง 5 บท, แบบเสนอโครงงาน, คู่มือการใช้งาน, เกณฑ์ให้คะแนน 100 คะแนน |
| [resources/document_schema.yaml](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/resources/document_schema.yaml) | 26,206 / 360 | **27,825 / 373** | +6.2% | แม่แบบ YAML Schema ฉบับเต็ม (Contract v1.2) พร้อมคำอธิบายภาษาไทยในคอมเมนต์ |
| [examples/minimal_project_config.yaml](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/examples/minimal_project_config.yaml) | 27,974 / 337 | **28,162 / 341** | +0.7% | ไฟล์ตัวอย่างทดสอบระบบ (หมายเหตุ: **ขนาดใหญ่กว่า `document_schema.yaml` เสียอีก**) |
| [scripts/generate_spvc_docx.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py) | 82,340 / 1,952 | **102,241 / 2,362** | +24.2% | ตัวสร้าง `.docx` แบบ Deterministic จาก YAML ผ่าน `python-docx` + OOXML |
| [scripts/validate_spvc_docx.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py) | 29,490 / 664 | **56,414 / 1,235** | +91.3% | ตัวตรวจ OOXML + `--pdf` (Sandbox-Safe) คืนผล JSON และ Exit Code 0/1 |
| [scripts/export_and_render_pdf.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/export_and_render_pdf.py) | 8,730 / 240 | **24,467 / 610** | +180.3% | อัปเดตฟิลด์ + ล็อกสไตล์ TOC ผ่าน MS Word COM, ส่งออก PDF และเรนเดอร์ PNG ด้วย `pypdfium2` |
| **รวมไฟล์สกิลทั้งหมด (8 ไฟล์)** | **218,783 / 3,946** | **297,020 / 5,378** | **+35.8%** | |

#### ข. ไฟล์และโฟลเดอร์ข้างเคียงภายใต้ `SPVC_Document/` — 83 ไฟล์ | **~17.12 MB** *(ณ Snapshot 18:47)*

| หมวด / โฟลเดอร์ | จำนวนไฟล์ | ขนาดรวม | ไฟล์สำคัญและบทบาท |
|---|---:|---:|---|
| **Discovery Manifest** (`.agents/`) | 1 | 109 B | [skills.json](file:///D:/111Work/1111111/CollegeFinanceGodApp/.agents/skills.json) (8 บรรทัด) |
| **เอกสารมาตรฐานต้นฉบับ** (`SPVC_Document/`) | 2 | 637,247 B | [4. คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ.pdf](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/4.%20%E0%B8%84%E0%B8%B9%E0%B9%88%E0%B8%A1%E0%B8%B7%E0%B8%AD%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%88%E0%B8%B1%E0%B8%94%E0%B9%82%E0%B8%84%E0%B8%A3%E0%B8%87%E0%B8%87%E0%B8%B2%E0%B8%99%E0%B8%9E%E0%B8%B1%E0%B8%92%E0%B8%99%E0%B8%B2%E0%B8%AA%E0%B8%A1%E0%B8%A3%E0%B8%A3%E0%B8%96%E0%B8%99%E0%B8%B0%E0%B8%A7%E0%B8%B4%E0%B8%8A%E0%B8%B2%E0%B8%8A%E0%B8%B5%E0%B8%9E.pdf) (635,008 B, หน้า 57–85) และ [SPVC_Doucment.txt](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/SPVC_Doucment.txt) (2,239 B, 28 บรรทัด — สังเกตชื่อไฟล์สะกดผิด `Doucment`) |
| **ชุดกรอกข้อมูลนักศึกษา** (`SPVC_Document/user_inputs/`) | 8 | 79,181 B (1,177 L) | [README_วิธีกรอกข้อมูล.txt](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/user_inputs/README_%E0%B8%A7%E0%B8%B4%E0%B8%98%E0%B8%B5%E0%B8%81%E0%B8%A3%E0%B8%AD%E0%B8%81%E0%B8%82%E0%B9%89%E0%B8%AD%E0%B8%A1%E0%B8%B9%E0%B8%A5.txt) (73 L), [apply_user_inputs.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/user_inputs/apply_user_inputs.py) (37,084 B, 796 L), แบบฟอร์ม `01`–`03` (276 L รวม), และคู่มือวางรูปภาพ 3 โฟลเดอร์ (`01_college_logo`, `02_author_photos`, `03_extra_evidence`) |
| **ผลลัพธ์โปรเจคและไฟล์ตรวจสอบ** (`SPVC_Document/output/`) | 73 *(ณ 18:47)* | 17,232,095 B (~16.43 MB) | [college_finance_project.yaml](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/output/college_finance_project.yaml) (`147,406 B / 794 L` ณ 18:47 baseline; ภายหลังถูกเซสชันภายนอกแก้ไขเวลา 18:53 เป็น `151,789 B / 802 L`), `SPVC_Project_Report_CollegeFinanceGodApp.docx` (1.44 MB, **สร้างเมื่อ 16:05 ด้วย v1.1**), ไฟล์ Lock ค้าง `~$VC_Project_Report_CollegeFinanceGodApp.docx` (162 B), `output/figures/` (6 PNGs = 3.36 MB + `generate_diagrams.py` `64,589 B / 1,330 L`), `output/verification/` (PDF 1.54 MB, `minimal_test.docx`, JSON 2 ไฟล์, `render_summary.json` 350 L, และ `page_001..057.png` รวม 10.56 MB) |

### 2.3 การประเมินตามมาตรฐาน Antigravity Skill Best Practices (`agy-customizations`)

1. **Frontmatter & Trigger Description — ผ่านเกณฑ์ดี:** ชื่อ `spvc-project-doc` ตรงตามกฎ (ตัวพิมพ์เล็ก ขีดกลาง ตรงชื่อโฟลเดอร์) และ `description` (433 ตัวอักษร) ระบุคำกระตุ้นสองภาษาครบ (`SPVC`, `OVEC`, `โครงงานพัฒนาสมรรถนะวิชาชีพ ระดับ ปวช./ปวส.`, `.docx`, `PDF/PNG`) ข้อเสนอแนะย่อยคือควรใช้ YAML folded block (`>-`) และกระชับคำลงเล็กน้อยเพื่อลด metadata token ที่โหลดทุกครั้ง
2. **ตำแหน่งที่ตั้งและการพกพา — วางผิดตำแหน่ง (Medium-High Issue):** การวางสกิลไว้ใน `SPVC_Document/spvc-project-doc/` ทำให้เครื่องมือที่ใช้ซ้ำได้ (Reusable Skill) ปะปนกับไฟล์ผลลัพธ์เฉพาะโปรเจค (`output/` ~16.4 MB, `user_inputs/`, และ lockfile `~$...docx`) **แนวทางมาตรฐานของ Antigravity (Priority #1)** คือวางไว้ที่ `.agents/skills/spvc-project-doc/` ซึ่งค้นพบได้อัตโนมัติโดยไม่ต้องมี `.agents/skills.json` แยก และแยกจากไฟล์ผลลัพธ์ของโปรเจคได้ขาด
3. **โครงสร้างภายในและการแพ็กเกจ — โครงสร้างโฟลเดอร์ดี แต่มีจุดรั่ว 3 จุด:**
   - **Relative CLI Paths ผูกกับ Working Directory:** ใน [SKILL.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/SKILL.md#L57-L75) เรียก `python scripts/generate_spvc_docx.py ...` ซึ่งจะพังทันทีหากเอเจนต์รันจาก Root ของ Workspace โดยไม่ปรับ path
   - **การอ้างอิงไฟล์นอกสกิล & Sidecar ที่ไม่ถูกผนวก:** อ้างอิง `SPVC_Doucment.txt` และ `OVEC PDF` ที่อยู่นอกโฟลเดอร์สกิล ขณะที่ `user_inputs/` (`apply_user_inputs.py` 796 บรรทัด) ซึ่งเป็นเครื่องมือเก็บข้อมูลจริงจากนักศึกษาถูกปล่อยอยู่นอกสกิลโดยไม่ถูกกล่าวถึงใน `SKILL.md`
   - **ไฟล์ตัวอย่าง "Minimal" หนักเกินจริง:** [examples/minimal_project_config.yaml](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/examples/minimal_project_config.yaml) (`28,162 B / 341 L`) มีขนาด **ใหญ่กว่า** แม่แบบเต็ม [resources/document_schema.yaml](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/resources/document_schema.yaml) (`27,825 B / 373 L`)

---

## 3. การวิเคราะห์ลำดับการทำงานปัจจุบัน (Workflow Audit)

### 3.1 แผนภาพลำดับการทำงานปัจจุบัน (6-Step v1.2 Workflow & Feedback Loops)

```mermaid
flowchart TD
    UI["Sidecar นอกสกิล: SPVC_Document/user_inputs/ (apply_user_inputs.py - ไม่เชื่อมใน SKILL.md)"] -. "Manual patch แยกต่างหาก" .-> S3

    S1["Step 1: รับข้อมูลและยืนยัน Settings v1.2 (ไม่มีฟอร์ม/ไม่มี Gate ล็อกขอบเขต)"] --> S2
    S2["Step 2: อ่าน References ทั้ง 2 ไฟล์ (~9.9k Mid tokens)"] --> S3
    S3["Step 3: เขียน Monolithic project.yaml (~147 KB / 36.5k output tokens)"] --> G3{"Gate 3: yaml.safe_load() (ตรวจแค่ Syntax!)"}
    G3 -- "Syntax ผิด" --> S3
    G3 -- "YAML OK" --> S4

    S4["Step 4: generate_spvc_docx.py (Sandbox-Safe, สร้าง .docx)"] --> S5
    S5["Step 5: export_and_render_pdf.py --update-docx (UNSANDBOXED MS Word COM 2-Pass + PDF + PNG scale=2.0)"] --> S6
    S6["Step 6: validate_spvc_docx.py --pdf (Sandbox-Safe OOXML + PDF Checks)"] --> G6{"Gate 6: 0 Errors?"}
    G6 -- "มี Error" --> S3
    G6 -- "0 Errors" --> QA

    QA["Post-Render Visual QA: เปิดอ่าน PNG 57-63 หน้าเทียบ Checklist 8 ข้อ (~88k-247k Vision tokens!)"] --> GQA{"หน้าสวยครบทุกข้อ? (split_at_rows / page_break)"}
    GQA -- "พบปัญหาจัดหน้า/ตารางล้น (วนแก้ YAML ด้วยมือ)" --> S3
    GQA -- "ผ่านทั้งหมด" --> DONE["ส่งมอบ report.docx + report.pdf"]
```

### 3.2 ตารางวิเคราะห์รายขั้นตอน (v1.2 ปัจจุบัน)

| ขั้นตอน (`SKILL.md`) | สิ่งที่ทำจริง | สภาพแวดล้อม | Gate / เงื่อนไขผ่าน | ปัญหาและจุดคอขวดหลัก |
|---|---|---|---|---|
| **Step 1** (`L39–43`) | ถามระดับ (ปวช./ปวส.), ค่า v1.2 settings และข้อมูลภาคสนาม | สนทนา | **ไม่มี Gate** | ไม่มีไฟล์ intake มาตรฐาน ไม่มีการยืนยันโครงร่าง/รูปภาพก่อนลงมือเขียนทั้งเล่ม |
| **Step 2** (`L45–47`) | อ่าน `spvc_structure_and_rubric.md` และ `spvc_formatting_rules.md` | Agent Context | **ไม่มี** | กฎสำคัญซ้ำซ้อนกับ `SKILL.md` 4–5 จุด ทำให้โหลดข้อมูลซ้ำ |
| **Step 3** (`L49–53`) | คัดลอก `document_schema.yaml` และเขียน `project.yaml` ครบ 5 บทในไฟล์เดียว | Agent Output | `yaml.safe_load()` เท่านั้น | **Gate อ่อนเกินไป:** ไม่ตรวจ key, จำนวนคอลัมน์, ผลรวมความกว้างตาราง, `split_at_rows`, ไฟล์รูปที่มีอยู่จริง หรือเลขตาราง/ภาพที่อ้างในเนื้อหา |
| **Step 4** (`L55–58`) | รัน `generate_spvc_docx.py --input ... --output ...` | Sandbox-Safe | Exit code `0` | ข้าม `block.type` ที่ไม่รู้จักแบบเงียบ (แค่ `[WARN]`), ใส่กล่องแดงแทนที่จะ fail-fast เมื่อรูปหาย |
| **Step 5** (`L60–69`) *(สลับมาจาก Step 6 ใน v1.1)* | รัน `export_and_render_pdf.py --update-docx` (Word COM 2-pass + ล็อกสไตล์ TOC + PDF + PNG) | **ต้อง `BypassSandbox: true`** | PDF & PNG ถูกสร้าง | ผูก Word COM เข้ากับการเรนเดอร์ PNG ในคำสั่งเดียว (ไม่มี `--export-only`), ไม่มีโหมด Fallback กรณีไม่มี MS Word/ไม่ใช่ Windows, สร้าง `render_summary.json` ยาว 350 บรรทัด |
| **Step 6** (`L71–76`) *(ย้ายมาหลัง COM ใน v1.2)* | รัน `validate_spvc_docx.py --input ... --pdf ...` | Sandbox-Safe | `0 errors` (`[...]` = Warning) | **ปรับปรุงดีขึ้นมากใน v1.2** ที่เพิ่ม `--pdf` แต่ยังมี Blind Spot ในตัวตรวจ (เช่น พังกับนักศึกษาทำเดี่ยว `"ผู้จัดทำ"`, ไม่ตรวจ `No Spacing` ในเซลล์ตาราง, จับ `[ออนไลน์]` เป็น placeholder) |
| **Visual QA** (`L80–91`) | เอเจนต์เปิดภาพ `page_001..N.png` ตรวจเทียบ Checklist 8 ข้อ | Vision LLM | ตรวจด้วยสายตาเอเจนต์ | **หลุมดำผลาญ Token อันดับ 1:** ไม่มี Contact Sheet, ไม่มี Diff เฉพาะหน้าที่เปลี่ยน, และต้องวนแก้ `split_at_rows`/`page_break_before` แบบลองผิดลองถูก |

### 3.3 จุดคอขวดและข้อบกพร่องเชิงประจักษ์ที่ตรวจพบ

1. **Gate ขั้นที่ 3 อ่อนเกินไป (Syntax-Only Validation):**
   [SKILL.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/SKILL.md#L52) ตรวจเพียง `yaml.safe_load` ไม่ตรวจว่า `len(row) == len(headers)`, `sum(col_widths) <= 5.77`, `sum(split_at_rows) <= len(rows)`, ไฟล์ภาพใน `image_path` มีอยู่จริงหรือไม่, หรือการอ้างอิง `ตารางที่ X` / `ภาพที่ Y` ในเนื้อหาตรงกับลำดับจริงหรือไม่ ทำให้ความผิดพลาดหลุดไปโผล่หลังรัน Word COM แล้ว
2. **วงจรปิงปองการจัดหน้า (`split_at_rows` & `page_break_before`):**
   การตัดตารางข้ามหน้า (`ตารางที่ X (ต่อ)`) และการกันหัวข้อตกท้ายหน้า ต้องระบุจำนวนแถว `split_at_rows: [r1, r2]` และ `page_break_before: true` ด้วยมือในไฟล์ YAML ขนาด 147 KB (ในโปรเจคจริงมีการใช้ `split_at_rows` 6 ตาราง และ `page_break_before` 7 จุด) เมื่อแก้ข้อความเพียงย่อหน้าเดียว ตำแหน่งขึ้นหน้าใหม่จะขยับทั้งบท บังคับให้วนลูป แก้ YAML → สร้าง `.docx` → รัน Word COM → เรนเดอร์ PNG 57+ หน้าใหม่ทั้งหมด → ตรวจซ้ำ
3. **ข้อบกพร่องการจัดหน้าจริงในไฟล์ผลลัพธ์ที่ผ่าน OOXML `0 errors`:**
   แม้ [validation_report.json](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/output/verification/validation_report.json#L3-L5) (รันจากผลลัพธ์ v1.1) จะรายงาน `"passed": true, "error_count": 0` แต่จากการตรวจสอบไฟล์ภาพ 57 หน้าจริงใน `SPVC_Document/output/verification/pages/` พบข้อบกพร่องชัดเจน 4 จุด:
   - **หน้าว่าง 100% (`page_012.png`, 8,675 bytes):** หน้า `ญ` ระหว่างสารบัญ (`page_011.png`) กับสารบัญตาราง (`page_013.png`) ว่างเปล่าทั้งหน้าเหลือแค่เลขหน้า `ญ` *(v1.2 แก้ในโค้ด `build_toc` แล้วด้วย `compact_prev_break=True` แต่ยังไม่ได้สร้างผลลัพธ์ใหม่)*
   - **บรรทัดตกค้าง 1 บรรทัดหน้าสุดท้าย (`page_057.png`, 19,447 bytes):** ประวัติผู้จัดทำล้นจาก `page_056.png` มาหน้า 43 เพียงแถวเดียว (`ช่องทางติดต่อ`) ขัดต่อคู่มือ สอศ. หน้า 79 ข้อ 5
   - **หน้าโหรงเหรง (Sparse Pages):** `page_020.png` (35,455 bytes, มีแค่ 3 บรรทัด) และ `page_035.png` (78,667 bytes, มีแค่ 5 บรรทัดของหัวข้อ 3.6 แล้วโล่ง 80% เพราะตารางที่ 5 ถูกบังคับ `page_break_before: true`)
   - **หน้าอนุมัติเบียดชิด (`page_003.png`):** ไม่มีบรรทัดว่างคั่นระหว่างตารางลายเซ็นผู้อนุมัติกับวันที่อนุมัติ
4. **ขาด HITL Checkpoints และ Sidecar `user_inputs/` เกิดอาการ Drift:**
   เนื่องจากสกิลไม่มีระบบรับข้อมูลจริงจากนักศึกษาแบบในตัว โปรเจค `CollegeFinanceGodApp` จึงต้องสร้างชุด `SPVC_Document/user_inputs/` ขึ้นมาเอง ซึ่งเกิดความคลาดเคลื่อนแล้ว 3 จุด:
   - [README_วิธีกรอกข้อมูล.txt](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/user_inputs/README_%E0%B8%A7%E0%B8%B4%E0%B8%98%E0%B8%B5%E0%B8%81%E0%B8%A3%E0%B8%AD%E0%B8%81%E0%B8%82%E0%B9%89%E0%B8%AD%E0%B8%A1%E0%B8%B9%E0%B8%A5.txt#L71) สอนรัน `generate_spvc_docx.py <yaml> <docx>` แบบ positional arguments ซึ่ง **พังทันที** เพราะสคริปต์บังคับใช้ `--input` / `--output`
   - [02_ผลแบบสอบถามและIOC.txt](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/user_inputs/02_%E0%B8%9C%E0%B8%A5%E0%B9%81%E0%B8%9A%E0%B8%9A%E0%B8%AA%E0%B8%AD%E0%B8%9A%E0%B8%96%E0%B8%B2%E0%B8%A1%E0%B9%81%E0%B8%A5%E0%B8%B0IOC.txt#L23-L71) กำหนดข้อคำถามความพึงพอใจ **16 ข้อ** (4 ด้าน × 4 ข้อ) แต่ใน [college_finance_project.yaml](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/output/college_finance_project.yaml) ณ Snapshot `18:47` (`147,406 B / 794 L`, `L740–749`) ภาคผนวก ข มีเพียง **10 ข้อ** *(หมายเหตุ: ภายหลังเวลา `18:53` มีเซสชันภายนอกปรับ `college_finance_project.yaml` เป็น `151,789 B / 802 L` เพื่อซิงก์ภาคผนวก ข เป็น 16 ข้อที่ `L755–785` แล้ว แต่ไฟล์ `.docx`/`.pdf` ผลลัพธ์จาก `16:05` ยังไม่ได้สร้างใหม่ จึงยังแสดงปัญหา Drift ที่เกิดขึ้นได้ง่ายเมื่อ `user_inputs/` แยกอยู่นอกสกิล)*
   - [02_author_photos/วางไฟล์อะไรที่นี่.txt](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/user_inputs/images/02_author_photos/%E0%B8%A7%E0%B8%B2%E0%B8%87%E0%B9%84%E0%B8%9F%E0%B8%A5%E0%B9%8C%E0%B8%AD%E0%B8%B0%E0%B9%84%E0%B8%A3%E0%B8%97%E0%B8%B5%E0%B9%88%E0%B8%99%E0%B8%B5%E0%B9%88.txt#L4-L11) ให้นักศึกษาวางรูป `author1.png`/`author2.png` แต่ `document_schema.yaml` และ `generate_spvc_docx.py` **ยังไม่รองรับการใส่รูปผู้จัดทำ**
5. **การผูกขาดกับ Windows MS Word COM และไฟล์ Lock ค้าง:**
   Step 5 พึ่งพา `win32com` + Microsoft Word บน Windows เท่านั้น (ไม่มีเอกสารหรือสคริปต์ fallback ด้วย LibreOffice headless) และขณะตรวจสอบพบไฟล์ lock `SPVC_Document/output/~$VC_Project_Report_CollegeFinanceGodApp.docx` ค้างอยู่ในโฟลเดอร์ ซึ่งอาจทำให้การสั่ง Word COM เปิดไฟล์ซ้ำติดขัดได้

---

## 4. การประเมินคุณภาพเนื้อหาและความครบถ้วนตามมาตรฐาน SPVC/OVEC (Content & Compliance Audit)

ประเมินเทียบกับเอกสารมาตรฐานต้นฉบับ [4. คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ.pdf](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/4.%20%E0%B8%84%E0%B8%B9%E0%B9%88%E0%B8%A1%E0%B8%B7%E0%B8%AD%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%88%E0%B8%B1%E0%B8%94%E0%B9%82%E0%B8%84%E0%B8%A3%E0%B8%87%E0%B8%87%E0%B8%B2%E0%B8%99%E0%B8%9E%E0%B8%B1%E0%B8%92%E0%B8%99%E0%B8%B2%E0%B8%AA%E0%B8%A1%E0%B8%A3%E0%B8%A3%E0%B8%96%E0%B8%99%E0%B8%B0%E0%B8%A7%E0%B8%B4%E0%B8%8A%E0%B8%B2%E0%B8%8A%E0%B8%B5%E0%B8%9E.pdf) (หน้า 57–85) และโครงสร้าง SPVC ใน [SPVC_Doucment.txt](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/SPVC_Doucment.txt)

### 4.1 ตารางคะแนนความครอบคลุมตามมาตรฐาน SPVC / OVEC (Compliance Scorecard)

| องค์ประกอบตามมาตรฐาน SPVC / สอศ. | สถานะปัจจุบัน (v1.2) | คะแนน | รายละเอียดสิ่งที่ทำได้ดี vs ช่องว่างที่พบ |
|---|---|---:|---|
| **ส่วนหน้า (Front Matter)** ปกนอก, ปกใน, หน้าอนุมัติ (`ก`), บทคัดย่อไทย/อังกฤษ, กิตติกรรมประกาศ, สารบัญ/ตาราง/ภาพ (`ก ข ค`) | ครอบคลุมสูง | **9/10** | ทำได้ดีมากในเรื่อง `thaiLetters`, Dot Leaders, `สารบัญ (ต่อ)`, ล็อกสไตล์ `toc 1..3`; **ช่องว่าง:** ไม่มีตัวบังคับความพอดี 1 หน้าเมื่อมีผู้จัดทำ 3+ คน หรือกรรมการ 4+ ท่าน และ validator ผูกติดคำว่า `"คณะผู้จัดทำ"` (พังกับนักศึกษาทำเดี่ยว) |
| **เนื้อหา 5 บท ปวส. (`1.1`–`5.3`)** | ครอบคลุมสูง | **9/10** | ตรงตาม `SPVC_Doucment.txt` ครบทุกหัวข้อ (`1.1`–`5.3`), รองรับ `in_toc: false` กันประโยคนำหลุดเข้าสารบัญ, มี Honest Placeholder Policy ชัดเจน และระบุเกณฑ์ Likert ของ Best & Kahn vs บุญชม ศรีสะอาด ได้ถูกต้อง |
| **รูปแบบตัวอักษรและระยะขอบ** | ดีมาก | **9/10** | `TH Sarabun New 16 pt` ครบ 4 ช่อง XML + `w:szCs` + `w:bCs`, ระยะขอบ 1.5/1.5/1.0/1.0 นิ้ว, ระยะเปิดบท 2.0 นิ้ว, `No Spacing`, `thaiDistribute`, และ `pythainlp` ZWSP (แต่ ZWSP ดันไปแทรกใน `[กรอกข้อมูลจริง:...]` ด้วย) |
| **ตารางและภาพประกอบ** | ดี (มีข้อจำกัด) | **7.5/10** | v1.2 เพิ่ม `orientation: "landscape"`, `summary_rows`, `compact: true`, `\n` ในเซลล์ และ dynamic caption indent; **ช่องว่าง:** **ไม่มี `colspan`/`rowspan`** (ทำตาราง Gantt 18 สัปดาห์และหัวตาราง Likert 5-4-3-2-1 แบบผสานเซลล์ไม่ได้), `academic_double` ใส่เส้นคู่ท้ายตารางทุกชิ้นที่ตัดข้ามหน้า (ขัด สอศ. หน้า 81 ข้อ 6), และไม่มีคำแนะนำเรื่อง DPI/การสร้างไดอะแกรม |
| **สมการสถิติ (OMML), โค้ด/SQL, รายการซ้อน & จัดรูปแบบในบรรทัด** | **ขาดหายทั้งหมด** | **2/10** | Schema มีแค่ 6 บล็อก (`paragraph`, `subheading`, `list`, `quote`, `table`, `figure`) **ไม่มี `equation`** (ทำให้บทที่ 3.6 ในรายงานจริงข้ามสูตร $P, \bar{x}, S.D., IOC$ ไปหมด!), **ไม่มี `code` block**, **ไม่มี Nested List 6 ระดับ** ตาม สอศ. หน้า 80, และรองรับแค่ `**bold**` (ไม่มี `*italic*`, `^sup^`, `~sub~`) |
| **การอ้างอิงในเนื้อหาและบรรณานุกรม** | ปานกลาง | **6/10** | v1.2 แก้การจัดชิดซ้าย (`bibliography_alignment: "left"`) กันช่องว่างฉีกแล้ว; **ช่องว่าง:** **ไม่เรียงลำดับบรรณานุกรมอัตโนมัติ** (ไทย ก–ฮ / อังกฤษ A–Z), ไม่ตรวจความสอดคล้อง 1-ต่อ-1 ระหว่าง `(ผู้แต่ง. พ.ศ. : หน้า)` กับท้ายเล่ม (รายงานจริงมี `(Best & Kahn)` ขาดปี/หน้า และปนรูปแบบ APA กับ สอศ.), และเลข `ตารางที่ X`/`ภาพที่ Y` ในเนื้อหาต้องแก้ด้วยมือ |
| **ภาคผนวกและประวัติผู้จัดทำ** | ปานกลาง-ดี | **7/10** | รองรับภาคผนวก ก, ข, ค และตารางประวัติผู้จัดทำ; **ช่องว่าง:** ไม่มี `photo_path` สำหรับรูปนักศึกษา และไม่มีตัวกันประวัติผู้จัดทำล้น 1 บรรทัดข้ามหน้า (`page_057.png`) |
| **เอกสารบังคับร่วม & ระดับ ปวช.** (แบบเสนอโครงงานฯ, คู่มือการใช้งาน, โครงร่าง ปวช.) | **มีแค่คำอธิบาย ไม่มีสคริปต์/Schema** | **2/10** | `spvc_structure_and_rubric.md` อธิบายไว้ดี แต่ **ไม่มี `document_mode` / Schema / Template** สำหรับ (1) **คู่มือการใช้งาน** (ครึ่งหนึ่งของเกณฑ์ข้อ 3.3 = 15 คะแนน!), (2) **แบบเสนอโครงงานฯ** (10 หัวข้อ หน้า 76–77), และ (3) โครงร่าง **ปวช.** แบบย่อ (หน้า 78) |

### 4.2 ตาราง Spec-vs-Code Drift และการเทียบสถานะ v1.1 → v1.2

| # | ประเด็นที่ตรวจพบ | พิกัดไฟล์และบรรทัด (Live v1.2) | สถานะปัจจุบัน | รายละเอียดข้อเท็จจริง |
|---|---|---|---|---|
| 1 | **ขนาดจุดหัวข้อย่อย (`•`)** | `SKILL.md:28`, `spvc_formatting_rules.md:52`, `generate_spvc_docx.py:1831` | **แก้แล้วใน v1.2** | เดิม v1.1 เรนเดอร์ `body_sz + 2` (18 pt) ขัดกับเอกสาร; ปัจจุบัน v1.2 ใช้ `self.body_sz` (16 pt bold) ตรงกันแล้ว |
| 2 | **กลไกฟิลด์ LOT / LOF & ระยะบรรทัด TOC 21 pt** | `spvc_formatting_rules.md:67,124,127`, `generate_spvc_docx.py:1605-1640` | **แก้แล้วใน v1.2** | เอกสาร v1.2 อัปเดตเป็น `TOC \h \z \t "SPVC Table Caption,1"` และระบุ exact `21 pt` ตรงกับโค้ดแล้ว |
| 3 | **ฟีเจอร์ v1.2 ที่เคยเป็น Dead Code 7 จุด** | `generate_spvc_docx.py:48-52,64-108,168,375,1065,1960,2092,2211` | **แก้แล้ว 6/7 จุด (เหลือ 1)** | Landscape, `SUMMARY_ROW_PREFIXES`, `_measure_caption_prefix_in`, `bibliography_alignment` ถูกต่อสายใช้งานจริงแล้วในเวอร์ชัน 2,362 บรรทัด; เหลือเพียง `MAX_LANDSCAPE_CONTENT_WIDTH_DXA` (`L49`) ที่ยังไม่ได้ใช้ (count=1) และ Docstring `L3, L6` ยังระบุ `(v1.1)` |
| 4 | **`(ถ้ามี)` ในหัวข้อ Example & Schema** | `document_schema.yaml:179`, `minimal_project_config.yaml` | **แก้แล้วใน v1.2** | ลบ `(ถ้ามี)` ออกจากหัวข้อ `1.3` ในทั้งสองไฟล์แล้ว ทำให้ไม่ตกเกณฑ์ `DRAFT_MARKER_RE` ของ `validate_spvc_docx.py:90` (เหลือเฉพาะในเนื้อหาตัวอย่าง `document_schema.yaml:289` ซึ่งไม่ใช่ Heading) |
| 5 | **ความขัดแย้งภายในไฟล์เรื่องการจัดแนวบรรณานุกรม** | `spvc_formatting_rules.md:51` vs `L74, L88, L191` | **ยังค้างอยู่ใน v1.2** | ตาราง §3 (`L51`) ยังเขียนว่า `bibliography` ใช้ `thaiDistribute / JUSTIFY` ขัดกับ §4 (`L74, L88`) และ §11 (`L191`) ที่เปลี่ยนเป็น `LEFT` |
| 6 | **เส้นปิดท้ายตารางแบบ `academic_double` เมื่อตัดข้ามหน้า** | `generate_spvc_docx.py:560-594, 2041` vs คู่มือ สอศ. หน้า 81 ข้อ 6 | **ยังค้างอยู่ใน v1.2** | `set_table_academic_borders` ใส่เส้นคู่ (`double`) ด้านล่างให้ **ทุกชิ้น** ที่ถูก `split_at_rows` ทั้งที่ สอศ. หน้า 81 ข้อ 6 บังคับว่าชิ้นที่ไม่ใช่ชิ้นสุดท้ายต้องเป็น **เส้นเดี่ยว 1 เส้น** |
| 7 | **ขอบเขตระยะเปิดหน้า 2.0 นิ้ว (Top Spacer)** | `spvc_formatting_rules.md:25-27`, `validate_spvc_docx.py:88` vs `generate_spvc_docx.py` (`build_abstract`, `build_ack`, `build_toc`) | **ยังค้างอยู่ใน v1.2** | เอกสารและตัวตรวจกำหนด `2.0 in` เฉพาะบทที่ 1–5, บรรณานุกรม, ภาคผนวก, ประวัติ แต่ตัวสร้างใส่ `2.0 in` ให้ส่วนหน้าทั้งหมด (บทคัดย่อ, กิตติกรรมประกาศ, สารบัญ) ด้วย |
| 8 | **ขนาดฟอนต์และระยะขอบหน้าอนุมัติไม่ตรงเอกสาร** | `spvc_formatting_rules.md:51,119` vs `generate_spvc_docx.py:1299-1415` | **ยังค้างอยู่ใน v1.2** | หน้าอนุมัติแอบลดขนาดฟอนต์ข้อมูลเหลือ `15 pt` และลายเซ็น `14.0–14.5 pt` โดยไม่ได้ระบุไว้ใน `spvc_formatting_rules.md` |
| 9 | **ชื่อไฟล์สะกดผิด `SPVC_Doucment.txt` แพร่กระจาย** | `SKILL.md:8,41`, `spvc_formatting_rules.md:134`, `spvc_structure_and_rubric.md:3,40,43`, `document_schema.yaml` | **ยังค้างอยู่ใน v1.2** | สืบทอดคำสะกดผิด `Doucment` ฝังอยู่ในเอกสารอ้างอิงทั้ง 4 ไฟล์ |
| 10 | **ผลลัพธ์ `output/` ยังเป็น v1.1 (Stale)** | `output/SPVC_Project_Report_CollegeFinanceGodApp.docx` (`16:05`), `validation_report.json` (`16:09`), `pages/` (57 PNGs) | **ยังไม่รีเจนด้วย v1.2** | ไฟล์ผลลัพธ์บนดิสก์ยังค้างข้อบกพร่อง v1.1 (`page_012.png` ว่าง, `page_057.png` ล้น 1 บรรทัด, `update_fields_on_open: false`) |

---

## 5. การวิเคราะห์การใช้ Token และคุณภาพวิศวกรรมของสคริปต์ (Token Efficiency & Script Engineering Audit)

### 5.1 ตารางวัดขนาดและประมาณการ Token รายไฟล์ (Live v1.2 + Benchmark จริง)

**หมายเหตุสภาพแวดล้อมและสูตรคำนวณ:** เครื่องปัจจุบันไม่ได้ติดตั้ง `tiktoken` (แต่มี `yaml`, `docx`, `lxml`, `PIL`, `pythainlp`, `pypdfium2`, `win32com` ครบ) จึงคำนวณจากจำนวนอักขระ UTF-8 จริง (`ASC` = ASCII `<128`, `TH` = อักษรไทย `U+0E00..U+0E7F`, `OTH` = Unicode อื่นๆ) ด้วยสูตรโปร่งใส 3 ระดับ:
- **Low** (Tokenizer ยุคใหม่รองรับไทยดี เช่น Gemini 2.5/3, `o200k`): `ASC/4.0 + TH/2.0 + OTH/2.0`
- **Mid (ค่าฐานหลัก)** (ค่าเฉลี่ย BPE/SentencePiece ข้ามโมเดล เช่น Claude 3.5/4): `ASC/4.0 + TH/1.35 + OTH/1.5` *(~0.74 tok/อักษรไทย)*
- **High** (BPE เน้นอังกฤษ เช่น `cl100k_base`): `ASC/3.8 + TH*1.15 + OTH*1.0`

| ไฟล์ (ภายใต้ `SPVC_Document/`) | Bytes | บรรทัด | Chars | ไทย (`TH`) | ASCII (`ASC`) | อื่นๆ (`OTH`) | ประมาณการ Token (Low / **Mid** / High) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `spvc-project-doc/SKILL.md` *(v1.1: 2,553 Mid)* | 18,004 | 141 | 16,782 | 576 | 16,170 | 36 | 4,348 / **4,493** / 4,954 |
| `spvc-project-doc/references/spvc_formatting_rules.md` *(v1.1: 4,565)* | 23,753 | 211 | 21,089 | 1,273 | 19,755 | 61 | 5,606 / **5,922** / 6,724 |
| `spvc-project-doc/references/spvc_structure_and_rubric.md` *(v1.1: 3,857)* | 16,154 | 105 | 12,020 | 2,022 | 9,953 | 45 | 3,522 / **4,016** / 4,990 |
| `spvc-project-doc/resources/document_schema.yaml` *(v1.1: 6,508)* | 27,825 | 373 | 18,375 | 4,722 | 13,650 | 3 | 5,775 / **6,912** / 9,025 |
| `spvc-project-doc/examples/minimal_project_config.yaml` *(v1.1: 6,932)* | 28,162 | 341 | 14,962 | 6,600 | 8,362 | 0 | 5,390 / **6,979** / 9,791 |
| *รวมกลุ่ม Docs + Schema + Example (5 ไฟล์, v1.2)* | *113,898* | *1,171* | *83,228* | *15,193* | *67,890* | *145* | *24,641 / **28,322** / 35,484* |
| `spvc-project-doc/scripts/generate_spvc_docx.py` | 102,241 | 2,362 | 99,396 | 1,417 | 97,973 | 6 | 25,205 / **25,547** / 27,418 |
| `spvc-project-doc/scripts/validate_spvc_docx.py` | 56,414 | 1,235 | 55,634 | 369 | 55,244 | 21 | 14,006 / **14,098** / 14,983 |
| `spvc-project-doc/scripts/export_and_render_pdf.py` | 24,467 | 610 | 24,467 | 0 | 24,467 | 0 | 6,117 / **6,117** / 6,439 |
| *รวมกลุ่ม Scripts (3 ไฟล์, v1.2)* | *183,122* | *4,207* | *179,497* | *1,786* | *177,684* | *27* | *45,328 / **45,762** / 48,840* |
| **รวมสกิลทั้ง 8 ไฟล์ (v1.2 Live)** | **297,020** | **5,378** | **262,725** | **16,979** | **245,574** | **172** | **69,969 / 74,084 / 84,324** |
| *Benchmark: `output/college_finance_project.yaml` (18:47 baseline; 18:53 external edit: 151,789 B / 802 L)* | *147,406* | *794* | *73,697* | *36,796* | *36,839* | *62* | *27,639 / **36,507** / 52,072* |
| *Benchmark: `output/verification/validation_report.json`* | *5,107* | *99* | *3,423* | *837* | *2,581* | *5* | *1,066 / **1,269** / 1,647* |
| *Benchmark: `output/verification/pages/render_summary.json`* | *11,787* | *350* | *11,438* | *0* | *11,438* | *0* | *2,860 / **2,860** / 3,010* |
| *Benchmark: `output/verification/pages/*.png` (57 หน้า on-disk / 63 หน้าเพดาน)* | *10.56 MB (57 น.)* | *—* | *1072×1516 px/หน้า* | *—* | *—* | *—* | **58,824 – 123,519 vision tok/รอบ** *(57 น.)* / **65,016 – 136,521** *(63 น.)* |

### 5.2 การกระจายการใช้ Token ตลอดวงจรการสร้างรายงาน 1 เล่ม (End-to-End Lifecycle)

อ้างอิงจากโปรเจคจริง `CollegeFinanceGodApp` (5 บท, 23 หัวข้อ, 39 ย่อหน้า, 14 รายการ, 17 หัวข้อย่อย, 11 ตาราง, 6 ภาพ, 15 บรรณานุกรม, 3 ภาคผนวก → **57–63 หน้า**):

| ระยะการทำงาน (Lifecycle Phase) | Token โดยประมาณ (v1.2 ปัจจุบัน) | สัดส่วน | สาเหตุการสิ้นเปลืองหลัก |
|---|---:|---:|---|
| 1. Cold Start (Frontmatter ใน System Prompt) | ~115 | <0.1% | อยู่ในเกณฑ์ดี (433 ตัวอักษร) |
| 2. อ่าน `SKILL.md` + References + Schema (+ Example) | **21,343 – 28,322** | ~8–14% | **แย่ลงใน v1.2 (+3,907 tok จาก v1.1!)** เพราะเขียนกฎเดิมซ้ำซ้อนข้าม 5 ไฟล์ + `minimal_project_config.yaml` ใหญ่กว่า Schema |
| 3. เขียนไฟล์ `project.yaml` ครบ 5 บท (Output Tokens) | **~36,507 output** | ~10–24% | Monolithic 147 KB / 794 บรรทัด; ~15% เป็น syntax YAML ซ้ำซาก (`- type: "paragraph"`), ค่า `settings` ที่ซ้ำ `DEFAULT_SETTINGS`, และตารางมาตรฐานที่ควร scaffold ให้ |
| 4. รอบ Build / Validate / แก้บั๊กและจัดหน้า (`edit` loops) | **5,000 – 40,000** | ~3–11% | การอ่านแก้ YAML 147 KB ต้องแบ่ง `read_file` ถึง **4 รอบ** (ติดเพดาน 46 KB/ครั้ง); หากต้องเปิดอ่านสคริปต์เพื่อดีบัก 1 ไฟล์กินทันที 14k–25.5k tokens |
| 5. Word COM + PNG Render + Visual QA (1.5–2 รอบ) | **88,000 – 247,000+ vision** *(+2,860 `render_summary.json`)* | **~58–70%** | **จุดผลาญ Token สูงสุด:** `scale=2.0` ได้ภาพ `1072×1516 px` (~1,032 tok/หน้า Gemini high-res, ~1,105 tok/หน้า GPT-4o high-detail, ~2,167 tok/หน้า Claude `(W×H)/750`) และ `SKILL.md:82` สั่งตรวจ PNG โดยไม่มี Contact Sheet หรือการคัดเฉพาะหน้าที่เปลี่ยน |
| **รวมทั้งหมดต่อรายงาน 1 เล่ม (1.5–2 รอบ QA)** | **~151,000 – 352,000+ tokens** *(~154k–355k+ รวม JSON)* | **100%** | **Vision PNG + Monolithic YAML = >80% ของค่าใช้จ่ายทั้งหมด** |

### 5.3 เจาะลึก 4 จุดรั่วไหล Token ที่ใหญ่ที่สุด (Top Waste Hotspots)

1. **Vision QA เต็มความละเอียดครบทุกหน้า (60–75% ของทั้งงาน):** `export_and_render_pdf.py` ใช้ค่าเริ่มต้น `--scale 2.0` และไม่มี `--contact-sheet` หรือ `--changed-only` หากเอเจนต์เปิดดูครบ 57–63 หน้าซ้ำ 1.5–2 รอบเพื่อตรวจการขยับหน้า จะเสียถึง **88,000 – 247,000+ vision tokens** ทั้งที่กว่า 85% ของหน้าเป็นเนื้อหาปกติที่ตรวจทางโปรแกรมด้วย `pypdfium2` ได้
2. **Monolithic 147 KB YAML + การอ่านแก้ทีละ 46 KB:** ไฟล์เดียวอัดครบตั้งแต่ปกนอกถึงประวัติผู้จัดทำ (`794 บรรทัด / 147.4 KB`) ทำให้ทุกครั้งที่ต้องแก้ตารางหรือคำผิด เอเจนต์ต้องโหลดไฟล์ซ้ำหลายช่วง และเสี่ยงทำ YAML escape พังได้ง่ายกว่า Markdown
3. **การเขียนกฎซ้ำซ้อน 4–5 ที่ (Rule Duplication) ที่หนักขึ้นใน v1.2:** จากการนับคำสำคัญใน 5 ไฟล์เอกสาร (v1.1 baseline ก่อน v1.2 เพิ่มส่วน Lessons Learned): `ตารางที่` ซ้ำ 31 ครั้งครบ 5 ไฟล์, `No Spacing` 21 ครั้งใน 4 ไฟล์, `w:bCs` 25 ครั้งใน 3 ไฟล์, `page_break_before` 17 ครั้งครบ 5 ไฟล์, `thaiDistribute` 16 ครั้งใน 4 ไฟล์ และใน v1.2 `SKILL.md` ขยายเพิ่มอีก 42 บรรทัด (`+1,940 Mid tokens`) โดยนำกฎที่อยู่ใน `references/` มาสรุปซ้ำอีกรอบ
4. **JSON รายงานผลที่เยิ่นเย้อ (`render_summary.json` & `validation_report.json`):** `render_summary.json` ยาว **350 บรรทัด (2,860 tok)** เพราะพิมพ์ full path และขนาดพิกเซลซ้ำทุกหน้า และ `validation_report.json` ใช้ **1,269 tok** ทุกครั้งที่รันตรวจสอบ

### 5.4 การตรวจสอบคุณภาพวิศวกรรมของสคริปต์ทั้ง 3 ตัว (Script Engineering Audit — Live v1.2)

#### ก. [scripts/generate_spvc_docx.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py) (`2,362 บรรทัด`, 102.2 KB)

1. **ZWSP (`\u200b`) ปนเปื้อนใน `[กรอกข้อมูลจริง: ...]` ทำให้ `Ctrl+F` ใน Word พัง (`L119–145`):** `add_thai_zwsp()` แทรก `\u200b` เข้าไปในคำไทยภายในวงเล็บ placeholder ด้วย จากการตรวจใน `.docx` จริง พบ **310 จาก 1,220 `<w:t>` runs** มี `\u200b` รวมถึง `'[กรอก\u200bข้อมูลจริง: ภาคเรียน\u200bที่ 2]'` ทำให้นักศึกษาค้นหาคำว่า `กรอกข้อมูลจริง` ใน Word ไม่เจอ!
2. **YAML `null` แสดงผลเป็นคำว่า `"None"` (`L2020`):** `val = str(row_vals[c_idx])` แปลงค่าว่าง `null` ในเซลล์ตารางเป็นข้อความ `"None"` แทนที่จะเป็น `""` (รวมถึงจุด `str(...)` อื่นๆ ในหัวข้อ/รายการ/แหล่งที่มา)
3. **เส้นปิดท้ายตาราง `academic_double` ผิดกฎ สอศ. หน้า 81 (`L560–594`, `L2041`):** ใส่เส้นคู่ด้านล่างให้ทุกชิ้นของตารางที่แบ่งด้วย `split_at_rows` แทนที่จะใส่เส้นเดี่ยวในชิ้นกลางและเส้นคู่เฉพาะชิ้นสุดท้าย
4. **บรรณานุกรมไม่มี Auto-Sort และบั๊ก `prev_author` (`L2201–2260`):** ไม่เรียงลำดับตามพจนานุกรมราชบัณฑิตยสถาน (ไทย) / A–Z (อังกฤษ) ปล่อยให้ LLM เรียงเองซึ่งมักเรียงสระหน้า (`เ แ โ ไ ใ`) ผิด; การเทียบชื่อผู้แต่งซ้ำ `author == prev_author` พลาดเมื่อมีจุด/วรรคต่างกัน และหากมีรายการที่ `author` ว่างจะดึง `prev_author` ข้ามรายการมาแสดง `_______.` ผิดพลาด
5. **ความผิดพลาดเงียบใน `_compute_col_widths()` (`L1871+`):** ข้าม `col_widths_in` เงียบๆ เมื่อจำนวนคอลัมน์ไม่ตรง, นับสระบน/ล่างและวรรณยุกต์ไทย (`ิ ี ึ ื ุ ู ่ ้ ๊ ๋ ็ ์` ที่กว้าง 0) รวมถึงเครื่องหมาย `**` เป็นความกว้างเต็มตัวอักษร, และการปัดเศษ `round(..., 3)` แยกคอลัมน์อาจทำให้ผลรวมเกิน `5.77 in` เล็กน้อย
6. **Dead Code & Metadata ค้างจาก v1.1:** `MAX_LANDSCAPE_CONTENT_WIDTH_DXA` (`L49`) ไม่ถูกใช้งาน (count=1); Docstring `L3, L6` ยังเขียน `(v1.1)` / `Schema v1.1`; ไม่เตือนเมื่อใส่ key ผิดใน `settings`; รายการตัวเลข 3 หลัก (`100.`) ล้น tab `-0.25 in` (`L1826`)

#### ข. [scripts/validate_spvc_docx.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py) (`1,235 บรรทัด`, 56.3 KB — `validate_docx` ยาวถึง 687 บรรทัด)

1. **ฮาร์ดโค้ด `"คณะผู้จัดทำ"` ทำรายงานนักศึกษาทำเดี่ยวพัง (`L877–882`, `L931–932`):** เงื่อนไข `ack_has_signoff = "คณะผู้จัดทำ" in sec_full_text` บังคับ hard-fail เมื่อนักศึกษาทำเดี่ยวใช้ `sign_off: "ผู้จัดทำ"`
2. **การตรวจ `No Spacing` ไม่สมบูรณ์ (`L774–795`):** สแกนเฉพาะ `.//w:body/w:p` (ข้ามย่อหน้าทั้งหมดในตาราง `.//w:tbl//w:p`) และไม่ตรวจ `line="240" lineRule="auto"` ทำให้เนื้อหาที่เว้นบรรทัด 1.5x หรือ 2.0x ผ่านการตรวจโดยไม่มีแม้แต่ Warning
3. **การตรวจตารางแบบวนซ้ำหลอกตัวเอง (`L1072–1074`):** ตารางข้อมูลใดที่ลืมใส่ `<w:tblHeader/>` จะถูกข้ามว่าเป็นตารางจัดหน้า (layout table) ทำให้หลุดการตรวจเส้นขอบและ `cantSplit` ทั้งหมด
4. **`PLACEHOLDER_RE` กว้างเกินไป (`L89`, `L1157`):** Regex `\[[^\[\]\n]{2,120}\]` จับป้ายบรรณานุกรมออนไลน์มาตรฐาน สอศ. อย่าง `[ออนไลน์]` / `[Online]` ว่าเป็น Placeholder ที่ยังไม่ได้กรอก!
5. **จุดอ่อนและคอขวดประสิทธิภาพใน `validate_pdf()` (`L291`, `L331`, `L339–497`):**
   - ใช้ Pure-Python loop `sum(1 for v in pixels if v < 245)` (`L291`) วนลูป ~19 ล้านพิกเซล แทนที่จะใช้ C-level `body_crop.histogram()` (เร็วกว่า ~100 เท่า)
   - `toc_entry_re` (`L432`) จับเฉพาะรายการสารบัญบรรทัดเดียว (ชื่อหัวข้อภาษาไทยที่พับ 2 บรรทัดถูกข้ามทั้งหมด) และ `in_toc_block` (`L440–443`) ออกจากบล็อกเฉพาะเมื่อขึ้นต้นด้วย `"บทที่ 1"` หรือ `"1.1 "`
   - หากเครื่องไม่มีทั้ง `pypdfium2` และ `fitz` (`L331`) จะคืนค่า `status="PASS"` กับ `total_pages=0` แบบเงียบๆ!
   - `is_ch1 = first_text.startswith("บทที่ 1")` (`L871`) จะจับผิดเมื่อเจอ `"บทที่ 10"` และ `tbl_captions`/`cont_captions` (`L1095–1116`) นับแค่จำนวนโดยไม่ตรวจลำดับเลขหรือการรั่วของ `(ต่อ)` เข้าสารบัญตาราง

#### ค. [scripts/export_and_render_pdf.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/export_and_render_pdf.py) (`610 บรรทัด`, 24.5 KB)

1. **ไม่มี Flag `--export-only` (`L562–606`):** บังคับให้ Word COM (ซึ่งต้องรันนอก Sandbox) ทำงานติดกับการเรนเดอร์ PNG ด้วย `pypdfium2` (ซึ่งปลอดภัยใน Sandbox) ขัดหลัก Least-Privilege Execution
2. **ความทนทานและความปลอดภัยของ Word COM (`L396–480`):**
   - ไม่ตั้ง `word.AutomationSecurity = 3` (ปิด Macro อัตโนมัติขณะเปิดไฟล์)
   - ไม่มี Timeout Guard และไม่มีการตรวจสอบไฟล์ Lock ค้าง `~$*.docx` ก่อนเปิดไฟล์ (พบ `~$VC_Project_Report_CollegeFinanceGodApp.docx` ค้างอยู่จริงใน Workspace)
   - `_post_com_ooxml_hygiene()` (`L480`) รัน **หลังจาก** ส่งออก PDF (`L458`) ไปแล้ว ดังนั้นการซ่อม OOXML ใดๆ จะไม่สะท้อนใน PDF ที่เพิ่งส่งออก
   - ใช้ `except Exception: pass` กว้างเกินไปช่วง `L119–221` ทำให้ซ่อนความล้มเหลวของการล็อกสไตล์ใน COM
3. **ไม่มี Contact Sheet / Changed-Only Rendering (`L483–543`):** เรนเดอร์เต็มความละเอียด `scale=2.0` ทุกหน้าเสมอ และเขียน `render_summary.json` 350 บรรทัดทุกครั้ง *(จุดที่ดีใน v1.2: `L496–501` ล้าง `page_*.png` เก่าให้แล้วเมื่อเรนเดอร์เต็มชุด)*

---

## 6. แนวทางแก้ไขและสถาปัตยกรรมที่ดีกว่า (Proposed Better Architecture & Actionable Roadmap)

### 6.1 สถาปัตยกรรมใหม่: 5-Stage Gated Workflow

```mermaid
flowchart TD
    ST1["Stage 1: Native HITL Intake & Scope Lock (สร้าง intake.yaml + ฟอร์มไทย + ล็อกระดับ ปวช./ปวส./โหมดเอกสาร)"] --> G1{"HITL Gate 1: ผู้ใช้ยืนยันขอบเขต & โครงร่าง"}
    G1 -- "ปรับแก้" --> ST1
    G1 -- "อนุมัติ" --> ST2

    ST2["Stage 2: Modular Authoring (meta.yaml + chapters/ch01.md..ch05.md + figures/)"] --> G2{"HITL Gate 2: ตรวจโครงร่างและภาพประกอบ"}
    G2 -- "ปรับรูป/หัวข้อ" --> ST2
    G2 -- "ผ่าน" --> ST3

    ST3["Stage 3: Pre-Flight Lint -> Build -> Pre-COM OOXML Check (Sandbox-Safe ทั้งหมด)"] --> G3{"Gate 3: YAML/MD Lint + OOXML 0 Errors?"}
    G3 -- "แก้เฉพาะไฟล์บทที่ผิด" --> ST2
    G3 -- "0 Errors" --> ST4

    ST4["Stage 4: Split Word COM Export (--export-only นอก Sandbox) -> Sandbox PDF Gate + Contact-Sheet Render (--contact-sheet 2x2 --changed-only)"] --> G4{"Gate 4: Programmatic PDF Gate (0 Blank/Orphan/Overflow/Font Leak)"}
    G4 -- "Auto-flag หน้าที่มีปัญหา" --> ST2
    G4 -- "PDF Gate PASS" --> VQA

    VQA["Targeted Visual QA: ดูเฉพาะ Contact Sheets 3-4 แผ่น + หน้าที่ถูก Flag (~6k-14k Vision tokens)"] --> GVQA{"Visual QA ผ่าน?"}
    GVQA -- "แก้เฉพาะจุด + re-render --changed-only" --> ST2
    GVQA -- "ผ่านทั้งหมด" --> ST5

    ST5["Stage 5: Native Data Merge & Final Delivery (--merge-inputs คำนวณ Mean/S.D./IOC อัตโนมัติ + ส่งมอบ Report + User Manual)"]
```

### 6.2 เจาะลึก 6 การยกระดับทางสถาปัตยกรรม (Architectural Upgrades)

1. **Programmatic PDF Layout Gate + Contact-Sheet / Changed-Only Visual QA (ประหยัด ~93–94% Vision Tokens):**
   - ขยาย `validate_spvc_docx.py --pdf` ด้วย Bounding Boxes จาก `pypdfium2` ให้ตรวจจับอัตโนมัติ: (a) ปกนอก/ปกใน/หน้าอนุมัติ/บทคัดย่อต้องไม่เกิน 1 หน้า, (b) หัวข้อตกอยู่ล่างสุด 15% ของหน้า (Orphan Heading), (c) ตารางที่ข้ามหน้าโดยไม่มี `(ต่อ)`, (d) หน้าว่าง/หน้าโหรงเหรง (<5% ink ratio โดยใช้ `histogram()` เร็วขึ้น 100x), และ (e) ตรวจจับบรรทัด TOC พับ 2 บรรทัด
   - เพิ่ม Flag ใน `export_and_render_pdf.py`: `--export-only` (รัน Word COM นอก Sandbox เพียงอย่างเดียว), `--contact-sheet 2x2` (รวม 4 หน้า/ภาพ เหลือ 15 ภาพสำหรับ 57–60 หน้า หรือเลือกเฉพาะ Checkpoint 3–4 แผ่น), `--changed-only` (เทียบ SHA-256 bitmap เรนเดอร์เฉพาะหน้าที่ขยับ), และ `--summary-compact` (JSON 10 บรรทัด แทน 350 บรรทัด)
2. **Modular Multi-File Authoring (`meta.yaml` + `chapters/*.md` หรือ `!include` YAML):**
   - รองรับ `generate_spvc_docx.py --input project_dir/` ที่แยกข้อมูลเมตาไว้ใน `meta.yaml` และแยกแต่ละบทเป็นไฟล์ Markdown สะอาด (`chapters/ch01.md`..`ch05.md`: ใช้ `## 1.1`, `### 1.4.1`, Pipe Table, `![caption](fig.png)`, fenced ` ```sql ` code blocks, `$$ ... $$` equations) หรือแยกไฟล์ YAML ด้วย `!include`
   - ขจัดไฟล์ Monolith 147 KB, ลด Syntax YAML ซ้ำซ้อนลง ~15%, แก้ปัญหา `read_file` 4 รอบ, และปลดล็อกให้เขียนหรือรีวิวแต่ละบทแบบขนาน (Parallel) ได้
3. **Pre-Build Linter + Deterministic Auto-Pagination, Bib-Sort & Scaffolds:**
   - เพิ่ม `scripts/lint_spvc_input.py` (หรือ `--check-only`) ตรวจ Schema, ความกว้างคอลัมน์, `split_at_rows`, ไฟล์รูปและ DPI, `{{ref:tbl_...}}`/`{{ref:fig_...}}` cross-reference ก่อนสร้าง `.docx`
   - เพิ่ม `--init-scaffold --level pws|pwch --mode report|proposal|manual` สร้างโครง `1.1`–`5.3`, ตารางเกณฑ์ Likert (Best & Kahn หรือ บุญชม), และโครง Gantt 18 สัปดาห์อัตโนมัติโดยไม่ต้องให้ LLM พิมพ์ซ้ำ
   - เพิ่ม `split_at_rows: auto` (ประมาณความสูงแถวจาก Font Metrics หรือรับ Feedback จาก PDF pass แรก) และ `auto_sort: true` สำหรับเรียงบรรณานุกรมไทยตามพจนานุกรมราชบัณฑิตยสถาน + อังกฤษ A–Z พร้อม normalize ชื่อผู้แต่งซ้ำ
4. **Deduplicated Progressive-Disclosure Docs + Slim Schema & Minimal Example:**
   - กระชับ [SKILL.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/SKILL.md) จาก 141 บรรทัด (`4,493 Mid tok`) เหลือ **~65 บรรทัด (`~1,400 Mid tok`)** ให้เป็น Single Source of Truth เฉพาะ Workflow และตัวชี้ไป `references/` (ย้าย 11 Lessons Learned ไปไว้ใน `references/spvc_formatting_rules.md` ไม่เขียนซ้ำ 2 ที่)
   - ลดขนาด `document_schema.yaml` เหลือ ~120 บรรทัด (`~1,600 tok`) คู่กับ `--init-scaffold` และลด `minimal_project_config.yaml` จาก 341 บรรทัด (`6,979 tok`) เหลือ ~90 บรรทัด (`~1,500 tok`) ที่ทดสอบทุกฟีเจอร์ได้ครบจริง
   - แยก Proposal Form / User Manual / Rubric เป็นไฟล์อ้างอิงโหลดเฉพาะเมื่อจำเป็น
5. **Native HITL Intake (ผนวก `user_inputs/`) + Clean Packaging ใน `.agents/skills/`:**
   - ย้ายสกิลไปไว้ที่มาตรฐาน `.agents/skills/spvc-project-doc/` (ลบความจำเป็นของ `.agents/skills.json` ที่ชี้เข้าโฟลเดอร์งาน) และเพิ่มกฎใน `.gitignore` กัน `SPVC_Document/output/verification/pages/`, `~$*.docx`, และ `*.pdf`
   - ผนวกแนวคิด `user_inputs/apply_user_inputs.py` เข้ามาเป็นคำสั่งย่อยของสกิล (`--export-forms` / `--merge-inputs`) เพื่อให้ทุกโปรเจคใช้ระบบรับข้อมูลจริง + คำนวณ Mean/S.D./IOC อัตโนมัติได้ทันทีโดยไม่เกิด Drift
   - เปลี่ยนคำสั่ง CLI ใน `SKILL.md` ให้ใช้ `<skill-dir>/scripts/...` และแก้คำสะกดผิด `SPVC_Doucment.txt`
6. **Standards Completeness, Bug Cleanup & `pytest` Regression Suite:**
   - เติมฟีเจอร์ที่ขาดตามมาตรฐาน สอศ.: `document_mode` (`pws_research`, `pwch_report`, `proposal`, `user_manual`), บล็อก `equation` (OMML), บล็อก `code`, ตารางผสานเซลล์ `colspan`/`rowspan`, รายการซ้อน 6 ระดับ, inline `*italic*`/`^sup^`/`~sub~`, semantic cross-ref `{{ref:...}}`, และ `author.bio.photo_path`
   - แก้บั๊กทั้งหมดที่พบใน 3 สคริปต์ และเพิ่มชุดทดสอบ `tests/test_spvc_pipeline.py` (`pytest`) รันตรวจสอบ `minimal_project_config.yaml` + solo-student + landscape + academic_double + `[ออนไลน์]` ทุกครั้งที่มีการแก้โค้ด

### 6.3 ตารางเปรียบเทียบงบประมาณ Token ก่อน vs หลังปรับปรุง (Before vs. After)

| หมวดการใช้ Token | ปัจจุบัน (v1.2) | หลังปรับปรุง (Proposed) | ประหยัดได้ |
|---|---:|---:|---:|
| 1. อ่าน `SKILL.md` + References + Schema/Example | 21,343 – 28,322 | **6,500 – 9,500** | **~66–70%** (-14.8k–18.8k) |
| 2. สร้างเนื้อหา 5 บท + แก้ไขเฉพาะจุด (Authoring & Edits) | 41,500 – 76,500 | **24,000 – 30,000** | **~42–61%** (-17.5k–46.5k) |
| 3. JSON Diagnostics (`validation_report` + `render_summary`, 1 รอบ) | ~4,130 | **~300** | **~93%** (-3.8k/รอบ) |
| 4. Vision QA (1.5–2 รอบ) | 88,000 – 247,000+ | **6,000 – 14,000** *(Contact sheets + flagged pages)* | **~93–94%** (-82k–233k) |
| **รวมสุทธิต่อรายงาน 1 เล่ม** *(รวม ~115 cold start)* | **~155,000 – 356,000+ tok** | **~37,000 – 54,000 tok** | **~76–85% Reduction** |

---

### 6.4 แผนดำเนินงานตามลำดับความสำคัญ (Prioritized Roadmap & File-by-File Checklist)

#### P0 — Quick Wins & Critical Fixes (ทำทันที: แก้บั๊กจริง + ลด Token สูงสุดในเวลาสั้น)
- [ ] **`scripts/generate_spvc_docx.py`**:
  - ข้ามการแทรก `\u200b` ภายใน `[...]` ใน `add_thai_zwsp()` (`L119–145`) เพื่อไม่ให้ `Ctrl+F` ใน Word พัง
  - แก้ `None → ""` แทน `str(None)` (`L2020` และจุดคล้ายกัน), แก้ `set_table_academic_borders()` (`L560–594`, `L2041`) ให้ชิ้นกลางของตารางแบ่งหน้าใช้เส้นเดี่ยวด้านล่างตาม สอศ. หน้า 81 ข้อ 6
  - ลบ dead constant `MAX_LANDSCAPE_CONTENT_WIDTH_DXA` (`L49`), อัปเดต docstring `L3, L6` เป็น `v1.2`, เพิ่มช่องว่าง 1 บรรทัดก่อน `วันที่อนุมัติ` ในหน้าอนุมัติ, และเพิ่ม `keep_together`/บีบ padding หน้าประวัติผู้จัดทำกันล้น 1 บรรทัด
- [ ] **`scripts/validate_spvc_docx.py`**:
  - แก้ `ack_has_signoff` (`L877–882`, `L931–932`) ให้รองรับทั้ง `"คณะผู้จัดทำ"` และ `"ผู้จัดทำ"` (นักศึกษาทำเดี่ยว)
  - ยกเว้น `[ออนไลน์]` / `[Online]` ออกจาก `PLACEHOLDER_RE` (`L89`, `L1157`)
  - ขยายตรวจ `No Spacing` ให้ครอบคลุมเซลล์ตาราง (`.//w:tbl//w:p`) และตรวจ `lineRule="auto"` (`L774–795`), แก้ `is_ch1` (`L871`), เปลี่ยน pixel loop (`L291`) เป็น `histogram()`, และให้ fail เมื่อไม่มีทั้ง `pypdfium2` และ `fitz` (`L331`)
  - เพิ่ม `--compact` flag ลด JSON output ลง >90%
- [ ] **`scripts/export_and_render_pdf.py`**:
  - เพิ่ม `--export-only` (แยก Word COM นอก Sandbox ออกจาก PNG render ใน Sandbox), `--contact-sheet 2x2`, `--changed-only`, และ `--summary-compact`
  - เพิ่ม `word.AutomationSecurity = 3`, ตรวจ `~$*.docx` lockfile ก่อนเปิดไฟล์, ย้าย `_post_com_ooxml_hygiene()` ก่อนหรือให้สอดคล้องกับ PDF export, และลบไฟล์ lock ค้าง `SPVC_Document/output/~$VC_Project_Report_CollegeFinanceGodApp.docx`
- [ ] **Docs Alignment & Re-build Output**:
  - แก้ความขัดแย้ง `references/spvc_formatting_rules.md:51` (`bibliography` เป็น `LEFT`), อัปเดต `user_inputs/README_วิธีกรอกข้อมูล.txt:71` ให้ใช้ `--input`/`--output`, และรันสร้าง `SPVC_Project_Report_CollegeFinanceGodApp.docx`/`.pdf` ใหม่ด้วย v1.2 เพื่อกำจัดหน้าว่าง `page_012.png` และหน้าล้น `page_057.png`

#### P1 — High-Impact Redesign (ยกระดับสถาปัตยกรรม + ลด Token เหลือ ~37k–54k)
- [ ] **ย้ายตำแหน่งสกิล & Clean VCS**: ย้าย `SPVC_Document/spvc-project-doc/` → `.agents/skills/spvc-project-doc/` (ลบ `.agents/skills.json` ที่ไม่จำเป็น), เพิ่มกฎ `.gitignore` กัน `output/verification/pages/` และ `~$*.docx`, และแก้ CLI path ใน `SKILL.md`
- [ ] **Deduplicate Docs & Shrink Templates**: ย่อ `SKILL.md` เหลือ ~65 บรรทัด (~1,400 tok), ย่อ `document_schema.yaml` เหลือ ~120 บรรทัด, ย่อ `minimal_project_config.yaml` เหลือ ~90 บรรทัด
- [ ] **Modular Input + Pre-Build Linter + Auto-Pagination**: รองรับ `--input project_dir/` (`meta.yaml` + `chapters/*.md` หรือ `!include` YAML), เพิ่ม `scripts/lint_spvc_input.py`, `--init-scaffold`, `split_at_rows: auto`, และ `auto_sort: true` สำหรับบรรณานุกรมไทย/อังกฤษ
- [ ] **ผนวก HITL Intake (`user_inputs/`) เข้าในสกิล**: เพิ่ม `--export-forms` / `--merge-inputs` เป็นส่วนหนึ่งของสกิล (ป้องกันปัญหา schema drift ระหว่างแบบฟอร์มกับไฟล์โปรเจค เช่น เคส 16 vs 10 ข้อที่เคยเกิดใน snapshot `18:47`) พร้อมเพิ่ม HITL Gate #1 (Scope) และ Gate #2 (Outline & Figures)
- [ ] **Automated Regression Suite**: เพิ่ม `tests/test_spvc_pipeline.py` (`pytest`) ครอบคลุม smoke test, solo author, landscape, split academic_double, `[ออนไลน์]`, และ PDF layout assertions

#### P2 — Full OVEC Standards Completeness (ครบมาตรฐาน สอศ. 100 คะแนน)
- [ ] **Document Modes**: เพิ่ม `--mode` / `document_mode` รองรับ `pws_research` (ปวส.), `pwch_report` (ปวช. หน้า 78), `proposal` (`แบบเสนอโครงงานฯ` 10 หัวข้อ หน้า 76–77), และ `user_manual` (`คู่มือการใช้งาน` สำหรับเกณฑ์ข้อ 3.3 = 15 คะแนน)
- [ ] **Rich Academic Blocks**: เพิ่มบล็อก `equation` (OMML สำหรับสูตร $P, \bar{x}, S.D., IOC$ ในบทที่ 3.6), บล็อก `code` (SQL/Python/CLI), ตาราง `colspan`/`rowspan` (Gantt 18 สัปดาห์ & หัวตาราง Likert), Nested List 6 ระดับ, inline `*italic*`/`^sup^`/`~sub~`, `{{ref:...}}` cross-references, และ `author.bio.photo_path`
- [ ] **Citation 1-to-1 Checker & Non-Windows Fallback**: เพิ่มการตรวจความสอดคล้องระหว่างการอ้างอิงในเนื้อหากับบรรณานุกรมแบบอัตโนมัติ และเพิ่มทางเลือก LibreOffice headless fallback กรณีรันบน Linux/macOS หรือเครื่องที่ไม่มี MS Word
