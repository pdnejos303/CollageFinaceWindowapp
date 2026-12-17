# SPVC / OVEC Structure, Modular Layout, User Inputs & 100-Point Rubric (v2.2)

Distilled from `SPVC_Doucment.txt` (spelled `Doucment` on disk) and OVEC (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 57–85).
> **Zero-Vision Source Policy:** Read `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` — **NEVER** call `read_file` directly on the raw OVEC `.pdf` (`4. คู่มือการจัดโครงงานฯ.pdf`) or on any `.png`/`.jpg`/`.jpeg` file. Inspect other PDFs, images, or `.docx` via `inspect_source_data.py`.

---

## 1. Curriculum Context: ปวช. vs. ปวส. (OVEC pp. 58, 65–75)

| Aspect | ปวช. (2562) (`--level pwch\|pwc`) | ปวส. (2563) (`--level pws`) |
| --- | --- | --- |
| **Courses** | `2xxxx-8501` (`*-*-4`), `8502`/`8503` (`*-*-2`) | `3xxxx-8501` (`*-*-4`), `8502`/`8503` (`*-*-2`) |
| **Credits & Hours** | Sem 5/6; 1 cr $\ge 54$ hrs (4 cr = 216 hrs; 2 cr = 108 hrs) | Sem 3/4; same credit/hour rule |
| **Report Depth** | Condensed project report (OVEC p. 78) | Full 5-chapter research report (`1.1`–`5.3`, p. 75) |
| **Modes** | `--mode report \| proposal \| manual` | `--mode report \| proposal \| manual` |

**18-Week Schedule (pp. 72–73):** Phase 1 เตรียมการ (Wks 1–4: survey, literature, proposal) → Phase 2 ดำเนินงาน (Wks 5–14: Gantt execution, weekly logs, build/test, drafting) → Phase 3 นำเสนอ (Wks 15–18: demo, defense, revisions, grading).

---

## 2. Modular Folder Layout (Preferred)

Scaffold with `generate_spvc_docx.py --init-scaffold <dir> --level pws|pwch|pwc --mode report|proposal|manual`:
```text
<project_dir>/
  meta.yaml             # settings, metadata, abstracts, ack, bibliography, appendices
  chapters/ch01..05.md  # Markdown chapters (natural-sorted; or .yaml via !include)
  figures/              # High-DPI (>=200-300 DPI) diagrams & real UI screenshots
```
`chapters/*.md` syntax: `# บทที่ N`, `## 1.1`, `### 1.1.1`, inline (`**bold**`, `*italic*`, `^sup^`, `~sub~`, `{{ref:id}}`), lists (`- `, `1. `, `ก. `), quotes (`> `), GFM tables (`<!-- table: ... -->`), `![caption](rel.png){#id}`, fenced ` ```lang `, `$$ ... $$` OMML equations. Single-file YAML / `!include` supported. Audit `figures/` via `inspect_source_data.py <figures_dir>` (**never** `read_file` on images).

---

## 3. Project Report Structure

*(Exact typography, margins, spacing, and TOC/LOT/LOF metrics live in `references/spvc_formatting_rules.md`.)*

### A. ส่วนหน้า (Front Matter — 1 Page Each Except TOC/LOT/LOF)
1–2. **ปกหน้า & ปกใน** *(unnumbered)*: Logo (`logo_path`), TH/EN title, authors, advisors (no `(ถ้ามี)`), dept/college, term/year.
3. **หน้าอนุมัติ** (`ก`, `include_approval_page`): Single continuous paragraph (no `\n`), blank line above `คณะกรรมการสอบโครงงาน` & `วันที่อนุมัติ`, wet signatures.
4–5. **บทคัดย่อ (TH)** (`ข`) & **Abstract (EN)** (`ค`, `include_english_abstract`): 1 page each + keywords; verify EN/TH parity.
6. **กิตติกรรมประกาศ** (`ง`, `include_acknowledgement`): 1 page + bottom-right **`คณะผู้จัดทำ`** (group) or **`ผู้จัดทำ`** (solo).
7–9. **สารบัญ / สารบัญตาราง / สารบัญภาพ** (`จ`...): Auto Word fields, `(ต่อ)` headers, zero blank/sparse pages.

### B. ส่วนเนื้อหา (5 Chapters — Arabic `1..N`, Hidden on Opening Pages)

| SPVC ปวส. (`1.1`–`5.3`) | OVEC ปวช. p. 78 | Expected Content & Quality Checks |
| --- | --- | --- |
| **บทที่ 1 บทนำ** | **1. บทนำ** | Problem, purpose, scope, definitions, benefits |
| `1.1 ความเป็นมาฯ` | `1.1 ความเป็นมาฯ` | Context → real bottleneck (verified counts/citations) → rationale |
| `1.2 วัตถุประสงค์` | `1.2 วัตถุประสงค์` | Bold lead-in (`in_toc: false`) + 2–4 measurable objectives |
| `1.3 สมมติฐานฯ` *(no `(ถ้ามี)`)* | *(omitted)* | Testable hypotheses (omit entirely if unused) |
| `1.4 ขอบเขตฯ` | `1.3 ขอบเขตฯ` | `1.4.1`+: modules/RBAC, verified stack, sample, 18-week timeline |
| `1.5 นิยามศัพท์เฉพาะ` | `1.5 นิยามศัพท์` | Operational definitions of domain & technical terms (formal wording) |
| `1.6 ประโยชน์ฯ` | `1.4 ผลที่คาดฯ` | Concrete operational, institutional, and academic benefits |
| **บทที่ 2 เอกสารและงานวิจัยฯ** | **2. แนวคิดฯ** | `2.1` concepts w/ OVEC citations, `2.2` tech stack, `2.3` 3–5 real studies, `2.4` conceptual framework |
| **บทที่ 3 วิธีดำเนินการวิจัย** | **3. วิธีดำเนินการ** | `3.1` sample, `3.2` Context/Use Case/**Landscape ER**, `3.3` IOC, `3.4` 18-wk Gantt & budget, `3.5` data collection, `3.6` OMML formulas ($P, \bar{x}, S.D., IOC$) & exact Likert attribution |
| **บทที่ 4 ผลการวิเคราะห์ข้อมูล** | **4. ผลการดำเนินงาน** | `4.1` developed system + **real UI screenshots** (clean non-temp paths, B.E. dates) + verified LOC/table/index/FK counts, `4.2` 100% passing test suite & benchmark, `4.3` user satisfaction (honest placeholders), `4.4` synthesis per objective |
| **บทที่ 5 สรุปผล อภิปรายฯ** | **5. สรุปฯ** | `5.1` conclusions per objective, `5.2` discussion tied to Ch. 2 citations, `5.3` adoption & future work |

### C. ส่วนท้าย (Back Matter)
1. **บรรณานุกรม**: Thai before English (`auto_sort: true`), strict OVEC format, **1:1 citation parity** (`spvc_formatting_rules.md` §7).
2. **ภาคผนวก** (`ภาคผนวก ก, ข, ค`): Data dictionary (SQL `FOREIGN KEY` vs. logical refs), **16–20 item questionnaire** (4 domains × 4–5 items, `/` instead of `✓`), automated test summary; continuous numbering.
3. **ประวัติผู้จัดทำ**: From `metadata.authors[].bio` (+ optional `photo_path`), compact layout, zero 1-row orphan spill.

---

## 4. Structured `user_inputs/` Collection Workflow (HITL Intake)

When administrative, committee, image, or empirical survey data is unavailable, **never** fabricate data. Provide `SPVC_Document/user_inputs/`:
```text
SPVC_Document/user_inputs/
  README_วิธีกรอกข้อมูล.txt        # Thai guide + exact Zero-Vision CLI commands
  01_ข้อมูลโครงงานและผู้จัดทำ.txt   # Solo/pair, IDs, advisors, committee, baseline stats, confirmations
  02_ผลแบบสอบถามและIOC.txt         # 16-20 items (5-level counts -> auto Mean/S.D./บุญชม, or direct Mean/S.D.)
  03_งานวิจัยที่เกี่ยวข้อง.txt     # 3-5 ThaiLIS/TCI studies -> Ch. 2.3 + OVEC bibliography
  apply_user_inputs.py             # Supports --yaml <file_or_modular_dir> --dry-run --compact
  images/                          # 01_college_logo/ | 02_author_photos/ (-> bio.photo_path) | 03_extra_evidence/
