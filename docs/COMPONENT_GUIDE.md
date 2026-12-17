# คู่มือสรุปหน้าที่ส่วนประกอบหลักของระบบ (Component Quick Guide)

เอกสารฉบับนี้สรุปหน้าที่และข้อควรเข้าใจที่ถูกต้องของส่วนประกอบสำคัญ 5 ส่วนในโปรเจกต์ **CollegeFinanceGodApp (SPVC Smart Receipt)** โดยอ้างอิงจากซอร์สโค้ดจริง

## ภาพรวมอย่างย่อ

| ส่วนประกอบ | บทบาทหลัก | ข้อควรรู้ |
| :--- | :--- | :--- |
| `installer/` | ระบบ Build แอปและตัวติดตั้ง Windows | Build ได้ทั้งโฟลเดอร์แอป (`onedir`) และไฟล์ `Setup.exe` (Inno Setup 6) |
| `docs/` & `SPVC_Document/` | ระบบเอกสารทางเทคนิค + ไปป์ไลน์ทำเล่มโครงงาน | `SPVC_Document/` คือส่วนทำเล่ม 5 บท ส่วน `docs/` คือคู่มือทางเทคนิค/HTML |
| `core/receipt_gallery.py` | Backend คลังรูปใบเสร็จในตัวแอป | **ไม่ใช่ส่วนทำเล่ม** — ใช้สแกน จับคู่ ผูกข้อมูล และซิงค์รูปใบเสร็จในแอป |
| `core/config.py` | โมดูลตั้งค่าและฟังก์ชันกลางใช้ซ้ำ | จัดการ `config.json`, แปลงวันที่ไทย/คำอ่านบาท และ Backup/Restore |
| `main.py` | จุดเริ่มต้นโปรแกรมและตัวคุมลำดับหน้าจอ | ตั้ง DPI, คุมลูปหน้าจอ และสร้าง Mutex ให้ Inno Setup (ไม่ได้บล็อกเปิดซ้ำ) |

---

## 1. `installer/` (`build.ps1`, PyInstaller `onedir`, Inno Setup 6)

ส่วนนี้คือ **Build Pipeline** สำหรับแพ็กโค้ด Python ให้กลายเป็นโปรแกรม Windows พร้อมแจกจ่าย โดยสคริปต์หลัก [`installer/build.ps1`](../installer/build.ps1) จะ Build ออกมา **2 อย่าง**:

1. **โฟลเดอร์แอปพร้อมรัน (PyInstaller แบบ `onedir`)** ผ่าน [`installer/CollegeFinanceGodApp.spec`](../installer/CollegeFinanceGodApp.spec)
   - ผลลัพธ์: `dist/SPVC_Smart_Receipt/SPVC_Smart_Receipt.exe` และโฟลเดอร์ `_internal/`
   - มัดรวมโค้ด Python, ไลบรารีทั้งหมด, ไอคอน (`ui/assets`), ฟอนต์ราชการ `THSarabunNew` (`data/fonts`), ตราครุฑ (`data/garuda_emblem.png`) และฝังเลขเวอร์ชันจาก [`installer/version_info.txt`](../installer/version_info.txt)
2. **ไฟล์ตัวติดตั้ง Windows (Inno Setup 6)** ผ่าน [`installer/setup.iss`](../installer/setup.iss)
   - ผลลัพธ์: `dist/installer/SPVC_SmartReceipt_Setup_v<Version>.exe`
   - ใช้สำหรับให้เจ้าหน้าที่กดติดตั้งแบบ Wizard (Next → Install) พร้อม License ภาษาไทย/อังกฤษ, Release Notes และการสร้าง Shortcut

---

## 2. `docs/` & `SPVC_Document/` (HTML + OVEC DOCX/PDF Pipeline)

ส่วนนี้คือ **ระบบเอกสารของโปรเจกต์** ซึ่งแบ่งออกเป็น 2 ระบบตามวัตถุประสงค์:

- **`SPVC_Document/`** — **ส่วนทำเล่มโครงงาน 5 บท ระดับ ปวช./ปวส. โดยตรง** (ตามมาตรฐานวิทยาลัยอาชีวศึกษาสุพรรณบุรี / สอศ. OVEC)
  - ประกอบด้วยแบบฟอร์มเก็บข้อมูลจริง (`user_inputs/`), สคริปต์สร้างแผนภาพและจับภาพหน้าจอแอปจริง (`output/figures/`), และไปป์ไลน์แปลง YAML/Markdown เป็นไฟล์ Word (`.docx`) พร้อมส่งออก `.pdf` และตรวจจัดหน้า/สารบัญอัตโนมัติ (`spvc-project-doc/`)
- **`docs/`** — **เอกสารทางเทคนิคและคู่มือระบบสำหรับนักพัฒนาและผู้ใช้**
  - เช่น [`docs/DOCUMENTATION.md`](./DOCUMENTATION.md) ที่มีสคริปต์ [`docs/generate_doc_html.py`](./generate_doc_html.py) แปลงเป็นหน้าเว็บ HTML ที่สั่งพิมพ์เป็น PDF ได้ทันที และชุดเอกสารวิเคราะห์โค้ดเชิงลึกใน [`docs/reverse_engineering/`](./reverse_engineering/README.md)

---

## 3. `core/receipt_gallery.py` (Image Scan, Normalize, Link, Sync, Traversal Guard)

> **หมายเหตุ:** โมดูลนี้ **ไม่ใช่ส่วนของการทำเล่มรายงาน** แต่เป็น **ฟีเจอร์ Backend ในตัวแอปจริง** สำหรับหน้า **คลังรูปใบเสร็จ (Receipt Gallery)**

