# บทที่ 8: ชุดทดสอบอัตโนมัติ (Automated Testing Suite)

> 🧭 **นำทางเอกสาร:** [← บทที่ 7ข: Feature Views](./07b_ui_feature_views.md) | [🏠 สารบัญหลัก](./README.md) | [บทที่ 9: Build และ Windows Installer →](./09_build_and_installer.md)

ชุดทดสอบอัตโนมัติของ `CollegeFinanceGodApp` เป็นหัวใจสำคัญที่ช่วยยืนยันว่าโค้ดกว่า 20,000 บรรทัด (ทั้ง Backend, Exporters, และ GUI CustomTkinter) ยังคงทำงานถูกต้องหลังการแก้ไขหรือ Refactor ทุกครั้ง บทนี้จะสรุปภาพรวมของ **8 ไฟล์ทดสอบหลักใน `tests/` (รวม 174 เทสต์)** พร้อมเทคนิคการทำ Isolation, Mock และ Headless-Style UI Testing ที่โปรเจคนี้ใช้งานจริง

---

## 8.1 ภาพรวม Test Suite ทั้ง 8 ไฟล์ใน `tests/`

โปรเจคใช้มาตรฐาน `unittest.TestCase` ของ Python ควบคู่กับตัวรัน `pytest` (`pytest==8.3.4` ใน `requirements.txt`) โดยมีไฟล์ทดสอบหลักในโฟลเดอร์ `tests/` จำนวน **8 ไฟล์ รวม 174 เทสต์** (และหากรัน `pytest` จากรากโปรเจคโดยไม่ระบุโฟลเดอร์ จะรวมชุดทดสอบของไปป์ไลน์เอกสาร `SPVC_Document/spvc-project-doc/tests/test_spvc_pipeline.py` อีก **55 เทสต์** เป็น **229 เทสต์** ทั้งหมด)

