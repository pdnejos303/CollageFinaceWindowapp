# Forensic Audit Report: Chapter 4 (`บทที่ 4 ผลการวิเคราะห์ข้อมูล`)

**Target Document:** `SPVC_Document/output/SPVC_Project_Report_CollegeFinanceGodApp.docx` & `SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf`  
**Source Configuration:** `SPVC_Document/output/college_finance_project.yaml` (lines 530–689) & `SPVC_Document/output/figures/capture_ui_and_receipt.py`  
**Audited Scope:** PDF Pages **P33–P44** (Body Pages **23–34**; 12 pages total) — Sections `4.1`–`4.4`, Tables `ตารางที่ 6`–`ตารางที่ 9`, Figures `ภาพที่ 6`–`ภาพที่ 12`  
**Standards Baseline:** OVEC National Manual (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–85; visual ref `ovec_p22_m78.png`–`ovec_p29_m85.png`), SPVC 5-Chapter Spec (`SPVC_Doucment.txt`), and `spvc-project-doc` v2.3 rules (`spvc_formatting_rules.md`, `spvc_structure_and_rubric.md`).

---

## 1. Executive Summary & Audit Scorecard

Although `validation_report.json` reported `"passed": true, "error_count": 0` under programmatic Zero-Vision checks, **direct visual inspection of all 12 rendered pages (`report_p33.png`–`report_p44.png`) paired with OOXML, pixel-level PNG, and PDF layout forensics uncovered 16 concrete defects — including 5 Critical (`P0`) defects** that would immediately fail advisor or committee review (OVEC Rubric 3.2 & 3.3 = 30 pts):

| Severity | Count | Summary of Key Defects |
| :--- | :---: | :--- |
| **P0 (Critical / Blocking)** | **5** | Corrupted 34 px black bottom bar + ghosted Dashboard text on all 5 full-window UI screenshots (`ภาพที่ 8`–`12`); collapsed zero-row cart table in POS screenshot (`ภาพที่ 9`); C.E. (`2026-11-25`) dates exposed in Gallery (`ภาพที่ 12`) due to app bug in `ui/receipt_gallery_view.py`; `ภาพที่ 11` caption claims Audit Log tab that is never shown; internal developer path (`SPVC_Document/user_inputs/`) and meta-instructions (`ห้ามประมาณค่าหรือสมมติตัวเลข`) leaked into rendered Section `4.3` academic prose/note + unfilled survey placeholders pending real field data. |
| **P1 (Visual / Format Distortion)** | **6** | Awkward 3-page split (`[1, 4, 4]`) on Table 6 leaving 48.2% blank on P34 & 41.4% blank on P35; `full_grid` vs OVEC p. 81 `academic_double` borders; zero prose connecting individual figures `ภาพที่ 7`–`12` + missing `ที่มา:` on `ภาพที่ 7`–`12` + 54.9% blank page on P40 + missing key module screenshots (Batch Class, อศท.28, Audit Log, Settings/Tutorial); Table 7 column squeeze (6-line wraps, `3-` split) + inconsistent right-aligned `100.00%` + 13-line wall-of-text benchmark; Table 8 uses `Mean` instead of Ch. 3.6's $\bar{x}$, lacks `ที่มา:` and post-table statistical interpretation; Section `4.4` heading stranded at bottom of P43 while Table 9 jumps to P44 with 43.1% blank space and no `ที่มา:`. |
| **P2 (Typography / Polish)** | **5** | Right-margin tightness (`0.95–0.96 in` vs `1.00 in`) on P33/P36/P42/P43; awkward caption wraps (`ภาคเรียนที่` / `2/2569` on `ภาพที่ 6`) & truncated Login titlebar (`ภาพที่ 7`); 3 mixed table font sizes (`14`, `15`, `16 pt`) inside one chapter; raw English technical identifiers in P42 prose without Thai-first phrasing (OVEC p. 79 rule 6) and `100` vs `100.00` precision drift; 1-space (`ภาพที่ X `) vs 2-space (`ตารางที่ X  `) caption prefix spacing. |

**Code-vs-Doc Truth Verification (PASSED):** Independent verification against the live codebase confirms all Chapter 4.1 code counts are 100% accurate: **41 `.py` files (38 non-`__init__.py`), 36,479 LOC** (`main.py`: 1 file / 149 LOC; `ui/`: 19 / 21,036; `core/`: 6 / 6,020; `exporters/`: 7 / 3,631; `tests/`: 8 / 5,643). All 12 pages are strict Portrait ISO A4 (`595.4 × 841.8 pt` / `11906 × 16838 dxa`, `w:code="9"`), and Chapter 4's opening top margin (`T = 2.02 in`), `<w:titlePg/>` page-number suppression on P33, and continuous body page numbering (`24`–`34`) pass cleanly.

