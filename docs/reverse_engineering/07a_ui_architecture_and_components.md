# บทที่ 7a: สถาปัตยกรรม UI พื้นฐาน, คอมโพเนนต์ใช้ซ้ำ, ระบบแจ้งเตือน และ Tutorial Overlay

[สารบัญหลัก](./README.md) | [บทก่อนหน้า (06): Exporters และ Webhook](./06_exporters_and_webhook.md) | [บทถัดไป (07b): หน้าจอฟีเจอร์หลัก (Feature Views)](./07b_ui_feature_views.md)

---

บทนี้จะพาเจาะลึก "โครงกระดูกและระบบประสาทส่วนกลาง" ของส่วนติดต่อผู้ใช้ (UI Layer) ในระบบ **SPVC Smart Tuition & Receipt System (CollegeFinanceGodApp)** ซึ่งพัฒนาด้วย **CustomTkinter + Tkinter + Win32 API (ผ่าน `ctypes`)**

หากคุณเคยสงสัยว่าทำไมแอป Python/Tkinter นี้ถึงมีหน้าตาคมชัดแบบ Corporate Flat Design, ไอคอนไม่แตกบนจอ High-DPI, เปลี่ยนหน้าจอแล้วไม่กระพริบขาว (Zero Flicker), Dropdown ค้นหาได้ลื่นแม้มีข้อมูลเป็นพันรายการ และมีระบบ Tutorial เจาะรู Spotlight ทับหน้าจอได้ — คำตอบทั้งหมดซ่อนอยู่ใน 9 ไฟล์หลักที่เรากำลังจะชำแหละในบทนี้ครับ

---

## 7.1 ระบบ Theme, Assets และ Icon Manager

ไฟล์ที่เกี่ยวข้อง:
- `ui/theme.py`
- `ui/icon_manager.py`
- โฟลเดอร์ `ui/assets/`

### 7.1.1 ระบบ Design Tokens และ Pure Sharp Theme (`ui/theme.py`)

คลาส `AppTheme` ทำหน้าที่เป็น **Single Source of Truth** สำหรับหน้าตาของทั้งแอป โดยยึดแนวคิด **Corporate Navy, Slate & Soft Ice-Blue** และ **Pure Flat Rectangular Design** (ไร้ขอบมน `RADIUS = 0`)

| หมวดหมู่ | Token สำคัญใน `AppTheme` | รายละเอียดทางเทคนิค |
| :--- | :--- | :--- |
| **Typography** | `FONT_FAMILY = "Leelawadee UI"`, `FONT_MONO = "Consolas"` | เลือก `Leelawadee UI` แทน `Tahoma` เพราะรองรับ **Windows ClearType** สำหรับสระและวรรณยุกต์ภาษาไทย ไม่เกิดขอบหยักแบบ bitmap font รุ่นเก่า |
| **Font Hierarchy** | `FONT_TITLE (20, bold)`, `FONT_SECTION (15, bold)`, `FONT_BODY (14)`, `FONT_LABEL (13, bold)`, `FONT_CAPTION (12)` | Tuple มาตรฐานที่ส่งให้ CustomTkinter widgets โดยตรง |
| **Spacing & Height** | `SPACE_XS..LG` (4, 8, 16, 24), `CTRL_H_SM/MD/LG` (32, 36, 42) | คุมระยะห่างและความสูงของปุ่ม/ช่องกรอกให้สม่ำเสมอทุกหน้า |
| **Color Palette** | แบ่ง 7 กลุ่ม: Surfaces (`#F8FAFC`/`#FFFFFF`), Sidebar (`#0F172A`), Brand Navy (`#1E3A8A`/`#1E40AF`), Borders, Form Controls, Typography, Semantic (`COLOR_SUCCESS` Teal `#0F766E`, `COLOR_DANGER` Crimson `#B91C1C`, `COLOR_WARNING` Amber `#B45309`) | เลือกใช้สีโทนองค์กรที่กลมกลืน ไม่ฉูดฉาด |
| **Status Mapping** | `STATUS_THAI_MAP` + `AppTheme.format_status(code)` | แปลงรหัสสถานะ เช่น `PAID` → `"✔ ชำระครบ"`, `PARTIAL` → `"⏳ ค้างบางส่วน"`, `VOIDED` → `"🚫 ยกเลิกแล้ว"` |

#### กลไกสำคัญ 1: `AppTheme.tk_font(font_tuple, scale)` — แก้บั๊กฟอนต์ใหญ่เบิ้ลบนจอ High-DPI
CustomTkinter ตีความขนาดฟอนต์เป็น **pixel** แต่ Native Tkinter widgets (`tk.Entry`, `tk.Listbox`, `ttk.Treeview`) ตีความเลขบวกเป็น **point** ซึ่ง Windows จะคูณ DPI scale ซ้ำอีกรอบ เมธอด `AppTheme.tk_font()` จึงแปลงขนาดฟอนต์ให้เป็น **ค่าติดลบ (negative pixel size)** เช่น `("Leelawadee UI", -18, "bold")` โดยคูณด้วย `ctk.ScalingTracker.get_widget_scaling(self)` เพื่อให้ขนาดตัวอักษรในตารางและ Dropdown ตรงกับ CustomTkinter widgets เป๊ะๆ บนทุกความละเอียดหน้าจอ

#### กลไกสำคัญ 2: Auto Monkey-Patch บังคับขอบเหลี่ยมทั้งระบบ (`apply_sharp_theme`)
ท้ายไฟล์ `ui/theme.py` (บรรทัด 145–156) มีโค้ดที่ทำงานทันทีตอนถูก `import`:
1. เรียก `AppTheme.apply_sharp_theme()` วนลูปใน `ctk.ThemeManager.theme` เพื่อเซ็ตทุก key ที่มีคำว่า `"corner_radius"` ให้เป็น `0`
2. หุ้ม (`monkey-patch`) ฟังก์ชัน `ctk.set_default_color_theme` ด้วย `_set_default_color_theme_sharp()` เพื่อให้แม้ในภายหลังจะมีไฟล์ไหนเรียก `ctk.set_default_color_theme("blue")` ซ้ำ (เช่นใน `main.py`, `LoginWindow`, `MainWindow`) ระบบก็จะบังคับขอบเหลี่ยม `corner_radius = 0` กลับมาให้โดยอัตโนมัติ

---

### 7.1.2 ระบบจัดการไอคอนและ High-DPI Window Icon (`ui/icon_manager.py`)

คลาส `IconManager` แก้ปัญหาคลาสสิกของแอป Tkinter สองเรื่อง: **การใช้ Emoji ราคาถูกบน Sidebar** และ **ไอคอนหน้าต่าง/Taskbar ที่แตกเบลอบน Windows High-DPI**

1. **Vector-to-PNG Generator (`ensure_icons()` & `_save_icon()`)**:
   - หากไฟล์ไอคอนใน `ui/assets/icons/` ยังไม่มี จะใช้ `PIL.ImageDraw` วาดไอคอนเรขาคณิตขนาดความละเอียดสูง **128×128 px** บันทึกลงดิสก์อัตโนมัติ (มี `except OSError` ดักกรณีติดตั้งในโฟลเดอร์ `Program Files` ที่เป็น read-only)
   - สร้าง 3 สถานะสี (`IconManager.COLORS`):
     - `normal`: `#94A3B8` (Slate 400 — ปุ่มปกติ)
     - `active`: `#FFFFFF` (ขาวคมชัด — แท็บที่กำลังเปิด)
     - `accent`: `#38BDF8` (Sky Blue — แบรนด์/ไฮไลต์)
   - ครอบคลุม 12 ชุดไอคอน (`dashboard`, `pos`, `batch_pos`, `registration`, `students`, `receipts`, `gallery`, `settings`, `exit`, `brand`, `chevron_left`, `chevron_right`)
   - เมธอด `get_icon(name, state, size)` จะแคชอ็อบเจกต์ `ctk.CTkImage` ไว้ใน `_cache[(name, state, w, h)]` เพื่อไม่ต้องเปิดไฟล์ภาพจากดิสก์ซ้ำเมื่อสลับแท็บหรือพับ Sidebar

