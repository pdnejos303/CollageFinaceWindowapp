---
name: spvc-ch05-conclusion
description: >-
  Authoring, formatting, cross-chapter parity auditing, and verification skill for
  Chapter 5 (บทที่ 5 สรุปผลการวิจัย อภิปรายผล และข้อเสนอแนะ) of SPVC / OVEC Thai
  vocational graduation project reports (โครงงานพัฒนาสมรรถนะวิชาชีพ ระดับ ปวช./ปวส.).
  Enforces OVEC pp. 78–81 inverted-triangle chapter titles, 2.0" opening margin,
  2 blank lines below title, hidden opening page number, 1-to-1 Chapter 1/2/3/4
  parity, mandatory OVEC Author-Year citations in 5.2, clean 5.3.1/5.3.2 split,
  and Thai wrapping hygiene. Activate when drafting, editing, or auditing Chapter 5.
---

# SPVC / OVEC Chapter 5 Skill (`spvc-ch05-conclusion`)

Standalone specification for **Chapter 5 — Conclusion, Discussion, and Recommendations** (`บทที่ 5 สรุปผลการวิจัย อภิปรายผล และข้อเสนอแนะ`) conforming to:
- **OVEC National Manual** (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–81)
- **SPVC Local Standard** (`SPVC_Document/SPVC_Doucment.txt`, ปวส. 5-chapter research format)
- **DOCX Build & Validation Pipeline** (`SPVC_Document/spvc-project-doc/scripts/`)

---

## 1. SPVC (ปวส.) vs. OVEC (ปวช.) Chapter 5 Mode Lock

Confirm the report level and heading style before drafting — never mix the two conventions:

| Rule Area | SPVC ปวส. Research Default (`heading_style: numbered`) | OVEC ปวช. Baseline (`heading_style: unnumbered`, p. 78 & p. 80) |
| :--- | :--- | :--- |
| **Chapter Label** | `บทที่ 5` (`20 pt`, Bold, Center) | `บทที่ 5` (`20 pt`, Bold, Center) |
| **Chapter Title (Inverted Triangle)** | Line 1: `สรุปผลการวิจัย อภิปรายผล`<br>Line 2: `และข้อเสนอแนะ` (`18 pt`, Bold, Center) | Line 1: `สรุป อภิปรายผล`<br>Line 2: `และข้อเสนอแนะ` *(or 1 line if short, `18 pt`, Bold, Center)* |
| **Major Headings (L1 / `Heading 2`)** | `5.1 สรุปผลการวิจัย`<br>`5.2 อภิปรายผลการวิจัย`<br>`5.3 ข้อเสนอแนะ` | `สรุปผลการดำเนินงาน`<br>`อภิปรายผล`<br>`ข้อเสนอแนะ` *(flush-left, Bold, unnumbered)* |
| **Subheadings (L2 / `Heading 3`)** | `5.3.1 ข้อเสนอแนะในการนำผลการวิจัยไปใช้`<br>`5.3.2 ข้อเสนอแนะในการทำวิจัยครั้งต่อไป`<br>*(left indent `0.50 in` / `720 dxa`)* | `ข้อเสนอแนะในการนำผลไปใช้`<br>`ข้อเสนอแนะในการทำโครงงานครั้งต่อไป`<br>*(left indent `0.75 in` / `1080 dxa` = 11 char spaces, start at col 12, OVEC p. 80 rule 3)* |
| **Font Family** | `TH Sarabun New 16 pt` | `Angsana New` or `Cordia New 16 pt` (OVEC p. 79 rule 1) |

---

## 2. Exact Layout, Inverted-Triangle Title & Typography Rules (OVEC pp. 79–81)

### 2.1 Page Geometry & Pagination
- **Paper:** Strict Portrait ISO A4 (`210 × 297 mm` / `8.27 × 11.69 in` / `11906 × 16838 dxa`, `w:code="9"`, `w:orient="portrait"`).
- **Margins:**
  - Opening page (where `บทที่ 5` begins): **Top `2.00 in`** (`1.50 in` page margin + `0.50 in` / `36 pt` / `720 dxa` exact spacer paragraph with `keepNext=true`), **Left `1.50 in`**, **Right `1.00 in`**, **Bottom `1.00 in`**.
  - Subsequent pages of Chapter 5: **Top `1.50 in`**, **Left `1.50 in`**, **Right `1.00 in`**, **Bottom `1.00 in`**.