| ไฟล์ทดสอบ | จำนวนเทสต์ | คลาสทดสอบหลัก | ขอบเขตและสิ่งที่ตรวจสอบ |
| :--- | :---: | :--- | :--- |
| `tests/test_core_suite.py` | **35** | `TestCoreModels` (3), `TestSecurityManager` (6), `TestCoreConfig` (7), `TestDatabaseManagerCore` (19) | Dataclasses (`UserSession`, `StudentRecord.balance`, `TransactionRecord`), `PBKDF2` hashing & edge cases, RBAC 3 บทบาท, PDPA masking เลขบัตร/บัญชี, `thai_baht_text` (รวมขอบล้าน `1000001` = "หนึ่งล้านเอ็ดบาทถ้วน"), `parse_date_robust`, Config load/save, SQLite Backup/ZIP/Restore, CRUD นักศึกษา/ค่าธรรมเนียม/ตัวเลือก/รายวิชา, Bulk CSV import (UTF-8-SIG & CP874 fallback), ออกใบเสร็จเดี่ยว/ยกห้อง, `Void`, SHA-256 Audit Hash Chain + tamper detection, `ReceiptNumberError` (`EMPTY`/`DUPLICATE`/`OUT_OF_RANGE`), Auto-migration บัญชี `auditor`, และการบังคับสิทธิ์ RBAC ที่ชั้น DB |
| `tests/test_exporters_suite.py` | **36** | `TestBaseFinanceExporter` (6), `TestFinanceWebhookDispatcher` (7), `TestExcelFinanceExporter` (5), `TestDocxReceiptExporter` (8), `TestPdfReceiptExporter` (10) | `BaseFinanceExporter` ABC & `safe_float`/`safe_int`/`safe_str`, Webhook async thread + HTTP 200/500/`URLError`/faulty callback isolation, Excel 3 ชีต + **Streaming Mode (>5,000 แถว)** + Dashboard Excel, DOCX (`CLASSIC`/`MODERN`/`VOIDED`/อศท.28/Daily Closing/`export_batch`), PDF (`%PDF-` header, `CLASSIC`/`MODERN`/`VOIDED`/อศท.28/Daily Closing/Batch/ข้อความไทยยาว 17 รายการ) |
| `tests/test_ui_suite.py` | **40** | `BaseUITestCase` + 15 คลาส (`TestAppTheme`, `TestIconManager`, `TestModernNotifications`, `TestUIComponents`, `TestLoginWindow`, `TestDashboardView`, `TestBatchClassReceiptView`, `TestSmartReceiptPOSView`, `TestStudentAndFeeCatalogView`, `TestReceiptRegisterView`, `TestSettingsAndBackupView`, `TestCourseRegistrationView`, `TestReceiptGalleryView`, `TestMainWindow`, `TestRBACPDPAAndWebhookFixes`) | ธีม `AppTheme` (`RADIUS=0`, `Leelawadee UI`), การสร้าง/แคชไอคอน PNG, `ModernDialog`/`ModernToast`/`highlight_missing_field`, `SearchableDropdown`, `DataTable` pagination & Ctrl+A, ทุกหน้าจอ Feature View, การเปลี่ยนแท็บใน `MainWindow` (`on_show` → `ensure_page_ready` → `tkraise`), `ReceiptNumberResolutionDialog`, การล็อกสิทธิ์ UI ตาม RBAC 3 บทบาท และการรักษาเลขบัตรประชาชน 13 หลักไม่ให้ถูกทับด้วยค่า Mask ตอนแก้ไขนักศึกษา |
| `tests/test_receipt_gallery.py` | **13** | `TestReceiptGallery` (13) | นามสกุลภาพที่รองรับ (`SUPPORTED_IMAGE_EXTS`), สกัดเลขที่ใบเสร็จจากชื่อไฟล์, สแกนโฟลเดอร์แบบ Recursive/Non-recursive, จัดการ `PermissionError`, Filter & Facets, Copy/Move/Rename/Delete พร้อม **Path Traversal Guard (`allowed_root`)**, `migrate_receipt_folder`, Normalization & Fuzzy matching (`69/0001` ↔ `69-1`, `RC-00125` ↔ `RC125`), `ensure_receipt_image` (สร้าง A4 PNG `1240×1754`), `sync_receipt_image` ตอน Void (mtime ใหม่กว่าและไบต์เปลี่ยน), และ `sync_batch_receipt_images` |
| `tests/test_receipt_linkage.py` | **8** | `TestReceiptHistoryGalleryLinkage` (8) | ทดสอบ End-to-End การเชื่อมโยงไป-กลับระหว่าง **ประวัติใบเสร็จ (`ReceiptRegisterView`) ↔ คลังภาพใบเสร็จ (`ReceiptGalleryView`)** ผ่าน `MainWindow`: Auto-generate PNG เมื่อคลิกจากประวัติ, Deep-link ข้ามหน้า Pagination (>40 ภาพ / >100 แถว) + ล้างตัวกรองที่บังอยู่ + เปิด `recursive` อัตโนมัติ, Flush การ์ดเกิน `CARD_BATCH_SIZE=12`, ซิงก์ภาพทับเมื่อ Void/Reprint แล้ว Preview โหลดใหม่ใน `on_show()`, และ POS/Batch auto-sync |
| `tests/test_new_academic_year.py` | **13** | `TestDynamicBuddhistYearDefaults` (4), `TestPerTermEnrollmentsBackend` (3), `TestStudentYearPromotion` (2), `TestUILiveSyncAndAcademicYearModals` (4) | ทดสอบระบบขึ้นปีการศึกษาใหม่ครบ 4 ด้าน: (1) ปี พ.ศ. ไดนามิกด้วย `_FixedDateTime` (จำลองปี 2030/2573) + **AST Static Audit** ยืนยันว่าไม่มีสตริง `"2569"`/`"1/2569"` Hardcode หลงเหลือใน `core/`, `ui/`, `exporters/`, (2) การแยกสถานะจ่ายเงินรายเทอมใน `student_enrollments` + Legacy backfill + Void แยกเทอม, (3) `compute_student_promotion` / `preview_promote_students` / `promote_students` (คงชื่อห้อง/ทวิภาคี, จบการศึกษา ปวช.3/ปวส.2/ทล.บ.2 โดยไม่ลบประวัติการเงิน), (4) การกระจาย Config สด (`MainWindow.on_config_updated`) + Re-entrancy guard + Modal เปิดเทอม/เลื่อนชั้น |
| `tests/test_error_log_and_mutex.py` | **4** | `ErrorLogPathTests` (3), `SingleInstanceMutexTests` (1) | พาธ `data/error_log.txt`, การเขียนต่อท้าย (`append_error_log`), ความปลอดภัยไม่ให้ Raise เมื่อเขียนไฟล์ไม่ได้, และ `main.acquire_single_instance_mutex()` แบบ Idempotent บน Windows |
| `tests/test_tutorial.py` | **25** | `TestTutorialConfig` (2), `TestTutorialStepsAndFiltering` (4), `TestTutorialWelcomeDialog` (5), `TestInteractiveTutorialManager` (8), `TestMainWindowTutorialIntegration` (6) | ค่า `tutorial_completed`, การกรองขั้นตอนตาม `show_course_registration` และ Role, `TutorialWelcomeDialog` (start/skip/pending `after` cleanup/unviewable parent grab guard), `TutorialOverlay` (ตรวจสอบว่า `_root()` ของ Tkinter ไม่ถูกบัง, กด `Escape` ปิด Scrim, Spotlight positioning ไม่ทับ Sidebar `x >= 276`, คลิกพื้นที่มืดเพื่อไปขั้นถัดไป, Re-entrant rapid stepping ยกเลิก timer เก่า, `flush_ui_rendering`), และการเชื่อมกับ `MainWindow` ครบทั้ง 10 ขั้นตอน |