2. **3-Layer High-DPI Window Icon (`set_window_icon(window)`)**:
   เพื่อให้ไอคอนบน Titlebar และ Windows Taskbar คมกริบทุก Scaling (100% / 125% / 150% / 200%) ระบบใช้เทคนิคซ้อนกันถึง 3 ชั้น:
   - **ชั้นที่ 1 (Taskbar Grouping)**: เรียก `shell32.SetCurrentProcessExplicitAppUserModelID("spvc.collegefinance.godapp.2")` เพื่อบอก Windows ว่านี่คือแอปแยก ไม่ใช่ไอคอนงูของ `python.exe`
   - **ชั้นที่ 2 (Multi-Resolution `iconphoto`)**: โหลด `app_icon.png` แล้วพรี-สเกลด้วย `Image.Resampling.LANCZOS` ครบ 8 ขนาด (`16, 20, 24, 32, 48, 64, 128, 256` px) ส่งเข้า `window.iconphoto(False, *photo_images)` พร้อมเก็บ reference ไว้ที่ `window._icon_photo_refs` เพื่อป้องกัน Python Garbage Collector ลบภาพทิ้ง
   - **ชั้นที่ 3 (Native Win32 `WM_SETICON`)**: เรียก `user32.GetSystemMetrics(49/50/11/12)` เพื่อขอขนาดไอคอน Titlebar (`SM_CXSMICON`/`SM_CYSMICON`) และ Taskbar (`SM_CXICON`/`SM_CYICON`) จริงของจอปัจจุบัน แล้วโหลด `.ico` ผ่าน `LoadImageW` ส่งตรงเข้า `HWND` ด้วย `SendMessageW(hwnd, WM_SETICON, ICON_SMALL/ICON_BIG, handle)` โดยตั้งเวลาเรียกซ้ำที่ **`after(50)` และ `after(250)`** เพื่อทับการทำงานของ CustomTkinter ที่มักจะแอบรีเซ็ตไอคอนกลับเป็นโลโก้ CTk หลังหน้าต่างปรากฏ

### 7.1.3 โครงสร้างโฟลเดอร์ `ui/assets/`

```text
ui/assets/
├── app_icon.ico             # ไอคอนหลักหลายความละเอียดสำหรับ Win32 WM_SETICON & iconbitmap
├── app_icon.png             # ต้นฉบับ PNG สำหรับสร้าง multi-resolution iconphoto และ brand icon
├── app_icon_32.png          # พรี-เรนเดอร์ขนาด 32px
├── app_icon_64.png          # พรี-เรนเดอร์ขนาด 64px
├── app_icon_256.png         # พรี-เรนเดอร์ขนาด 256px
├── dialog_icons/            # Vector badge 48x48 สำหรับ ModernDialog (5 ไฟล์)
│   ├── error.png
│   ├── info.png
│   ├── question.png
│   ├── success.png
│   └── warning.png
└── icons/                   # ไอคอน Sidebar 128x128 (12 ชุด × 3 สถานะ = 36 ไฟล์)
    ├── dashboard_{normal,active,accent}.png
    ├── pos_{normal,active,accent}.png
    ├── batch_pos_{normal,active,accent}.png
    ├── registration_{normal,active,accent}.png
    ├── students_{normal,active,accent}.png
    ├── receipts_{normal,active,accent}.png
    ├── gallery_{normal,active,accent}.png
    ├── settings_{normal,active,accent}.png
    ├── exit_{normal,active,accent}.png
    ├── brand_{normal,active,accent}.png
    ├── chevron_left_{normal,active,accent}.png
    └── chevron_right_{normal,active,accent}.png
```

> [!TIP]
> **ข้อควรรู้เมื่อจะแก้โค้ด (Theme & Icons)**
> - ถ้าต้องการเพิ่มไอคอนเมนูใหม่ใน `IconManager.ensure_icons()` อย่าลืมอัปเดตเงื่อนไขตรวจไฟล์แคชที่บรรทัด 137–141 (`test_file` / `gallery_file`) หรือลบไฟล์เก่าใน `ui/assets/icons/` มิฉะนั้น `ensure_icons()` จะ return ออกก่อนเพราะเห็นว่ามีไฟล์เดิมอยู่แล้ว
> - ห้ามลืมเก็บอ้างอิง `PhotoImage` ไว้บน attribute ของ widget (เช่น `window._icon_photo_refs`) เพราะ Tkinter ไม่ได้เพิ่ม refcount ให้ Python object เมื่อจบฟังก์ชันภาพจะหายไปทันที
> - ถ้าสร้าง widget ที่ต้องการขอบมนเฉพาะจุด (เช่น Avatar วงกลม `corner_radius=16` ใน `MainWindow._build_top_header`) ต้องส่ง `corner_radius=...` เข้า constructor โดยตรง เพราะค่า default จาก `ThemeManager` ถูกบังคับเป็น `0` ทั้งหมดแล้ว

---

## 7.2 โครงสร้างหน้าต่างหลักและการสื่อสารข้ามหน้าจอ

ไฟล์ที่เกี่ยวข้อง:
- `ui/main_window.py`
- `ui/views.py`
- `main.py` (การจัดการ Root Window ร่วมกัน)

### 7.2.1 สถาปัตยกรรม Single-Root-Window (`main.py` + `ui/main_window.py`)

เพื่อลดปัญหาหน้าต่างกระพริบหรือหลุดโฟกัสเมื่อผู้ใช้กดออกจากระบบแล้วล็อกอินใหม่ `CollegeFinanceGodApp.run()` ใน `main.py` สร้าง `root = ctk.CTk()` เพียงตัวเดียวแล้วส่งต่อ (`root=root`) ให้ทั้ง `LoginWindow` และ `MainWindow` สลับกันใช้งานใน `while True` loop:
- `MainWindow` ตรวจสอบ `self._owns_root = (root is None)`
- ใน `MainWindow.show()` จะสร้าง UI ทั้งหมดภายในคอนเทนเนอร์ `self._shell_frame` ที่ **ยังไม่ถูก `.pack()`** เพื่อประกอบ Sidebar, Top Header และ Dashboard ให้เสร็จในหน่วยความจำก่อน แล้วค่อย `.pack(fill="both", expand=True)` ทีเดียวพร้อม `state("zoomed")` เพื่อไม่ให้เห็น widget ค่อยๆ โผล่ทีละชิ้น
- เมื่อกด Logout (`logout()` → `on_close()`), หาก `_owns_root` เป็น `False` จะทำลายแค่ `self._shell_frame`, ล้าง `self._view_cache`, และเรียก `self.root.quit()` (ออกจาก `mainloop` โดยไม่ทำลาย `root`) เพื่อให้ `main.py` วนกลับไปเปิด `LoginWindow` บน `root` เดิมได้ทันที

