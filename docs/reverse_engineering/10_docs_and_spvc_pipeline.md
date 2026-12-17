# บทที่ 10: ระบบเอกสารทางเทคนิคและไปป์ไลน์สร้างรายงานโครงงาน ปวช./ปวส.

> 🧭 **นำทางเอกสาร:** [← บทที่ 9: Build และ Windows Installer](./09_build_and_installer.md) | [🏠 สารบัญหลัก](./README.md) | [บทที่ 11: End-to-End Flows และ Technical Debt →](./11_end_to_end_flows_and_debt.md)

นอกจากตัวซอฟต์แวร์เดสก์ท็อปแล้ว โปรเจค `CollegeFinanceGodApp` ยังมีระบบนิเวศด้านเอกสาร (Documentation Ecosystem) ที่ครบเครื่องถึง 2 ระบบซ้อนกันอยู่ ได้แก่ **(1) เอกสารทางเทคนิคและคู่มือผู้ใช้แบบ Markdown → HTML** สำหรับนักพัฒนาและเจ้าหน้าที่ และ **(2) ไปป์ไลน์สร้างรายงานโครงงานพัฒนาสมรรถนะวิชาชีพ ระดับ ปวช./ปวส. (`spvc-project-doc`)** ที่แปลงข้อมูล YAML + Markdown เป็นไฟล์ Microsoft Word (`.docx`) ตามระเบียบ สอศ. (OVEC) พร้อมระบบตรวจสอบคุณภาพอัตโนมัติแบบ Zero-Vision

---

## 10.1 เอกสารทางเทคนิคและตัวสร้าง HTML (`README.md`, `docs/`)

### บทบาทของไฟล์เอกสารหลัก

| ไฟล์ | ขนาด/ขอบเขต | บทบาทหน้าที่ |
| :--- | :--- | :--- |
| `README.md` | ~283 บรรทัด (7 หมวด) | เอกสารหน้าแรกของ Repository สรุป Tech Stack, โครงสร้างโฟลเดอร์, วิธี Build/Install, ภาพรวม 11 ตาราง, ระบบความปลอดภัย, คู่มือผู้ใช้ฉบับย่อ และ FAQ |
| `docs/DOCUMENTATION.md` | 691 บรรทัด (8 หมวด) | เอกสารฉบับสมบูรณ์ เพิ่มแผนผังสถาปัตยกรรม Mermaid, สคีมาละเอียดทุกคอลัมน์ของทั้ง 11 ตาราง, รายการ Index, และหมวด 8 "มาตรฐานการออกแบบ UI (Clean UI & Single Enclosure Rule)" |
| `docs/generate_doc_html.py` | 385 บรรทัด | สคริปต์ Python แปลง `docs/DOCUMENTATION.md` เป็นไฟล์เว็บหน้าเดียว `docs/DOCUMENTATION.html` ที่พร้อมเปิดอ่านในเบราว์เซอร์และสั่งพิมพ์เป็น PDF ได้ทันที |

### การทำงานของ `docs/generate_doc_html.py`

สคริปต์ใช้ไลบรารี `markdown` แปลงเนื้อหาด้วย 3 ส่วนขยาย:
```python
html_body = markdown.markdown(md_content, extensions=['tables', 'fenced_code', 'toc'])
```
แล้วนำไปครอบด้วยเทมเพลต HTML5 + CSS3 แบบ Self-Contained ที่ออกแบบเฉพาะสำหรับเอกสารภาษาไทย:
- **Typography**: โหลด Google Fonts `Sarabun` สำหรับเนื้อหาภาษาไทย และ `JetBrains Mono` สำหรับโค้ด/ตาราง SQL
- **Layout 2 คอลัมน์ Responsive**: ด้านซ้ายเป็น Sticky Sidebar (`280px`) ลิงก์ไปยังแต่ละหมวด (ซ่อนอัตโนมัติเมื่อหน้าจอแคบกว่า `1024px`) ด้านขวาเป็นเนื้อหาหลัก
- **Print-Ready (`@media print`)**: ซ่อน Header, Action Bar และ Sidebar อัตโนมัติเมื่อกดปุ่ม `🖨️ สั่งพิมพ์ / บันทึกเป็น PDF` (`window.print()`) และตั้ง `page-break-inside: avoid` ให้ตารางไม่ถูกตัดขาดกลางหน้า

