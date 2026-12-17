---
name: spvc-ch04-results
description: >-
  Standalone authoring, layout, UI-screenshot capture, data-table, statistical-reporting,
  and verification skill for Chapter 4 (บทที่ 4 ผลการวิเคราะห์ข้อมูล / ผลการดำเนินงาน)
  of SPVC / OVEC Thai vocational graduation project reports (ระดับ ปวช./ปวส.).
  Use when drafting, formatting, capturing UI evidence for, auditing, or validating
  Chapter 4 sections 4.1–4.4, system screenshots, automated test tables, operational
  benchmarks, Likert satisfaction tables, and objective-synthesis matrices.
---

# Chapter 4 Results & Data Analysis Skill (`spvc-ch04-results` v1.0)

Author and verify publication-grade **Chapter 4 (`บทที่ 4 ผลการวิเคราะห์ข้อมูล` / OVEC `4. ผลการดำเนินงาน`)** for Thai vocational graduation project reports conforming to SPVC (`SPVC_Doucment.txt`), the OVEC National Manual (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–85), and the `spvc-project-doc` OOXML/PDF pipeline.

---

## 1. OVEC vs. SPVC Standards Matrix for Chapter 4

Lock every switch with the advisor before drafting; never mix conventions silently:

| Rule Area | SPVC ปวส. Default (`SPVC_Doucment.txt`) | OVEC ปวช. Manual (pp. 78–82, 84–85) | YAML / Authoring Contract |
| :--- | :--- | :--- | :--- |
| **Chapter Heading** | `บทที่ 4` (`20 pt` bold) + `ผลการวิเคราะห์ข้อมูล` (`18 pt` bold) | `บทที่ 4` + `ผลการดำเนินงาน` (p. 78) | Centered, no underline, `2.0 in` top margin, 2 blank lines below, page no. hidden (`<w:titlePg/>`, still counted) |
| **Required Subsections** | Numbered `4.1`–`4.4` (`16 pt` bold, flush-left) | Unnumbered major headings (`16 pt` bold, 2 blank lines above, p. 80) | `4.1` System/Product Results, `4.2` Testing & Performance, `4.3` User Satisfaction, `4.4` Objective Synthesis |
| **Paper & Margins** | Strict Portrait ISO A4 (`210×297 mm`, `5.77 in` printable width) | A4 $\ge 80\text{ gsm}$, Top `1.5 in` (`2.0 in` Ch. opener), Left `1.5 in`, Right/Bottom `1.0 in` (p. 79) | `allow_landscape: false`; Arabic page number top-right (`1.0 in` from top & right) from second page of Ch. 4 onward |
| **Font & Spacing** | `TH Sarabun New 16 pt`, `No Spacing` (`line=1.0`, `0 pt` before/after), `thaiDistribute` body | `Angsana` / `Cordia 16 pt` (p. 79), foreign terms Thai-first with English in parentheses (rule 6) | Lock all 4 OOXML font slots (`ascii/hAnsi/eastAsia/cs`) + `w:bCs` on bold Thai runs |
| **Table Prefix & Caption** | `ตารางที่ X  ชื่อตาราง` (bold label, 2 spaces, hanging indent aligned to title start) | `ตาราง X  ชื่อตาราง` (flush-left above table, p. 81 rules 2–3) | Continuous `1..N` across entire report + appendices; `SPVC Table Caption` style; `keep_with_next: true` |
| **Table Borders** | `full_grid` (SPVC option) OR `academic_double` | **`academic_double` (p. 81 rule 6)**: double top, single header bottom, **single bottom on non-final split chunks**, **double bottom ONLY on final chunk**, no vertical lines | Set `table_border_style` explicitly; require `ที่มา:` (`14 pt`, left) below final chunk (p. 81 rule 1) |
| **Table Split Continuation** | Plain bold `ตารางที่ X (ต่อ)` on new page (excluded from LOT) + `<w:tblHeader/>` + `<w:keepNext/>` | `ตาราง X (ต่อ)` without full title (p. 81 rule 5) | Never leave >40% empty page from bad `split_at_rows`; never strand 1-row chunks unless chapter opener forces it |
| **Figures & Captions** | Centered image ($\ge 200\text{–}300\text{ DPI}$), centered bold `ภาพที่ X` + regular title below, flush-left `ที่มา:` (`14 pt`) | Centered inside 1 page with number & description below (p. 82 rules 1–3) | Continuous `1..N`; **consistent `ที่มา:` policy across ALL Ch. 4 figures**; weave prose referencing every figure (`ดังแสดงในภาพที่ X`) |
| **Rubric Alignment** | Feeds OVEC Phase 3 Rubric **3.2** (Product quality & objective achievement, **15 pts**) & **3.3** (Report formatting & completeness, **15 pts**) (pp. 84–85) | Same 100-point rubric | Every claim in `4.1`–`4.4` must trace directly to live codebase, real outputs, passing tests, or honest survey data |

---

## 2. Required Subsections (`4.1`–`4.4`) Specification

### `4.1` ผลการพัฒนาระบบหรือผลงานวิจัย (System / Artifact Development Results)
1. **Verified Codebase & Architecture Quantitative Summary**:
   - Audit live source tree BEFORE writing (`total files`, `non-__init__.py count`, exact `LOC` per layer, database tables/indexes/FKs, exporters, installer). Never reuse stale estimates.
   - Present a **Module Summary Table** (`โมดูล / หน้าจอ | ไฟล์หลัก | ฟังก์ชันและความสามารถสำคัญที่พัฒนาขึ้น`) covering 100% of modules declared in Section `1.4.1`.