```mermaid
flowchart TB
    Root["ctk.CTk (Single Root Window)"]
    Root --> Shell["_shell_frame (Unpacked until ready)"]
    Shell --> Sidebar["sidebar (left: 250px expanded / 72px collapsed)"]
    Shell --> RightShell["right_shell (right: expand=True)"]

    subgraph SidebarParts["โครงสร้าง Sidebar"]
        direction TB
        STop["sidebar_top: Brand + Toggle Button + opt_cashier (SearchableDropdown)"]
        SNav["sidebar_nav: 8 Nav Buttons (RBAC + Config Filtered)"]
        SBot["sidebar_bottom: lbl_bottom_meta (เล่มที่/ภาคเรียน) + btn_tutorial + btn_exit"]
    end
    Sidebar --> SidebarParts

    subgraph RightParts["โครงสร้างพื้นที่ทำงานหลัก"]
        direction TB
        Header["top_header (56px): lbl_header_title | Avatar + User Name + Role Badge + btn_logout"]
        Content["content_area (grid 1x1): แสดง Active View จาก _view_cache"]
    end
    RightShell --> RightParts

    Content -. "Lazy Init + Cache" .-> V1["dashboard (DashboardView)"]
    Content -.-> V2["pos (SmartReceiptPOSView)"]
    Content -.-> V3["batch_pos (BatchClassReceiptView)"]
    Content -.-> V4["registration (CourseRegistrationView)"]
    Content -.-> V5["students (StudentAndFeeCatalogView)"]
    Content -.-> V6["receipts (ReceiptRegisterView)"]
    Content -.-> V7["gallery (ReceiptGalleryView)"]
    Content -.-> V8["settings (SettingsAndBackupView)"]
```

### 7.2.2 Sidebar Navigation & Role-Based Menu Visibility (RBAC)

`MainWindow` ควบคุมสิทธิ์การมองเห็นและการเข้าถึงเมนูผ่าน 2 ตารางหลักคือ `self.nav_items_config` และ `self.TAB_PERMISSIONS` ซึ่งทำงานร่วมกับ `SecurityManager.has_permission(role, perm)` ใน `core/security.py`:

| `tab_key` | ชื่อเมนูบน Sidebar | Permission ที่ต้องการ | `ADMIN` | `FINANCE` | `AUDITOR` | เงื่อนไขเพิ่มเติม |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `dashboard` | ภาพรวมการเงิน | `dashboard.view` | ✅ | ✅ | ✅ | หน้าเริ่มต้นเสมอ |
| `pos` | ออกใบเสร็จรับเงิน (POS) | `students.pay` | ✅ | ✅ | ❌ | - |
| `batch_pos` | จัดใบเสร็จทั้งห้อง | `students.pay` | ✅ | ✅ | ❌ | - |
| `registration` | ทะเบียนวิชา (อศท.28) | `students.manage` | ✅* | ✅* | ❌ | *แสดงเฉพาะเมื่อ `config["show_course_registration"] == True` |
| `students` | ฐานข้อมูลนักศึกษา | `students.view` | ✅ | ✅ | ✅ | - |
| `receipts` | ประวัติใบเสร็จ | `ledger.view` | ✅ | ✅ | ✅ | - |
| `gallery` | คลังภาพใบเสร็จ | `gallery.view` | ✅ | ✅ | ✅ | - |
| `settings` | ตั้งค่าระบบ | `settings.manage` | ✅ | ❌ | ❌ | - |

**การป้องกันสองชั้น (Defense in Depth)**:
1. **ระดับ UI (`refresh_nav_visibility()`)**: ซ่อนปุ่มที่ไม่มีสิทธิ์ด้วย `pack_forget()` และทำลาย cached view ที่หมดสิทธิ์ด้วย `_discard_cached_view(key)` (รวมถึงปิดช่องเลือกผู้รับเงิน `self.opt_cashier` เป็น `disabled` หากไม่มีสิทธิ์ `students.pay`)
2. **ระดับ Navigation (`switch_tab()`)**: ตรวจสอบ `_has_tab_permission(tab_key)` ซ้ำอีกครั้งก่อนสร้างหรือแสดงหน้าจอ หากไม่มีสิทธิ์จะขึ้น Warning Dialog และเด้งกลับ `dashboard` ทันที (ป้องกันการเรียก `switch_tab()` จากปุ่มลัดในหน้าอื่น)

นอกจากนี้ `toggle_sidebar()` ยังรองรับการพับ/กางแถบเมนูระหว่าง `SIDEBAR_EXPANDED_WIDTH = 250` กับ `SIDEBAR_COLLAPSED_WIDTH = 72` โดยซ่อนข้อความ/ช่องผู้รับเงินและเปลี่ยนปุ่มเมนูเป็นโหมดไอคอนขนาด `(22, 22)` ตรงกลาง

### 7.2.3 Compatibility Facade (`ui/views.py`)

เดิมที View ทั้งหมดเคยรวมอยู่ในไฟล์ `ui/views.py` ก่อนถูก refactor แยกออกเป็นโมดูลย่อย (`pos_view.py`, `students_view.py`, `receipt_register_view.py`, `settings_view.py`, `course_registration_view.py`, `view_helpers.py`) แต่โปรเจกต์ยังคงไฟล์ `ui/views.py` (66 บรรทัด) ไว้เป็น **Compatibility Facade** เพื่อ:
1. ให้โค้ดเดิมและ `MainWindow` ยังสามารถ `from ui.views import ...` ได้โดยไม่พัง
2. **รองรับการ Monkey-Patch ใน Automated Tests**: ใน `ui/view_helpers.py` มีฟังก์ชัน `_resolve_views_hook(name, default_fn)` ที่จะแอบเช็ก `sys.modules.get("ui.views")` ก่อนเรียก `save_config`, `open_document_file`, `show_toast`, และ `ask_receipt_number_resolution` ดังนั้นเมื่อ test สั่ง `monkeypatch.setattr("ui.views.save_config", fake_fn)` โมดูลย่อยทุกตัวจะหันไปเรียก `fake_fn` โดยอัตโนมัติ!

### 7.2.4 การสื่อสารข้ามหน้าจอ: `ConfigNotifyMixin` และ View Lifecycle

เมื่อผู้ใช้เปลี่ยนการตั้งค่าสำคัญในหน้าใดหน้าหนึ่ง (เช่น เปิดภาคเรียนใหม่, เปลี่ยนเลขเล่มใบเสร็จ, เปิด/ปิดเมนู อศท.28 ใน `SettingsAndBackupView`, `SmartReceiptPOSView`, หรือ `StudentAndFeeCatalogView`) หน้าจออื่นที่ถูกแคชอยู่ใน `_view_cache` ต้องรู้ตัวและอัปเดตตามทันที

1. **ขาขึ้น (`ConfigNotifyMixin` ใน `ui/view_helpers.py`)**:
   - View ที่แก้ config ได้จะสืบทอด `ConfigNotifyMixin` และเก็บ callback `self._on_config_updated_callback = on_config_updated` (ซึ่ง `MainWindow._create_view()` ฉีดให้โดยตรวจ signature ผ่าน `_accepts_kwarg()` ก่อนเพื่อความปลอดภัย)
   - เมื่อบันทึก config สำเร็จ View จะเรียก `self._notify_config_updated()`
2. **ขาลง (`MainWindow.on_config_updated()`)**:
   - ใช้ flag `self._propagating_config_update` กัน infinite recursion loop
   - สั่ง `self.refresh_nav_visibility()` และ `self._refresh_bottom_meta()` (อัปเดตป้าย `เล่มที่ ... • ภาคเรียน ...` และ Window Title)
   - วนลูปทุก View ใน `_view_cache` + `current_view` (เช็ก `winfo_exists()` ก่อนเสมอ) แล้วเรียก `view.on_config_updated()`
3. **Cross-Tab Deep Linking**:
   - `MainWindow` ส่ง callback `on_navigate=self.switch_tab`, `on_open_in_gallery=self.open_receipt_in_gallery`, และ `on_open_in_history=self.open_receipt_in_history` ให้ View ต่างๆ เพื่อกระโดดข้ามแท็บพร้อมโฟกัสเลขที่ใบเสร็จเป้าหมายได้ทันที

