# บทที่ 7 (ตอนที่ 2): เจาะลึกหน้าจอฟีเจอร์ทั้ง 8 หน้า (UI Feature Views)

> **นำทางเอกสาร:** [สารบัญหลัก](./README.md) | [บทก่อนหน้า (07a): สถาปัตยกรรม UI และคอมโพเนนต์กลาง](./07a_ui_architecture_and_components.md) | [บทถัดไป (08): ชุดทดสอบอัตโนมัติ (Testing Suite)](./08_testing_suite.md)

---

ในตอนก่อนหน้า ([07a](./07a_ui_architecture_and_components.md)) เราได้เรียนรู้โครงสร้างเปลือกนอก (`MainWindow`), ระบบ Theme, คอมโพเนนต์กลาง (`DataTable`, `SearchableDropdown`, `StatCard`) และกลไกสื่อสารระหว่างหน้าจอไปแล้ว ในตอนนี้เราจะมา **แกะโค้ดทีละหน้าจอ (Reverse Engineering)** ของฟีเจอร์หลักทั้ง 8 หน้าในโฟลเดอร์ `ui/` เพื่อทำความเข้าใจโครงสร้าง Layout, ตัวแปร State, การเรียกใช้งานฐานข้อมูล/ตัวส่งออกเอกสาร และข้อควรระวัง (Gotchas) เวลาต้องเข้าไปแก้ไขหรือเพิ่มฟีเจอร์ในอนาคต

## ภาพรวมหน้าจอทั้ง 8 หน้า และสิทธิ์การเข้าถึง (Tab & RBAC Map)

ทุกหน้าจอถูกสร้างแบบ **Lazy Instantiation** ภายใน `MainWindow` (`ui/main_window.py`) และใช้กลไกตรวจเช็ก `db.data_version` ในเมธอด `on_show()` เพื่อหลีกเลี่ยงการ Query ซ้ำเมื่อสลับแท็บไปมา

| หัวข้อ | Tab Key | ชื่อคลาส | ไฟล์ต้นทาง | สิทธิ์เข้าแท็บ (`TAB_PERMISSIONS`) | จุดเด่นทางสถาปัตยกรรม |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **7.5** | `dashboard` | `DashboardView` | `ui/dashboard_view.py` | `dashboard.view` | แผงวิเคราะห์แบบ Dynamic สลับมิติชั้นปี/แผนกอัตโนมัติ |
| **7.6** | `pos` | `SmartReceiptPOSView` | `ui/pos_view.py` | `students.pay` | 3 โหมดในหน้าเดียว (`normal`, `batch`, `advanced`) + แก้เลขใบเสร็จอัตโนมัติ |
| **7.7** | `batch_pos` | `BatchClassReceiptView` | `ui/batch_class_view.py` | `students.pay` | ออกใบเสร็จยกห้องรายการเดียวกัน + สร้างไฟล์ `_Summary.xlsx` คู่กัน |
| **7.8** | `receipts` | `ReceiptRegisterView` | `ui/receipt_register_view.py` | `ledger.view` | 2 Subtabs (ทะเบียนใบเสร็จ & Audit Log) + Deep-link ไปคลังภาพ |
| **7.9** | `gallery` | `ReceiptGalleryView` | `ui/receipt_gallery_view.py` | `gallery.view` | โหลดการ์ดและ Thumbnail แบบ 2-Stage Lazy + Preview Canvas ซูม/แพนได้ |
| **7.10** | `students` | `StudentAndFeeCatalogView` | `ui/students_view.py` | `students.view` | จัดการนักศึกษา + PDPA Masking Toggle + Modal เปิดเทอม/เลื่อนชั้น |
| **7.11** | `registration` | `CourseRegistrationView` | `ui/course_registration_view.py` | `students.manage` | ควบคุมการแสดงผลด้วย Feature Flag `show_course_registration` |
| **7.12** | `settings` | `SettingsAndBackupView` | `ui/settings_view.py` | `settings.manage` | 4 แท็บย่อย Lazy-built ครอบคลุมค่าธรรมเนียม, Dropdown, Backup และ Webhook |

```mermaid
flowchart LR
    MW["MainWindow (Shell & Router)"]
    POS["7.6 SmartReceiptPOSView"]
    BATCH["7.7 BatchClassReceiptView"]
    REG["7.8 ReceiptRegisterView"]
    GAL["7.9 ReceiptGalleryView"]
    DASH["7.5 DashboardView"]
    STU["7.10 StudentAndFeeCatalogView"]
    SET["7.12 SettingsAndBackupView"]
    COURSE["7.11 CourseRegistrationView"]

    DB[("core/database.py\nDatabaseManager")]
    GALSVC["core/receipt_gallery.py"]
    EXP["exporters/\nPDF / DOCX / Excel / Webhook"]

    MW --> DASH & POS & BATCH & REG & GAL & STU & COURSE & SET
    POS -->|"Last Issued Banner\non_open_in_gallery()"| GAL
    BATCH -->|"Last Batch Banner\non_open_in_gallery()"| GAL
    REG <-->|"Bidirectional Deep-Link\nfocus_receipt()"| GAL
    STU -->|"ConfigNotifyMixin\nเปิดเทอม / เลื่อนชั้น"| MW
    SET -->|"ConfigNotifyMixin\nเปลี่ยน Config / Flag"| MW

    DASH & POS & BATCH & REG & STU & COURSE & SET --> DB
    POS & BATCH & REG & GAL --> GALSVC
    DASH & POS & BATCH & REG & COURSE & SET --> EXP
```

---

## 7.5 Dashboard View (`ui/dashboard_view.py`)

### หน้าที่หลัก (Purpose)
`DashboardView` เป็นหน้าจอแรกหลังเข้าสู่ระบบ ทำหน้าที่เป็น **Executive Financial & Operations Dashboard** สำหรับผู้บริหารและเจ้าหน้าที่การเงินในการติดตามยอดรับชำระวันนี้ ยอดรายเดือน ยอดสะสม ยอดค้างชำระ อัตราการจัดเก็บค่าเทอม รวมถึงส่งออกรายงานสรุปเป็นไฟล์ Excel แบบหลายชีต

### โครงสร้าง UI & State สำคัญ
เนื้อหาทั้งหมดห่ออยู่ใน `self.scroll_body` (`CTkScrollableFrame`) เพื่อให้เลื่อนดูได้ต่อเนื่องบนหน้าจอทุกความละเอียด แบ่งเป็น 5 แถวหลัก:
1. **Top Header (`SectionHeader`)**: มีปุ่ม Action 2 ปุ่ม คือ `"รีเฟรชข้อมูล"` (`refresh_dashboard`) และ `"ส่งออก Excel"` (`export_excel`)
2. **Filter Bar (`filter_bar`)**: ตัวกรอง 4 มิติในแถวเดียว + ปุ่ม `"ล้างตัวกรอง"` (`reset_filters`) และแถบแสดงขอบเขตข้อมูลปัจจุบัน (`self.lbl_filter_scope`):
   - `selected_term_var` (ภาค/ปีการศึกษา — ค่าเริ่มต้นซิงก์กับ `config["current_semester"]`)
   - `selected_level_var` (ระดับชั้น / ชั้นปี)
   - `selected_dept_var` (แผนกวิชา / สาขา)
   - `selected_period_var` (ช่วงเวลาที่บันทึก แมปผ่าน `PERIOD_MAP`: `"ALL"`, `"TODAY"`, `"THIS_WEEK"`, `"THIS_MONTH"`)
3. **Row 1 — 5 KPI StatCards (`kpi_row`)**:
   - `card_today_income` (ยอดรับชำระวันนี้ + จำนวนฉบับวันนี้)
   - `card_month_income` (ยอดรวมประจำเดือนนี้ + ชื่อเดือนภาษาไทย)
   - `card_total_income` (ยอดจัดเก็บเงินรวมทั้งหมด + จำนวนใบเสร็จปกติ/ยกเลิก)
   - `card_outstanding` (ยอดค้างชำระค่าเทอม เทียบกับยอดประเมิน)
   - `card_students` (จำนวนผู้ชำระแล้ว/ทั้งหมด + เปอร์เซ็นต์อัตราจัดเก็บ)
