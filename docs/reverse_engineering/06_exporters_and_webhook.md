# บทที่ 06: ระบบส่งออกเอกสารและ Webhook (`exporters/*.py`)

> **นำทาง:** [← บทที่ 05: ระบบคลังรูปใบเสร็จ](./05_receipt_gallery.md) | [สารบัญหลัก](./README.md) | [บทที่ 07a: สถาปัตยกรรม UI และคอมโพเนนต์ →](./07a_ui_architecture_and_components.md)

โฟลเดอร์ `exporters/` คือชั้น **Output & Integration Layer** ของระบบ CollegeFinanceGodApp รับผิดชอบการแปลงข้อมูลใบเสร็จ บัตรลงทะเบียนรายวิชา (อศท.28) รายงานปิดยอดประจำวัน และรายงานสถิติการเงิน ออกเป็น 4 รูปแบบไฟล์ (PDF, Word DOCX, PNG Image, Excel XLSX) รวมถึงการยิงแจ้งเตือนแบบ Real-time ผ่าน Webhook

### ภาพรวมสถาปัตยกรรมของ `exporters/`

```mermaid
classDiagram
    class BaseFinanceExporter {
        <<abstract>>
        +str save_path
        +str college_name
        +export(data, metadata)* str
    }
    class PdfReceiptExporter {
        +export(data, metadata) str
        +export_batch(receipts_list, metadata) str
    }
    class PdfStatementExporter {
        <<alias>>
    }
    class DocxReceiptExporter {
        +export(data, metadata) str
        +export_batch(receipts_list, metadata) str
    }
    class ReceiptImageExporter {
        +export(data, metadata) str
    }
    class ExcelFinanceExporter {
        +export(data, metadata) str
        +export_dashboard(analytics, metadata) str
    }
    class FinanceWebhookDispatcher {
        +str webhook_url
        +bool enabled
        +float alert_threshold
        +notify_event_async(...) Thread
    }

    BaseFinanceExporter <|-- PdfReceiptExporter
    PdfReceiptExporter <|-- PdfStatementExporter
    BaseFinanceExporter <|-- DocxReceiptExporter
    BaseFinanceExporter <|-- ReceiptImageExporter
    BaseFinanceExporter <|-- ExcelFinanceExporter
```

### ตารางเปรียบเทียบ Exporter ทั้ง 4 รูปแบบ

| คุณสมบัติ | PDF (`pdf_exporter.py`) | Word DOCX (`docx_exporter.py`) | PNG (`image_exporter.py`) | Excel (`excel_exporter.py`) |
| :--- | :--- | :--- | :--- | :--- |
| **ไลบรารีหลัก** | `fpdf2` | `python-docx` + OOXML | `Pillow` (PIL) | `openpyxl` |
| **ประเภทเอกสารที่รองรับ** | ใบเสร็จ, อศท.28, ปิดยอดประจำวัน | ใบเสร็จ, อศท.28, ปิดยอดประจำวัน | ใบเสร็จรับเงิน (1 ใบ/ไฟล์) | บัญชีแยกประเภท/นักศึกษา/งบประมาณ, Dashboard |
| **รองรับ `CLASSIC` vs `MODERN`** | ใบเสร็จ + อศท.28 | ใบเสร็จ + อศท.28 | ใบเสร็จ | ไม่ใช้ (ใช้ธีมตารางมาตรฐาน) |
| **Batch / High-Volume** | `export_batch()` หลายหน้าใน 1 PDF | `export_batch()` คั่นด้วย Page Break | เรียกผ่าน `sync_batch_receipt_images()` | ออโต้ `write_only=True` เมื่อเกิน 5,000 แถว |
| **ตราประทับ VOIDED** | ข้อความสีแดงกลางหน้า | ข้อความสีแดง (เฉพาะ `MODERN`) | ตราประทับเอียง 18° กึ่งโปร่งแสง + ข้อความ | สีแดง + สถานะ `"ยกเลิกแล้ว"` |
| **จุดเด่นเฉพาะตัว** | พิกัด `mm` แม่นยำพร้อมพิมพ์กระดาษ A4 | แก้ไขต่อใน MS Word ได้ | Atomic Write (`mkstemp` + `os.replace`) + แคชฟอนต์/ครุฑ | แยกหลายชีต + ฟอร์แมตเงิน `฿#,##0.00` |

### ตารางเปรียบเทียบเทมเพลต `CLASSIC` vs `MODERN` (สำหรับใบเสร็จและ อศท.28)

