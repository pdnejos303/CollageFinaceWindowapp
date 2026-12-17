# SPVC / OVEC Front Matter Reference (`front_matter.md`)

> **Scope & Progressive Disclosure Rule:** Read `project_context.md` first (for locked `project_title_th`, `project_title_en`, `level`, `document_mode`, `authors`, `sign_off`, `advisors`, `sample_size_n`, and `switches`). Read **this file** ONLY when authoring or auditing `meta.yaml` front-matter sections (`metadata`, `abstract_th`, `abstract_en`, `acknowledgement`, TOC/LOT/LOF). Do **NOT** read unrelated chapter reference files (`ch1`–`ch6`, `back_matter.md`) unless actively editing them.
>
> **Strict Zero-Vision Policy:** **NEVER** call `read_file` or Vision tools on `.pdf`, `.png`, `.jpg`, `.jpeg`, or `.webp` files — including `logo_path` images, rendered pages, or the raw OVEC PDF (`4. คู่มือฯ.pdf`). Read `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` for OVEC rules and inspect logo images programmatically via `python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <image_or_dir>`.

---

## 1. Front Matter Sequence, Page Numbering & Mode Differences

| Order | Thai Section Name | `meta.yaml` Key | Page Number | Page Ceiling | Enabled By Default |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 | **ปกนอก** (Outer Cover) | `metadata` | Unnumbered | **1 page** | Always (`report`, `proposal`, `manual`) |
| 2 | **ปกใน / ปกรอง** (Inside Cover) | `metadata` | Unnumbered | **1 page** | `document_mode: "report"` only |
| 3 | **หน้าอนุมัติ** (Approval Sheet) | `metadata.approval` | `ก` *(or none)* | **1 page** | `include_approval_page: true` (SPVC ปวส.) |
| 4 | **บทคัดย่อ (ภาษาไทย)** | `abstract_th` | `ข` *(or none)* | **1 page** | `document_mode: "report"` |
| 5 | **Abstract (English)** | `abstract_en` | `ค` *(or none)* | **1 page** | `include_english_abstract: true` (SPVC ปวส.) |
| 6 | **กิตติกรรมประกาศ** | `acknowledgement` | `ง` *(or none)* | **1 page** | `include_acknowledgement: true` (SPVC ปวส.) |
| 7 | **สารบัญ** (TOC) | Auto Word field | `จ`... *(or none)* | Auto (`(ต่อ)`) | `include_toc: true` (`report`, `manual`) |
| 8 | **สารบัญตาราง** (LOT) | Auto Word field | Cont. Thai letter | Auto (`(ต่อ)`) | `include_list_of_tables: true` (`report`, `manual`) |
| 9 | **สารบัญภาพ** (LOF) | Auto Word field | Cont. Thai letter | Auto (`(ต่อ)`) | `include_list_of_figures: true` (`report`, `manual`) |

### ปวช. vs. ปวส. & OVEC Baseline Differences
- **SPVC ปวส. (`--level pws`, Full Research Report):** Uses `front_matter_page_numbers: "thaiLetters"` (`ก, ข, ค, ...` top-right), `course_code_th: "3xxxx-8501 โครงงาน"` (or college-specific `3xxxx-xxxx`), `level_th: "ประกาศนียบัตรวิชาชีพชั้นสูง (ปวส.)"`, and enables Approval + Abstract EN + Acknowledgement (`true`).
- **OVEC ปวช. (`--level pwch`, OVEC p. 78 Baseline):** Uses `course_code_th: "2xxxx-8501 โครงงาน"`, `level_th: "ประกาศนียบัตรวิชาชีพ (ปวช.)"`. OVEC p. 78 baseline includes Cover, Inside Cover, Abstract TH, TOC, LOT, LOF with `front_matter_page_numbers: "none"`; confirm with the advisor before disabling Approval/Abstract EN/Acknowledgement.
- **Document Modes (`settings.document_mode`):**
  - `"report"` → Full Front Matter (pages 1–9 above).
  - `"proposal"` → Outer Cover only (skips Inside Cover, Approval, Abstracts, Ack, TOC/LOT/LOF).
  - `"manual"` → Outer Cover + TOC + LOT + LOF (skips Inside Cover, Approval, Abstracts, Ack).

