[สารบัญหลัก](./README.md) | [บทก่อนหน้า (01): ภาพรวมสถาปัตยกรรมและวงจรชีวิตแอป](./01_architecture_overview.md) | [บทถัดไป (03): ความปลอดภัย RBAC และ PDPA](./03_security_rbac_pdpa.md)

---

# บทที่ 2: การตั้งค่าระบบ, วันที่ พ.ศ. ไทย, ตัวอักษรบาท และระบบ Backup/Restore (`core/config.py`)

> **เป้าหมายของบทนี้:** เจาะลึกทุกฟังก์ชันในไฟล์ `core/config.py` (485 บรรทัด) ซึ่งเป็น "กล่องเครื่องมือกลาง" ของระบบ ทั้งโครงสร้าง `config.json` และกลไก Migration, ระบบจัดการวันที่ พ.ศ. ไทยและปีการศึกษา, อัลกอริทึมแปลงตัวเลขเป็นตัวอักษรบาทไทย, ระบบแยกและรันเลขที่ใบเสร็จอัตโนมัติ ไปจนถึงระบบสำรองและกู้คืนฐานข้อมูล SQLite แบบปลอดภัยสูง

---

## 2.1 โครงสร้าง `config.json`, `DEFAULT_CONFIG` และกลไก Load/Save/Migration

ไฟล์ตั้งค่าหลักของโปรแกรมคือ `config.json` (เก็บอยู่ใน `<app_data_dir>/config.json`) โดยมีโครงสร้างอ้างอิงจากพจนานุกรม `DEFAULT_CONFIG` ใน `core/config.py:35-60` ทั้งหมด **24 คีย์** ดังนี้:

| คีย์ (Config Key) | ชนิดข้อมูล | ค่าเริ่มต้น (`DEFAULT_CONFIG`) | คำอธิบายและผลต่อระบบ |
| :--- | :--- | :--- | :--- |
| `college_name` | `str` | `"วิทยาลัยอาชีวศึกษาสุพรรณบุรี"` | ชื่อสถานศึกษาบนหัวโปรแกรม, หน้า Login และหัวใบเสร็จ |
| `college_address` | `str` | `"455 ถ.พระพันวษา ต.ท่าพี่เลี้ยง อ.เมืองสุพรรณบุรี จ.สุพรรณบุรี 72000"` | ที่อยู่สถานศึกษาบนเอกสาร PDF/DOCX |
| `college_tax_id` | `str` | `"0994000159721"` | เลขประจำตัวผู้เสียภาษีอากรของสถานศึกษา |
| `fiscal_year` | `str` | `get_current_buddhist_year()` (Dynamic) | ปีงบประมาณ พ.ศ. 4 หลัก (คำนวณใหม่ทุกครั้งใน `get_default_config()`) |
| `current_semester` | `str` | `get_default_term(1)` เช่น `"1/2569"` | ภาคเรียนที่ใช้งานอยู่ (ถูก Sync กับ `academic_terms` ใน DB ตอนเปิดแอป) |
| `cashier_position` | `str` | `"ครู"` | ตำแหน่งผู้รับเงินที่พิมพ์ลงใบเสร็จ |
| `receipt_book_no` | `str` | `"7006"` | เลขเล่มใบเสร็จปัจจุบัน (แสดงที่มุมล่างซ้ายของ Sidebar และบนใบเสร็จ) |
| `receipt_prefix` | `str` | `""` | คำนำหน้าเลขที่ใบเสร็จ (เช่น `"RC-"`, `"บิล-"` หรือเว้นว่างเพื่อใช้ตัวเลขล้วน) |
| `receipt_no_start` | `str` | `"700605433"` | เลขที่ใบเสร็จเริ่มต้นของเล่มปัจจุบัน |
| `receipt_no_end` | `str` | `"700999999"` | เลขที่ใบเสร็จสิ้นสุดของเล่มปัจจุบัน (ใช้ตรวจเช็กว่าเต็มเล่มหรือยัง) |
| `db_engine` | `str` | `"sqlite"` | ชนิด Database Engine (`"sqlite"` หรือรองรับโครงสร้าง PostgreSQL) |
| `database_url` | `str` | `""` | Connection String สำหรับ PostgreSQL (ถ้าว่างจะใช้ SQLite) |
| `webhook_url` | `str` | `""` | URL ปลายทางสำหรับส่งการแจ้งเตือนการเงิน (LINE/Discord/Custom Webhook) |
| `webhook_enabled` | `bool` | `False` | เปิด/ปิดการยิง Webhook |
| `webhook_alert_threshold` | `float` | `50000.0` | ยอดเงินขั้นต่ำ (บาท) ที่จะกระตุ้นการแจ้งเตือน Webhook |
| `auto_backup_on_exit` | `bool` | `True` | สำรองฐานข้อมูลอัตโนมัติเมื่อปิดโปรแกรม (`MainWindow.on_close()`) |
| `auto_lock_minutes` | `int` | `15` | ค่าระยะเวลาล็อกหน้าจออัตโนมัติ (นาที) — *ดูหมายเหตุในบทที่ 3.4* |
| `default_export_folder` | `str` | `""` -> `<base>/exports_output` | โฟลเดอร์เริ่มต้นสำหรับส่งออก PDF/DOCX/Excel |
| `evidence_folder` | `str` | `""` -> `<base>/data/evidence` | โฟลเดอร์เก็บภาพใบเสร็จและหลักฐานการโอนเงิน |
| `theme_accent` | `str` | `"#000000"` | สี Accent ของเอกสาร/ธีม |
| `bill_template_style` | `str` | `"CLASSIC"` | รูปแบบใบเสร็จ (`"CLASSIC"` หรือ `"MODERN"`) ปรับค่าด้วย `normalize_template_style()` |
| `show_course_registration` | `bool` | `False` | เปิด/ซ่อนเมนู "ทะเบียนวิชา (อศท.28)" ใน Sidebar |
| `tutorial_completed` | `bool` | `False` | สถานะว่าผ่านการสอนใช้งานแบบ Interactive Tutorial แล้วหรือยัง |
| `setup_completed` | `bool` | `False` | สถานะว่าผ่าน First-Run Setup Wizard แล้วหรือยัง |

