# บทที่ 4: โครงสร้างฐานข้อมูลและ Domain Logic (`core/database.py` & `core/models.py`)

[สารบัญหลัก](./README.md) | [บทก่อนหน้า (03): ความปลอดภัย RBAC & PDPA](./03_security_rbac_pdpa.md) | [บทถัดไป (05): แกลเลอรีใบเสร็จและระบบเอกสาร](./05_receipt_gallery.md)

---

บทนี้จะพาเจาะลึกหัวใจฝั่งข้อมูลและ Business Logic ทั้งหมดของระบบ **SPVC Smart Tuition & Receipt System (CollegeFinanceGodApp)** ซึ่งรวมศูนย์อยู่ในไฟล์ [`core/database.py`](../../core/database.py) (~4,130 บรรทัด) และโครงสร้าง Data Transfer Object (DTO) ใน [`core/models.py`](../../core/models.py) (46 บรรทัด) โดยออกแบบในลักษณะ **Single-Class Repository + Domain Service (`DatabaseManager`)** ที่จัดการตั้งแต่ Schema, Migration, Caching, ภาคเรียน, เลื่อนชั้นปี, ออกใบเสร็จแบบ Atomic, ยกเลิกบิล, Hash-Chain Audit Trail ไปจนถึงสถิติ Dashboard และลงทะเบียนรายวิชา (อศท.28)

---

## 4.1 ER Diagram และโครงสร้างตารางทั้งหมด 11 ตาราง

### แผนภาพความสัมพันธ์ฐานข้อมูล (ER Diagram)

```mermaid
erDiagram
    master_options {
        INTEGER id PK
        TEXT category UK
        TEXT option_value UK
        INTEGER sort_order
    }

    academic_terms {
        INTEGER id PK
        TEXT term_code UK
        TEXT term_name
        TEXT academic_year
        INTEGER is_current
        TEXT created_at
    }

    users {
        INTEGER id PK
        TEXT username UK
        TEXT password_hash
        TEXT full_name
        TEXT position
        TEXT role
        TEXT department
        INTEGER active
    }

    students {
        INTEGER id PK
        TEXT student_code UK
        TEXT full_name
        TEXT citizen_id
        TEXT education_level
        TEXT class_group
        TEXT faculty
        TEXT major
        INTEGER year_level
        TEXT scholarship_type
        INTEGER registered_credits
        REAL total_fee
        REAL paid_amount
        TEXT status
        TEXT phone
        TEXT academic_status
        TEXT graduated_year
    }

    fee_catalog {
        INTEGER id PK
        TEXT fee_code UK
        TEXT curriculum_name
        TEXT fee_name
        TEXT calc_type
        REAL default_credits
        REAL default_price
        TEXT education_level
        INTEGER is_waivable_15yr
        INTEGER sort_order
        INTEGER is_active
    }

    student_enrollments {
        INTEGER id PK
        INTEGER student_id FK
        TEXT term_code
        INTEGER registered_credits
        REAL total_fee
        REAL discount_amount
        REAL net_fee
        REAL paid_amount
        REAL balance_amount
        TEXT payment_status
        TEXT note
    }

    receipts {
        INTEGER id PK
        TEXT receipt_no UK
        TEXT book_no
        TEXT receipt_date
        TEXT term_code
        INTEGER student_id
        TEXT student_code
        TEXT snapshot_student_name
        TEXT snapshot_education_level
        TEXT snapshot_class_group
        TEXT snapshot_department
        TEXT snapshot_major
        REAL subtotal_amount
        REAL discount_amount
        REAL net_total_amount
        TEXT amount_text_th
        TEXT payment_method
        TEXT payment_ref
        TEXT evidence_path
        TEXT cashier_username
        TEXT cashier_name
        TEXT cashier_position
        TEXT status
        TEXT void_reason
        TEXT voided_at
        TEXT voided_by
        INTEGER printed_count
        TEXT remark
    }

    receipt_items {
        INTEGER id PK
        INTEGER receipt_id FK
        INTEGER line_no
        TEXT fee_code
        TEXT curriculum_name
        TEXT item_name
        REAL quantity
        REAL unit_price
        REAL discount
        REAL line_total
    }

    audit_logs {
        INTEGER id PK
        TEXT timestamp
        TEXT actor
        TEXT role
        TEXT action
        TEXT target
        TEXT detail
        TEXT prev_hash
        TEXT curr_hash
    }

    course_catalog {
        INTEGER id PK
        TEXT course_code UK
        TEXT course_name
        INTEGER theory_hours
        INTEGER practice_hours
        INTEGER credits
        TEXT major
        TEXT class_level
        INTEGER sort_order
    }

    student_course_registrations {
        INTEGER id PK
        TEXT student_code
        TEXT term_code
        INTEGER line_no
        TEXT course_code
        TEXT course_name
        INTEGER theory_hours
        INTEGER practice_hours
        INTEGER credits
    }

    students ||--o{ student_enrollments : "FK ON DELETE CASCADE"
    academic_terms ||--o{ student_enrollments : "logical (term_code)"
    students |o--o{ receipts : "logical nullable (student_id)"
    academic_terms ||--o{ receipts : "logical (term_code)"
    users ||--o{ receipts : "logical (cashier_username)"
    receipts ||--|{ receipt_items : "FK ON DELETE CASCADE"
    fee_catalog |o--o{ receipt_items : "logical (fee_code)"
    students ||--o{ student_course_registrations : "logical (student_code)"
    course_catalog |o--o{ student_course_registrations : "logical (course_code)"
```

### สรุปตารางทั้งหมด 11 ตาราง

| # | ชื่อตาราง | หน้าที่หลัก | Primary Key / Unique | Foreign Keys & ความสัมพันธ์ |
|---|---|---|---|---|
| 1 | `master_options` | เก็บตัวเลือก Dropdown ที่ตั้งค่าได้ (`CURRICULUM`, `FACULTY`, `DEPARTMENT`, `CLASS_LEVEL`, `TERM`, `CASHIER_POSITION`) | `id` (PK), `UNIQUE(category, option_value)` | อ้างอิงเชิงตรรกะโดย UI และตาราง `students` / `fee_catalog` / `receipts` |
| 2 | `academic_terms` | เก็บรายการภาคเรียนและปีการศึกษา เช่น `1/2569` พร้อมธง `is_current` (1 = ภาคเรียนปัจจุบัน) | `id` (PK), `term_code` (UNIQUE) | เชื่อมเชิงตรรกะกับ `student_enrollments.term_code` และ `receipts.term_code` |
| 3 | `users` | บัญชีผู้ใช้งานระบบ (`ADMIN`, `FINANCE`, `AUDITOR`), รหัสผ่านแบบ Hash, ตำแหน่ง (`position`) และสถานะ `active` | `id` (PK), `username` (UNIQUE) | เชื่อมเชิงตรรกะกับ `receipts.cashier_username` และ `audit_logs.actor` |
| 4 | `students` | ทะเบียนประวัติผู้เรียน + คอลัมน์ mirror ยอดชำระของเทอมปัจจุบัน (`total_fee`, `paid_amount`, `status`) + `academic_status` (`ACTIVE`/`GRADUATED`/`INACTIVE`) | `id` (PK), `student_code` (UNIQUE) | เป็นตารางแม่ของ `student_enrollments` (Hard FK) และ `receipts` (Logical FK) |
| 5 | `fee_catalog` | บัญชีรายการค่าธรรมเนียม 35 รายการ แบ่งตาม 6 หลักสูตร (`curriculum_name`), ประเภทคำนวณ (`FIXED`/`PER_CREDIT`) | `id` (PK), `fee_code` (UNIQUE) | ต้นแบบรายการที่ถูก copy snapshot ลงใน `receipt_items` |
| 6 | `student_enrollments` | สถานะการลงทะเบียนและยอดเงินรายภาคเรียนของนักศึกษา (`total_fee`, `discount_amount`, `net_fee`, `paid_amount`, `balance_amount`, `payment_status`) | `id` (PK), `UNIQUE(student_id, term_code)` | **Hard FK**: `student_id REFERENCES students(id) ON DELETE CASCADE` |
| 7 | `receipts` | หัวใบเสร็จรับเงิน + Snapshot ข้อมูลผู้ชำระ ณ วันออกบิล + สถานะ `ISSUED`/`VOIDED` และข้อมูลการยกเลิก | `id` (PK), `receipt_no` (UNIQUE) | `student_id` เป็น Logical FK แบบ Nullable (เป็น `NULL` ได้เมื่อออกให้ผู้ชำระภายนอก `EXTERNAL`) |
| 8 | `receipt_items` | รายการบรรทัดค่าธรรมเนียมภายในใบเสร็จแต่ละใบ (`line_no`, `fee_code`, `item_name`, `quantity`, `unit_price`, `discount`, `line_total`) | `id` (PK) | **Hard FK**: `receipt_id REFERENCES receipts(id) ON DELETE CASCADE` |
| 9 | `audit_logs` | บันทึกประวัติการกระทำสำคัญทั้งหมด พร้อม `prev_hash` และ `curr_hash` เชื่อมต่อกันแบบ Blockchain-like Hash Chain | `id` (PK) | อิสระ (Append-only) เพื่อป้องกันผลกระทบจาก `DELETE` ในตารางอื่น |
| 10 | `course_catalog` | คลังรายวิชาหลักสูตร (ทฤษฎี-ปฏิบัติ-หน่วยกิต) สำหรับออกบัตรลงทะเบียนรายวิชา อศท.28 | `id` (PK), `course_code` (UNIQUE) | เป็นต้นแบบ (และ fallback) ให้ `student_course_registrations` |
| 11 | `student_course_registrations` | รายวิชาที่นักศึกษาแต่ละคนลงทะเบียนในภาคเรียน | `id` (PK) | เชื่อมเชิงตรรกะผ่าน `student_code`, `term_code`, `course_code` |