---

## 2. Quantitative OOXML, PDF & Image Measurements

### 2.1 PDF Page Layout Metrics (`P33`–`P44`)

| PDF Page | Body Pg | Header | Top Margin (`in`) | Bottom Margin (`in`) | Left (`in`) | Right (`in`) | Bottom Whitespace | Body Ink % | Lines / Imgs | Visual Status |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **P33** | 23 | *(hidden ✓)* | **2.02** ✓ | 1.95 | 1.50 | 0.95 | 16.7% | 14.2% | 23 / 0 | P1: Only 1 Table 6 row fits |
| **P34** | 24 | `24` | 1.52 ✓ | **5.63** | 1.51 | 1.05 | **48.2%** | 8.4% | 17 / 0 | P1: Nearly half-empty split |
| **P35** | 25 | `25` | 1.52 ✓ | **4.85** | 1.50 | 1.02 | **41.4%** | 9.8% | 20 / 0 | P1: 41.4% blank + forced break |
| **P36** | 26 | `26` | 1.52 ✓ | 2.41 | 1.49 | 0.95 | 20.6% | 8.0% | 10 / 1 | P2: Receipt small; caption wrap |
| **P37** | 27 | `27` | 1.55 ✓ | **4.39** | 1.50 | 1.01 | **37.6%** | 9.2% | 8 / 1 | P1: Sparse page; no `ที่มา:` |
| **P38** | 28 | `28` | 4.74 *(img top ~1.50)* | 2.37 | 1.50 | 1.02 | 20.3% | 19.0% | 4 / 2 | **P0: Black bars; POS cart hidden** |
| **P39** | 29 | `29` | 4.75 *(img top ~1.50)* | 2.39 | 1.54 | 1.04 | 20.4% | 20.5% | 4 / 2 | **P0: Black bars; Audit Log missing** |
| **P40** | 30 | `30` | 4.75 *(img top ~1.50)* | **6.41** | 1.83 | 1.27 | **54.9%** | 13.5% | 2 / 1 | **P0: Black bar + C.E. date; P1: 55% blank** |
| **P41** | 31 | `31` | 1.56 ✓ | 1.73 | 1.50 | 1.01 | 14.8% | 13.2% | 30 / 0 | P1: Col 3 squeezed (`3-` wrap); `100.00%` align |
| **P42** | 32 | `32` | 1.52 ✓ | 1.46 | 1.50 | 0.95 | 12.5% | 20.4% | 30 / 0 | P1: 13-line benchmark wall of text |
| **P43** | 33 | `33` | 1.54 ✓ | 2.63 | 1.50 | 0.96 | 22.5% | 18.0% | 25 / 0 | **P0: Leaked dev path**; P1: `Mean` vs $\bar{x}$, `4.4` stranded |
| **P44** | 34 | `34` | 1.52 ✓ | **5.04** | 1.51 | 1.13 | **43.1%** | 12.5% | 18 / 0 | P1: 43.1% blank; no `ที่มา:`; 16 pt font |

*(Note: On P38–P40, `inspect_source_data.py` measures `Top Margin` from the first text line — i.e., the figure caption below the top screenshot — so `4.74–4.75 in` reflects image height `3.23 in` + `1.50 in` top margin.)*

### 2.2 Chapter 4 OOXML Table Measurements

| Table | DOCX Node(s) | Split Chunks | Cols & Grid Widths (`in`) | Sum Width | Font (`pt`) | Cell Pad (`dxa` T/B/L/R) | `tblHeader` + `keepNext` | `cantSplit` | Borders & Shading | `ที่มา:` / `หมายเหตุ:` |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| **ตารางที่ 6** | `TBL#346, 348, 350` | `1 + 4 + 4` (3 pp.) | 3: `[1.280, 1.840, 2.649]` | `5.769 in` (`8308 dxa`) | `14 pt` | `20 / 20 / 50 / 50` | `[0]` (`3/3` ✓) | `100%` ✓ | `full_grid` (`sz=6/4`), hdr `#EEF2F7` | `ที่มา:` ✓ (`14 pt`) |
| **ตารางที่ 7** | `TBL#374, 376` | `6 + 3` (2 pp.) | 7: `[0.420, 1.819, 1.430, 0.500, 0.450, 0.480, 0.670]` | `5.769 in` (`8308 dxa`) | `14 pt` | `28 / 28 / 50 / 50` | `[0]` (`7/7` ✓) | `100%` ✓ | `full_grid`, hdr `#EEF2F7`, sum `#F2F4F8` | `ที่มา:` ✓ (`14 pt`) |
| **ตารางที่ 8** | `TBL#383` | `1` chunk (1 p.) | 4: `[2.219, 1.150, 1.200, 1.200]` | `5.769 in` (`8308 dxa`) | `15 pt` | `36 / 36 / 75 / 75` | `[0]` (`4/4` ✓) | `100%` ✓ | `full_grid`, hdr `#EEF2F7`, sum `#F2F4F8` | `หมายเหตุ:` (dev warning!), **NO `ที่มา:`** |
| **ตารางที่ 9** | `TBL#388` | `1` chunk (1 p.) | 3: `[1.650, 2.719, 1.400]` | `5.769 in` (`8308 dxa`) | **`16 pt`** (default) | `36 / 36 / 75 / 75` | `[0]` (`3/3` ✓) | `100%` ✓ | `full_grid`, hdr `#EEF2F7` | **NONE** |

