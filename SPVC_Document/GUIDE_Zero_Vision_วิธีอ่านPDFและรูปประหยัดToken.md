# คู่มือเรียนรู้: แนวคิด Zero-Vision — ทำไมวิธีเดิมถึงกิน Token มหาศาล และวิธีใหม่อ่าน PDF/รูปภาพประหยัดลง 95%+ ได้อย่างไร?

> **เอกสารนี้เขียนไว้เพื่อสอนและอธิบายแบบเข้าใจง่าย** จากกรณีศึกษาจริงของรายงานโปรเจคจบ [SPVC_Project_Report_CollegeFinanceGodApp.pdf](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf) (55 หน้า, ขนาด 2.00 MB) และสกิล [spvc-project-doc v2.2](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/SKILL.md)  
> **สรุปสั้นที่สุดใน 1 ประโยค:** **อย่าให้ AI "ใช้ตาดู" สิ่งที่ "โค้ด Python วัดด้วยเลข" ได้** — เปลี่ยนจากการส่งภาพ PNG/PDF 55–63 หน้าเข้าโมเดล Vision (กิน **88,000 – 247,000+ tokens**) มาเป็นให้สคริปต์ Python ตรวจแทนแล้วส่งสรุป JSON จิ๋วบรรทัดเดียวให้ AI อ่าน (กินแค่ **~102 – 3,817 tokens**, **Vision Tokens = 0**!)

---

## ส่วนที่ 1: ทำไมวิธีเดิมถึงกิน Token มหาศาล? (เบื้องหลังการทำงานของ Vision AI)

หลายคนอาจสงสัยว่า *"ก็แค่ให้ AI เปิดดูไฟล์ PDF หรือภาพหน้ากระดาษ `.png` แป๊บเดียว ทำไมมันถึงกิน Token เยอะขนาดเป็นแสนๆ?"* — คำตอบอยู่ที่ **วิธีที่โมเดล AI "มองเห็น" รูปภาพ** ครับ

### เปรียบเทียบให้เห็นภาพ (Analogy)
สมมติคุณอยากรู้ว่า **"หนังสือ 60 หน้า มีหน้าว่างหลุดมาไหม? และเลขหน้าสารบัญตรงกับเนื้อหาไหม?"**
- **วิธีเดิม (Vision QA):** เหมือนถ่ายรูปความละเอียดสูงทุกหน้า 60 รูป แล้วส่งรูปให้ผู้เชี่ยวชาญค่าตัวแพงมานั่งเพ่งทีละรูปด้วยตาเปล่า พอแก้คำผิด 1 บรรทัดก็ถ่ายใหม่ทั้ง 60 รูปแล้วให้มานั่งเพ่งรอบสองอีก!
- **วิธีใหม่ (Zero-Vision Programmatic):** เหมือนให้เครื่องสแกนอัตโนมัติ (Python) วิ่งนับหมึกและเทียบเลขหน้าทั้ง 60 หน้าเสร็จภายใน 2 วินาที แล้วพิมพ์กระดาษโน้ตแผ่นเดียวส่งให้ผู้เชี่ยวชาญอ่านว่า *"ผ่านหมด 55 หน้า สารบัญตรง 78/78 ไม่มีหน้าว่าง"*

### ตัวเลขจริงใต้ฝากระโปรง (Under the Hood)
เมื่อ AI เปิดอ่านภาพหน้ากระดาษ (เช่น `page_001.png` ที่เรนเดอร์ด้วย `scale=2.0` ขนาด **`1072 × 1516` พิกเซล**) โมเดล Multimodal จะไม่ได้อ่านเป็นข้อความ แต่จะ **หั่นภาพเป็นแผ่นกระเบื้องเล็กๆ (Image Tiles / Visual Patches)** แล้วแปลงทุกแผ่นเป็น Visual Tokens:

| โมเดล AI (ตัวอย่างอัตราคิด Vision Token) | ความละเอียดต่อ 1 หน้า (`scale=2.0`) | Vision Tokens ต่อ **1 หน้า** | คูณ 57–63 หน้า (**1 รอบ**) | คูณ **1.5–2 รอบ QA** *(แก้จัดหน้าแล้วตรวจซ้ำ)* |
|---|---:|---:|---:|---:|
| **Gemini (High-Res Vision)** | `1072 × 1516 px` | ~1,032 tok | ~58,824 – 65,016 tok | **~88,000 – 130,000 tok** |
| **GPT-4o (High-Detail Tiles)** | `1072 × 1516 px` | ~1,105 tok | ~62,985 – 69,615 tok | **~94,000 – 139,000 tok** |
| **Claude (`(W × H) / 750`)** | `1072 × 1516 px` | ~2,167 tok | ~123,519 – 136,521 tok | **~185,000 – 273,000 tok** |

ยังไม่พอ! ในสกิลรุ่นเดิม (v1.2) มี **4 จุดรั่วไหลซ้อนกัน** ที่ทำให้ต้นทุนพุ่งแตะ **155,000 – 356,000+ tokens ต่อรายงาน 1 เล่ม**:
1. **เปิดดูภาพ PNG ทุกหน้าซ้ำ 1.5–2 รอบ:** กินไปแล้ว **88,000 – 247,000+ tokens** (กว่า 60–70% ของงานทั้งหมด!)
2. **เปิดอ่านไฟล์ PDF คู่มืออ้างอิงตรงๆ:** เช่น ไฟล์คู่มือ สอศ. (`4. คู่มือการจัดโครงงานฯ.pdf` 635 KB) หรือเปิด PDF รายงานที่เพิ่งสร้างตรงๆ
3. **JSON รายงานผลบวมเกินจำเป็น:** เดิม `render_summary.json` พิมพ์แบบเว้นวรรคสวยงาม (`indent=2`) ยาว **350 บรรทัด (`11,787 B` / ~2,860 tok)** และ `validation_report.json` ยาว **99 บรรทัด (`5,107 B` / ~1,269 tok)** ทุกครั้งที่รัน
4. **เอกสารสกิลเขียนซ้ำซ้อน + YAML ไฟล์เดียว 147 KB:** อ่านเอกสารสกิล 5 ไฟล์ทีเดียวกิน **28,322 tokens** และเวลาแก้ไฟล์ YAML ก้อนเดียวขนาด 147 KB ต้องแบ่ง `read_file` ถึง 4 รอบ

---

## ส่วนที่ 2: วิธีใหม่ใช้อะไรบ้าง และทำงานยังไงทีละขั้น? (Zero-Vision Tech Stack)

หลักการของวิธีใหม่คือ **เอาไลบรารี Python ที่ทำงานระดับ C/C++ (รันฟรีบนเครื่องเรา กิน 0 Token!)** มาทำหน้าที่ "ตา" และ "ไม้บรรทัด" แทน AI ทั้งหมด แล้วค่อยส่งเฉพาะ **ข้อเท็จจริงแบบย่อสุดขีด (Compact JSON)** ให้ AI ตัดสินใจ

### รู้จักเครื่องมือทั้ง 5 ตัวใต้ฝากระโปรง