### ดัชนีประสิทธิภาพ (Indexes — 17 รายการ) และ Safe Schema Migration

ใน `initialize_schema()` (บรรทัด 403–450) ระบบสร้างดัชนีทั้งหมด **17 ตัว** เพื่อรองรับข้อมูลระดับ 100,000+ ใบเสร็จ:
- **กลุ่ม Dropdown & Fee**: `idx_master_options_cat(category, sort_order)`, `idx_fee_catalog_curr(curriculum_name, is_active)`
- **กลุ่ม Students**: `idx_students_code_name`, `idx_students_dept_level`, `idx_students_status_fee`, `idx_students_class_code`, `idx_students_major_code`, `idx_students_academic_status`
- **กลุ่ม Enrollments**: `idx_enrollments_term_stu(term_code, student_id)`, `idx_enrollments_term_status(term_code, payment_status)`
- **กลุ่ม Receipts & Items**: `idx_receipts_no_date`, `idx_receipts_status_amt`, `idx_receipts_date_id(receipt_date, id DESC)`, `idx_receipts_student(student_code, term_code)`, `idx_receipt_items_rcp(receipt_id, line_no)`, และ **Partial Expression Index** พิเศษสำหรับรันเลขใบเสร็จ:
  ```sql
  CREATE INDEX IF NOT EXISTS idx_receipts_num_no
  ON receipts(CAST(receipt_no AS INTEGER))
  WHERE receipt_no GLOB '[0-9]*';
  ```
- **กลุ่ม Course**: `idx_stu_course_reg(student_code, term_code)`

นอกจากนี้ `initialize_schema()` ยังทำ **Idempotent Schema Migration** สำหรับไฟล์ SQLite รุ่นเก่า โดยตรวจ `PRAGMA table_info(<table>)` แล้วค่อย `ALTER TABLE ... ADD COLUMN` อย่างปลอดภัยสำหรับคอลัมน์ที่เพิ่มมาภายหลัง ได้แก่:
- `academic_terms`: `academic_year`, `created_at`
- `students`: `academic_status`, `graduated_year`
- `fee_catalog`: `curriculum_name`, `default_credits`
- `receipts`: `cashier_position`
- `receipt_items`: `curriculum_name`

### Domain Models ใน `core/models.py`

ไฟล์ `core/models.py` นิยาม Python `@dataclass` ไว้ 3 คลาสเพื่อใช้เป็นโครงสร้างข้อมูลมาตรฐานระหว่างเลเยอร์:
1. **`UserSession`**: เก็บข้อมูลเซสชันผู้ใช้หลัง Login (`user_id`, `username`, `full_name`, `role`, `department`)
2. **`StudentRecord`**: โครงสร้างนักศึกษา พร้อม computed property `balance` ที่คำนวณ `max(0.0, round(fee - paid, 2))`
3. **`TransactionRecord`**: โครงสร้างธุรกรรมแบบ Legacy (`INCOME`/`EXPENSE`) ที่ยังคงไว้เพื่อ Backward Compatibility กับส่วนติดต่อผู้ใช้เดิม (ซึ่ง `get_receipts()` จะ map ฟิลด์ใบเสร็จกลับเป็นชื่อคีย์ของ `TransactionRecord` เช่น `tx_code`, `tx_date`, `tx_type="INCOME"`, `amount`, `ref_code` ให้โดยอัตโนมัติ)

> **ข้อควรรู้เมื่อจะแก้โค้ด / Reverse Engineering Notes**
> - **ทำไม `receipts.student_id` ไม่ใส่ `FOREIGN KEY ... ON DELETE CASCADE`?** จงใจออกแบบเป็น Logical FK เพราะ (1) ใบเสร็จสามารถออกให้บุคคลภายนอก (`student_id = NULL`, `student_code = 'EXTERNAL'`) ได้ และ (2) หากมีการลบเรคคอร์ดนักศึกษาในอนาคต เอกสารใบเสร็จทางการเงินต้อง **ไม่ถูกลบตาม** (เก็บข้อมูลผู้ชำระไว้ในคอลัมน์ `snapshot_*` แทน)
> - ในทางกลับกัน `student_enrollments` ใช้ `ON DELETE CASCADE` ดังนั้นการเรียก `delete_student()` จะลบประวัติ enrollment ของนักศึกษาคนนั้นทั้งหมดโดยอัตโนมัติ

---

## 4.2 Database Engine & Caching

### การเชื่อมต่อ SQLite และ Custom SQL Functions (`_connect`)

ทุกการเข้าถึงฐานข้อมูลจะเปิด connection ผ่าน `DatabaseManager._connect()` (บรรทัด 228–237) ด้วยการตั้งค่าที่จูนเพื่อความเร็วและความปลอดภัยของข้อมูล:

```python
def _connect(self) -> sqlite3.Connection:
    conn = sqlite3.connect(self.db_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA cache_size = -64000;")
    conn.execute("PRAGMA temp_store = MEMORY;")
    conn.create_function("sqlite_normalize_date", 1, self._sql_normalize_date)
    conn.create_function("sqlite_thai_date", 1, self._sql_thai_date)
    return conn
```

