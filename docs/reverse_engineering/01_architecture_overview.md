[สารบัญหลัก](./README.md) | [บทถัดไป (02): การตั้งค่า ระบบวันที่ และ Backup/Restore](./02_config_and_backup.md)

---

# บทที่ 1: ภาพรวมสถาปัตยกรรมและวงจรชีวิตแอปพลิเคชัน (Architecture Overview & Application Lifecycle)

> **เป้าหมายของบทนี้:** ปูพื้นฐานการแกะรอย (Reverse Engineering) ระบบ **CollegeFinanceGodApp / SPVC Smart Tuition & Receipt System** ตั้งแต่แผนที่โฟลเดอร์ทั้งหมด, Tech Stack ที่ใช้, ลำดับการทำงานตั้งแต่วินาทีแรกที่ดับเบิลคลิกเปิดโปรแกรมใน `main.py` ไปจนถึงกลไกจัดการ Path ระหว่างโหมดพัฒนา (Source Mode) กับโหมดติดตั้งใช้งานจริง (PyInstaller Frozen Mode)

---

## 1.1 โครงสร้างโฟลเดอร์และบทบาทของแต่ละ Layer

ระบบนี้ถูกออกแบบเป็น **Desktop Application แบบ Layered Architecture (Monolithic Desktop App)** ที่แยกความรับผิดชอบออกเป็นชั้น (Layers) อย่างชัดเจน เพื่อให้ทดสอบ Logic หลัก (`core/`) และตัวส่งออกเอกสาร (`exporters/`) ได้โดยไม่ต้องเปิดหน้าต่าง GUI (`ui/`)

```mermaid
flowchart TB
    Entry["main.py<br/>(Entry Point, Win32 Setup, Lifecycle Loop)"]
    UI["ui/<br/>(Presentation Layer: CustomTkinter Views & Components)"]
    Core["core/<br/>(Domain & Data Layer: Config, Security, DB, Models, Gallery)"]
    Exp["exporters/<br/>(Output Layer: PDF, DOCX, Excel, Image, Webhook)"]
    Data["data/ & config.json<br/>(SQLite DB, Fonts, Garuda Emblem, Backups, Evidence)"]
    Ops["installer/ & tests/<br/>(Packaging, Inno Setup, Pytest Suite)"]
    Docs["docs/ & SPVC_Document/<br/>(คู่มือระบบ & ไปป์ไลน์เอกสารโครงงาน ปวช./ปวส.)"]

    Entry --> UI
    Entry --> Core
    UI --> Core
    UI --> Exp
    Exp --> Core
    Core --> Data
    Ops -.-> Entry
    Docs -.-> Core
```

### ตารางสรุปบทบาทของแต่ละโฟลเดอร์และไฟล์หลัก