> 💡 **ข้อสังเกตเชิง Reverse Engineering:** ใน `README.md` และ `docs/DOCUMENTATION.md` ยังมีร่องรอยประวัติของโปรเจคก่อน Refactor (เช่น อ้างชื่อไฟล์ `test_suite.py` หรือระบุว่า View ทั้ง 5 อยู่ใน `ui/views.py` และระบุ Index 8 ตัว ทั้งที่ปัจจุบันแยกเป็น 8 ไฟล์ใน `tests/`, แยก View เป็นไฟล์ย่อยโดยให้ `ui/views.py` เป็น Facade และมี Index ใน `core/database.py` มากขึ้น) ซึ่งเป็นเหตุผลว่าทำไมการอ่านโค้ดจริงจึงสำคัญกว่าการเชื่อเอกสารเดิม 100%

---

## 10.2 ไปป์ไลน์สร้างรายงานโครงงาน ปวช./ปวส. อัตโนมัติ (`SPVC_Document/`)

โฟลเดอร์ `SPVC_Document/` คือ **Documentation-as-Code Pipeline** เต็มรูปแบบที่ถูกออกแบบมาเพื่อสร้างรายงานโครงงาน 5 บทตามมาตรฐานวิทยาลัยอาชีวศึกษาสุพรรณบุรี (SPVC) และสำนักงานคณะกรรมการการอาชีวศึกษา (สอศ. / OVEC)

### สถาปัตยกรรมไปป์ไลน์ (5-Stage Gated Workflow)

```mermaid
flowchart TD
    subgraph Inputs ["1. แหล่งข้อมูลนำเข้า (Sources & Intake)"]
        UI["SPVC_Document/user_inputs/\n(01-03 .txt forms + images/)"]
        APP["apply_user_inputs.py\n(คำนวณสถิติ Mean/SD + ซิงก์ข้อมูล)"]
        YAML["output/college_finance_project.yaml\n(หรือ meta.yaml + chapters/*.md)"]
        FIG_GEN["output/figures/generate_diagrams.py\n(fig1-fig5: 2x Supersampled Pillow)"]
        FIG_CAP["output/figures/capture_ui_and_receipt.py\n(fig6-fig12: Win32 PrintWindow)"]
        UI --> APP --> YAML
        FIG_GEN & FIG_CAP --> FIGS["output/figures/*.png (12 รูป)"]
    end

    subgraph Build ["2. ตรวจและสร้างไฟล์ Word (Sandbox-Safe)"]
        LINT["lint_spvc_input.py\n(ตรวจ Schema, อ้างอิง 1:1, รูปภาพ, สัญลักษณ์)"]
        GEN["generate_spvc_docx.py\n(YAML/MD -> OOXML .docx + OMML Equations)"]
        YAML & FIGS --> LINT --> GEN --> DOCX["output/SPVC_Project_Report_CollegeFinanceGodApp.docx"]
    end

    subgraph QA ["3. ส่งออก PDF และตรวจคุณภาพแบบ Zero-Vision"]
        EXP["export_and_render_pdf.py\n(Word COM / LibreOffice -> PDF + Update TOC)"]
        GATE_A["Gate A: validate_spvc_docx.py\n(ตรวจ OOXML + PDF Layout, Margin, TOC, Blank/Orphan)"]
        GATE_B["Gate B: inspect_source_data.py\n(ตรวจ Metadata รูป/PDF/DOCX แบบ Programmatic)"]
        DOCX --> EXP --> PDF["output/verification/*.pdf"]
        DOCX & PDF --> GATE_A
        DOCX & PDF & FIGS --> GATE_B
    end
```