4. **Row 2 — 3 Visual Analytics Panels (`charts_row`)**:
   - **Panel 1 (`pm_container`)**: สัดส่วนช่องทางการชำระเงิน แสดงด้วย `CTkProgressBar` ไล่ตามเปอร์เซ็นต์
   - **Panel 2 (`prog_container`)**: ความคืบหน้าจัดเก็บค่าเทอม พร้อมการ์ดสี 3 ช่อง (`ชำระครบ`, `ค้างบางส่วน`, `ยังไม่ชำระ`)
   - **Panel 3 (`lvl_container`)**: **แผงวิเคราะห์แบบเปลี่ยนมิติอัตโนมัติ (Dynamic Breakdown)** — ถ้าผู้ใช้กรอง "ระดับชั้น" แต่เลือกแผนกเป็น "ทั้งหมด" แผงนี้จะสลับหัวข้อและข้อมูลเป็น *"ยอดจัดเก็บแยกตามแผนกวิชา"* (`by_department`) ทันที แต่ถ้ากรองแผนกวิชาหรือไม่ได้กรองระดับชั้น จะแสดง *"ยอดจัดเก็บแยกตามระดับชั้น"* (`by_education_level`)
5. **Row 3 — Top 5 Fee Items & Recent Receipts (`row3`)**:
   - ด้านซ้าย (`fees_container`): 5 อันดับค่าธรรมเนียมยอดนิยมพร้อมป้ายอันดับสีไล่ระดับ
   - ด้านขวา (`tbl_recent`): `DataTable` แสดงใบเสร็จล่าสุด (ปิด Pagination) พร้อมปุ่ม `"ดูทั้งหมด"` ที่เรียก `self._navigate("receipts")`

**ตัวแปร State ที่ควรรู้:** `self.analytics_data`, `self._last_data_version`, `self._last_synced_term` (ใช้คู่กับ `on_show()` เพื่อตรวจว่าต้องรีโหลดหรือไม่)

### จุดเชื่อมต่อกับ `core/` & `exporters/`
- `self.db.get_dashboard_filter_metadata()` และ `self.db.get_options("TERM")` — ดึงรายการตัวกรองภาคเรียน ระดับชั้น และแผนกวิชาโดยไม่ Hardcode ปี พ.ศ.
- `self.db.get_dashboard_analytics(term_filter, period_filter, level_filter, department_filter)` — คำนวณตัวเลข KPI, สัดส่วนช่องทางชำระ, ยอดค้าง, Top 5 และรายการล่าสุดทั้งหมดในครั้งเดียว
- `ExcelFinanceExporter(save_path, college_name).export_dashboard(self.analytics_data, metadata)` — ส่งออกรายงานสรุปแดชบอร์ดเป็น `.xlsx` แล้วเปิดไฟล์ด้วย `open_document_file()`

### จุดสำคัญที่ควรรู้เวลาแก้โค้ด (Gotchas & Permissions)
- **Dirty-checking สองเงื่อนไขใน `on_show()`**: ตรวจทั้ง `db.data_version` และ `_last_synced_term` เพื่อรับมือกรณีที่ผู้ใช้เปลี่ยนภาคเรียนปัจจุบันในหน้า Settings แล้วสลับกลับมาหน้า Dashboard (`on_config_updated()` จะบังคับซิงก์ทันทีเช่นกัน)
- **ไม่มี Widget กราฟภายนอก (เช่น matplotlib)**: กราฟแท่งแนวนอนทั้งหมดสร้างจาก `CTkProgressBar` ธรรมดา และทุกครั้งที่เรียก `refresh_dashboard()` โค้ดจะ `.destroy()` วิดเจ็ตลูกใน `pm_container`, `prog_container`, `lvl_container`, `fees_container` แล้วสร้างใหม่
- **สิทธิ์การใช้งาน**: เข้าถึงได้ทุก Role ที่มีสิทธิ์ `dashboard.view` (รวมถึง Role อ่านอย่างเดียวอย่าง Auditor) และปุ่มส่งออก Excel ไม่ได้ล็อกสิทธิ์เพิ่มเติม

---

## 7.6 Smart Receipt POS View (`ui/pos_view.py`)

### หน้าที่หลัก (Purpose)
`SmartReceiptPOSView` เป็นไฟล์ที่ใหญ่ที่สุดในโปรเจกต์ (~3,800 บรรทัด) ทำหน้าที่เป็น **ศูนย์กลางการออกใบเสร็จรับเงิน (Point of Sale)** รองรับทั้งการออกใบเสร็จรายคนแบบกรอกมือ/ค้นหานักศึกษา การออกใบเสร็จยกห้องแบบปรับยอดเฉพาะบุคคล (Dynamic Classroom Batch) และโหมดแอดวานซ์สำหรับตั้งค่าแม่แบบ QR PromptPay ชุดค่าเทอมด่วน และ Webhook

### โครงสร้าง UI & State สำคัญ
โครงสร้างบนสุดประกอบด้วย **Top Header + 3-Mode Switcher** (`btn_tab_normal`, `btn_tab_batch`, `btn_tab_advanced`) และ **Last Issued Banner** (`self.last_receipt_banner`) ที่ซ่อนไว้และจะโผล่ใต้ Header ทันทีหลังออกใบเสร็จสำเร็จ

1. **โหมด 1: ออกใบเสร็จรายคน (`active_mode == "normal"`, `panel_normal`)**
   - **Bottom Action Bar** (Pack `side="bottom"` ก่อนเสมอเพื่อให้ติดขอบล่างไม่ถูกดันตกจอ): แสดงยอดรวมสุทธิ (`lbl_net_total`), คำอ่านภาษาไทย (`lbl_baht_text` ผ่าน `thai_baht_text()`), ตัวเลือกช่องทางชำระ (`pay_method_var`), ปุ่มลบแถว/ล้างฟอร์ม, ปุ่ม `"บันทึกข้อมูล"` (`save_receipt_only`), ปุ่มเลือกโฟลเดอร์ส่งออก (`btn_export_folder_normal`), และปุ่มหลัก `"บันทึก & พิมพ์ใบเสร็จ (.pdf)"` (`issue_receipt_and_export`)
   - **ส่วนที่ 1 — ข้อมูลหัวใบเสร็จ (`head_card`)**: เลือกรูปแบบเอกสาร (`tpl_style_var`: Classic / Modern), แถบค้นหานักศึกษา (กรองห้อง + ช่องค้นหาแบบ Debounce 250ms + `SearchableDropdown` รองรับ `on_search` จำกัด 200 รายชื่อ), และตาราง 4 คอลัมน์สมมาตรสำหรับเลขที่ใบเสร็จ (พร้อมปุ่ม `⚙️ กำหนด` เปิด `open_receipt_no_config_modal`), วันที่ออก, รหัส นศ. (กด Enter/FocusOut จะเรียก `_lookup_student_by_code_entry`), ชื่อผู้ชำระ, ภาคเรียน, คณะ, ชั้น/ห้อง และแผนกวิชา
   - **ส่วนที่ 2 — บันทึกรายการค่าธรรมเนียม (`item_card`)**: มีปุ่มชุดค่าเทอมด่วน (`ชุด ปวช. ฿1,130`, `ชุด ปวส. ฿1,550`), เลือกหลักสูตร (`curriculum_var` + `"กำหนดเอง / อื่นๆ"`), เลือกรายการจากคลัง (`opt_fee_item`), ชื่อรายการ, หน่วยกิต/จำนวน (`entry_qty`), ราคาต่อหน่วย (`entry_unit_price`) และป้ายคำนวณยอดแถวแบบ Real-time (`lbl_item_total`)
   - **ส่วนที่ 3 — ตะกร้ารายการ (`table_card`)**: แสดง `self.cart_items` ใน `DataTable`