### 2.3 Chapter 4 Figure PNG & Pixel Corruption Measurements

| Figure | File (`output/figures/`) | Source Pixels | Placed Size (`in`) | Eff. DPI | Size | Bottom-60px Black-Bar Scan | `ที่มา:` | Critical Visual Defects |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- | :---: | :--- |
| **ภาพที่ 6** | `fig6_sample_receipt_output.png` | `1246×1760` | `3.35×4.73` | `371.9` | 115 KB | Clean (`0` dark rows) | ✓ | Small printed text; caption splits `ภาคเรียนที่ / 2/2569` |
| **ภาพที่ 7** | `fig7_ui_login.png` | `627×739` | `2.80×3.30` | `223.9` | 27 KB | 1 px dark edge (`y=738`) | ✗ | Truncated titlebar (`วิทยาลัยอาชีวศึกษาสุ...`); sparse P37 |
| **ภาพที่ 8** | `fig8_ui_dashboard.png` | `1827×1094` | `5.40×3.23` | `338.3` | 111 KB | **CORRUPT: 34 px (`y=1060..1093`, 100% black)** | ✗ | Bottom charts clipped; `ยอดรับชำระวันนี้ ฿0.00` (date drift) |
| **ภาพที่ 9** | `fig9_ui_pos.png` | `1827×1094` | `5.40×3.23` | `338.3` | 135 KB | **CORRUPT: 34 px (`y=1060..1093`, 100% black)** | ✗ | **Part 3 cart table 0 visible rows**; date `26/11/2569` mismatch |
| **ภาพที่ 10** | `fig10_ui_students_pdpa.png` | `1827×1094` | `5.40×3.23` | `338.3` | 139 KB | **CORRUPT: 34 px (`y=1060..1093`, 100% black)** | ✗ | Ghosted Dashboard text in black bar; tiny printed text |
| **ภาพที่ 11** | `fig11_ui_register_audit.png` | `1827×1094` | `5.40×3.23` | `338.3` | 145 KB | **CORRUPT: 34 px (`y=1060..1093`, 100% black)** | ✗ | **Audit Log tab NOT shown**; `เลขที่:` empty; fee col truncated |
| **ภาพที่ 12** | `fig12_ui_gallery.png` | `1827×1094` | `5.40×3.23` | `338.3` | 162 KB | **CORRUPT: 34 px (`y=1060..1093`, 100% black)** | ✗ | **C.E. `2026-11-25` dates everywhere**; 54.9% blank P40 |

---

## 3. Page-by-Page Forensic Visual Audit (`P33`–`P44`)

