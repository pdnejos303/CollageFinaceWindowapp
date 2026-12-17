# บทที่ 11: End-to-End Workflows, การวิเคราะห์ Coupling, Technical Debt และแนวทาง Refactor

> 🧭 **นำทางเอกสาร:** [← บทที่ 10: เอกสารและไปป์ไลน์รายงาน ปวช./ปวส.](./10_docs_and_spvc_pipeline.md) | [🏠 สารบัญหลัก](./README.md)

บทสุดท้ายนี้จะนำความรู้จากทุกเลเยอร์ในบทที่ 1–10 มาประกอบเข้าด้วยกันเป็นภาพ **End-to-End Sequence Flow** ของ 4 กระบวนการทำงานหลักในระบบ จากนั้นจะวิเคราะห์โครงสร้างความเชื่อมโยง (**Coupling**), ไฟล์ขนาดใหญ่ (**God Files**) และหนี้ทางเทคนิค (**Technical Debt**) ที่พบจริงในซอร์สโค้ด ปิดท้ายด้วยแนวทาง Refactor และการพอร์ตระบบไปสู่ **Web / Mobile / PostgreSQL** ในอนาคต

---

## 11.1 End-to-End Sequence & Data Flow ของ 4 Workflow สำคัญ

### Workflow 1: ออกใบเสร็จรับเงิน 1 ใบ (Single Receipt Issuance)

เส้นทางหลักอยู่ที่ `SmartReceiptPOSView.issue_receipt_and_export()` (`ui/pos_view.py:3268`) ซึ่งรวมทั้งการตรวจสิทธิ์ RBAC, เลือกตำแหน่งบันทึกไฟล์, บันทึกธุรกรรมแบบ Atomic, อัปเดตลำดับเลขที่ใบเสร็จ, ส่งออก PDF/DOCX, ซิงก์ภาพเข้าคลังภาพ และเปิดไฟล์ให้พร้อมพิมพ์:

```mermaid
sequenceDiagram
    actor Staff as "เจ้าหน้าที่การเงิน"
    participant POS as "SmartReceiptPOSView (ui/pos_view.py)"
    participant SEC as "SecurityManager"
    participant DB as "DatabaseManager (core/database.py)"
    participant CFG as "core/config.py"
    participant EXP as "export_document_auto (PDF/DOCX)"
    participant GAL as "receipt_gallery + ImageExporter"
    participant WH as "FinanceWebhookDispatcher"

    Staff->>POS: กด "บันทึก & พิมพ์ใบเสร็จ"
    POS->>SEC: has_permission(role, "students.pay")
    SEC-->>POS: True (ADMIN / FINANCE)
    POS->>POS: ตรวจชื่อผู้ชำระ & cart_items + asksaveasfilename()
    POS->>CFG: save_config() บันทึก default_export_folder

    loop จนกว่าจะผ่านหรือผู้ใช้ยกเลิก (ReceiptNumberError)
        POS->>DB: issue_flexible_receipt(student_code, cart_items, receipt_no_override, ...)
        DB->>SEC: ตรวจสิทธิ์ซ้ำที่ชั้น DB ("students.pay")
        DB->>DB: ตรวจ EMPTY / DUPLICATE / OUT_OF_RANGE
        alt เลขที่ใบเสร็จซ้ำหรือเกินช่วง
            DB-->>POS: raise ReceiptNumberError(reason, suggested_next_no, ...)
            POS->>Staff: แสดง ReceiptNumberResolutionDialog (แก้เลข 1 คลิก)
        else ผ่านเงื่อนไข
            DB->>DB: INSERT receipts + INSERT receipt_items (Transaction)
            DB->>DB: อัปเดต student_enrollments (+ students mirror ถ้าเป็นเทอมปัจจุบัน)
            DB->>DB: log_audit(actor, role, "RECEIPT_ISSUE", ...) (SHA-256 Chain)
            DB-->>POS: คืน dict ข้อมูลใบเสร็จที่บันทึกแล้ว (saved)
        end
    end

    POS->>CFG: อัปเดต receipt_prefix & receipt_no_start (+1) แล้ว save_config()
    POS->>EXP: export_document_auto(save_path, saved, metadata=config)
    EXP-->>POS: สร้างไฟล์ .pdf หรือ .docx สำเร็จ
    POS->>GAL: _safe_sync_single_receipt_image(db, config, issued_no, overwrite=True)
    GAL-->>POS: สร้างภาพ A4 PNG (1240x1754) ลงคลังภาพ
    POS->>POS: _show_last_issued_banner() + open_document_file(save_path)
    Note over POS,WH: หมายเหตุ: self.webhook ถูก Inject เข้า POS แล้ว แต่ปัจจุบันเรียกเฉพาะ test_webhook_ping() ยังไม่ยิงอัตโนมัติ (ดู 11.2)
    POS-->>Staff: แจ้งผลสำเร็จ + reset_pos_form()
```