---

## 2. Exact `meta.yaml` Field Contract

All front-matter content lives in `meta.yaml` (or the root of a single-file `.yaml`). **Never** edit Python layout code to change front-matter text — supply clean fields below and let `generate_spvc_docx.py` render strict SPVC/OVEC typography automatically.

### A. `metadata` Keys
| Key | Required | Rules & Auto-Formatting Behavior |
| :--- | :---: | :--- |
| `college_name_th` | **Yes** | Official Thai college name (e.g., `"วิทยาลัยอาชีวศึกษาสุพรรณบุรี"`). |
| `college_name_en` | Rec. | Official English college name (used on English Abstract). |
| `office_th` | Rec. | Default: `"สำนักงานคณะกรรมการการอาชีวศึกษา กระทรวงศึกษาธิการ"`. |
| `logo_path` | Opt. | Relative path to PNG/JPG emblem (e.g., `"../user_inputs/images/01_college_logo/logo.png"`). Leave `""` to render a clean bordered `[ตราสัญลักษณ์ สถานศึกษา]` box. Audit real logos with `inspect_source_data.py` (**never** `read_file`). |
| `document_type_th` | Rec. | `"รายงานโครงงานพัฒนาสมรรถนะวิชาชีพ"` (`report`), `"แบบเสนอโครงงานพัฒนาสมรรถนะวิชาชีพ"` (`proposal`), or `"คู่มือการใช้งานระบบ"` (`manual`). |
| `project_title_th` | **Yes** | Exact Thai project title matching `project_context.md`. Rendered `20 pt` bold centered on covers. |
| `project_title_en` | Rec. | Exact English project title (`18 pt` bold centered on covers, Title Case). |
| `level_th` | **Yes** | `"ประกาศนียบัตรวิชาชีพชั้นสูง (ปวส.)"` or `"ประกาศนียบัตรวิชาชีพ (ปวช.)"`. |
| `department_th` | **Yes** | e.g., `"สาขาวิชาเทคโนโลยีสารสนเทศ สาขางานคอมพิวเตอร์โปรแกรมเมอร์"`. *(Note: On Abstract TH, the generator automatically strips a leading `"สาขาวิชา"` so it never prints `"สาขาวิชา สาขาวิชา..."`.)* |
| `department_en` | Opt. | English department name (if omitted, `Department` row is cleanly skipped on Abstract EN). |
| `course_code_th` | Rec. | e.g., `"30901-8501 โครงงาน"` (generator auto-prepends `"รายวิชา "` if absent). |
| `semester_th` | Rec. | e.g., `"ภาคเรียนที่ 2"` (or `"2"` — generator avoids duplicating `"ภาคเรียนที่"`). |
| `academic_year_th` | Rec. | e.g., `"2569"` (prefer bare 4-digit B.E. year; generator prepends `"ปีการศึกษา "` on covers and strips duplicates on Abstract TH). |
| `academic_year_en` | Rec. | e.g., `"2026"` (prefer bare 4-digit C.E. year matching `academic_year_th - 543`). |
| `authors` | **Yes** | Non-empty list of `{name_th, name_en, student_id, role, bio}`. Inside cover appends `รหัสนักศึกษา <student_id>`. |
| `advisors` | Rec. | List of `{role, name, name_en?}`. Omit co-advisor if none — **NEVER** write `"(ถ้ามี)"`! |
| `approval` | Rec. | Mapping with `committee` (list of `{role, name}`), `department_head` (`{role, name}`), `director` (`{role, name}`), `approval_date_th`. |

---

## 3. Section-by-Section Rules & Copy-Ready Examples

