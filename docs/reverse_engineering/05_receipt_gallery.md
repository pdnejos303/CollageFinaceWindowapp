# บทที่ 05: ระบบคลังรูปใบเสร็จและการจับคู่ไฟล์ (`core/receipt_gallery.py`)

> **นำทาง:** [← บทที่ 04: ฐานข้อมูลและโดเมน](./04_database_and_domain.md) | [สารบัญหลัก](./README.md) | [บทที่ 06: ระบบส่งออกเอกสารและ Webhook →](./06_exporters_and_webhook.md)

ไฟล์ `core/receipt_gallery.py` (1,207 บรรทัด) คือ **Pure-Python Backend Service** ที่ทำหน้าที่เป็น "สมองส่วนจัดการไฟล์ภาพใบเสร็จ" ของระบบ CollegeFinanceGodApp โดยแยกขาดจากชั้น UI อย่างสมบูรณ์ หน้าที่หลักประกอบด้วย 4 เสาหลัก:
1. **สกัดเลขที่ใบเสร็จจากชื่อไฟล์และจับคู่แบบหลายระดับ (Multi-Tier Matching)**
2. **สแกนโฟลเดอร์พร้อมระบบ Cache ด้วย Fast Folder Signature** ที่ไม่เปิดไฟล์ภาพด้วย Pillow เลย
3. **ซิงค์และสร้างไฟล์ PNG ใบเสร็จอัตโนมัติ** พร้อมเติมข้อมูลจาก SQLite (Metadata Enrichment)
4. **จัดการไฟล์อย่างปลอดภัย** (Copy / Move / Rename / Delete / Migrate) พร้อมเกราะป้องกัน Path Traversal

ค่าคงที่พื้นฐานที่ควบคุมทั้งโมดูลคือ:
- `SUPPORTED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")`
- `resolve_gallery_folder(config, folder)`: ลำดับการหาโฟลเดอร์คลังภาพคือ (1) `folder` ที่ระบุตรงๆ → (2) `config["default_export_folder"]` → (3) `<app_data_dir>/exports_output`
- โครงสร้างข้อมูลหลักคือ `@dataclass class ReceiptImageRecord` ซึ่งเก็บทั้งข้อมูลจากระบบไฟล์ (`file_path`, `filename`, `folder`, `rel_path`, `ext`, `size_bytes`, `modified_ts`, `modified_date_str`) และข้อมูลที่เติมจากฐานข้อมูล (`receipt_no`, `student_name`, `class_group`, `year_level`, `receipt_date`, `net_total_amount`, `status`, `is_linked`, `student_code`, `term_code`)

---

## 5.1 อัลกอริทึมสกัดเลขที่ใบเสร็จจากชื่อไฟล์ และ Multi-Tier Matching

ในการใช้งานจริงของงานการเงินวิทยาลัย ไฟล์รูปใบเสร็จในโฟลเดอร์อาจไม่ได้มาจากโปรแกรมนี้ทั้งหมด บางไฟล์อาจถูกตั้งชื่อใหม่โดยเจ้าหน้าที่ บางไฟล์อาจมีคำนำหน้า `Reprint_Receipt_` บางไฟล์ใช้ขีดล่าง `_` แทนเครื่องหมายทับ `/` (เพราะ Windows ห้ามใช้ `/` ในชื่อไฟล์) หรือมีเลขศูนย์นำหน้าไม่ตรงกัน เช่น ในฐานข้อมูลเป็น `RC-00125` แต่ชื่อไฟล์เป็น `RC125.jpg`

ระบบจึงออกแบบกลไกออกเป็น **2 ขั้นตอน**: (1) สกัดเลขที่ใบเสร็จจากชื่อไฟล์ และ (2) แตกกุญแจเทียบหลายระดับ (Multi-Tier Keys)

### 1. Regex Patterns ที่ใช้ในโมดูล