| องค์ประกอบ | `CLASSIC` (แบบฟอร์มราชการเดิมตาม `EXofBill`) | `MODERN` (รูปแบบทันสมัย V2) |
| :--- | :--- | :--- |
| **โทนสี** | ขาว-ดำล้วน `(0, 0, 0)` | Deep Navy `#0F172A`, Slate `#1E293B`–`#64748B`, พื้นหลังการ์ด `#F8FAFC` |
| **ส่วนหัวเอกสาร** | 2 คอลัมน์เรียบ ไม่มีกรอบ + ตราครุฑกลางหน้า | แถบ Accent Bar ด้านบน + กล่อง Meta Card ขวาพร้อมแถบซ้ายสี Navy |
| **ข้อมูลนักศึกษา** | บรรทัดข้อความต่อเนื่องใต้ส่วนหัว | กล่อง Student Info Card มีเส้นแบ่งตารางและแถบเน้นด้านซ้าย |
| **ตารางรายการ** | เส้นขีดแนวนอนหัว-ท้าย ไม่มีเส้นแนวตั้ง | หัวตารางพื้น Navy ตัวอักษรขาว + แถวสลับสี (Zebra Striping) + กรอบตารางเต็มความสูง |
| **แถบยอดรวม** | ขีดเส้นบน-ล่าง (`Y=252mm`) | กล่องพื้น `#F1F5F9` ขอบ Navy หนา (`Y=250mm`) |
| **ส่วนท้ายและลายเซ็น** | ข้อความเรียบไม่มีกรอบ | มีกล่องลายเซ็นพื้น `#F8FAFC` และรหัสอ้างอิง `REF: {rcp_no} • {college}` มุมซ้ายล่าง |

---

## 6.1 Base Layer & Field Normalization (`exporters/base.py`)

ไฟล์ `exporters/base.py` (145 บรรทัด) ทำหน้าที่เป็น **Single Source of Truth** สำหรับการแปลงข้อมูลให้สะอาดและมีชื่อฟิลด์ตรงกันก่อนส่งเข้า PDF, DOCX และ PNG เพราะข้อมูลใบเสร็จอาจมาจากหลายแหล่ง (dict ที่เพิ่งสร้างจาก POS สดๆ vs แถว snapshot จาก SQLite vs ข้อมูลเก่าในเทสต์)

### 1. Type-Safe Coercion Helpers
- `safe_float(val, default=0.0)`: แปลงค่าเป็น `float` อย่างปลอดภัย รองรับ `None`, `""`, และค่าที่แปลงไม่ได้
- `safe_int(val, default=0)`: ใช้ `int(float(val))` เพื่อให้แปลงสตริงที่มีทศนิยมอย่าง `"100.0"` ได้โดยไม่เกิด `ValueError`
- `safe_str(val, default="")`: แปลงเป็น `str` แล้ว `.strip()` ทันที

### 2. ฟังก์ชัน Normalize เฉพาะโดเมน
- **`clean_signer_name(raw_name)`**: ใช้ Regex `r"\s*\(.*?\)\s*$"` ตัดแท็กบทบาทในวงเล็บท้ายชื่อผู้รับเงิน เช่น `"นางสมใจ รักเรียน (เจ้าหน้าที่การเงิน)"` → `"นางสมใจ รักเรียน"` หากว่างให้คืน `"เจ้าหน้าที่การเงิน"`
- **`resolve_faculty_and_major(data)`**: ไล่หาคณะจาก `faculty` → `snapshot_department` → `snapshot_faculty` (ค่าเริ่มต้น `"พาณิชยกรรม/บริหารธุรกิจ"`) และสาขาจาก `major` → `snapshot_major` (ค่าเริ่มต้น `"เทคโนโลยีธุรกิจดิจิทัล"`)
- **`normalize_receipt_items(data)`**: ดึง `data.get("items")` หากไม่มีรายการจะสร้างรายการจำลอง 1 แถวจาก `title` (หรือ `"ชำระค่าธรรมเนียมการศึกษา"`) และยอด `net_total_amount` / `amount` เพื่อให้ตารางใบเสร็จไม่เคยว่างเปล่า
- **`extract_common_receipt_fields(data, meta=None, college_name="")`**: รวมศูนย์การดึง 16 ฟิลด์หลักของใบเสร็จ ได้แก่ `college`, `rcp_no`, `rcp_date_th` (ผ่าน `format_receipt_date_thai`), `term_code`, `stu_name`, `stu_code`, `cls_grp`, `faculty_name`, `major_name`, `position`, `raw_status`, `net_val`, `baht_txt` (คำนวณผ่าน `thai_baht_text` หากไม่มีใน DB), `items`, `remark`, `void_reason`, `voided_at`