```
Verify dropped images via `inspect_source_data.py SPVC_Document/user_inputs/images --recursive` (**never** `read_file` on images). Pair with `SPVC_Document/สิ่งที่ยังไม่ชัดเจนและข้อมูลที่ต้องการ.md` (advisor switches, remaining `[กรอกข้อมูลจริง: ...]` items, User Manual confirmation).

---

## 5. Accompanying Mandatory Documents (OVEC pp. 75–77, 79, 85)

1. **แบบเสนอโครงงานฯ (`document_mode: "proposal"`, 10 sections, pp. 76–77):** (1) ชื่อโครงงาน TH/EN, (2) สมาชิกกลุ่ม, (3) ครูประจำวิชาและครูที่ปรึกษา, (4) ที่มาของแนวคิด, (5) วัตถุประสงค์, (6) เป้าหมาย (`6.1 เชิงปริมาณ`, `6.2 เชิงคุณภาพ`), (7) ขอบเขต, (8) แผนงาน 18 สัปดาห์, (9) งบประมาณ, (10) ประโยชน์ที่คาดว่าจะได้รับ.
2. **คู่มือการใช้งาน (`document_mode: "manual"`, pp. 79, 85):** Mandatory for **Rubric 3.3 (15 pts)** — same A4 / typography / `No Spacing` spec (install, login/RBAC, workflows w/ real screenshots, backup/restore, troubleshooting).

---

## 6. Official 100-Point Evaluation Rubric (OVEC pp. 84–85)

| Phase | Pts | Assessment Criteria |
| --- | :---: | --- |
| **1. ขั้นเตรียมการจัดทำโครงงาน** | **20** | Major fit, title↔objectives, scope vs. team, feasible plan, valid proposal, work habits |
| **2. ขั้นดำเนินงานโครงงาน** | **30** | Schedule adherence, team participation, weekly logs/presentations, advisor consults, Gantt progress, work habits |
| **3. ขั้นนำเสนอผลการดำเนินงาน** | **50** | **3.1** Presentation & Q&A (15) · **3.2** Product quality & ROI (15) · **3.3** **5-Ch Report + User Manual** (15) · **3.4** Work habits (5) |
| **รวม (Total)** | **100** | *(Colleges may adjust rubric weights per field with prior notice.)* |