### ส่วนประกอบหลักใน `SPVC_Document/spvc-project-doc/` (Skill v2.2)

โฟลเดอร์นี้ทำหน้าที่เป็นทั้ง **Antigravity Skill** (`SKILL.md`) และ **CLI Toolchain** ในตัว:

| ส่วนประกอบ | ไฟล์หลัก | หน้าที่การทำงาน |
| :--- | :--- | :--- |
| **Skill Specification** | `SKILL.md`, `references/spvc_formatting_rules.md`, `references/spvc_structure_and_rubric.md` | กำหนดกฎเหล็ก 11 ข้อ (Anti-Regression Guardrails), สวิตช์เลือกมาตรฐาน SPVC vs OVEC 5 ข้อ, เกณฑ์ให้คะแนน 100 คะแนน และนโยบาย Zero-Vision |
| **Schema & Templates** | `resources/document_schema.yaml`, `examples/minimal_project_config.yaml` | โครงสร้าง YAML มาตรฐานของรายงาน (ปก, หน้าอนุมัติ, บทคัดย่อ TH/EN, กิตติกรรมประกาศ, บทที่ 1–5, บรรณานุกรม, ภาคผนวก, ประวัติผู้จัดทำ) |
| **Pre-flight Linter** | `scripts/lint_spvc_input.py` | ตรวจโครงสร้าง YAML, เช็คการอ้างอิงในเนื้อหา (Author-Year) กับบรรณานุกรมแบบ **1-to-1**, จับสัญลักษณ์ต้องห้ามที่ทำให้ฟอนต์หลุดไป `SegoeUISymbol`, และตรวจไฟล์รูปภาพด้วย PIL |
| **DOCX Generator** | `scripts/generate_spvc_docx.py` | แปลง YAML/Markdown เป็น `.docx` ด้วย `python-docx` + OOXML โดยตรง รองรับฟอนต์ `TH Sarabun New 16 pt`, ระยะบรรทัด TOC `19.5 pt` (`390 dxa`), สมการคณิตศาสตร์ LaTeX → **Native OMML** (`<m:f>`, `<m:rad>`, `<m:sSup>`), ตารางแบบ `academic_double`, หน้าแนวนอน (`orientation: "landscape"`), และ `--init-scaffold` สร้างโครงโปรเจคใหม่สำหรับ ปวช./ปวส. (`report` / `proposal` / `manual`) |
| **PDF Exporter** | `scripts/export_and_render_pdf.py` | สั่ง Microsoft Word (ผ่าน Win32 COM) หรือ LibreOffice อัปเดตฟิลด์สารบัญ (`--update-docx`) และแปลงเป็น `.pdf` (ค่าเริ่มต้น `--export-only` ไม่เรนเดอร์ PNG 50+ หน้าโดยไม่จำเป็น และตรวจจับไฟล์ล็อก `~$*.docx` ก่อนรัน) |
| **Gate A Validator** | `scripts/validate_spvc_docx.py` | ตรวจความถูกต้องเชิงโปรแกรมทั้งฝั่ง OOXML (ฟอนต์, ย่อหน้า, ขอบตาราง, Placeholder) และฝั่ง PDF (หน้าว่าง, หน้าเนื้อหาน้อยผิดปกติ, หน้ากำพร้า, ล้นขอบขวา, เลขหน้าในสารบัญตรงกับหน้าจริงหรือไม่ — `toc_mismatches: 0`) |
| **Gate B Inspector** | `scripts/inspect_source_data.py` | เครื่องมืออ่านและตรวจข้อมูล `.pdf`, `.docx` และรูปภาพแบบ **Zero-Vision** (ดึงขนาดภาพ, DPI, สัดส่วน, ตรวจภาพว่าง/สีทึบด้วยค่า `stddev`, แปลง Thai PUA glyph เป็น UTF-8 ปกติ) เพื่อประหยัด Token และตรวจได้แม่นยำกว่าการดูด้วยตา |
| **Pipeline Self-Tests** | `tests/test_spvc_pipeline.py` | ชุดทดสอบอัตโนมัติ **55 เทสต์** ครอบคลุม Linter, Generator, Validator, Export Script, Inspector, Policy Guardrails และ `apply_user_inputs.py` |

