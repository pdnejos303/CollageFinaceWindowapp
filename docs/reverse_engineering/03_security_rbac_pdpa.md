[สารบัญหลัก](./README.md) | [บทก่อนหน้า (02): การตั้งค่า ระบบวันที่ และ Backup/Restore](./02_config_and_backup.md) | [บทถัดไป (04): ฐานข้อมูลและโดเมนหลัก](./04_database_and_domain.md)

---

# บทที่ 3: ความปลอดภัย, ระบบสิทธิ์ RBAC, การปกปิดข้อมูล PDPA และ Session Management

> **เป้าหมายของบทนี้:** แกะโครงสร้างระบบรักษาความปลอดภัยทั้งหมดของโปรแกรม ตั้งแต่การแฮชรหัสผ่านด้วย `PBKDF2-HMAC-SHA256` ใน `core/security.py`, ตารางสิทธิ์ RBAC ทั้ง 15 สิทธิ์และการบังคับใช้ 2 ชั้น (UI + Database), กลไกปกปิดข้อมูลส่วนบุคคลตาม พ.ร.บ. คุ้มครองข้อมูลส่วนบุคคล (PDPA) ไปจนถึงการจัดการ `UserSession` และข้อเท็จจริงในโค้ดเกี่ยวกับ `auto_lock_minutes`

---

## 3.1 การเข้ารหัสและตรวจสอบรหัสผ่าน (`core/security.py`)

ระบบไม่เก็บรหัสผ่านแบบ Plaintext ลงในตาราง `users` แต่ใช้คลาส `SecurityManager` (`core/security.py:39-71`) ซึ่งใช้มาตรฐาน **PBKDF2-HMAC-SHA256** จากไลบรารีมาตรฐาน `hashlib` และ `hmac` ของ Python

### พารามิเตอร์และรูปแบบการจัดเก็บ

| รายการ | ค่าที่ใช้จริงในโค้ด | เหตุผลเชิงความปลอดภัย |
| :--- | :--- | :--- |
| **Algorithm** | `PBKDF2-HMAC-SHA256` (`hashlib.pbkdf2_hmac("sha256", ...)`) | เป็น Key Derivation Function (KDF) ที่ชะลอความเร็วในการสุ่มเดารหัสผ่าน (Brute-Force / GPU Cracking) |
| **Iterations** | `SecurityManager.ITERATIONS = 120_000` | สูงพอที่จะป้องกัน Offline Brute-Force แต่ยังล็อกอินได้เร็วในระดับมิลลิวินาทีบนเครื่อง PC ทั่วไป |
| **Random Salt** | `os.urandom(16)` (16 ไบต์ = 128 บิต -> 32 ตัวอักษร Hex) | สุ่มใหม่ทุกครั้งที่สร้างรหัสผ่าน ทำให้รหัสผ่านที่เหมือนกันได้ Hash ต่างกัน ป้องกัน Rainbow Table Attack |
| **Storage Format** | `"{salt_hex}${dk.hex()}"` | เก็บ Salt และ Derived Key (64 ตัวอักษร Hex) ไว้ในคอลัมน์ `password_hash` เดียวกัน คั่นด้วย `$` |
| **Comparison** | `hmac.compare_digest(candidate, stored_hash)` | เปรียบเทียบแบบ **Constant-Time** ป้องกัน Timing Side-Channel Attack |

### ขั้นตอนการยืนยันตัวตน (Authentication Flow)

```mermaid
sequenceDiagram
    participant U as ผู้ใช้งาน (LoginWindow)
    participant DB as DatabaseManager.authenticate()
    participant SEC as SecurityManager
    participant SQL as SQLite (ตาราง users)

    U->>DB: authenticate(username, password)
    DB->>DB: strip username; ถ้าว่างหรือไม่มี password -> return None
    DB->>SQL: SELECT * FROM users WHERE username = ? AND active = 1
    SQL-->>DB: user row (มี password_hash = "salt$hash")
    DB->>SEC: verify_password(plain_password, stored_hash)
    SEC->>SEC: แยก salt_hex จาก stored_hash.split("$", 1)
    SEC->>SEC: candidate = hash_password(plain_password, salt_hex=salt_hex)
    SEC->>SEC: hmac.compare_digest(candidate, stored_hash)
    SEC-->>DB: True / False
    DB-->>U: dict(row) หรือ None
    U->>U: สร้าง UserSession(...) แล้วปิดหน้า Login เข้าสู่ MainWindow
```