---

### Workflow 2: ออกใบเสร็จยกห้องเรียน (Batch Classroom Receipts)

เส้นทางหลักอยู่ที่ `BatchClassReceiptView.issue_batch_classroom_receipts()` (`ui/batch_class_view.py:1016`) ออกแบบมาเพื่อออกใบเสร็จรายการค่าธรรมเนียมเดียวกันให้นักศึกษาทั้งห้อง (หรือจากไฟล์ Excel/CSV) ในครั้งเดียว:

```mermaid
sequenceDiagram
    actor Staff as "เจ้าหน้าที่การเงิน"
    participant BAT as "BatchClassReceiptView (ui/batch_class_view.py)"
    participant DB as "DatabaseManager"
    participant CFG as "core/config.py"
    participant EXP as "PdfReceiptExporter / DocxReceiptExporter"
    participant XLSX as "OpenPyXL (_export_batch_summary_excel)"
    participant GAL as "receipt_gallery.sync_batch_receipt_images"

    Staff->>BAT: เลือกห้อง/นำเข้า Excel + เพิ่มรายการค่าธรรมเนียม -> กดออกใบเสร็จทั้งห้อง
    BAT->>BAT: ตรวจสิทธิ์ "students.pay", ตรวจรายชื่อ/ค่าธรรมเนียม + askyesno() + asksaveasfilename()
    BAT->>CFG: บันทึก default_export_folder

    loop ลองสูงสุด 5 รอบ (จัดการ ReceiptNumberError)
        BAT->>DB: issue_batch_class_receipts(students_list, line_items, start_no, end_no, ...)
        alt เลขที่ใบเสร็จไม่พอ/ซ้ำ
            DB-->>BAT: raise ReceiptNumberError(count_needed=N)
            BAT->>Staff: ask_receipt_number_resolution() -> ปรับ start_no หรือ extend_range
            BAT->>CFG: save_config()
        else สำเร็จแบบ Atomic Transaction
            DB->>DB: วนออก receipts + receipt_items ครบทุกคน + อัปเดต enrollments + log_audit
            DB-->>BAT: คืน issued_list (รายการใบเสร็จทั้งหมด)
        end
    end

    BAT->>EXP: exporter.export_batch(issued_list, metadata=config)
    EXP-->>BAT: สร้างไฟล์ PDF/DOCX รวมทุกใบเสร็จในไฟล์เดียว
    BAT->>XLSX: _export_batch_summary_excel("*_Summary.xlsx", issued_list, grand_total)
    XLSX-->>BAT: สร้างไฟล์ Excel สรุปยอดยกห้อง
    BAT->>CFG: เลื่อน receipt_no_start ต่อจากใบสุดท้าย (last_no + 1) แล้ว save_config()
    BAT->>GAL: sync_batch_receipt_images(db, config, issued_list, overwrite=False)
    GAL-->>BAT: สร้างภาพ PNG รายใบเข้าคลังภาพ (non-fatal)
    BAT-->>Staff: แสดงแถบด่วนเปิดคลังภาพ + เปิดเอกสาร
```

---

### Workflow 3: ยกเลิกใบเสร็จและคำนวณยอดค้างชำระใหม่ (Void & Recalculate)

เส้นทางหลักอยู่ที่ `ReceiptRegisterView.void_by_number()` (`ui/receipt_register_view.py:1621`) → `DatabaseManager.void_receipt()` (`core/database.py:2628`) โดยระบบยึดหลักบัญชี **ห้ามลบแถวใบเสร็จ (Soft Void)** และคำนวณยอดชำระคืนเฉพาะภาคเรียนของใบเสร็จนั้น:

```mermaid
sequenceDiagram
    actor Admin as "หัวหน้าการเงิน (ADMIN)"
    participant REG as "ReceiptRegisterView (ui/receipt_register_view.py)"
    participant DB as "DatabaseManager.void_receipt"
    participant GAL as "_safe_sync_single_receipt_image"
    participant VIEW as "ReceiptGalleryView (เมื่อสลับแท็บ)"

    Admin->>REG: เลือกใบเสร็จ (1 หรือหลายใบ) + กรอกสาเหตุ -> กด "ยกเลิกใบเสร็จ"
    REG->>REG: ตรวจสิทธิ์ "ledger.void" (เฉพาะ ADMIN) + askyesno()
    loop สำหรับแต่ละเลขที่ใบเสร็จ (rcp_no)
        REG->>DB: void_receipt(rcp_no, reason, actor, role)
        DB->>DB: ตรวจสิทธิ์ "ledger.void" ซ้ำ + ตรวจว่ามีอยู่และยังไม่ VOIDED
        DB->>DB: UPDATE receipts SET status='VOIDED', void_reason=?, voided_at=?, voided_by=?
        alt ใบเสร็จผูกกับ student_id
            DB->>DB: ดึง student_enrollments ของ (student_id, eff_term)
            DB->>DB: คำนวณ rev_paid = max(0, paid - net_total) และ _compute_payment_status()
            DB->>DB: UPDATE student_enrollments (paid_amount, balance_amount, payment_status)
            opt eff_term == active_term (เป็นภาคเรียนปัจจุบัน)
                DB->>DB: UPDATE students SET paid_amount=?, status=? (ซิงก์ Legacy Mirror)
            end
        end
        DB->>DB: conn.commit() + data_version += 1
        DB->>DB: log_audit(actor, role, "RECEIPT_VOID", rcp_no, detail)
        DB-->>REG: True
        REG->>GAL: _safe_sync_single_receipt_image(db, config, rcp_no, overwrite=True)
        GAL-->>REG: เขียนทับไฟล์ PNG เดิมพร้อมตราประทับ "VOIDED" (mtime ใหม่กว่าเดิม)
    end
    REG->>REG: _refresh_date_options() + refresh_receipts()
    Note over VIEW: เมื่อสลับไปแท็บคลังภาพ on_show() จะตรวจพบ Folder Signature / mtime เปลี่ยนและโหลดภาพ VOIDED ใหม่ทันที
```

---

### Workflow 4: เปิดเทอมใหม่และเลื่อนชั้นนักศึกษา (New Term & Year Promotion)

เส้นทางหลักเปิดผ่าน `StudentAndFeeCatalogView.open_new_term_modal()` / `open_promote_students_modal()` (ซึ่งเรียก Shared Modal ใน `ui/view_helpers.py:444` และ `:695`) แล้วกระจายการเปลี่ยนแปลงแบบ Live ไปทุกหน้าจอที่เปิดค้างอยู่ผ่าน `MainWindow.on_config_updated()`:

```mermaid
sequenceDiagram
    actor Admin as "หัวหน้าการเงิน (ADMIN)"
    participant STU as "StudentAndFeeCatalogView"
    participant MOD as "Modal (ui/view_helpers.py)"
    participant DB as "DatabaseManager"
    participant CFG as "core/config.py"
    participant MW as "MainWindow.on_config_updated"

    Note over Admin,MW: ขั้นที่ 1: เลื่อนชั้นนักศึกษาประจำปี (Promotion)
    Admin->>STU: กดปุ่ม "เลื่อนชั้นนักศึกษา"
    STU->>MOD: _open_promote_students_dialog()
    MOD->>DB: preview_promote_students(academic_year, graduate_top_levels=True)
    DB-->>MOD: คืนสรุปจำนวนที่จะเลื่อนชั้น/จบการศึกษา (dry-run ไม่แก้ DB)
    MOD-->>Admin: แสดงตาราง Preview ยืนยัน
    Admin->>MOD: กดยืนยันเลื่อนชั้น
    MOD->>DB: promote_students(actor, role, academic_year, dry_run=False)
    DB->>DB: เลื่อน ปวช.1->2->3, ปวส.1->2 (คงชื่อห้อง/ทวิภาคี) และตั้ง GRADUATED ให้ชั้นปีสุดท้าย (ไม่ลบใบเสร็จเดิม)
    DB->>DB: log_audit("STUDENT_PROMOTE")
    DB-->>MOD: ผลลัพธ์การเลื่อนชั้น

    Note over Admin,MW: ขั้นที่ 2: เปิดภาคเรียนใหม่ (Open New Academic Term)
    Admin->>STU: กดปุ่ม "เปิดภาคเรียนใหม่"
    STU->>MOD: _open_new_academic_term_dialog()
    Admin->>MOD: ยืนยันเปิดเทอมใหม่ (เช่น 1/2570)
    MOD->>DB: open_new_academic_term(term_code, academic_year, actor, role)
    DB->>DB: บันทึก academic_terms (is_current=1) + เพิ่มเข้า master_options("TERM")
    DB->>DB: สร้าง student_enrollments (UNPAID, paid=0) เฉพาะนักศึกษา ACTIVE (ข้าม GRADUATED)
    DB->>DB: รีเซ็ต students legacy mirror เป็น UNPAID/0 (ประวัติเทอมเก่ายังอยู่ครบ)
    DB-->>MOD: คืนสรุปจำนวนสร้าง enrollment
    MOD->>CFG: อัปเดต current_semester & fiscal_year แล้ว save_config()
    MOD->>MW: เรียก on_config_updated() (มี Re-entrancy guard _propagating_config_update)
    MW->>MW: อัปเดต Sidebar Badge + เรียก on_config_updated() บนทุก View ใน _view_cache
```

---

## 11.2 การวิเคราะห์ Coupling, ไฟล์ขนาดใหญ่ และ Technical Debt ที่พบจริง

จากการวัดขนาดไฟล์และตรวจสอบความเชื่อมโยงจริงในซอร์สโค้ด พบไฟล์ขนาดใหญ่และหนี้ทางเทคนิคที่ควรรู้ก่อนเข้าไปแก้ไขระบบดังนี้:

### อันดับไฟล์ขนาดใหญ่ที่สุดในโปรเจค (วัดจากโค้ดจริง)

| อันดับ | ไฟล์ | จำนวนบรรทัด | บทบาท / อาการที่พบ |
| :---: | :--- | :---: | :--- |
| 1 | `core/database.py` | **4,130** | **God Class (`DatabaseManager`)** — รวม Schema, Migrations, Seed Data, Master Options, Terms, Students, Bulk Import, Fee Catalog, Receipts, Void, Audit Chain, Courses, Analytics และ Promotion ไว้ในคลาสเดียว |
| 2 | `ui/pos_view.py` | **3,798** | **God View (`SmartReceiptPOSView`)** — รวมทั้งโหมดกรอกมือปกติ, โหมดแอดวานซ์, Template Designer, QR PromptPay, Batch Quick Launch, Cart Management, Receipt Validation และ Export ไว้ในไฟล์เดียว |
| 3 | `ui/tutorial_overlay.py` | **2,232** | รวมทั้ง Step Definitions (`TUTORIAL_STEPS`), Welcome Dialog, Scrim/Spotlight Geometry Engine,Fallback Dim Panels และ State Machine |
| 4 | `ui/receipt_register_view.py` | **1,882** | รวมตารางประวัติใบเสร็จ, ตัวกรองวันที่/ช่วงเวลา, Daily Closing Report, Void, Reprint, Gallery Deep-Link และ Sub-tab Audit Log |
| 5 | `ui/settings_view.py` | **1,793** | รวมทั้ง 4 แท็บตั้งค่า (สถานศึกษา, แคตตาล็อกค่าธรรมเนียม, Dropdown CRUD, Backup/Restore/Hash Chain/Webhook) |
| 6 | `ui/receipt_gallery_view.py` | **1,560** | Grid/List Virtual Batch Rendering, Zoomable Preview, Filter Facets และ File Management |
| 7 | `ui/components.py` | **1,553** | รวม Reusable Widgets (`DataTable`, `SearchableDropdown`, `StatCard`, `SectionHeader`, `ReceiptNumberResolutionDialog`) |
| 8 | `exporters/pdf_exporter.py` | **1,338** | วาดพิกัดตารางใบเสร็จ `CLASSIC`/`MODERN`, บัตร อศท.28, และรายงานประจำวันด้วย FPDF2 |