2. **โหมด 2: ออกใบเสร็จยกห้องแบบ Dynamic (`active_mode == "batch"`, `panel_batch` — Lazy Built)**
   - ออกแบบมาเพื่อแก้ปัญหา *"เลือกทั้งห้องได้ แต่บางคนจ่ายไม่เหมือนเพื่อน"* (เช่น ได้ทุน 100%, ทุน 50%, หรือกำหนดยอดเอง)
   - State สำคัญ: `self.batch_students_data`, `self.batch_check_vars` (`Dict[student_code, BooleanVar]`), `self.batch_custom_overrides` (`Dict[student_code, {"mode", "amount", "remark"}]`), และ `self.batch_base_items` (ค่าเริ่มต้นจาก `get_default_vc_fee_preset()`)
   - แต่ละแถวมี Checkbox, สถานะการชำระในเทอมนั้น, ป้ายสถานะ Dynamic และปุ่ม `"✏️ ปรับเฉพาะคน"` (`open_student_custom_modal`)
   - มีปุ่ม `"⚙️ ตั้งค่าเทอมมาตรฐานของห้อง"` (`_open_batch_fee_preset_modal`) ให้เลือก Preset (ปวช.1, ปวช.2-3, ปวส.1, ดึงจากตะกร้าโหมดปกติ `CART`, หรือระบุยอดเอง `CUSTOM`)

3. **โหมด 3: ออกแบบ & แอดวานซ์ (`active_mode == "advanced"`, `panel_advanced` — Lazy Built)**
   - รวม 6 การ์ดใน `CTkScrollableFrame`: (1) ออกใบเสร็จยกห้องจากตะกร้าปัจจุบัน (`run_batch_for_selected_room`), (2) นำเข้า Excel/CSV แล้วออกใบเสร็จยกชุดทันที (`import_and_issue_batch`), (3) Template Designer ตั้งค่าชื่อวิทยาลัย/สังกัด/เล่มที่/ช่วงเลขที่/ตำแหน่งผู้ลงนาม (`save_template_settings`), (4) ช่องทางชำระเงิน + PromptPay + เลขบัญชีวิทยาลัย + สวิตช์พิมพ์ QR บนใบเสร็จ, (5) ปุ่ม Auto-Fee Presets (`VC1`, `VC2`, `HVC1`, `WORKSHOP`), และ (6) ตั้งค่าและทดสอบ Ping Webhook (`test_webhook_ping`)

4. **การแก้ปัญหาเลขใบเสร็จ (`ReceiptNumberError` Resolution Loop)**
   - ทั้ง `save_receipt_only()`, `issue_receipt_and_export()` และ `_run_batch_issue_and_export()` ใช้ลูป `while True:` ดัก `ReceiptNumberError` (เช่น เลขซ้ำ, เลขเต็มช่วง, เลขต่ำกว่าฐานข้อมูล) แล้วเรียก `_apply_receipt_number_resolution(rne)` เพื่อเปิด Dialog แก้ไขในคลิกเดียว (`use_next`, `reset_low`, `extend_range`) อัปเดต `self.config` + ช่องกรอก แล้วลองออกใบเสร็จซ้ำอัตโนมัติ

5. **Last Issued Banner & การเชื่อมโยงคลังภาพ**
   - หลังบันทึกใบเสร็จสำเร็จ โค้ดจะรัน `_safe_sync_single_receipt_image()` (หรือ `_safe_sync_batch_receipt_images()`) เพื่อเรนเดอร์ภาพ PNG เก็บไว้ในโฟลเดอร์คลังภาพ แล้วโชว์ `last_receipt_banner` พร้อมปุ่ม `"🖼️ เปิดดูในคลังภาพใบเสร็จ"` ที่เรียก `open_last_receipt_in_gallery()` → ส่งต่อไปยัง `MainWindow.open_receipt_in_gallery()`

### จุดเชื่อมต่อกับ `core/` & `exporters/`
- **Database**: `issue_flexible_receipt()`, `issue_batch_class_receipts()`, `get_next_receipt_no()`, `get_students()`, `get_student_by_code()`, `get_fee_catalog()`, `bulk_import_students()`
- **Config & Formatting**: `combine_receipt_no()`, `split_receipt_prefix_and_number()`, `format_next_receipt_number()`, `normalize_template_style()`, `thai_baht_text()`, `save_config()`
- **Exporters & Gallery**: `export_document_auto()` (เลือก `PdfReceiptExporter` หรือ `DocxReceiptExporter` ตามนามสกุลไฟล์), `_safe_sync_single_receipt_image()`, `_safe_sync_batch_receipt_images()`, `FinanceWebhookDispatcher.notify_event_async()`

### จุดสำคัญที่ควรรู้เวลาแก้โค้ด (Gotchas & Permissions)
- **การคำนวณยอดเมื่อ `quantity == 0`**: ในโหมดปกติ รายการเหมาจ่ายมักมี `quantity = 0` โค้ดจึงใช้ `eff_qty = qty if qty > 0 else 1.0` เพื่อคูณกับ `unit_price` (ห้ามเปลี่ยนเป็นคูณ `0` ตรงๆ ไม่งั้นยอดจะเป็นศูนย์!)
- **Auto-advance เลขที่ใบเสร็จ**: ทุกครั้งที่ออกใบเสร็จสำเร็จ ทั้งรายคนและยกห้อง ระบบจะอัปเดต `config["receipt_prefix"]` และ `config["receipt_no_start"] = format_next_receipt_number(used_num)` แล้ว `save_config()` ทันที
- **สิทธิ์ RBAC หลายระดับในไฟล์เดียว**:
  - ออกใบเสร็จ (`save_receipt_only`, `issue_receipt_and_export`, `run_batch_for_selected_room`, `_run_batch_issue_and_export`): ตรวจ `students.pay`
  - นำเข้า Excel แล้วออกใบเสร็จ (`import_and_issue_batch`): ตรวจ **ทั้ง** `students.pay` และ `students.manage`
  - บันทึกตั้งค่าแม่แบบในโหมด Advanced (`save_template_settings`): ตรวจ `settings.manage` (เฉพาะ ADMIN)
- **PDPA Masking ใน Advanced Mode**: ช่อง `adv_bank_account` จะปิดบังเลขบัญชีด้วย `SecurityManager.format_bank_account_pdpa()` สำหรับผู้ใช้ที่ไม่มีสิทธิ์ `pdpa.reveal` และใน `save_template_settings()` มีการเช็ก `if bank_val and "XXX" not in bank_val.upper()` เพื่อป้องกันไม่ให้ค่าที่ถูก Mask ไปเขียนทับเลขบัญชีจริงใน `config.json`
- **PermissionError บน Windows**: `issue_receipt_and_export()` ดัก `PermissionError` แยกต่างหากเพื่อแจ้งเตือนกรณีไฟล์ PDF ปลายทางถูกเปิดค้างอยู่ใน Adobe Acrobat / Edge / Word

---

## 7.7 Batch Class Receipt View (`ui/batch_class_view.py`)

### หน้าที่หลัก (Purpose)
`BatchClassReceiptView` (Tab key: `batch_pos`) คือหน้าจอเฉพาะทางสำหรับ **ออกใบเสร็จยกห้องเรียนแบบรายการค่าธรรมเนียมเดียวกันทั้งห้อง** โดยเน้นความเร็วในการนำเข้าไฟล์รายชื่อจากภายนอก (Excel/CSV) หรือดึงห้องที่มีในระบบ แล้วออกใบเสร็จเป็นชุดพร้อมไฟล์สรุป Excel

> **ความต่างจากโหมด Batch ใน `pos_view.py`:** `SmartReceiptPOSView` (โหมด Batch) เน้นปรับแต่งค่าธรรมเนียมรายบุคคลได้ (Dynamic Overrides เช่น ทุน 50%/100%) ส่วน `BatchClassReceiptView` เน้นนำเข้าไฟล์ Excel/CSV แบบด่วนพร้อมปุ่มดาวน์โหลดเทมเพลต Excel, ตั้งรายการค่าธรรมเนียมเดียวกันทั้งห้อง และสร้างไฟล์ `_Summary.xlsx` ควบคู่ให้อัตโนมัติ