- **P33 (Body p. 23 — `report_p33.png`)**: Chapter opening layout is structurally sound: `บทที่ 4` (`20 pt` bold) + `ผลการวิเคราะห์ข้อมูล` (`18 pt` bold) centered with `T = 2.02 in` (`pgMar top=2160 dxa` + `720 dxa` exact spacer), 2 blank lines below, page number suppressed (`titlePg=True`). Intro paragraph ends with a single-word tail (`ต่อไปนี้`). Section `4.1` intro verifies cleanly against the codebase. **Defect (`P1-1`)**: Table 6 starts near the bottom with only 1 data row (`ตั้งค่าเริ่มต้น & เข้าสู่ระบบ`) before breaking to P34. **Defect (`P1-2`)**: Uses `full_grid` rather than OVEC p. 81 `academic_double`. **Defect (`P2-1`)**: Right margin `0.95 in` (slight English token overhang).
- **P34 (Body p. 24 — `report_p34.png`)**: Page number `24` positioned cleanly at top-right (`1.00 in`). Bold `ตารางที่ 6 (ต่อ)` + repeating header row render cleanly with zero LOT duplication. **Defect (`P1-1`)**: Only 4 rows (`1.`–`4.`) appear because `split_at_rows: [1, 4, 4]` forces an early page break, wasting **48.2%** of the page (`B = 5.63 in`). **Defect (`P1-2`)**: Non-final split chunk uses same border weight as final chunk (under `academic_double`, must use single bottom border).
- **P35 (Body p. 25 — `report_p35.png`)**: `ตารางที่ 6 (ต่อ)` + rows `5.`–`8.` + `14 pt` flush-left `ที่มา:`. All `.py` filenames (`course_registration_view.py`, `receipt_register_view.py`, `receipt_gallery_view.py`) fit on single lines without mid-word breaks ✓. **Defect (`P1-1`)**: Leaves **41.4%** blank at bottom (`B = 4.85 in`) because the subsequent paragraph forces `page_break_before: true`.
- **P36 (Body p. 26 — `report_p36.png`)**: Bold lead-in `ด้านการส่งออกเอกสารฉบับทางการ` + `ภาพที่ 6` (`3.35×4.73 in`) + `ที่มา:`. Receipt Garuda emblem, B.E. date `25/11/2569`, term `2/2569`, 3 fee items totaling `1,130.00`, and Thai text `หนึ่งพันหนึ่งร้อยสามสิบบาทถ้วน` are accurate and crisp. **Defect (`P2-2`)**: Caption breaks awkwardly across lines between `ภาคเรียนที่` and `2/2569`; receipt's empty vertical center makes printed text small (`width_in: 3.35` can safely expand to `3.85 in`).
- **P37 (Body p. 27 — `report_p37.png`)**: Bold lead-in `ด้านส่วนติดต่อผู้ใช้จริงของระบบ (Live Application User Interface)` introduces all 6 screenshots at once (`ดังแสดงในภาพที่ 7 ถึงภาพที่ 12`), followed by `ภาพที่ 7` (Login Window, `2.80×3.30 in`). **Defect (`P1-3`)**: **37.6%** bottom blank (`B = 4.39 in`), zero dedicated prose explaining Login RBAC controls, and missing `ที่มา:` (inconsistent with `ภาพที่ 6`). **Defect (`P2-2`)**: Window titlebar truncates `วิทยาลัยอาชีวศึกษาสุ...`; 1 px black bottom edge (`y=738`); caption splits `(ADMIN,` / `FINANCE และ AUDITOR)`.
- **P38 (Body p. 28 — `report_p38.png`)**: Stacked `ภาพที่ 8` (Dashboard) and `ภาพที่ 9` (Smart Receipt POS), each `5.40×3.23 in` with zero prose between them and no `ที่มา:`. **CRITICAL `P0-1`**: Both screenshots exhibit a **34 px pure-black corrupted bottom strip** (`y=1060..1093`) containing clipped white ghosted Dashboard headers (`5 อันดับค่าธรรมเนียมยอดนิยม ... แนวโน้มใบเสร็จรายวัน`). **CRITICAL `P0-2`**: In `ภาพที่ 9`, `ส่วนที่ 3 : รายการค่าธรรมเนียมที่เลือกไว้ในใบเสร็จ` (`3 รายการ`, `฿1,130.00`) is **completely collapsed to 0 visible data rows**. **Defect (`P0-3`/`P1`)**: Dashboard shows `ยอดรับชำระวันนี้ ฿0.00 (ออก 0 ใบเสร็จวันนี้)` while POS shows `26/11/2569` (contradicting `25/11/2569` on `ภาพที่ 6` & `ภาพที่ 11`).
- **P39 (Body p. 29 — `report_p39.png`)**: Stacked `ภาพที่ 10` (Students PDPA) and `ภาพที่ 11` (Receipt Register), zero prose between them, no `ที่มา:`. **CRITICAL `P0-1`**: Identical **34 px black corrupted strip with leaked Dashboard text** at the bottom of BOTH screenshots. **CRITICAL `P0-4`**: `ภาพที่ 11` caption promises *"และการตรวจสอบประวัติการทำงาน (Audit Log)"*, yet only the first tab (`ประวัติใบเสร็จ & รายงาน`) is displayed — **the Audit Log tab and SHA-256 Hash Chain verification badge are completely absent**, and the bottom Void bar has an empty `เลขที่:` field. `รายการค่าธรรมเนียม` column clips mid-character (`ค่ารักษาสภาพแวดล้อม (330), เ`).
- **P40 (Body p. 30 — `report_p40.png`)**: `ภาพที่ 12` (In-App Receipt Gallery) sits alone at top. **CRITICAL `P0-1`**: Same **34 px black corrupted bottom bar** with leaked Dashboard text. **CRITICAL `P0-3`**: Every thumbnail and preview detail displays **Christian Era `2026-11-25`** (`วันที่ 2026-11-25`) instead of B.E. `25/11/2569` (app bug in `ui/receipt_gallery_view.py`). **Defect (`P1-3`)**: **54.9% empty whitespace** (`B = 6.41 in`) due to `page_break_before: true` on Section `4.2`; no `ที่มา:`; no narrative prose.
- **P41 (Body p. 31 — `report_p41.png`)**: Section `4.2 ผลการทดสอบประสิทธิภาพของระบบ` + 4-line intro + `ตารางที่ 7` (rows 1–6). Header, `cantSplit`, and `tblHeader` + `keepNext` (`7/7`) work properly. **Defect (`P1-4`)**: Col 3 (`ขอบเขตการตรวจสอบ`, `1.43 in`) is overly narrow (6-line wraps on Row 1, stranding `3-` at line end) while Col 2 (`1.82 in`) has surplus whitespace; Col 7 (`ร้อยละผ่าน`, `0.67 in`) is cramped and `right`-aligned while Cols 4–6 are `center`-aligned.
- **P42 (Body p. 32 — `report_p42.png`)**: `ตารางที่ 7 (ต่อ)` + rows 7–8 + bold summary row (`รวมทั้งหมด`, `174 / 174 / 0 / 100.00%`, `#F2F4F8` shading — very faint in print) + `ที่มา:`. Followed by Operational Benchmark paragraph. **Defect (`P1-4`)**: The Operational Benchmark dumps 8+ quantitative metrics (3 runs of DB atomic + PDF export + per-receipt latency + file size + SHA-256 + Excel streaming) into a single **13-line wall of text** without a structured table. **Defect (`P2-1`)**: Raw English identifiers (`database is locked`, `write_only streaming`, `verify_audit_integrity()`) lack Thai-first phrasing (OVEC p. 79 rule 6); `ร้อยละ 100` omits `.00` used on P41; right margin `0.95 in`.
- **P43 (Body p. 33 — `report_p43.png`)**: Section `4.3` + `ตารางที่ 8` + Section `4.4` heading & 3-line intro. Placeholder cells (`[กรอกข้อมูลจริง]`) wrap cleanly on 1 line with zero mid-word chops ✓. **CRITICAL `P0-5`**: Rendered body prose leaks internal repo path `SPVC_Document/user_inputs/` and author meta-instructions (`มากรอกแทนเครื่องหมายระบุช่องว่าง`), and `หมายเหตุ:` prints developer guardrail `"ห้ามประมาณค่าหรือสมมติตัวเลข"` directly inside the thesis! **Defect (`P1-5`)**: Table 8 uses `(Mean)` instead of Chapter 3.6's $\bar{x}$, omits `ที่มา:`, and omits post-table analytical interpretation tied to Hypothesis #2 (`≥ 3.51`). **Defect (`P1-6`)**: Section `4.4` heading + 3-line intro are stranded at the bottom of P43 while Table 9 jumps to P44.
- **P44 (Body p. 34 — `report_p44.png`)**: `ตารางที่ 9` alone at top (`B = 5.04 in`, **43.1% blank**). **Defect (`P1-6`)**: Detached from Section `4.4` heading; **missing `ที่มา:`/`หมายเหตุ:`** (OVEC p. 81 rule 1); missing concluding chapter synthesis paragraph; **font size `16 pt`** (inconsistent with `14 pt` on Tables 6–7 and `15 pt` on Table 8), causing 6-line vertical wrapping in Col 1 (`1.65 in`). **Defect (`P0-5`)**: Row 3 still holds empirical survey placeholders awaiting field data.