### หนี้ทางเทคนิค (Technical Debt) และจุด Coupling ที่พบจริงในโค้ด

1. **PostgreSQL Support เป็นเพียง Placeholder Flag (`core/database.py:199`)**:
   - แม้ `requirements.txt` จะติดตั้ง `psycopg2-binary==2.9.12`, `CollegeFinanceGodApp.spec` ใส่ `'psycopg2'` ใน `hiddenimports` และ `DatabaseManager.__init__` ตั้ง `self.engine = "postgresql"` เมื่อเจอ `database_url` — แต่เมธอด `_connect()` (`core/database.py:228`) เชื่อมต่อเฉพาะ `sqlite3.connect(self.db_path)` เท่านั้น อีกทั้ง SQL ทั่วทั้งไฟล์ใช้ไวยากรณ์เฉพาะของ SQLite (`PRAGMA`, `AUTOINCREMENT`, `INSERT OR IGNORE`, `?` placeholder, `executescript()`, และ Python UDF `sqlite_normalize_date`/`sqlite_thai_date`)
2. **Webhook ไม่ได้ยิงอัตโนมัติเมื่อออกใบเสร็จจริง**:
   - `FinanceWebhookDispatcher` ถูกสร้างใน `MainWindow` และส่งเข้า `SmartReceiptPOSView(webhook=...)` แล้ว แต่จากการค้นหาทุกจุดเรียก `notify_event_async` ในโฟลเดอร์ `ui/` พบว่าถูกเรียกเฉพาะปุ่มทดสอบ **`test_webhook_ping()`** (`ui/pos_view.py:3640`) และ **`test_webhook_connection()`** (`ui/settings_view.py:1785`) เท่านั้น ยังไม่ได้ต่อเข้ากับ `issue_receipt_and_export()`, `save_receipt_only()` หรือ `issue_batch_classroom_receipts()`
3. **Hidden Patch-Seam Coupling กับ `ui/views.py` Facade**:
   - ตอน Refactor แยก `ui/views.py` ออกเป็น 5 ไฟล์ย่อย (`pos_view.py`, `students_view.py`, `receipt_register_view.py`, `settings_view.py`, `course_registration_view.py`) มีการทำ Compatibility Facade ใน `ui/views.py` และบางไฟล์ย่อยมี Import ซ้ำซ้อน (เช่น ทุก View ย่อย import `FinanceWebhookDispatcher` ที่บรรทัด 32 แม้ไม่ได้ใช้งานจริง เช่น `course_registration_view.py`, `receipt_register_view.py`, `students_view.py`) เพื่อให้เทสต์ที่ patch `ui.views.*` ยังทำงานได้
4. **Dual-Write Legacy Mirror บนตาราง `students`**:
   - เพื่อคงความเข้ากันได้ย้อนหลัง ตาราง `students` ยังเก็บคอลัมน์ `paid_amount` และ `status` ซ้ำกับตาราง `student_enrollments` ของภาคเรียนปัจจุบัน ทำให้ทุกจุดที่ออกบิล (`issue_flexible_receipt`, `issue_batch_class_receipts`), ยกเลิกบิล (`void_receipt`), เปิดเทอมใหม่ (`open_new_academic_term`) และสลับเทอม (`switch_active_term`) ต้องอัปเดตทั้ง 2 ตารางให้ตรงกันเสมอ หากลืมอัปเดตที่ใดที่หนึ่งข้อมูลจะไม่สอดคล้องกัน
5. **SQL Foreign Key จริงมีเพียง 2 จุด (ส่วนที่เหลือเป็น Logical Reference)**:
   - ใน 11 ตาราง มี SQL `FOREIGN KEY ... ON DELETE CASCADE` จริงเฉพาะ `student_enrollments.student_id -> students.id` และ `receipt_items.receipt_id -> receipts.id` ส่วนความสัมพันธ์อื่น (เช่น `receipts.student_code`, `student_course_registrations.student_code`, `term_code`) เป็น Logical Reference เพื่อความยืดหยุ่น (เช่น ใบเสร็จบุคคลภายนอก `EXTERNAL` หรือการเก็บ Snapshot เมื่อนักศึกษาจบการศึกษา) แต่ทำให้ต้องระวังความสมบูรณ์ของข้อมูลที่ชั้น Application