### กลไก `load_config()`, `save_config()` และ Legacy Migration (`core/config.py:350-390`)

1. **Dynamic Defaults (`get_default_config`)**: แทนที่จะใช้ `DEFAULT_CONFIG.copy()` ตรง ๆ ซึ่งค่าปี พ.ศ. ถูกคำนวณตอน import โมดูล `get_default_config()` จะคำนวณ `fiscal_year` และ `current_semester` ใหม่จากวันที่ปัจจุบันเสมอ
2. **กติกา Overlay ใน `load_config()`**:
   - กำหนดค่า Fallback ของ `default_export_folder` (`<base>/exports_output`) และ `evidence_folder` (`<base>/data/evidence`)
   - เมื่ออ่าน `config.json` จะนำค่ามาทับเฉพาะคีย์ที่มีอยู่ใน `cfg` เท่านั้น โดยมีเงื่อนไขสำคัญ:
     ```python
     if k in cfg and v != "":
         cfg[k] = v
     elif k in cfg and isinstance(v, (bool, int, float)):
         cfg[k] = v
     ```
     เหตุผลคือป้องกันไม่ให้ค่าสตริงว่าง `""` ในไฟล์ JSON ไปลบค่า Default ที่จำเป็น (เช่น `college_name` หรือ `default_export_folder`) แต่ยังคงยอมรับค่า Falsy ที่ถูกต้องของชนิด `bool`/`int`/`float` (เช่น `False`, `0`)