| เส้นทาง (Path) | บทบาท (Layer / Responsibility) | ไฟล์สำคัญภายใน |
| :--- | :--- | :--- |
| **`main.py`** | **Application Entry Point & Controller** — ตั้งค่า Win32 DPI, AppUserModelID, Mutex, Stream Guard และคุมลูป `SetupWizard -> Login -> MainWindow -> Logout/Exit` | `CollegeFinanceGodApp`, `acquire_single_instance_mutex`, `DummyStream`, `main()` |
| **`core/`** | **Core Domain, Security & Persistence Layer** — หัวใจของระบบ ไม่มีโค้ด GUI ปะปน | `config.py` (ตั้งค่า/วันที่/Backup), `security.py` (PBKDF2/RBAC/PDPA), `models.py` (Dataclasses), `database.py` (SQLite/PostgreSQL + Business Logic), `receipt_gallery.py` (สแกนและจับคู่ภาพใบเสร็จ) |
| **`ui/`** | **Desktop Presentation Layer** — ส่วนติดต่อผู้ใช้ทั้งหมดสร้างด้วย CustomTkinter + Tkinter | `main_window.py` (Shell หลัก + Sidebar), `login_window.py`, `setup_wizard.py`, `theme.py`, `icon_manager.py`, `components.py`, `notifications.py`, `tutorial_overlay.py`, `dashboard_view.py`, `pos_view.py`, `batch_class_view.py`, `students_view.py`, `receipt_register_view.py`, `receipt_gallery_view.py`, `course_registration_view.py`, `settings_view.py`, `views.py`, `view_helpers.py` |
| **`exporters/`** | **Document & Integration Layer** — สร้างเอกสารราชการและส่งการแจ้งเตือนภายนอก | `base.py`, `pdf_exporter.py` (fpdf2), `docx_exporter.py` (python-docx), `excel_exporter.py` (openpyxl), `image_exporter.py` (Pillow), `webhook_exporter.py` (HTTP Webhook) |
| **`installer/`** | **Build & Distribution Pipeline** — สคริปต์แพ็กโปรแกรมเป็น `.exe` และตัวติดตั้ง Windows | `CollegeFinanceGodApp.spec` (PyInstaller onedir), `setup.iss` (Inno Setup 6), `build.ps1`, `version_info.txt`, `assets/` |
| **`tests/`** | **Automated Test Suite** — ชุดทดสอบอัตโนมัติครอบคลุม Core, Exporters, UI และ Mutex/Error Log | `test_core_suite.py`, `test_exporters_suite.py`, `test_ui_suite.py`, `test_error_log_and_mutex.py`, `test_new_academic_year.py`, `test_receipt_gallery.py`, `test_receipt_linkage.py`, `test_tutorial.py` |
| **`docs/`** | **System Documentation** — เอกสารประกอบระบบและชุดเอกสาร Reverse Engineering นี้ | `DOCUMENTATION.md`, `generate_doc_html.py`, `reverse_engineering/` |
| **`SPVC_Document/`** | **Academic Project Documentation Pipeline** — ไปป์ไลน์สร้างรายงานโครงงาน ปวช./ปวส. (สอศ.) | `spvc-project-doc/` (Skill + Scripts), `user_inputs/`, `output/`, คู่มือ Zero-Vision และเอกสารร่างโครงงาน |
| **`data/` & `sample_imports/`** | **Runtime Data & Sample Fixtures** — ฟอนต์ไทยราชการ (`THSarabunNew`, `THSarabun`), ตราครุฑ (`garuda_emblem.png`), ฐานข้อมูล SQLite (`college_finance.db`), ไฟล์ตัวอย่างสำหรับนำเข้านักศึกษา | `data/fonts/`, `data/garuda_emblem.png`, `data/college_finance.db`, `data/backups/`, `data/evidence/` |

> **ข้อควรรู้เมื่อจะแก้โค้ด (Reverse Engineering Notes):**
> 1. ไฟล์ `ui/views.py` ทำหน้าที่เป็น **Re-export Facade** (รวม import ของ View ต่าง ๆ เช่น `SmartReceiptPOSView`, `StudentAndFeeCatalogView`, `ReceiptRegisterView`, `SettingsAndBackupView`, `CourseRegistrationView`) เพื่อให้ `ui/main_window.py` import ได้จากจุดเดียว
> 2. อย่า import โมดูลจาก `ui/` เข้าไปใน `core/` เด็ดขาด เพราะจะทำให้เกิด Circular Import และทำให้รัน Unit Test บนเครื่องที่ไม่มี Display (Headless) พังได้

---

## 1.2 Tech Stack & Dependencies (`requirements.txt`)

โปรเจกต์นี้ปักหมุดเวอร์ชัน (Pinned Versions) ของไลบรารีภายนอกทั้งหมดไว้ใน `requirements.txt` อย่างชัดเจนจำนวน **8 แพ็กเกจ** เพื่อให้การ Build ด้วย PyInstaller ทำซ้ำได้ตรงกันทุกเครื่อง (Reproducible Build):

```text
# Core Desktop GUI & Image Processing
customtkinter==6.0.0
Pillow==12.2.0

# Document & Report Exporters (PDF, Word, Excel)
fpdf2==2.8.9
python-docx==1.2.0
openpyxl==3.1.5

# Optional Enterprise Database (PostgreSQL)
psycopg2-binary==2.9.12

# Packaging & Automated Testing
pyinstaller==6.10.0
pytest==8.3.4
```

### บทบาทของแต่ละไลบรารีและ Standard Library ที่ใช้ร่วมกัน