### 3. `BaseFinanceExporter(ABC)`
คลาสแม่แบบที่บังคับให้ทุก Exporter รับ `(save_path, college_name="วิทยาลัยอาชีวศึกษาสุพรรณบุรี")` โดยตรวจสอบว่า `save_path` ต้องไม่เป็นค่าว่าง และบังคับให้ลูกคลาส implement เมธอด `export(self, data, metadata=None) -> str`

> **ข้อควรรู้เมื่อจะแก้โค้ด:**
> - หากต้องการเพิ่มฟิลด์ใหม่บนใบเสร็จ (เช่น เลขที่อ้างอิง PromptPay หรือช่องทางชำระเงิน) ให้เพิ่มที่ `extract_common_receipt_fields()` ใน `exporters/base.py` เป็นจุดแรก เพื่อให้ PDF, DOCX และ PNG ได้ค่าที่ normalize ตรงกันทั้งหมด

---

## 6.2 PDF Exporter (`exporters/pdf_exporter.py`)

ไฟล์ `exporters/pdf_exporter.py` (1,338 บรรทัด) ใช้ `fpdf2` ในหน่วยมิลลิเมตร (`FPDF(orientation="P", unit="mm", format="A4")`, ขอบกระดาษ `left=15, top=12, right=15`) โดยห่อหุ้มด้วย `warnings.catch_warnings()` เพื่อปิดคำเตือนเรื่อง font subsetting ของ `fpdf2`