หน้าที่ของแต่ละความสามารถใน [`core/receipt_gallery.py`](../core/receipt_gallery.py):

- **Image Scan**: สแกนหาไฟล์รูปภาพใบเสร็จ (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.gif`) ในโฟลเดอร์ส่งออก (`exports_output/` หรือโฟลเดอร์ที่ตั้งค่าไว้) ด้วย `os.scandir` และระบบ Cache แบบไม่เปิดไฟล์ภาพด้วย Pillow เพื่อให้ทำงานได้เร็วบนคอมพิวเตอร์รุ่นเก่า
- **Normalize**: แกะเลขที่ใบเสร็จจากชื่อไฟล์รูปแบบต่างๆ (เช่น `Receipt_RC_00125_สมชาย.png`, `scan_RC125.jpg`) แล้วปรับรูปแบบเป็นมาตรฐานเพื่อจับคู่หลายระดับ แม้ตัวคั่นหรือเลขศูนย์นำหน้าไม่ตรงกัน
- **Link**: ผูกไฟล์รูปใบเสร็จเข้ากับข้อมูลในฐานข้อมูล SQLite เพื่อดึงชื่อนักศึกษา ห้อง ยอดเงิน และสถานะใบเสร็จมาแสดงคู่กับรูปภาพ
- **Sync**: ตรวจหาใบเสร็จในฐานข้อมูลที่ยังไม่มีไฟล์รูป PNG แล้วสั่งสร้างให้ครบอัตโนมัติ
- **Traversal Guard**: เกราะป้องกันช่องโหว่ Path Traversal เมื่อมีการ Copy / Move / Rename / Delete ไฟล์ ไม่ให้พาธหลุดออกนอกโฟลเดอร์ที่อนุญาต

---

## 4. `core/config.py` (`config.json`, Thai Date/Baht, Backup/Restore)

[`core/config.py`](../core/config.py) คือ **โมดูลตั้งค่าและฟังก์ชันกลางที่ใช้ซ้ำ (Shared Utilities)** ของทั้งระบบ ครอบคลุม 4 กลุ่มหน้าที่หลัก:

1. **จัดการตั้งค่า (`config.json`) และพาธไฟล์**: `load_config()`, `save_config()`, และการแยกพาธไฟล์ Resource ของแอป (`sys._MEIPASS`) ออกจากพาธข้อมูลผู้ใช้ (`%LOCALAPPDATA%\CollegeFinanceGodApp` หรือโหมด Portable)
2. **แปลงวันที่ภาษาไทย / ปี พ.ศ. / เทอม**: `parse_date_robust()`, `format_thai_date_short()`, `format_thai_date_padded()`, `format_thai_date_display()`, `get_current_buddhist_year()`
3. **แปลงจำนวนเงินเป็นคำอ่านภาษาไทย & จัดการเลขที่ใบเสร็จ**: `thai_baht_text()` (เช่น `2500.00` → `"สองพันห้าร้อยบาทถ้วน"`), `split_receipt_prefix_and_number()`, `format_next_receipt_number()`
4. **สำรองและกู้คืนข้อมูล (Backup / Restore)**:
   - `backup_database()` — สำรองฐานข้อมูล SQLite แบบ Online Backup
   - `export_full_zip_backup()` — บีบอัดฐานข้อมูลพร้อมโฟลเดอร์หลักฐานเป็นไฟล์ `.zip`
   - `restore_database()` — ตรวจสอบ SQLite Header + `PRAGMA integrity_check` และสำรองฐานข้อมูลเดิมก่อนเขียนทับ

---

## 5. `main.py` (DPI, Mutex, Setup Wizard → Login → MainWindow Loop)

[`main.py`](../main.py) ทำหน้าที่เป็น **จุดเริ่มต้นโปรแกรมและตัวควบคุมลำดับการทำงาน (Entry Point & Application Controller)** โดยมีรายละเอียดสำคัญดังนี้:

1. **ตั้งค่าการแสดงผลและควบคุมลำดับหน้าจอ**:
   - ตั้งค่า Windows DPI Awareness (`SetProcessDpiAwareness(2)`) เพื่อไม่ให้ตัวอักษรและ UI เบลอบนหน้าจอความละเอียดสูง และกำหนด AppUserModelID สำหรับไอคอน Taskbar
   - โหลด Config และเชื่อมต่อฐานข้อมูล จากนั้นคุมลูปการเปลี่ยนหน้าจอ: `Setup Wizard` (เมื่อเปิดครั้งแรก) → `LoginWindow` → `MainWindow` (หากกด Logout จะวนกลับมาหน้า Login ใหม่)
   - *หมายเหตุ:* โค้ดหน้าตาและ Layout ของหน้าต่างหลักจริงๆ แยกอยู่ใน [`ui/main_window.py`](../ui/main_window.py)
2. **Mutex (`SPVC_SmartReceipt_Mutex`)**:
   - ในโค้ดจริงฟังก์ชัน `acquire_single_instance_mutex()` **ไม่ได้ใช้บล็อกไม่ให้เปิดโปรแกรมซ้ำ** (ระบุไว้ชัดเจนว่า `Does NOT block additional launches`)
   - สร้างไว้เพื่อให้ **ตัวติดตั้ง Inno Setup (`AppMutex`)** ตรวจจับได้ว่าโปรแกรมกำลังทำงานอยู่ระหว่างการอัปเดตหรือถอนการติดตั้ง เพื่อแจ้งเตือนให้ผู้ใช้ปิดโปรแกรมก่อน