### โครงสร้าง UI & State สำคัญ
แบ่งพื้นที่เป็น 3 ส่วนหลัก:
1. **Top Header + Post-Issue Banner**: มีปุ่ม `"ดาวน์โหลดตัวอย่าง Excel"` (`download_excel_template`) และ `self.last_batch_banner` สำหรับกระโดดไปดูใบเสร็จใบแรกของชุดในคลังภาพ
2. **Middle Split Workspace (อัตราส่วนซ้าย 11 : ขวา 9)**:
   - **ซ้าย (`p_top`) — รายชื่อนักศึกษาในห้อง**: สลับโหมดแหล่งข้อมูลได้ด้วย `CTkSegmentedButton` (`seg_source`):
     - *โหมดนำเข้าไฟล์ (Excel / CSV)*: เลือกไฟล์ + กำหนดค่า Fallback ห้อง (`fallback_cls_var`) และสาขา (`fallback_dept_var`) กรณีไฟล์ไม่มีคอลัมน์ดังกล่าว
     - *โหมดเลือกห้องที่มีในระบบ*: เลือกห้องจาก `opt_system_room` แล้วกด `"ดึงรายชื่อห้องนี้"`
     - ตาราง `tbl_students` แสดงสถานะการชำระเงินของแต่ละคนในภาคเรียนที่เลือก (`ชำระครบ`, `ค้างบางส่วน`, `ยังไม่ชำระ`)
   - **ขวา (`p_bottom`) — ค่าใช้จ่ายเดียวกันทั้งห้อง**: เลือกหลักสูตร (`opt_curriculum`), ปุ่ม `"ดึงค่าเทอมมาตรฐาน"` (`load_preset_curriculum_fees`), ช่องเพิ่มรายการเอง (รายการ, ราคา, จำนวน) และตาราง `tbl_fees`
3. **Bottom Execution Bar (`bottom_bar`)**: แสดงยอดรวมทั้งห้อง (`lbl_grand_total`), ยอดต่อคนพร้อมคำอ่านภาษาไทย (`lbl_per_student_info`), ตัวเลือกภาคเรียน (`opt_term` ตั้ง `allow_custom=True`), ช่องทางชำระเงิน, ปุ่มเลือกโฟลเดอร์ส่งออก และปุ่ม `"ออกใบเสร็จทั้งห้อง (.pdf / .docx)"`

**ตัวแปร State สำคัญ:** `self.classroom_students`, `self.classroom_fees`, `self._student_source` (`"file"` | `"system"` | `None`), `self._loaded_student_codes` (เก็บไว้เพื่อ Reload สถานะการจ่ายเงินใหม่ทันทีเมื่อผู้ใช้เปลี่ยนภาคเรียนใน `opt_term`)

### จุดเชื่อมต่อกับ `core/` & `exporters/`
- **Database**: `bulk_import_students()`, `get_students()`, `get_students_by_codes()`, `get_fee_catalog()`, `issue_batch_class_receipts()`, `add_option("TERM", ...)` (เพิ่มเทอมใหม่อัตโนมัติถ้าผู้ใช้พิมพ์เทอม Custom)
- **Exporters**: เรียก `PdfReceiptExporter.export_batch()` หรือ `DocxReceiptExporter.export_batch()` โดยตรง + สร้างไฟล์สรุป Excel คู่กันด้วย `openpyxl` (`_export_batch_summary_excel()` ตั้งชื่อต่อท้าย `_Summary.xlsx`)
- **Gallery Sync**: เรียก `receipt_gallery.sync_batch_receipt_images(self.db, self.config, issued_list, overwrite=False)` (ทำงานแบบ non-fatal)

### จุดสำคัญที่ควรรู้เวลาแก้โค้ด (Gotchas & Permissions)
- **ตรวจสอบ Parameter `term_code` แบบ Dynamic**: ใช้ helper `_call_db_with_term()` ที่ตรวจ `inspect.signature(fn)` ก่อนส่ง `term_code` เพื่อรองรับ Mock/DB wrapper ที่อาจไม่ได้รับพารามิเตอร์นี้
- **การแก้ `ReceiptNumberError` จำกัด 5 รอบ**: ใน `issue_batch_classroom_receipts()` ใช้ `for _attempt in range(5):` แตกต่างจาก `pos_view.py` ที่ใช้ `while True:`
- **สิทธิ์ RBAC**:
  - `self._can_issue_batch` (`students.pay`): ปิดการใช้งานปุ่ม `btn_issue_batch` และเปลี่ยนข้อความเป็น `🔒 ออกใบเสร็จทั้งห้อง (ไม่มีสิทธิ์)` ตั้งแต่ตอนสร้าง UI
  - `load_students_from_file()`: ตรวจสิทธิ์ `students.manage` ก่อนนำเข้าไฟล์ Excel/CSV
- **Dependency เสริม**: การสร้าง `_Summary.xlsx` และ `download_excel_template()` พึ่งพา `openpyxl` (หากไม่ได้ติดตั้งจะข้ามการสร้างสรุป Excel อย่างปลอดภัย)

---

## 7.8 Receipt Register & Audit View (`ui/receipt_register_view.py`)

### หน้าที่หลัก (Purpose)
`ReceiptRegisterView` (Tab key: `receipts`) คือศูนย์ควบคุม **ทะเบียนประวัติใบเสร็จ รายงานปิดยอดประจำวัน และการตรวจสอบประวัติการทำงาน (Audit Log)** รองรับการค้นหาแบบละเอียด การเลือกหลายแถวเพื่อพิมพ์ซ้ำหรือยกเลิก (Void) แบบกลุ่ม การเชื่อมโยงไป-กลับกับคลังภาพใบเสร็จ และการตรวจสอบความถูกต้องของ SHA-256 Hash Chain

### โครงสร้าง UI & State สำคัญ
ด้านบนมี `SectionHeader` พร้อมปุ่ม `"ส่งออกรายงาน Excel"` (`export_excel_report`) และ `"พิมพ์รายงานประจำวัน (.pdf)"` (`export_daily_closing_docx`) ถัดลงมาคือแถบสลับ 2 Subtabs (`switch_subtab`):

1. **Subtab 1: ประวัติใบเสร็จ & รายงาน (`active_subtab == "receipts"`, `panel_receipts`)**
   - **Top Filter Bar (2 แถว)**:
     - *แถว 1*: ช่องค้นหาอเนกประสงค์ (`ent_search` Debounce 250ms), โหมดช่วงเวลา (`period_mode_var`: ทั้งหมด, วันนี้, เมื่อวาน, 7 วันล่าสุด, เดือนนี้, `เลือกวันที่ระบุ...`, `กำหนดช่วงวันที่...`), คอนเทนเนอร์ยืดหยุ่น `date_ctrl_frame` (จะโผล่เฉพาะเมื่อเลือกวันที่ระบุ หรือช่วงวันที่ `จาก:` / `ถึง:`), ตัวกรองภาคเรียน (`opt_term`), ตัวกรองสถานะ (`ISSUED` / `VOID`), และปุ่มล้างตัวกรอง
     - *แถว 2*: ปุ่ม Quick Preset Chips (`PERIOD_PRESETS`: `ALL`, `TODAY`, `YESTERDAY`, `THIS_WEEK`, `THIS_MONTH`), ป้ายแสดงยอดรวมแถวที่กำลังเลือกอยู่แบบ Multi-selection (`lbl_selection`), และยอดรับสุทธิรวม (`lbl_summary`)
   - **Center DataTable (`self.table`)**: แบ่งหน้าละ 100 รายการ (`page_size = 100`) มีคอลัมน์พิเศษคอลัมน์สุดท้ายคือ `"คลังภาพ"` (`_gallery_col_id`) แสดงสถานะ `"🖼️ มีภาพ"` หรือ `"📄 เปิดดูภาพ"`
   - **การโต้ตอบขั้นสูงบนตาราง**:
     - คลิกที่คอลัมน์คลังภาพ (เมาส์เปลี่ยนเป็น `hand2`), ดับเบิลคลิกแถว หรือกด `Enter` → เปิดใบเสร็จนั้นใน `ReceiptGalleryView` ทันที (`open_receipt_in_gallery`)
     - คลิกขวา (`<Button-3>`) → เปิด Context Menu (เปิดดูในคลังภาพ, ดูรายละเอียดใบเสร็จใน Modal `open_receipt_detail_modal`, พิมพ์ซ้ำ, ยกเลิกใบเสร็จ)
   - **Bottom Action Bar**: ช่องเลขที่ใบเสร็จ (`ent_void_no`), ปุ่มดูในคลังภาพ (`btn_open_gallery`), ปุ่มพิมพ์ซ้ำ (`btn_reprint` รองรับทั้ง 1 ฉบับและหลายฉบับรวมเป็น PDF เดียว), ช่องสาเหตุการยกเลิก (`ent_void_reason`), และปุ่ม `"🚫 ยกเลิก (Void)"` (`btn_void`)