### 1. การโหลดฟอนต์ไทย TH Sarabun (`_setup_thai_sarabun_fonts`)
ระบบค้นหาคู่ไฟล์ฟอนต์ (Regular + Bold) ตามลำดับ 3 แหล่งรวม 6 คู่:
1. ฟอนต์ที่แถมมากับแอป: `<base_dir>/data/fonts/THSarabunNew.ttf` และ `THSarabun.ttf`
2. ฟอนต์ระดับผู้ใช้ Windows: `%LOCALAPPDATA%\Microsoft\Windows\Fonts\`
3. ฟอนต์ระดับระบบ Windows: `C:\Windows\Fonts\`
4. **Fallback 1**: `tahoma.ttf` + `tahomabd.ttf`
5. **Fallback 2**: `Helvetica` (กรณีไม่มีฟอนต์ไทยเลย)

จุดสำคัญที่ควรสังเกตคือตัวแปร `is_sarabun = (font_family == "THSarabun")` เพราะฟอนต์ TH Sarabun มีขนาดความสูงตัวอักษร (x-height) เล็กกว่า Tahoma/Helvetica ประมาณ 30% โค้ดจึงตั้งขนาดฟอนต์แยกกันทุกจุด เช่น `sz_title = 20 if is_sarabun else 14.5`, `sz_body = 15.5 if is_sarabun else 11`

### 2. การ Routed ประเภทเอกสารใน `export()` และ `export_batch()`
- อ่าน `report_type` (`"RECEIPT"`, `"COURSE_REGISTRATION"`, `"DAILY_CLOSING"`)
- อ่านสไตล์จาก `data["template_style"]` → `meta["bill_template_style"]` → `load_config()["bill_template_style"]` (ค่าเริ่มต้น `"CLASSIC"`) แล้วผ่าน `normalize_template_style()`
- สำหรับ `RECEIPT` และ `COURSE_REGISTRATION` จะตั้ง `set_auto_page_break(auto=False)` เพราะจัดวางพิกัดแบบ **Fixed A4 Layout** (เช่น แถบยอดรวมถูกตรึงไว้ที่ `Y=252mm` ใน CLASSIC และ `Y=250mm` ใน MODERN ให้ชิดขอบล่างกระดาษ A4 เหมือนแบบฟอร์มจริง)
- สำหรับ `DAILY_CLOSING` จะเปิด `set_auto_page_break(auto=True, margin=14)` เพื่อรองรับรายการช่องทางชำระและหมวดค่าธรรมเนียมที่อาจยาวเกิน 1 หน้า

### 3. รายละเอียดเอกสารทั้ง 3 ประเภทใน `PdfReceiptExporter`
1. **ใบเสร็จรับเงิน (`_render_official_ex_bill` / `_render_official_ex_bill_modern`)**:
   - วาดตราครุฑจาก `get_garuda_emblem_path()` ที่ `x=92.5, w=25.0`
   - ป้องกันข้อความรายการล้นไปทับคอลัมน์จำนวนเงินด้วยการตัดข้อความเมื่อ `len(iname_display) > 65` เป็น `[:62] + "..."`
   - หาก `quantity > 1.0` จะแสดงรายละเอียดต่อท้ายเป็น `f"{iname} ({qty:,.0f} หน่วย x {uprice:,.2f})"`
   - หาก `raw_status == "VOIDED"` จะพิมพ์ข้อความสีแดง `(185, 28, 28)` กลางหน้ากระดาษ
2. **บัตรลงทะเบียนรายวิชา อศท.28 (`_render_course_registration_card` / `_render_course_registration_card_modern`)**:
   - ส่วนบนซ้าย: ข้อมูล **บมจ. ธนาคารกรุงไทย** เลขที่บัญชี `bank_account` + `Code` + ข้อความ `"*************รับเฉพาะเงินสด*************"`
   - ส่วนบนขวา: กล่องมุมขวาบน `[ อศท.28 ]` พร้อมข้อมูลนักศึกษา
   - ตารางรายวิชา **15 แถว 6 คอลัมน์** (`ลำดับที่ 14mm`, `รหัสวิชา 28mm`, `ชื่อวิชา 96mm`, `ท. 14mm`, `ป. 14mm`, `นก. 14mm` รวม 180mm) พร้อมแถวรวมหน่วยกิต/ชั่วโมง
   - ตารางค่าธรรมเนียมการศึกษา (หากไม่ส่ง `fee_items`/`items` จะใช้ค่าเริ่มต้น 3 รายการรวม 1,130 บาท), กำหนดวันลงทะเบียนตามกำหนด/ล่าช้า, บล็อกลายเซ็น 5 ตำแหน่ง และส่วนฉีกด้านล่าง **`ตัดส่วนนี้ — สำหรับธนาคาร`** (ตรึงที่ `Y >= 250mm`)
3. **รายงานปิดยอดประจำวัน (`_render_daily_report_header`, `_render_daily_closing`, `_render_daily_signature`)**:
   - แสดงที่อยู่วิทยาลัย + เลขประจำตัวผู้เสียภาษี, ตารางสรุป 3 แถว (วันที่, จำนวนฉบับ, ยอดรวมพร้อมตัวอักษรบาทไทย), รายการแยกตาม `income_by_method` และ `income_by_fee_item` และบล็อกลายเซ็นที่ผ่าน `_clean_signer_name()`

### 4. Batch Export และ Alias
- `export_batch(receipts_list, metadata)`: สร้าง `FPDF` เดียว โหลดฟอนต์ครั้งเดียว แล้ววน `pdf.add_page()` ตามจำนวนใบเสร็จ (รองรับทั้งใบเสร็จและบัตรลงทะเบียน อศท.28)
- `class PdfStatementExporter(PdfReceiptExporter)`: คลาส Alias เพื่อความเข้ากันได้ย้อนหลัง (Backward Compatibility) กับโค้ดเก่าที่เคยอ้างชื่อ `PdfStatementExporter`

> **ข้อควรรู้เมื่อจะแก้โค้ด:**
> - ใน `_render_official_ex_bill` และ `_render_official_ex_bill_modern` มีโค้ดดึง `items` และ `net_val` ซ้ำจาก `data` แทนที่จะใช้ `info["items"]` และ `info["net_val"]` จาก `extract_common_receipt_fields()` (แม้ผลลัพธ์จะเหมือนกัน) หากแก้ตรรกะการคำนวณยอดรวม ควรตรวจทั้งใน `base.py` และใน `pdf_exporter.py`

---

## 6.3 Word DOCX Exporter (`exporters/docx_exporter.py`)

ไฟล์ `exporters/docx_exporter.py` (897 บรรทัด) ใช้ `python-docx` สร้างไฟล์ `.docx` ที่เจ้าหน้าที่สามารถเปิดแก้ไขต่อใน Microsoft Word ได้ ตั้งค่าขอบกระดาษใน `_configure_page_margins()` เป็น `top=0.45"`, `bottom=0.4"`, `left=0.6"`, `right=0.6"` และใช้ฟอนต์ `DOCX_FONT_NAME = "TH Sarabun New"`

### 1. เทคนิคการจัดการ OOXML สำหรับภาษาไทยและตาราง
เนื่องจาก `python-docx` ไม่มี API ระดับสูงสำหรับกำหนดฟอนต์ Complex Script (ภาษาไทย) สีพื้นหลังเซลล์ และเส้นขอบแบบละเอียด โค้ดจึงสร้าง XML Element โดยตรงผ่าน `OxmlElement` และ `qn`:

- **`set_thai_font(run, size_pt, bold=False, color_rgb=None)`**:
  ```python
  rFonts = OxmlElement("w:rFonts")
  rFonts.set(qn("w:ascii"), DOCX_FONT_NAME)
  rFonts.set(qn("w:hAnsi"), DOCX_FONT_NAME)
  rFonts.set(qn("w:cs"), DOCX_FONT_NAME)  # สำคัญมากสำหรับภาษาไทย!
  ```
  การตั้ง `w:cs` (Complex Script) เป็นหัวใจสำคัญ เพราะหากตั้งแค่ `run.font.name` โปรแกรม MS Word จะแสดงภาษาอังกฤษเป็น TH Sarabun New แต่ภาษาไทยจะเด้งกลับไปใช้ Angsana New หรือ Cordia New
- **`set_cell_background(cell, fill_hex)`**: แทรก `<w:shd w:val="clear" w:color="auto" w:fill="..."/>` ลงใน `tcPr`
- **`set_cell_borders(cell, top, bottom, left, right)`**: แทรก `<w:tcBorders>` กำหนดเส้นขอบทีละด้าน (`val`, `sz` หน่วยเป็น 1/8 pt เช่น `sz=18` สำหรับแถบเน้นด้านซ้ายหนาพิเศษในสไตล์ MODERN, `color`, หรือ `none` เพื่อซ่อนเส้นตารางจัดเลย์เอาต์)

### 2. โครงสร้างเลย์เอาต์ `CLASSIC` vs `MODERN` และ Batch Export
- **ตราครุฑ**: แทรกในคอลัมน์กลางของตารางหัวเอกสาร 3 คอลัมน์ด้วย `mp.add_run().add_picture(garuda_path, width=Inches(0.95))`
- **การดันแถบยอดรวมลงด้านล่าง**: เนื่องจาก Word ไม่มีพิกัด `Y` แบบตายตัวเหมือน PDF โค้ดจึงใช้เทคนิคแทรก **แถวว่าง (Filler Rows)** จำนวน `max(0, 14 - len(items))` แถวใน `CLASSIC` และ `max(1, 12 - len(items))` แถวใน `MODERN`
- **บัตรลงทะเบียน อศท.28**: ตารางรายวิชา `17x6` (หัว 1 + รายวิชา 15 + รวม 1) โดยใน `MODERN` ใช้ `c_tbl.cell(16, 0).merge(c_tbl.cell(16, 2))` ผสานเซลล์ช่อง `"รวม"` พร้อมพื้นหลัง `#E2E8F0`
- **Batch Export (`export_batch`)**: สร้าง `Document()` เดียว แล้วแทรก `doc.add_page_break()` เมื่อ `idx > 0`