| การตั้งค่า | ความหมายและเหตุผลในการออกแบบ |
|---|---|
| `timeout=30.0` | รอ lock สูงสุด 30 วินาที ป้องกัน `database is locked` เมื่อมีการอ่าน/เขียนพร้อมกัน |
| `row_factory = sqlite3.Row` | ทำให้เข้าถึงคอลัมน์ได้ทั้งแบบชื่อ `row["receipt_no"]` และแปลงเป็น `dict(row)` ได้ทันที |
| `PRAGMA journal_mode = WAL` | ตั้งใน `initialize_schema()` เปิด Write-Ahead Logging เพื่อให้ผู้อ่านไม่บล็อกผู้เขียนและทำงานเร็วขึ้นมาก |
| `PRAGMA foreign_keys = ON` | SQLite ปิด FK เป็นค่าเริ่มต้นในทุก connection จึงต้องสั่งเปิดใหม่ทุกครั้งเพื่อให้ `ON DELETE CASCADE` ทำงาน |
| `PRAGMA synchronous = NORMAL` | สมดุลระหว่างความปลอดภัยและความเร็วสำหรับ WAL mode (ลด fsync ต่อ transaction) |
| `PRAGMA cache_size = -64000` | จอง page cache ใน RAM ขนาด **64 MB** (ค่าติดลบหมายถึงหน่วย KiB) |
| `PRAGMA temp_store = MEMORY` | เก็บ temporary B-trees จาก `ORDER BY`/`GROUP BY` ไว้ในหน่วยความจำ |
| `sqlite_normalize_date(val)` | Custom UDF แปลงวันที่หลากรูปแบบ (พ.ศ./ค.ศ./ISO/ไทย) ผ่าน `parse_date_robust` ให้เป็น `YYYY-MM-DD` ใน SQL |
| `sqlite_thai_date(val)` | Custom UDF สร้างสตริงวันที่ไทยครบทุกรูปแบบ (`d/m/พ.ศ.`, `dd/mm/พ.ศ.`, เดือนย่อ/เต็ม, ISO) เพื่อให้ `LIKE` ค้นหาวันที่ภาษาไทยได้ตรงๆ |

### โครงสร้างรองรับ PostgreSQL (`database_url`)

ใน `core/database.py` มีการเตรียมตัวแปรสำหรับ PostgreSQL ไว้ที่ส่วนหัวและ `__init__()`:
```python
try:
    import psycopg2
except ImportError:
    psycopg2 = None
...
self.database_url = (database_url or "").strip()
self.engine = "postgresql" if (self.database_url.startswith("postgres") and psycopg2 is not None) else "sqlite"
```

> **ข้อควรรู้เมื่อจะแก้โค้ด / Reverse Engineering Notes**
> - **PostgreSQL เป็นเพียง Scaffolding ยังไม่ได้ Implement จริง**: แม้ `self.engine` จะเปลี่ยนเป็น `"postgresql"` เมื่อส่ง `database_url` และมี `psycopg2` ติดตั้งอยู่ แต่เมธอด `_connect()` และ SQL ทั้งหมดใน `DatabaseManager` ยังคงเรียก `sqlite3.connect(self.db_path)` และใช้ SQLite-specific syntax (`PRAGMA`, `AUTOINCREMENT`, `GLOB`, `INSERT OR IGNORE`, `create_function`, placeholder `?`) หากต้องการย้ายไป PostgreSQL จริง ต้องสร้าง DB Adapter แยก dialect และแปลง placeholder `?` -> `%s` รวมถึงแทนที่ UDF `sqlite_normalize_date` / `sqlite_thai_date` ด้วยคอลัมน์หรือ PostgreSQL function

### กลไก Caching และ `invalidate_cache()`

`DatabaseManager` ใช้กลไกแคช 2 อย่างร่วมกัน:
1. **`self._options_cache: Dict[str, List[str]]`**:
   - แคชผลลัพธ์ของ `get_options(category)` ไว้ใน RAM และคืนค่าเป็นสำเนา `list(cached)` ทุกครั้งเพื่อป้องกันโค้ดฝั่ง UI แก้ไข list แล้วกระทบแคช
   - กรณีพิเศษ `category == "TERM"`: ระบบจะสร้างรายการภาคเรียนมาตรฐาน (`1`, `2`, `ฤดูร้อน` ตั้งแต่ พ.ศ. ปัจจุบัน `-2` ถึง `+4`) เติมให้ครบและเรียงลำดับด้วย `_term_sort_key` ก่อนเก็บลงแคช
   - ทุกเมธอดที่แก้ไข `master_options` (`add_option`, `update_option`, `delete_option`, `add_student`, `bulk_import_students`, `open_new_academic_term`, `promote_students`) จะสั่ง `self._options_cache.pop(cat, None)` เฉพาะหมวดที่เปลี่ยน
2. **`self.data_version: int = 0` และ `invalidate_cache()`**:
   - ทุก Write Operation จะเพิ่ม `self.data_version += 1` เพื่อเป็น Version Stamp ให้หน้าจอ UI เช็กได้ว่าข้อมูลเปลี่ยนแล้วหรือยัง
   - เมื่อมีการ Restore ไฟล์ฐานข้อมูลจาก Backup ให้เรียก `db.invalidate_cache()` ซึ่งจะล้าง `_options_cache.clear()` และขยับ `self.data_version += 1` ในครั้งเดียว

---

## 4.3 ระบบปีการศึกษาและการเลื่อนชั้น

### ลำดับการทำงานเมื่อเปิดระบบ (`_ensure_academic_terms_and_enrollments`)

ทุกครั้งที่สร้าง `DatabaseManager` ระบบจะรัน `_ensure_academic_terms_and_enrollments()` แบบ Idempotent เพื่อรับประกันความสมบูรณ์ของข้อมูลรายภาคเรียน:
1. ตรวจหาภาคเรียนที่ `is_current = 1` ใน `academic_terms` (ถ้าไม่มี ให้ตั้งแถวล่าสุดเป็น current หรือสร้าง `1/<พ.ศ.ปัจจุบัน>`)
2. กวาด `DISTINCT term_code` จากประวัติ `receipts` ทั้งหมดมาลงทะเบียนใน `academic_terms` (ไม่ให้มีเทอมลอย)
3. Backfill แถว `student_enrollments` ให้กับนักศึกษาที่ `academic_status = 'ACTIVE'` ในภาคเรียนปัจจุบัน โดยคัดลอก `total_fee`, `paid_amount`, `status` เดิมจาก `students` มาเก็บไว้อย่างครบถ้วน
4. Backfill แถว `student_enrollments` สำหรับภาคเรียนย้อนหลังที่มีใบเสร็จ (`status = 'ISSUED'`) แต่ยังไม่มีแถว enrollment

### การเปิดภาคเรียนใหม่ (`open_new_academic_term`) และสลับภาคเรียน (`switch_active_term`)

```mermaid
flowchart TD
    A["open_new_academic_term(term_code)"] --> B{"ตรวจสิทธิ์ RBAC\nstudents.manage"}
    B -- ไม่ผ่าน --> ERR["PermissionError"]
    B -- ผ่าน --> C["BEGIN TRANSACTION"]
    C --> D["UPDATE academic_terms SET is_current = 0"]
    D --> E["INSERT หรือ UPDATE term_code\nตั้ง is_current = 1 + เพิ่มเข้า master_options(TERM)"]
    E --> F["ดึงนักศึกษาที่ academic_status = 'ACTIVE'\n(ข้าม GRADUATED/INACTIVE)"]
    F --> G{"มี student_enrollments\nใน term_code นี้แล้วหรือยัง?"}
    G -- มีแล้ว --> H["คงข้อมูลเดิมไว้ (existing_count++)"]
    G -- ยังไม่มี --> I["INSERT student_enrollments ใหม่\npaid_amount = 0.0, status = UNPAID/PAID"]
    H --> J
    I --> J["_sync_students_mirror_conn\nซิงก์ paid_amount / status กลับตาราง students"]
    J --> K["COMMIT + ล้างแคช TERM + data_version++"]
    K --> L["log_audit('TERM_OPENED')"]
```