#### วงจรชีวิตของ View (`on_show` / `on_hide` / `on_config_updated`) ใน `switch_tab()`

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant MW as MainWindow.switch_tab()
    participant Curtain as WindowTransitionCurtain
    participant OldV as old_view
    participant NewV as target_view (_view_cache)

    User->>MW: คลิกแท็บใหม่ (tab_key)
    MW->>MW: ตรวจ RBAC & config flag + ปิด SearchableDropdown ที่ค้างอยู่
    MW->>Curtain: atomic_transition().__enter__() (แคปภาพหน้าจอเดิมบังไว้)
    MW->>MW: freeze_window_redraw(_shell_frame) [WM_SETREDRAW=0]
    MW->>MW: เปลี่ยนสีปุ่ม Sidebar (Active/Normal)
    alt ยังไม่มีใน _view_cache
        MW->>NewV: _create_view(tab_key) -> เก็บลง _view_cache
    end
    opt old_view มีเมธอด on_hide()
        MW->>OldV: old_view.on_hide() (เช่น หยุด background thumb loader)
    end
    MW->>NewV: grid(row=0, column=0, sticky="nsew") & lower(old_view)
    opt เป็น View จาก Cache (is_cached=True) และมี on_show()
        MW->>NewV: current_view.on_show() (รีเฟรชข้อมูลล่าสุดจาก DB)
    end
    MW->>MW: ensure_page_ready(current_view) [suppress_page_repaint=True]
    MW->>NewV: tkraise()
    MW->>OldV: grid_remove() (ซ่อนไว้ใน cache ไม่ทำลายทิ้ง)
    MW->>MW: ออกจาก freeze_window_redraw [WM_SETREDRAW=1 + RedrawWindow]
    MW->>MW: ensure_page_ready(current_view) [repaint=True ลง DWM surface]
    MW->>Curtain: atomic_transition().__exit__() (ถอนม่านออกใน 1 VSync)
```

### 7.2.5 Global Error Guard, Exit Auto-Backup และข้อเท็จจริงเรื่อง Auto-lock Timer

- **Global Error Guard (`_on_tkinter_callback_exception`)**: `MainWindow.show()` จับทั้ง `self.root.report_callback_exception` และ `sys.excepthook` เพื่อไม่ให้มี exception ตกหล่นเงียบๆ โดยจะบันทึก full stacktrace ลง `error_log.txt` และแปลสาเหตุยอดฮิต (`PermissionError`, `database is locked`, `no application is associated`) เป็นข้อความภาษาไทยที่เจ้าหน้าที่เข้าใจได้
- **Exit Auto-Backup (`on_close`)**: ทำลาย Welcome Dialog, หยุด Tutorial, ทำลาย `WindowTransitionCurtain` และหาก `config.get("auto_backup_on_exit", True)` เป็นจริง จะสำรองฐานข้อมูลผ่าน `backup_database(self.db.db_path)` ก่อนปิดโปรแกรม
- **Auto-lock Timer (ข้อค้นพบจากการ Reverse Engineer)**:
  - ใน `core/config.py` (บรรทัด 52) มีการกำหนดคีย์ `"auto_lock_minutes": 15` ไว้ใน default config schema จริง
  - **อย่างไรก็ตาม ใน `ui/main_window.py` เวอร์ชันปัจจุบันยังไม่มีการผูก Inactivity / Auto-lock Timer Loop เข้ากับ `root`** การล็อกหรือเปลี่ยนผู้ใช้จึงเกิดขึ้นจากการกดปุ่ม `ออกจากระบบ` (`btn_logout` → `self.logout()`) หรือปิดหน้าต่างโดยตรงเท่านั้น

> [!IMPORTANT]
> **ข้อควรรู้เมื่อจะแก้โค้ด (`MainWindow` & Lifecycle)**
> - สังเกตว่า `on_show()` จะถูกเรียก **เฉพาะเมื่อดึง View มาจาก `_view_cache` (`is_cached=True`)** เท่านั้น ส่วนการสร้างครั้งแรก View ต้องโหลดข้อมูลตั้งต้นเองใน `__init__()`
> - เมื่อเพิ่ม View ใหม่และต้องการรับการแจ้งเตือน config change ให้สืบทอด `ConfigNotifyMixin`, รับพารามิเตอร์ `on_config_updated=None`, และ implement เมธอด `def on_config_updated(self):`
> - หากต้องการเปิดใช้งาน **Auto-lock Timer** ตามคีย์ `auto_lock_minutes` ในอนาคต จุดที่เหมาะที่สุดคือการ bind `<Motion>` และ `<KeyPress>` แบบ `add="+"` บน `self.root` ใน `MainWindow.show()` เพื่อรีเซ็ต `self._idle_after_id = self.root.after(minutes * 60_000, self.logout)` และอย่าลืม `after_cancel` ใน `on_close()`

---

## 7.3 Reusable Components & Notification System

ไฟล์ที่เกี่ยวข้อง:
- `ui/components.py` (1,553 บรรทัด)
- `ui/notifications.py` (714 บรรทัด)
- `ui/view_helpers.py` (998 บรรทัด)

### 7.3.1 คอมโพเนนต์หลักใน `ui/components.py`

1. **`SearchableDropdown(ctk.CTkFrame)` — Combobox ค้นหาได้แบบ Zero-Lag**:
   - **ทำไมต้องเขียนเอง?**: `CTkOptionMenu` / `CTkComboBox` ของ CustomTkinter ไม่รองรับการพิมพ์ค้นหาแบบ real-time และจะกระตุกหนักเมื่อมีตัวเลือกหลายร้อยรายการ
   - **สถาปัตยกรรมภายใน**: ใช้ `tk.Entry` (Native) + ปุ่มลูกศร `CTkButton` และสร้าง Popup เป็น `tk.Toplevel` (`wm_overrideredirect(True)`, `-topmost`) บรรจุ `tk.Listbox` + `ttk.Scrollbar` แบบ **Lazy** (สร้างเมื่อคลิก/พิมพ์ และทำลายเมื่อปิด)
   - **ฟีเจอร์เด่น**:
     - Class variable `_active_dropdown` คุมให้เปิดได้ทีละ 1 ตัวทั่วแอป พร้อมติด global hook `<Button-1>` และ `<Configure>` บน `winfo_toplevel()` (เช็กด้วย flag `_searchable_dd_hooked`) เพื่อปิด popup อัตโนมัติเมื่อคลิกนอกกรอบหรือย้ายหน้าต่าง
     - **Debounced Search**: หน่วง `120 ms` เมื่อมี callback `on_search` (เช่น ค้นหานักศึกษาจาก SQLite) และ `30 ms` สำหรับการกรองในหน่วยความจำ (เรียงลำดับ `startswith` ขึ้นก่อน `token_matches`)
     - **Smart Flip Positioning**: คำนวณขอบจอด้านล่าง (`screen_h - 40`) หากพื้นที่ไม่พอจะพลิกไปเปิดด้านบนของช่องกรอกอัตโนมัติ
     - **Drop-in Compatibility**: รองรับ `.get()`, `.set()`, `.configure(values=..., state=...)`, `.cget()`, `allow_custom`, การข้ามหัวข้อคั่นที่ขึ้นต้น-ลงท้ายด้วย `---`, และปุ่มคีย์บอร์ด `Up/Down/Enter/Esc/Tab/MouseWheel`

2. **`StatCard(ctk.CTkFrame)` & `SectionHeader(ctk.CTkFrame)`**:
   - `StatCard`: การ์ด KPI ที่มีแถบสีแนวตั้งกว้าง `3px` ด้านซ้าย พร้อมเมธอด `set_value(value, subtitle=None)` สำหรับอัปเดตตัวเลขแบบไดนามิกโดยไม่ต้องสร้าง widget ใหม่
   - `SectionHeader`: แถบหัวข้อหน้าจอที่จงใจ **pack `self.actions_frame` ไว้ด้านขวา (`side="right"`) ก่อน pack ข้อความชื่อหน้าด้านซ้าย** เพื่อป้องกันปัญหาชื่อหน้ายาวๆ เบียดปุ่ม Action ตกขอบ พร้อมเมธอด `add_action_button(...)`

3. **`DataTable(ctk.CTkFrame)` — ตารางข้อมูลระดับองค์กรรองรับ 100,000+ แถว**:
   - ครอบ `ttk.Treeview` ด้วยธีม `clam` (`style="GodApp.Treeview"`) โดยแคชการตั้งค่า `ttk.Style` แยกตาม root window ผ่าน `_styled_roots: weakref.WeakSet` เพื่อไม่ให้ตั้ง style ซ้ำทุกครั้งที่สร้างตารางใหม่
   - **Dual-Mode Pagination**:
     - *Server/DB-side*: เมื่อเรียก `set_rows(rows, total_count=N, page=P)` ตารางจะแสดงเฉพาะ slice ที่ส่งมาและเรียก callback `on_page_change(new_page)` เมื่อผู้ใช้กดเปลี่ยนหน้า
     - *Client-side Auto-Pagination*: เมื่อไม่ส่ง `total_count` ตารางจะเก็บไว้ใน `_client_rows` และตัดแสดงทีละ `page_size` (ค่าเริ่มต้น 100 แถว) พร้อมเปิดแถบ `pagination_bar` อัตโนมัติเมื่อแถวเกิน `page_size` เพื่อไม่ให้ Treeview ค้าง
   - **File-Explorer Drag-Selection**: ดัก `<ButtonPress-1>`, `<B1-Motion>`, `<ButtonRelease-1>`, และ `<Control-a>` รองรับการลากคลุมหลายแถว, กด `Ctrl`/`Shift` เลือกเพิ่ม, และ auto-scroll เมื่อลากเมาส์ชนขอบบน/ล่าง
   - **Row Tags**: สลับสีแถวคู่/คี่ (`PAID` ขาว / `ODD` Slate-50) และไฮไลต์แถวยกเลิก (`VOIDED` พื้นชมพูอ่อน `#FEF2F2` ตัวอักษรแดงเข้ม `#991B1B`)