6. **UI Blocking I/O บน Main Thread**:
   - การสร้างไฟล์ PDF/DOCX/Excel จำนวนมาก (เช่น ออกใบเสร็จยกห้อง 40 คน + สร้างภาพ PNG 40 ใบ) หรือการสแกนโฟลเดอร์คลังภาพขนาดใหญ่ ยังรันแบบ Synchronous บน Tk Main Thread ทำให้หน้าจออาจค้างชั่วคราวขณะทำงานหนัก
7. **เอกสารเดิม (`README.md` / `docs/DOCUMENTATION.md`) ล้าสมัยบางส่วน**:
   - ยังอ้างชื่อไฟล์ `test_suite.py` เดิม, ระบุว่ามี Index 8 ตัว (ปัจจุบันมี 17 ตัว), และยังเขียนว่า View ทั้ง 5 อยู่ใน `ui/views.py` (เอกสารชุด Reverse Engineering นี้แก้ไขให้ตรงกับโค้ดปัจจุบันแล้ว)

---

## 11.3 ข้อจำกัด ความเสี่ยง และแนวทาง Refactor / พอร์ตระบบ

### ข้อจำกัดและความเสี่ยงหลักของสถาปัตยกรรมปัจจุบัน

| ด้าน | ข้อจำกัด / ความเสี่ยง | ผลกระทบเมื่อใช้งานจริงในวิทยาลัยฯ |
| :--- | :--- | :--- |
| **Multi-User Concurrency** | SQLite WAL รองรับหลาย Reader แต่มีได้เพียง **1 Writer ต่อครั้ง** บนเครื่องเดียว (ไม่เหมาะกับการแชร์ไฟล์ `.db` ผ่าน SMB Network Drive) | หากเปิดเคาน์เตอร์รับชำระพร้อมกัน 2–5 เครื่องพร้อมกัน เครื่องจะไม่สามารถแชร์ฐานข้อมูลเดียวกันแบบ Real-time ได้ |
| **Platform Lock-in** | ผูกกับ Windows (`ctypes.windll`, Win32 Mutex, `os.startfile`, Inno Setup) และ Desktop GUI (`CustomTkinter`) | ไม่สามารถให้ผู้บริหารดู Dashboard จากมือถือ หรือให้นักศึกษาตรวจสอบใบเสร็จออนไลน์ได้ |
| **Maintainability** | `core/database.py` (4,130 บรรทัด) และ `ui/pos_view.py` (3,798 บรรทัด) ใหญ่เกินกว่าที่นักพัฒนาคนใหม่จะแก้ได้อย่างมั่นใจโดยไม่กระทบจุดอื่น | เพิ่มโอกาสเกิด Regression และทำให้ Code Review ยากขึ้น |
| **Config & State** | `self.config` เป็น Python `dict` ที่ส่งต่อแบบ Mutable Reference ข้ามทุก View | หาก View ใดแก้ key โดยลืมเรียก `save_config()` หรือ `on_config_updated()` สถานะในหน่วยความจำกับไฟล์ `config.json` จะไม่ตรงกัน |

### แนวทาง Refactor ระยะสั้น (ทำได้ทันทีโดยไม่พังระบบเดิม)

1. **แยก `DatabaseManager` เป็น Repository Modules (ยังคง Facade เดิมไว้)**:
   - แยก `core/database.py` ออกเป็น `core/repositories/` (`students_repo.py`, `receipts_repo.py`, `terms_repo.py`, `audit_repo.py`, `analytics_repo.py`) แล้วให้ `DatabaseManager` ทำหน้าที่เป็น Facade ถือ Connection และ Delegate ไปยัง Repository ย่อย เพื่อให้เทสต์ทั้ง 174 ตัวผ่านเหมือนเดิม 100%