> **ข้อควรรู้เมื่อจะแก้โค้ด (จุดแตกต่างที่พบจริงในโค้ด):**
> - ใน `docx_exporter.py` เฉพาะ `_render_official_ex_bill_modern()` เท่านั้นที่พิมพ์ข้อความสีแดง `*** ใบเสร็จรับเงินฉบับนี้ถูกยกเลิกแล้ว (VOIDED) ***` ส่วน `_render_official_ex_bill()` (CLASSIC) ดึงตัวแปร `raw_status` มาไว้แต่ยังไม่ได้แสดงข้อความ VOIDED
> - ใน `_render_official_ex_bill_modern()` ช่องรายการไม่ได้ต่อท้าย `({qty} หน่วย x {uprice})` เมื่อ `qty > 1` เหมือนฝั่ง CLASSIC/PDF/PNG

---

## 6.4 Image PNG Exporter (`exporters/image_exporter.py`)

ไฟล์ `exporters/image_exporter.py` (588 บรรทัด) เรนเดอร์ใบเสร็จเป็นไฟล์ PNG ความละเอียดสูงด้วย **Pillow (`PIL`)** โดยไม่ต้องพึ่งโปรแกรมแปลง PDF → Image (เช่น Poppler/Ghostscript) ทำให้ทำงานได้เร็วและพกพาง่ายในชุดติดตั้ง Windows

### 1. ระบบพิกัด `mm` → `px`
```python
PAGE_WIDTH_PX = 1240      # A4 @ ~150 DPI
PAGE_HEIGHT_PX = 1754
MM_TO_PX = PAGE_WIDTH_PX / 210.0  # ~5.9048 px/mm

def _mm(value_mm: float) -> int:
    return int(round(value_mm * MM_TO_PX))
```
การมีฟังก์ชัน `_mm()` ทำให้พิกัดวาดทุกจุดใน `image_exporter.py` (เช่น ตราครุฑที่ `92.5mm`, เส้นตารางที่ `16.0mm..194.0mm`, แถบยอดรวมที่ `252.0mm`/`250.0mm`) **ตรงกับ `pdf_exporter.py` แบบ 1:1**