### 3.1 ปกนอก & ปกใน (Outer Cover & Inside Cover)
- **Outer Cover:** Logo (max height `1.35 in`, max width `2.2 in`, or placeholder box) → Thai title (`20 pt` bold) → English title (`18 pt` bold) → `โดย` → Author names (no student IDs) → Institutional footer block (`รายงานโครงงานพัฒนาสมรรถนะวิชาชีพนี้เป็นส่วนหนึ่งของการศึกษา`, course, level + department, college, OVEC office, semester + year).
- **Inside Cover (`is_inside: true`):** No logo (starts with 2 blank lines) → Thai & English title → `โดย` → Author names **with `รหัสนักศึกษา`** → **`ครูที่ปรึกษาโครงงาน`** listing every advisor (`ชื่อ (บทบาท)`) → Institutional footer block.
- **Solo vs. Group `role`:** Solo author uses `"ผู้จัดทำ"`; group uses `"หัวหน้ากลุ่ม"`, `"รองหัวหน้ากลุ่ม"`, `"สมาชิก"` (or `"ผู้จัดทำโครงงาน"`).
- **1-Page Ceiling:** Keep titles concise (1–3 lines) and list up to 5 authors cleanly so neither cover spills to page 2.

```yaml
metadata:
  college_name_th: "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"
  college_name_en: "Suphanburi Vocational College"
  office_th: "สำนักงานคณะกรรมการการอาชีวศึกษา กระทรวงศึกษาธิการ"
  logo_path: ""   # ใส่พาธไฟล์ตราสัญลักษณ์จริง เช่น "figures/college_logo.png" เมื่อมีไฟล์
  document_type_th: "รายงานโครงงานพัฒนาสมรรถนะวิชาชีพ"
  project_title_th: "การพัฒนาระบบออกใบเสร็จรับเงินค่าเทอมแบบเดสก์ท็อป สำหรับงานการเงินและบัญชี วิทยาลัยอาชีวศึกษาสุพรรณบุรี"
  project_title_en: "Development of a Desktop Tuition Receipt System for the Finance and Accounting Office, Suphanburi Vocational College"
  level_th: "ประกาศนียบัตรวิชาชีพชั้นสูง (ปวส.)"
  department_th: "สาขาวิชาเทคโนโลยีสารสนเทศ สาขางานคอมพิวเตอร์โปรแกรมเมอร์"
  department_en: "Information Technology (Computer Programmer)"
  course_code_th: "30901-8501 โครงงาน"
  semester_th: "ภาคเรียนที่ 2"
  academic_year_th: "2569"
  academic_year_en: "2026"
  authors:
    - name_th: "นายสมชาย ใจดี"
      name_en: "Mr. Somchai Jaidee"
      student_id: "68309010001"
      role: "หัวหน้ากลุ่ม"
    - name_th: "นางสาวสมหญิง รักเรียน"
      name_en: "Ms. Somying Rakrian"
      student_id: "68309010002"
      role: "สมาชิก"
  advisors:
    - role: "ครูที่ปรึกษาโครงงาน"
      name: "นายณัญ กุลรัตน์"
      name_en: "Mr. Nan Kunrat"
    - role: "ครูประจำวิชาโครงงาน"
      name: "[กรอกข้อมูลจริง: ชื่อ-สกุล ครูประจำวิชาโครงงาน]"
      name_en: "[Fill: Course Instructor Name]"
```

---

### 3.2 หน้าอนุมัติ (`ใบรับรองโครงงานพัฒนาสมรรถนะวิชาชีพ` — Page `ก`)
- **Strict 1-Page Ceiling:** The generator automatically uses a compact `15 pt` metadata table, a single continuous Thai approval paragraph (never insert manual `\n` inside it), a blank line above `คณะกรรมการสอบโครงงาน`, a 3-column signature row (`14.0 pt`) when `committee` has 3 members (or 2-column `14.5 pt` rows otherwise), a `ผู้อนุมัติ` block (`department_head` + `director`), and a `10 pt` spacer above `วันที่อนุมัติ`.
- **Original Wet Signatures (OVEC p. 83):** Every bound printed copy MUST bear original handwritten committee signatures — never embed scanned fake signature images.
- **Honest Placeholder Rule:** Never invent committee or director names; use `[กรอกข้อมูลจริง: ...]` until confirmed via `user_inputs/01_ข้อมูลโครงงานและผู้จัดทำ.txt`.