| เครื่องมือ / ไลบรารี | ทำหน้าที่อะไรแทน "ตาของ AI"? | ทำงานยังไงเบื้องหลัง? (ทำไมถึงแทบไม่กิน Token) | อยู่ในไฟล์ไหนของสกิล? |
|---|---|---|---|
| **1. `pypdfium2`** *(เอนจิน PDFium C++ ของ Google Chrome)* | อ่านข้อความ, หาคำค้น, วัดระยะจัดหน้า, ตรวจฟอนต์รั่ว, ตรวจหน้าว่าง/หน้าล้น/บรรทัดว่างหลงต้นหน้า/หัว `(ต่อ)` ล้ำขอบบน ในไฟล์ `.pdf` | ดึง **Unicode text** (พร้อมแปลงอักขระ Thai PUA ฟอนต์เก่า `U+F700..U+F71A` เป็นไทยมาตรฐานอัตโนมัติ) และ **พิกัดกล่องข้อความ `(x, y, width, height)`** ออกมาตรงๆ — และถ้าต้องเช็กว่าหน้าไหนว่างหรือโหรงเหรง มันจะเรนเดอร์ภาพขาว-ดำขนาดจิ๋ว **ไว้ใน RAM ของ Python เท่านั้น (ไม่เคยส่งให้ AI!)** แล้วใช้ `histogram()` ระดับ C นับสัดส่วนพิกเซลหมึกในไม่กี่มิลลิวินาที | [inspect_source_data.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py) และ [validate_spvc_docx.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py) |
| **2. `Pillow (PIL)` (`Image` + `ImageStat.Stat`)** | ตรวจรูปภาพประกอบ (`figures/*.png`) โดยไม่ต้องเปิดดูภาพจริง | อ่านเฉพาะ **Header เมทาดาต้า** (กว้าง×สูง, DPI, สัดส่วน, เช็กไฟล์เสีย) และคำนวณ **ค่าเบี่ยงเบนมาตรฐานของความสว่างพิกเซล (`stddev`)** ใน Python — ถ้าภาพขาวล้วน/ดำล้วน/สีเดียวทั้งรูป (`stddev < 2.5` หรือหมึก `< 0.2%`) หรือภาพเกือบว่าง (`stddev < 8.0`) มันจะฟ้องทันทีโดย **ไม่ส่งพิกเซลหรือ base64 ให้ AI เลยแม้แต่ไบต์เดียว** | [inspect_source_data.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py) และ [lint_spvc_input.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py) |
| **3. `python-docx` + `lxml` (OOXML XML Parser)** | ตรวจฟอนต์, ระยะขอบ, สไตล์ `No Spacing`, `<w:updateFields/>`, ตาราง และสารบัญในไฟล์ `.docx` | ไฟล์ `.docx` จริงๆ คือไฟล์ ZIP ที่ข้างในเป็นโค้ด XML (`word/document.xml`, `word/styles.xml`, `word/settings.xml`) โค้ด Python แกะอ่าน XML ตรงๆ จึงตรวจแม่นกว่าตาคน 100% เช่น เช็กฟอนต์ครบ 4 ช่อง XML, เช็ก `<w:bCs/>` สำหรับตัวหนาไทย, และคง `<w:tab/>` เพื่อเทียบเลขหน้าสารบัญทุกบรรทัด (**78/78 รายการ**) | [validate_spvc_docx.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py) และ [inspect_source_data.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py) |
| **4. Pre-extracted Markdown** | อ่านคู่มือมาตรฐาน สอศ. ที่เนื้อหาคงที่ | แปลงไฟล์ PDF คู่มืออ้างอิงที่ไม่ได้เปลี่ยนบ่อยให้เป็นไฟล์ข้อความ `.md` **ครั้งเดียวจบ** คือ [คู่มือการสร้างและฟอรแมท.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/%E0%B8%84%E0%B8%B9%E0%B9%88%E0%B8%A1%E0%B8%B7%E0%B8%AD%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%AA%E0%B8%A3%E0%B9%89%E0%B8%B2%E0%B8%87%E0%B9%81%E0%B8%A5%E0%B8%B0%E0%B8%9F%E0%B8%AD%E0%B8%A3%E0%B9%81%E0%B8%A1%E0%B8%97.md) รอบต่อๆ ไป AI แค่ค้นหาหรืออ่านข้อความธรรมดา ไม่ต้องแตะ PDF อีกเลย | [SKILL.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/SKILL.md#L20-L22) |
| **5. Minified 1-Line Compact JSON (`--compact`)** | ส่งผลตรวจกลับมาให้ AI อ่านโดยเสีย Token น้อยที่สุด | ตั้งเป็น **ค่าเริ่มต้น (Default)** ในทุกสคริปต์: ตัดการขึ้นบรรทัดใหม่/เว้นวรรค (`separators=(",", ":")`), ซ่อนรายละเอียดของรายการที่ผ่านปกติแล้ว, จำกัดเพดานข้อความ (`--max-chars 4000`), และส่งเฉพาะ **สรุปสถานะ + พิกัดหน้าที่พัง** | ทุกสคริปต์ใน [scripts/](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py) + [apply_user_inputs.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/user_inputs/apply_user_inputs.py) |

### แผนภาพเปรียบเทียบการไหลของข้อมูล: วิธีเดิม (Vision) vs วิธีใหม่ (Zero-Vision)

```mermaid
flowchart LR
    subgraph OLD["วิธีเดิม (Vision-Heavy): ส่งภาพเข้าสมอง AI โดยตรง"]
        direction TB
        A1["ไฟล์ .docx / .pdf (55-63 หน้า)"] --> A2["Word COM + เรนเดอร์ PNG ทุกหน้า (1072x1516 px, 10.5 MB)"]
        A2 --> A3["ส่งภาพ 57-63 รูปเข้า Vision AI (หั่นเป็น Image Tiles)"]
        A3 --> A4["เสีย 88,000 - 247,000+ Vision Tokens! (แก้ 1 จุด = ตรวจใหม่ทั้งหมด)"]
    end

    subgraph NEW["วิธีใหม่ (Zero-Vision): ให้ Python ตรวจใน RAM แล้วส่งสรุปจิ๋วให้ AI"]
        direction TB
        B1["ไฟล์ .docx / .pdf / figures/"] --> B2["Python Engine รันฟรีบนเครื่อง (pypdfium2 + PIL stddev + lxml XML)"]
        B2 --> B3["Gate A: validate_spvc_docx.py --pdf (410 B / ~102 tok) + Gate B: inspect_source_data.py (~3,715 tok)"]
        B3 --> B4["AI อ่านเฉพาะ JSON 1 บรรทัด -> Vision Tokens = 0! (ประหยัด 95.7% - 98.5%)"]
    end
```

> [!TIP]
> **แล้วถ้า "คน" อยากเปิดดูภาพ PNG เองล่ะ?** ทำได้ครับ! สคริปต์ [export_and_render_pdf.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/export_and_render_pdf.py) แยกโหมดไว้อย่างชัดเจน:
> - **ค่าเริ่มต้น (`--export-only`):** ส่งออกเป็น PDF อย่างเดียว **สร้าง 0 PNGs** (AI ไม่มีทางเผลอเปิดดูภาพเพราะไม่มีภาพให้เปิด!)
> - **โหมดให้คนดู (`--render-only --changed-only`):** ต้องสั่งเปิดเองโดยตั้งใจเท่านั้น และสคริปต์จะติดป้าย `"human_preview_only": true` + `"agent_policy": "DO_NOT_INSPECT_PNGS_WITH_VISION"` กำกับไว้เสมอ พร้อมจำค่า Hash SHA-256 ของแต่ละหน้าเพื่อเรนเดอร์เฉพาะหน้าที่เปลี่ยนแปลง

---

## ส่วนที่ 3: ใช้จริงกี่ Token? ตารางเปรียบเทียบและตัวอย่าง Output จริง

ตัวเลขทั้งหมดด้านล่าง **วัดจริงจากการรันบนรายงาน 55 หน้าของโปรเจคนี้** ([SPVC_Project_Report_CollegeFinanceGodApp.docx](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/output/SPVC_Project_Report_CollegeFinanceGodApp.docx) และ [SPVC_Project_Report_CollegeFinanceGodApp.pdf](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf)) โดยใช้สูตรประมาณการ Mid Token (`ASC/4.0 + TH/1.35 + OTH/1.5`):

### 3.1 ตารางเทียบค่าใช้จ่าย Token รายงานจริง (งานต่อชิ้น)

| งานที่ต้องการทำ | วิธีเดิม (v1.2 Vision / Verbose) | **วิธีใหม่ (v2.2 Zero-Vision)** | ลดลงได้เท่าไหร่? |
|---|---:|---:|---:|
| **1. ดูภาพรวม PDF 55 หน้า** (จำนวนหน้า, แนวตั้ง/นอน, สารบัญ, หน้าว่าง) | ~56,000 – 119,000 vision tok *(เปิดดู PDF 55 หน้า)* | **2,463 B (~611 tok)** *(`inspect_source_data.py --info`)* | **ประหยัด ~99.0% – 99.5%** |
| **2. ค้นหาคำสำคัญใน PDF 55 หน้า** (เช่น `"บรรณานุกรม"`) | ต้องเปิดไล่อ่านหลายหน้า | **1,085 B (~269 tok)** *(`inspect_source_data.py --search`)* | **ประหยัด >99%** |
| **3. ตรวจจัดหน้าส่วนหน้า 12 หน้าแรก** (ปก, อนุมัติ, บทคัดย่อ, สารบัญ) | ~12,384 – 26,004 vision tok *(12 ภาพ)* | **4,981 B (~1,240 tok)** *(`inspect_source_data.py --layout --pages 1-12`)* | **ประหยัด ~90% – 95%** |
| **4. ตรวจโฟลเดอร์ภาพประกอบ 12 รูป** (`figures/*.png`) | ~12,000 – 26,000 vision tok *(เปิดทีละรูป)* | **2,924 B (~731 tok)** *(`inspect_source_data.py <figures_dir>`)* | **ประหยัด ~94% – 97%** |
| **5. ตรวจคุณภาพทั้งเล่ม `.docx` + `.pdf`** (ฟอนต์, ขอบ, หน้าว่าง, L2 indent, OMML, สารบัญ 78/78) | 5,107 B (~1,269 tok) + **Vision QA 88k–247k+ tok** | **410 B (~102 tok)** *(`validate_spvc_docx.py --pdf`)* | **JSON -92% / Vision -100%** |
| **6. สรุปผลการ Export PDF** (`render_summary.json`) | 11,787 B / 350 L (~2,860 tok) | **237 B / 1 L (~59 tok)** *(0 PNGs)* | **ประหยัด -98.0%** |
| **7. อ่านเอกสารสกิลทั้งหมด** (Docs + Schema + Example) | 28,322 tok *(5 ไฟล์ซ้ำซ้อน)* | **9,336 – 14,943 tok** *(9,336 เมื่อใช้ `--init-scaffold`)* | **ประหยัด -47% ถึง -67%** |
| **8. อ่านคู่มือมาตรฐาน สอศ.** | เปิด PDF 635 KB ด้วย Vision | อ่านเฉพาะหัวข้อที่ต้องใช้ใน [คู่มือการสร้างและฟอรแมท.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/%E0%B8%84%E0%B8%B9%E0%B9%88%E0%B8%A1%E0%B8%B7%E0%B8%AD%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%AA%E0%B8%A3%E0%B9%89%E0%B8%B2%E0%B8%87%E0%B9%81%E0%B8%A5%E0%B8%B0%E0%B8%9F%E0%B8%AD%E0%B8%A3%E0%B9%81%E0%B8%A1%E0%B8%97.md) *(0 PUA, ค้นไทยได้ 100%)* | **0 Vision Tokens** |
| **รวมเบ็ดเสร็จตลอดการทำรายงาน 1 เล่ม (End-to-End)** | **~155,000 – 356,000+ tokens** *(QA อย่างเดียว 88k–247k+)* | **~37,400 – 49,800 tokens** *(QA Gate A+B รวม ~3,817 tok)* | **ประหยัดรวม ~76% – 86% (QA ลดลง ~95.7% – 98.5%)** |

### 3.2 ดูของจริง! ตัวอย่าง Output จิ๋วที่ AI ได้รับจริง (1 บรรทัดแทน 55 ภาพ!)

**ตัวอย่างที่ 1 — ผลตรวจทั้งเล่ม 55 หน้า (`.docx` + `.pdf`) จาก `validate_spvc_docx.py` — กินทั้งหมดแค่ `410 Bytes (~102 tokens)`:**
```json
{"passed":true,"error_count":0,"warning_count":1,"checks_summary":{"ooxml_integrity":"PASS","page_layout":"PASS","typography":"PASS","sections_and_pagination":"PASS","auto_fields":"PASS","academic_hygiene":"PASS","tables":"PASS","images":"PASS","placeholders":"INFO","pdf_verification":"PASS"},"pdf_pages":55,"warnings":["Found 38 user placeholder occurrence(s) (27 unique) awaiting real student/field data."]}
```
> สังเกตไหมครับ? แค่ 1 บรรทัดนี้ (`~102 tokens`) ยืนยันครบทั้ง OOXML, ระยะขอบ, ฟอนต์ไทย, `No Spacing`, หน้าว่าง, หน้าล้น, หัวข้อย่อย L2 เยื้อง `0.50"`, หัว `สารบัญ (ต่อ)` ไม่ล้ำขอบบน, สมการ OMML จริง 4 สมการ, ฟอนต์ `SegoeUISymbol`, และเลขหน้าสารบัญตรงกันครบ **78/78 รายการ** — ถ้าใช้วิธีเดิมส่งรูป 55 หน้าให้ AI ดู จะเปลืองกว่านี้ถึง **~600 ถึง 1,200 เท่า!**

**ตัวอย่างที่ 2 — ผลตรวจโครงสร้าง PDF 55 หน้าจาก `inspect_source_data.py --info` (ส่วนต้นจากทั้งหมด `2,463 Bytes / ~611 tokens`):**
```json
{"mode":"pdf_info","file":"SPVC_Project_Report_CollegeFinanceGodApp.pdf","size_kb":1999.4,"pages":55,"dimensions_pt":{"595.4x841.8 (portrait)":54,"841.8x595.4 (landscape)":1},"char_stats":{"total":72836,"min":122,"median":1258,"max":3474,"low_text_pages":[]},"toc_source":"heading_scan","toc_headings":[{"page":4,"title":"บทคัดย่อ"},{"page":6,"title":"กิตติกรรมประกาศ"},{"page":7,"title":"สารบัญ"},...]}
```
> แค่ 611 tokens AI ก็รู้ทันทีว่า PDF นี้มี **55 หน้า** (แนวตั้ง 54 + แนวนอน 1), มีอักษรรวม 72,836 ตัว, **ไม่มีหน้าว่าง (`low_text_pages: []`)**, และรู้เลขหน้าของทุกบททุกหัวข้อครบ!

**ตัวอย่างที่ 3 — ผลตรวจโฟลเดอร์ภาพ 12 รูปจาก `inspect_source_data.py <figures_dir>` (ส่วนต้นจากทั้งหมด `2,924 Bytes / ~731 tokens`):**
```json
{"mode":"image_dir","directory":"figures","count":12,"corrupt_count":0,"blank_or_near_blank_count":0,"warnings_count":0,"images":[{"filename":"fig10_ui_students_pdpa.png","size_kb":139.2,"format":"PNG","width_px":1827,"height_px":1094,"aspect_ratio":1.67,"dpi":[150.0,150.0],"ink_ratio_pct":34.02,"recommended_word_width_in":5.77,"effective_dpi_at_rec_width":316.6},...]}
```
> แค่ 731 tokens AI ตรวจภาพได้ครบทั้ง **12 รูป** พร้อมรู้ขนาดพิกเซล, อัตราส่วน, สัดส่วนหมึก (`34.02%`), ภาพเสีย = 0, ภาพขาว/ดำล้วน = 0, และความกว้างแนะนำเวลาวางใน Word (`5.77 in` @ `316.6 DPI`)!

---

## ส่วนที่ 4: คู่มือลงมือใช้จริง / Cheat Sheet (ก๊อปคำสั่งไปใช้ได้ทันที!)

คุณสามารถรันคำสั่ง PowerShell ด้านล่างได้เองจาก Root ของโปรเจค (`D:\111Work\1111111\CollegeFinanceGodApp`) หรือใช้สั่ง AI ในอนาคตได้เลยครับ:

### ตารางตัดสินใจเร็ว: "อยากเช็กเรื่อง X ให้ใช้คำสั่ง Y (กินแค่ Z tokens)"

| ถ้าอยากเช็กเรื่องนี้... | ใช้คำสั่งนี้ (Zero-Vision) | กินประมาณกี่ Token? |
|---|---|---:|
| ดูภาพรวม PDF ทั้งเล่ม (กี่หน้า, แนวตั้ง/นอน, มีหน้าว่างไหม, สารบัญ) | `python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <file.pdf> --info` | **~611 tok** |
| ค้นหาคำสำคัญใน PDF ทั้งเล่มว่าอยู่หน้าไหนบ้าง | `python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <file.pdf> --search "คำที่หา"` | **~270 tok** |
| อ่านข้อความเฉพาะหน้า 5 ถึง 7 (ไม่เกิน 4,000 ตัวอักษร) | `python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <file.pdf> --pages 5-7 --max-chars 4000` | **~540–1,000 tok** |
| ตรวจการจัดหน้า/พิกัดบรรทัดของส่วนหน้า (หน้า 1–12) | `python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <file.pdf> --layout --pages 1-12` | **~1,240 tok** |
| ตรวจโฟลเดอร์รูปภาพทั้งหมด (ขนาด, DPI, ไฟล์เสีย, ภาพขาว/ดำล้วน) | `python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <figures_dir>` | **~730 tok** *(12 รูป)* |
| ตรวจโครงร่างไฟล์ `.docx` (หัวข้อ, จำนวนตาราง, จำนวนรูป, placeholder) | `python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <file.docx>` | **~1,130 tok** |
| ตรวจไฟล์ YAML / Modular ก่อนสร้าง Word (Pre-Flight Lint) | `python SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py --input <yaml_or_dir> --compact` | **~83 tok** |
| ส่งออก PDF อย่างปลอดภัย (ไม่เรนเดอร์ PNG ทิ้งไว้) | `python SPVC_Document/spvc-project-doc/scripts/export_and_render_pdf.py --docx <in.docx> --pdf <out.pdf> --update-docx --export-only --summary-compact` | **~59 tok** |
| ตรวจมาตรฐาน SPVC/OVEC ครบทั้ง `.docx` + `.pdf` (Gate A) | `python SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py --input <in.docx> --pdf <out.pdf> --compact` | **~102 tok** |
| ดูรายงานเต็มแบบละเอียดเมื่อเจอ Error แล้วอยากดีบัก | เติม `--full` ท้าย `validate_spvc_docx.py` หรือ `--no-compact` ท้าย `inspect_source_data.py` | ใช้เฉพาะตอนดีบัก |

### ชุดคำสั่ง Copy-Paste ครบวงจร (สำหรับงานเอกสารครั้งหน้า)

```powershell
# 1) ตรวจความพร้อมไฟล์ต้นฉบับก่อนสร้าง Word (Sandbox-Safe, ~83 tok)
python SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py --input SPVC_Document/output/college_finance_project.yaml --compact

# 2) ตรวจรูปภาพทั้งหมดในโฟลเดอร์โดยไม่ใช้ Vision (~731 tok)
python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py SPVC_Document/output/figures

# 3) ส่งออก PDF อย่างเดียว 0 PNGs (~59 tok)
python SPVC_Document/spvc-project-doc/scripts/export_and_render_pdf.py --docx SPVC_Document/output/SPVC_Project_Report_CollegeFinanceGodApp.docx --pdf SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf --update-docx --export-only --summary-compact

# 4) Gate A: ตรวจ OOXML + PDF + สารบัญ + ฟอนต์ + หน้าว่าง/ล้น (~102 tok)
python SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py --input SPVC_Document/output/SPVC_Project_Report_CollegeFinanceGodApp.docx --pdf SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf --compact

# 5) Gate B: ตรวจภาพรวม PDF และส่วนหน้า 1-12 แบบ Zero-Vision (~1,851 tok รวม 2 คำสั่ง)
python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf --info
python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf --layout --pages 1-12
```

> **ทิปเวลาสั่ง AI ในโปรเจคอื่น:** แค่พิมพ์เพิ่ม 1 ประโยคในคำสั่งของคุณว่า *"ห้ามใช้ read_file เปิด PDF หรือรูปภาพโดยตรง ให้เขียน/รันสคริปต์ Python (`pypdfium2` / `Pillow` / `lxml`) ดึงข้อมูลสรุปแบบ Compact JSON แทน"* — เพียงเท่านี้ AI ก็จะประหยัด Token ได้มหาศาลในทุกงานครับ!

---

## ส่วนที่ 5: หลักคิด 5 ข้อที่เอาไปประยุกต์ใช้ได้กับทุกโปรเจคและทุกสกิล (Reusable Mental Model)

หลักการ Zero-Vision ไม่ได้ใช้ได้แค่กับรายงาน SPVC แต่เป็น **แบบแผนวิศวกรรม (Design Pattern)** สำหรับสร้าง AI Workflow ที่ทั้ง **ถูกกว่า เร็วกว่า และแม่นกว่า** ในทุกโปรเจค:

1. **"Code Inspects, AI Decides" (ให้โค้ดวัดผล ให้ AI ตัดสินใจ):**
   งานนับจำนวน, วัดพิกเซล, เช็กหน้าว่าง, เช็กฟอนต์, เทียบเลขหน้า, เช็กไฟล์เสีย เป็นงานคณิตศาสตร์ที่ Python ทำได้เร็วกว่า 100 เท่า แม่นยำ 100% และฟรี Token 100% — เก็บ Token ของ AI ไว้ใช้กับงานที่ AI เก่งจริง เช่น การเรียบเรียงเนื้อหา วิเคราะห์โครงสร้าง และตัดสินใจแก้ปัญหา
2. **"Extract Once to Markdown" (สกัดเอกสารอ้างอิงเป็น Markdown แค่ครั้งเดียว):**
   ไฟล์ PDF คู่มือ, กฎระเบียบ, หรือเอกสารสเปกที่เนื้อหาไม่ค่อยเปลี่ยน ให้แปลงเป็น `.md` เก็บไว้ครั้งเดียว (เหมือน [คู่มือการสร้างและฟอรแมท.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/%E0%B8%84%E0%B8%B9%E0%B9%88%E0%B8%A1%E0%B8%B7%E0%B8%AD%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%AA%E0%B8%A3%E0%B9%89%E0%B8%B2%E0%B8%87%E0%B9%81%E0%B8%A5%E0%B8%B0%E0%B8%9F%E0%B8%AD%E0%B8%A3%E0%B9%81%E0%B8%A1%E0%B8%97.md)) อย่าให้ AI แกะ PDF ซ้ำทุกเซสชัน
3. **"Filter Before Returning to LLM" (กรองและจำกัดขนาดก่อนส่งกลับให้ AI):**
   เวลาสคริปต์อ่านข้อมูลใหญ่ๆ (เช่น PDF 55 หน้า หรือโฟลเดอร์ 12 รูป) ให้กรองเฉพาะสิ่งที่ถาม (`--search`, `--pages`), ตัดรายการที่ปกติออก (เช่น `--compact` ของ Linter ซ่อนภาพที่ผ่านแล้ว), และใส่เพดาน `--max-chars` เสมอ
4. **"Safe & Compact by Default" (ออกแบบค่าเริ่มต้นให้ปลอดภัยและประหยัดเสมอ):**
   อย่าหวังว่า AI จะจำได้ว่าต้องเติม `--compact` หรือ `--export-only` ทุกครั้ง ให้ตั้งค่าที่ประหยัด Token ที่สุดเป็น **Default** แล้วค่อยมี `--full` / `--render-only` สำหรับกรณีพิเศษเท่านั้น
5. **"Enforce Policy with Automated Tests" (ล็อกนโยบายด้วย `pytest` กันลืมในอนาคต):**
   อย่าวางใจแค่คำเตือนใน `SKILL.md` ให้เขียนเทสต์อัตโนมัติ (อย่างคลาส `TestDocsAndPolicyGuardrails` ใน [test_spvc_pipeline.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/tests/test_spvc_pipeline.py)) คอยตรวจว่าไม่มีใครเผลอเพิ่มช่องโหว่ Vision หรือพิมพ์ `--flag` ผิดกลับเข้ามาในเอกสาร

---

## เอกสารและสคริปต์ที่เกี่ยวข้อง (อ่านต่อเพิ่มเติม)

- **รายงานสรุปเชิงเทคนิคฉบับเต็ม (อัปเกรด v1.2 → v2.2 & หลักฐาน 55 Tests):** [SPVC_SKILL_UPGRADE_AND_ANTI_REGRESSION_REPORT.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/SPVC_SKILL_UPGRADE_AND_ANTI_REGRESSION_REPORT.md)
- **รายงาน Audit เดิม (ก่อนอัปเกรด):** [SPVC_SKILL_AUDIT_AND_IMPROVEMENT_PROPOSAL.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/SPVC_SKILL_AUDIT_AND_IMPROVEMENT_PROPOSAL.md)
- **คู่มือหลักของสกิล (v2.2):** [SKILL.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/SKILL.md)
- **สคริปต์ Zero-Vision Inspector:** [inspect_source_data.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py)
- **สคริปต์ตรวจมาตรฐาน Gate A (OOXML + PDF):** [validate_spvc_docx.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py)
- **สคริปต์ส่งออก PDF แบบ Safe-by-Default:** [export_and_render_pdf.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/export_and_render_pdf.py)
- **สคริปต์ตรวจความพร้อมก่อนสร้าง (Pre-Flight Linter):** [lint_spvc_input.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py)
- **ชุดทดสอบป้องกันความถดถอย (55 Tests):** [test_spvc_pipeline.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/tests/test_spvc_pipeline.py)
