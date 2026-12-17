# 🧭 คู่มือเจาะลึกสถาปัตยกรรมและ Reverse Engineering: CollegeFinanceGodApp (SPVC Smart Tuition & Receipt System)

ยินดีต้อนรับสู่ชุดเอกสาร **Reverse Engineering & Teaching Guide** ฉบับสมบูรณ์ของโปรเจค **CollegeFinanceGodApp (SPVC Smart Receipt Desktop System)** — ระบบบริหารงานการเงินและออกใบเสร็จรับเงินค่าเทอมแบบ Windows Desktop สำหรับวิทยาลัยอาชีวศึกษาสุพรรณบุรี

เอกสารชุดนี้ถูกเขียนขึ้นจากการไล่อ่านซอร์สโค้ดจริงทุกไฟล์ (Python, SQLite Schema, PyInstaller `.spec`, Inno Setup `.iss`, Test Suites และ SPVC Documentation Pipeline) โดยมีเป้าหมายเพื่อ **"สอนให้เข้าใจระบบจริง"** ทั้งสถาปัตยกรรม, กลไกเบื้องหลัง, การไหลของข้อมูล, จุดอ่อน/Technical Debt และข้อควรระวังเมื่อต้องเข้าไปแก้บั๊กหรือพัฒนาต่อ

---

## 🏗️ ภาพรวมสถาปัตยกรรมระบบ (System Map)

```mermaid
flowchart TB
    Entry["main.py\n(DPI, Mutex, Setup Wizard -> Login -> MainWindow Loop)"] --> UI
    subgraph UI ["🖥️ Presentation Layer (ui/)"]
        MW["MainWindow + AppTheme + IconManager"]
        VIEWS["8 Feature Views\n(Dashboard, POS, Batch, CourseReg, Students, Register, Gallery, Settings)"]
        COMP["Reusable Components, Notifications & Tutorial Overlay"]
    end

    subgraph Core ["⚙️ Core Domain & Security Layer (core/)"]
        CFG["config.py\n(config.json, Thai Date/Baht, Backup/Restore)"]
        SEC["security.py\n(PBKDF2, RBAC 3 Roles / 15 Perms, PDPA Masking)"]
        DB["database.py & models.py\n(SQLite WAL, 11 Tables, SHA-256 Audit Chain)"]
        GAL["receipt_gallery.py\n(Image Scan, Normalize, Link, Sync, Traversal Guard)"]
    end

    subgraph Export ["📄 Exporters & Integration (exporters/)"]
        PDF["PdfReceiptExporter (FPDF2)"]
        DOCX["DocxReceiptExporter (python-docx)"]
        XLSX["ExcelFinanceExporter (OpenPyXL)"]
        IMG["ReceiptImageExporter (Pillow A4 PNG)"]
        WH["FinanceWebhookDispatcher (Async Thread)"]
    end

    subgraph Ops ["🧪 Verification, Delivery & Docs"]
        TESTS["tests/ (8 Suites, 174 Tests)"]
        BUILD["installer/ (build.ps1, PyInstaller onedir, Inno Setup 6)"]
        DOCS["docs/ & SPVC_Document/ (HTML + OVEC DOCX/PDF Pipeline)"]
    end

    UI --> Core
    UI --> Export
    GAL --> IMG
    GAL --> DB
    DB --> SEC
    DB --> CFG
```

---

## 📑 สารบัญหลัก (Master Index — 12 บท)