```yaml
  approval:
    committee:
      - role: "ประธานกรรมการสอบโครงงาน"
        name: "[กรอกข้อมูลจริง: ชื่อ-สกุล ประธานกรรมการ]"
      - role: "กรรมการสอบโครงงาน"
        name: "[กรอกข้อมูลจริง: ชื่อ-สกุล กรรมการ]"
      - role: "กรรมการและเลขานุการ"
        name: "นายณัญ กุลรัตน์"
    department_head:
      role: "หัวหน้าแผนกวิชาเทคโนโลยีสารสนเทศ"
      name: "[กรอกข้อมูลจริง: ชื่อ-สกุล หัวหน้าแผนกวิชา]"
    director:
      role: "ผู้อำนวยการวิทยาลัยอาชีวศึกษาสุพรรณบุรี"
      name: "[กรอกข้อมูลจริง: ชื่อ-สกุล ผู้อำนวยการสถานศึกษา]"
    approval_date_th: "[กรอกข้อมูลจริง: วันที่ ... เดือน ... พ.ศ. 2569]"
```

---

### 3.3 บทคัดย่อภาษาไทย (`abstract_th` — Page `ข`) & Abstract ภาษาอังกฤษ (`abstract_en` — Page `ค`)
- **Strict 1-Page Ceiling EACH:** Keep each abstract to **1–2 focused paragraphs** (~180–260 words / ~15–20 lines at `16 pt`) so the metadata KV table + paragraphs + hanging-indent `คำสำคัญ:`/`Keywords:` fit comfortably on 1 A4 page with zero overflow to a second page.
- **Required 4-Part Academic Formula:**
  1. **วัตถุประสงค์ (Purpose):** Restate all Ch. 1.2 objectives concisely in one opening sentence (`โครงงานวิจัยนี้มีวัตถุประสงค์เพื่อ (1) ... (2) ... และ (3) ...`).
  2. **วิธีดำเนินการและเครื่องมือ (Methodology & Tech):** Verified tech stack, core modules/architecture, sample size `N` and sampling method (matching `project_context.md` & Ch. 3.1).
  3. **ผลการทดสอบและประเมินผล (Key Results):** Concrete verified technical/test metrics (e.g., 100% pass rate, latency) AND user satisfaction (`Mean`, `S.D.`, interpretation matching the locked Likert scale in Ch. 3.6) — use honest `[กรอกข้อมูลจริง: ...]` / `[Fill: ...]` if field survey data is pending.
  4. **คำสำคัญ / Keywords:** 3–5 domain/technical terms (no trailing period; generator applies hanging indent automatically).
- **100% TH ↔ EN Numeric & Factual Parity:** Every count (modules, DB tables, test cases, pass rate, sample `N`, Mean, S.D., year) MUST match identically between `abstract_th`, `abstract_en`, `project_context.md`, and Chapters 1–5.
- **Academic Tone:** Use third-person / formal Thai (`โครงงานวิจัยนี้...`, `ผลการวิจัยพบว่า...`); **NEVER** use first-person colloquialisms (`เรา`, `พวกเรา`, `ผม`, `ดิฉัน`).