2. **Subtab 2: ประวัติการทำงาน (`active_subtab == "audit"`, `panel_audit` — Lazy Built)**
   - ตรวจสิทธิ์ `audit.view` ก่อนสร้าง UI (ถ้าไม่มีสิทธิ์จะแสดงข้อความแจ้งเตือนแทนตาราง)
   - มีช่องค้นหา (Debounce 250ms), ตัวกรองประเภทกิจกรรม (`get_audit_action_types()`), ช่วงวันที่ (`YYYY-MM-DD`), ปุ่มรีเฟรช, ปุ่ม `"ตรวจสอบความถูกต้อง (Hash Chain)"` (`verify_audit_chain`) และ `DataTable` เปิด `show_inspector=True` แสดง 200 รายการล่าสุด (ไฮไลต์แถวที่มี `VOID`/`DELETE` ด้วย tag `"VOIDED"`)

3. **Modal รายละเอียดใบเสร็จ (`open_receipt_detail_modal`)**:
   - แสดงข้อมูลผู้ชำระ รายการค่าธรรมเนียม และข้อมูล PDPA (เลขบัตรประชาชน + เลขบัญชีธนาคาร) แบบ Masked อัตโนมัติ พร้อม Checkbox `"แสดงข้อมูลส่วนบุคคลเต็ม (PDPA Admin)"` เฉพาะผู้ที่มีสิทธิ์ `pdpa.reveal`

### จุดเชื่อมต่อกับ `core/` & `exporters/`
- **Database**: `get_receipts_stats()`, `get_receipts()`, `get_receipt_by_no()`, `get_distinct_receipt_dates_formatted()`, `void_receipt()`, `get_daily_closing_summary()`, `get_audit_action_types()`, `get_audit_logs()`, `verify_audit_integrity()`, `_build_receipts_where()` (ใช้ใน `_find_receipt_page`)
- **Gallery Integration**: `receipt_gallery.get_linked_receipt_image_map()` (สแกนเร็วครั้งเดียวต่อหน้า), `compute_gallery_folder_signature()`, `_safe_sync_single_receipt_image(..., overwrite=True)` หลัง Void/Reprint เพื่อให้ภาพในคลังอัปเดตลายน้ำ "ยกเลิกแล้ว" ทันที
- **Exporters**: `export_document_auto()` (พิมพ์ซ้ำ 1 ฉบับ, พิมพ์ซ้ำหลายฉบับ `is_batch=True`, รายงานปิดยอด `report_type="DAILY_CLOSING"`), `ExcelFinanceExporter.export()`

### จุดสำคัญที่ควรรู้เวลาแก้โค้ด (Gotchas & Permissions)
- **Bidirectional Deep-Linking (`focus_receipt`)**: เมื่อผู้ใช้กด *"ดูในประวัติใบเสร็จ"* จากหน้าคลังภาพ `focus_receipt()` จะคำนวณหาหน้าที่ถูกต้องจาก SQL `COUNT(*) WHERE id > ?` (`_find_receipt_page`) หากใบเสร็จนั้นถูกซ่อนอยู่ใต้ตัวกรองปัจจุบัน ระบบจะล้างตัวกรองอัตโนมัติ (`_clear_filters_state`), กระโดดไปหน้านั้น, เลือกแถว และเลื่อน Scroll ให้เห็นทันที
- **การซิงก์สถานะภาพใน `on_show()`**: ตรวจทั้ง `db.data_version` **และ** `_compute_gallery_sig()` เพื่อให้คอลัมน์ `"🖼️ มีภาพ"` อัปเดตทันทีหากมีการเพิ่ม/ลบภาพจากหน้า Gallery หรือ Windows Explorer
- **สิทธิ์ RBAC**:
  - `ledger.void`: ปิดการใช้งานทั้ง `btn_void`, `ent_void_reason`, และเมนูคลิกขวาสำหรับผู้ที่ไม่มีสิทธิ์ (เช่น Staff/Cashier/Auditor)
  - `audit.view`: ควบคุมการเข้าถึง Subtab Audit Log
  - `pdpa.reveal`: ควบคุมการแสดง Checkbox เปิดดูเลขบัตร/เลขบัญชีใน Detail Modal

---

## 7.9 Receipt Gallery View (`ui/receipt_gallery_view.py`)

### หน้าที่หลัก (Purpose)
`ReceiptGalleryView` (Tab key: `gallery`) คือ **คลังภาพใบเสร็จในแอป (In-App Receipt Image Gallery & Manager)** ทำให้เจ้าหน้าที่สามารถสแกน ค้นหา กรอง ดูตัวอย่างใบเสร็จขนาดใหญ่แบบซูม/แพนได้โดยไม่ต้องเปิดโปรแกรมภายนอก รวมถึงจัดการไฟล์ภาพ (บันทึกสำเนา, ย้าย, เปลี่ยนชื่อ, ลบ) และย้ายโฟลเดอร์จัดเก็บพร้อม Migrate ไฟล์เดิมได้ครบจบในหน้าเดียว

### โครงสร้าง UI & State สำคัญ
1. **Header & Folder Status Strip**: ปุ่ม `"🔄 รีเฟรช"`, `"📂 เปิดโฟลเดอร์"` (เปิดใน OS File Explorer), ปุ่ม `"📁 เปลี่ยนโฟลเดอร์จัดเก็บ"` (`change_gallery_folder`) และแถบแสดง Path โฟลเดอร์ปัจจุบัน + จำนวนภาพ (`lbl_count_badge`)
2. **Filter & View Bar**: ช่องค้นหา (`search_var`, Debounce 180ms), Dropdown ห้อง (`opt_class`) และชั้นปี (`opt_year`) ที่สร้าง Facet อัตโนมัติจากไฟล์ที่สแกนเจอ, ช่องวันที่ (`date_var`), Checkbox `"รวมโฟลเดอร์ย่อย"` (`recursive_var` default `True`), ปุ่มสลับโหมด Grid/List (`toggle_view_mode`), และปุ่มล้างตัวกรอง
3. **Split Workspace (ซ้าย 5 : ขวา 6)**:
   - **ฝั่งซ้าย (`left_card`)**: พื้นที่เลื่อน `gallery_scroll` แสดงการ์ด 2 คอลัมน์ (Grid Mode) หรือแถวรายการ (List Mode) พร้อม Pagination Bar (`PAGE_SIZE = 40`)
   - **ฝั่งขวา (`right_card`)**:
     - *Preview Toolbar*: ปุ่มซูม `🔍-`, `🔍+`, `พอดีจอ` (`zoom_fit`), `100%` (`zoom_actual`) และป้ายเปอร์เซ็นต์ (`lbl_zoom`)
     - *Preview Canvas (`tk.Canvas`)*: รองรับการลากเมาส์เพื่อ Pan (`scan_mark`/`scan_dragto`), หมุนลูกกลิ้งเมาส์เพื่อ Zoom (`<MouseWheel>`), และปรับขนาดอัตโนมัติแบบ Debounce 60ms เมื่อหน้าต่างเปลี่ยนขนาด (`<Configure>`)
     - *Metadata & Actions Card*: แสดงเลขที่ใบเสร็จ (ถ้าถูก Void จะขึ้น `[ยกเลิกแล้ว]` สีแดง), ชื่อผู้ชำระ, ห้อง, วันที่, ขนาดไฟล์/พิกเซล, ยอดสุทธิ พร้อมปุ่ม `"📜 ดูในประวัติใบเสร็จ"` (`open_selected_in_history`) และแถบปุ่มจัดการไฟล์ (`💾 บันทึกเป็น`, `📦 ย้าย`, `✏️ เปลี่ยนชื่อ`, `📂 โฟลเดอร์`, `🗑️ ลบ`)