| บทที่ | เอกสาร | หัวข้อสำคัญที่ครอบคลุม | โฟลเดอร์/ไฟล์อ้างอิงหลัก |
| :---: | :--- | :--- | :--- |
| **1** | [01_architecture_overview.md](./01_architecture_overview.md) | โครงสร้าง Layer, Tech Stack, Startup Lifecycle (`main.py`), Win32 DPI/Mutex, Source vs PyInstaller Frozen Mode (`sys._MEIPASS`, `%LOCALAPPDATA%`, `portable.flag`) | `main.py`, `requirements.txt` |
| **2** | [02_config_and_backup.md](./02_config_and_backup.md) | `config.json` & `DEFAULT_CONFIG`, วันที่ พ.ศ. ไทย, `thai_baht_text`, Prefix/Sequence ใบเสร็จ, SQLite Online Backup, ZIP Backup & Safe Restore | `core/config.py` |
| **3** | [03_security_rbac_pdpa.md](./03_security_rbac_pdpa.md) | `PBKDF2-HMAC-SHA256` (120,000 รอบ), RBAC 3 บทบาท (`ADMIN`/`FINANCE`/`AUDITOR`) + 15 สิทธิ์, PDPA Masking, `UserSession` & Auto-Lock | `core/security.py`, `core/models.py`, `ui/main_window.py` |
| **4** | [04_database_and_domain.md](./04_database_and_domain.md) | ER Diagram 11 ตาราง, SQLite WAL & PRAGMA Tuning, Master Options, Per-Term Enrollments, Single/Batch Receipt Issuing, Void, Promotion, SHA-256 Audit Chain, Dashboard Analytics | `core/database.py`, `core/models.py` |
| **5** | [05_receipt_gallery.md](./05_receipt_gallery.md) | คลังภาพใบเสร็จ, การสกัดและจับคู่เลขที่ใบเสร็จ (Fuzzy Normalization), Auto-Generate/Sync A4 PNG, Folder Signature & Path Traversal Guard | `core/receipt_gallery.py`, `exporters/image_exporter.py` |
| **6** | [06_exporters_and_webhook.md](./06_exporters_and_webhook.md) | `BaseFinanceExporter`, PDF (FPDF2), Word (python-docx), Excel 3 ชีต + Streaming Mode, Image Exporter (Pillow), และ Async Webhook Dispatcher | `exporters/*.py` |
| **7ก** | [07a_ui_architecture_and_components.md](./07a_ui_architecture_and_components.md) | สถาปัตยกรรม CustomTkinter, `AppTheme` (0-Radius Corporate Navy), `IconManager`, `MainWindow` Shell & View Cache, `DataTable`/`SearchableDropdown`, Notifications, **Setup Wizard & Login**, และ `TutorialOverlay` | `ui/theme.py`, `ui/icon_manager.py`, `ui/main_window.py`, `ui/components.py`, `ui/notifications.py`, `ui/setup_wizard.py`, `ui/login_window.py`, `ui/tutorial_overlay.py`, `ui/view_helpers.py` |
| **7ข** | [07b_ui_feature_views.md](./07b_ui_feature_views.md) | เจาะลึกทั้ง 8 หน้าจอหลัก (7.5–7.12): Dashboard, Dual-Mode POS, Batch Class, Course Registration (อศท.28), Students, Receipt Register & Audit, Gallery, Settings | `ui/dashboard_view.py`, `ui/pos_view.py`, `ui/batch_class_view.py`, `ui/course_registration_view.py`, `ui/students_view.py`, `ui/receipt_register_view.py`, `ui/receipt_gallery_view.py`, `ui/settings_view.py` |
| **8** | [08_testing_suite.md](./08_testing_suite.md) | ภาพรวมชุดทดสอบทั้ง 8 ไฟล์ (174 เทสต์ + 55 เทสต์ไปป์ไลน์), เทคนิค Shared Tk Root, Mocking, AST Audit และวิธีรัน `pytest` | `tests/test_*.py` |
| **9** | [09_build_and_installer.md](./09_build_and_installer.md) | `build.ps1`, Batch Launchers, PyInstaller `onedir` (`CollegeFinanceGodApp.spec`, `version_info.txt`), Inno Setup 6 (`setup.iss`, 2 ภาษา, `AppMutex`, Downgrade Guard, Fonts, Uninstall Prompt) | `build.ps1`, `Start_App.bat`, `installer/*` |
| **10** | [10_docs_and_spvc_pipeline.md](./10_docs_and_spvc_pipeline.md) | เอกสารทางเทคนิค + ตัวแปลง HTML (`generate_doc_html.py`) และไปป์ไลน์สร้างรายงานโครงงาน ปวช./ปวส. อัตโนมัติ (YAML → DOCX → PDF Zero-Vision QA, `user_inputs/`, Figure Scripts) | `README.md`, `docs/*`, `SPVC_Document/*` |
| **11** | [11_end_to_end_flows_and_debt.md](./11_end_to_end_flows_and_debt.md) | End-to-End Sequence Diagrams ของ 4 Workflow หลัก, การวิเคราะห์ Coupling/God Files/Technical Debt ที่พบจริง, และแนวทาง Refactor หรือพอร์ตไป Web/Mobile/PostgreSQL | ภาพรวมทั้งโปรเจค |

---

## 🗺️ แผนการอ่านทีละขั้น (Learning Roadmap)

เลือกเส้นทางการอ่านให้เหมาะกับเป้าหมายของคุณ:

### 🟢 เส้นทางที่ 1: มือใหม่หัดอ่านโปรเจคนี้ครั้งแรก (Onboarding)
> เป้าหมาย: เห็นภาพรวมทั้งระบบ เข้าใจว่าไฟล์ไหนทำอะไร และรันโปรแกรม/เทสต์บนเครื่องได้
1. อ่าน [บทที่ 1: สถาปัตยกรรมและ Lifecycle](./01_architecture_overview.md) — เข้าใจจุดเริ่มต้นจาก `main.py` และโหมดการรัน
2. อ่าน [บทที่ 4: ฐานข้อมูลและโดเมน](./04_database_and_domain.md) — ดู ER Diagram 11 ตารางเพื่อให้เข้าใจโครงสร้างข้อมูลหลัก
3. อ่าน [บทที่ 11 (หัวข้อ 11.1): End-to-End Flows](./11_end_to_end_flows_and_debt.md) — ไล่ดู Sequence Diagram 4 งานหลักให้เห็นภาพเชื่อมทั้ง UI ↔ DB ↔ Exporters
4. อ่าน [บทที่ 8: ชุดทดสอบอัตโนมัติ](./08_testing_suite.md) — ลองรัน `python -m pytest tests/ -q` เพื่อยืนยันสภาพแวดล้อม

### 🟡 เส้นทางที่ 2: คนที่จะเข้ามาแก้บั๊ก (Bug Fixing & Maintenance)
> เป้าหมาย: หาตำแหน่งโค้ดได้เร็ว เข้าใจจุดเปราะบาง และไม่ทำให้ของเดิมพัง (No Regression)
1. ระบุอาการของบั๊กแล้วเปิดบทที่ตรงจุด:
   - บั๊กเรื่องเลขที่ใบเสร็จ / วันที่ พ.ศ. / บาทไทย / สำรองข้อมูล → [บทที่ 2](./02_config_and_backup.md)
   - บั๊กเรื่องสิทธิ์ผู้ใช้ / PDPA / ล็อกหน้าจอ → [บทที่ 3](./03_security_rbac_pdpa.md)
   - บั๊กเรื่องยอดค้างชำระ / ยกเลิกบิล / เลื่อนชั้น / Audit Chain → [บทที่ 4](./04_database_and_domain.md)
   - บั๊กเรื่องภาพใบเสร็จไม่ขึ้น / ค้นหาไม่เจอ / ลิงก์ประวัติ↔คลังภาพ → [บทที่ 5](./05_receipt_gallery.md)
   - บั๊กเรื่องไฟล์ PDF / Word / Excel / ภาษาไทยเพี้ยน → [บทที่ 6](./06_exporters_and_webhook.md)
   - บั๊กเรื่องหน้าจอ UI / ตาราง / Modal / Tutorial → [บทที่ 7ก](./07a_ui_architecture_and_components.md) & [บทที่ 7ข](./07b_ui_feature_views.md)
2. อ่าน [บทที่ 11 (หัวข้อ 11.2): Coupling & Technical Debt](./11_end_to_end_flows_and_debt.md) เพื่อระวังจุดที่มี Hidden Coupling (เช่น `ui/views.py` Facade หรือ `students` legacy mirror)
3. เขียนเทสต์ยืนยันบั๊กและรัน Regression ตาม [บทที่ 8](./08_testing_suite.md)

### 🔴 เส้นทางที่ 3: คนที่จะขยายฟีเจอร์ / Refactor / พอร์ตระบบ (Feature & Evolution)
> เป้าหมาย: ออกแบบฟีเจอร์ใหม่ให้เข้ากับมาตรฐานเดิม หรือวางแผนแยก Layer / ย้ายไป Web & PostgreSQL
1. อ่าน [บทที่ 7ก](./07a_ui_architecture_and_components.md) — ยึดมาตรฐาน `AppTheme` (0-Radius), `ConfigNotifyMixin`, View Caching และการจัดการ RBAC
2. อ่าน [บทที่ 6](./06_exporters_and_webhook.md) — ดูแนวทางการสืบทอด `BaseFinanceExporter` หากต้องการเพิ่มรูปแบบเอกสารใหม่
3. อ่าน [บทที่ 11 (หัวข้อ 11.2–11.3): Technical Debt & Refactoring Roadmap](./11_end_to_end_flows_and_debt.md) — วางแผนแยก `core/database.py` (4,130 บรรทัด) และ `ui/pos_view.py` (3,798 บรรทัด) หรือย้ายไปใช้ PostgreSQL/FastAPI
4. เมื่อพัฒนาเสร็จ ให้อ่าน [บทที่ 9: Build & Installer](./09_build_and_installer.md) เพื่อแพ็กเกจเป็นตัวติดตั้ง Windows `.exe` รุ่นใหม่ และ [บทที่ 10](./10_docs_and_spvc_pipeline.md) เพื่ออัปเดตเอกสารโครงการ

---

> 🚀 **เริ่มอ่านบทแรกได้เลย:** [บทที่ 1: ภาพรวมสถาปัตยกรรมและวงจรชีวิตแอปพลิเคชัน →](./01_architecture_overview.md)
