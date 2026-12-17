---
# SPVC / OVEC Project Context — Single Source of Truth (Cross-Chapter Bridge)
# MANDATORY: Read this file + ONLY the single references/<target>.md for the active chapter.
# ZERO-VISION: NEVER call read_file on .pdf/.png/.jpg; use validate_spvc_docx.py --pdf & inspect_source_data.py.
project_title_th: "[กรอกข้อมูลจริง: ชื่อโครงงานภาษาไทย]"
project_title_en: "[Fill: Project Title in English]"
level: "pws"                                # "pws" (ปวส.) | "pwch" (ปวช.)
level_th: "ประกาศนียบัตรวิชาชีพชั้นสูง (ปวส.)"
document_mode: "report"                     # "report" | "proposal" | "manual"
department_th: "[กรอกข้อมูลจริง: สาขาวิชา]"
course_code_th: "[กรอกข้อมูลจริง: 3xxxx-8501 โครงงาน]"
semester_th: "[กรอกข้อมูลจริง: ภาคเรียนที่ 2]"
academic_year_th: "[กรอกข้อมูลจริง: 2569]"

# 5 Advisor Option Switches (confirmed in Stage 1; must match meta.yaml settings)
switches:
  font_name: "TH Sarabun New"               # "TH Sarabun New" | "TH SarabunPSK" | "Angsana New" | "Cordia New"
  front_matter_page_numbers: "thaiLetters"  # "thaiLetters" (ก, ข, ค...) | "none" (OVEC p.80)
  include_approval_page: true               # SPVC ปวส.: true | OVEC minimal: false
  include_english_abstract: true            # SPVC ปวส.: true | OVEC minimal: false
  include_acknowledgement: true             # SPVC ปวส.: true | OVEC minimal: false
  table_prefix: "ตารางที่"                  # "ตารางที่" (SPVC) | "ตาราง" (OVEC p.81)
  table_border_style: "full_grid"           # "full_grid" | "academic_double"
  heading_style: "numbered"                 # "numbered" (1.1-5.3) | "unnumbered" (OVEC p.80)
  allow_landscape: false                    # false = strict Portrait A4 throughout (default)

authors:
  - name_th: "[กรอกข้อมูลจริง: ชื่อ-สกุล ผู้จัดทำ]"
    student_id: "[กรอกข้อมูลจริง: รหัสนักศึกษา]"
    role: "ผู้จัดทำ"                        # solo: "ผู้จัดทำ" | group: "หัวหน้ากลุ่ม" / "สมาชิก"
sign_off: "ผู้จัดทำ"                        # solo: "ผู้จัดทำ" | group: "คณะผู้จัดทำ"
advisors:
  - "[กรอกข้อมูลจริง: ชื่อครูที่ปรึกษา]"

# Cross-Chapter Consistency Anchors (Ch.1 Objectives <-> Ch.4 Results <-> Ch.5 Conclusion <-> Abstract)
objectives:
  - "[กรอกข้อมูลจริง: 1. เพื่อออกแบบและพัฒนาระบบ...]"
  - "[กรอกข้อมูลจริง: 2. เพื่อทดสอบประสิทธิภาพและประเมินความพึงพอใจของผู้ใช้งาน]"

sample_group: "[กรอกข้อมูลจริง: อธิบายกลุ่มตัวอย่างและวิธีคัดเลือก]"
sample_size_n: "[กรอกข้อมูลจริง: N]"       # Replace with exact integer (e.g., 30) once confirmed; NEVER contradict chapters!
ioc_experts: 3
likert_scale_author: "บุญชม ศรีสะอาด (2560)" # "บุญชม ศรีสะอาด (2560)" (4.51-5.00) | "Best & Kahn (2006)" (4.21-5.00)
---

# Project Context — Cross-Chapter Consistency Anchor

> **วิธีใช้สำหรับ AI Agent (Progressive Disclosure):** ก่อนเขียนหรือแก้ไขบทใด ๆ ให้อ่านไฟล์นี้ร่วมกับ `references/<target>.md` **เฉพาะบทที่กำลังทำ 1 ไฟล์เท่านั้น** ห้ามอ่านทุกไฟล์ใน `references/` พร้อมกัน และ **ห้าม** ใช้ `read_file` กับไฟล์ `.pdf`/`.png`/`.jpg`

## 1. ขอบเขตโครงงาน (Scope — ใช้ตรงกันในบทที่ 1, 3, 4, 5)
- **ขอบเขตด้านฟังก์ชันและระบบ:** [กรอกข้อมูลจริง: สรุปโมดูลหลักที่พัฒนาจริงในโค้ด]
- **ขอบเขตด้านประชากรและกลุ่มตัวอย่าง:** ประชากร [กรอกข้อมูลจริง: จำนวน/กลุ่ม] | กลุ่มตัวอย่าง N = [กรอกข้อมูลจริง: N] คน
- **ขอบเขตด้านระยะเวลา (18 สัปดาห์):** [กรอกข้อมูลจริง: เดือน ... พ.ศ. ... – เดือน ... พ.ศ. ...]