### บัญชีผู้ใช้งานเริ่มต้นที่ระบบ Seed ให้ (`core/database.py:722-741`)

เมื่อฐานข้อมูลเพิ่งสร้างใหม่ (`seed_defaults_if_empty`) ระบบจะสร้างบัญชีทดสอบเริ่มต้น 3 บทบาท (และหากเป็นฐานข้อมูลเก่าที่ยังไม่มี `auditor` จะเพิ่ม `auditor` ให้โดยอัตโนมัติ):

| Username | รหัสผ่านเริ่มต้น | Role | ชื่อเต็มเริ่มต้น | แผนก |
| :--- | :--- | :--- | :--- | :--- |
| `admin` | `admin123` | `ADMIN` | นางสาวสุพรรณี ศรีอาชีวะ | งานการเงิน วิทยาลัยอาชีวศึกษาสุพรรณบุรี |
| `finance` | `fin123` | `FINANCE` | คุณกนกวรรณ รับชำระค่าเทอม | งานการเงิน วิทยาลัยอาชีวศึกษาสุพรรณบุรี |
| `auditor` | `audit123` | `AUDITOR` | นายตรวจสอบ ภายใน | งานตรวจสอบภายใน วิทยาลัยอาชีวศึกษาสุพรรณบุรี |

> **ข้อควรรู้เมื่อจะแก้โค้ด (Reverse Engineering Notes):**
> 1. **หน้า `ui/login_window.py:106, 127, 205-221`** มีการ Pre-fill ชื่อ `admin` / `admin123` และมีปุ่ม **"สลับบัญชีเจ้าหน้าที่ (ทดสอบระบบ)"** 3 ปุ่มอยู่ด้านล่าง หากนำไปใช้งานจริงในสถานศึกษา (Production) แนะนำให้เปลี่ยนรหัสผ่านเริ่มต้นผ่าน Setup Wizard หรือหน้าตั้งค่า และเอาการ Pre-fill รหัสผ่านออกจาก `login_window.py`
> 2. **การเช็ก Input ว่างใน `verify_password()` (`core/security.py:66-67`):** ปฏิเสธทันทีหาก `plain_password` ว่าง/None, `stored_hash` ว่าง/None, หรือไม่มีเครื่องหมาย `"$"` ป้องกันแครชจากข้อมูลทุจริตใน DB

---

## 3.2 ระบบสิทธิ์แบบ RBAC (Role-Based Access Control)

ระบบแบ่งผู้ใช้งานออกเป็น **3 บทบาท (Roles)** คือ `ADMIN` (หัวหน้าการเงิน/ผู้ดูแลระบบ), `FINANCE` (เจ้าหน้าที่รับชำระ), และ `AUDITOR` (ผู้ตรวจสอบภายในแบบอ่านอย่างเดียว) โดยกำหนดสิทธิ์ทั้งหมด **15 สิทธิ์** ไว้ใน `ROLE_PERMISSIONS` (`core/security.py:9-36`) และตรวจสอบผ่าน `SecurityManager.has_permission(role, permission)`

### ตาราง Permission Matrix ทั้ง 15 สิทธิ์