4. **`ReceiptNumberResolutionDialog` & `ask_receipt_number_resolution()`**:
   - Modal แก้ปัญหาเมื่อเลขที่ใบเสร็จไม่ผ่านเงื่อนไขจาก Database Layer โดยอ่าน attribute จาก exception (`reason` = `DUPLICATE` / `OUT_OF_RANGE` / `EMPTY`, `receipt_no`, `suggested_next_no`, `suggested_reset_no`, `end_no`, `count_needed`)
   - มีปุ่มแก้ปัญหาในคลิกเดียว คืนค่าเป็น tuple `(action, value)` เช่น `("use_next", ...)`, `("extend_range", ...)`, `("reset_low", ...)`, หรือ `("cancel", None)` โดยใช้ `_compute_extended_end_no()` ขยายเลขสิ้นสุดเพิ่มอย่างน้อย 100 เลขพร้อมคง prefix และ zero-padding เดิม

5. **File & Folder Helpers ใน `ui/components.py`**:
   - `open_document_file(file_path, parent)`: เปิด PDF/DOCX/XLSX ด้วยโปรแกรมเริ่มต้นของ OS (`os.startfile` บน Windows, `open` บน macOS, `xdg-open` บน Linux) พร้อมแจ้งเตือนภาษาไทยหากไฟล์หายหรือไม่มี Default App
   - `format_export_folder_button_text(config)` และ `choose_export_folder(parent, config, on_updated)`

---

### 7.3.2 ระบบแจ้งเตือนและ Global Monkey-Patch (`ui/notifications.py`)

เพื่อให้กล่องข้อความแจ้งเตือนทั้งหมดในโปรแกรมหลุดพ้นจากหน้าตา Windows 95/XP ของ `tkinter.messagebox` โมดูลนี้จึงสร้างชุดแจ้งเตือนใหม่ทั้งหมด:

- **`SafeToplevelMixin`**: Mixin สำหรับทุก `CTkToplevel` ที่คอยดัก `winfo_exists()` ใน `_revert_withdraw_after_windows_set_titlebar_color()` และ `focus_set()` เพื่อแก้บั๊กยอดฮิตของ CustomTkinter บน Windows ที่มักโยน `TclError: bad window path name` หากหน้าต่างถูกปิดเร็วเกินไปก่อน timer ภายในทำงาน
- **`ModernDialog(SafeToplevelMixin, ctk.CTkToplevel)`**:
  - แถบสีสถานะด้านบนหนา 4px + vector badge 48×48 จาก `ui/assets/dialog_icons/{kind}.png` (แคชใน `_icon_cache`)
  - **Auto-Scrollable Detection**: คำนวณจำนวนบรรทัดโดยประมาณ (`est_lines > 5` หรือ `len > 280` ตัวอักษร) หากข้อความยาว (เช่น error traceback) จะสลับจาก `CTkLabel` เป็น `CTkTextbox` แบบ read-only เพื่อให้ผู้ใช้ลากคลุม Copy ข้อความได้
  - รองรับคีย์บอร์ด `<Return>` (กดปุ่ม primary), `<Escape>` (ปิด), `grab_set()`, และจัดกึ่งกลางเหนือหน้าต่างแม่ (`_get_active_parent()`)
- **`ModernToast(SafeToplevelMixin, ctk.CTkToplevel)`**:
  - การ์ดแจ้งเตือนแบบ Non-blocking (`overrideredirect(True)`, `-topmost`) ลอยอยู่มุมขวาล่างของหน้าต่างแม่ มีแถบสีด้านซ้าย 6px, ปุ่ม `✕`, และตั้งเวลาปิดตัวเองผ่าน `self.after(duration_ms, self._safe_destroy)` (ค่าเริ่มต้น 2,800 ms)
- **`highlight_missing_field(widget, message, show_toast_msg)`**:
  - ย้ายโฟกัสไปช่องที่ลืมกรอก พร้อมทำแอนิเมชันกระพริบกรอบแดง 3 จังหวะ (5 เฟรม × 160 ms) และติด event listener (`<KeyRelease>`, `<FocusIn>`, `<Button-1>`) เพื่อคืนค่าสีกรอบและพื้นหลังเดิมอัตโนมัติทันทีที่ผู้ใช้เริ่มแก้ไข
- **Global Monkey-Patch (`patch_tkinter_messagebox()`)**:
  - ถูกเรียกตั้งแต่เริ่มโปรแกรมใน `main.py` (บรรทัด 25) เพื่อแทนที่ฟังก์ชันทั้งหมดใน `tkinter.messagebox` (`showinfo`, `showwarning`, `showerror`, `askyesno`, `askokcancel`, `askquestion`, `askretrycancel`, และเพิ่ม `highlight_missing_field`)
  - **Smart Context Styling**:
    - `showinfo()` ตรวจคำสำคัญในหัวข้อ/ข้อความ เช่น `"สำเร็จ"`, `"เรียบร้อย"`, `"บันทึกข้อมูล"`, `"สร้างไฟล์"` หากพบจะเปลี่ยนไอคอนและปุ่มเป็นสีเขียว `kind="success"` อัตโนมัติ
    - `askyesno()` ตรวจคำสำคัญเชิงทำลายข้อมูล เช่น `"ลบ"`, `"ล้าง"`, `"ยกเลิกข้อมูล"`, `"กู้คืน"` หากพบจะเปลี่ยนปุ่มยืนยันเป็นสีแดง (`danger=True`) อัตโนมัติ

---