```yaml
abstract_th:
  paragraphs:
    - "โครงงานวิจัยนี้มีวัตถุประสงค์เพื่อ (1) ออกแบบและพัฒนาระบบออกใบเสร็จรับเงินค่าเทอมแบบเดสก์ท็อปสำหรับงานการเงินและบัญชี วิทยาลัยอาชีวศึกษาสุพรรณบุรี (2) ทดสอบประสิทธิภาพและความถูกต้องเชิงฟังก์ชันของระบบ และ (3) ประเมินความพึงพอใจของผู้ใช้งาน ระบบพัฒนาด้วยภาษาไพธอน (Python 3.12), CustomTkinter และฐานข้อมูล SQLite 3 โหมด WAL (11 ตาราง 17 ดัชนี) ครอบคลุม 8 โมดูลหลัก ได้แก่ แดชบอร์ดการเงิน การออกใบเสร็จรายบุคคลและยกห้องเรียน บัตรลงทะเบียนรายวิชา (อศท.28) ฐานข้อมูลนักศึกษา ทะเบียนประวัติใบเสร็จพร้อมการยกเลิกแบบรักษาหลักฐาน (Soft-Void) คลังภาพใบเสร็จ และการสำรอง/กู้คืนข้อมูล พร้อมระบบควบคุมสิทธิ์ตามบทบาท (RBAC) การปกปิดข้อมูลส่วนบุคคล (PDPA) และลูกโซ่แฮช SHA-256"
    - "ผลการทดสอบอัตโนมัติด้วย Pytest จำนวน 8 ชุดทดสอบ (174 กรณีทดสอบ) ผ่านครบทั้งหมดร้อยละ 100.00 และการออกใบเสร็จยกห้องเรียน 30 ฉบับพร้อมส่งออกไฟล์ PDF ใช้เวลาเฉลี่ย 0.28 วินาที ผลการประเมินความพึงพอใจจากกลุ่มตัวอย่างจำนวน [กรอกข้อมูลจริง: N] คน โดยใช้แบบสอบถามมาตราส่วนประมาณค่า 5 ระดับ พบว่าผู้ใช้งานมีความพึงพอใจโดยรวมอยู่ในระดับ [กรอกข้อมูลจริง: มากที่สุด/มาก] (ค่าเฉลี่ย = [กรอกข้อมูลจริง: ค่าเฉลี่ย], ส่วนเบี่ยงเบนมาตรฐาน = [กรอกข้อมูลจริง: ค่า S.D.])"
  keywords:
    - "ระบบออกใบเสร็จรับเงินค่าเทอม"
    - "งานการเงินและบัญชี"
    - "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"
    - "ฐานข้อมูลเอสคิวแอลไลต์โหมด WAL"
    - "ลูกโซ่แฮช SHA-256"

abstract_en:
  paragraphs:
    - "This research project aimed to (1) design and develop a desktop tuition receipt system for the Finance and Accounting Office of Suphanburi Vocational College, (2) verify system accuracy and performance, and (3) evaluate user satisfaction. Developed using Python 3.12, CustomTkinter, and SQLite 3 in WAL mode (11 tables, 17 indexes), the application integrates 8 core modules: Executive Financial Dashboard, Individual and Batch Classroom Receipt Issuance, OST.28 Course Registration, Student Database, Receipt Register with Soft-Void, In-App Receipt Gallery, and System Backup/Restore, secured with Role-Based Access Control (RBAC), PDPA data masking, and a SHA-256 hash chain."
    - "Automated verification via Pytest across 8 test suites (174 test cases) achieved a 100.00% pass rate, and a 30-student classroom batch benchmark with PDF export averaged 0.28 seconds. User satisfaction evaluation with [Fill: N] respondents on a 5-point Likert scale yielded an overall rating of [Fill: Highest/High] (Mean = [Fill: Mean], S.D. = [Fill: S.D.])."
  keywords:
    - "Tuition Receipt System"
    - "Finance and Accounting Office"
    - "Suphanburi Vocational College"
    - "SQLite WAL Mode"
    - "SHA-256 Hash Chain"
```

---

### 3.4 กิตติกรรมประกาศ (`acknowledgement` — Page `ง`)
- **Strict 1-Page Ceiling:** 2–3 concise formal paragraphs + bottom-right sign-off.
- **Standard Gratitude Order:** (1) ครูที่ปรึกษาโครงงานและครูประจำวิชา → (2) ผู้บริหารสถานศึกษา หัวหน้าแผนกวิชา คณะกรรมการสอบโครงงาน และผู้เชี่ยวชาญตรวจสอบความเที่ยงตรง (IOC) → (3) เจ้าหน้าที่/กลุ่มตัวอย่างที่ให้ข้อมูลและทดลองใช้งาน → (4) บิดามารดา ครอบครัว และเพื่อนร่วมชั้นเรียน → Closing sentence expressing hope that the project benefits the institution and future learners.
- **HARD Solo vs. Group Rule (Linter & Validator Enforced!):**
  - `len(metadata.authors) == 1` → **MUST** use `sign_off: "ผู้จัดทำ"` (and `"ผู้จัดทำ"` inside paragraphs).
  - `len(metadata.authors) >= 2` → **MUST** use `sign_off: "คณะผู้จัดทำ"` (and `"คณะผู้จัดทำ"` inside paragraphs).