| กลุ่มงาน | ชื่อสิทธิ์ (Permission Key) | `ADMIN` | `FINANCE` | `AUDITOR` | การบังคับใช้จริงในระบบ |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **ภาพรวม** | `dashboard.view` | ✅ | ✅ | ✅ | เข้าดูแท็บ `dashboard` (ภาพรวมการเงิน) |
| **นักศึกษา** | `students.view` | ✅ | ✅ | ✅ | เข้าดูแท็บ `students` (ฐานข้อมูลนักศึกษา) |
| **นักศึกษา** | `students.manage` | ✅ | ✅ | ❌ | เพิ่ม/แก้ไข/นำเข้านักศึกษา, เปิดภาคเรียนใหม่, เลื่อนชั้น, เข้าแท็บ `registration` (อศท.28) |
| **นักศึกษา** | `students.pay` | ✅ | ✅ | ❌ | เข้าแท็บ `pos` และ `batch_pos`, เปลี่ยนผู้รับเงินบน Sidebar, ออกใบเสร็จรับเงิน |
| **บัญชี/ประวัติ** | `ledger.view` | ✅ | ✅ | ✅ | เข้าดูแท็บ `receipts` (ประวัติใบเสร็จ) |
| **บัญชี/ประวัติ** | `ledger.create` | ✅ | ✅ | ❌ | สร้างรายการรับ-จ่ายในระบบบัญชี |
| **บัญชี/ประวัติ** | `ledger.void` | ✅ | ❌ | ❌ | ยกเลิกใบเสร็จ / Void Transaction (ป้องกันเจ้าหน้าที่รับเงินแอบยกเลิกบิลเอง) |
| **ใบเสร็จ** | `receipts.view` | ✅ | ✅ | ✅ | ดูข้อมูลใบเสร็จรับเงิน |
| **ใบเสร็จ** | `receipts.create` | ✅ | ✅ | ❌ | ออกใบเสร็จรับเงินใหม่ |
| **ใบเสร็จ** | `receipts.void` | ✅ | ❌ | ❌ | สิทธิ์ยกเลิกใบเสร็จระดับเอกสาร |
| **คลังภาพ** | `gallery.view` | ✅ | ✅ | ✅ | เข้าดูแท็บ `gallery` (คลังภาพใบเสร็จ) |
| **คลังภาพ** | `gallery.manage` | ✅ | ✅ | ❌ | เรนเดอร์ใหม่, ซิงก์ไฟล์, จัดการภาพในคลังใบเสร็จ |
| **ตรวจสอบ** | `audit.view` | ✅ | ✅ | ✅ | ดูประวัติ Audit Log และตรวจสอบ Hash Chain |
| **ระบบ** | `settings.manage` | ✅ | ❌ | ❌ | เข้าแท็บ `settings`, แก้ไขค่าสถานศึกษา, จัดการ Master Options/Fee Catalog, Backup/Restore |
| **PDPA** | `pdpa.reveal` | ✅ | ❌ | ❌ | เปิดดูเลขบัตรประชาชน 13 หลักเต็ม และเลขบัญชีธนาคารเต็ม |

### การบังคับใช้สิทธิ์แบบ 2 ชั้น (Defense-in-Depth Enforcement)

จุดแข็งของสถาปัตยกรรมนี้คือ **ไม่ได้ซ่อนแค่ปุ่มบน UI** แต่ตรวจสิทธิ์ซ้ำทั้ง 2 ชั้น:

1. **ชั้น UI (`ui/main_window.py` และ View ต่าง ๆ):**
   - `MainWindow.TAB_PERMISSIONS` (`ui/main_window.py:100-109`) ผูกแต่ละแท็บของ Sidebar เข้ากับสิทธิ์ที่ต้องใช้:
     ```python
     self.TAB_PERMISSIONS = {
         "dashboard": "dashboard.view",
         "pos": "students.pay",
         "batch_pos": "students.pay",
         "registration": "students.manage",
         "students": "students.view",
         "receipts": "ledger.view",
         "gallery": "gallery.view",
         "settings": "settings.manage",
     }
     ```
   - `refresh_nav_visibility()` จะซ่อนปุ่ม Sidebar ที่ไม่มีสิทธิ์ (`btn.pack_forget()`) และใน `switch_tab()` จะตรวจ `_has_tab_permission(tab_key)` ซ้ำอีกครั้ง (ป้องกันการเรียกข้ามแท็บทางโปรแกรม)
   - สำหรับบทบาท `AUDITOR` ช่องเลือกผู้รับเงิน (`self.opt_cashier`) บน Sidebar จะถูกตั้งเป็น `state="disabled"` (`ui/main_window.py:236-240`)
2. **ชั้น Database (`core/database.py`):**
   - เมธอดที่เปลี่ยนแปลงข้อมูลสำคัญใน `DatabaseManager` รับพารามิเตอร์ `role` แล้วเรียก `SecurityManager.has_permission(role, ...)` ซ้ำก่อนเขียน SQL เช่น การจัดการ `master_options` / `fee_catalog` (`settings.manage`), การจัดการนักศึกษา/ภาคเรียน (`students.manage`), การออกใบเสร็จ (`students.pay`), และการยกเลิกใบเสร็จ (`ledger.void`) หากไม่มีสิทธิ์จะโยน `PermissionError` ทันที

---

## 3.3 การปกปิดข้อมูลส่วนบุคคลตาม PDPA (`core/security.py:78-140`)

เพื่อสอดคล้องกับ **พ.ร.บ. คุ้มครองข้อมูลส่วนบุคคล (PDPA)** ระบบจะ **ปกปิด (Mask) ข้อมูลอ่อนไหวเป็นค่าเริ่มต้นสำหรับทุก Role** (แม้แต่ `ADMIN` เองก็เห็นแบบถูกปิดบังก่อน จนกว่าจะกดเปิดดูเองแบบ Explicit Opt-in)