2. **Real System Outputs (Official Documents / Artifacts)**:
   - Include at least 1 crisp high-DPI sample of the primary real output produced by the system (e.g., official PDF receipt with Garuda emblem, B.E. date, fee table, Thai baht-text, signature line), scaled wide enough (`3.70–4.20 in` portrait) that every field is legible on printed A4.
3. **Live Application UI Screenshots (Evidence Coverage Rule)**:
   - Cover every **core flagship workflow** promised in `1.4.1` & Table 6 (Login/RBAC, Executive Dashboard, Core Transaction/POS, Batch/Bulk Workflow, Specialized Form e.g. อศท.28, Master Data + PDPA Masking, Register + Soft-Void, **Audit Log / Hash Chain tab**, Gallery/Viewer, Admin Settings/Backup).
   - **Prose-to-Figure Weave Rule**: NEVER dump 5–6 screenshots back-to-back across multiple pages with a single catch-all intro sentence (`ดังแสดงในภาพที่ 7 ถึงภาพที่ 12`). Introduce **every figure (or tightly paired 2-figure module group)** with 2–4 lines of analytical prose calling out concrete visible proof (exact masked ID format, voided receipt number, KPI figure, hash-chain badge) using `ดังแสดงในภาพที่ X`.
   - **Caption-to-Screenshot Truth Parity**: NEVER claim a UI feature or tab in a figure caption (e.g., *"และการตรวจสอบประวัติการทำงาน (Audit Log)"*) unless that exact tab/widget is **visibly rendered inside the screenshot**!

### `4.2` ผลการทดสอบประสิทธิภาพของระบบ (System Testing & Performance Benchmark Results)
1. **Automated Test Suite Table**:
   - Run the live test runner (`pytest tests/ -p no:cacheprovider -v --tb=short`) and record exact environment (`OS`, `Python`, `Pytest` version), module filename, verification scope, total cases, passed, failed, pass rate (`100.00%`), and total runtime.
   - **Summary Row**: Bold (`w:b` + `w:bCs`) + subtle shading (`#E6ECF5` or `#F2F4F8` visible in B&W print) showing grand totals and runtime; include `ที่มา:` with the exact test command.
   - **100% Pass & Hypothesis Cross-Check**: Explicitly compare observed pass rate against Research Hypothesis #1 (e.g., `100.00% >= 95.00%`).
2. **Operational Performance Benchmark (Structured Table, NOT a Wall of Text)**:
   - Never bury 3-run timings, DB atomic latency, PDF export latency, per-item latency, output file size, integrity verification, and streaming thresholds inside a 13-line dense paragraph!
   - Present a **compact 3-line setup paragraph + a crisp Benchmark Summary Table** (`รายการทดสอบ | รอบที่ 1 | รอบที่ 2 | รอบที่ 3 | ค่าเฉลี่ย | ผลการตรวจสอบ`) followed by 2 lines interpreting operational readiness.
   - Follow OVEC p. 79 rule 6: write technical terms in Thai first with English in parentheses (e.g., `ข้อผิดพลาดการล็อกฐานข้อมูล (database is locked)`), and keep decimal precision uniform (`ร้อยละ 100.00`, `2` decimals throughout).