### 2. ระบบ Cache ฟอนต์และตราครุฑในหน่วยความจำ
เพื่อรองรับการออกใบเสร็จยกห้องทีละ 30–50 ใบอย่างรวดเร็ว โมดูลมี 3 แคชระดับโมดูล:
- `_FONT_PATH_CACHE`: เก็บ path `(reg_path, bold_path, is_sarabun)` ที่ค้นพบแล้ว (ลำดับค้นหาเดียวกับ PDF Exporter)
- `_FONT_OBJ_CACHE`: แคชอ็อบเจกต์ `ImageFont.truetype(font_path, size_px)` ตาม key `(font_path, size_px)`
- `_GARUDA_IMG_CACHE`: โหลดรูปตราครุฑแปลงเป็น `RGBA` และย่อขนาดด้วย `Image.Resampling.LANCZOS` แคชไว้ตาม `(garuda_path, target_width_px)` แล้วแปะลงบนผ้าใบด้วย `canvas.paste(garuda, pos, garuda)` (ใช้ Alpha channel เป็น mask)

### 3. อัลกอริทึมตัดข้อความไม่ให้ล้นคอลัมน์ (`_fit_text`)
ต่างจาก PDF ที่ตัดด้วยจำนวนตัวอักษรตายตัว (`> 65`) ฝั่ง PNG วัดความกว้างเป็นพิกเซลจริงผ่าน `_measure_text_width()` (`draw.textlength` พร้อม fallback `textbbox`) แล้วใช้ **Binary Search (`lo, hi = 0, len(txt)`)** หาความยาวสตริงที่ยาวที่สุดซึ่งเมื่อต่อท้าย `"..."` แล้วยังไม่เกิน `max_width_px` จากนั้นเรียกผ่าน Helper `_draw_left`, `_draw_right`, `_draw_center`

### 4. ตราประทับ `VOIDED` แบบเอียงกึ่งโปร่งแสง (`_draw_void_stamp`)
เมื่อ `raw_status == "VOIDED"` นอกจากพิมพ์ข้อความสีแดงพร้อม `void_reason` และ `voided_at` แล้ว `export()` จะเรียก `_draw_void_stamp()` สร้างตราประทับ RGBA ขนาด `760x210` px กรอบมน 2 ชั้นสีแดงโปร่งแสง พิมพ์ `"ยกเลิกแล้ว / VOIDED"` และสาเหตุ แล้วหมุนเอียง **18 องศา** (`stamp.rotate(18, expand=True, resample=Image.Resampling.BICUBIC)`) ก่อนซ้อนทับที่ตำแหน่ง `44%` ของความสูงหน้าด้วย `Image.alpha_composite()`

### 5. Atomic File Write และ Convenience Wrapper
ก่อนบันทึกไฟล์ `export()` จะสร้างไฟล์ชั่วคราวในโฟลเดอร์เดียวกันด้วย `tempfile.mkstemp(prefix=".rcp_img_", suffix=".png", dir=parent_dir)` เซฟด้วย `compress_level=4` (สมดุลระหว่างความเร็วและขนาดไฟล์) แล้วสลับชื่อแบบ Atomic ด้วย `os.replace(tmp_path, target_abs)` เพื่อให้ Gallery หรือ UI ไม่มีทางอ่านเจอไฟล์ PNG ที่ยังเขียนไม่เสร็จ และมีฟังก์ชันลัด `render_receipt_to_image(receipt_data, save_path, config=None)` สำหรับให้ `core/receipt_gallery.py` เรียกใช้

> **ข้อควรรู้เมื่อจะแก้โค้ด:**
> - ตารางรายการใน PNG จะหยุดวาดเมื่อ `cur_y_mm > 236.0` (รองรับได้ประมาณ 17–18 รายการ) เพื่อไม่ให้ทับแถบยอดรวมด้านล่าง
> - การแก้ `PAGE_WIDTH_PX` / `PAGE_HEIGHT_PX` จะสเกลพิกัด `_mm()` ทั้งหมดตามอัตโนมัติ **ยกเว้น** ขนาดฟอนต์ (`size_px` เช่น 44, 36, 34) และขนาดตราประทับ VOID (`760x210`) ที่กำหนดเป็นพิกเซลตรงๆ ต้องปรับควบคู่กันหากเปลี่ยน DPI

---

## 6.5 Excel Exporter (`exporters/excel_exporter.py`)