---

## 4. Defect Registry & Concrete Fix Specifications

### 4.1 Critical (`P0`) Defects

#### `P0-1` — 34 px Black Corrupted Bar & Dashboard Ghost Bleed on `ภาพที่ 8`–`ภาพที่ 12` (P38–P40)
- **Root Cause (`capture_ui_and_receipt.py:395`):** `main_root.geometry("1460x860+20+20")` scaled at 125% Windows DPI renders at `1827×1094 px` starting at `y = 20` (`bottom = 1114 px > 1080 px` display height; `1094 - 1060 = 34 px` off-screen unrendered DWM buffer retaining stale `CTkScrollableFrame` pixels).
- **Fix Spec (`capture_ui_and_receipt.py`):**
  1. Query physical monitor work area via `SystemParametersInfoW(SPI_GETWORKAREA, ...)` and window DPI via `GetDpiForWindow(hwnd)` (or `tk.winfo_fpixels('1i') / 96.0`), then size `main_root` strictly inside `work_area` — e.g. **`1280x720+16+16`** (at 125% DPI = `1600×900 px < 1040 px` usable height → zero off-screen clipping AND ~20% larger, crisper UI text when placed at `5.50 in`!).
  2. Before each `capture_tk_window()` call, ensure `main_root.lift()`, `main_root.focus_force()`, destroy/hide previous tab widget cleanly, and sleep `0.8s` with `update_idletasks()` + `update()`.
  3. Add an automated post-capture pixel gate in `capture_tk_window()` (and `inspect_source_data.py`): fail loudly if >2 rows in the bottom 50 px have `black_frac > 0.50` (`r < 15 and g < 15 and b < 15`).