### `4.3` ผลการประเมินความพึงพอใจของผู้ใช้งาน (User Satisfaction Evaluation)
1. **Statistical Notation Lock (100% Parity with Chapter 3.6)**:
   - Match symbols defined in Ch. 3.6 equations verbatim: arithmetic mean **$\bar{x}$** (if `TH Sarabun New` shifts combining macron `x\u0304` to a fallback font, verify OOXML font audit first; otherwise standardize on identical notation across BOTH Ch. 3.6 & Ch. 4.3), standard deviation **`S.D.`**, sample size **`N`** (matching Ch. `1.4.3`, `3.1`, `3.5`, Abstract, and `5.1` with zero contradiction).
   - **Exact Likert Attribution**: Attribute interpretation intervals to the exact author cited in Ch. 3.6 (e.g., **บุญชม ศรีสะอาด (2560 : 121)**: `4.51–5.00` มากที่สุด, `3.51–4.50` มาก, `2.51–3.50` ปานกลาง, `1.51–2.50` น้อย, `1.00–1.50` น้อยที่สุด — NEVER misattribute Best & Kahn's `4.21–5.00`!).
2. **Mandatory Table Components**:
   - Columns: `ด้านที่ประเมิน | ค่าเฉลี่ย (x̄) | ส่วนเบี่ยงเบนมาตรฐาน (S.D.) | ระดับความพึงพอใจ` (optional 5th col `อันดับ` if ranking domains).
   - Bottom **`รวมเฉลี่ยทุกด้าน`** summary row (`summary_rows: [-1]`, bold + shading).
   - Mandatory **`ที่มา:`** line referencing the field questionnaire (`ภาคผนวก ข`) and Likert scale source (`บุญชม ศรีสะอาด, 2560 : 121`).
   - **Mandatory Post-Table Analytical Narrative** (3–5 lines directly below Table 8): state (1) overall mean, S.D., and qualitative rating, (2) highest-scoring domain, (3) lowest-scoring domain, and (4) explicit verdict against Research Hypothesis #2 (e.g., `สูงกว่าเกณฑ์สมมติฐานระดับมาก (>= 3.51)`).
3. **Honest Placeholder Hygiene (CRITICAL — Zero Leaked Dev Instructions)**:
   - When real empirical survey data is not yet collected, use clean verbatim placeholders (`[กรอกข้อมูลจริง: N]`, `[กรอกข้อมูลจริง]`) — NEVER fabricate numbers.
   - **HARD BAN**: NEVER write repository paths (`SPVC_Document/user_inputs/`), script names (`apply_user_inputs.py`), or meta-instructions to the author (`"มากรอกแทนเครื่องหมายระบุช่องว่าง"`, `"ห้ามประมาณค่าหรือสมมติตัวเลข"`) inside rendered thesis paragraphs or `หมายเหตุ:`! Keep all author instructions exclusively in YAML comments and `SPVC_Document/user_inputs/README_วิธีกรอกข้อมูล.txt`.

### `4.4` ผลการวิเคราะห์ข้อมูลตามวัตถุประสงค์การวิจัย (Synthesis by Research Objectives)
1. **Pagination Binding**: Never strand heading `4.4` + a 2–3 line intro at the bottom of the previous page while pushing Table 9 onto the next page (`page_break_before: true` belongs on **Section `4.4`**, NOT on Table 9 alone, if Table 9 cannot fit below `4.4` on the same page!).
2. **Objective-to-Evidence Synthesis Matrix**:
   - Columns: `วัตถุประสงค์ของการวิจัย | ผลการดำเนินงานที่ตรวจสอบได้ | สถานะการบรรลุผล` (`15 pt`, matching Table 8 — avoid `16 pt` font drift).
   - Map **1-to-1** to every numbered objective in Section `1.2` AND explicitly state each Research Hypothesis outcome from Section `1.3` (`บรรลุตามสมมติฐานข้อที่ 1 (>= ร้อยละ 95)`, `สมมติฐานข้อที่ 2 (>= 3.51)`).
   - Include mandatory **`ที่มา:`** (`สังเคราะห์จากหัวข้อ 4.1–4.3`) and a **3–4 line chapter-closing synthesis paragraph** bridging into Chapter 5.

---

## 3. UI Screenshot & Artifact Capture Engineering Rules

Every UI screenshot embedded in Chapter 4 MUST obey these 8 engineering rules (derived directly from forensic failures caught in audit):

1. **DPI-Safe Work-Area Geometry Clamping (Prevents Black Bottom-Bar Corruption)**:
   - On Windows with Per-Monitor V2 DPI awareness (`SetProcessDpiAwarenessContext(-4)`) at 125%–150% scaling, hardcoding `1460x860+20+20` creates a `1827×1094 px` window that overflows a `1920×1080` screen by `34 px` — causing `Win32 PrintWindow` to paint a **34 px pure-black strip containing leaked ghost pixels from previous tabs**!
   - **Mandatory Fix**: Query `SPI_GETWORKAREA` (`work_w, work_h`) and monitor DPI scale `s`, clamp logical window size to `w <= (work_w - 40) / s` and `h <= (work_h - 60) / s` (recommended sweet spot: **`1280×720+16+16`** at 100%–125% DPI → `1600×900 px` physical, zero clipping AND ~20% larger, more legible printed Thai UI fonts at `5.40 in` width!).
2. **Zero Stale-Canvas Ghosting**: When switching tabs programmatically, call `update_idletasks()` + `update()` + sleep `>= 0.7 s`, ensure old views are hidden/destroyed cleanly, and run a **post-capture pixel gate** asserting `0` dark rows (`black_frac > 0.50` in bottom `60 px`).
3. **100% B.E. (`พ.ศ.`) Date Consistency Across ALL Figures**:
   - Every date visible in every screenshot (receipt PDF, Dashboard KPIs, POS date field, Register table, Gallery cards & detail pane) MUST display **Buddhist Era (`dd/mm/2569`)** — NEVER raw SQLite ISO C.E. (`2026-11-25`)!
   - Seed demo receipts using the **same active date** as live POS/Dashboard "today" so Dashboard KPI `ยอดรับชำระวันนี้` shows a realistic non-zero total instead of `฿0.00`.
4. **Visible Scrollable Content & Selected State**:
   - Before capturing scrollable screens (e.g., POS with cart table), programmatically scroll so the key data rows (all 3 cart items totaling `฿1,130.00`) are visibly rendered — never capture a zero-height collapsed table header!
   - Before capturing action screens (e.g., Receipt Register Soft-Void), pre-select a relevant row (e.g., voided receipt `700605438`) so detail fields (`เลขที่:`) are populated.
5. **Clean Paths & Untruncated Chrome**:
   - Never expose `C:\Users\...\AppData\Local\Temp\...` paths; display a clean institutional path (e.g., `C:\SPVC_SmartReceipt\Receipts_2569`).
   - Keep window titles concise enough that Login/Dialog titlebars never clip with `...`.
6. **Print Legibility & Effective DPI**:
   - Target effective placed DPI **`>= 220–350 DPI`** (`source_px / width_in`), `width_in` `5.20–5.50 in` for desktop windows (`<= 5.77 in` printable width), `3.70–4.20 in` for portrait A4/A5 outputs, and `2.80–3.20 in` for narrow modal/login dialogs.
7. **Balanced Page Fill (No Half-Empty Pages)**:
   - Avoid stranding 1 screenshot alone on a page with `>45%` bottom whitespace (`P40` trap!). Pair either (a) 2 desktop screenshots (`5.20×2.95 in`) with brief connecting prose per page, OR (b) 1 screenshot + a 4–6 line analytical walkthrough paragraph.
8. **Uniform `ที่มา:` Line**: Include `ที่มา:` (`14 pt`, left-aligned) consistently under EVERY figure in Chapter 4 (or omit uniformly ONLY if explicitly instructed by advisor — never put `ที่มา:` on `ภาพที่ 6` while omitting it on `ภาพที่ 7`–`12`).

---

## 4. Data Table Engineering & Continuation Rules (`5.77 in` Portrait A4)

1. **Exact Column-Width Budgets (Sum `<= 5.77 in` / `8308 dxa`)**:
   - **3-Col Module Summary Table (`14 pt`, `compact: true`)**: `[1.26, 1.68, 2.83]` — fits `course_registration_view.py` on 1 line in Col 2 while maximizing description width in Col 3.
   - **7-Col Pytest Results Table (`14 pt`)**: `[0.40, 1.56, 1.83, 0.50, 0.44, 0.48, 0.56]` — fits `test_error_log_and_mutex.py` on 1 line in Col 2, prevents 6-line Col 3 squeeze, centers all 4 numeric columns (`ทั้งหมด/ผ่าน/ไม่ผ่าน/ร้อยละผ่าน` with `"100.00"` values), and uses non-breaking hyphen (`3\u2011Role`).
   - **5/6-Col Operational Benchmark Table (`14 pt`, `compact: true`)**: `[1.77, 0.72, 0.72, 0.72, 0.84, 1.00]` — crisp scannable 3-run + average + pass/status grid.
   - **4-Col User Satisfaction Table (`15 pt`)**:
     - While `[กรอกข้อมูลจริง]` placeholders are present: `[2.22, 1.15, 1.20, 1.20]` (prevents mid-word placeholder chops).
     - Once real numbers (`4.65`, `0.48`, `มากที่สุด`) are filled: `[2.77, 0.90, 0.90, 1.20]` (fits domain names cleanly on 1 line).
   - **3-Col Objective Synthesis Table (`15 pt`)**: `[1.80, 2.67, 1.30]` — consistent `15 pt` with Table 8, clean 3–4 line balance.
2. **Smart `split_at_rows` Balancing**:
   - Never hardcode splits that leave `>40%` empty whitespace on continuation pages (e.g., avoid `[1, 4, 4]` across 3 sparse pages when `[1, 8]` fits on 2 clean pages!).
   - Every table header row (`<w:tblHeader/>`) MUST have `<w:keepNext/>` on all cell paragraphs and `<w:cantSplit/>` on every row.
   - Under `academic_double`, non-final chunks MUST end with a **single bottom border** and ONLY the final chunk ends with a **double bottom border** (OVEC p. 81 rule 6).
3. **Typography Uniformity**: Use `14 pt` for dense/multi-column tables ($\ge 6$ cols or multi-line specs) and `15 pt` for standard 3–4 column tables — never let an unconfigured table drift to `16 pt`.
4. **Caption Punctuation & NBSP**: Use NBSP (`\u00A0`) inside `ภาคเรียนที่\u00A02/2569`, `ตารางที่\u00A06`, `ภาพที่\u00A06`, and before ` : ` so numbers or colons never orphan at line start.

---

## 5. Complete Authoring Templates

### 5.1 YAML Chapter 4 Template (`college_finance_project.yaml` / `ch04.yaml`)

```yaml
  - number: 4
    title: "ผลการวิเคราะห์ข้อมูล"          # OVEC ปวช. option: "ผลการดำเนินงาน"
    intro_paragraphs:
      - "บทนี้นำเสนอผลการพัฒนาระบบ[ชื่อระบบ] ผลการทดสอบประสิทธิภาพของระบบด้วยชุดทดสอบอัตโนมัติและการวัดสมรรถนะเชิงปฏิบัติงาน ผลการประเมินความพึงพอใจของผู้ใช้งาน และผลการวิเคราะห์ข้อมูลตามวัตถุประสงค์ของการวิจัย ดังรายละเอียดต่อไปนี้"
    sections:
      - id: "4.1"
        title: "ผลการพัฒนาระบบ[ชื่อระบบสั้น]"
        blocks:
          - type: "paragraph"
            text: "ผลการพัฒนาได้ระบบ [ชื่อระบบ] เวอร์ชัน [X.Y.Z] พัฒนาด้วยภาษา [ภาษา] จำนวน [N] ไฟล์ ([M] ไฟล์ไม่รวม __init__.py) รวม [LOC] บรรทัด แบ่งโครงสร้างตามสถาปัตยกรรมแบบแบ่งชั้น ดังสรุปโมดูลหลักในตารางที่\u00A06"
          - type: "table"
            id: "tbl_modules"
            title: "สรุปโมดูลหลักและฟังก์ชันการทำงานของระบบ [ชื่อระบบ]"
            font_size: 14
            compact: true
            split_at_rows: [1, 8]          # Calibrate so continuation page fills 65–85% (never >40% blank!)
            headers: ["โมดูล / หน้าจอ", "ไฟล์หลัก", "ฟังก์ชันและความสามารถสำคัญที่พัฒนาขึ้น"]
            col_widths_in: [1.26, 1.68, 2.83]
            align: ["left", "left", "left"]
            rows:
              - ["1. ชื่อโมดูล", "module_view.py", "สรุปฟังก์ชันหลักที่ตรวจสอบจากซอร์สโค้ดจริง"]
            source: "วิเคราะห์จากซอร์สโค้ดจริงของระบบ [ชื่อระบบ] เวอร์ชัน [X.Y.Z]"

          - type: "paragraph"
            text: "**ด้านการส่งออกเอกสารฉบับทางการ** ระบบสร้างเอกสารราชการรูปแบบ PDF/DOCX ประกอบด้วย[องค์ประกอบสำคัญ] ดังตัวอย่างผลลัพธ์จริงในภาพที่\u00A06"
          - type: "figure"
            id: "fig_output_sample"
            path: "figures/fig6_sample_output.png"
            caption: "ตัวอย่างเอกสารฉบับทางการที่ระบบส่งออกจริง (เลขที่ [XXXX] ภาคเรียนที่\u00A02/2569 วันที่ 25/11/2569)"
            width_in: 3.85
            source: "ผลลัพธ์การส่งออกจริงจากระบบ [ชื่อระบบ] เวอร์ชัน [X.Y.Z]"

          # Weave 2–3 lines of analytical prose before EACH screenshot or logical pair!
          - type: "paragraph"
            text: "**ด้านการยืนยันตัวตนและภาพรวมผู้บริหาร** ระบบกำหนดสิทธิ์ตามบทบาท 3 ระดับ (ADMIN, FINANCE และ AUDITOR) ดังแสดงในภาพที่\u00A07 และแสดงตัวชี้วัดหลัก 5 รายการพร้อมยอดจัดเก็บประจำวันในภาพที่\u00A08"
          - type: "figure"
            id: "fig_login"
            path: "figures/fig7_ui_login.png"
            caption: "หน้าจอเข้าสู่ระบบ (Login Window) พร้อมสิทธิ์การใช้งาน 3 บทบาท"
            width_in: 2.90
            source: "ภาพหน้าจอการทำงานจริงของระบบ [ชื่อระบบ] เวอร์ชัน [X.Y.Z]"
          - type: "figure"
            id: "fig_dashboard"
            path: "figures/fig8_ui_dashboard.png"
            caption: "หน้าจอแดชบอร์ดภาพรวมการเงิน (Executive Financial Dashboard) ภาคเรียนที่\u00A02/2569"
            width_in: 5.30
            source: "ภาพหน้าจอการทำงานจริงของระบบ [ชื่อระบบ] เวอร์ชัน [X.Y.Z]"

      - id: "4.2"
        title: "ผลการทดสอบประสิทธิภาพของระบบ"
        page_break_before: true
        blocks:
          - type: "paragraph"
            text: "คณะผู้จัดทำทดสอบความถูกต้องของระบบด้วยชุดทดสอบอัตโนมัติ Pytest [ver] บนระบบปฏิบัติการ [OS] (Python [ver]) ครอบคลุม [M] ชุดทดสอบ รวม [T] กรณีทดสอบ ผ่านครบทั้งหมด (ร้อยละ 100.00 สูงกว่าสมมติฐานข้อที่ 1 ที่กำหนดไม่น้อยกว่าร้อยละ 95.00) ดังรายละเอียดในตารางที่\u00A07"
          - type: "table"
            id: "tbl_pytest"
            title: "ผลการทดสอบระบบอัตโนมัติด้วย Pytest ทั้ง [M] โมดูล ([T] กรณีทดสอบ)"
            font_size: 14
            summary_rows: [-1]
            headers: ["ลำดับ", "ชุดทดสอบ (Test Module)", "ขอบเขตการตรวจสอบ", "ทั้งหมด", "ผ่าน", "ไม่ผ่าน", "ร้อยละ\nผ่าน"]
            col_widths_in: [0.40, 1.56, 1.83, 0.50, 0.44, 0.48, 0.56]
            align: ["center", "left", "left", "center", "center", "center", "center"]
            rows:
              - ["1", "test_core_suite.py", "Models, PBKDF2, 3\u2011Role RBAC, PDPA, DB CRUD, Void, Hash Chain", "35", "35", "0", "100.00"]
              - ["", "รวมทั้งหมด", "เวลาประมวลผลรวม 66.00 วินาที (ผ่านครบทุกโมดูล)", "174", "174", "0", "100.00"]
            source: "ผลการรันทดสอบจริงด้วยคำสั่ง pytest tests/ -p no:cacheprovider -v --tb=short"

          - type: "paragraph"
            text: "**ผลการทดสอบสมรรถนะเชิงปฏิบัติงาน (Operational Benchmark)** คณะผู้จัดทำจำลองการออกใบเสร็จยกห้องเรียนจำนวน 30 ฉบับพร้อมส่งออกไฟล์ PDF 30 หน้า ซ้ำจำนวน 3 รอบ ดังสรุปในตารางที่\u00A08"
          - type: "table"
            id: "tbl_benchmark"
            title: "ผลการทดสอบความเร็วการประมวลผลเชิงปฏิบัติงาน (ออกใบเสร็จยกห้อง 30 ฉบับ ทำซ้ำ 3 รอบ)"
            font_size: 14
            compact: true
            headers: ["รายการวัดสมรรถนะ", "รอบที่ 1", "รอบที่ 2", "รอบที่ 3", "ค่าเฉลี่ย", "ผลตรวจสอบ"]
            col_widths_in: [1.85, 0.72, 0.72, 0.72, 0.80, 0.96]
            align: ["left", "center", "center", "center", "center", "center"]
            rows:
              - ["บันทึกธุรกรรมแบบอะตอมมิก (ms)", "40.96", "31.64", "29.68", "34.09", "ไม่เกิดล็อก DB"]
              - ["ส่งออกไฟล์ PDF 30 หน้า (ms)", "196.56", "285.23", "250.49", "244.09", "666.8 KB"]
              - ["รวมเวลาทั้งหมดตั้งแต่บันทึกถึง PDF (ms)", "237.52", "316.87", "280.17", "278.19", "9.27 ms/ฉบับ"]
              - ["ตรวจความสมบูรณ์ลูกโซ่แฮช SHA-256", "ผ่าน", "ผ่าน", "ผ่าน", "ร้อยละ 100.00", "ผ่านทุกชุด"]
            source: "ผลการทดสอบจับเวลาจริงบนฐานข้อมูล SQLite 3 โหมด WAL (3 รอบแยกอิสระ)"

      - id: "4.3"
        title: "ผลการประเมินความพึงพอใจของผู้ใช้งาน"
        blocks:
          - type: "paragraph"
            text: "การประเมินความพึงพอใจของผู้ใช้งานระบบดำเนินการเก็บรวบรวมข้อมูลจากกลุ่มตัวอย่างจำนวน [กรอกข้อมูลจริง: N] คน ด้วยแบบสอบถามมาตราส่วนประมาณค่า 5 ระดับ จำนวน 16 ข้อ ครอบคลุม 4 ด้าน และแปลความหมายตามเกณฑ์ของบุญชม ศรีสะอาด (2560\u00A0: 121) ดังแสดงในตารางที่\u00A09"
          - type: "table"
            id: "tbl_satisfaction"
            title: "ผลการประเมินความพึงพอใจของผู้ใช้งานต่อระบบ (N = [กรอกข้อมูลจริง: N])"
            font_size: 15
            summary_rows: [-1]
            headers: ["ด้านที่ประเมิน", "ค่าเฉลี่ย\n(x̄)", "ส่วนเบี่ยงเบน\nมาตรฐาน (S.D.)", "ระดับ\nความพึงพอใจ"]
            col_widths_in: [2.22, 1.15, 1.20, 1.20]   # Tighten to [2.77, 0.90, 0.90, 1.20] once real values filled
            align: ["left", "center", "center", "center"]
            rows:
              - ["1. ด้านความถูกต้องและความครบถ้วนของฟังก์ชันการทำงาน", "[กรอกข้อมูลจริง]", "[กรอกข้อมูลจริง]", "[กรอกข้อมูลจริง]"]
              - ["2. ด้านความสะดวกและความง่ายต่อการใช้งาน (UI/UX)", "[กรอกข้อมูลจริง]", "[กรอกข้อมูลจริง]", "[กรอกข้อมูลจริง]"]
              - ["3. ด้านประสิทธิภาพ ความรวดเร็ว และรูปแบบเอกสารส่งออก", "[กรอกข้อมูลจริง]", "[กรอกข้อมูลจริง]", "[กรอกข้อมูลจริง]"]
              - ["4. ด้านความมั่นคงปลอดภัยและการสำรองข้อมูล", "[กรอกข้อมูลจริง]", "[กรอกข้อมูลจริง]", "[กรอกข้อมูลจริง]"]
              - ["รวมเฉลี่ยทุกด้าน", "[กรอกข้อมูลจริง]", "[กรอกข้อมูลจริง]", "[กรอกข้อมูลจริง]"]
            source: "วิเคราะห์ข้อมูลจากแบบสอบถามความพึงพอใจของผู้ใช้งาน (ภาคผนวก ข) แปลผลตามเกณฑ์บุญชม ศรีสะอาด (2560\u00A0: 121)"
          - type: "paragraph"
            text: "จากตารางที่\u00A09 พบว่าผู้ใช้งานมีความพึงพอใจโดยรวมอยู่ในระดับ [กรอกข้อมูลจริง: ระดับ] (ค่าเฉลี่ยเท่ากับ [กรอกข้อมูลจริง] ส่วนเบี่ยงเบนมาตรฐานเท่ากับ [กรอกข้อมูลจริง]) โดยด้านที่ได้คะแนนเฉลี่ยสูงสุดคือ [กรอกข้อมูลจริง: ด้านสูงสุด] และด้านที่ได้คะแนนรองลงมาคือ [กรอกข้อมูลจริง: ด้านต่ำสุด] เมื่อเปรียบเทียบกับสมมติฐานข้อที่ 2 (ระดับมากขึ้นไป ค่าเฉลี่ยตั้งแต่ 3.51 ขึ้นไป) พบว่า [กรอกข้อมูลจริง: ผลเทียบสมมติฐาน]"

      - id: "4.4"
        title: "ผลการวิเคราะห์ข้อมูลตามวัตถุประสงค์การวิจัย"
        page_break_before: true            # Bind heading + intro + Table 10 on ONE balanced page!
        blocks:
          - type: "paragraph"
            text: "จากการสังเคราะห์ผลการพัฒนาระบบ (4.1) ผลการทดสอบประสิทธิภาพ (4.2) และผลการประเมินความพึงพอใจ (4.3) เทียบกับวัตถุประสงค์ของการวิจัยทั้ง 3 ข้อ สรุปผลได้ดังตารางที่\u00A010"
          - type: "table"
            id: "tbl_objectives"
            title: "สรุปผลการวิเคราะห์ความสอดคล้องตามวัตถุประสงค์ของการวิจัย"
            font_size: 15
            headers: ["วัตถุประสงค์ของการวิจัย", "ผลการดำเนินงานที่ตรวจสอบได้", "สถานะ\nการบรรลุผล"]
            col_widths_in: [1.80, 2.67, 1.30]
            align: ["left", "left", "center"]
            rows:
              - ["ข้อ 1: ออกแบบและพัฒนาระบบ...", "พัฒนาเสร็จสมบูรณ์ครบ [8] โมดูล, ฐานข้อมูล [11] ตาราง [17] ดัชนี...", "บรรลุวัตถุประสงค์"]
              - ["ข้อ 2: ทดสอบประสิทธิภาพและความถูกต้อง", "Pytest ผ่าน 174/174 (ร้อยละ 100.00 >= สมมติฐานข้อที่ 1 ร้อยละ 95.00)...", "บรรลุตามสมมติฐานข้อที่ 1"]
              - ["ข้อ 3: ประเมินความพึงพอใจของผู้ใช้งาน", "แบบประเมิน 4 ด้าน 16 ข้อ [กรอกข้อมูลจริง: ค่าเฉลี่ยและ S.D.]...", "[กรอกข้อมูลจริง: สถานะเทียบสมมติฐานข้อที่ 2]"]
            source: "สังเคราะห์จากผลการพัฒนาระบบ (หัวข้อ 4.1), ผลทดสอบประสิทธิภาพ (หัวข้อ 4.2) และผลการประเมินความพึงพอใจ (หัวข้อ 4.3)"
          - type: "paragraph"
            text: "โดยสรุป ผลการวิเคราะห์ข้อมูลในบทที่ 4 ยืนยันว่าระบบที่พัฒนาขึ้นมีความครบถ้วนเชิงฟังก์ชันและผ่านเกณฑ์ประสิทธิภาพเชิงเทคนิคตามที่กำหนด ซึ่งจะนำไปสรุปผล อภิปรายผล และเสนอแนะแนวทางต่อยอดในบทที่ 5 ต่อไป"
```

### 5.2 Modular Markdown Template (`chapters/ch04.md`)

```markdown
# บทที่ 4 ผลการวิเคราะห์ข้อมูล

บทนี้นำเสนอผลการพัฒนาระบบ...

## 4.1 ผลการพัฒนาระบบ...

ผลการพัฒนาได้ระบบ... ดังสรุปใน {{ref:tbl_modules}}

<!-- table: id=tbl_modules title="สรุปโมดูลหลักและฟังก์ชันการทำงาน" font_size=14 compact=true split_at_rows=1,8 col_widths="22%,29%,49%" align="left,left,left" source="วิเคราะห์จากซอร์สโค้ดจริง" -->
| โมดูล / หน้าจอ | ไฟล์หลัก | ฟังก์ชันและความสามารถสำคัญที่พัฒนาขึ้น |
| --- | --- | --- |
| 1. แดชบอร์ดการเงิน | dashboard_view.py | การ์ด KPI 5 ตัวชี้วัด กรองตามภาคเรียน และส่งออก Excel |

![ตัวอย่างใบเสร็จรับเงินฉบับทางการ (ภาคเรียนที่ 2/2569 วันที่ 25/11/2569)](figures/fig6_sample_output.png){#fig_output width_in=3.85 source="ผลลัพธ์การส่งออกจริงจากระบบ"}

## 4.2 ผลการทดสอบประสิทธิภาพของระบบ
<!-- page_break_before: true -->
...
```

---

## 6. Real Pitfalls Caught in Forensic Audit (Anti-Regression Catalog)

| # | Real Failure Mode Found | Root Cause | Mandatory Prevention Rule |
| :-: | :--- | :--- | :--- |
| 1 | **34 px black bar + ghosted Dashboard text** on all 5 UI screenshots (`P38–P40`) | `1460×860+20+20` at 125% DPI = `1827×1094 px`, overflowing `1080p` screen by `34 px` | Clamp capture window inside `SPI_GETWORKAREA / dpi_scale` (`<= 1280×720`) + assert `0` dark rows in bottom `60 px` |
| 2 | **POS cart table collapsed to 0 rows** (`P38`) | `CTkScrollableFrame` not scrolled to Part 3 before `PrintWindow` | Programmatically scroll `yview_moveto(...)` so all populated table rows appear visibly in frame |
| 3 | **C.E. `2026-11-25` date inside Gallery** (`P40`) & `25/11` vs `26/11` drift (`P38`) | `receipt_gallery_view.py` skipped `format_receipt_date_thai()`; seeded date != live `today()` | Wrap ALL UI date labels with B.E. formatter; pin seeded receipts & live clock to ONE B.E. date |
| 4 | **Caption promises Audit Log tab not shown** (`P39`) | Single screenshot captured on Tab 1 (`ประวัติใบเสร็จ`) while caption cited Tab 2 (`Audit Log`) | Strict 1:1 caption-to-visible-UI parity; capture dedicated Audit Log tab showing SHA-256 verification |
| 5 | **Leaked repo path `SPVC_Document/user_inputs/` & `"ห้ามประมาณค่า"`** in rendered Ch. 4 (`P43`) | Author instructions placed in YAML `text:` / `note:` instead of comments/README | Ban internal paths & dev instructions from all rendered YAML text/notes; keep only clean `[กรอกข้อมูลจริง]` |
| 6 | **3-page sparse split (`[1, 4, 4]`)** wasting 48.2% & 41.4% of P34–P35 | Over-conservative manual `split_at_rows` + wide Col 2 starving Col 3 | Tighten `.py` column to `1.68 in`, widen description col, split `[1, 8]` across 2 balanced pages |
| 7 | **6 back-to-back screenshots with zero prose, no `ที่มา:`, 54.9% blank P40** | Single omnibus sentence on P37 + hard `page_break_before` on `4.2` | Weave 2–3 lines of prose per figure/pair; add uniform `ที่มา:` to all figures; avoid lone-figure pages |
| 8 | **`Mean` in Table 8 contradicting $\bar{x}$ in Ch. 3.6 + missing post-table analysis** (`P43`) | Copy-edited headers without cross-checking Ch. 3.6 & no interpretation block | Mirror Ch. 3.6 statistical symbols verbatim; always add post-table overall/max/min/hypothesis narrative |
| 9 | **Section `4.4` heading stranded on P43 while Table 9 jumps to P44 at `16 pt` with no `ที่มา:`** | `page_break_before: true` put on Table 9 instead of Section `4.4`; omitted `font_size` & `source` | Put `page_break_before: true` on Section `4.4`; set `font_size: 15`; always include `source:` + closing synthesis |

---

## 7. Dual Verification Checklists (Programmatic + Visual)

### A. Programmatic Pre-Flight & Post-Build Gates (Run Before Final Delivery)
1. **Live Truth & Lint**:
   - `pytest tests/ -p no:cacheprovider -v --tb=short` → 100% pass, counts match `4.2` Table 7 verbatim.
   - Codebase file/LOC script → matches `4.1` intro counts verbatim.
   - `lint_spvc_input.py --input <yaml_or_dir> --compact` → `0` errors (`N` parity, forbidden symbols, valid `split_at_rows`, image paths).
2. **Figure Pixel Integrity Gate (Add to Capture Script / Inspector)**:
   - Every PNG in `figures/`: effective DPI `>= 200`, width `<= 5.77 in`, **`0` black rows (`black_frac > 0.50`) in bottom 60 px**, zero temp-folder strings, zero C.E. (`202\d-`) date strings inside UI screenshots.
3. **OOXML + PDF Gate (`validate_spvc_docx.py` & `inspect_source_data.py`)**:
   - Strict Portrait A4 (`595.3×841.9 pt`), opening top margin `2.00 ± 0.05 in`, hidden opening page no. (`<w:titlePg/>`), continuous Arabic numbering afterward.
   - Every table: `sum(gridCol) <= 8308 dxa`, `<w:tblHeader/>` + `<w:keepNext/>` on 100% of header cells, `<w:cantSplit/>` on 100% of rows, uniform font size (`14 pt` dense / `15 pt` standard), valid `academic_double` (or locked `full_grid`) borders, `ที่มา:` present.
   - Zero leaked internal paths (`SPVC_Document/`, `user_inputs/`, `ห้ามประมาณค่า`) in DOCX body XML.
   - Zero non-final sparse pages (`whitespace_bottom_pct > 45%` on continuation table/figure pages).

### B. Final Visual Inspection Checklist (Human Preview / Pre-Print Sign-Off)
- [ ] **Chapter Opener**: `บทที่ 4` centered at `2.0 in` from top, 2 blank lines below title, no page number printed, first table/paragraph well-balanced.
- [ ] **Tables (`4.1`–`4.4`)**: No cramped columns or mid-word/hyphen splits (`3-`), uniform numeric alignment, readable B&W summary-row shading, clean `(ต่อ)` continuation headers without huge half-empty pages, `ที่มา:` under every table.
- [ ] **UI Screenshots (`4.1`)**: Zero black bars/cropped widgets/ghosted text, all scrollable tables show populated rows, 100% consistent B.E. (`พ.ศ.`) dates across every screen & receipt, printed UI text clearly legible on A4, every claimed module/tab (incl. Audit Log) actually visible, every figure woven into narrative prose with uniform `ที่มา:`.
- [ ] **Statistics & Synthesis (`4.3`–`4.4`)**: Exact symbol parity with Ch. 3.6 ($\bar{x}$, $S.D.$, Likert author), post-table narrative interpreting overall/max/min vs. Hypothesis #2, zero `[กรอกข้อมูลจริง]` placeholders left before final defense, Section `4.4` heading bound to Table 9 on one balanced page with closing synthesis into Chapter 5.