ไฟล์ `exporters/excel_exporter.py` (571 บรรทัด) ใช้ `openpyxl` ในคลาส `ExcelFinanceExporter(BaseFinanceExporter)` โดยแบ่งออกเป็น 2 เมธอดหลัก

### 1. `export(data, metadata)` — รายงานบัญชี 3 ชีต + โหมด Streaming อัตโนมัติ
จุดเด่นทางวิศวกรรมที่สำคัญคือ **Auto High-Volume Streaming**:
- หาก `len(transactions) + len(students) > 5000` จะสลับไปใช้ `openpyxl.Workbook(write_only=True)` ทันที เพื่อเขียนแบบ Streaming ไม่สร้าง Style Object ทีละเซลล์ ป้องกัน RAM เต็มและ UI ค้างเมื่อข้อมูลมีหลักแสนแถว
- หาก `<= 5,000` แถว จะสร้างไฟล์แบบจัดรูปแบบสวยงามครบถ้วน (ฟอนต์ `Segoe UI`, หัวตารางพื้น `#1F2937` ตัวอักษรขาว, เส้นขอบบาง `#E5E7EB`, ตัวเลข `#,##0.00`):

| ชีต | จำนวนคอลัมน์ | รายละเอียดและการจัดรูปแบบสี |
| :--- | :---: | :--- |
| **`General Ledger`** | 11 คอลัมน์ (`#` ถึง `สถานะ`) | แสดงสรุปรายรับ/รายจ่าย/ดุลการคลังสุทธิที่แถว 2; ช่องประเภทและจำนวนเงินไฮไลต์ **เขียว (`#16A34A` / `#DCFCE7`)** สำหรับ `INCOME` และ **แดง (`#DC2626` / `#FEE2E2`)** สำหรับรายจ่าย |
| **`Student Tuition`** | 11 คอลัมน์ (`รหัสนักศึกษา` ถึง `สถานะ`) | คำนวณค้างชำระ `bal = max(0.0, tot_fee - paid_amt)` สด; ไฮไลต์สถานะ `PAID` เขียว, `PARTIAL` ส้มอำพัน (`#D97706` / `#FEF3C7`), `UNPAID` แดง |
| **`Department Budgets`** | 7 คอลัมน์ (`รหัสหน่วยงาน` ถึง `อัตราเบิกจ่าย (%)`) | คำนวณ `rem = alloc - spent` และ `pct = (spent / alloc * 100.0)` แสดงทศนิยม 1 ตำแหน่ง |

### 2. `export_dashboard(analytics, metadata)` — รายงานผู้บริหาร 2 ชีต
ออกแบบมาเพื่อส่งออกข้อมูลจากหน้า Dashboard Analytics โดยตรง:
- **ชีต 1 (`Dashboard Summary`)**:
  - แถบ Filter Context (ภาคเรียน, ช่วงเวลา, ชั้นปี, แผนกวิชา, ผู้พิมพ์)
  - บล็อก **10 KPIs** ฟอร์แมตเงิน `฿#,##0.00` (สีเขียว `#0F766E` สำหรับยอดรับ, สีแดง `#B91C1C` สำหรับยอดค้างชำระ)
  - ตารางย่อย 3 ชุดต่อเนื่องกัน: (1) ยอดรับชำระแยกตามช่องทางการเงิน, (2) แยกตามระดับชั้น, (3) 5 อันดับรายการค่าธรรมเนียมสูงสุด
- **ชีต 2 (`Recent Receipts`)**: ทะเบียนใบเสร็จล่าสุด 12 คอลัมน์ (สูงสุด 15 รายการล่าสุด) แปลงสถานะเป็น `"ปกติ"` (เขียว) หรือ `"ยกเลิกแล้ว"` (แดง)

> **ข้อควรรู้เมื่อจะแก้โค้ด:**
> - ในโหมด Streaming (`write_only=True`) ค่าที่เขียนเป็นข้อมูลดิบ (raw rows) ไม่มี `column_dimensions` หรือสีเซลล์ หากเพิ่มคอลัมน์ใหม่ใน `export()` **ต้องแก้ให้ตรงกันทั้ง 2 บล็อก** (บล็อก `> 5000` และบล็อกปกติ)

---

## 6.6 Webhook Dispatcher (`exporters/webhook_exporter.py`)

ไฟล์ `exporters/webhook_exporter.py` (91 บรรทัด) คือคลาส `FinanceWebhookDispatcher` สำหรับส่งการแจ้งเตือนเหตุการณ์ทางการเงินแบบไม่บล็อกหน้าจอ (Non-blocking) ไปยังระบบภายนอก เช่น n8n, LINE Bot หรือ Discord โดยใช้เฉพาะ Python Standard Library (`json`, `threading`, `urllib.request`, `urllib.error`)