- **Page Numbering (`<w:titlePg/>`):**
  - **Opening page of Chapter 5:** **NO page number printed** (`first` header empty), **counted continuously** from Chapter 4's last Arabic page (e.g., if Ch. 4 ends on p. 34, Ch. 5 opens on unprinted p. 35).
  - **Pages 2+ of Chapter 5:** Continuous Arabic page numbers (`36`, `37`, ...) top-right, **`1.00 in`** from top edge and **`1.00 in`** from right edge (`TH Sarabun New 16 pt`, regular).
- **Page Fill & Ending Balance:** Target `>= 65%` fill on the final page of Chapter 5 (never strand 1–4 lines on a sparse trailing page). Avoid 1-line widows/orphans (`<w:widowControl/>` enabled; OVEC p. 79 rule 5).

### 2.2 Inverted-Triangle 2-Line Chapter Title (`สามเหลี่ยมกลับหัว`, OVEC p. 80 Rule 1)
When a chapter title exceeds 1 comfortable centered line (as Chapter 5's `สรุปผลการวิจัย อภิปรายผล และข้อเสนอแนะ` does):
1. Combine `บทที่ 5` + Line 1 + Line 2 inside a **single `Heading 1` paragraph** separated by soft line breaks (`<w:br/>`) so Word's automatic TOC renders `บทที่ 5 สรุปผลการวิจัย อภิปรายผล และข้อเสนอแนะ` cleanly on **one line** (not 3 broken TOC rows).
2. Set `title_lines` explicitly in YAML so **Line 1 is strictly wider than Line 2** (inverted triangle / `สามเหลี่ยมกลับหัว`):
   - `บทที่ 5` — `20 pt`, Bold (`w:b` + `w:bCs`), Center, no underline.
   - Line 1: `สรุปผลการวิจัย อภิปรายผล` (`18 pt`, Bold + `w:bCs`, Center — 24 chars, ~`134 pt`).
   - Line 2: `และข้อเสนอแนะ` (`18 pt`, Bold + `w:bCs`, Center — 13 chars, ~`80 pt`).
3. **Mandatory 2 Blank Lines Below Title (OVEC p. 80 rule 1):** Emit **exact 2 blank `No Spacing` paragraphs** (`~54 pt` vertical clearance) between `และข้อเสนอแนะ` and `5.1 สรุปผลการวิจัย` (or chapter intro).
   - **Generator Guardrail:** Never let `_pop_trailing_blank_paragraph()` run when `sec_idx == 0 and not intro_paras` — otherwise it silently deletes the 2nd blank line!

### 2.3 Headings, Spacing, Indents & Alignment
- **Global `No Spacing`:** `line_spacing = 1.0` (`lineRule="auto"`), `space_before = 0 pt`, `space_after = 0 pt` on body paragraphs and list items; lock all 4 OOXML font slots (`ascii`, `hAnsi`, `eastAsia`, `cs`) + `w:sz`/`w:szCs` + `w:b`/`w:bCs`.
- **Heading Vertical Spacing:**
  - `Heading 2` (`5.2`, `5.3`, mid-page): `space_before = 16 pt` (`320 dxa`, SPVC numbered) or `24 pt` (`480 dxa`, OVEC unnumbered), `keep_with_next = true` (auto-suppressed if heading starts at top of page!).
  - `Heading 3` (`5.3.1` immediately under `5.3`): `space_before = 0 pt`, `keep_with_next = true`.
  - **Sibling `Heading 3` (`5.3.2` after `5.3.1`'s list):** **`space_before = 10–12 pt` (`200–240 dxa`)**, `keep_with_next = true` — prevents `5.3.2` from cramping directly against the last line of `5.3.1` while still auto-suppressing at page top!
- **Ruler Indents (NEVER literal leading spaces):**
  - Body paragraph first-line indent: **`0.50 in` (`720 dxa`)** (7 char spaces, start at col 8 — OVEC p. 79 rule 3).
  - L2 subheading (`5.3.1`, `5.3.2`): **`0.50 in` (`720 dxa`)** SPVC / **`0.75 in` (`1080 dxa`)** OVEC.
  - Numbered list items (`1.`, `2.`, `3.`): `left = 0.75 in` (`1080 dxa`), `hanging = 0.25 in` (`360 dxa`), left tab stop at `0.75 in` (`1080 dxa`).
- **Paragraph Alignment:**
  - Normal Thai prose & completed list items: **`thaiDistribute`**.
  - **Unfilled long-placeholder items (`[กรอกข้อมูลจริง: ...]`):** Fallback to **`LEFT`** (NEVER Word Latin `JUSTIFY` / `w:jc="both"`, which creates huge whitespace rivers around brackets!).
  - Lists containing long raw identifiers/filenames/URLs: prefer Thai phrasing first (OVEC p. 79 rule 6) or set `align: "left"`.

### 2.4 Thai Wrapping & Foreign-Term Rules (OVEC p. 79 Rules 4 & 6)
- **Zero Mid-Word Thai Breaks (Rule 4):** Never break indivisible Thai words across lines — especially **`ทันที`** (splitting `ทัน` / `ที` turns line 2 into `"ทีหลัง"`, inverting the meaning!), `ค่าเทอม`, `อะตอมมิก`, `จัดการ`, `วันทำการ`, `ความพึงพอใจ`, `ใบเสร็จรับเงิน`, and never strand a standalone 3-char `การ` / `ความ` prefix at the end of a line.
- **Thai-First Foreign Terms (Rule 6):** Write technical/foreign concepts in **Thai first with English in parentheses on first mention** (e.g., `การยกเลิกใบเสร็จแบบไม่ลบข้อมูล (Soft-Void)`, `ส่วนต่อประสานโปรแกรมประยุกต์ (API)`, `การเก็บภาพบันทึกข้อมูลผู้ชำระ (Snapshot)`). Do **not** dump raw internal snake_case/camelCase code identifiers (`database_url`, `student_enrollments`, `_apply_widget_scaling`, `FinanceWebhookDispatcher`, `notify_event_async()`) into Chapter 5 prose — describe the architectural mechanism in academic Thai instead!
- **No Single-Word Trailing Orphan Lines:** Tighten or rephrase sentences that leave a 1-word trailing line (`< 45 pt`, e.g., `องค์กร`, `วันทำการ`) after a stretched `thaiDistribute` line.

---

## 3. Required Subsections & Cross-Chapter Parity Rules (`5.1`–`5.3`)

Chapter 5 is a **synthesis chapter** — it must NEVER introduce brand-new unverified numbers, NEVER copy-paste full Chapter 4 tables, and MUST close every loop opened in Chapters 1–4.

### `5.1 สรุปผลการวิจัย` (Research Conclusions)
1. **Mandatory Contextual Lead-In Paragraph (4–6 lines, BEFORE the numbered list):**
   Concisely recap the 4 study anchors from Chapters 1 and 3:
   - **Title & Objectives** (from Ch. 1.2)
   - **Population & Sample** (exact population count + sampling method + sample size `N` from Ch. 3.1)
   - **Research Instruments** (developed software, test suite size, questionnaire structure & item count from Ch. 3.2)
   - **Statistics & Evaluation Criteria** (%, $\bar{x}$, S.D., exact Likert author from Ch. 3.6 — e.g., `บุญชม ศรีสะอาด (2560 : 121)`)
2. **Strict 1-to-1 Per-Objective Numbered Summary (`1.` .. `K.`):**
   - Must have **exact 1-to-1 parity** with every objective in **Ch. 1.2** (if Ch. 1.2 has 3 objectives, `5.1` has 3 numbered items in the same order).
   - **Item 1 (Design & Development):** Summarize verified module count, database tables + indexes, key architectural features, output formats, and installer — matching Ch. 4.1 & Ch. 4.4 100%.
   - **Item 2 (Testing, Efficiency & Security):** Summarize exact automated test pass count/percentage/runtime, operational benchmark latency, security & accounting integrity checks (RBAC, PBKDF2, PDPA, hash chain), and explicit **Hypothesis 1 verdict** (from Ch. 1.3 & Ch. 4.2).
   - **Item 3 (User Satisfaction):** Summarize sample size `N`, cross-reference the satisfaction table via `{{ref:tbl_satisfaction}}` (never hardcoded `(ตารางที่ 8)`), report overall level + Thai `ค่าเฉลี่ย` + `ส่วนเบี่ยงเบนมาตรฐาน`, highest-scoring domain, and explicit **Hypothesis 2 verdict**.
   - **Honest Placeholder Rule:** If empirical survey data is pending, keep uniform `[กรอกข้อมูลจริง: ...]` keys matching `SPVC_Document/user_inputs/02_ผลแบบสอบถามและIOC.txt` and `apply_user_inputs.py` (including a clean verdict placeholder `[กรอกข้อมูลจริง: ซึ่งเป็นไปตาม/ไม่เป็นไปตามสมมติฐานข้อที่ 2]` — NEVER leave raw directives like `"และเปรียบเทียบผลกับสมมติฐานข้อที่ 2"`).

### `5.2 อภิปรายผลการวิจัย` (Discussion of Findings)
> **HARD ACADEMIC REQUIREMENT:** `5.2` is NOT a feature list. Every single discussion point MUST explain **WHY** the finding occurred and **TIE IT BACK** to at least one theory, standard, or related study already reviewed in **Chapter 2 (`2.1`–`2.3`)** using strict **OVEC Author-Year in-text citations** (minimum **3–5 distinct citations** across `5.2`, **100% present in `bibliography`**).

1. **Coverage Parity:** Discuss **ALL major objectives** from Ch. 1.2 — including Objective 1 (architecture/design), Objective 2 (security/testing/performance), AND **Objective 3 (user satisfaction & usability)** (placeholder-gated if survey data is pending, never silently omitted!).
2. **Analytical Depth (4-Part Pattern per Item):**
   - **Finding:** State the concrete empirical/engineering outcome from Ch. 4.
   - **Causal Explanation:** Explain *why* the design choice produced that outcome.
   - **Literature Link (OVEC Citation):** Contrast or corroborate explicitly with Ch. 2.1 theories, standards (`ISO/IEC 25010:2023`, `NIST SP 800-132`, `PDPA พ.ศ. 2562`), and Ch. 2.3 related studies (`สอดคล้องกับงานวิจัยของ...`).
   - **Practical Implication:** Connect to vocational college finance operations.
3. **Strict OVEC Author-Year Citation Formats (OVEC p. 81 Rules 3.1–3.3 — NEVER Mix APA!):**
   - **Thai Parenthetical:** `(ณรงค์ ทารัตน์, วิสุมาลี พรมสวัสดิ์ และธานินทร์ กองลุน. 2562 : 14-28)` — note **period `.` after author, space-colon-space ` : ` before page**.
   - **Thai Narrative:** `สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา (2568)` or `บุญชม ศรีสะอาด (2560 : 121)` — do NOT repeat the author's name in parentheses!
   - **Foreign Author (OVEC p. 81 Rule 3.3):** Thai transliteration of surname(s) followed by `(Surname. Year : Pages)` — e.g., `ซอมเมอร์วิลล์ (Sommerville. 2016 : 29-34)` or `สุวาร์โน, เซียฮาน และลิม (Suwarno, Siahaan, and Lim. 2026 : 1417-1424)`.
   - **Never introduce a new citation in Chapter 5** that does not exist in `bibliography` (maintains 1:1 parity in `lint_spvc_input.py`).

### `5.3 ข้อเสนอแนะ` (Recommendations)
1. **Brief Lead-In Sentence:** Add a crisp 1-line bridge paragraph under `5.3` (`จากผลการวิจัยและการอภิปรายผล คณะผู้จัดทำมีข้อเสนอแนะแบ่งออกเป็น 2 ด้าน ดังนี้`) so `5.3` matches the structure of `5.1` and `5.2`.
2. **`5.3.1 ข้อเสนอแนะในการนำผลการวิจัยไปใช้` (Practical Adoption — 3–5 numbered items):**
   - Concrete, actionable operational policies for the target office (backup cadence, immediate default-password rotation & role segregation, receipt-number register reconciliation, staff onboarding/training).
   - Must stem directly from **actual capabilities and operational risks** observed in this study.
3. **`5.3.2 ข้อเสนอแนะในการทำวิจัยครั้งต่อไป` (Future Research & Development — 3–5 numbered items):**
   - Concrete extensions addressing boundaries intentionally scoped out in **Ch. 1.4** (e.g., multi-user LAN PostgreSQL client-server, dynamic EMVCo PromptPay QR + bank slip API verification, in-app User Management UI, legally signed e-Receipt).
   - Never suggest features already built in v2.0.0; never claim unbuilt features as already complete in `5.1`.

---

## 4. Complete Authoring Templates

### 4.1 YAML Template (`chapters[4]` in Single-File YAML)
```yaml
- number: 5
  title: สรุปผลการวิจัย อภิปรายผล และข้อเสนอแนะ
  title_lines:
  - สรุปผลการวิจัย อภิปรายผล      # Line 1 > Line 2 (OVEC p. 80 inverted triangle)
  - และข้อเสนอแนะ
  sections:
  - id: '5.1'
    title: สรุปผลการวิจัย
    blocks:
    - type: paragraph
      text: >-
        การวิจัยเรื่อง<ชื่อโครงงาน> มีวัตถุประสงค์เพื่อ (1) <วัตถุประสงค์ 1> (2) <วัตถุประสงค์ 2>
        และ (3) <วัตถุประสงค์ 3> ประชากรที่ใช้ในการวิจัยคือ <ประชากรและจำนวนจาก 3.1.1>
        กลุ่มตัวอย่างเลือกแบบเจาะจงจำนวน <N หรือ [กรอกข้อมูลจริง: N]> คน
        เครื่องมือที่ใช้ในการวิจัยประกอบด้วย <ซอฟต์แวร์> <ชุดทดสอบ> และ<แบบประเมินความพึงพอใจจาก 3.2>
        วิเคราะห์ข้อมูลด้วยค่าร้อยละ ค่าเฉลี่ย และส่วนเบี่ยงเบนมาตรฐานตามเกณฑ์ของ<ผู้แต่งเกณฑ์จาก 3.6>
        สามารถสรุปผลการวิจัยตามวัตถุประสงค์ได้ดังนี้
    - type: list
      style: numbered
      items:
      - '**ด้านการออกแบบและพัฒนาระบบ** <สรุปโมดูล ฐานข้อมูล ตาราง/ดัชนี ความสามารถหลัก และตัวส่งออกให้ตรง 1.2 และ 4.1/4.4>'
      - '**ด้านการทดสอบประสิทธิภาพ ความถูกต้อง และความมั่นคงปลอดภัย** <สรุปผลทดสอบอัตโนมัติ/เกณฑ์ความเร็ว/ความปลอดภัย/ความสมบูรณ์ทางบัญชี พร้อมระบุผลเปรียบเทียบสมมติฐานข้อที่ 1>'
      - '**ด้านการประเมินความพึงพอใจของผู้ใช้งาน** จากกลุ่มตัวอย่างจำนวน [กรอกข้อมูลจริง: N] คน ({{ref:tbl_satisfaction}}) พบว่ามีความพึงพอใจโดยรวมอยู่ในระดับ [กรอกข้อมูลจริง: ระดับ] (ค่าเฉลี่ย = [กรอกข้อมูลจริง: ค่าเฉลี่ย Mean], ส่วนเบี่ยงเบนมาตรฐาน = [กรอกข้อมูลจริง: ค่า S.D.]) โดยมีด้านที่ได้คะแนนสูงสุดคือ [กรอกข้อมูลจริง: ด้านที่สูงสุด] [กรอกข้อมูลจริง: ซึ่งเป็นไปตาม/ไม่เป็นไปตามสมมติฐานข้อที่ 2]'
  - id: '5.2'
    title: อภิปรายผลการวิจัย
    blocks:
    - type: paragraph
      text: จากผลการพัฒนาระบบ การทดสอบประสิทธิภาพ และการประเมินความพึงพอใจ เมื่อเปรียบเทียบกับแนวคิด ทฤษฎี และงานวิจัยที่เกี่ยวข้องในบทที่ 2 มีประเด็นสำคัญที่อภิปรายผลได้ 4 ประการ ดังนี้
    - type: list
      style: numbered
      items:
      - '**ด้านสถาปัตยกรรมและการออกแบบฐานข้อมูล** <ผลจากบทที่ 4 + เหตุผลเชิงวิศวกรรม + เชื่อมโยงทฤษฎี/งานวิจัยบทที่ 2 แบบนาม-ปี เช่น ชื่อผู้แต่ง (พ.ศ. : หน้า) และ สกุลไทย (Surname. YYYY : pp)>'
      - '**ด้านความโปร่งใสและความมั่นคงปลอดภัยทางบัญชี** <ผลความปลอดภัย + มาตรฐานอ้างอิง + งานวิจัยบทที่ 2>'
      - '**ด้านประสิทธิภาพ ความถูกต้อง และคุณภาพซอฟต์แวร์** <ผลทดสอบ/ความเร็ว + เปรียบเทียบเชิงปริมาณกับงานวิจัยบทที่ 2 และมาตรฐาน ISO/IEC>'
      - '**ด้านความพึงพอใจของผู้ใช้งาน** <สรุปและอธิบายผลความพึงพอใจจากกลุ่มตัวอย่าง เชื่อมโยงเกณฑ์ใน 3.6 และงานวิจัยบทที่ 2>'
  - id: '5.3'
    title: ข้อเสนอแนะ
    blocks:
    - type: paragraph
      text: จากผลการวิจัยและการอภิปรายผล คณะผู้จัดทำมีข้อเสนอแนะแบ่งออกเป็น 2 ด้าน ดังนี้
    - type: subheading
      level: 2
      title: 5.3.1 ข้อเสนอแนะในการนำผลการวิจัยไปใช้
    - type: list
      style: numbered
      items:
      - '<ข้อเสนอแนะเชิงปฏิบัติการข้อ 1: นโยบายสำรองข้อมูล/การบำรุงรักษา>'
      - '<ข้อเสนอแนะเชิงปฏิบัติการข้อ 2: ความปลอดภัยบัญชีผู้ใช้และการกำหนดสิทธิ์>'
      - '<ข้อเสนอแนะเชิงปฏิบัติการข้อ 3: การควบคุมทะเบียนเอกสารและการตรวจสอบยอดประจำวัน>'
    - type: subheading
      level: 2
      title: 5.3.2 ข้อเสนอแนะในการทำวิจัยครั้งต่อไป
    - type: list
      style: numbered
      items:
      - '<ข้อเสนอแนะต่อยอดข้อ 1: ขยายข้อจำกัดในขอบเขต 1.4 สู่ระบบเครือข่าย/ฐานข้อมูลกลาง>'
      - '<ข้อเสนอแนะต่อยอดข้อ 2: เชื่อมต่อระบบภายนอก/ชำระเงินดิจิทัล>'
      - '<ข้อเสนอแนะต่อยอดข้อ 3: พัฒนาฟีเจอร์บริหารจัดการหรือเอกสารอิเล็กทรอนิกส์ขั้นสูง>'
```

### 4.2 Modular Markdown Template (`chapters/ch05.md`)
```markdown
<!-- chapter_title_lines: สรุปผลการวิจัย อภิปรายผล | และข้อเสนอแนะ -->
# บทที่ 5 สรุปผลการวิจัย อภิปรายผล และข้อเสนอแนะ

## 5.1 สรุปผลการวิจัย

การวิจัยเรื่อง<ชื่อโครงงาน> มีวัตถุประสงค์เพื่อ... ประชากร... กลุ่มตัวอย่าง... เครื่องมือ... สถิติ... สามารถสรุปผลการวิจัยตามวัตถุประสงค์ได้ดังนี้

1. **ด้านการออกแบบและพัฒนาระบบ** ...
2. **ด้านการทดสอบประสิทธิภาพ ความถูกต้อง และความมั่นคงปลอดภัย** ...
3. **ด้านการประเมินความพึงพอใจของผู้ใช้งาน** ... ({{ref:tbl_satisfaction}}) ...

## 5.2 อภิปรายผลการวิจัย

จากผลการวิจัยเมื่อเปรียบเทียบกับแนวคิด ทฤษฎี และงานวิจัยที่เกี่ยวข้องในบทที่ 2 มีประเด็นสำคัญที่อภิปรายผลได้ดังนี้

1. **ด้านสถาปัตยกรรมและการออกแบบฐานข้อมูล** ... สอดคล้องกับ<ผู้แต่ง> (<พ.ศ. : หน้า>) ...
2. **ด้านความโปร่งใสและความมั่นคงปลอดภัย** ... สอดคล้องกับ<ผู้แต่งต่างชาติไทย> (<Surname. YYYY : pp>) ...
3. **ด้านประสิทธิภาพและคุณภาพตามมาตรฐาน** ...
4. **ด้านความพึงพอใจของผู้ใช้งาน** ...

## 5.3 ข้อเสนอแนะ

จากผลการวิจัยและการอภิปรายผล คณะผู้จัดทำมีข้อเสนอแนะแบ่งออกเป็น 2 ด้าน ดังนี้

### 5.3.1 ข้อเสนอแนะในการนำผลการวิจัยไปใช้

1. ...
2. ...
3. ...

### 5.3.2 ข้อเสนอแนะในการทำวิจัยครั้งต่อไป

1. ...
2. ...
3. ...
```

---

## 5. Real Pitfalls Caught in Forensic Audit (Wrong vs. Right)

| Pitfall ID | Real Failure Found in Audited Report | Root Cause | Correct Practice |
| :--- | :--- | :--- | :--- |
| **`P0-1`** | `5.2` had **0 citations** — read like a product brochure and skipped Obj. 3 entirely | `lint_spvc_input.py` checked global 1:1 parity only, not per-section citations in `5.2` | Cite $\ge 3$–$5$ Ch. 2 theories/studies in OVEC Author-Year format inside `5.2` and cover **every** Ch. 1.2 objective (including Obj. 3). |
| **`P0-2`** | `5.1` skipped pop/sample/instruments/stats; item 3 ended with raw instruction `"และเปรียบเทียบผลกับสมมติฐานข้อที่ 2"` | Rushed summary & inconsistent placeholder keys (`[กรอกข้อมูลจริง: N]` vs `[กรอกข้อมูลจริง: จำนวนกลุ่มตัวอย่าง]`) | Open `5.1` with a 4-element methodology recap; use uniform placeholder keys and clean verdict placeholders (`[กรอกข้อมูลจริง: ซึ่งเป็นไปตาม/ไม่เป็นไปตามสมมติฐานข้อที่ 2]`). |
| **`P0-3`** | Only **1 blank line** (`32.8 pt`) after `และข้อเสนอแนะ` instead of OVEC's 2 blank lines (`~54 pt`) | `generate_spvc_docx.py:2655` ran `_pop_trailing_blank_paragraph()` unconditionally on `sec_idx == 0` when Ch. 5 had no `intro_paragraphs` | Guard `_pop_trailing_blank_paragraph()` with `if sec_idx > 0 or intro_paras:`. |
| **`P1-1`** | `5.1` item 3 showed jarring whitespace rivers on P45 around `[กรอกข้อมูลจริง: ...]` | Generator auto-switched `thaiDistribute` → `JUSTIFY` (`w:jc="both"`) on placeholder paragraphs | Fallback to `WD_ALIGN_PARAGRAPH.LEFT` on unfilled placeholder paragraphs/list items. |
| **`P1-2`** | `5.3.2` sat cramped (`10.6 pt` gap) directly under `5.3.1` item 3 | `render_blocks()` set `space_before = 0` on all `Heading 3` subheadings | Apply `space_before_pt = 10.0–12.0` on sibling L2 subheadings (`blk_idx > 0` and previous block is not a heading). |
| **`P1-3a`** | Mid-word Thai split **`ทัน`** (line 9) / **`ทีหลัง...`** (line 10) on P47 inverted meaning! | `add_thai_zwsp()` emitted `ทัน\|ที` and `อะตอมมิ\|ก` | Protect indivisible Thai words (`ทันที`, `อะตอมมิก`, `ค่าเทอม`, `จัดการ`, `วันทำการ`) in `add_thai_zwsp()` or rephrase (`ในทันที`). |
| **`P1-3b`** | Split code identifier `database_` / `url`, untranslated jargon, 1-word trailing lines (`องค์กร`, `วันทำการ`) | Raw code identifiers dumped into Thai prose under `thaiDistribute` | Follow OVEC p. 79 rule 6 (Thai first + English in parentheses); avoid snake_case/camelCase identifiers in Ch. 5 prose; tighten 1-word widows. |
| **`P1-4`** | `5.3` had no lead-in sentence; non-canonical `5.3.1`/`5.3.2` titles | Asymmetric section structure | Add 1-line lead-in under `5.3`; use `5.3.1 ข้อเสนอแนะในการนำผลการวิจัยไปใช้` and `5.3.2 ข้อเสนอแนะในการทำวิจัยครั้งต่อไป`. |

---

## 6. Verification Checklists (Programmatic + Visual)

### 6.1 Programmatic Verification Gate (Zero-Vision — Mandatory)
Run from workspace root after every Chapter 5 edit:
```powershell
python SPVC_Document/spvc-project-doc/scripts/lint_spvc_input.py --input <yaml_or_dir> --compact
python SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py --input <yaml_or_dir> --output <out.docx>
python SPVC_Document/spvc-project-doc/scripts/validate_spvc_docx.py --input <out.docx> --pdf <out.pdf> --compact
python SPVC_Document/spvc-project-doc/scripts/inspect_source_data.py <out.pdf> --layout --pages <ch5_start>-<ch5_end>
```

**Chapter 5 Specific Programmatic Assertions (ALL must pass):**
- [ ] **Section Geometry:** Portrait A4 (`11906 × 16838 dxa`, `w:code="9"`), `top=2160`, `left=2160`, `right=1440`, `bottom=1440`, `header=1440`, `<w:titlePg/>` present.
- [ ] **Opening Spacer & Title:** Exact `720 dxa` spacer before `Heading 1` (`y_top` of `บทที่ 5` $\approx 2.00\text{ in} \pm 0.05\text{ in}$); `Heading 1` combines `บทที่ 5` (`20 pt`) + inverted-triangle `title_lines` (`18 pt`, Line 1 width > Line 2 width) via `<w:br/>`.
- [ ] **2 Blank Lines After Title:** Exactly **2** empty paragraphs follow `Heading 1` before `5.1` (PDF vertical gap $\ge 45\text{ pt}$).
- [ ] **Page Numbers & TOC:** Opening page has `header_tokens: []`; subsequent pages show continuous Arabic page numbers; TOC lists `บทที่ 5` on 1 single line with exact page match for `บทที่ 5`, `5.1`, `5.2`, `5.3`, `5.3.1`, `5.3.2`.
- [ ] **5.1 Objective Parity:** `5.1` has an opening methodology recap paragraph + numbered items matching **1-to-1** with Ch. 1.2 objectives; zero hardcoded `(ตารางที่ X)` (use `{{ref:...}}`); zero raw directive fragments.
- [ ] **5.2 Citation Parity:** `5.2` contains **$\ge 3$ OVEC Author-Year in-text citations** matching `bibliography` 1-to-1 (zero APA format, zero uncited refs) and covers **all** Ch. 1.2 objectives (including user satisfaction).
- [ ] **5.3 Subheading Spacing:** `5.3` has a brief lead-in + `5.3.1` + `5.3.2`; `5.3.2` has `w:spacing/@w:before >= 200` (`10 pt`); both have `left = 720 dxa` (SPVC) or `1080 dxa` (OVEC) and `keepNext`.
- [ ] **Thai Wrapping & Density:** Zero mid-word Thai splits across lines (`ทัน` / `ที`, `อะตอมมิ` / `ก`), zero split snake_case identifiers (`database_` / `url`), zero `JUSTIFY` rivers on placeholder paragraphs, final page fill $\ge 65\%$ (no sparse trailing page).

### 6.2 Visual / Human Preview Checklist (Opt-In Only)
When a human reviewer inspects exported pages of Chapter 5:
- [ ] Does `บทที่ 5` start cleanly at 2 inches from top, with `สรุปผลการวิจัย อภิปรายผล` visibly wider than `และข้อเสนอแนะ` (balanced inverted triangle) and NO page number in the top-right corner?
- [ ] Is the blank gap between `และข้อเสนอแนะ` and `5.1 สรุปผลการวิจัย` visually identical to Chapters 2–4 (2 full blank lines)?
- [ ] Do all paragraphs and numbered items align crisply to the `1.50"` left / `1.00"` right margins without gaping word-space rivers or awkward single-word trailing lines?
- [ ] Is there clean visual breathing room above `5.2`, `5.3`, and `5.3.2` without any heading orphaned at the bottom of a page?
- [ ] Does `5.2` read like a true academic discussion contrasting results against Chapter 2 literature rather than a bulleted feature list?