### 7.3.3 ฟังก์ชันช่วยเหลือกลางและ Workflow Modals (`ui/view_helpers.py`)

โมดูลนี้รวม helper ที่หลาย View ใช้งานร่วมกัน:

1. **`export_document_auto(save_path, payload, college_name, metadata, is_batch=False)`**:
   - เลือก Exporter อัตโนมัติตามนามสกุลไฟล์ (`.docx` → `DocxReceiptExporter`, อื่นๆ → `PdfReceiptExporter`)
   - **Pre-Render File-Lock Check**: ก่อนเริ่มสร้างเอกสาร หากมีไฟล์เดิมอยู่แล้วจะทดลองเปิดด้วย `open(save_path, "r+b")` เพื่อดัก `PermissionError` กรณีผู้ใช้เปิดไฟล์ PDF/Word ค้างไว้ใน Adobe Acrobat หรือ Edge แล้วแจ้งเตือนชัดเจนแทนที่จะปล่อยให้พังกลางทาง
   - **Post-Render Integrity Check**: ตรวจสอบว่าไฟล์ถูกสร้างจริงและมีขนาด `> 0 bytes`
2. **Modal Helpers**:
   - `create_centered_modal(parent_widget, title, width, height)` — คืนค่า `(modal, close_modal)` ที่ตั้งค่า `transient`, `IconManager.set_window_icon`, จัดกึ่งกลางเหนือ parent, ผูก `<Escape>` และ `grab_set()` ให้ครบ
   - `_open_new_academic_term_dialog(...)` — Modal เปิดภาคเรียนใหม่ พร้อมปุ่มเลือกเทอมด่วนและอัปเดต `config["current_semester"]` + `fiscal_year`
   - `_open_promote_students_dialog(...)` — Modal เลื่อนชั้นปีอัตโนมัติที่เรียก `db.preview_promote_students()` แสดง Dry-Run Preview การ์ดสรุปจำนวนผู้เลื่อนชั้น/จบการศึกษาก่อนยืนยันจริง
3. **Widget Factories & Gallery Sync Helpers**:
   - `make_dropdown()` / `make_entry()` — สร้าง `SearchableDropdown` และ `CTkEntry` ด้วยสไตล์มาตรฐาน `AppTheme`
   - `get_default_vc_fee_preset()` — คืนชุดค่าธรรมเนียมมาตรฐาน ปวช. 3 รายการ (`ENV` 330฿, `NET` 300฿, `TCH` 500฿)
   - `_get_term_options_with_active()`, `_suggest_next_academic_term()`, `_format_payment_status_th()`
   - `_invoke_open_in_gallery()`, `_safe_sync_single_receipt_image()`, `_safe_sync_batch_receipt_images()` — ซิงก์ภาพใบเสร็จลงคลังภาพแบบ fail-safe ไม่ทำให้ flow หลักพัง

> [!TIP]
> **ข้อควรรู้เมื่อจะแก้โค้ด (Components & Notifications)**
> - เนื่องจาก `patch_tkinter_messagebox()` ถูกเรียกตอนเริ่ม `main.py` การเรียก `messagebox.showinfo/askyesno` ทุกที่ในโปรเจกต์จะกลายเป็น `ModernDialog` ที่ **บล็อกด้วย `wait_window()`** เสมอ ดังนั้นใน Unit Test แบบ headless ต้อง patch `tkinter.messagebox` หรือ `ui.views.messagebox` เสมอ
> - ใน `SearchableDropdown` หากเพิ่มตัวเลือกที่มีรูปแบบ `"---หัวข้อ---"` ตัว Dropdown จะถือว่าเป็นตัวคั่นและไม่ยอมให้คลิกเลือก
> - หากแก้ไข `DataTable` ให้ระวังเรื่อง `DataTable._styled_roots` — ถ้าเปลี่ยนฟอนต์หรือ `rowheight` ของ `GodApp.Treeview` ระหว่าง runtime จะไม่ถูกอัปเดตซ้ำจนกว่าจะล้าง `WeakSet` หรือสร้าง root ใหม่

---

## 7.4 First-Time Setup Wizard & Login Window

ไฟล์ที่เกี่ยวข้อง:
- `ui/setup_wizard.py` (868 บรรทัด)
- `ui/login_window.py` (224 บรรทัด)

### 7.4.1 First-Time Setup Wizard (`ui/setup_wizard.py`)

เมื่อเปิดโปรแกรมครั้งแรก (`config.get("setup_completed", False) == False`) `main.py` จะเรียก `run_setup_wizard_if_needed(db, config, base_dir)` ซึ่งเปิดหน้าต่าง `SetupWizard` ขนาด `740×680` (ปรับลดอัตโนมัติหากจอเล็กกว่า) แบ่งเป็น **3 ขั้นตอน**:

| ขั้นตอน | เมธอดสร้าง UI | สิ่งที่ตั้งค่า & การตรวจสอบ (`_validate_step`) |
| :--- | :--- | :--- |
| **Step 1**: ข้อมูลสถานศึกษา & ใบเสร็จ | `_build_step1()` | ชื่อสถานศึกษา (`college_name`), เล่มที่ (`receipt_book_no`), คำนำหน้า (`receipt_prefix`), เลขที่เริ่มต้น (`receipt_no_start` — บังคับ `isdigit()`) |
| **Step 2**: โฟลเดอร์เก็บข้อมูล & ส่งออก | `_build_step2()` | เลือก `default_export_folder` (ค่าเริ่มต้นชี้ไป `~/Documents/CollegeFinanceGodApp_Exports` ผ่าน `_default_documents_export_dir()`) และแสดงตำแหน่งฐานข้อมูล SQLite (`App Data`) |
| **Step 3**: บัญชีผู้ดูแลระบบ & ยืนยัน | `_build_step3()` | เลือกระหว่าง `default` (`admin / admin123`) หรือ `custom` (ชื่อผู้ใช้ ≥ 3 ตัวอักษร ห้ามมีช่องว่าง, รหัสผ่าน ≥ 4 ตัวอักษร และตรงกับช่องยืนยัน) + การ์ดสรุปค่าทั้ง 4 รายการ (`_refresh_summary()`) |

**รายละเอียดทางเทคนิคที่น่าสนใจใน `SetupWizard`**:
- **Layout Protection**: ใน `_build_layout()` มีการ pack `footer` (`side="bottom"`) **ก่อน** `content_card` (`expand=True`) และวาง step frames ไว้ใน `CTkScrollableFrame` ทำให้ปุ่ม `← ย้อนกลับ` / `ถัดไป →` ไม่เคยถูกดันตกขอบหน้าต่างแม้บนหน้าจอโน้ตบุ๊ก 1366×768 ที่ตั้ง DPI 125%–150%
- **Inline Error Banner**: แทนที่จะเด้ง popup ทุกครั้งที่กรอกผิด จะแสดงแถบแจ้งเตือนสีแดง `_error_banner` แทรกเหนือ `_content_card` (`before=self._content_card`) และซ่อนอัตโนมัติเมื่อเปลี่ยนขั้นตอน
- **Custom Admin Persistence (`_apply_custom_admin`)**: แฮชรหัสผ่านด้วย `SecurityManager.hash_password()` (PBKDF2-HMAC-SHA256) แล้วอัปเดตบัญชีเดิมในตาราง `users` (หากมี username เป้าหมายหรือบัญชี `admin` เดิมอยู่แล้ว) หรือ `INSERT` ใหม่ จากนั้นบันทึก `config["setup_completed"] = True` ลงดิสก์

### 7.4.2 Login Window (`ui/login_window.py`)