### 1. การตั้งค่าและ Alert Threshold
```python
class FinanceWebhookDispatcher:
    def __init__(self, webhook_url: str, enabled: bool = False, alert_threshold: float = 50000.0):
        self.webhook_url = (webhook_url or "").strip()
        self.enabled = bool(enabled and self.webhook_url)
        self.alert_threshold = safe_float(alert_threshold, default=50000.0)
```
สังเกตว่า `self.enabled` จะเป็น `True` ก็ต่อเมื่อเปิดสวิตช์ **และ** มี `webhook_url` ที่ไม่ว่างเท่านั้น และหากยอดเงิน `clean_amount >= self.alert_threshold` (ค่าเริ่มต้น `50,000.0` บาท) ระบบจะตั้งธง `is_high_value_alert: true` เพื่อให้ปลายทาง (เช่น n8n) แยกช่องทางแจ้งเตือนผู้บริหารได้

### 2. โครงสร้าง JSON Payload และ Async Flow

```mermaid
flowchart LR
    UI["UI / POS Event"] --> DISPATCH["notify_event_async(...)"]
    DISPATCH --> CHK{"self.enabled?"}
    CHK -- "False" --> RET_NONE["คืนค่า None ทันที"]
    CHK -- "True" --> BUILD["สร้าง JSON Payload + คำนวณ is_high_value_alert"]
    BUILD --> TH["Spawn threading.Thread (daemon=True)"]
    TH --> HTTP["HTTP POST (UTF-8, timeout=8s)"]
    HTTP -- "200..299" --> CB_OK["callback(True, 'HTTP 2xx')"]
    HTTP -- "HTTPError / URLError / Exception" --> CB_ERR["callback(False, error_msg)"]
```

ตัวอย่าง JSON Payload ที่ส่งออกไป (`Content-Type: application/json; charset=utf-8`, `User-Agent: CollegeFinanceGodApp/1.0`, `ensure_ascii=False` เพื่อส่งภาษาไทยตรงๆ ไม่ escape เป็น `\u0e...`):

```json
{
  "app": "CollegeFinanceGodApp",
  "event": "RECEIPT_ISSUED",
  "title": "ออกใบเสร็จรับเงินค่าเทอม",
  "amount_thb": 52000.0,
  "is_high_value_alert": true,
  "actor": "นางสมใจ รักเรียน",
  "ref_code": "700605308",
  "details": { "student_code": "69219100049", "term": "2/2569" }
}
```

### 3. Error Handling
- ใช้ `daemon=True` เพื่อไม่ให้เธรดยิง Webhook ที่ยังค้างอยู่ขัดขวางการปิดโปรแกรม
- กำหนด `timeout=8` วินาที ป้องกันเธรดค้างถาวรเมื่อเซิร์ฟเวอร์ปลายทางไม่ตอบสนอง
- แยกจับ `urllib.error.HTTPError` (คืน `HTTP {e.code}: {e.reason}`), `urllib.error.URLError` (คืน `e.reason`), และ `Exception` ทั่วไป
- การเรียก `callback(ok, msg)` ถูกห่อด้วย `try / except Exception: pass` ซ้อนอีกชั้น เพื่อไม่ให้ error ในฝั่ง UI callback (เช่น หน้าต่างถูกปิดไปแล้ว) ทำให้เธรดเบื้องหลังพ่น traceback

> **ข้อควรรู้เมื่อจะแก้โค้ด:**
> - `FinanceWebhookDispatcher` ไม่มีการทำ Retry หรือ Queue ลงดิสก์ หากอินเทอร์เน็ตวิทยาลัยหลุดในจังหวะออกใบเสร็จ แจ้งเตือนนั้นจะถูกทิ้งไป (แต่ไม่กระทบฐานข้อมูล)
> - หากส่ง `callback` ที่ไปอัปเดตวิดเจ็ต CustomTkinter/Tkinter จากใน `_worker` ต้องระวังเรื่อง Thread Safety (ควรส่งต่อผ่าน `widget.after(0, ...)` ในฝั่ง UI)

---

> **นำทาง:** [← บทที่ 05: ระบบคลังรูปใบเสร็จ](./05_receipt_gallery.md) | [สารบัญหลัก](./README.md) | [บทที่ 07a: สถาปัตยกรรม UI และคอมโพเนนต์ →](./07a_ui_architecture_and_components.md)