#### `P0-2` — Collapsed Zero-Row POS Cart Table in `ภาพที่ 9` (P38)
- **Root Cause (`ui/pos_view.py:910` + `capture_ui_and_receipt.py:419-424`):** Inside `scroll_normal` (`CTkScrollableFrame`), Part 1 + Part 2 fill the entire top viewport, pushing Part 3's `DataTable` rows below the fixed bottom total bar.
- **Fix Spec (`capture_ui_and_receipt.py`):** After `pos.refresh_cart_ui()` and `main_root.update()`, scroll `pos.scroll_normal._parent_canvas.yview_moveto(0.32)` (verify all 3 cart rows + Part 1 student header + bottom `฿1,130.00` total bar are visible simultaneously) before calling `capture_tk_window()`.

#### `P0-3` — C.E. Date (`2026-11-25`) Exposed in `ภาพที่ 12` & Cross-Figure Date Drift (`25/11` vs `26/11`) (P38, P40)
- **Root Cause:** (1) `ui/receipt_gallery_view.py:1081, 1136, 1268` renders raw `rec.receipt_date` (`"2026-11-25"`) without calling `format_receipt_date_thai()`; (2) `capture_ui_and_receipt.py:210-255` seeds receipts on `"2026-11-25"` while live POS/Dashboard use system `today()` (`2026-11-26`), making Dashboard `ยอดรับชำระวันนี้ = ฿0.00`.
- **Fix Spec:**
  1. In `ui/receipt_gallery_view.py`, import `format_receipt_date_thai` from `core.config` and wrap `rec.receipt_date` on lines 1081, 1136, and 1268 (`format_receipt_date_thai(rec.receipt_date)`) so Gallery displays `25/11/2569` matching Register & PDF receipts.
  2. In `capture_ui_and_receipt.py`, seed receipts with `today_iso = datetime.date.today().isoformat()` (or pin a single deterministic B.E. date across seeded receipts, Dashboard "today", and `pos.entry_date`) so `ภาพที่ 6`, `8`, `9`, `11`, `12` share ONE consistent B.E. date and Dashboard shows non-zero `ยอดรับชำระวันนี้ = ฿15,940.00 (ออก 7 ใบเสร็จวันนี้)`.

#### `P0-4` — `ภาพที่ 11` Caption Claims Audit Log Tab Not Present in Screenshot (P39)
- **Fix Spec (`capture_ui_and_receipt.py` + `college_finance_project.yaml`):**
  1. In `fig11_ui_register_audit.png`, pre-select voided receipt `700605438` so the bottom Void bar shows `เลขที่: 700605438`, and tighten `ภาพที่ 11` caption to *"หน้าจอทะเบียนประวัติใบเสร็จและการยกเลิกใบเสร็จแบบไม่ลบข้อมูล (Soft-Void)"*.
  2. Capture a dedicated screenshot `fig12_ui_audit_log.png` with `reg` switched to tab `"ประวัติการทำงาน (Audit Log)"` showing the SHA-256 Hash Chain verification banner (`verify_audit_integrity(): PASS`), renumbering Gallery to `ภาพที่ 13`.

#### `P0-5` — Leaked Developer Path (`SPVC_Document/user_inputs/`) & Author Warning in Rendered Section `4.3` + Pending Survey Data (P43–P44)
- **Fix Spec (`college_finance_project.yaml:639, 657`):**
  - Replace the leaked developer instruction in `4.3` prose (L639):
    ```yaml
    text: "การประเมินความพึงพอใจของผู้ใช้งานระบบ SPVC Smart Receipt Desktop System ดำเนินการเก็บรวบรวมข้อมูลจากกลุ่มตัวอย่างจำนวน [กรอกข้อมูลจริง: N] คน โดยใช้แบบสอบถามมาตราส่วนประมาณค่า 5 ระดับ จำนวน 16 ข้อ ครอบคลุม 4 ด้านหลัก และแปลผลตามเกณฑ์ของบุญชม ศรีสะอาด (2560 : 121) ดังแสดงในตารางที่ 8"
    ```
  - Replace `note:` in Table 8 (L657) with a proper academic `source:` (and keep developer instructions ONLY in `SPVC_Document/user_inputs/README_วิธีกรอกข้อมูล.txt` and YAML comments):
    ```yaml
    source: "วิเคราะห์ข้อมูลจากแบบสอบถามความพึงพอใจของผู้ใช้งาน (ภาคผนวก ข) แปลผลตามเกณฑ์บุญชม ศรีสะอาด (2560 : 121)"
    ```
  - Before final bound submission, run `apply_user_inputs.py` with real field survey responses so zero `[กรอกข้อมูลจริง]` tokens remain in Section `4.3`, Table 8, Table 9, Abstract, and Section `5.1`.