2. **แยก `SmartReceiptPOSView` ออกเป็น Sub-Panels**:
   - แยก `ui/pos_view.py` เป็น `pos_standard_panel.py`, `pos_advanced_panel.py`, และ `pos_cart_controller.py`
3. **ต่อ Webhook ให้ทำงานจริงตอนออก/ยกเลิกใบเสร็จ + ลบ Import ค้าง**:
   - เรียก `self.webhook.notify_event_async(...)` ใน `issue_receipt_and_export()`, `save_receipt_only()` และ `void_by_number()` เมื่อ `webhook_enabled=True` และลบ `FinanceWebhookDispatcher` ที่ไม่ได้ใช้ออกจากไฟล์ View อื่น
4. **ย้าย Batch Export / Image Sync ไป Background Worker Thread**:
   - ใช้ `threading.Thread` + Progress Modal + `root.after(0, ...)` เพื่อไม่ให้หน้าจอค้างตอนออกใบเสร็จยกห้อง

### แนวทางพอร์ตระบบไป Web / Mobile / PostgreSQL (ระยะกลาง–ยาว)

```mermaid
flowchart LR
    subgraph Clients ["Clients (Multi-Platform)"]
        WEB["Web Admin & POS\n(React / Next.js / Vue)"]
        MOB["Mobile Dashboard / Student App\n(Flutter / PWA)"]
        DESK["Optional Desktop POS\n(Electron / Tauri / Thin Client)"]
    end

    subgraph API ["Backend API Layer (Python FastAPI)"]
        AUTH["JWT / Session Auth\n(Reuse core/security.py PBKDF2 + RBAC)"]
        SVC["Domain Services\n(Reuse Thai Baht/Date, Exporters, Audit Chain)"]
        ORM["SQLAlchemy 2.0 + Alembic Migrations"]
    end

    subgraph Data ["Enterprise Data & Storage"]
        PG[("PostgreSQL\n(ACID, Row Locking, Multi-Cashier)")]
        OBJ[("S3 / MinIO Object Storage\n(แทนโฟลเดอร์คลังภาพ Local)")]
    end

    Clients -->|REST / HTTPS| API
    SVC --> ORM --> PG
    SVC --> OBJ
```

**สิ่งสำคัญที่ต้องเปลี่ยนเมื่อย้ายจาก SQLite → PostgreSQL:**
1. **แทนที่ `sqlite3` ด้วย SQLAlchemy (หรือ `psycopg` + Query Builder)** และใช้ **Alembic** จัดการ Schema Migration แทน `ALTER TABLE` แบบเขียนมือใน `initialize_schema()`
2. **แทนที่ SQLite UDFs (`sqlite_normalize_date`, `sqlite_thai_date`)** ด้วยคอลัมน์ `DATE`/`TIMESTAMPTZ` มาตรฐานของ PostgreSQL + Index บนคอลัมน์วันที่ (ทำให้ค้นหาช่วงวันที่เร็วขึ้นหลายสิบเท่าโดยไม่ต้อง Full Table Scan)
3. **จัดการเลขที่ใบเสร็จพร้อมกันหลายคน (Concurrent Sequence)**: ใช้ PostgreSQL `SEQUENCE` หรือ `SELECT ... FOR UPDATE` บนตาราง `receipt_sequences` เพื่อป้องกัน 2 เคาน์เตอร์ออกเลขที่ใบเสร็จชนกัน
4. **นำโค้ดที่ Reuse ได้ทันทีไปใช้ใน Backend ใหม่**: `core/security.py` (PBKDF2/RBAC/PDPA), ฟังก์ชันคำนวณบาทไทย/วันที่ใน `core/config.py`, อัลกอริทึม `compute_student_promotion()`, และโมดูล `exporters/` ทั้งหมด (PDF, DOCX, Excel, Image, Webhook) สามารถนำมาใช้ใน FastAPI Service ได้แทบไม่ต้องเขียนใหม่เลย!

---

> 🧭 **นำทางเอกสาร:** [← บทที่ 10: เอกสารและไปป์ไลน์รายงาน ปวช./ปวส.](./10_docs_and_spvc_pipeline.md) | [🏠 สารบัญหลัก](./README.md) | [บทที่ 1: เริ่มอ่านใหม่ตั้งแต่ต้น →](./01_architecture_overview.md)