### ระบบเก็บข้อมูลจริงจากนักศึกษา (`SPVC_Document/user_inputs/`)

เพื่อไม่ให้ AI แต่งข้อมูลปลอม (Fabrication) ในส่วนที่เป็นข้อเท็จจริงทางธุรการหรือผลแบบสอบถาม ระบบจัดเตรียม **Intake Kit** ไว้ให้ผู้จัดทำกรอกเป็นไฟล์ข้อความธรรมดา (`KEY: VALUE`):
- `00_ตอบคำถามและกรอกข้อมูลจริง.txt` — คำถามสรุปรวมสำหรับล็อกขอบเขตและตัวเลือกอาจารย์ที่ปรึกษา
- `01_ข้อมูลโครงงานและผู้จัดทำ.txt` — ชื่อผู้จัดทำ, รหัสนักศึกษา, คณะกรรมการสอบ, อาจารย์ที่ปรึกษา, ประวัติผู้จัดทำ
- `02_ผลแบบสอบถามและIOC.txt` — ผลประเมิน IOC และแบบสอบถามความพึงพอใจ 4 ด้าน × 4 ข้อ (16 ข้อ)
- `03_งานวิจัยที่เกี่ยวข้อง.txt` — เอกสารและงานวิจัยที่เกี่ยวข้องเพิ่มเติม
- `images/` — โฟลเดอร์แยกเก็บ `01_college_logo/`, `02_author_photos/`, `03_extra_evidence/`
- **`apply_user_inputs.py` (938 บรรทัด)**:
  - อ่านไฟล์ `.txt` และสแกนโฟลเดอร์ `images/` อัตโนมัติ (รองรับ `--dry-run` เพื่อดูผลก่อนเขียนทับ)
  - รองรับการคำนวณสถิติแบบสอบถามตามเกณฑ์ **บุญชม ศรีสะอาด (2560)** (`4.51–5.00` = มากที่สุด, `3.51–4.50` = มาก ฯลฯ) ได้ทั้ง **Method A** (กรอกความถี่ 5 ระดับ `n5, n4, n3, n2, n1` แล้วสคริปต์คำนวณ $\bar{x}$ และ Sample $S.D.$ (`ddof=1`) ให้เองทุกด้านและภาพรวม) และ **Method B** (กรอกค่า Mean/S.D. โดยตรง)
  - อัปเดตข้อมูลลงไฟล์ YAML เดี่ยว (`college_finance_project.yaml`) หรือโฟลเดอร์แบบ Modular (`meta.yaml` + `chapters/*.md`) ได้ทันที

### สคริปต์สร้างแผนภาพและจับภาพหน้าจอจริง (`SPVC_Document/output/figures/`)

รูปภาพประกอบทั้ง **12 รูป** (`fig1`–`fig12`) ในรายงานไม่ได้แคปมือแบบไม่สม่ำเสมอ แต่สร้างจากโค้ด Python ทั้งหมดเพื่อให้ Reproducible 100%:

1. **`generate_diagrams.py` (1,330 บรรทัด)** — สร้างแผนภาพระบบ 5 รูป (`fig1`–`fig5`) ด้วย Pillow ผ่านคลาส `Canvas` แบบ **2x Supersampling + LANCZOS Downsampling** ใช้ฟอนต์ `Leelawadee UI` เพื่อไม่ให้สระ/วรรณยุกต์ภาษาไทยซ้อนทับ:
   - `fig1_system_architecture.png`: สถาปัตยกรรมระบบ (17 Indexes, 45 Raster PNGs, 4 Exporters ที่สืบทอด `BaseFinanceExporter` vs Standalone Webhook, RBAC/PDPA)
   - `fig2_context_diagram.png`: Context Diagram แสดง 5 External Entities
   - `fig3_use_case_diagram.png`: UML Use Case Diagram พร้อม Generalization (`ADMIN --|> FINANCE`)
   - `fig4_er_diagram.png`: Planar ER Diagram แนวนอน A4 (`2800×1650`) แยกชัดเจนระหว่าง 2 SQL Foreign Keys จริงกับ Logical References
   - `fig5_pos_workflow.png`: Flowchart กระบวนการออกใบเสร็จ POS
2. **`capture_ui_and_receipt.py` (493 บรรทัด)** — สร้างภาพตัวอย่างใบเสร็จและจับภาพหน้าจอแอปจริง 7 รูป (`fig6`–`fig12`):
   - สร้างฐานข้อมูล SQLite ชั่วคราวใน `tempfile` เพื่อไม่ให้ข้อมูลจริงปนเปื้อนและไม่โชว์พาธชั่วคราวบนหน้าจอ
   - เปิด Per-Monitor V2 DPI Awareness (`SetProcessDpiAwarenessContext(-4)`) และ Monkey-patch `tkinter.messagebox` เพื่อไม่ให้ Popup ค้าง
   - ใช้ **Win32 API `PrintWindow(..., PW_RENDERFULLCONTENT)`** ร่วมกับ **`DwmGetWindowAttribute(DWMWA_EXTENDED_FRAME_BOUNDS)`** ตัดเงาขอบหน้าต่าง Windows 11 ออก ทำให้ได้ภาพหน้าจอที่คมชัดระดับ Pixel-Perfect แม้มีหน้าต่างอื่นบังอยู่
   - ผลลัพธ์: `fig6_sample_receipt_output.png` (สร้างจาก `PdfReceiptExporter`/`ReceiptImageExporter` จริง), `fig7_ui_login.png`, `fig8_ui_dashboard.png`, `fig9_ui_pos.png`, `fig10_ui_students_pdpa.png`, `fig11_ui_register_audit.png`, `fig12_ui_gallery.png`

> 💡 **ข้อควรรู้เมื่อจะแก้โค้ด / Reverse Engineering Notes**
> - **นโยบาย Zero-Vision**: หากใช้ AI Agent แก้ไขรายงานใน `SPVC_Document/` ห้ามใช้เครื่องมืออ่านภาพ/PDF โดยตรง ให้ใช้ `validate_spvc_docx.py --compact` และ `inspect_source_data.py` แทน เพราะเร็วกว่า ถูกต้องเชิงตัวเลข (วัดพิกัดเป็นนิ้ว/pt จริง) และไม่เปลือง Context Window
> - **การซิงก์เลขในรายงานกับโค้ดจริง**: เมื่อมีการเปลี่ยนแปลงโค้ดหลัก (เช่น เพิ่มตาราง, เพิ่มเทสต์, เปลี่ยน UI) สามารถรัน `generate_diagrams.py` → `capture_ui_and_receipt.py` → `lint_spvc_input.py` → `generate_spvc_docx.py` → `export_and_render_pdf.py` → `validate_spvc_docx.py` เพื่อสร้างรายงานเวอร์ชันใหม่ที่ตรงกับโค้ดปัจจุบันได้ทั้งเล่ม

---

> 🧭 **นำทางเอกสาร:** [← บทที่ 9: Build และ Windows Installer](./09_build_and_installer.md) | [🏠 สารบัญหลัก](./README.md) | [บทที่ 11: End-to-End Flows และ Technical Debt →](./11_end_to_end_flows_and_debt.md)