### 1. การปกปิดเลขบัตรประชาชน 13 หลัก

- **`SecurityManager.mask_citizen_id(citizen_id)`**:
  - ดึงเฉพาะตัวเลขด้วย `re.sub(r"\D", "", str(citizen_id))`
  - **ครบ 13 หลัก:** แสดงเป็น `"{d[0]}-{d[1:5]}-XXXXX-{d[10:12]}-{d[12]}"` เช่น `1100500123456` -> **`1-1005-XXXXX-45-6`** (ปิดบัง 5 หลักกลาง)
  - **6–12 หลัก (ข้อมูลไม่ครบมาตรฐาน):** แสดง 3 หลักแรก + `X` ตรงกลาง + 2 หลักท้าย
  - **น้อยกว่า 6 หลัก:** คืนค่า `"XXX-XXXX-XXXX"`
- **`SecurityManager.format_citizen_id_pdpa(citizen_id, role="", reveal=False)`**:
  - คืนค่าเลขเต็มรูปแบบ `1-1005-00123-45-6` **เฉพาะเมื่อ `reveal=True` AND `has_permission(role, "pdpa.reveal")` เป็นจริงเท่านั้น** มิฉะนั้นจะเรียก `mask_citizen_id()`

### 2. การปกปิดเลขที่บัญชีธนาคาร

- **`SecurityManager.mask_bank_account(acc_no)`**:
  - **ตั้งแต่ 10 หลักขึ้นไป:** แสดงเป็น `"XXX-X-XX{d[-4:-1]}-{d[-1]}"` เช่น `7201234567` -> **`XXX-X-XX456-7`** (เปิดให้ตรวจเช็กได้เฉพาะ 4 หลักท้าย)
  - **4–9 หลัก:** แทนด้วย `X` ข้างหน้าและเปิด 4 หลักท้าย
  - **น้อยกว่า 4 หลัก:** คืนค่า `"XXX-X-XXXXX-X"`
- **`SecurityManager.format_bank_account_pdpa(acc_no, role="", reveal=False)`**:
  - จุดเด่นคือ **รักษาชื่อธนาคารที่นำหน้าไว้ได้** ด้วย Regex `r"(\d[\d\-\s]{3,}\d|\d{4,})"` เพื่อจับเฉพาะชุดตัวเลขบัญชีแล้ว Mask เฉพาะตัวเลข เช่น:
    - Input: `"ธนาคารกรุงไทย 720-1-23456-7"`
    - Masked (`reveal=False` หรือ Role เป็น `FINANCE`/`AUDITOR`): **`"ธนาคารกรุงไทย XXX-X-XX456-7"`**
    - Revealed (`reveal=True` และ Role เป็น `ADMIN`): **`"ธนาคารกรุงไทย 720-1-23456-7"`**

### จุดที่เรียกใช้งานจริงในหน้าจอ UI

| หน้าจอ (View) | ข้อมูลที่ถูก Mask | กลไกการเปิดดู (`pdpa.reveal`) |
| :--- | :--- | :--- |
| `ui/students_view.py:99, 587-605` | เลขบัตรประชาชนในตารางและฟอร์มแก้ไขนักศึกษา | มี Toggle `reveal_citizen_id_var` แสดงเฉพาะ `ADMIN` (เรียก `_on_toggle_reveal_pdpa()`) |
| `ui/receipt_register_view.py:1316-1370` | เลขบัตรประชาชน & เลขบัญชีอ้างอิงในหน้ารายละเอียดใบเสร็จ | แสดง Checkbox เปิดดูข้อมูล PDPA เฉพาะเมื่อ `can_reveal_pdpa` เป็นจริง |
| `ui/pos_view.py:2351-2354, 3434-3437` | เลขบัญชีธนาคาร/อ้างอิงในหน้าออกใบเสร็จ POS | ส่ง `reveal=SecurityManager.has_permission(_pos_role, "pdpa.reveal")` |

---

## 3.4 Session Management (`UserSession`) และระบบ Auto-Lock (`auto_lock_minutes`)

### 1. โครงสร้าง `UserSession` (`core/models.py:4-10`)

```python
@dataclass
class UserSession:
    user_id: int
    username: str
    full_name: str
    role: str        # "ADMIN", "FINANCE", "AUDITOR"
    department: str
```