| หมวดหมู่ | ไลบรารี / โมดูล | เวอร์ชัน | หน้าที่หลักในโปรเจกต์ |
| :--- | :--- | :--- | :--- |
| **Desktop GUI** | `customtkinter` + `tkinter` (stdlib) | `6.0.0` | สร้างหน้าต่างและ Widget สมัยใหม่บนฐาน Tkinter (โหมด Light + ธีมสีน้ำเงิน Corporate Navy) |
| **Image Processing** | `Pillow` (`PIL`) | `12.2.0` | เรนเดอร์ใบเสร็จเป็นรูปภาพ PNG/JPG, สร้าง Thumbnail ในคลังภาพใบเสร็จ และโหลดไอคอน PNG ของ Sidebar |
| **PDF Export** | `fpdf2` | `2.8.9` | สร้างไฟล์ PDF ใบเสร็จรับเงินราชการ รองรับฟอนต์ภาษาไทย TrueType (`THSarabunNew.ttf`) และตราครุฑ |
| **Word Export** | `python-docx` | `1.2.0` | สร้างใบเสร็จและรายงานในรูปแบบ `.docx` ให้เจ้าหน้าที่แก้ไขเพิ่มเติมใน Microsoft Word ได้ |
| **Excel Export/Import** | `openpyxl` | `3.1.5` | ส่งออกรายงานการเงิน/ปิดยอดประจำวันเป็น `.xlsx` และนำเข้ารายชื่อนักศึกษาแบบ Bulk Import |
| **Database** | `sqlite3` (stdlib) + `psycopg2-binary` | `2.9.12` | ใช้งาน **SQLite** เป็นค่าเริ่มต้น (Zero-Config, ไฟล์เดียวจบ) และรองรับการต่อ **PostgreSQL** เมื่อกำหนด `database_url` |
| **OS & Security** | `ctypes`, `hashlib`, `hmac`, `zipfile` (stdlib) | Built-in | เรียก Win32 API (DPI, AppUserModelID, Mutex), เข้ารหัสรหัสผ่าน PBKDF2-HMAC-SHA256 และบีบอัด Full Backup ZIP |
| **Build & Test** | `pyinstaller`, `pytest` | `6.10.0`, `8.3.4` | แพ็กเป็นไฟล์ `.exe` แบบ `onedir` (ผ่าน `installer/CollegeFinanceGodApp.spec`) และรันชุดทดสอบอัตโนมัติใน `tests/` |

> **ข้อควรรู้เมื่อจะแก้โค้ด (Reverse Engineering Notes):**
> ใน `installer/CollegeFinanceGodApp.spec` มีการระบุ `hiddenimports` ไว้ครบทั้ง `openpyxl`, `docx`, `fpdf`, `customtkinter`, `PIL`, `PIL._tkinter_finder`, `sqlite3`, `psycopg2` หากคุณเพิ่มไลบรารีใหม่ที่มี Dynamic Import ต้องเพิ่มชื่อโมดูลใน `hiddenimports` ด้วย ไม่อย่างนั้นรันจาก Source จะผ่าน แต่พอบิลด์ `.exe` จะเจอ `ModuleNotFoundError`

---

## 1.3 Application Lifecycle & Startup Flow (`main.py`)

เมื่อเปิดโปรแกรม Python จะเริ่มรัน `main.py` จากบนลงล่าง (Module-level initialization) ก่อนจะเข้าสู่ฟังก์ชัน `main()` ซึ่งมีรายละเอียดเชิงเทคนิคบน Windows หลายจุดที่ออกแบบมาเพื่อแก้ปัญหาจริงของ Desktop App

### ลำดับการทำงานแบบเต็ม (Startup & Main Loop Flow)