### จุดเชื่อมต่อกับ `core/` & `exporters/`
หน้านี้ทำงานผสานกับโมดูล **`core/receipt_gallery.py`** เป็นหลัก:
- **สแกนและกรอง**: `resolve_gallery_folder()`, `compute_gallery_folder_signature()`, `scan_receipt_images(folder, db, recursive)` (ดึง Metadata จาก DB มาเสริมข้อมูลไฟล์ภาพ), `get_gallery_filter_options()`, `filter_receipt_images()`, `find_matching_records()`
- **ซิงก์และสร้างภาพอัตโนมัติ**: `ensure_receipt_image()` (ใน `focus_receipt` เมื่อมี `auto_generate=True` จะเรนเดอร์ PNG ให้ทันทีหากยังไม่มีไฟล์บนดิสก์), `find_best_receipt_image()`
- **จัดการไฟล์และโฟลเดอร์**: `migrate_receipt_folder()`, `copy_receipt_image()`, `move_receipt_image()`, `rename_receipt_image()`, `delete_receipt_image()`

### จุดสำคัญที่ควรรู้เวลาแก้โค้ด (Gotchas & Permissions)
- **2-Stage Asynchronous Lazy Loading (ป้องกัน UI ค้าง)**:
  - ขั้นที่ 1: สร้าง Widget การ์ดทีละ `CARD_BATCH_SIZE = 12` ใบ ทุก 10ms (`_render_card_batch`)
  - ขั้นที่ 2: โหลดและย่อรูป Thumbnail ทีละ `THUMB_BATCH_SIZE = 8` รูป ทุก 15ms (`_load_thumb_batch`)
  - เมื่อสลับออกจากแท็บ `on_hide()` จะยกเลิก Timer ที่ค้างอยู่ (`after_cancel`) โดยไม่ล้างคิว เพื่อให้ `on_show()` กลับมาเรนเดอร์ต่อได้ทันทีหากโฟลเดอร์ยังไม่เปลี่ยน!
- **ป้องกัน Windows File Lock (`PermissionError`)**:
  - ทั้ง `_load_thumbnail_ctk_image()` และ `select_record()` เปิดภาพผ่าน `with Image.open(...) as raw:` แล้วแปลง `ImageOps.exif_transpose(raw).convert("RGBA")` ทันทีเพื่อให้ PIL ปิด File Handle ก่อนที่ผู้ใช้จะกด Rename/Move/Delete
  - ก่อนเรียก `move_receipt_image()`, `rename_receipt_image()`, `delete_receipt_image()` หรือ `migrate_receipt_folder()` โค้ดจะเรียก `self.clear_preview()` ก่อนเสมอเพื่อปล่อย Reference ของภาพ
- **Path Traversal Guard**: `rename_receipt_image()` และ `delete_receipt_image()` ส่งพารามิเตอร์ `allowed_root=self.get_gallery_folder()` เพื่อป้องกันการแก้ไข/ลบไฟล์นอกโฟลเดอร์คลังภาพ
- **สิทธิ์ RBAC (`gallery.manage`)**: ผู้ที่ไม่มีสิทธิ์ (เช่น Read-only Auditor) ยังสามารถดูภาพ ซูม บันทึกสำเนา (`save_as_selected`) และเปิดโฟลเดอร์ได้ แต่ปุ่ม `เปลี่ยนโฟลเดอร์จัดเก็บ`, `ย้าย`, `เปลี่ยนชื่อ`, และ `ลบ` จะถูก Disable และตรวจซ้ำใน `_require_gallery_manage()`

---

## 7.10 Students & Fee Catalog View (`ui/students_view.py`)

### หน้าที่หลัก (Purpose)
`StudentAndFeeCatalogView` (Tab key: `students`) ทำหน้าที่เป็น **หน้าจอจัดการฐานข้อมูลนักศึกษาแบบครบวงจร** ครอบคลุมการค้นหา/กรองหลายมิติแบบแบ่งหน้า, เพิ่ม/แก้ไข/ลบรายชื่อนักศึกษา, นำเข้าข้อมูลจากไฟล์ Excel/CSV, ควบคุมการแสดงเลขบัตรประชาชนตามมาตรฐาน PDPA, รวมถึงเรียกใช้งานเวิร์กโฟลว์ระดับปีการศึกษาอย่าง **เปิดภาคเรียนใหม่** และ **เลื่อนชั้นปีอัตโนมัติ**

> **ข้อสังเกตสำคัญเชิง Reverse Engineering (ชื่อคลาส vs หน้าที่จริง):** แม้คลาสจะชื่อ `StudentAndFeeCatalogView` (เป็นชื่อเดิมจากโครงสร้างรุ่นแรก) แต่ในเวอร์ชันปัจจุบัน **ส่วนจัดการ Fee Catalog ถูกย้ายไปอยู่ที่แท็บ 2 ของ `SettingsAndBackupView` (`ui/settings_view.py`) เรียบร้อยแล้ว** หน้า `students_view.py` จึงรับผิดชอบเฉพาะข้อมูลนักศึกษาและวงจรปีการศึกษาเท่านั้น

### โครงสร้าง UI & State สำคัญ
1. **Top Header**: ปุ่ม Action 3 ปุ่ม คือ `"🎓 เลื่อนชั้นปีอัตโนมัติ"` (`open_promote_students_modal`), `"🚀 เปิดภาคเรียนใหม่"` (`open_new_term_modal`), และ `"นำเข้า Excel / CSV"` (`import_students_dialog`)
2. **Top Filter Bar (2 แถว)**:
   - *แถว 1*: กรองปีที่เข้า/รุ่น (`flt_year_cohort_var` จาก `get_distinct_student_years()`), กรองชั้นปี (`ปี 1`–`ปี 4`), กรองสาขา (`flt_dept_var`), กรองห้อง (`flt_cls_var`), ช่องค้นหา (`ent_search` Debounce 250ms), และปุ่มรีเซ็ต
   - *แถว 2*: เลือกภาคเรียนที่แสดงสถานะชำระเงิน (`term_var`), Checkbox `"แสดงผู้จบการศึกษาด้วย (Graduated)"` (`show_graduated_var`), **PDPA Reveal Toggle** (`chk_reveal_pdpa` — แสดงเฉพาะผู้ที่มีสิทธิ์ `pdpa.reveal` ส่วน Role อื่นจะเห็นป้าย `🔒 PDPA Masking เปิดใช้งาน`), และสรุปจำนวนนักศึกษา (`lbl_term_summary`)
3. **Center DataTable**: แบ่งหน้าละ 100 คน (`page_size = 100`) แสดงรหัส, ชื่อ-สกุล, เลขบัตร ปชช. (PDPA), ชั้นปี, ห้อง, สาขา, คณะ, ยอดชำระในภาคเรียน และสถานะภาคเรียน
4. **Bottom Editor Bar (`form_card`)**: ฟอร์ม 2 แถว (รหัส, ชื่อ-สกุล, ชั้นปี, ระดับชั้น/ห้อง, เลขบัตร ปชช., แผนกวิชา, คณะวิชา) + แถวปุ่มบันทึก/ล้างฟอร์ม/ลบ เมื่อเลือกห้องใน `opt_form_cls` เมธอด `_on_form_cls_change()` จะดึงตัวเลขชั้นปี (`1`–`4`) มาเติมให้อัตโนมัติ

### จุดเชื่อมต่อกับ `core/` & `exporters/`
- **Database**: `count_students()`, `get_students()`, `get_student_by_code()`, `get_distinct_student_years()`, `add_student()`, `update_student()`, `delete_student()`, `bulk_import_students()`
- **Shared Lifecycle Modals (`ui/view_helpers.py`)**: `_open_new_academic_term_dialog()` และ `_open_promote_students_dialog()` เมื่อทำงานสำเร็จจะเรียก `self.on_config_updated()` และ `self._notify_config_updated()` (จาก `ConfigNotifyMixin`) เพื่อกระจายการเปลี่ยนแปลงไปยังทุกแท็บในแอป
- **Security**: `SecurityManager.format_citizen_id_pdpa(citizen_id, role, reveal)`