3. **Legacy Migration อัตโนมัติ (`core/config.py:368-369`)**:
   ```python
   if "setup_completed" not in loaded and loaded.get("tutorial_completed") is True:
       cfg["setup_completed"] = True
   ```
   ผู้ใช้เดิมที่อัปเกรดจากเวอร์ชันก่อนมี Setup Wizard (มี `tutorial_completed: true` แต่ไม่มีคีย์ `setup_completed`) จะไม่ถูกบังคับให้ตั้งค่าเริ่มต้นใหม่
4. **Auto-Create & Fallback โฟลเดอร์ (`core/config.py:373-378`)**: พยายาม `os.makedirs(cfg[key], exist_ok=True)` สำหรับทั้ง `default_export_folder` และ `evidence_folder` หาก Path ที่ตั้งไว้เดิมสร้างไม่ได้ (เช่น เคยชี้ไปไดรฟ์ `D:\` หรือ Flash Drive ที่ถูกถอดไปแล้ว) ระบบจะสลับกลับมาใช้โฟลเดอร์ Fallback ใน `<base>` อัตโนมัติโดยไม่แครช
5. **Strict Whitelist ใน `save_config()`**: จะบันทึกเฉพาะคีย์ที่อยู่ใน `get_default_config().keys()` ด้วย `json.dump(..., ensure_ascii=False, indent=4)` เพื่อรักษาภาษาไทยให้อ่านง่ายและไม่ให้คีย์ขยะสะสมในไฟล์

> **ข้อควรรู้เมื่อจะแก้โค้ด (Reverse Engineering Notes):**
> 1. **กับดัก `v != ""` ใน `load_config()`:** หากคุณต้องการให้ผู้ใช้ตั้งค่าคีย์ที่เป็นสตริงกลับเป็นค่าว่างได้ (เช่น ลบ `receipt_prefix` หรือ `webhook_url` ออกให้ว่าง) ค่าเริ่มต้นใน `DEFAULT_CONFIG` ของคีย์นั้นต้องเป็น `""` อยู่แล้วจึงจะไม่มีปัญหา แต่ถ้าคีย์ไหนมี Default ไม่ว่าง (เช่น `college_tax_id`) การเซฟ `""` ลงไฟล์แล้วโหลดใหม่จะได้ค่า Default กลับมาแทน
> 2. **เพิ่ม Config Key ใหม่ต้องเพิ่มใน `DEFAULT_CONFIG` เสมอ:** เพราะ `save_config()` กรองเฉพาะคีย์ที่มีใน `DEFAULT_CONFIG` ถ้าลืมเพิ่ม ค่าที่คุณเซตใน `self.config["my_new_key"]` จะถูกตัดทิ้งตอนบันทึกไฟล์!
> 3. ฟังก์ชัน `normalize_template_style(raw_style)` รองรับคำค้นทั้งภาษาอังกฤษและภาษาไทย เช่น `"MODERN"`, `"ทันสมัย"`, `"อัปเกรด"`, `"V2"` -> `"MODERN"` ส่วน `"CLASSIC"`, `"ปกติ"`, `"ดั้งเดิม"`, `"V1"` หรือค่าอื่น ๆ -> `"CLASSIC"`

---

## 2.2 ระบบวันที่ พ.ศ. ไทย และปีการศึกษา (`core/config.py:11-33, 131-136, 196-266`)

ระบบการเงินสถานศึกษาไทยใช้ **ปีพุทธศักราช (พ.ศ. = ค.ศ. + 543)** เป็นหลัก แต่ฐานข้อมูล SQLite และไฟล์ Excel/CSV ที่นำเข้าอาจปะปนมาทั้ง ค.ศ. (`2026-05-15`), พ.ศ. (`15/05/2569`), พ.ศ. 2 หลัก (`15/05/69`) หรือ Timestamp (`2026-05-15T10:30:00`)

### กลุ่มฟังก์ชันจัดการปี พ.ศ. และภาคเรียน

| ฟังก์ชัน | พฤติกรรมและลอจิกหลัก | ตัวอย่าง Input -> Output |
| :--- | :--- | :--- |
| `get_current_buddhist_year(dt=None)` | ดึงปีจาก `dt` (หรือปีปัจจุบัน) ถ้า `yr < 2400` บวก `543` | `date(2026, 5, 1)` -> `"2569"` |
| `get_default_term(semester=1, dt=None)` | ประกอบสตริง `"{sem}/{BE_YEAR}"` (ถ้า `semester` ว่าง/None ใช้ `"1"`) | `(2, date(2026, 11, 1))` -> `"2/2569"` |
| `extract_academic_year_from_term(term_code, dt=None)` | ใช้ Regex `r"(\d{4})"` ดึงเลขปี 4 หลักจากสตริงภาคเรียน ถ้า `< 2400` แปลงเป็น พ.ศ. ถ้าไม่พบใช้ปีปัจจุบัน | `"2/2570"` -> `"2570"`, `"1/2026"` -> `"2569"` |

### กลุ่มฟังก์ชัน Parse และ Format วันที่

หัวใจสำคัญคือ **`parse_date_robust(val) -> Optional[datetime.date]`** (`core/config.py:207-239`) ซึ่งแปลงข้อมูลวันที่ทุกรูปแบบให้กลับมาเป็น `datetime.date` (ค.ศ. มาตรฐานของ Python) ก่อนนำไปจัดรูปแบบ:

1. หากเป็น `datetime.datetime` คืน `.date()`, หากเป็น `datetime.date` คืนค่าเดิมทันที
2. ตัดส่วนเวลาทิ้งด้วย `re.split(r"[ T]", raw_s)[0]` เพื่อรองรับทั้ง `"2026-10-30 14:22:00"` และ `"2026-10-30T14:22:00"`
3. ตรวจหาตัวคั่น `"-"` หรือ `"/"` แล้วแยกเป็น 3 ส่วน `[p0, p1, p2]`:
   - **กรณี `p[0] > 1000` (รูปแบบ `YYYY-MM-DD` หรือ `YYYY/MM/DD`)**: ถ้า `p[0] > 2400` ให้ลบ `543` เพื่อแปลง พ.ศ. เป็น ค.ศ.
   - **กรณี `p[0] <= 1000` (รูปแบบ `DD/MM/YYYY` หรือ `D/M/YY`)**:
     - ถ้า `y < 100` (ปี 2 หลัก เช่น `69`): คำนวณ `(y + 2500) - 543` -> `2026` (สมมติว่าเป็น พ.ศ. 25xx)
     - ถ้า `y > 2400` (พ.ศ. 4 หลัก เช่น `2569`): ลบ `543` -> `2026`
4. สร้าง `datetime.date(y, m, d)` ถ้าวันที่ผิดพลาด (เช่น `31/02/2569`) คืน `None` อย่างปลอดภัย

| ฟังก์ชันจัดรูปแบบ | รูปแบบผลลัพธ์ | ตัวอย่าง Output | การใช้งานหลัก |
| :--- | :--- | :--- | :--- |
| `format_thai_date_short(dt=None)` | `D/M/YYYY` (ไม่เติม 0 นำหน้า) | `"30/10/2569"` | วันที่สั้นตามต้นแบบใบเสร็จ EX |
| `format_thai_date_padded(raw_date=None)` | `DD/MM/YYYY` (เติม 0 ครบ 2 หลัก) | `"09/11/2569"` | ตารางและช่องกรอกวันที่ |
| `format_thai_date_display(raw_date=None)` | `DD/MM/YYYY (D <เดือนย่อ> YYYY)` | `"09/11/2569 (9 พ.ย. 2569)"` | แสดงผลบน UI โดยใช้ `THAI_MONTHS_SHORT` |
| `format_receipt_date_thai(raw_date=None)` | `D/M/YYYY` (ถ้า Parse ไม่ได้คืนสตริงเดิม) | `"2026-10-30"` -> `"30/10/2569"` | แสดงวันที่บนใบเสร็จ PDF/DOCX/หน้าประวัติ |

> **ข้อควรรู้เมื่อจะแก้โค้ด (Reverse Engineering Notes):**
> ใน `parse_date_robust()` ใช้เกณฑ์ตัดแบ่ง ค.ศ. vs พ.ศ. ที่ **`2400`** (`yr > 2400` คือ พ.ศ., `yr < 2400` คือ ค.ศ.) ซึ่งเป็นค่ามาตรฐานที่ปลอดภัยไปอีกหลายร้อยปี และสังเกตว่า `THAI_MONTHS_SHORT` และ `THAI_MONTHS_LONG` มีสตริงว่าง `""` อยู่ที่ index `0` เพื่อให้อ้างอิงเดือน `1..12` ได้ตรงตัวโดยไม่ต้องลบ 1

---

## 2.3 อัลกอริทึมแปลงตัวเลขเป็นตัวอักษรบาทไทย (`thai_baht_text`)

ใบเสร็จรับเงินราชการไทยทุกใบจำเป็นต้องแสดงจำนวนเงินเป็นตัวอักษรภาษาไทยที่ถูกต้องตามหลักไวยากรณ์ (เช่น `2501.25` -> `"สองพันห้าร้อยเอ็ดบาทยี่สิบห้าสตางค์"`) ฟังก์ชัน `thai_baht_text(amount)` ใน `core/config.py:84-128` ถูกเขียนขึ้นเองโดยไม่ต้องพึ่งไลบรารีภายนอก

```mermaid
flowchart TD
    In["รับค่า amount"] --> Cast{"round(float(amount), 2)<br/>สำเร็จและ val > 0?"}
    Cast -- "ไม่ (Error หรือ <= 0)" --> Zero["คืนค่า 'ศูนย์บาทถ้วน'"]
    Cast -- "ใช่" --> Split["แยกส่วนจำนวนเต็มและสตางค์<br/>baht_part = int(val)<br/>satang_part = int(round((val - baht_part) * 100))"]
    Split --> ConvBaht["เรียก _convert_int(baht_part, has_higher=False)"]
    ConvBaht --> CheckSatang{"satang_part == 0?"}
    CheckSatang -- "ใช่" --> RetFull["คืนค่า '{baht_str}บาทถ้วน'"]
    CheckSatang -- "ไม่ใช่" --> RetSatang["คืนค่า '{baht_str}บาท{_convert_int(satang_part)}สตางค์'"]
```

### กฎไวยากรณ์ภาษาไทยในฟังก์ชันย่อย `_convert_int(n, has_higher=False)`

1. **รองรับหลักล้านขึ้นไปแบบ Recursive (`n >= 1_000_000`)**:
   ```python
   millions = n // 1_000_000
   rem = n % 1_000_000
   return _convert_int(millions, has_higher=has_higher) + "ล้าน" + _convert_int(rem, has_higher=True)
   ```
   **จุดเด่นมาก:** สังเกตการส่ง `has_higher=True` ให้เศษที่เหลือ (`rem`)! นี่คือการแก้บั๊กคลาสสิกของตัวแปลงเลขไทยที่มักอ่าน `1,000,001` ผิดเป็น `"หนึ่งล้านหนึ่ง"` แทนที่จะเป็น `"หนึ่งล้านเอ็ด"` เพราะเมื่อ `rem = 1` ตัวแปร `len(str(rem))` คือ `1` แต่เพราะ `has_higher=True` จึงเข้าเงื่อนไข `"เอ็ด"` ได้อย่างถูกต้อง!
2. **กฎหลักสิบและหลักหน่วย (Positional Rules)**:
   - ข้ามเลข `0` ทุกหลัก (`if digit == 0: continue`)
   - หลักสิบเป็น `1` (`pos == 1 and digit == 1`) -> `"สิบ"` (ไม่ใช่ `"หนึ่งสิบ"`)
   - หลักสิบเป็น `2` (`pos == 1 and digit == 2`) -> `"ยี่สิบ"` (ไม่ใช่ `"สองสิบ"`)
   - หลักหน่วยเป็น `1` (`pos == 0 and digit == 1 and (length > 1 or has_higher)`) -> `"เอ็ด"` (เช่น `11` -> `"สิบเอ็ด"`, `101` -> `"หนึ่งร้อยเอ็ด"`, `1,000,001` -> `"หนึ่งล้านเอ็ด"` แต่ `1` เดี่ยว ๆ -> `"หนึ่ง"`)

### ตารางทดสอบเคสตัวอย่าง (Trace Examples)

| Input (`amount`) | `baht_part` | `satang_part` | ผลลัพธ์ (`thai_baht_text`) |
| :--- | :---: | :---: | :--- |
| `0` หรือ `-50` หรือ `"abc"` | - | - | `"ศูนย์บาทถ้วน"` |
| `1.00` | `1` | `0` | `"หนึ่งบาทถ้วน"` |
| `21.50` | `21` | `50` | `"ยี่สิบเอ็ดบาทห้าสิบสตางค์"` |
| `2500.00` | `2500` | `0` | `"สองพันห้าร้อยบาทถ้วน"` |
| `1000001.25` | `1000001` | `25` | `"หนึ่งล้านเอ็ดบาทยี่สิบห้าสตางค์"` |
| `0.75` | `0` | `75` | `"ศูนย์บาทเจ็ดสิบห้าสตางค์"` |

---

## 2.4 กลไกจัดการ Prefix และเลขที่ใบเสร็จอัตโนมัติ (`core/config.py:138-194`)

สถานศึกษาแต่ละแห่งอาจตั้งรูปแบบเลขที่ใบเสร็จต่างกัน เช่น ตัวเลขล้วน (`700605433`), มีคำนำหน้าอังกฤษ (`RC-00125`), มีปีและเครื่องหมายทับ (`INV2026/001`), หรือคำนำหน้าภาษาไทย (`บิล-05`) ระบบจึงแยกตรรกะการจัดการออกเป็น **3 ฟังก์ชันบริสุทธิ์ (Pure Functions)** ที่ทำงานต่อกันเป็นท่อ (Pipeline):

1. **`split_receipt_prefix_and_number(receipt_str) -> Tuple[str, str]`**:
   ใช้ Non-greedy Regex `r"^(.*?)(\d+)$"` เพื่อแยก **คำนำหน้า (Prefix)** ออกจาก **กลุ่มตัวเลขท้ายสุด (Trailing Digits)**
   - ทำไมต้องใช้ `.*?` (Non-greedy)? เพื่อให้กลุ่มแรกหยุดก่อนตัวเลขชุดท้ายสุด เช่น `'INV2026/001'` จะแยกได้ `('INV2026/', '001')` แทนที่จะกินเลข `00` ไปไว้ใน Prefix
2. **`format_next_receipt_number(num_str, step=1) -> str`**:
   เพิ่มค่าตัวเลขทีละ `step` พร้อม **รักษาจำนวนหลักและเลข 0 นำหน้า (Zero-padding)** ด้วย `f"{next_val:0{pad_len}d}"`
   - หากตัวเลขทะลุหลักเดิม (เช่น `'99'` + 1) Python format `:02d` จะขยายเป็น `'100'` ให้อัตโนมัติไม่ตัดหลักทิ้ง
   - ป้องกันค่าติดลบด้วย `max(0, int(s) + step)` และถ้า `num_str` ไม่ใช่ตัวเลขล้วนจะคืน `"1"`
3. **`combine_receipt_no(prefix, number_str) -> str`**:
   รวม Prefix กับเลขที่กลับเป็นเลขใบเสร็จเต็ม โดยมีการป้องกัน **Duplicate Prefix** (`if num.startswith(pfx): return num`)

### ตารางตัวอย่างการทำงานของทั้ง 3 ฟังก์ชัน

| Input | ฟังก์ชันที่เรียก | ผลลัพธ์ (Output) | หมายเหตุ |
| :--- | :--- | :--- | :--- |
| `'RC-00125'` | `split_receipt_prefix_and_number` | `('RC-', '00125')` | แยก Prefix อังกฤษ + ขีด |
| `'INV2026/001'` | `split_receipt_prefix_and_number` | `('INV2026/', '001')` | เก็บเลขปีไว้ใน Prefix |
| `'บิล-05'` | `split_receipt_prefix_and_number` | `('บิล-', '05')` | รองรับภาษาไทย |
| `'700605433'` | `split_receipt_prefix_and_number` | `('', '700605433')` | ตัวเลขล้วน (ค่าเริ่มต้น SPVC) |
| `'00125'` | `format_next_receipt_number(..., step=1)` | `'00126'` | รักษา 5 หลัก |
| `'99'` | `format_next_receipt_number(..., step=1)` | `'100'` | ขยายหลักอัตโนมัติ |
| `('RC-', '00126')` | `combine_receipt_no` | `'RC-00126'` | รวมปกติ |
| `('RC-', 'RC-00126')` | `combine_receipt_no` | `'RC-00126'` | กัน Prefix ซ้อน `RC-RC-...` |

---

## 2.5 ระบบ Backup & Restore (`core/config.py:393-485`)

ฐานข้อมูล SQLite ของระบบนี้เปิดใช้งานโหมด **WAL (Write-Ahead Logging)** ซึ่งหมายความว่าข้อมูลที่เพิ่งเขียนอาจยังค้างอยู่ในไฟล์ `-wal` และ `-shm` การใช้ `shutil.copy()` ก๊อปปี้ไฟล์ `.db` ดื้อ ๆ ขณะโปรแกรมเปิดอยู่อาจได้ไฟล์ที่ข้อมูลไม่สมบูรณ์หรือพังได้ ระบบจึงออกแบบฟังก์ชัน Backup/Restore ไว้ 3 ตัวอย่างรัดกุม:

### 1. `backup_database(db_path, backup_root=None) -> str` (Hot Online Backup)
- สร้างไฟล์ปลายทางชื่อ `spvc_receipt_backup_YYYYMMDD_HHMMSS.db` ใน `<db_dir>/backups/`
- **ใช้ SQLite Online Backup API (`src_conn.backup(dst_conn)`)** ภายใน `with dst_conn:` ซึ่งเป็นวิธีที่ปลอดภัยที่สุดของ SQLite ในการทำ Hot Backup ขณะที่ยังมี Connection อื่นอ่าน/เขียนอยู่ (รวมข้อมูลจาก WAL เข้าไปในไฟล์ปลายทางให้ครบถ้วนโดยอัตโนมัติ)
- **Safe Fallback**: หาก `backup()` เกิด Exception (เช่น ปัญหา Lock เฉพาะกรณี) จะปิด Connection ทั้งสองฝั่งอย่างสะอาดก่อน แล้วค่อย fallback ไปใช้ `shutil.copy2(db_path, dest)`
- ถูกเรียกใช้งานอัตโนมัติทุกครั้งที่ปิดโปรแกรมใน `MainWindow.on_close()` (`ui/main_window.py:1100-1104`) เมื่อ `config["auto_backup_on_exit"]` เป็น `True`

### 2. `export_full_zip_backup(db_path, evidence_dir, output_dir=None) -> str`
- เรียก `backup_database(db_path)` ก่อนเพื่อสร้าง Snapshot ฐานข้อมูลที่สะอาด (`hot_db`)
- สร้างไฟล์ ZIP ชื่อ `SPVC_FullBackup_YYYYMMDD_HHMMSS.zip` ด้วยการบีบอัด `ZIP_DEFLATED`:
  1. บรรจุ `hot_db` ลงใน ZIP ด้วยชื่อ `college_finance.db`
  2. เดินสำรวจ (`os.walk`) โฟลเดอร์ `evidence_dir` เพื่อแพ็กไฟล์ภาพใบเสร็จ/สลิปโอนเงินทั้งหมดลงใน ZIP โดยใช้ Relative Path เทียบกับ `os.path.dirname(evidence_dir)`
  3. **Self-Inclusion Guard (`core/config.py:452-453`)**: ข้ามไฟล์ `zip_abs` และ `hot_db_abs` เพื่อป้องกันกรณีผู้ใช้เลือกบันทึกไฟล์ ZIP ลงในโฟลเดอร์เดียวกับ `evidence_dir` แล้วเกิดการแพ็กตัวเองวนไม่รู้จบ

### 3. `restore_database(source_backup_path, target_db_path) -> str` (5-Step Safety Pipeline)

```mermaid
flowchart TD
    Start["restore_database(source, target)"] --> S1{"1. ไฟล์ source มีอยู่จริง?"}
    S1 -- "ไม่พบ" --> E1["Raise FileNotFoundError"]
    S1 -- "พบ" --> S2{"2. อ่าน 16 ไบต์แรก<br/>ขึ้นต้นด้วย b'SQLite format 3'?"}
    S2 -- "ไม่ใช่" --> E2["Raise ValueError (ไม่ใช่ SQLite)"]
    S2 -- "ใช่" --> S3{"3. เปิด SQLite แล้วรัน<br/>PRAGMA integrity_check; == 'ok'?"}
    S3 -- "ไม่ใช่ 'ok'" --> E3["Raise ValueError (ไฟล์เสียหาย)"]
    S3 -- "ok" --> S4["4. ทำ Safety Pre-Restore Backup<br/>backup_database(target_db_path)"]
    S4 --> S5["5. ลบไฟล์ Sidecar ของ WAL<br/>ลบ target + '-wal' และ target + '-shm'"]
    S5 --> Copy["6. คัดลอกทับด้วย shutil.copy2(source, target)<br/>คืนค่า target_db_path"]
```

> **ข้อควรรู้เมื่อจะแก้โค้ด (Reverse Engineering Notes):**
> 1. **ทำไมต้องลบไฟล์ `-wal` และ `-shm` ก่อนกู้คืน (`core/config.py:476-482`)?** หากคุณก๊อปปี้ไฟล์ `.db` เก่ามาทับ แต่ทิ้งไฟล์ `-wal` ของฐานข้อมูลปัจจุบันค้างไว้ ทันทีที่ SQLite เปิดฐานข้อมูลขึ้นมาใหม่ มันจะพยายาม Replay Transaction จาก `-wal` เก่าทับลงไปบนไฟล์ที่เพิ่ง Restore ทำให้ฐานข้อมูลเสียหาย (Corrupt) ทันที! ขั้นตอนลบ `-wal`/`-shm` จึงขาดไม่ได้เด็ดขาด
> 2. **ลำดับการปิด Connection ก่อน Restore:** บน Windows ถ้ายังมี SQLite Connection เปิดค้างอยู่ การลบ `-wal`/`-shm` หรือ `shutil.copy2` ทับ `target_db_path` อาจติด `PermissionError` ได้ ดังนั้นฝั่ง UI (`settings_view.py`) ควรตรวจสอบให้แน่ใจว่าไม่มี Transaction ค้างและควรแนะนำให้รีโหลดข้อมูล/รีสตาร์ตหลัง Restore
> 3. **ไฟล์ชั่วคราวจาก `export_full_zip_backup`:** สังเกตว่า `export_full_zip_backup()` เรียก `backup_database(db_path)` ซึ่งจะสร้างไฟล์ `spvc_receipt_backup_*.db` เก็บไว้ใน `data/backups/` ด้วย (ไม่ได้ลบทิ้งหลังแพ็ก ZIP) จึงถือเป็นการทำ Local Backup ไปพร้อมกันในตัว

---

[สารบัญหลัก](./README.md) | [บทก่อนหน้า (01): ภาพรวมสถาปัตยกรรมและวงจรชีวิตแอป](./01_architecture_overview.md) | [บทถัดไป (03): ความปลอดภัย RBAC และ PDPA](./03_security_rbac_pdpa.md)