```mermaid
flowchart TD
    Start(["เริ่มรัน main.py"]) --> Win32["Module Init (Win32 เท่านั้น)<br/>1. SetProcessDpiAwareness(2) -> fallback SetProcessDPIAware()<br/>2. SetCurrentProcessExplicitAppUserModelID('spvc.collegefinance.godapp.2')"]
    Win32 --> PatchMB["patch_tkinter_messagebox()<br/>ครอบ messagebox ให้ใช้ธีมทันสมัย"]
    PatchMB --> StreamGuard{"sys.stdout is None?<br/>(PyInstaller console=False)"}
    StreamGuard -- "ใช่" --> Dummy["กำหนด sys.stdout & sys.stderr = DummyStream()"]
    StreamGuard -- "ไม่ใช่" --> LineBuf["sys.stdout.reconfigure(line_buffering=True)"]
    Dummy --> MainFn["เข้าสู่ main()"]
    LineBuf --> MainFn

    MainFn --> Mutex["acquire_single_instance_mutex('SPVC_SmartReceipt_Mutex')<br/>สร้าง Named Mutex ให้ Inno Setup ตรวจจับ"]
    Mutex --> InitApp["CollegeFinanceGodApp.__init__()<br/>- get_app_data_dir()<br/>- load_config()<br/>- DatabaseManager(db_path, database_url)<br/>- Sync active term กับ config['current_semester']"]
    InitApp --> CheckSetup{"config['setup_completed'] == True?"}
    CheckSetup -- "ไม่ใช่" --> Wizard["run_setup_wizard_if_needed()"]
    Wizard --> WizOK{"ตั้งค่าสำเร็จ?"}
    WizOK -- "ยกเลิก (False)" --> EndApp(["จบโปรแกรม"])
    WizOK -- "สำเร็จ (True)" --> CreateRoot["สร้าง Root Window เดียว: root = ctk.CTk()"]
    CheckSetup -- "ใช่" --> CreateRoot

    CreateRoot --> LoopStart["เข้าสู่ while True Loop"]
    LoopStart --> Login["LoginWindow(db, college_name, root=root).show()"]
    Login --> HasSession{"ได้ UserSession?"}
    HasSession -- "None (ปิดหน้าต่าง)" --> DestroyRoot["finally: root.destroy()"]
    HasSession -- "ได้ Session" --> MainWin["MainWindow(db, session, config, on_logout, root=root).show()"]
    MainWin --> CheckRelogin{"should_relogin == True?<br/>(กดปุ่มออกจากระบบ)"}
    CheckRelogin -- "ใช่" --> LoopStart
    CheckRelogin -- "ไม่ใช่ (กดปิดโปรแกรม)" --> DestroyRoot
    DestroyRoot --> EndApp

    InitApp -. "เกิด Exception" .-> ErrLog["บันทึก Traceback ลง app_data_dir/data/startup_error.log<br/>และแสดง mb.showerror()"]
    MainWin -. "เกิด Exception" .-> ErrLog
```

### เจาะลึก 6 กลไกสำคัญใน `main.py`

#### 1. Win32 DPI Awareness & AppUserModelID (`main.py:4-16`)
ก่อนที่จะ import `customtkinter` หรือสร้างหน้าต่างใด ๆ `main.py` จะเรียก Win32 API ผ่าน `ctypes`:
- **`SetProcessDpiAwareness(2)`** (`PROCESS_PER_MONITOR_DPI_AWARE`): ทำให้ฟอนต์และ UI คมชัดไม่เบลอบนจอความละเอียดสูง (125%, 150%, 4K) หรือเมื่อลากหน้าต่างข้ามจอมอนิเตอร์คนละความละเอียด หากเป็น Windows รุ่นเก่าที่ไม่รองรับ จะ fallback ไปเรียก `user32.SetProcessDPIAware()`
- **`SetCurrentProcessExplicitAppUserModelID("spvc.collegefinance.godapp.2")`**: ระบุตัวตนแอปบน Windows Taskbar ให้ตรงกับ `MyAppUserModelID` ใน `installer/setup.iss` เพื่อไม่ให้ Windows จัดกลุ่มไอคอนแอปไปรวมกับไอคอน `python.exe`

#### 2. MessageBox Monkey-Patching (`main.py:25`)
`patch_tkinter_messagebox()` ถูกเรียกตั้งแต่ระดับโมดูล เพื่อแทนที่ `tkinter.messagebox` ด้วย Dialog ธีมของแอปพลิเคชัน ทำให้ทุกโค้ดใน `ui/` ที่เรียก `messagebox.showinfo / showwarning / showerror` ได้หน้าตาที่สอดคล้องกันทั้งระบบ