### จุดสำคัญที่ควรรู้เวลาแก้โค้ด (Gotchas & Permissions)
- **ป้องกันการเขียนทับเลขบัตรประชาชนด้วยค่าที่ถูก Mask**: ใน `save_or_update_student()` หากช่อง `ent_citizen_id` มีตัวอักษร `'X'` (เช่น `1-7299-XXXXX-XX-6`) หรือเป็นค่าว่าง ระบบจะส่ง `citizen_id=None` ไปให้ `db.update_student()` เพื่อคงเลขบัตรประชาชนต้นฉบับไว้ในฐานข้อมูล ไม่ให้ข้อมูลจริงเสียหาย
- **โหมดอ่านอย่างเดียว (Read-Only Guard)**: หากผู้ใช้ไม่มีสิทธิ์ `students.manage` (เช่น Auditor) ปุ่ม Header, ปุ่มบันทึก/ลบ และช่องกรอกทั้งหมดจะถูก Disable พร้อมขึ้นข้อความเตือนสีส้ม แต่ตอนคลิกแถวในตาราง (`on_select_row`) หรือกดล้างฟอร์ม (`clear_form`) โค้ดจะปลดล็อกช่องกรอกชั่วคราวเป็น `"normal"` เพื่อเติม/ลบข้อความ แล้วค่อยล็อกกลับเป็น `"disabled"`
- **PDPA Live Toggle**: การติ๊ก `chk_reveal_pdpa` จะรีเฟรชทั้งตารางและช่อง `ent_citizen_id` ของแถวที่เลือกอยู่ทันทีโดยอ้างอิงจาก `self._selected_raw_citizen_id`

---

## 7.11 Course Registration View (`ui/course_registration_view.py`)

### หน้าที่หลัก (Purpose)
`CourseRegistrationView` (Tab key: `registration`) เป็นหน้าจอจัดการการลงทะเบียนรายวิชาและออกเอกสารราชการ **"บัตรลงทะเบียนรายวิชา (อศท.28)"** พร้อมส่วนฉีกใบนำฝากธนาคารกรุงไทย (ตามแบบฟอร์มต้นฉบับ EXofBill) รองรับการจัดการรายวิชา (รหัสวิชา, ชื่อวิชา, ท., ป., นก.) สูงสุด 15 วิชา

### โครงสร้าง UI & State สำคัญ
1. **Top Header**: มีปุ่ม `"โหลดวิชาตามหลักสูตรต้นฉบับ (11 วิชา)"` (`load_default_ex_courses`)
2. **Step 1 — Student & Curriculum Metadata Card (`stu_card`)**: แถบค้นหาด่วน (Debounce 250ms) + `SearchableDropdown` เลือกนักศึกษา (`STUDENT_DROPDOWN_LIMIT = 200`), ตามด้วยช่องกรอกรหัส นศ. (Enter/FocusOut ค้นหาอัตโนมัติ), ชื่อ-สกุล, ระดับชั้น/ห้อง, สาขาวิชา, ประเภทวิชา, กลุ่มอาชีพ และปีการศึกษา
3. **Step 2 — Add Course Row Bar (`add_bar`)**: เลือกรายวิชาจาก `course_catalog` (`opt` → เติมข้อมูลลงช่อง รหัสวิชา, ชื่อวิชา, ท., ป., นก. อัตโนมัติ) แล้วกด `"➕ เพิ่มรายวิชา"`
4. **Center DataTable**: แสดงรายวิชาที่ลงทะเบียนใน `self.registered_courses`
5. **Bottom Bar**: แสดงผลรวมชั่วโมง ทฤษฎี (`ท.`), ปฏิบัติ (`ป.`), หน่วยกิต (`นก.`) และค่าธรรมเนียม, ตัวเลือกรูปแบบแม่แบบ (`reg_style_var`), ปุ่มลบวิชาที่เลือก และปุ่ม `"บันทึก & พิมพ์ อศท.28 (.pdf)"`

### การเชื่อมโยงกับ Feature Flag `show_course_registration`
หน้าจอนี้ถูกซ่อนเป็นค่าเริ่มต้น (`"show_course_registration": False` ใน `core/config.py`) และเชื่อมโยงกัน 3 จุดทั่วระบบ:
1. **การเปิด/ปิดแบบ Real-time**: อยู่ใน `SettingsAndBackupView` Tab 1 (`chk_show_registration` → `on_toggle_course_registration()` บันทึกลง `config.json` และเรียก `_notify_config_updated()`)
2. **การซ่อน/แสดงปุ่ม Sidebar**: `MainWindow.refresh_nav_visibility()` ตรวจ `bool(self.config.get("show_course_registration", False))` ร่วมกับ RBAC `students.manage` แล้ว Pack/Unpack ปุ่มทันที
3. **การป้องกันการเข้าถึงตรงและล้าง Cache**: ใน `MainWindow.switch_tab("registration")` หาก Flag เป็น `False` จะสั่ง `_discard_cached_view("registration")` และเด้งกลับไปหน้า `dashboard` รวมถึง `get_visible_tutorial_pages()` ก็จะข้ามหน้านี้ในโหมด Tutorial ด้วย

### จุดเชื่อมต่อกับ `core/` & `exporters/`
- **Database**: `get_course_catalog()`, `get_students()`, `count_students()`, `get_student_by_code()`, `get_student_registered_courses()`, `upsert_course_catalog()` (บันทึกรายวิชาใหม่เข้าคลังอัตโนมัติเมื่อกดเพิ่ม), `save_student_registered_courses()`
- **Exporters**: `export_document_auto()` ส่ง `payload` ที่มี `"report_type": "COURSE_REGISTRATION"` เพื่อเรนเดอร์เป็น PDF/DOCX แบบฟอร์ม อศท.28

### จุดสำคัญที่ควรรู้เวลาแก้โค้ด (Gotchas & Permissions)
- **ค่าธรรมเนียม Hardcoded ฿1,130.00**: ทั้งป้ายสรุปยอด `lbl_totals` และ `payload["fee_items"]` ใน `save_and_export_registration_card()` กำหนดรายการค่าธรรมเนียมตายตัว 3 รายการ (อินเตอร์เน็ต 300 + ครูผู้เชี่ยวชาญ 500 + สภาพแวดล้อม 330 = 1,130 บาท) หากต้องการให้ดึงจาก Fee Catalog หรือตามหน่วยกิตในอนาคต ต้องแก้ตรงจุดนี้
- **Quirk รหัสนักศึกษาต้นแบบ**: ตอนเริ่มต้น (`__init__`) มีการเรียก `refresh_student_dropdown(prefer_code="69219100049")` และใน `_populate_student_fields()` มีเงื่อนไขเฉพาะเจาะจงแปลง `"ปวช.1"` เป็น `"ปวช. 1/2"` สำหรับรหัสตัวอย่าง `69219100049` (เพื่อให้ตรงกับเอกสารตัวอย่าง EXofBill)
- **สิทธิ์ RBAC**: ต้องมีสิทธิ์ `students.manage` ทั้งตอนเข้าแท็บและตอนกด `save_and_export_registration_card()`

---

## 7.12 Settings & Backup View (`ui/settings_view.py`)

### หน้าที่หลัก (Purpose)
`SettingsAndBackupView` (Tab key: `settings`) เป็นศูนย์กลางการตั้งค่าระบบทั้งหมดสำหรับผู้ดูแลระบบ (ADMIN) รวม 4 แท็บย่อยไว้ในหน้าเดียว ได้แก่ ข้อมูลสถานศึกษา & เลขที่ใบเสร็จ/ภาคเรียน, คลังรายการค่าธรรมเนียม (Fee Catalog), จัดการตัวเลือก Dropdown กลาง (Master Options), และระบบสำรอง/กู้คืนฐานข้อมูล + Webhook