- ถูกสร้างขึ้นใน `LoginWindow.show()` (`ui/login_window.py:162-168`) ทันทีที่ `db.authenticate(u, p)` สำเร็จ
- ถูกส่งต่อไปยัง `MainWindow` และ View ย่อยทุกตัวผ่าน Constructor (`self.session`) เพื่อใช้:
  1. ตรวจสอบสิทธิ์ RBAC (`self.session.role`)
  2. บันทึกผู้ดำเนินการลงใน `audit_logs` และชื่อผู้รับเงิน (`cashier_name`) บนใบเสร็จ (`self.session.full_name`)
  3. อัปเดตชื่อผู้รับเงินแบบ Real-time เมื่อเปลี่ยน Dropdown ผู้รับเงินบน Sidebar (`MainWindow.on_change_cashier()` จะอัปเดต `self.session.full_name` พร้อมชื่อและอักษรย่อ Avatar บน Top Header)
- เมื่อกดปุ่ม **"ออกจากระบบ"** (`MainWindow.logout()`, `ui/main_window.py:1071-1078`): จะเรียก `on_logout()` callback เพื่อตั้ง `should_relogin = True` ใน `main.py` แล้วปิด `MainWindow` เพื่อวนกลับไปหน้า `LoginWindow` ให้ผู้ใช้คนใหม่เข้าสู่ระบบโดยได้ `UserSession` ใหม่เอี่ยม

### 2. ข้อเท็จจริงจากการแกะโค้ด: สถานะของ `auto_lock_minutes`

> **ข้อควรรู้เมื่อจะแก้โค้ด (Reverse Engineering Notes — Important Codebase Finding):**
> จากการตรวจสอบโค้ดจริงทั้งโปรเจกต์ พบว่าคีย์ **`"auto_lock_minutes": 15`** ถูกประกาศไว้ใน `DEFAULT_CONFIG` (`core/config.py:52`) และถูกอ่าน/บันทึกเก็บไว้ใน `config.json` อย่างถูกต้อง **แต่ในเวอร์ชันปัจจุบัน ยังไม่ได้ถูกเชื่อมต่อ (Not Yet Wired) เข้ากับ Idle Timer ใน `ui/main_window.py`**
>
> กล่าวคือ ขณะนี้โปรแกรมจะ **ยังไม่ล็อกหรือออกจากระบบอัตโนมัติ** เมื่อปล่อยทิ้งไว้เกิน 15 นาที คีย์นี้ถูกจองไว้ใน Schema ของ `config.json` เพื่อรองรับการขยายฟีเจอร์ในอนาคต

#### แนวทาง Implement ระบบ Auto-Lock เพิ่มเติมใน `ui/main_window.py` (สำหรับผู้ที่จะพัฒนาต่อ)

หากต้องการเปิดใช้งานฟีเจอร์ Auto-Lock จริงตามค่า `self.config.get("auto_lock_minutes", 15)` สามารถเพิ่มใน `MainWindow.show()` และ `on_close()` ได้ดังนี้:

```python
# แนวทางตัวอย่างสำหรับเพิ่มใน ui/main_window.py
def _setup_auto_lock(self):
    self._idle_after_id = None
    mins = int(self.config.get("auto_lock_minutes", 15) or 0)
    if mins <= 0:
        return  # 0 = ปิด Auto-Lock
    self._idle_timeout_ms = mins * 60 * 1000
    for ev in ("<Any-KeyPress>", "<Button>", "<Motion>"):
        self.root.bind_all(ev, self._reset_idle_timer, add="+")
    self._reset_idle_timer()

def _reset_idle_timer(self, _event=None):
    if getattr(self, "_closed", False):
        return
    if getattr(self, "_idle_after_id", None) is not None:
        try:
            self.root.after_cancel(self._idle_after_id)
        except Exception:
            pass
    self._idle_after_id = self.root.after(self._idle_timeout_ms, self._on_idle_timeout)

def _on_idle_timeout(self):
    if not getattr(self, "_closed", False):
        self.logout()  # วนกลับหน้า LoginWindow อัตโนมัติผ่าน on_logout loop
```

*(อย่าลืมยกเลิก `self._idle_after_id` และ unbind event ใน `MainWindow.on_close()` เพื่อป้องกันไม่ให้ Timer ทำงานซ้ำหลัง Relogin!)*

---

[สารบัญหลัก](./README.md) | [บทก่อนหน้า (02): การตั้งค่า ระบบวันที่ และ Backup/Restore](./02_config_and_backup.md) | [บทถัดไป (04): ฐานข้อมูลและโดเมนหลัก](./04_database_and_domain.md)