#### 3. Named Windows Mutex สำหรับตัวติดตั้ง (`main.py:28-55`)
```python
SINGLE_INSTANCE_MUTEX_NAME = "SPVC_SmartReceipt_Mutex"
_single_instance_handle = None  # เก็บ Handle ไว้ตลอดอายุ Process
```
- ฟังก์ชัน `acquire_single_instance_mutex()` เรียก `kernel32.CreateMutexW(None, False, name)` และเก็บ `HANDLE` ไว้ในตัวแปร Global `_single_instance_handle` เพื่อไม่ให้ Garbage Collector ปิด Handle ก่อนโปรแกรมจบ
- **จุดสำคัญ:** Mutex นี้ **ไม่ได้บล็อกการเปิดแอปซ้ำซ้อน** (ไม่ได้เช็ก `ERROR_ALREADY_EXISTS` เพื่อปิดตัวเอง) แต่สร้างขึ้นเพื่อให้ **Inno Setup (`AppMutex=SPVC_SmartReceipt_Mutex` ใน `installer/setup.iss:44`)** ตรวจจับได้ว่าโปรแกรมกำลังเปิดอยู่ก่อนจะอัปเกรดหรือถอนการติดตั้ง

#### 4. `DummyStream` ป้องกัน Crash ในโหมด Windowed Executable (`main.py:58-71`)
เมื่อ Build ด้วย PyInstaller แบบ `console=False` (ไม่มีหน้าต่าง Command Prompt) ค่า `sys.stdout` และ `sys.stderr` บน Windows จะกลายเป็น `None` หากมีโค้ดส่วนใดเรียก `print(...)` หรือ `sys.stderr.write(...)` โปรแกรมจะแครชทันทีด้วย `AttributeError: 'NoneType' object has no attribute 'write'`
- `main.py` จึงเช็ก `if sys.stdout is None:` แล้วสวม `DummyStream()` ที่มีเมธอด `write()`, `flush()`, `reconfigure()` แบบไม่ทำอะไรแทนทั้ง `stdout` และ `stderr`
- ส่วนในโหมดพัฒนาที่มี Console จะตั้ง `sys.stdout.reconfigure(line_buffering=True)` เพื่อให้ Log แสดงผลทันทีไม่ต้องรอ Buffer เต็ม

#### 5. Single-Root Relogin/Exit Loop (`main.py:90-126`)
นี่คือสถาปัตยกรรมหน้าต่างที่น่าสนใจมากของโปรเจกต์นี้:
1. ใน `CollegeFinanceGodApp.__init__()`: โหลด `config.json`, สร้าง `DatabaseManager`, และตรวจสอบว่าภาคเรียนปัจจุบันในฐานข้อมูล (`get_active_term_code()`) ตรงกับ `config["current_semester"]` หรือไม่ ถ้าไม่ตรงจะเรียก `switch_active_term(..., create_if_missing=True, actor="SYSTEM", role="SYSTEM")` อัตโนมัติ
2. ใน `run()`:
   - หาก `config.get("setup_completed", False)` เป็น `False` จะเปิด **First-Run Setup Wizard** (`ui/setup_wizard.py`) 3 ขั้นตอนก่อน ถ้าผู้ใช้กดยกเลิก โปรแกรมจะ `return` ออกทันที
   - จากนั้นสร้าง `root = ctk.CTk()` **เพียงครั้งเดียว** แล้วแชร์ `root` เดียวกันนี้ให้กับทั้ง `LoginWindow` และ `MainWindow` ภายใน `while True:` Loop
   - เมื่อผู้ใช้กดปุ่ม **"ออกจากระบบ" (Logout)** ใน `MainWindow` ฟังก์ชัน `logout()` จะเรียก callback `_on_logout()` ซึ่งตั้งค่า `should_relogin = True` แล้วทำลายเฉพาะ `_shell_frame` + เรียก `self.root.quit()` เพื่อหลุดจาก `mainloop()` กลับไปเริ่มรอบใหม่ที่ `LoginWindow` โดยไม่ทำลาย Tcl/Tk interpreter (แก้ปัญหา Tcl/Tk crash เมื่อสร้าง `CTk()` ใหม่หลายครั้งใน Process เดียว)
   - เมื่อผู้ใช้กดปิดหน้าต่าง (`WM_DELETE_WINDOW`) หรือปุ่ม **"ออกจากโปรแกรม"** ค่า `should_relogin` จะยังเป็น `False` ลูปจึง `break` และบล็อก `finally:` จะเรียก `root.destroy()` ปิดโปรแกรมอย่างสมบูรณ์