---

## 8.2 เทคนิค Mock / Isolation / Headless UI Testing และวิธีรัน pytest

การทดสอบแอป Desktop ที่ใช้ CustomTkinter + SQLite + File System + Network ให้รันได้เร็ว เสถียร และไม่ทิ้งขยะไว้บนเครื่อง ต้องอาศัยเทคนิคเฉพาะทางหลายอย่างที่ฝังอยู่ในชุดทดสอบนี้:

### 1. สถาปัตยกรรม Shared Tk Root (`BaseUITestCase`)

ปัญหาคลาสสิกของ Tkinter/CustomTkinter บน Windows คือถ้าสร้างและทำลาย `ctk.CTk()` ใหม่ทุก TestCase จะเกิด Tcl/Tk crash (`can't invoke command` หรือ memory corruption) ได้ง่าย

โปรเจคนี้แก้ปัญหาใน `tests/test_ui_suite.py` (และแชร์ให้ `test_receipt_linkage.py`, `test_new_academic_year.py`, `test_tutorial.py` เรียกใช้ร่วมกัน) ด้วยรูปแบบ **Module-Level Singleton Hidden Root**:

```mermaid
flowchart LR
    A["กำหนด TCL_LIBRARY / TK_LIBRARY\nจากโฟลเดอร์ Python บน Windows"] --> B["get_module_root()\nสร้าง ctk.CTk() ครั้งเดียว + .withdraw()"]
    B --> C["TestCase 1..N\nสร้าง View/Widget ภายใต้ self.root"]
    C --> D["BaseUITestCase.tearDown()\nทำลายเฉพาะ child widgets ของ root"]
    D --> E["atexit.register(destroy_module_root)\nยกเลิก after() ค้างทั้งหมด แล้ว destroy root"]
```

- **ซ่อนหน้าต่าง (Headless-Style)**: ใช้ `_MODULE_ROOT.withdraw()` (หรือสร้าง `CTkToplevel` พร้อม `host.attributes("-alpha", 0.0)` ในเทสต์ที่ต้องวัดพิกัดจริงอย่าง `test_tutorial.py`) เพื่อให้คำนวณ Layout/Geometry ได้จริงโดยไม่กระพริบหน้าต่างรบกวนหน้าจอผู้ใช้
- **ล้าง `after` timers ก่อนปิด**: `destroy_module_root()` วนเรียก `root.tk.call("after", "info")` แล้วยกเลิกทุก timer เพื่อไม่ให้เกิด `invalid command name` หลังจบกระบวนการ

### 2. เทคนิค Isolation & Mocking ที่ใช้จริงในแต่ละเลเยอร์