- **`switch_active_term(term_code, create_if_missing=True)`**:
  - หาก `create_if_missing=True` (ค่าเริ่มต้น) จะเรียก `open_new_academic_term()` ตรงๆ
  - หาก `create_if_missing=False` จะสลับ `is_current = 1` ไปยังเทอมที่มีอยู่แล้วเท่านั้น และเรียก `_sync_students_mirror_conn(conn, clean_term, update_total_fee=False)` เพื่ออัปเดตคอลัมน์ mirror ใน `students` ให้ตรงกับเทอมที่เลือก พร้อมบันทึก Audit `TERM_SWITCHED`

### กลไก Sync Mirror ระหว่าง `student_enrollments` กับ `students`

เนื่องจากตาราง `students` ในรุ่นแรกเก็บ `total_fee`, `paid_amount`, `status` ไว้บนตัวนักศึกษาโดยตรง ต่อมาเมื่อรองรับหลายภาคเรียนจึงแยกสถานะการเงินรายเทอมมาไว้ที่ `student_enrollments` แต่ยังคงคอลัมน์เดิมบน `students` ไว้เป็น **Mirror ของภาคเรียนปัจจุบัน** โดยทำงานผ่าน 2 กลไก:
1. **ฝั่งเขียน (`_sync_students_mirror_conn`)**: อัปเดต `students.paid_amount` และ `students.status` (และ `total_fee` เมื่อระบุ `update_total_fee=True`) ให้เท่ากับแถว `student_enrollments` ของ `active_term` เฉพาะนักศึกษาที่ `academic_status = 'ACTIVE'`
2. **ฝั่งอ่าน (`_resolve_student_term_expressions_conn`)**: เวลา query นักศึกษาโดยระบุ `term_code`:
   - ถ้า `eff_term == active_term`: ใช้ `COALESCE(se.paid_amount, s.paid_amount)` และ `COALESCE(se.payment_status, s.status)`
   - ถ้าเป็น **เทอมย้อนหลัง (historical term)**: ใช้ `COALESCE(se.paid_amount, 0.0)` และเปิดเงื่อนไข `WHERE (COALESCE(s.academic_status, 'ACTIVE') = 'ACTIVE' OR se.id IS NOT NULL)` เพื่อให้ยังมองเห็น **ศิษย์เก่าที่จบไปแล้ว (`GRADUATED`)** ในรายงานของเทอมที่เขาเคยลงทะเบียนเรียน!

### ระบบเลื่อนชั้นปีอัตโนมัติ (`compute_student_promotion`, `preview_promote_students`, `promote_students`)

กฎการเลื่อนชั้นกำหนดไว้ใน `_PROMOTION_MAX_YEAR = {"ปวช": 3, "ปวส": 2, "ทล.บ": 2}` และฟังก์ชัน `compute_student_promotion()` (บรรทัด 69–161):

| ระดับชั้นเดิม | `action` | ผลลัพธ์ใหม่ | หมายเหตุการรักษาชื่อห้อง (`class_group`) |
|---|---|---|---|
| `ปวช.1` -> `ปวช.2` | `PROMOTE` | `education_level="ปวช.2"`, `year_level=2` | `'ปวช.1/2 (ทวิภาคี)'` -> `'ปวช.2/2 (ทวิภาคี)'` (แทนที่ด้วย regex `count=1`) |
| `ปวช.2` -> `ปวช.3` | `PROMOTE` | `education_level="ปวช.3"`, `year_level=3` | รักษาเลขห้องและ suffix ต่อท้าย |
| `ปวส.1` -> `ปวส.2` | `PROMOTE` | `education_level="ปวส.2"`, `year_level=2` | รักษาเลขห้องและ suffix ต่อท้าย |
| `ทล.บ.1` -> `ทล.บ.2` | `PROMOTE` | `education_level="ทล.บ.2"`, `year_level=2` | รักษาเลขห้องและ suffix ต่อท้าย |
| `ปวช.3`, `ปวส.2`, `ทล.บ.2` | `GRADUATE` (ถ้า `graduate_top_levels=True`) | `academic_status='GRADUATED'`, `graduated_year=eff_year` | คง `receipts` และ `student_enrollments` ย้อนหลังไว้ 100% |
| รูปแบบไม่รู้จัก / เกิน `max_yr` | `SKIP` | ไม่เปลี่ยนแปลง | ข้ามอย่างปลอดภัยไม่ให้ข้อมูลเสียหาย |

- **`preview_promote_students()`**: เรียก `_plan_student_promotions()` แบบ Dry-run คืนสรุปจำนวน `promoted_count`, `graduated_count`, `skipped_count`, `transitions` (พร้อมตัวอย่างสูงสุด `sample_limit=10` คนต่อกลุ่ม) โดยไม่แก้ฐานข้อมูล
- **`promote_students()`**: รองรับ `dry_run=True`, ตรวจสิทธิ์ `students.manage`, รันใน `BEGIN TRANSACTION;`, เพิ่มชื่อห้องใหม่เข้า `master_options ('CLASS_LEVEL')` อัตโนมัติ, ล้างแคช `CLASS_LEVEL`, เพิ่ม `data_version`, และลง Audit `STUDENT_PROMOTE`

> **ข้อควรรู้เมื่อจะแก้โค้ด / Reverse Engineering Notes**
> - ลำดับขั้นตอนใช้งานจริงช่วงขึ้นปีการศึกษาใหม่ควรทำ **`promote_students()` ก่อน แล้วค่อย `open_new_academic_term()`** เพื่อให้นักศึกษาชั้นปีสุดท้ายเปลี่ยนเป็น `GRADUATED` ก่อน ระบบจะได้ไม่สร้างแถว `student_enrollments` ค้างชำระให้คนที่จบการศึกษาไปแล้วในเทอมใหม่

---

## 4.4 ระบบจัดการนักศึกษาและนำเข้าข้อมูล

### CRUD และการจัดรูปชั้นปีอัตโนมัติ

- **`add_student()`**: ตรวจสิทธิ์ `students.manage` -> ใช้ `derive_year_level_and_education_level(class_group)` แกะ `year_level` และ `education_level` จากชื่อห้อง (เช่น `"ปวส.1/2 (ทวิภาคี)"` -> `(1, "ปวส.1")`) -> `INSERT INTO students` -> สร้างแถว `student_enrollments` สำหรับ `active_term` ทันที -> `INSERT OR IGNORE` ค่า `FACULTY`, `DEPARTMENT`, `CLASS_LEVEL` ลง `master_options` -> ล้างแคช 3 หมวด -> บันทึก Audit `STUDENT_CREATE`
- **`update_student()`**: อัปเดตข้อมูลประวัติ (รองรับการอัปเดต `citizen_id` เฉพาะเมื่อส่งค่าไม่ใช่ `None`) และคำนวณ `year_level`/`education_level` ใหม่จาก `class_group` -> Audit `STUDENT_UPDATE`
- **`delete_student()`**: ลบนักศึกษาจาก `students` (และ cascade ลบ `student_enrollments`) -> Audit `STUDENT_DELETE`
- **`get_students_by_codes()`**: แบ่งดึงข้อมูลเป็นชุดละ **900 รหัส** (`IN (?, ?, ...)`) เพื่อป้องกันข้อผิดพลาด `SQLITE_MAX_VARIABLE_NUMBER` (ค่าเริ่มต้นของ SQLite คือ 999)

### ระบบกรองข้อมูลและการแบ่งหน้า (`_build_students_where`, `get_students`, `count_students`)