#### 6. ระบบดักจับ Error 2 ระดับ (Startup vs Runtime Error Logging)
- **ระดับ Startup (`main.py:134-145`):** ครอบ `CollegeFinanceGodApp()` และ `app.run()` ด้วย `try...except` หากพังตั้งแต่ตอนเปิด จะเขียน Traceback ต่อท้ายลง `<app_data_dir>/data/startup_error.log` และเด้ง `mb.showerror()` แสดงรายละเอียด
- **ระดับ Runtime (`ui/main_window.py:131-132, 936-980`):** เมื่อเข้า `MainWindow` ระบบจะผูก `self.root.report_callback_exception` และ `sys.excepthook` เข้ากับ `_on_tkinter_callback_exception()` เพื่อไม่ให้ Error ใน Callback ของปุ่มเงียบหาย (Never fail silently) โดยจะบันทึกลง `<app_data_dir>/data/error_log.txt` ผ่าน `append_error_log()` พร้อมแปลข้อความ Error ยอดฮิต (เช่น `PermissionError`, `database is locked`) เป็นคำแนะนำภาษาไทย

---

## 1.4 Path Resolution & Execution Modes (`core/config.py`)

หนึ่งในปัญหาคลาสสิกของแอป Python ที่แพ็กด้วย PyInstaller คือ **เมื่อติดตั้งใน `C:\Program Files\` โฟลเดอร์โปรแกรมจะเป็น Read-Only** แอปจึงเขียน `config.json` หรือฐานข้อมูล SQLite ทับในโฟลเดอร์เดียวกับ `.exe` ไม่ได้

ระบบนี้แก้ปัญหานี้ด้วยการแยก Path ออกเป็น **2 ประเภทอย่างเด็ดขาด** ใน `core/config.py:268-348`:
1. **Read-Only Bundled Resources (`get_resource_dir()`)**: สำหรับไฟล์ที่ติดมากับตัวโปรแกรม เช่น ไอคอน (`ui/assets`), ฟอนต์ (`data/fonts`), ตราครุฑ (`data/garuda_emblem.png`)
2. **Writable User Data (`get_app_data_dir()`)**: สำหรับไฟล์ที่ต้องอ่านและเขียนได้ตลอดเวลา เช่น `config.json`, `data/college_finance.db`, `data/backups/`, `data/evidence/`, `data/error_log.txt`, `exports_output/`

```mermaid
flowchart TD
    CheckFrozen{"getattr(sys, 'frozen', False)<br/>รันจาก .exe หรือ Source?"}

    CheckFrozen -- "False (Source Mode)" --> SrcBoth["ทั้ง Resource Dir และ App Data Dir<br/>ชี้ไปที่ Repo Root เดียวกัน<br/>(os.path.dirname(os.path.dirname(core/config.py)))"]

    CheckFrozen -- "True (PyInstaller Frozen Mode)" --> ResDir["get_resource_dir()<br/>คืนค่า sys._MEIPASS<br/>(fallback: โฟลเดอร์ของ sys.executable)"]
    CheckFrozen -- "True (PyInstaller Frozen Mode)" --> CheckPortable{"มีไฟล์ portable.flag<br/>วางข้าง sys.executable?"}

    CheckPortable -- "มี (Portable Mode)" --> PortableDir["get_app_data_dir()<br/>คืนค่าโฟลเดอร์เดียวกับ .exe<br/>(พกใส่ Flash Drive ได้)"]
    CheckPortable -- "ไม่มี (Installed Mode)" --> CheckOS{"sys.platform == 'win32'?"}

    CheckOS -- "ใช่ (Windows)" --> WinDir["%LOCALAPPDATA%\\CollegeFinanceGodApp<br/>(fallback: ~\\AppData\\Local\\CollegeFinanceGodApp)"]
    CheckOS -- "ไม่ใช่ (Linux/macOS)" --> NixDir["$XDG_DATA_HOME/CollegeFinanceGodApp<br/>(fallback: ~/.local/share/CollegeFinanceGodApp)"]