### โครงสร้าง UI & State สำคัญ
ด้านบนมี `SectionHeader` พร้อมปุ่มทางลัด `"บันทึกการตั้งค่าทั้งหมด"` และ `"สำรองข้อมูลด่วน (.zip)"` (หากผู้ใช้ไม่มีสิทธิ์ `settings.manage` จะแสดงแถบแบนเนอร์สีเหลือง `🔒 โหมดอ่านอย่างเดียว` และ Disable ปุ่มสำคัญทั้งหมด) ถัดลงมาคือแถบ 4 แท็บ (`tab_buttons`) ที่สร้างเนื้อหาแบบ **Lazy Tab Building** (`self._built_tabs` — สร้างเฉพาะ `general` ตอนเปิดครั้งแรก อีก 3 แท็บจะสร้างเมื่อผู้ใช้คลิกครั้งแรก):

1. **แท็บ 1: ข้อมูลสถานศึกษา & ใบเสร็จ (`general`)**
   - *การ์ดซ้าย*: ชื่อสถานศึกษา, ที่อยู่, เลขประจำตัวผู้เสียภาษี, รูปแบบใบเสร็จ (`CLASSIC`/`MODERN`), โฟลเดอร์ส่งออกเอกสาร (`browse_export_folder`), และ **การ์ดจัดการภาคเรียนและปีการศึกษา** (`acad_card`) ที่มีป้ายแสดงภาคเรียนปัจจุบัน (`lbl_active_term_badge`) พร้อมปุ่ม `"🚀 เปิดภาคเรียนใหม่"` และ `"🎓 เลื่อนชั้นปีอัตโนมัติ"`
   - *การ์ดขวา*: ปีการศึกษา/ปีงบ, ภาคเรียนปัจจุบัน (`opt_term` — เมื่อบันทึกจะเรียก `db.switch_active_term()`), ตำแหน่งผู้รับเงิน (`opt_pos`), เล่มที่ใบเสร็จ, คำนำหน้า (Prefix), ช่วงเลขที่เริ่มต้น–สิ้นสุด, Checkbox `auto_backup_on_exit`, และ **Feature Flag Card** เปิด/ปิดเมนู `"ทะเบียนวิชา (อศท.28)"` (`show_course_registration`)
   - *แถบล่าง*: ปุ่ม `"💾 บันทึกการตั้งค่าข้อมูลสถานศึกษา & ใบเสร็จ"` (`save_general_config`) และ `"🔄 คืนค่าเริ่มต้น"` (`reset_general_config_defaults`)

2. **แท็บ 2: รายการค่าธรรมเนียม (`fees` — Fee Catalog CRUD)**
   - ตัวกรองหลักสูตร (`fee_filter_curr_var`) + ช่องค้นหา (Debounce 250ms) + ตาราง `fee_table`
   - ฟอร์มด้านล่างสำหรับเพิ่ม/แก้ไข/ลบรายการค่าธรรมเนียม: รหัสรายการ, ชื่อรายการ, หลักสูตร, ราคา, หน่วยกิต และประเภทคิดเงิน (`FIXED - เหมาจ่าย` หรือ `PER_CREDIT - คิดตามหน่วยกิต`)

3. **แท็บ 3: จัดการตัวเลือก Dropdown (`dropdowns` — Master Options CRUD)**
   - จัดการ 6 หมวดหมู่หลักผ่าน `self.category_labels`: `CURRICULUM`, `FACULTY`, `DEPARTMENT`, `CLASS_LEVEL`, `TERM`, และ `CASHIER_POSITION`
   - รองรับเพิ่ม (`add_dropdown_option`), แก้ไข (`update_dropdown_option`), และลบ (`delete_dropdown_option`) โดยทุกครั้งที่เปลี่ยนค่าจะเรียก `_refresh_options_after_dropdown_change()` เพื่ออัปเดต Dropdown ในแท็บ 1/2 และแจ้งทุกหน้าจอในแอปผ่าน `_notify_config_updated()`

4. **แท็บ 4: สำรองข้อมูล & ความปลอดภัย (`backup`)**
   - แถวบน: 4 `StatCard` สรุปภาพรวมฐานข้อมูล (จำนวนนักศึกษา, ใบเสร็จที่ออกแล้ว, ยอดรับชำระสะสม, สถานะ `SHA-256 Verified`)
   - *การ์ดซ้าย (Database Backup & Restore)*: สำรองด่วน `.db` (`run_quick_db_backup`), สำรองครบวงจร `.zip` รวมสลิปหลักฐาน (`run_zip_backup`), กู้คืนฐานข้อมูล `.db` (`run_restore_db`), และปุ่มตรวจสอบ Audit Hash Chain (`test_audit_integrity`)
   - *การ์ดขวา (Webhook Integration)*: เปิด/ปิด Webhook, ตั้งค่า Webhook URL, ยอดแจ้งเตือนขั้นต่ำ (`webhook_alert_threshold`), ปุ่มบันทึก (`save_webhook_config`), และปุ่มทดสอบส่งสัญญาณ (`test_webhook_connection`)

### จุดเชื่อมต่อกับ `core/` & `exporters/`
- **Config & Backup**: `save_config()`, `get_default_config()`, `backup_database()`, `export_full_zip_backup()`, `restore_database()`
- **Database**: `switch_active_term()`, `get_fee_catalog()`, `upsert_fee_item()`, `delete_fee_item()`, `get_options()`, `add_option()`, `update_option()`, `delete_option()`, `get_dashboard_summary()`, `verify_audit_integrity()`, `initialize_schema()`, `_ensure_academic_terms_and_enrollments()`, `invalidate_cache()`, `get_active_term()`
- **Webhook**: `FinanceWebhookDispatcher.notify_event_async(event_type="TEST_PING", ...)`

### จุดสำคัญที่ควรรู้เวลาแก้โค้ด (Gotchas & Permissions)
- **ลำดับการกู้คืนฐานข้อมูล (`run_restore_db`)**: หลังเรียก `restore_database(src, db_path)` โค้ดจะรัน 5 ขั้นตอนต่อเนื่องเพื่อไม่ให้ State ของแอปค้างกับฐานข้อมูลเก่า: (1) `initialize_schema()` เผื่อไฟล์สำรองเป็น Schema เก่า, (2) `_ensure_academic_terms_and_enrollments()`, (3) `invalidate_cache()`, (4) ดึง `get_active_term()` จาก DB ที่กู้คืนมาอัปเดตลง `config["current_semester"]` & `config["fiscal_year"]`, และ (5) เรียก `on_config_updated()` + `_notify_config_updated()` เพื่อรีเฟรชทุกหน้าจอทันที
- **Compatibility Shim (`@property def tabs`)**: คลาสนี้มี property `tabs` คืนค่า `_TabviewCompat` ที่มีเมธอด `.set()` และ `.get()` เพื่อให้ชุดทดสอบหรือโค้ดเดิมที่เคยเรียก `CTkTabview` ยังคงทำงานร่วมกับแถบปุ่ม 4 แท็บแบบใหม่ได้ไม่พัง
- **การจัดการบัญชีผู้ใช้ (User Management)**: ไม่มีแท็บจัดการผู้ใช้ใน `settings_view.py` โดยตรง — บัญชีผู้ใช้และรหัสผ่าน (PBKDF2) ถูกจัดการผ่าน `core/database.py` และ `ui/login_window.py` ส่วนสิทธิ์ของแต่ละบทบาท (`ADMIN`, `FINANCE`, `STAFF`, `AUDITOR`) ควบคุมจาก `core/security.py`
- **สิทธิ์ RBAC (`settings.manage`)**: ป้องกันทุกการเขียนข้อมูลด้วย `_require_settings_permission()` ทั้งการบันทึก Config, แก้ไข Fee Catalog, แก้ไข Master Options, Backup/Restore, Webhook และเปิดเทอม/เลื่อนชั้น (ยกเว้นปุ่มตรวจสอบ Audit Chain ที่เปิดให้กดตรวจได้)

---

> **นำทางเอกสาร:** [สารบัญหลัก](./README.md) | [บทก่อนหน้า (07a): สถาปัตยกรรม UI และคอมโพเนนต์กลาง](./07a_ui_architecture_and_components.md) | [บทถัดไป (08): ชุดทดสอบอัตโนมัติ (Testing Suite)](./08_testing_suite.md)