---

### 4.2 High-Impact (`P1`) Defects

#### `P1-1` — Table 6 Awkward 3-Page Split (`[1, 4, 4]`) Leaving 48.2% & 41.4% Blank Pages (P33–P35)
- **Fix Spec (`college_finance_project.yaml:542-565`):**
  - Adjust `col_widths_in: [1.26, 1.68, 2.83]` (still fits `course_registration_view.py` on 1 line at `14 pt`, saves ~1 line/row in Col 3).
  - Change `split_at_rows: [1, 4, 4]` → **`split_at_rows: [1, 8]`** (or put `page_break_before: true` with all 9 rows on ONE compact page after expanding `4.1` intro by 2–3 lines). With `[1, 8]`, Table 6 spans **2 clean pages** instead of 3 sparse pages, eliminating ~90% of a wasted page! Remove unnecessary `page_break_before: true` on L565 if space permits or keep clean natural break.

#### `P1-2` — Table Borders (`full_grid` vs OVEC p. 81 `academic_double`) & Faint Summary Shading (P33–P44)
- **Fix Spec:**
  - If advisor selects **strict OVEC** (`ovec_p25_m81.png` rule 6): set `settings.table_border_style: "academic_double"` (generator already renders double top, single header bottom, no vertical lines, single bottom on non-final split chunks, and double bottom on final chunk — lines 977–1024 of `generate_spvc_docx.py`).
  - If advisor locks **SPVC `full_grid`**: keep `full_grid` explicitly recorded in `สิ่งที่ยังไม่ชัดเจนและข้อมูลที่ต้องการ.md`, and darken `summary_rows` shading in `generate_spvc_docx.py:3449` from `#F2F4F8` to `#E6ECF5` so total rows remain clearly distinguishable in B&W laser printing.

#### `P1-3` — Missing Per-Figure Narratives, Missing `ที่มา:` on `ภาพที่ 7`–`12`, Sparse P37/P40, & Missing Key Modules (P36–P40)
- **Fix Spec (`college_finance_project.yaml:567-599`):**
  1. Add consistent `source:` to EVERY figure (`ภาพที่ 6`–`12+`): e.g. `source: "ภาพหน้าจอการทำงานจริงของระบบ SPVC Smart Receipt Desktop System เวอร์ชัน 2.0.0"`.
  2. Weave concise 2–3 line analytical prose before each figure (or logical pair) explicitly citing `ดังแสดงในภาพที่ X` and calling out concrete evidence (RBAC 3-role switch, KPI metrics, 3-mode POS + Thai baht-text, PDPA masking `1-7299-XXXXX-20-5`, Soft-Void `700605438` + Audit Log SHA-256, In-App Gallery 150 DPI zoom).
  3. Add screenshots for missing flagship modules referenced in `1.4.1` & Table 6: **Batch Classroom Studio** (`batch_class_view.py`), **Course Registration อศท.28** (`course_registration_view.py`), **Audit Log SHA-256 tab**, and **Admin Settings / Backup** (`settings_view.py`).
  4. Pair figures (2 per page at `width_in: 5.20` with brief prose, or 1 figure + analytical paragraph) and remove unnecessary `page_break_before: true` on `4.2` (L602) if the last figure + narrative only fills half the page — eliminating P37's 37.6% and P40's 54.9% voids.

#### `P1-4` — Table 7 Column Squeeze, Alignment Mismatch & 13-Line Benchmark Wall of Text (P41–P42)
- **Fix Spec (`college_finance_project.yaml:606-633`):**
  - Rebalance Table 7 widths: `col_widths_in: [0.40, 1.56, 1.83, 0.50, 0.44, 0.48, 0.56]` (sum `5.77 in`; Col 2 `1.56 in` still fits `test_error_log_and_mutex.py` cleanly on 1 line at `14 pt` while widening Col 3 by `+0.40 in`!).
  - Change Col 7 header to `"ร้อยละ\nผ่าน"` (or `"ร้อยละผ่าน"`) and use uniform `align: ["center", "left", "left", "center", "center", "center", "center"]` with values `"100.00"` (dropping repeated `%` sign since header states `ร้อยละ`). Use non-breaking hyphen `3\u2011Role` in Row 1 so `3-` never strands at line end.
  - Convert the 13-line Operational Benchmark wall of text (P42) into a **4-line intro + compact 5-row Benchmark Summary Table** (`ตารางที่ 8`: DB Atomic 30 receipts `34.09 ms`, PDF 30-page export `244.09 ms`, Total E2E `278.19 ms / 0.28 s`, Avg per receipt `9.27 ms`, Audit Hash Chain `100.00%` + Excel Streaming `>5,000 rows`) so examiners verify performance in 3 seconds.