```

### ตารางสรุปฟังก์ชันจัดการ Path ทั้งหมดใน `core/config.py`

| ฟังก์ชัน | ฐานอ้างอิง | Path ที่ได้ (ตัวอย่างบน Windows Installed Mode) | การใช้งาน |
| :--- | :--- | :--- | :--- |
| `get_resource_dir()` | `sys._MEIPASS` / Repo Root | `<InstallDir>\_internal` (onedir) | โหลดไฟล์ Read-Only ที่ Bundle มา |
| `get_base_dir()` | Alias ของ `get_resource_dir()` | เหมือน `get_resource_dir()` | คงไว้เพื่อ Backward Compatibility |
| `get_garuda_emblem_path()` | `get_resource_dir()` | `<ResourceDir>\data\garuda_emblem.png` | รูปตราครุฑสำหรับใบเสร็จราชการ (คืน `""` ถ้าไม่พบ) |
| `get_app_data_dir()` | `%LOCALAPPDATA%` / `exe_dir` / Repo Root | `%LOCALAPPDATA%\CollegeFinanceGodApp` | โฟลเดอร์รากสำหรับข้อมูลที่เขียนได้ทั้งหมด |
| `get_config_path()` | `get_app_data_dir()` | `<AppData>\config.json` | ไฟล์ตั้งค่าระบบ |
| `get_data_dir()` | `get_app_data_dir()` | `<AppData>\data` (สร้างอัตโนมัติ) | โฟลเดอร์เก็บ DB, Log และหลักฐาน |
| `get_db_path()` | `get_data_dir()` | `<AppData>\data\college_finance.db` | ไฟล์ฐานข้อมูล SQLite หลัก |
| `get_backups_dir()` | `get_data_dir()` | `<AppData>\data\backups` (สร้างอัตโนมัติ) | โฟลเดอร์เก็บไฟล์ `.db` และ `.zip` สำรอง |
| `get_error_log_path()` | `get_data_dir()` | `<AppData>\data\error_log.txt` | ไฟล์บันทึก Unhandled Exception |

> **ข้อควรรู้เมื่อจะแก้โค้ด (Reverse Engineering Notes):**
> 1. **Portable Mode ทำง่ายมาก:** เพียงสร้างไฟล์เปล่าชื่อ `portable.flag` วางไว้ในโฟลเดอร์เดียวกับ `SPVC_Smart_Receipt.exe` ระบบจะเปลี่ยนมาเก็บ `config.json` และ `data/` ข้าง `.exe` ทันทีโดยไม่ต้องแก้โค้ดหรือ Compile ใหม่
> 2. **ระวังตัวแปรระดับโมดูล `CONFIG_PATH` และ `DB_PATH` (`core/config.py:346-347`):** ค่าทั้งสองถูกคำนวณครั้งเดียวตอน import โมดูล ดังนั้นใน Unit Test หรือฟังก์ชันที่ต้องการชี้ไปยังโฟลเดอร์ชั่วคราว ควรเรียก `get_config_path(temp_dir)` / `get_db_path(temp_dir)` โดยส่งพารามิเตอร์ `base_dir` เข้าไปแทนการใช้ค่าคงที่ระดับโมดูล
> 3. **Backward Compatibility ชื่อโฟลเดอร์:** แม้ชื่อไฟล์ `.exe` จะเปลี่ยนเป็น `SPVC_Smart_Receipt.exe` แล้ว แต่ค่า `APP_NAME = "CollegeFinanceGodApp"` ใน `core/config.py:71` และ `MyAppFolderName` ใน `installer/setup.iss:18` ยังคงใช้ชื่อเดิม เพื่อไม่ให้ผู้ใช้เดิมที่อัปเกรดโปรแกรมเสียข้อมูลใน `%LOCALAPPDATA%\CollegeFinanceGodApp`

---

[สารบัญหลัก](./README.md) | [บทถัดไป (02): การตั้งค่า ระบบวันที่ และ Backup/Restore](./02_config_and_backup.md)