ระบบรองรับการกรองหลายมิติพร้อมกันใน SQL เดียว พร้อม `LIMIT ? OFFSET ?`:
- **`search`**: ค้นหาแบบ `LIKE '%q%'` ครอบคลุม 5 คอลัมน์ (`student_code`, `full_name`, `faculty`, `major`, `class_group`)
- **`status_filter`**: กรองผ่าน `status_expr` (อิงตาม `term_code` ที่เลือก)
- **`level_filter` / `dept_filter` / `major_filter`**: กรองระดับชั้น คณะ และสาขาวิชา
- **`year_level_filter` (หรือ alias `year_filter`)**: แกะตัวเลขชั้นปีด้วย regex แล้วเช็ก `s.year_level = ?` (พร้อม fallback ค้นใน `class_group`/`education_level` หาก `year_level = 0`)
- **`admission_year_filter`**: รองรับสตริงจาก `get_distinct_student_years()` เช่น `"ปี 2569 (รุ่น 69)"` โดยแกะ 2 หลักท้าย (`69`) ไปกรอง `s.student_code LIKE '69%'`
- **`academic_status_filter` / `include_graduated`**: แยกดู `ACTIVE`, `GRADUATED`, `INACTIVE`, หรือ `ALL`

### การนำเข้าข้อมูลจำนวนมาก (`bulk_import_students`) และรูปแบบไฟล์ใน `sample_imports/`

เมธอด `bulk_import_students(file_path, actor, role, ...)` (บรรทัด 3608–3811) รองรับทั้ง `.csv` และ `.xlsx`:
1. **การอ่านไฟล์และ Encoding**:
   - `.csv`: ทดลองถอดรหัสตามลำดับ `utf-8-sig` -> `utf-8` -> `cp874` -> `tis-620` (รองรับไฟล์จาก Excel ไทยเก่า) หากไม่ผ่านทั้งหมดจะ fallback เป็น `utf-8-sig` พร้อม `errors="replace"`
   - `.xlsx`: ใช้ `openpyxl.load_workbook(file_path, data_only=True, read_only=True)` เพื่อประหยัดหน่วยความจำ
   - ข้ามแถวหัวตาราง (row index 0) อัตโนมัติหากตรวจพบคำว่า `student`, `รหัส`, หรือ `ชื่อ`
2. **Atomic Upsert & Preservation**:
   - โหลด `existing_map = {student_code: paid_amount}` ก่อนเข้า transaction
   - ถ้ารหัสซ้ำกับที่มีอยู่แล้ว จะทำ `UPDATE` โดย **รักษา `paid_amount` เดิมไว้** และคำนวณ `status` ใหม่เทียบกับ `total_fee` ที่นำเข้า
   - ใช้ `conn.executemany()` แยกชุด `to_insert` และ `to_update` ภายใน `BEGIN TRANSACTION;` เดียวกัน
   - อัปเดต `master_options` (`FACULTY`, `DEPARTMENT`, `CLASS_LEVEL`) และ sync แถว `student_enrollments` ใน `active_term` (chunk ละ 900)
   - คืนค่า `{"inserted", "updated", "total", "student_codes"}` เพื่อให้ UI นำ `student_codes` ไปเปิดหน้าออกใบเสร็จยกห้องต่อได้ทันที

#### รูปแบบคอลัมน์มาตรฐาน 11 คอลัมน์ (อ้างอิงจาก `sample_imports/`)

ในโฟลเดอร์ [`sample_imports/`](../../sample_imports/) มีไฟล์ตัวอย่างทั้ง `.csv` และ `.xlsx` รวม 8 ไฟล์ (เช่น `รายชื่อนักศึกษา_รวม3ห้อง_30คน.csv/.xlsx`, `รายชื่อนักศึกษา_ห้อง_ปวช1_1_การบัญชี.csv/.xlsx`, `รายชื่อนักศึกษา_ห้อง_ปวช1_2_การตลาด.csv/.xlsx`, `รายชื่อนักศึกษา_ห้อง_ปวส1_1_เทคโนโลยีธุรกิจดิจิทัล.csv/.xlsx`) ซึ่งเรียงคอลัมน์ตามตำแหน่ง Index 0–10 ดังนี้:

| Index | หัวคอลัมน์ใน `sample_imports/` | คอลัมน์ใน DB | ค่าเริ่มต้นหากเว้นว่าง |
|---:|---|---|---|
| 0 | `รหัสนักศึกษา` | `student_code` | *(บังคับ — ข้ามแถวถ้าว่าง)* |
| 1 | `ชื่อ-นามสกุล` | `full_name` | `"ไม่ระบุชื่อ"` |
| 2 | `เลขบัตรประชาชน` | `citizen_id` | `""` |
| 3 | `คณะ/หมวดวิชา` | `faculty` | `default_faculty` (`"บริหารธุรกิจ / พาณิชยกรรม"`) |
| 4 | `สาขาวิชา/แผนก` | `major` | `default_major` (`"การบัญชี"`) |
| 5 | `ชั้นปี` | `year_level` | `1` |
| 6 | `ประเภททุน` | `scholarship_type` | `"ปกติ (Regular)"` |
| 7 | `ค่าเทอมประเมิน` | `total_fee` | `950.0` |
| 8 | `เบอร์โทรศัพท์` | `phone` | `""` |
| 9 | `ระดับชั้น` | `education_level` | `default_class_group` (`"ปวช.1/1"`) |
| 10 | `กลุ่มเรียน/ห้อง` | `class_group` | `default_class_group` (`"ปวช.1/1"`) |

---

## 4.5 ระบบบัญชีรายการค่าธรรมเนียม (`fee_catalog`) และ Preset ค่าเทอม ปวช./ปวส.

### โครงสร้าง `fee_catalog` (6 หลักสูตร / 35 รายการจริง)

ใน `seed_defaults_if_empty()` ระบบจะเติมรายการค่าธรรมเนียมจริงของวิทยาลัยอาชีวศึกษาสุพรรณบุรีจำนวน **35 รายการ (`SPVC-01` ถึง `SPVC-35`)** แบ่งเป็น 6 หลักสูตร:
1. **`หลักสูตรในระบบ-ปวช`** (`SPVC-01` – `SPVC-11`): 11 รายการแบบ `FIXED` เช่น ค่าคู่มือ 100, ห้องสมุด 50, เงินรายได้สถานศึกษา 300, รักษาสภาพแวดล้อม 200, อินเตอร์เน็ต 300, จ้างครูเชี่ยวชาญ 500, ประกันอุบัติเหตุ 250
2. **`หลักสูตรในระบบ-ปวส`** (`SPVC-12` – `SPVC-19`): 8 รายการ มีทั้งแบบ `PER_CREDIT` (`SPVC-12` ปฏิบัติ 20 หน่วยกิต × 100 บาท, `SPVC-13` ทฤษฎี 18 หน่วยกิต × 50 บาท) และ `FIXED`
3. **`หลักสูตรปริญญาตรี`** (`SPVC-20` – `SPVC-21`): หน่วยกิต ทล.บ. (`PER_CREDIT` 18 × 300) และบำรุงการศึกษา (`FIXED` 2,500)
4. **`ค่าวัสดุฝึกสำเร็จรูป`** (`SPVC-22` – `SPVC-23`): ค่าวัสดุฝึก 20 และชุดฝึกปฏิบัติการ 450
5. **`หลักสูตรระยะสั้น`** (`SPVC-24`): ค่าลงทะเบียนหลักสูตรวิชาชีพระยะสั้น 300
6. **`อื่นๆ`** (`SPVC-25` – `SPVC-35`): 11 รายการ เช่น ลงทะเบียนภาคฤดูร้อน (`PER_CREDIT`), ค่าปรับลงทะเบียนช้า 50, รักษาสภาพ/คืนสภาพ 100, สำเนาระเบียนผลการเรียน 20