```yaml
# ตัวอย่างสำหรับกลุ่ม (2 คนขึ้นไป)
acknowledgement:
  paragraphs:
    - "รายงานโครงงานพัฒนาสมรรถนะวิชาชีพฉบับนี้สำเร็จลุล่วงไปด้วยดี ด้วยความอนุเคราะห์และความกรุณาอย่างยิ่งจาก นายณัญ กุลรัตน์ ครูที่ปรึกษาโครงงาน และ [กรอกข้อมูลจริง: ชื่อ-สกุล ครูประจำวิชาโครงงาน] ครูประจำวิชาโครงงาน ที่ได้กรุณาให้คำปรึกษา แนะนำแนวทางการออกแบบระบบ ตรวจทานแก้ไขข้อบกพร่อง และติดตามดูแลการเขียนรายงานวิจัยอย่างใกล้ชิดตลอดระยะเวลาการดำเนินงาน"
    - "ขอขอบพระคุณผู้บริหาร หัวหน้าแผนกวิชา คณะกรรมการสอบโครงงาน และผู้เชี่ยวชาญทุกท่านที่ได้กรุณาตรวจสอบความเที่ยงตรงเชิงเนื้อหาของเครื่องมือวิจัย รวมถึงเจ้าหน้าที่งานการเงินและบัญชี วิทยาลัยอาชีวศึกษาสุพรรณบุรี ที่ได้อนุเคราะห์ข้อมูลแบบฟอร์มและร่วมทดลองใช้งานระบบ ตลอดจนขอขอบพระคุณบิดามารดา ครอบครัว และเพื่อนร่วมชั้นเรียนที่เป็นกำลังใจและให้การสนับสนุนอย่างดียิ่ง"
    - "คณะผู้จัดทำหวังเป็นอย่างยิ่งว่ารายงานโครงงานและระบบที่พัฒนาขึ้นฉบับนี้จะเป็นประโยชน์ต่อการปฏิบัติงานของสถานศึกษาและเป็นแนวทางสำหรับผู้สนใจศึกษาพัฒนาต่อยอดในอนาคต"
  sign_off: "คณะผู้จัดทำ"
```

```yaml
# ตัวอย่างสำหรับผู้จัดทำคนเดียว (Solo Author: len(authors) == 1)
acknowledgement:
  paragraphs:
    - "รายงานโครงงานพัฒนาสมรรถนะวิชาชีพฉบับนี้สำเร็จลุล่วงไปด้วยดี ด้วยความอนุเคราะห์จาก [กรอกข้อมูลจริง: ชื่อ-สกุล ครูที่ปรึกษาโครงงาน] ครูที่ปรึกษาโครงงาน ที่ได้กรุณาให้คำปรึกษาแนะนำและตรวจแก้ไขข้อบกพร่องตลอดการดำเนินงาน"
    - "ขอขอบพระคุณผู้บริหาร คณะครู แผนกวิชา กลุ่มตัวอย่างที่ร่วมประเมินระบบ ตลอดจนบิดามารดาและครอบครัวที่ให้การสนับสนุนด้วยดีเสมอมา ผู้จัดทำหวังเป็นอย่างยิ่งว่าโครงงานฉบับนี้จะเป็นประโยชน์ต่อผู้สนใจศึกษาต่อไป"
  sign_off: "ผู้จัดทำ"
```

---

### 3.5 สารบัญ / สารบัญตาราง / สารบัญภาพ (Auto-Generated Word Fields)
- **Zero Manual Page Typing:** Never hardcode TOC/LOT/LOF tables in Markdown. Enable via `settings`:
  ```yaml
  settings:
    include_toc: true
    include_list_of_tables: true
    include_list_of_figures: true
  ```