คลาส `LoginWindow` แสดงหน้าต่างล็อกอินขนาดคงที่ `500×560` จัดกึ่งกลางหน้าจอ รองรับทั้งการรันเดี่ยว (`owns_root=True`) และการใช้ `root` ร่วมกับ `MainWindow` (`owns_root=False`):
- **Authentication Flow**:
  1. ตรวจสอบช่องว่างด้วย `highlight_missing_field(entry, ..., show_toast_msg=True)`
  2. เรียก `self.db.authenticate(u, p)` หากผ่านจะสร้าง `UserSession(user_id, username, full_name, role, department)`
  3. ปิดหน้าต่างผ่าน `_close_login_window()`: หากเป็น shared root จะทำลายแค่ `container` แล้วเรียก `app.quit()` เพื่อคืน `self.session` ให้ `main.py` เปิด `MainWindow` ต่อ แต่หากเป็น `owns_root` จะวนยกเลิก pending `after` jobs ทั้งหมด (`app.tk.call("after", "info")`) ก่อน `app.destroy()` เพื่อป้องกัน error ค้างใน Tcl event loop
- **Quick Role-Switcher**: ด้านล่างของการ์ดมีปุ่ม 3 ปุ่ม (`หัวหน้าการเงิน` `admin/admin123`, `เจ้าหน้าที่รับชำระ` `finance/fin123`, `ตรวจสอบภายใน` `auditor/audit123`) และช่องกรอกจะ pre-fill `admin`/`admin123` ไว้ให้เพื่อความสะดวกในการสาธิตและทดสอบระบบ

> [!WARNING]
> **ข้อควรรู้เมื่อจะแก้โค้ด (Security & Production Deployment)**
> - ปัจจุบัน `LoginWindow` มีการ **pre-fill รหัสผ่าน `admin` / `admin123`** (บรรทัด 106, 127) และมีแถบ **Quick Role-Switcher** (บรรทัด 205–221) สำหรับโหมดทดสอบ/นำเสนอ หากนำไปใช้งานจริงในสถานศึกษาที่มีข้อมูลการเงินจริง ควรลบการ pre-fill และซ่อนปุ่มสลับบัญชีทดสอบออก (หรือควบคุมด้วย environment flag เช่น `SPVC_DEMO_MODE`)

---

## 7.13 Interactive Tutorial & Win32 Transition Overlay

ไฟล์ที่เกี่ยวข้อง:
- `ui/tutorial_overlay.py` (2,232 บรรทัด — ไฟล์ที่ซับซ้อนที่สุดด้าน Win32 Rendering ในโปรเจกต์)

โมดูลนี้ไม่ได้ทำหน้าที่แค่เป็น "คู่มือสอนใช้งาน" เท่านั้น แต่ยังเป็นแหล่งรวม **Win32 Flicker-Free Rendering Engine** ที่ `MainWindow.switch_tab()` ยืมไปใช้ทุกครั้งที่เปลี่ยนแท็บอีกด้วย!

### 7.13.1 โครงสร้างระบบ Interactive Tutorial

1. **`TutorialWelcomeDialog(SafeToplevelMixin, ctk.CTkToplevel)`**:
   - เด้งถามอัตโนมัติหลังเปิด `MainWindow` 450 ms หาก `config.get("tutorial_completed", False)` ยังเป็น `False`
   - มี checkbox `"ไม่ต้องถามอีกตอนเปิดโปรแกรม"` (`dont_ask_var`) และปุ่มเริ่มสอนใช้งาน/ข้าม
2. **`TutorialStep` & `TUTORIAL_STEPS`**:
   - Frozen dataclass กำหนดขั้นตอนทั้งหมด **10 ขั้นตอน** ครอบคลุมทุกหน้า (`dashboard` 2 ขั้น, `pos` 2 ขั้น, `batch_pos`, `gallery`, `receipts`, `students`, `registration`, `settings`) โดยระบุ `target_attr` (ชื่อ attribute ของ widget เป้าหมายบน View เช่น `"filter_bar"`, `"recent_table"`, `"pos_form"`)
3. **`InteractiveTutorialManager`**:
   - กรองขั้นตอนด้วย `filter_steps()` ตาม `visible_pages`, `user_role`, และ `show_course_registration` (ดังนั้น `AUDITOR` จะไม่เห็นขั้นตอนของหน้า POS หรือ Settings)
   - **Re-Entrancy & Rapid-Click Guard**: ใช้ตัวแปร `_in_transition`, `_step_generation`, และ `_queued_step_index` ใน `go_to_step()` หากผู้ใช้คลิก "ถัดไป" รัวๆ ระหว่างที่หน้าจอกำลังสลับแท็บ ระบบจะไม่ซ้อน call กัน แต่จะเก็บ index ล่าสุดไว้ใน `_queued_step_index` แล้ววน `while` ทำงานต่อเมื่อรอบปัจจุบันเสร็จ
   - บันทึก `config["tutorial_completed"] = True` เมื่อจบ (`complete()`) หรือกดข้าม (`skip()`)

### 7.13.2 กลไก Spotlight, Scrim และ Smart Card Positioning (`TutorialOverlay`)

`TutorialOverlay` สืบทอดจาก `ctk.CTkFrame` (วางด้วย `.place()` บน `root` ในธีม Dark Fog `#070D1C`) และสร้างเลเยอร์มืดคลุมหน้าจอด้วย 2 โหมด:

1. **โหมดหลัก (Win32 Transparent Color Key Scrim — `_build_scrim()` / `_render_scrim()`)**:
   - สร้าง `tk.Toplevel` (`self._scrim`) แบบไร้กรอบ (`overrideredirect(True)`), `transient(root)`, ตั้งค่า `-alpha = 0.84` และ `-transparentcolor = "#FF00FE"` (`TRANSPARENT_KEY`)
   - บน `self._scrim_canvas` วาดสี่เหลี่ยมสีเข้ม `#050914` เต็มหน้าต่าง แล้ว **"เจาะรูโปร่งใส"** ด้วยสี `#FF00FE` สองตำแหน่ง:
     1. **Spotlight Cutout**: วาด polygon มุมโค้ง (`_rounded_rect_points`, รัศมี 18px, padding 10px) รอบ `target_widget` พร้อมเส้นขอบสีฟ้าสว่าง `#38BDF8` หนา 4px
     2. **Card Cutout**: เจาะรูสี่เหลี่ยมตรงตำแหน่ง `card_rect` เพื่อให้ตัวการ์ด `TutorialOverlay` ที่อยู่บน `root` โผล่ทะลุหมอกสีมืดออกมาคมชัด 100% และรับคลิกปุ่มได้ปกติ
   - ผูก `<Button-1>` บน scrim และทุกพื้นที่ว่างของการ์ดเพื่อรองรับ **"คลิกที่ใดก็ได้เพื่อไปต่อ"** (`_handle_backdrop_click`)
2. **โหมด Fallback (`_build_dim_panels()` / `_render_fallback_panels()`)**:
   - หากแพลตฟอร์มไม่รองรับ `-transparentcolor` จะสลับไปใช้ `CTkFrame` สีเข้ม 4 แผ่น (บน/ล่าง/ซ้าย/ขวา) ประกบเว้นช่องว่างรอบ target widget + เส้นขอบ `_highlight_bars` 4 เส้นแทน
3. **Auto-Scroll & Smart Card Positioning**:
   - `_ensure_target_scrolled_into_view()`: ไล่หา ancestor `CTkScrollableFrame` (ตรวจ `hasattr(parent, "_parent_canvas")`) แล้วคำนวณตำแหน่งเทียบกับ `canvas.yview()` หาก target ตกขอบจะสั่ง `yview_moveto(frac)` และ `flush_ui_rendering()` ก่อนเจาะ Spotlight
   - `_compute_card_position()`: ลองวางการ์ดที่มุมขวาล่าง (`home`) ก่อน หากทับซ้อนกับ Spotlight (`_rect_intersection_area > 0` และ target ไม่ใช่พื้นที่ขนาดใหญ่ > 55%×45%) จะลองสลับไปขวาบน → ซ้ายล่าง → ซ้ายบน หรือเลือกตำแหน่งที่ทับซ้อนน้อยที่สุด
   - `_repaint_card_hierarchy()`: ดัน `self._canvas` ของ CTkFrame ลงล่างสุดด้วย `tk.Misc.lower()` แล้วสั่ง `_win32_redraw_hwnd()` เพื่อแก้บั๊ก Win32 ที่พื้นหลังการ์ดบางครั้งวาดทับ label ลูก