เมธอดจัดการประกอบด้วย:
- `get_fee_catalog(curriculum_filter="ALL", active_only=True)`: ดึงรายการเรียงตาม `sort_order ASC, id ASC`
- `upsert_fee_item(...)`: ตรวจสิทธิ์ `settings.manage`; หากไม่ส่ง `fee_code` จะสร้างอัตโนมัติเป็น `f"SPVC-{cnt + 1:02d}"` แล้วทำ Update หรือ Insert + Audit `FEE_UPSERT`
- `delete_fee_item(fee_code)`: ลบออกจาก `fee_catalog` โดยตรง (ไม่กระทบ `receipt_items` เดิมเพราะใบเสร็จเก็บ snapshot ชื่อและราคาไว้แล้ว) + Audit `FEE_DELETE`

### Preset ค่าเทอมเริ่มต้น (`build_default_receipt_items_for_student`)

เมธอด `build_default_receipt_items_for_student(student)` (บรรทัด 1535–1549) ใช้สร้างชุดรายการตั้งต้นเมื่อเปิดหน้าออกใบเสร็จ:
- **กลุ่ม ปวส.** (เงื่อนไข `"ปวส" in str(student.get("class_group", "ปวช.1/1"))`): คืน **3 รายการ รวม 930.00 บาท** (`SPVC-14` 330 + `SPVC-15` 300 + `SPVC-16` 300)
- **กลุ่ม ปวช. / อื่นๆ**: คืน **5 รายการ รวม 950.00 บาท** (`SPVC-03` 50 + `SPVC-05` 300 + `SPVC-06` 200 + `SPVC-07` 300 + `SPVC-09` 100)

> **ข้อควรรู้เมื่อจะแก้โค้ด / Reverse Engineering Notes**
> - `build_default_receipt_items_for_student()` **hardcode รายการและราคาไว้ในโค้ด Python** ไม่ได้ query ราคาจาก `fee_catalog` ดังนั้นหากผู้ใช้แก้ราคาในหน้าตั้งค่า `fee_catalog` ราคาใน Preset นี้จะไม่เปลี่ยนตามจนกว่าจะปรับโค้ดให้ query จาก DB
> - สังเกตว่าทุกแถวใน Preset ตั้ง `"quantity": 0.0` เพื่อให้ใบเสร็จแสดงช่องหน่วยกิตเป็นว่าง/ขีด แต่ตอนคำนวณเงินใน `_normalize_line_items()` มีกฎ `eff_qty = qty if qty > 0 else 1.0` จึงคิดเงินเป็น `1 × unit_price` ได้ถูกต้อง

---

## 4.6 กลไกการออกใบเสร็จเดี่ยวและออกใบเสร็จยกห้อง

### การรันเลขที่ใบเสร็จและ `ReceiptNumberError`

1. **`get_next_receipt_no(prefix, start_no, end_no)`** (บรรทัด 1554–1610):
   - ใช้ `split_receipt_prefix_and_number()` แยก Prefix ตัวอักษร (เช่น `RC-`, `บิล-`) กับส่วนเลขลำดับ และจำความยาว Zero-padding (`pad_len`)
   - **กรณีมี Prefix**: query `WHERE receipt_no LIKE 'pfx%' ORDER BY length(receipt_no) DESC, receipt_no DESC LIMIT 2000` แล้วหาตัวเลขสูงสุด
   - **กรณีตัวเลขล้วน** (เช่น `700605433`): ใช้ `SELECT MAX(CAST(receipt_no AS INTEGER)) FROM receipts WHERE receipt_no GLOB '[0-9]*'` ซึ่งวิ่งบน Partial Index `idx_receipts_num_no` ได้ทันที
   - คืนค่า `f"{eff_prefix}{max(start_int, max_seen + 1):0{pad_len}d}"`
2. **`ReceiptNumberError(ValueError)` และ `_suggest_receipt_numbers()`**:
   - เป็น Structured Exception ที่มีฟิลด์ `reason` (`"EMPTY"`, `"OUT_OF_RANGE"`, `"DUPLICATE"`), `receipt_no`, `suggested_next_no`, `suggested_reset_no`, `end_no`, `count_needed`
   - `_suggest_receipt_numbers()` จะคำนวณทางเลือกให้ UI เสนอผู้ใช้ 2 แบบทันที:
     - `suggested_next_no`: เลขถัดจากเลขสูงสุดในระบบ (`max_seen + 1`)
     - `suggested_reset_no`: เลขเริ่มต้นตั้งแต่ `1` ที่ว่างต่อเนื่องกันอย่างน้อย `count_needed` ใบโดยไม่ชนเลขเดิมในระบบ

### Flow การออกใบเสร็จเดี่ยวและยกห้อง

```mermaid
flowchart TD
    S["issue_flexible_receipt / issue_batch_class_receipts"] --> RBAC{"RBAC: students.pay"}
    RBAC -- ไม่ผ่าน --> PE["PermissionError"]
    RBAC -- ผ่าน --> NORM["_normalize_line_items()\nคำนวณ gross, discount, net_total\n(qty <= 0 => eff_qty = 1.0)"]
    NORM --> RNO["คำนวณเลขที่ใบเสร็จ\nตรวจ EMPTY & OUT_OF_RANGE (> end_no)"]
    RNO -- ผิดเงื่อนไข --> RNE1["ReceiptNumberError\n+ suggested_next_no / suggested_reset_no"]
    RNO -- ผ่าน --> TX["เปิด Transaction\n(Batch ใช้ BEGIN TRANSACTION ครอบทั้งห้อง)"]
    TX --> STU{"พบ student_code ใน students?"}
    STU -- พบ --> ENR["_ensure_enrollment_conn()\nดึง old_paid & total_fee"]
    STU -- ไม่พบ --> EXT{"มี custom_payer_name?"}
    EXT -- ไม่มี --> VE["ValueError (เฉพาะออกเดี่ยว)"]
    EXT -- มี / Batch --> EXT2["student_id = NULL\nstudent_code = 'EXTERNAL'"]
    ENR --> INS
    EXT2 --> INS["_insert_receipt_record_conn()\nINSERT receipts (พร้อม Snapshot)\n+ INSERT receipt_items"]
    INS -- "IntegrityError (UNIQUE receipt_no)" --> RB["Rollback + ReceiptNumberError(DUPLICATE)"]
    INS -- สำเร็จ --> PAY["update_tuition_balance?\n_apply_student_payment_conn()\nอัปเดต student_enrollments (+ students ถ้า active_term)"]
    PAY --> COM["COMMIT + data_version++\n+ log_audit(RECEIPT_ISSUED / RECEIPT_BATCH_ISSUED)"]
```

### จุดเด่นเชิงสถาปัตยกรรมของการออกใบเสร็จ

- **Snapshot ณ วันออกบิล**: คอลัมน์ `snapshot_student_name`, `snapshot_education_level`, `snapshot_class_group`, `snapshot_department`, `snapshot_major`, `amount_text_th`, `cashier_name`, `cashier_position` ถูกบันทึกตายตัวลงใน `receipts` ทำให้แม้ปีหน้านักศึกษาจะเลื่อนชั้นจาก `ปวช.1/1` เป็น `ปวช.2/1` หรือเปลี่ยนชื่อสกุล ใบเสร็จย้อนหลังก็ยังคงแสดงข้อมูลตรงตามความจริง ณ วันที่ออกบิล
- **Batch Atomic Transaction (`issue_batch_class_receipts`)**:
  - ตรวจสอบก่อนเริ่มว่า `(start_int + len(students_list) - 1) > end_int` หรือไม่ (กันเต็มเล่มกลางทาง)
  - ครอบลูปทั้งห้องด้วย `BEGIN TRANSACTION;` เดียว หากใบที่ 25 จาก 30 เกิดเลขซ้ำ (`IntegrityError`) หรือข้อผิดพลาดอื่น จะสั่ง `conn.rollback()` ยกเลิกทั้งหมด ไม่มีเหตุการณ์ออกใบเสร็จค้างครึ่งห้อง
  - รองรับ **Dynamic per-student override ("เผื่อบางคนไม่เหมือนเพื่อน")**: ใน `students_list` แต่ละคนสามารถส่ง `line_items`/`custom_items` เฉพาะบุคคล หรือส่ง `custom_net_total` (สร้างรายการ `fee_code="CUSTOM_BATCH"`) มาแทนรายการกลางของห้องได้