## 2. เทคโนโลยีและโครงสร้างโค้ดจริง (Code-vs-Doc Truth Audit — Guardrail #11)
- **ภาษา / เฟรมเวิร์ก:** [กรอกข้อมูลจริง: เช่น Python 3.12 / CustomTkinter / FastAPI]
- **ฐานข้อมูลและตารางหลัก (DB Tables):** [กรอกข้อมูลจริง: ระบุชื่อตารางจริงใน schema, FK/Logical Ref, Indexes]
- **บทบาทผู้ใช้ (RBAC Roles) และ PDPA:** [กรอกข้อมูลจริง: เช่น Admin, Staff, Viewer + การปิดบังข้อมูลส่วนบุคคล]
- **สถิติโค้ดและผลทดสอบอัตโนมัติ (`pytest`):** [กรอกข้อมูลจริง: จำนวนไฟล์ .py, LOC, ผลการรัน pytest ผ่าน 100%]

## 3. เกณฑ์สถิติและการแปลผล (Statistical Attribution — Guardrail #8)
- **สูตรสถิติบทที่ 3.6 (OMML):** ร้อยละ ($P$), ค่าเฉลี่ย ($\bar{x}$), ส่วนเบี่ยงเบนมาตรฐาน ($S.D.$), ค่าดัชนีความสอดคล้อง ($IOC$)
- **เกณฑ์การแปลผล 5 ระดับที่เลือกใช้:** บุญชม ศรีสะอาด (2560 : 121) — `4.51–5.00` มากที่สุด | `3.51–4.50` มาก | `2.51–3.50` ปานกลาง | `1.51–2.50` น้อย | `1.00–1.50` น้อยที่สุด
  *(หากใช้ Best & Kahn (2006) ให้เปลี่ยน `likert_scale_author` ด้านบนและใช้ช่วง `4.21–5.00`, `3.41–4.20`, `2.61–3.40`, `1.81–2.60`, `1.00–1.80` ให้ตรงกันทั้งเล่ม)*

## 4. นิยามศัพท์เฉพาะ (Key Terms — ใช้คำศัพท์ตรงกันทุกบท)
- **[กรอกข้อมูลจริง: คำศัพท์ 1]:** [กรอกข้อมูลจริง: คำจำกัดความที่ใช้คงที่ทั้งเล่ม]
- **[กรอกข้อมูลจริง: คำศัพท์ 2]:** [กรอกข้อมูลจริง: คำจำกัดความที่ใช้คงที่ทั้งเล่ม]

## 5. ทะเบียนการอ้างอิง (Citation Keys — 1:1 Parity กับ `bibliography` ใน `meta.yaml`)
| Citation Key (ในเนื้อหา OVEC Author-Year) | แหล่งอ้างอิงในบรรณานุกรม | บทที่ใช้ |
| :--- | :--- | :---: |
| `(คณะกรรมการการอาชีวศึกษา, สำนักงาน. 2563 : 57)` | คณะกรรมการการอาชีวศึกษา, สำนักงาน. คู่มือการจัดโครงงานฯ | บทที่ 1, 3 |
| `(บุญชม ศรีสะอาด. 2560 : 121)` | บุญชม ศรีสะอาด. การวิจัยเบื้องต้น. พิมพ์ครั้งที่ 10, 2560 | บทที่ 3, 4 |
| `(Sommerville. 2016 : 30)` | Sommerville, Ian. Software Engineering. 10th ed., 2016 | บทที่ 2 |

## 6. ทะเบียนตารางและภาพ (Figure & Table `{{ref:id}}` Registry)
| ID (`{{ref:id}}`) | ประเภท | บทที่ | ชื่อตาราง / ชื่อภาพ | ไฟล์ภาพ (ถ้ามี) |
| :--- | :---: | :---: | :--- | :--- |
| `tbl_gantt_pws` | Table | 3 | แผนการดำเนินงานโครงงาน 18 สัปดาห์ | — |
| `tbl_likert` | Table | 3 | เกณฑ์การแปลผลค่าเฉลี่ยความพึงพอใจ (5 ระดับ) | — |
| `eq_mean` / `eq_sd` | Equation | 3 | สูตรค่าเฉลี่ยเลขคณิต / ส่วนเบี่ยงเบนมาตรฐาน | — |
| `[fig_...]` | Figure | 3 / 4 | [กรอกข้อมูลจริง: ชื่อแผนภาพ/ภาพหน้าจอ UI จริง] | `figures/...png` |