| ตัวแปร Regex | Pattern | หน้าที่ |
| :--- | :--- | :--- |
| `_RECEIPT_PREFIX_RE` | `r"(?:reprint[_\-\s]+)?receipt[_\-\s]+([^\s]+)"` (`IGNORECASE`) | จับชื่อไฟล์ที่ขึ้นต้นด้วย `Receipt_` หรือ `Reprint_Receipt_` |
| `_CODE_PREFIX_RE` | `r"\b((?:RCP\|RC\|REC\|INV)(?:[-_]?\d+)+)"` (`IGNORECASE`) | จับรหัสใบเสร็จมาตรฐาน เช่น `RCP-2569-0001`, `RC00125`, `INV2026_001` |
| `_LEADING_NUMERIC_RE` | `r"^(\d{4,}(?:-\d+)*)(?:[_\s]\|$)"` | จับชื่อไฟล์ที่ขึ้นต้นด้วยตัวเลขล้วนตั้งแต่ 4 หลักขึ้นไป เช่น `700605308_สมชาย.png` |
| `_DATE_STAMP_8_RE` | `r"^(?:19\|20\|25\|26)\d{6}$"` | กันไม่ให้เผลอดึงตัวเลขวันที่ 8 หลัก (เช่น `20261030` หรือ `25691030`) มาต่อเป็นส่วนหนึ่งของเลขที่ใบเสร็จ |
| `_SEP_NORMALIZE_RE` | `r"[/\\_\-\s.]+"` | ยุบตัวคั่นทุกชนิด (`/`, `\`, `_`, `-`, ช่องว่าง, `.`) ให้เป็น `-` ตัวเดียว |
| `_NON_DIGIT_DASH_RE` | `r"(?<!\d)-\|-(?!\d)"` | ลบเครื่องหมาย `-` ออก **เฉพาะจุดที่ไม่ได้อยู่ระหว่างตัวเลขสองตัว** |
| `_TRAILING_DIGITS_RE` | `r"^(.*?)(\d+)$"` | แยกส่วนหัวกับชุดตัวเลขท้ายสุดเพื่อตัดเลขศูนย์นำหน้า (Zero-unpad) |

### 2. ขั้นตอนการสกัดเลขที่ใบเสร็จ (`extract_receipt_no_from_filename`)

ฟังก์ชันจะตัดนามสกุลไฟล์ออกเหลือเฉพาะ `stem` แล้วไล่ตรวจ 3 ลำดับความสำคัญ:

1. **ลำดับที่ 1 — ตรวจ `_RECEIPT_PREFIX_RE`**: นำข้อความหลัง `Receipt_` มาแยกด้วย `_` เป็นลิสต์ `parts` แล้วพิจารณา `first = parts[0].strip("- ")`:
   - **Case A (Prefix ไม่มีตัวเลขเลย)**: เช่น `Receipt_RC_00125_สมชาย` หรือ `Receipt_RCP_2569_0001_สมชาย` หาก `parts[1]` เป็นตัวเลขล้วน จะเก็บ `[first, parts[1]]` แล้ววนดู `parts[2:]` เพิ่มเติมเฉพาะท่อนที่เป็นตัวเลขความยาว 2–6 หลักและไม่ตรงกับ `_DATE_STAMP_8_RE`
   - **Case B (Prefix มีทั้งอักษรและตัวเลขแต่ไม่มี `-`)**: เช่น `Receipt_INV2026_001_สมชาย` หาก `parts[1]` เป็นตัวเลข 2–6 หลักและไม่ใช่วันที่ 8 หลัก จะรวมเป็น `f"{first}_{parts[1]}"`
   - **กรณีทั่วไป**: คืนค่า `first` ทันที เช่น `Receipt_700605308_ปรันดา.png` → `700605308`
2. **ลำดับที่ 2 — ตรวจ `_CODE_PREFIX_RE`**: ใช้กับไฟล์ที่ไม่มีคำว่า `Receipt_` นำหน้า เช่น `scan_RCP-2569-0042.jpg` → `RCP-2569-0042`
3. **ลำดับที่ 3 — ตรวจ `_LEADING_NUMERIC_RE`**: ใช้กับไฟล์ที่ขึ้นต้นด้วยเลขรันยาว เช่น `700605308_สมชาย.png` → `700605308`

> **หมายเหตุเรื่องการตั้งชื่อไฟล์มาตรฐาน:** เมื่อโปรแกรมสร้างไฟล์เองจะเรียก `build_receipt_image_filename(receipt_no, student_name, ext=".png")` ซึ่งใช้ `sanitize_receipt_no_for_filename()` แปลงอักขระต้องห้าม (รวมถึง `/` และช่องว่าง) เป็น `-` เพื่อให้รูปแบบ `Receipt_{safe_no}_{safe_name}.png` (ชื่อนักศึกษาตัดไม่เกิน 40 ตัวอักษร) สามารถถูก `extract_receipt_no_from_filename()` แกะกลับคืนได้ 100% เสมอ

### 3. การ Normalize และสร้าง Match Keys หลายระดับ (`normalize_receipt_no` & `receipt_no_match_keys`)

`normalize_receipt_no()` จะแปลงตัวคั่นทั้งหมดเป็น `-` และแปลงเป็นตัวพิมพ์ใหญ่ (`.upper()`) จากนั้น `receipt_no_match_keys()` จะสร้างลิสต์ของกุญแจจาก **เข้มงวดที่สุด → ยืดหยุ่นที่สุด**:

- **Index 0 (Exact Normalized)**: รูปมาตรฐานตรงๆ เช่น `RCP-2569-0001`, `RC-00125`
- **Index 1 (Compact Form)**: ใช้ `_NON_DIGIT_DASH_RE.sub("", norm)` ลบ `-` ที่ติดกับตัวอักษรออก แต่ **คง `-` ระหว่างตัวเลขไว้** เพื่อป้องกันการชนกันของเลขต่างชุด
  - ตัวอย่าง: `RC-00125` → `RC00125` (จับคู่กับ `RC00125` ได้)
  - ตัวอย่างสำคัญ: `2569-01` **ไม่กลายเป็น** `256901` จึงไม่ชนกับ `256-901` หรือ `2569-10`
- **Index 2+ (Zero-Unpadded)**: ตัดเลขศูนย์นำหน้าออกจากตัวเลขชุดท้าย (`_TRAILING_DIGITS_RE`) และจากทุกท่อนตัวเลข (`re.sub(r"\d+", lambda m: str(int(m.group(0))), norm)`) พร้อมสร้างรูป Compact ของแต่ละแบบด้วย
  - ตัวอย่าง: `RC-00125` → `RC-125`, `RC125`
  - ตัวอย่าง: `0069-0001` → `0069-1`, `69-1`

### 4. การให้คะแนนคุณภาพการจับคู่ (`_match_tier` และ `find_matching_records`)

```mermaid
flowchart TD
    A["Input: ชื่อไฟล์ภาพ / เลขที่ใบเสร็จเป้าหมาย"] --> B["extract_receipt_no_from_filename(filename)"]
    B --> C{"ตรงกับ realpath ของ file_path?"}
    C -- "ใช่" --> T_M1["Rank Tier -1 (Exact File Path)"]
    C -- "ไม่ใช่" --> D{"raw_a.casefold() == raw_b.casefold()?"}
    D -- "ใช่" --> T0["Tier 0 (Exact String Match)"]
    D -- "ไม่ใช่" --> E["สร้าง receipt_no_match_keys() ของทั้งคู่"]
    E --> F{"มี key ร่วมกันหรือไม่?"}
    F -- "มี" --> T1["Tier = 1 + max(idx_a, idx_b) (เลือกค่าน้อยสุด)"]
    F -- "ไม่มี" --> G{"stem_norm มี -norm_target- (len >= 3)?"}
    G -- "มี" --> T10["Tier 10 (Bounded Stem Token Fallback)"]
    G -- "ไม่มี" --> NONE["ไม่ตรงกัน (None)"]
    T_M1 --> SORT["จัดเรียง: (tier ASC, modified_ts DESC, filename ASC)"]
    T0 --> SORT
    T1 --> SORT
    T10 --> SORT
```

สูตร `tier = 1 + max(idx_a, idx_b)` ใน `_match_tier(a, b)` ทำให้คู่ที่ตรงกันในระดับเข้มงวดกว่าชนะเสมอ และหาก Tier เท่ากัน `find_matching_records()` จะใช้ `-rec.modified_ts` เพื่อเลือก **ไฟล์ที่ใหม่ที่สุด** เป็นอันดับแรก

### ตัวอย่างเคสจริงของการสกัดและจับคู่

| ชื่อไฟล์ในโฟลเดอร์ | ผลจาก `extract_receipt_no_from_filename` | เลขที่ใบเสร็จใน DB | ผลการจับคู่ & Tier |
| :--- | :--- | :--- | :--- |
| `Receipt_700605308_ปรันดา.png` | `700605308` | `700605308` | ตรงกัน (Tier `0`) |
| `Reprint_Receipt_RCP_2569_0001_สมชาย.png` | `RCP_2569_0001` | `RCP/2569/0001` | ตรงกันผ่าน Normalized `RCP-2569-0001` (Tier `1`) |
| `Receipt_RC00125.jpg` | `RC00125` | `RC-00125` | ตรงกันผ่าน Compact `RC00125` (Tier `2`) |
| `scan_RC-125_20261030.jpg` | `RC-125` | `RC-00125` | ตรงกันผ่าน Zero-Unpadded `RC-125` (Tier `3`) |
| `Receipt_7006_0042.png` | `7006` (หรือแยกท่อน) | `7006/0042` | ตรงกันผ่าน Bounded Stem Token `-7006-0042-` (Tier `10`) |
| `Receipt_INV2026_001_20261030.png` | `INV2026_001` (ข้ามวันที่ `20261030`) | `INV2026-001` | ตรงกันผ่าน Normalized `INV2026-001` (Tier `1`) |

> **ข้อควรรู้เมื่อจะแก้โค้ด (Reverse Engineering Notes):**
> - ห้ามเปลี่ยน `_NON_DIGIT_DASH_RE` เป็นการลบ `-` ทั้งหมด เพราะจะทำให้ `2569-01` กลายเป็น `256901` ซึ่งอาจชนกับเลขรันอื่นโดยไม่ตั้งใจ
> - ขีดจำกัดความยาวใน `_DATE_STAMP_8_RE` ครอบคลุมปี ค.ศ. `19xx`/`20xx` และ พ.ศ. `25xx`/`26xx` หากอนาคตมีการตั้งชื่อไฟล์ที่แนบ timestamp 14 หลัก (`YYYYMMDDHHMMSS`) โค้ดยังคงกันไว้ได้เพราะเงื่อนไข `2 <= len(nxt) <= 6` จะตัดท่อนที่ยาวเกิน 6 หลักทิ้งอยู่แล้ว

---

## 5.2 การสแกนโฟลเดอร์ การทำ Cache และ Fast Folder Signature

เครื่องคอมพิวเตอร์ในห้องการเงินของวิทยาลัยจำนวนมากเป็น PC รุ่นเก่าที่ใช้ HDD การเปิดไฟล์ภาพทุกไฟล์ด้วย `PIL.Image.open()` เพื่อเช็คขนาดหรือตรวจสอบรูปภาพในโฟลเดอร์ที่มีใบเสร็จหลายพันใบจะทำให้หน้าจอค้างทันที `core/receipt_gallery.py` จึงออกแบบระบบสแกนแบบ **Zero PIL Opens, Zero DB Queries** สำหรับการเช็คสถานะลิงก์รูปภาพ

### 1. Fast Folder Signature (`compute_gallery_folder_signature`)

แทนที่จะอ่านเนื้อหาไฟล์ ฟังก์ชันนี้ใช้ `os.scandir(path)` (ซึ่งอ่าน `stat` จาก directory entry ของ Windows ได้เร็วมาก) พร้อม `follow_symlinks=False` เพื่อป้องกัน symlink loop และคืนค่า 5-tuple:

```python
(root_real, bool(recursive), count, max_mtime, total_size)
```

Signature นี้ตรวจจับการเปลี่ยนแปลงได้ครบทั้ง 4 กรณี:
- **เพิ่มไฟล์ / ลบไฟล์**: `count` และ `total_size` เปลี่ยน
- **แก้ไขทับไฟล์เดิม (In-place Overwrite)**: `max_mtime` (และมักรวมถึง `total_size`) เปลี่ยน
- **เปลี่ยนชื่อไฟล์**: หากเปลี่ยนผ่านฟังก์ชันของโมดูล `_GALLERY_CACHE_VERSION` จะถูกเพิ่มค่าทันที

### 2. โครงสร้าง `_FOLDER_SCAN_CACHE` และ `_GALLERY_CACHE_VERSION`

- `_GALLERY_CACHE_VERSION: int = 0` — ตัวนับเวอร์ชันระดับโมดูล ทุกฟังก์ชันที่เปลี่ยนแปลงไฟล์ (`ensure_receipt_image`, `sync_batch_receipt_images`, `copy/move/rename/delete/migrate`) จะเรียก `_bump_gallery_cache_version()` ซึ่งเพิ่มค่าเวอร์ชัน +1 และล้าง `_FOLDER_SCAN_CACHE.clear()` ทันที
- `_FOLDER_SCAN_CACHE` — Dict ที่มี Key คือ `(root_real, bool(recursive))` และ Value คือ `(full_sig, entries)`:
  - `full_sig = (*sig, _GALLERY_CACHE_VERSION)` (6-tuple)
  - `entries` คือลิสต์ของ `(file_path, filename, modified_ts, extracted_receipt_no, normalized_stem)` เรียงจากใหม่ไปเก่า (`reverse=True`)
  - จำกัดขนาด Cache ไว้ไม่เกิน **16 โฟลเดอร์** (`if len(_FOLDER_SCAN_CACHE) > 16: _FOLDER_SCAN_CACHE.clear()`) เพื่อไม่ให้กิน RAM เรื่อยๆ เมื่อผู้ใช้สลับดูหลายโฟลเดอร์

### 3. การใช้งานจริงใน 2 โหมดความเร็ว

| ฟังก์ชัน | ใช้ Cache? | เปิด PIL? | ยิง SQLite? | ใช้เมื่อไร |
| :--- | :---: | :---: | :---: | :--- |
| `_get_lightweight_folder_entries()` | ใช้ `_FOLDER_SCAN_CACHE` | ไม่ | ไม่ | งานภายในสำหรับสร้างดัชนีเร็ว |
| `get_linked_receipt_image_map()` | ใช้ (ผ่านฟังก์ชันบน) | ไม่ | ไม่ | ตารางประวัติใบเสร็จที่ต้องเช็คว่าแถวไหน "มีรูปแล้ว" แบบ O(1) |
| `find_best_receipt_image()` | ใช้ (เมื่อไม่ส่ง `records`) | ไม่ | ไม่ | หารูปล่าสุดของใบเสร็จ 1 ใบ |
| `scan_receipt_images()` | ไม่ (สแกนสดผ่าน `_iter_image_files`) | ไม่ | ยิงแบบ Bulk | หน้าคลังรูปภาพ (Receipt Gallery) ที่ต้องแสดง metadata ครบทุกคอลัมน์ |

นอกจากนี้ยังมีฟังก์ชันช่วยกรองในหน่วยความจำ ได้แก่ `get_gallery_filter_options(records)` (ดึงรายชื่อ `class_groups` และ `year_levels` ที่ไม่ซ้ำสำหรับ dropdown) และ `filter_receipt_images(records, query, class_group, year_level, date_str)` ซึ่งค้นหาข้อความข้าม 8 ฟิลด์พร้อมกัน (`receipt_no`, `student_name`, `student_code`, `class_group`, `year_level`, `receipt_date`, `filename`, `rel_path`)

> **ข้อควรรู้เมื่อจะแก้โค้ด:**
> - หากผู้ใช้เปลี่ยนชื่อไฟล์ภาพจาก Windows Explorer โดยตรง (ไม่ได้ผ่านแอป) และขนาดไฟล์ + `mtime` ไม่เปลี่ยน `compute_gallery_folder_signature` อาจได้ค่าเดิมจนกว่าจะมีไฟล์อื่นเพิ่ม/แก้ หรือผู้ใช้กดรีเฟรชหน้า Gallery (ซึ่งเรียก `scan_receipt_images()` แบบสแกนสดไม่ผ่าน `_FOLDER_SCAN_CACHE`)

---

## 5.3 การซิงค์และสร้างรูปใบเสร็จอัตโนมัติ (Auto-Sync & DB Enrichment)

เพื่อให้ผู้ใช้เปิดดูรูปใบเสร็จได้ทันทีจากหน้าประวัติหรือคลังรูป โดยไม่ต้องกด Export รูปแยกทีละใบ ระบบจึงมี Pipeline สร้างและอัปเดต PNG อัตโนมัติในจุดสำคัญ (ออกใบเสร็จใหม่, พิมพ์ซ้ำ, ยกเลิกใบเสร็จ VOID, และออกใบเสร็จยกห้อง)

### 1. `ensure_receipt_image()` — แกนกลางของการสร้าง/รีเจนเนอเรต PNG

```mermaid
sequenceDiagram
    participant Caller as "POS / Reprint / Void"
    participant RG as "ensure_receipt_image()"
    participant DB as "DatabaseManager"
    participant IMG as "exporters.image_exporter"
    participant FS as "Filesystem & Cache"

    Caller->>RG: "ensure_receipt_image(receipt_no, force_regenerate)"
    RG->>RG: "find_best_receipt_image(clean_no)"
    alt "พบไฟล์เดิม และ force_regenerate == False"
        RG-->>Caller: "(existing_path, False)"
    else "ไม่พบ หรือ force_regenerate == True"
        opt "ไม่ได้ส่ง receipt_data มา"
            RG->>DB: "_resolve_db_receipt(db, clean_no)"
        end
        RG->>FS: "ตรวจ path เดิม (.png) ผ่าน _resolve_within_root & อ่าน prev_mtime"
        RG->>IMG: "render_receipt_to_image(data, out_path, config)"
        IMG-->>RG: "saved_path (Atomic Write)"
        opt "new_mtime <= prev_mtime"
            RG->>FS: "os.utime(saved_path, prev_mtime + 0.05)"
        end
        RG->>FS: "_bump_gallery_cache_version()"
        RG-->>Caller: "(saved_path, True)"
    end
```

จุดออกแบบที่สำคัญมาก 3 จุดใน `ensure_receipt_image()`:
1. **In-Place Reuse เมื่อ Regenerate**: ถ้ามีไฟล์เดิมที่เป็น `.png` และอยู่ใน `target_folder` (ตรวจด้วย `_resolve_within_root`) จะเขียนทับไฟล์เดิมแทนการสร้างชื่อใหม่ เพื่อไม่ให้เกิดไฟล์เก่าค้างซ้ำซ้อน (เช่น รูปก่อน VOID กับรูปหลัง VOID)
2. **การ Bump `mtime` (+0.05 วินาที)**: บน Windows หรือระบบไฟล์ที่ความละเอียดของ timestamp หยาบ การเรนเดอร์ภาพใหม่ภายในเสี้ยววินาทีอาจได้ `new_mtime <= prev_mtime` โค้ดจึงบังคับ `os.utime(saved_path, (prev_mtime + 0.05, prev_mtime + 0.05))` เพื่อให้ Signature Cache และอัลกอริทึมเลือกรูปใหม่ล่าสุดเห็นว่าไฟล์นี้ใหม่กว่าเสมอ
3. **Lazy Import**: `from exporters.image_exporter import render_receipt_to_image` ถูก import ภายในฟังก์ชันเพื่อหลีกเลี่ยง Circular Import และไม่บังคับโหลด Pillow จนกว่าจะมีการสร้างรูปจริง

### 2. `sync_receipt_image()` และ `sync_batch_receipt_images()`

- **`sync_receipt_image(..., overwrite=True, raise_on_error=False)`**: Wrapper แบบบรรทัดเดียวสำหรับจุด POS / Reprint / Void จุดสำคัญคือ `raise_on_error=False` เป็นค่าเริ่มต้น เพื่อรับประกันว่า **ต่อให้การสร้างรูป PNG ล้มเหลว (เช่น ดิสก์เต็มหรือสิทธิ์เขียนโฟลเดอร์ไม่พอ) การออกใบเสร็จหรือการยกเลิกใบเสร็จในฐานข้อมูลจะไม่พังตาม**
- **`sync_batch_receipt_images(db, config, receipts, folder=None, overwrite=False)`**: ออกแบบมาสำหรับการออกใบเสร็จยกห้อง (Batch Classroom)
  - เรียก `get_linked_receipt_image_map()` **ครั้งเดียวก่อนเข้าลูป** เพื่อเช็คไฟล์ที่มีอยู่แล้วแบบ $O(1)$
  - รับได้ทั้งลิสต์ของ `dict` ใบเสร็จ หรือลิสต์ของ `receipt_no` (string)
  - ได้ประโยชน์จาก Font Cache และ Garuda Cache ใน `exporters/image_exporter.py` ที่ค้างอยู่ในหน่วยความจำตลอดลูป
  - เรียก `_bump_gallery_cache_version()` เพียงครั้งเดียวหลังจบลูป (หาก `generated > 0`) และคืนสรุปผล `{"generated", "existing", "failed", "paths", "errors"}`

### 3. การ Enrich Metadata จากฐานข้อมูล (`_enrich_records_from_db`)

เมื่อ `scan_receipt_images()` สแกนไฟล์เสร็จ จะเรียก `_enrich_records_from_db(db, records)` เพื่อเติมข้อมูลนักศึกษา ยอดเงิน และสถานะลงใน `ReceiptImageRecord` โดยมีกลยุทธ์ 2 ขั้นเพื่อความเร็ว:
1. **Stage 1 (Bulk Exact Query)**: รวบรวม `unique_nos` ที่ไม่ซ้ำแล้วแบ่งยิง `SELECT ... FROM receipts WHERE receipt_no IN (?, ...)` ทีละ **500 รายการ (`batch_size = 500`)** เพื่อไม่ให้เกินลิมิต parameter ของ SQLite
2. **Stage 2 (Normalized Fallback — ทำงานเฉพาะเมื่อมี `unmatched`)**: ดึงทุกแถวจาก `receipts` มาสร้าง `key_index` (เก็บ Tier ที่ดีที่สุดของแต่ละ key) และ `norm_rows` แล้วจับคู่ให้ไฟล์ที่ยังไม่แมตช์ ถ้ายังไม่เจออีกจะทำ **Bounded Stem Substring Match** (`f"-{db_norm}-" in f"-{stem_norm}-"` โดยต้องยาว `>= 4` ตัวอักษร และเลือกตัวที่ยาวที่สุด) เมื่อพบแล้วจะเรียก `_apply_db_metadata()` ซึ่งตั้ง `rec.is_linked = True` และอัปเดต `rec.receipt_no` ให้ตรงกับค่าจริงใน DB

> **ข้อควรรู้เมื่อจะแก้โค้ด:**
> - สังเกตว่า `sync_batch_receipt_images()` ไม่ได้ทำ `mtime` bump เหมือน `ensure_receipt_image()` แต่เรียก `_bump_gallery_cache_version()` ตอนท้าย หากมีการเรียก `sync_batch_receipt_images(..., overwrite=True)` ภายในเสี้ยววินาทีเดียวกับการสร้างไฟล์เดิม ควรระวังเรื่อง `mtime` บน filesystem ที่ละเอียดต่ำ

---

## 5.4 การจัดการไฟล์อย่างปลอดภัย (Safe File Operations & Security Guards)

ทุกการกระทำกับไฟล์ในคลังภาพต้องผ่านเกราะป้องกัน 2 ชั้น เพื่อไม่ให้เกิดการลบไฟล์ระบบ การเขียนทับไฟล์โดยไม่ตั้งใจ หรือช่องโหว่ Path Traversal (`../../Windows/...`)

### 1. Path Traversal Guard (`_resolve_within_root`)

```python
real_path = os.path.realpath(path)
real_root = os.path.realpath(allowed_root)
common = os.path.commonpath([real_root, real_path])
if common != real_root:
    raise ValueError(f"Path traversal detected: {path} is outside allowed root {allowed_root}")
```

เหตุผลที่ใช้ `os.path.realpath` + `os.path.commonpath` แทนการเช็ค `startswith()`:
- `realpath()` คลี่ `..` และ Symlink/Junction บน Windows ออกทั้งหมดก่อนตรวจ
- `commonpath()` เทียบในระดับ path segment จริงๆ จึงไม่โดนหลอกด้วยชื่อโฟลเดอร์คล้ายกัน เช่น `C:\exports_evil` กับ `C:\exports`
- ดักจับ `ValueError` กรณีไฟล์อยู่คนละไดรฟ์บน Windows (เช่น `C:\` vs `D:\`) แล้วแปลงเป็นข้อความ `Path traversal detected` อย่างชัดเจน

### 2. การแก้ชื่อซ้ำอัตโนมัติ (`_resolve_unique_dest_path`)

เมื่อ `overwrite=False` และไฟล์ปลายทางมีอยู่แล้ว ฟังก์ชันจะวนต่อท้าย `_1`, `_2`, `_3`, ... ก่อนนามสกุลไฟล์ (เช่น `Receipt_001.png` → `Receipt_001_1.png`) จนกว่าจะเจอชื่อที่ว่าง

### 3. สรุปฟังก์ชันจัดการไฟล์ทั้ง 5 ตัว

| ฟังก์ชัน | ใช้ `_resolve_within_root`? | พฤติกรรมสำคัญและจุดป้องกัน |
| :--- | :---: | :--- |
| `copy_receipt_image(src_path, dest_path, overwrite=False)` | ไม่ (ใช้คัดลอกออกนอกคลังได้ เช่น Save As ไป Desktop) | รองรับกรณี `dest_path` เป็นโฟลเดอร์, กรณี `src_real == dest_real` (ถ้า `overwrite=True` คืน path เดิม, ถ้า `False` สร้าง `_1`), ใช้ `shutil.copy2` เพื่อรักษา metadata |
| `move_receipt_image(src_path, dest_dir, overwrite=False, allowed_root=None)` | ใช่ (ทั้ง `src_path` และ `dest_dir`) | ตรวจว่า `dest_dir` ไม่ใช่ไฟล์, ถ้าปลายทางตรงกับต้นทางคืน `src_real` ทันที, หาก `overwrite=True` ลบไฟล์เดิมก่อน `shutil.move` |
| `rename_receipt_image(src_path, new_stem, allowed_root=None)` | ใช่ | ล้างอักขระต้องห้ามด้วย `_INVALID_FILENAME_CHARS_RE`, ปฏิเสธชื่อว่างหรือ `.` / `..`, คงนามสกุลไฟล์เดิมไว้เสมอ, ใช้ `os.replace()` แบบ atomic และไม่ทับไฟล์อื่น (`overwrite=False`) |
| `delete_receipt_image(file_path, allowed_root=None)` | ใช่ | ตรวจว่าเป็นไฟล์จริง (`os.path.isfile`) และ **ปฏิเสธการลบทันทีหากนามสกุลไม่อยู่ใน `SUPPORTED_IMAGE_EXTS`** (กันเผลอลบ `.db` หรือ `.json` ในโฟลเดอร์เดียวกัน) |
| `migrate_receipt_folder(src_dir, dest_dir, move_files=False)` | ผ่าน `move_receipt_image` / `copy_receipt_image` | ย้ายหรือคัดลอกเฉพาะไฟล์ภาพระดับบนสุด (`os.scandir` แบบไม่ recursive) โดยบังคับ `overwrite=False` เสมอ คืน `{"processed", "skipped", "errors"}` |

> **ข้อควรรู้เมื่อจะแก้โค้ด:**
> - ทุกฟังก์ชันในกลุ่มนี้จะเรียก `_bump_gallery_cache_version()` หลังทำงานสำเร็จ หากเพิ่มฟังก์ชันแก้ไขไฟล์ใหม่ในอนาคต **ต้องไม่ลืมเรียก `_bump_gallery_cache_version()`** มิฉะนั้น UI จะยังเห็น Cache เก่า
> - `migrate_receipt_folder()` ทำงานเฉพาะไฟล์ในระดับแรกของ `src_dir` (ไม่ลงโฟลเดอร์ย่อย) หากต้องการย้ายคลังที่มีโฟลเดอร์ย่อยตามปี/ห้องเรียน ต้องปรับให้ใช้ `_iter_image_files(..., recursive=True)` พร้อมรักษาโครงสร้าง `rel_path`

---

> **นำทาง:** [← บทที่ 04: ฐานข้อมูลและโดเมน](./04_database_and_domain.md) | [สารบัญหลัก](./README.md) | [บทที่ 06: ระบบส่งออกเอกสารและ Webhook →](./06_exporters_and_webhook.md)