- **Zero N+1 Query ใน `get_receipts()`**:
  - เมื่อ `include_items=True` จะโหลด `receipt_items` แบบ 3 ระดับตามจำนวนใบเสร็จที่ดึงมา: `<= 900` ใบใช้ 1 `IN (...)` query, `<= 5,000` ใบแบ่ง chunk ละ 900, และ `> 5,000` ใบใช้ Single Full Scan ของ `receipt_items` แล้วกรองด้วย `set(rcp_ids)` ใน Python ซึ่งเร็วกว่าการยิงหลายสิบ query

---

## 4.7 ระบบยกเลิกใบเสร็จและการคำนวณยอดค้างชำระใหม่

### การยกเลิกใบเสร็จ (`void_receipt` & `void_transaction`)

`void_transaction(tx_code, reason, actor, role)` เป็น alias ที่เรียกตรงไปยัง `void_receipt()` (บรรทัด 2628–2696) โดยมีขั้นตอนดังนี้:
1. ตรวจ RBAC สิทธิ์ `ledger.void` (จำกัดเฉพาะ `ADMIN`) และบังคับต้องมี `reason` (เหตุผลการยกเลิก)
2. ตรวจสอบว่ามีใบเสร็จจริงและสถานะยังไม่เป็น `VOIDED`
3. ทำ **Soft Void** (ไม่ลบเรคคอร์ดออกจากฐานข้อมูลเพื่อรักษาเลขรันและหลักฐานทางบัญชี):
   ```sql
   UPDATE receipts
   SET status = 'VOIDED', void_reason = ?, voided_at = ?, voided_by = ?
   WHERE receipt_no = ?
   ```
4. **คืนยอดค้างชำระ (Reversal)**: หาก `rcp["student_id"]` ไม่เป็น `NULL` จะหัก `net_total_amount` ออกจาก `student_enrollments.paid_amount` ของเทอม `rcp["term_code"]` (`max(0.0, round(paid - amt, 2))`), คำนวณ `balance_amount` และ `payment_status` ใหม่ผ่าน `_compute_payment_status()`, และซิงก์กลับ `students` หากเป็น `active_term`
5. เพิ่ม `data_version += 1` และลง Audit `RECEIPT_VOID`

### การคำนวณยอดชำระและสถานะใหม่ (`recalculate_student_enrollment` & `_compute_payment_status`)

- **`_compute_payment_status(paid_amount, total_fee)`** (บรรทัด 59–66):
  - `fee <= 0` หรือ `paid >= fee` -> `"PAID"`
  - `paid > 0` -> `"PARTIAL"`
  - อื่นๆ -> `"UNPAID"`
- **`recalculate_student_enrollment(student_code, term_code=None)`** (บรรทัด 1416–1460):
  - ทำหน้าที่เป็น **Reconciliation Tool** คำนวณยอดชำระใหม่จากแหล่งความจริง (Single Source of Truth) คือผลรวมใบเสร็จที่ยังมีผล:
    ```sql
    SELECT COALESCE(SUM(net_total_amount), 0.0) AS paid_sum
    FROM receipts
    WHERE student_id = ? AND term_code = ? AND status = 'ISSUED'
    ```
  - นำ `paid_sum` ไปอัปเดต `student_enrollments` (`paid_amount`, `balance_amount`, `payment_status`) โดยอิงยอดตั้งหนี้จาก `enr["net_fee"]` (fallback `enr["total_fee"]`) และซิงก์ตาราง `students` หากตรงกับ `active_term` และยังเป็น `ACTIVE`

---

## 4.8 ระบบ Audit Trail แบบ Hash Chain

ระบบบันทึกทุกการเปลี่ยนแปลงสำคัญลงตาราง `audit_logs` พร้อมเชื่อมโยงแต่ละแถวด้วย **Cryptographic Hash Chain** (บรรทัด 555–583) เพื่อตรวจจับการปลอมแปลงหรือลบข้อมูลย้อนหลัง

```mermaid
flowchart LR
    G["Genesis Seed\nGENESIS_0000000000000000"] --> R1["Audit #1\nprev_hash = GENESIS_...\ncurr_hash = SHA256(payload1)[:24]"]
    R1 --> R2["Audit #2\nprev_hash = #1.curr_hash\ncurr_hash = SHA256(payload2)[:24]"]
    R2 --> R3["Audit #3\nprev_hash = #2.curr_hash\ncurr_hash = SHA256(payload3)[:24]"]
    R3 -. "หากแก้ detail ใน #2\n#2.curr_hash ไม่ตรง (Hash mismatch)\nหากลบ #2\n#3.prev_hash ไม่ตรง (Chain broken)" .-> X["verify_audit_integrity()\nคืนค่า False + ระบุ Audit ID"]
```

### สูตรการคำนวณ Hash (`log_audit`)

1. ดึง `curr_hash` ของแถวล่าสุด (`ORDER BY id DESC LIMIT 1`) มาเป็น `prev_hash` (ถ้าตารางว่างให้ใช้ `"GENESIS_0000000000000000"`)
2. ประกอบสตริง Payload คั่นด้วย `|`:
   ```python
   raw_payload = f"{timestamp}|{actor}|{role}|{action}|{target}|{detail}|{prev_hash}"
   curr_hash = hashlib.sha256(raw_payload.encode("utf-8")).hexdigest()[:24].upper()
   ```
   *(ได้รหัส Hex ตัวพิมพ์ใหญ่ยาว 24 ตัวอักษร = 96 bits)*

### การตรวจสอบความถูกต้อง (`verify_audit_integrity`)

อ่านทุกแถวเรียงตาม `ORDER BY id ASC` เริ่มจาก `expected_prev = "GENESIS_0000000000000000"` และตรวจ 2 เงื่อนไขทุกแถว:
1. **Chain Continuity**: `r["prev_hash"] == expected_prev` -> หากไม่ตรง คืน `(False, count, f"Chain broken at Audit ID #{r['id']}")` (จับกรณีมีการลบหรือแทรกแถว)
2. **Payload Integrity**: คำนวณ `SHA-256` จากคอลัมน์ในแถวใหม่เทียบกับ `r["curr_hash"]` -> หากไม่ตรง คืน `(False, count, f"Hash mismatch at Audit ID #{r['id']}")` (จับกรณีมีการแก้ตัวเลข/ข้อความ/เวลาใน DB โดยตรง)
3. หากผ่านทุกแถว คืน `(True, len(rows), "OK (ฐานข้อมูลสมบูรณ์ 100%)")`

> **ข้อควรรู้เมื่อจะแก้โค้ด / Reverse Engineering Notes**
> - **Concurrency Note**: `log_audit()` ทำ `SELECT ... LIMIT 1` แล้ว `INSERT` ใน transaction ปกติ (deferred) หากอนาคตขยายเป็น multi-process ที่เขียนพร้อมกันสูง ควรเปลี่ยนเป็น `BEGIN IMMEDIATE` เพื่อป้องกัน 2 process อ่าน `prev_hash` ตัวเดียวกันแล้วทำให้ chain ขาด
> - **Threat Model**: Hash Chain บน SQLite ในเครื่องช่วยตรวจจับการแก้ไขแบบ ad-hoc หรืออุบัติเหตุได้ดีมาก แต่หากผู้โจมตีมีสิทธิ์แก้ไฟล์ `.db` และรู้สูตรสามารถคำนวณ chain ใหม่ทั้งตารางได้ จึงควรสำรองไฟล์หรือส่ง hash ปลายโซ่ออกนอกเครื่องเป็นระยะหากต้องการระดับ Forensic Audit
> - การค้นหาใน `get_audit_logs()` ใช้ `INSTR(LOWER(COALESCE(col, '')), ?) > 0` แทน `LIKE` เพื่อหลีกเลี่ยงปัญหา wildcard `%`/`_` ในคำค้น และกรองช่วงวันที่ด้วย `substr(timestamp, 1, 10)`