#### `P1-5` — Table 8 Statistical Symbol (`Mean` vs $\bar{x}$), Missing `ที่มา:`, & Missing Analytical Narrative (P43)
- **Fix Spec (`college_finance_project.yaml:640-658`):**
  - Align Table 8 headers with Chapter 3.6 Eq. (3.3)–(3.4): `"ค่าเฉลี่ย\n(x̄)"` (verify `TH Sarabun New` renders `x\u0304` cleanly without Cambria fallback — if font-shifted, use `ค่าเฉลี่ย (Mean)` consistently in BOTH Ch. 3.6 & Ch. 4.3 or render OMML/styled symbol; NEVER contradict Ch. 3.6!) and `"ส่วนเบี่ยงเบน\nมาตรฐาน (S.D.)"` and `"การแปลผล"` / `"ระดับ\nความพึงพอใจ"`.
  - Add mandatory `source:` line and a **3–4 line post-table narrative template** below Table 8 summarizing overall $\bar{x}$ & $S.D.$, highest/lowest domains, and explicit comparison against Hypothesis #2 (`≥ 3.51`, ระดับมากขึ้นไป).

#### `P1-6` — Stranded Section `4.4` Heading on P43, Empty P44, Missing `ที่มา:`, & `16 pt` Table 9 Font Drift (P43–P44)
- **Fix Spec (`college_finance_project.yaml:659-688`):**
  - Move `page_break_before: true` from Table 9 (L666) to **Section `4.4`** (L660) — keeping `4.4` heading + intro + Table 9 + a 3-line chapter-closing synthesis paragraph together on one balanced page!
  - Set `font_size: 15` on Table 9 (matching Table 8), tune `col_widths_in: [1.80, 2.67, 1.30]`, add `source: "สังเคราะห์จากผลการพัฒนาระบบ (4.1), ผลทดสอบอัตโนมัติ (4.2) และผลการประเมินความพึงพอใจ (4.3)"`, and explicitly cite `สมมติฐานข้อที่ 1 (≥ ร้อยละ 95)` and `สมมติฐานข้อที่ 2 (≥ 3.51)` in Rows 2–3.

---

### 4.3 Polish (`P2`) Defects

- **`P2-1` (P33, P36, P42, P43)**: Right margin `0.95–0.96 in` due to unbreakable English spans (`Desktop System`, `Operational Benchmark`) under `thaiDistribute`, and raw English identifiers (`database is locked`, `write_only streaming`) on P42 without Thai-first phrasing (OVEC p. 79 rule 6). Standardize `ร้อยละ 100` → `ร้อยละ 100.00` on P42; avoid 1-word tail `ต่อไปนี้` on P33.
- **`P2-2` (P36–P37)**: Insert NBSP `ภาคเรียนที่\u00A02/2569` in `ภาพที่ 6` caption; widen `ภาพที่ 6` from `3.35` → `3.85 in`; widen `LoginWindow` slightly or shorten `LoginWindow` title in `capture_ui_and_receipt.py` so titlebar does not truncate with `...` and crop 1 px black bottom edge.
- **`P2-3` (P33–P44)**: Standardize Chapter 4 table font sizes: `14 pt` for dense/wide tables (Tables 6 & 7), `15 pt` for standard 3–4 column tables (Tables 8 & 9) — zero `16 pt` drift.
- **`P2-4` (P33–P44)**: Confirm 1-space (`ภาพที่ X `) vs 2-space (`ตารางที่ X  `) caption prefix convention in `generate_spvc_docx.py:3632` vs `L3521`.
- **`P2-5` (Generator & Validator Anti-Regression)**: Add 4 automated checks to `validate_spvc_docx.py` / `inspect_source_data.py` so Zero-Vision QA catches these automatically:
  1. **Bottom-strip black-bar detector** on every PNG in `figures/` (`>2` rows with `black_frac > 0.50` in bottom 60 px → `ERROR`).
  2. **Leaked internal-path / meta-instruction detector** in DOCX body paragraphs (`SPVC_Document/`, `user_inputs/`, `ห้ามประมาณค่า`, `มากรอกแทน` → `ERROR`).
  3. **Table `ที่มา:` parity check** (flag data tables lacking `ที่มา:` per OVEC p. 81 rule 1) and **figure `ที่มา:` consistency check** within a chapter.
  4. **Sparse non-chapter-end page detector** (`whitespace_bottom_pct > 45%` on continuation table/figure pages → `WARNING`/`ERROR`).