### 7.13.3 Win32 Flicker-Free Transition Engine

นี่คือกลุ่มฟังก์ชันระดับล่างใน `ui/tutorial_overlay.py` ที่แก้ปัญหาเรื้อรังของ Tkinter บน Windows (การเห็น widget ค่อยๆ วาดทีละชิ้น หรือหน้าจอกระพริบขาวตอนสลับหน้า):

| คลาส / ฟังก์ชัน | Win32 / Tcl API ที่ใช้ | หน้าที่การทำงาน |
| :--- | :--- | :--- |
| `_capture_widget_client_image(widget)` | `GetClientRect`, `GetDC`, `CreateCompatibleDC`, `CreateCompatibleBitmap`, `PrintWindow(PW_RENDERFULLCONTENT=2)` (fallback `BitBlt`), `GetDIBits` (32-bit top-down BGRX) | แคปภาพ client area ปัจจุบันของหน้าต่างเป็น `PIL.Image` ในเวลาเพียง ~2–5 ms พร้อมคืน GDI handles ทุกตัวใน `finally` |
| `WindowTransitionCurtain` | `tk.Toplevel` + `SetWindowLongW(GWL_EXSTYLE, WS_EX_NOACTIVATE)`, `GdiFlush`, `DwmFlush` | **"ม่านภาพถ่าย" (Double-Buffered DWM Curtain)**: แคปภาพหน้าเดิมมาแปะบน Toplevel ไร้กรอบที่ไม่แย่งโฟกัส (`WS_EX_NOACTIVATE`) บัง `root` ไว้ระหว่างสลับหน้า รองรับ nested calls ด้วย `_depth` counter |
| `freeze_window_redraw(widget)` | `SendMessageW(hwnd, WM_SETREDRAW, 0/1, 0)`, `RedrawWindow(_RDW_REVEAL_PAINT)`, `GdiFlush`, `DwmFlush` | Context Manager ที่หยุดการวาดหน้าต่างชั่วคราวขณะสร้าง/สลับ widget แล้วสั่งวาดใหม่รวดเดียวเมื่อออก |
| `flush_ui_rendering(*widgets, repaint)` | `_tkinter.dooneevent(DONT_WAIT \| WINDOW_EVENTS \| IDLE_EVENTS)`, `RedrawWindow(_RDW_FULL_PAINT)`, `GdiFlush`, `DwmFlush` | เคลียร์คิว `<Configure>/<Map>/<Expose>` และเรนเดอร์ให้เสร็จแบบ synchronous โดย **ไม่ไปกระตุ้น `after()` timer** อื่นๆ พร้อมเรียก `_sync_scrollable_and_deferred_views()` เพื่อบังคับให้ `ReceiptGalleryView` เรนเดอร์การ์ด/thumbnail ที่ค้างอยู่และซิงก์ความกว้างของ `CTkScrollableFrame` ให้จบก่อนเปิดม่าน |

```mermaid
flowchart TD
    Start["เริ่มเปลี่ยน Step / สลับแท็บ"] --> CheckPage{"เปลี่ยนหน้า (page_key)?"}
    CheckPage -- ใช่ --> BeginTrans["overlay.begin_transition() (ซ่อนการ์ด + แสดงม่านหมอกเต็มจอ)"]
    BeginTrans --> Nav["MainWindow.switch_tab(page_key)"]
    Nav --> Curtain["WindowTransitionCurtain.show: PrintWindow + Cover (WS_EX_NOACTIVATE) + GdiFlush/DwmFlush"]
    Curtain --> Freeze["freeze_window_redraw(_shell_frame): WM_SETREDRAW = 0"]
    Freeze --> Swap["สร้าง/ดึง View + on_hide/on_show + grid/tkraise"]
    Swap --> Unfreeze["WM_SETREDRAW = 1 + RedrawWindow"]
    Unfreeze --> Flush1["flush_ui_rendering: sync scrollable + dooneevent + GdiFlush/DwmFlush"]
    Flush1 --> HideCurtain["WindowTransitionCurtain.hide (เปิดม่านเผยหน้าใหม่ใน 1 VSync)"]
    HideCurtain --> Resolve
    CheckPage -- ไม่ใช่ --> Resolve["Resolve target_widget + _ensure_target_scrolled_into_view()"]
    Resolve --> PosCard["_compute_card_position() & place() การ์ด TutorialOverlay"]
    PosCard --> RenderScrim{"รองรับ -transparentcolor?"}
    RenderScrim -- ใช่ --> Scrim["วาด Scrim Canvas (#050914) เจาะรู Spotlight + Card Cutout (#FF00FE)"]
    RenderScrim -- ไม่ใช่ --> Fallback["วาง 4 _dim_panels + 4 _highlight_bars"]
    Scrim --> Repaint["_repaint_card_hierarchy() + flush_ui_rendering()"]
    Fallback --> Repaint
```

> [!CAUTION]
> **ข้อควรรู้เมื่อจะแก้โค้ด (Win32 & CustomTkinter Quirks)**
> - **ห้ามเปลี่ยน `dooneevent` เป็น `root.update()`**: `root.update()` จะประมวลผล `TIMER_EVENTS` (`after()`) ทั้งหมดซึ่งอาจทำให้เกิด re-entrant callback หรือ crash ระหว่างกำลังสลับหน้าได้ การใช้ `_tkinter.DONT_WAIT | _tkinter.WINDOW_EVENTS | _tkinter.IDLE_EVENTS` ใน `_pump_tcl_window_and_idle_events()` เป็นความตั้งใจเพื่อเคลียร์เฉพาะงานวาดและ geometry เท่านั้น
> - **ระวัง GDI Handle Leak**: ทุกครั้งที่แตะ `_capture_widget_client_image()` ต้องแน่ใจว่า `SelectObject(old_bmp)`, `DeleteObject(hbmp)`, `DeleteDC(hdc_mem)`, และ `ReleaseDC(hwnd, hdc_win)` ทำงานในบล็อก `finally` เสมอ มิฉะนั้น Windows จะปิดโปรเซสเมื่อ GDI objects ทะลุขีดจำกัด 10,000 ตัว
> - **อย่าใช้สี `#FF00FE` ใน UI ปกติ**: สีนี้ถูกจองเป็น `TutorialOverlay.TRANSPARENT_KEY` หากมี widget ใดใช้สีนี้ มันจะทะลุเห็นหน้าต่างด้านหลังเมื่อเปิด Tutorial
> - **Non-Windows / Headless Test Safety**: ฟังก์ชัน Win32 ทุกตัวใน `tutorial_overlay.py` มี guard `if sys.platform != "win32"` และเช็ก `winfo_viewable()` อยู่แล้ว หากเพิ่ม Win32 call ใหม่ต้องใส่ guard แบบเดียวกันเสมอเพื่อให้ pytest รันผ่านบน CI หรือโหมด withdrawn window

---

[สารบัญหลัก](./README.md) | [บทก่อนหน้า (06): Exporters และ Webhook](./06_exporters_and_webhook.md) | [บทถัดไป (07b): หน้าจอฟีเจอร์หลัก (Feature Views)](./07b_ui_feature_views.md)