---

## 4.9 ระบบคำนวณสถิติ Dashboard & ปิดยอดประจำวัน

### Executive Dashboard Analytics (`get_dashboard_analytics`)

เมธอด `get_dashboard_analytics(term_filter, period_filter, level_filter, department_filter)` (บรรทัด 2754–3058) คำนวณข้อมูลครบชุดสำหรับหน้า Dashboard ใน 6 ขั้นตอน:
1. **ดึงใบเสร็จตามมิติหลัก**: กรอง `receipts` ด้วย `term_code`, `snapshot_education_level`/`class_group`, และ `snapshot_department`/`major`
2. **สรุปยอดนักศึกษาและลูกหนี้ค่าเทอม**: ทำ `LEFT JOIN student_enrollments` ตาม `eff_term` (ใช้ logic เดียวกับ `_resolve_student_term_expressions_conn`) เพื่อนับจำนวน `PAID`, `PARTIAL`, `UNPAID` และผลรวม `total_tuition_expected`, `total_tuition_collected`
3. **กรองช่วงเวลา (`period_filter`) ใน Python**: แปลง `receipt_date` ด้วย `parse_date_robust` พร้อมสะสมตัวเลขคู่ขนาน 3 ระดับ (`today_income`, `month_income`, `all_time_income`) และคัดเฉพาะใบเสร็จที่ตรงช่วงเวลา (`ALL`, `TODAY`, `THIS_WEEK` 7 วันย้อนหลัง, `THIS_MONTH`)
4. **จัดกลุ่มรายได้**: สรุปเฉพาะใบเสร็จ `ISSUED` แยกตาม `by_payment_method`, `by_education_level`, `by_department` พร้อมเปอร์เซ็นต์สัดส่วน เรียงจากยอดมากไปน้อย (และนับ `void_receipt_count`)
5. **Top 5 Fee Items**: ดึง `receipt_items` ของ `valid_receipt_ids` (แบ่ง chunk ละ 900) รวมยอดตาม `item_name` แล้วตัด 5 อันดับแรก
6. **KPIs สรุป**: คำนวณ `outstanding_receivables = max(0, tf - pa)`, `collection_rate_percent = pa / tf * 100`, `avg_receipt_amount`, และส่ง `recent_receipts = filtered_receipts[:15]`

นอกจากนี้ยังมี `get_dashboard_filter_metadata()` สำหรับดึงตัวเลือก filter (`terms`, `levels`, `departments`) ที่รวมค่าจากทั้ง `master_options`, `students`, และ `receipts` และ `get_dashboard_summary(term_code)` ซึ่งเป็นเวอร์ชัน lightweight ด้วย SQL ล้วน

### ระบบปิดยอดประจำวัน (`get_daily_closing_summary`)

เมธอด `get_daily_closing_summary(date_prefix=None, date_from="", date_to="")` (บรรทัด 3135–3177):
- ค่าเริ่มต้น `target_date` คือวันนี้ (`YYYY-MM-DD`) และเรียก `get_receipts(status_filter="ISSUED", ...)` ซึ่งใช้ UDF `sqlite_normalize_date(receipt_date)` กรองวันที่อย่างแม่นยำไม่ว่าจะบันทึกเป็น พ.ศ. หรือ ค.ศ.
- สรุปยอดรวม `income_total`, `tx_count`, แยกยอดรับตามช่องทางชำระเงิน (`income_by_method`) และแยกยอดรับตามรายการค่าธรรมเนียม (`income_by_fee_item`) พร้อมแนบรายการใบเสร็จทั้งหมด (`transactions`) สำหรับพิมพ์ใบปิดยอดส่งเงินประจำวัน

---

## 4.10 ระบบจัดการรายวิชาและลงทะเบียนรายวิชา (อศท.28)

ส่วนท้ายของ `core/database.py` (บรรทัด 4035–4130) รองรับการพิมพ์เอกสาร **บัตรลงทะเบียนรายวิชา (อศท.28)** ผ่าน 2 ตารางคือ `course_catalog` และ `student_course_registrations`:

- **Seed Data ตั้งต้น**: ใน `seed_defaults_if_empty()` มีการเติมรายวิชาจริง 11 วิชาของสาขา **เทคโนโลยีธุรกิจดิจิทัล ปวช.1** (รหัส `20000-1102` ถึง `20000-2002`) พร้อมโครงสร้าง `theory_hours`–`practice_hours`–`credits` และผูกลงทะเบียนตัวอย่างให้นักศึกษารหัส `69219100049`
- **`get_course_catalog()`**: ดึงคลังรายวิชาทั้งหมดเรียงตาม `sort_order ASC, id ASC`
- **`upsert_course_catalog(...)`**: ตรวจสิทธิ์ `students.manage` ใช้ SQLite Upsert (`ON CONFLICT(course_code) DO UPDATE SET ...`) และบันทึก Audit `COURSE_UPSERT`
- **`get_student_registered_courses(student_code, term_code=None)`**: ดึงรายวิชาที่นักศึกษาลงทะเบียนไว้ หากยังไม่มีข้อมูลของนักศึกษาคนนั้น ระบบจะ **fallback คืนรายการจาก `course_catalog` ทั้งหมด** เพื่อให้เจ้าหน้าที่เห็นชุดรายวิชาตั้งต้นพร้อมแก้ไขได้ทันที
- **`save_student_registered_courses(student_code, term_code, courses_list, ...)`**: ตรวจสิทธิ์ `students.manage` แล้วใช้วิธี **Replace-All** (ลบแถวเดิมของ `student_code` แล้ว `INSERT` รายการใหม่ตาม `line_no` 1..N) + บันทึก Audit `COURSE_REGISTER`

> **ข้อควรรู้เมื่อจะแก้โค้ด / Reverse Engineering Notes**
> - **ข้อจำกัดการแยกภาคเรียนของ `student_course_registrations`**: แม้ตารางจะมีคอลัมน์ `term_code` และดัชนี `idx_stu_course_reg(student_code, term_code)` แต่ในโค้ดปัจจุบัน:
>   1. `get_student_registered_courses()` รับพารามิเตอร์ `term_code` เข้ามาแต่ **ยังไม่ได้ใส่ `AND term_code = ?` ใน `WHERE` clause**
>   2. `save_student_registered_courses()` สั่ง `DELETE FROM student_course_registrations WHERE student_code = ?` โดย **ไม่ได้กรอง `AND term_code = ?`** ทำให้การบันทึกเทอมใหม่จะทับรายวิชาของเทอมเก่าของนักศึกษาคนเดียวกัน
> - หากต้องการเก็บประวัติ อศท.28 แยกตามภาคเรียนในอนาคต ให้เพิ่มเงื่อนไข `AND term_code = ?` ทั้งใน `SELECT` และ `DELETE` ของสองเมธอดนี้ (และใส่ `BEGIN TRANSACTION;` ครอบการลบ-แทรก)

---

[สารบัญหลัก](./README.md) | [บทก่อนหน้า (03): ความปลอดภัย RBAC & PDPA](./03_security_rbac_pdpa.md) | [บทถัดไป (05): แกลเลอรีใบเสร็จและระบบเอกสาร](./05_receipt_gallery.md)