| เลเยอร์ / สถานการณ์ | เทคนิคที่ใช้ในชุดทดสอบ | ตัวอย่างจากโค้ดจริง |
| :--- | :--- | :--- |
| **Database & File System** | สร้างโฟลเดอร์ชั่วคราวใหม่ทุกเทสต์ด้วย `tempfile.mkdtemp()` + `DatabaseManager(db_path)` และลบทิ้งใน `tearDown()` ด้วย `shutil.rmtree(..., ignore_errors=True)` | แยก DB ของทุกเทสต์ออกจาก `data/college_finance.db` 100% |
| **Modal Dialogs & File Pickers** | ใช้ `unittest.mock.patch` บล็อก `wait_window`, `filedialog.asksaveasfilename`, `filedialog.askdirectory`, `messagebox.*`, `os.startfile` และ `save_config` | `patch("ui.views.filedialog.asksaveasfilename", return_value=out_pdf)` — ทำให้เทสต์กดออกใบเสร็จและส่งออกไฟล์ PDF/Excel จริงลง `temp_dir` ได้โดยไม่ติดหน้าต่างค้างรอคนคลิก |
| **Patch Seam ผ่าน `ui.views`** | เนื่องจาก `ui/views.py` ทำหน้าที่เป็น Compatibility Facade ที่ re-export `messagebox`, `filedialog`, `save_config`, `open_document_file`, `show_toast` เทสต์จึงสามารถ patch ที่ `ui.views.*` ได้จากจุดเดียว | `patch("ui.views.save_config")`, `patch("ui.views.ask_receipt_number_resolution")` |
| **Network (Webhook)** | Patch `urllib.request.urlopen` ด้วย `MagicMock` และสั่ง `thread.join(timeout=3.0)` เพื่อรอ Background Thread จบอย่างแม่นยำ | ทดสอบทั้ง HTTP 200, `HTTPError(500)`, `URLError` และ Callback ที่พังโดยไม่ยิงเน็ตจริง |
| **System Clock (อนาคต พ.ศ. 2573)** | สร้าง Subclass `_FixedDateTime(datetime.datetime)` แล้ว `patch.object(cfg_mod.datetime, "datetime", _FixedDateTime)` | พิสูจน์ว่าปี พ.ศ. ใน `config.py` และ Exporters คำนวณตามเวลาจริง ไม่ใช่ค่าตายตัว |
| **AST Static Code Audit** | ใช้โมดูล `ast` ของ Python ไล่ตรวจ Syntax Tree ของไฟล์ `.py` ทุกไฟล์ใน `core/`, `ui/`, `exporters/` | `test_no_hardcoded_runtime_2569_defaults_in_source_trees` ตรวจจับค่า `"2569"` ที่ไม่ใช่ Docstring |
| **Tk Callback Exception Trap** | ดัก `self.root.report_callback_exception` เก็บ error ใส่ list `errors` แล้ว `assertEqual(errors, [])` | จับบั๊กที่ปกติ Tkinter จะกลืนลง stderr แล้วไม่ทำให้ test fail (ใช้ใน `test_tutorial.py`) |

### 3. วิธีรัน `pytest` และ `unittest` ในโปรเจคนี้

```powershell
# 1. รันชุดทดสอบแอปหลักทั้งหมด 8 ไฟล์ (174 เทสต์)
python -m pytest tests/ -v

# 2. รันแบบย่อดูผลเร็ว (Quiet mode)
python -m pytest tests/ -q

# 3. รันเฉพาะไฟล์หรือเฉพาะเทสต์ที่กำลังแก้ไข
python -m pytest tests/test_core_suite.py -v
python -m pytest tests/test_ui_suite.py -k "rbac or pdpa" -v

# 4. รันรวมทั้งหมดทั้งแอป + ไปป์ไลน์เอกสาร SPVC (229 เทสต์)
python -m pytest -q

# 5. รันแยกไฟล์ด้วย unittest โดยตรง (ไม่ต้องติดตั้ง pytest)
python tests/test_core_suite.py
```

> 💡 **ข้อควรรู้เมื่อจะแก้โค้ด / Reverse Engineering Notes**
> - **ถ้าแก้ชื่อหรือตำแหน่งของ `messagebox` / `save_config` ใน View ใหม่**: ต้องระวังว่าเทสต์เก่าจำนวนมาก patch ที่ `ui.views.messagebox` หรือ `ui.views.save_config` หากใน View ย่อย import แยกโดยไม่ผ่าน `ui/views.py` เทสต์เหล่านั้นอาจติด Modal จริงจนค้างได้
> - **เมื่อเพิ่มฟีเจอร์ที่มีปี พ.ศ.**: อย่าใส่สตริง `"2569"` หรือ `"1/2569"` เป็นค่า Default ในโค้ด เพราะ `test_no_hardcoded_runtime_2569_defaults_in_source_trees` จะจับและสั่ง Fail ทันที ให้เรียก `get_current_buddhist_year()` หรือ `get_default_term()` จาก `core/config.py` แทน
> - **เมื่อเพิ่ม Widget เป้าหมายใน Tutorial**: `test_all_tutorial_steps_resolve_actual_view_target_widgets` จะบังคับว่าทุก `TutorialStep.target_attr` ต้อง resolve ได้ Widget จริงใน View นั้น ๆ ห้าม Fallback กลับไปที่ปุ่ม Sidebar หรือ `content_area`

---

> 🧭 **นำทางเอกสาร:** [← บทที่ 7ข: Feature Views](./07b_ui_feature_views.md) | [🏠 สารบัญหลัก](./README.md) | [บทที่ 9: Build และ Windows Installer →](./09_build_and_installer.md)
