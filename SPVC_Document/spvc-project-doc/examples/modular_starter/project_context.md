---
# SPVC Modular Starter — Project Context (Single Source of Truth)
# MANDATORY: Read this file + ONLY the single references/<target>.md for the active chapter.
# ZERO-VISION: NEVER call read_file on .pdf/.png/.jpg; use validate_spvc_docx.py --pdf & inspect_source_data.py.
project_title_th: "ระบบบันทึกและตรวจสอบเอกสารงานทะเบียนต้นแบบ"
project_title_en: "Prototype Registration Document Recording and Verification System"
level: "pws"
level_th: "ประกาศนียบัตรวิชาชีพชั้นสูง (ปวส.)"
document_mode: "report"
department_th: "สาขาวิชาเทคโนโลยีสารสนเทศ"
course_code_th: "30901-8501 โครงงาน"
semester_th: "ภาคเรียนที่ 2"
academic_year_th: "2569"

switches:
  font_name: "TH Sarabun New"
  front_matter_page_numbers: "thaiLetters"
  include_approval_page: true
  include_english_abstract: true
  include_acknowledgement: true
  table_prefix: "ตารางที่"
  table_border_style: "academic_double"
  heading_style: "numbered"
  allow_landscape: false

authors:
  - name_th: "[กรอกข้อมูลจริง: นายสมชาย ตัวอย่าง]"
    student_id: "[กรอกข้อมูลจริง: 67309010001]"
    role: "ผู้จัดทำ"
sign_off: "ผู้จัดทำ"
advisors:
  - "[กรอกข้อมูลจริง: อาจารย์ที่ปรึกษาโครงงาน]"

objectives:
  - "เพื่อออกแบบและพัฒนาระบบบันทึกและตรวจสอบเอกสารงานทะเบียนต้นแบบ"
  - "เพื่อทดสอบประสิทธิภาพและประเมินความพึงพอใจของผู้ใช้งานระบบ"

sample_group: "เจ้าหน้าที่และผู้เกี่ยวข้องงานทะเบียนแบบเจาะจง"
sample_size_n: "[กรอกข้อมูลจริง: N]"
ioc_experts: 3
likert_scale_author: "บุญชม ศรีสะอาด (2560)"
---

# Project Context — Modular Starter Example

## 1. ขอบเขตโครงงาน (Scope)
- **ฟังก์ชันหลัก:** บันทึกข้อมูลเอกสาร ค้นหา ออกรายงานสรุป และตรวจสอบสิทธิ์ผู้ใช้ (Admin / Staff)
- **กลุ่มตัวอย่างและระยะเวลา:** เจ้าหน้าที่งานทะเบียน N = [กรอกข้อมูลจริง: N] คน ระยะเวลา 18 สัปดาห์

## 2. เทคโนโลยีและโค้ดจริง (Code-vs-Doc Truth Audit)
- **ภาษา / ฐานข้อมูล:** Python 3.12, SQLite 3, Pytest
- **ตารางหลัก:** `documents`, `users`, `audit_logs`

## 3. ทะเบียนอ้างอิงและตาราง (`{{ref:id}}`)
- **Citations:** `(สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 : 57)`, `(บุญชม ศรีสะอาด. 2560 : 121)`, `(Sommerville. 2016 : 30)`
- **Refs:** `tbl_gantt_arrow`, `tbl_likert`, `eq_mean`, `eq_sd`