- **How Headings, Tables & Figures Enter TOC/LOT/LOF:**
  - `สารบัญ` collects `Heading 1` (บทที่ / บทคัดย่อ / กิตติกรรมประกาศ / บรรณานุกรม / ภาคผนวก / ประวัติผู้จัดทำ), `Heading 2` (`## 1.1`), and `Heading 3` (`### 1.4.1`).
  - **Prevent TOC Pollution:** Add `<!-- in_toc=false -->` above any bold lead-in sentence (e.g., `### โครงงานวิจัยฉบับนี้มีวัตถุประสงค์เพื่อ`) so it is NOT listed in `สารบัญ`.
  - `สารบัญตาราง` collects every `SPVC Table Caption` (`ตารางที่ X ...` / `ตาราง X ...`); continuation tables (`ตารางที่ X (ต่อ)`) are automatically excluded.
  - `สารบัญภาพ` collects every `SPVC Figure Caption` (`ภาพที่ X ...`).
- **Refresh Page Numbers:** Word fields require updating via `export_and_render_pdf.py --docx <out.docx> --pdf <out.pdf> --update-docx --export-only --summary-compact` so all page numbers and `(ต่อ)` continuation headers (`y >= 1.50 in`) match 100%.

---

## 4. Mandatory Do / Don't Pitfalls

| ✅ DO | ❌ DON'T |
| :--- | :--- |
| Keep Cover, Inside Cover, Approval, Abstract TH, Abstract EN, and Acknowledgement each strictly $\le 1$ page. | Write 400+ word abstracts or multi-line `\n` breaks inside Approval that spill 1–2 lines onto a second page. |
| Match `acknowledgement.sign_off` strictly to author count (`"ผู้จัดทำ"` for 1 author, `"คณะผู้จัดทำ"` for $\ge 2$). | Leave `"คณะผู้จัดทำ"` on a solo project (triggers `lint_spvc_input.py` warning and validator check). |
| Keep bare `"2569"` / `"2026"` or clean `department_th` without redundant prefixes; verify TH ↔ EN numeric parity. | Leave `"(ถ้ามี)"` in advisor roles or project titles (fails `lint_spvc_input.py` `DRAFT_HEADING_RE` error). |
| Use honest `[กรอกข้อมูลจริง: ...]` / `[Fill: ...]` placeholders when committee or survey data is not yet collected. | Fabricate director names, committee names, approval dates, or fake Mean/S.D. values. |
| Audit `logo_path` images with `inspect_source_data.py <image>` (Zero-Vision). | Call `read_file` on `.png`/`.jpg` logos or `.pdf` outputs. |

---

## 5. Pre-Flight Self-Check Checklist (`front_matter.md`)

- [ ] `project_title_th`, `project_title_en`, `level_th`, `department_th`, `authors`, `advisors`, and 5 SPVC-vs-OVEC switches match `project_context.md` 100%.
- [ ] Zero `"(ถ้ามี)"`, `"TODO"`, `"TBD"`, or forbidden symbols (`✓`, `☐`, emojis) in `metadata`, `abstract_th`, `abstract_en`, or `acknowledgement`.
- [ ] `abstract_th` and `abstract_en` have 100% identical numbers (modules, tables, test cases, sample `N`, Mean, S.D.) and fit on 1 page each.
- [ ] `acknowledgement.sign_off` matches `len(metadata.authors)` (`"ผู้จัดทำ"` vs. `"คณะผู้จัดทำ"`), and prose uses consistent academic Thai phrasing.
- [ ] Sample size `N` in `abstract_th`/`abstract_en` does NOT contradict Ch. 1.4 / Ch. 3.1 / Ch. 4.3 (never mix hardcoded `N` with unfilled `[กรอกข้อมูลจริง: N]`).
- [ ] `logo_path` (if non-empty) exists and passes `inspect_source_data.py` with clean DPI/dimensions.
- [ ] Pre-flight `lint_spvc_input.py --input <dir> --compact` returns `error_count: 0`.
