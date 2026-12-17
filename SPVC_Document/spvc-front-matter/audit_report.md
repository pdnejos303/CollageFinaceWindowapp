# Forensic Audit Report — Front Matter (ส่วนหน้า: P01–P10)

**Target Document:**
- DOCX: [SPVC_Project_Report_CollegeFinanceGodApp.docx](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/output/SPVC_Project_Report_CollegeFinanceGodApp.docx) (`4,242,938 bytes`, 19 sections; Front Matter = Sections 1–9, `body[0..187]`)
- PDF: [SPVC_Project_Report_CollegeFinanceGodApp.pdf](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf) (`57 pages`, Portrait ISO A4 `595.4 × 841.8 pt`; Front Matter = Pages `1–10`)
- Source YAML: [college_finance_project.yaml](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/output/college_finance_project.yaml)
- Intake Form: [00_ตอบคำถามและกรอกข้อมูลจริง.txt](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/user_inputs/00_ตอบคำถามและกรอกข้อมูลจริง.txt)
- Generator / COM Hygiene: [generate_spvc_docx.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py), [export_and_render_pdf.py](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/spvc-project-doc/scripts/export_and_render_pdf.py)
- Reference Standard: OVEC Manual (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–83; [คู่มือการสร้างและฟอรแมท.md](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/คู่มือการสร้างและฟอรแมท.md#L685-L856)) & SPVC Defaults (`Q01–Q14`)

---

## 1. Executive Summary & Defect Tally

Visual inspection of all 10 rendered front-matter pages (`report_p01.png`–`report_p10.png`), cross-checked against official OVEC reference pages (`ovec_p22_m78.png`, `ovec_p23_m79.png`, `ovec_p24_m80.png`, `ovec_p27_m83.png`), raw OOXML (`word/document.xml`, `word/styles.xml`, `word/header1..12.xml`), and exact PDF bounding-box coordinates (`pypdfium2`), confirmed strong baseline compliance on paper size (`A4 Portrait`, `w:code="9"`), margins (`T=1.5"`, `L=1.5"`, `R=1.0"`, `B=1.0"`), font locking (`TH Sarabun New 16 pt`, zero `Angsana`/`Cambria`/`SegoeUISymbol` leaks), 1-page ceilings, and **100% TOC/LOT/LOF page-number accuracy (0 mismatches across 57 pages)**.

However, **24 concrete defects** were uncovered that automated Gate A (`validate_spvc_docx.py`) did **not** catch:

| Severity | Count | Key Issues |
| --- | :---: | --- |
| **P0 — Critical / Missing** | **5** | (1) `ใบรับรองโครงงานพัฒนาสมรรถนะวิชาชีพ` (page `ก`) missing from TOC; (2) 5 unfilled committee/approver/date placeholders + wrong year `2569` on Approval Page (OVEC p. 83 requires real wet signatures); (3) English Abstract missing `Advisor` & `Department` rows (broken TH/EN parity); (4) Unfilled survey placeholders `[กรอกข้อมูลจริง: N/Mean/S.D.]` on P04–P05 contradicting `SAMPLE_SIZE_N = 334` in `00_ตอบคำถามฯ.txt`; (5) Raw `[กรอกข้อมูลจริง]` leaked inside `ตารางที่ 8` LOT entry (P09). |
| **P1 — Visual / Format Distortion** | **13** | Severely cramped wet-signature room on P03 (`0.06"–0.11"` above `ลงชื่อ...` — ~1.5–2.8 mm!); P03 heading starts at `y=1.55"` (`18 pt`) instead of `2.00"` (`20 pt`); 4 fragmented font sizes on P03 (`14/14.5/15/16 pt`); P03 `ปีการศึกษา` label/value duplication; P01 low-res `200×200 px` logo (`148 DPI`); P01–P02 awkward English title split `(SPVC` / `Smart Receipt...`; P02 redundant `(ครูที่ปรึกษาโครงงาน)` under `ครูที่ปรึกษาโครงงาน` heading; P02 staggered author/student-ID lines; P04 missing `สถานศึกษา` row + TH/EN factual drift + raw English `Mean/S.D.` + alignment shift (`thaiDistribute` vs `both`); P07–P08 over-indented wrapped `TOC3` (`2.1.4`, `3.4.5`) + tight dot-leader collision (`2.1.3`, `4.1`) + cramped `สารบัญ (ต่อ)` → `เรื่อง/หน้า` gap (`0.09"`); P09–P10 `TOC1` style hijack (Word `Update Field` destroys hanging indents!) + static hanging-indent misalignment across 1-digit vs 2-digit numbers + LOT `2 spaces` vs LOF `1 space` inconsistency. |
| **P2 — Polish / Governance** | **6** | Cover binding-compensation horizontal offset documentation & bottom vertical balance (`bottom_gap=1.88"`); Cover `โดย` heavier than author names; stale `validation_report.json` (`pdf_pages: 58` vs actual `57`); P06 generic beneficiary wording; P09/P10 trailing empty `TableofFigures` paragraph + cached `PAGE ม` in unused continuation headers; P10 verbose captions (12/12 entries wrap to 2 lines). |

---

## 2. Explicit OVEC Manual vs. SPVC Default Discrepancy Matrix

Every deviation between the active SPVC report configuration and the official OVEC national manual (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–83) is cataloged below:

| Area | Current Report (SPVC ปวส. Default) | Official OVEC Manual (pp. 78–83) | Intake Lock (`00_ตอบคำถามฯ.txt`) | Status / Action |
| --- | --- | --- | --- | --- |
| **Front-Matter Components** | 9 parts: Cover, Inside Cover, Approval, Abstract TH, Abstract EN, Ack, TOC, LOT, LOF | 6 parts (p. 78): Cover, Inside Cover, Abstract TH, TOC, LOT, LOF | `Q07_EXTRA_FRONT_PAGES = 1` | **Intentional SPVC ปวส. extension**; must keep `include_approval_page`, `include_english_abstract`, `include_acknowledgement` explicitly locked. |
| **Front-Matter Page Numbers** | Thai letters `ก, ข, ค, ง, จ, ฉ, ช, ซ` top-right at `1.0"` on P03–P10 (`front_matter_page_numbers: "thaiLetters"`) | Unnumbered throughout front matter (p. 80 rule 1: *"ส่วนบทนำเรื่อง ไม่ต้องใส่เลขหน้า"*) | `Q04_FRONT_PAGE_NUMBERS = 1` | **Intentional SPVC switch**; document `"none"` switch cleanly for OVEC-strict submissions. |
| **Font Family** | `TH Sarabun New 16 pt` | `Angsana New` or `Cordia New 16 pt` (p. 79 rule 1) | `Q03_FONT = 1` | **Intentional SPVC/ราชการ standard**. |
| **Table Prefix in LOT** | `ตารางที่` (`ตารางที่ 1 .. 11`) | `ตาราง` (`ตาราง 1 .. 11`, p. 81 rule 2) | `Q05_TABLE_STYLE = 1` | **Intentional SPVC switch**; LOT header auto-follows `settings.table_prefix`. |
| **Heading Style in TOC** | Numbered (`1.1`–`5.3`, `1.4.1`–`5.3.2`) | Unnumbered major headings (p. 80 rule 2) | `Q06_HEADING_STYLE = 1` | **Intentional SPVC switch**. |
| **TOC / LOT / LOF Line Spacing** | `exact 19.5 pt` (`390 dxa`) | Single spacing (`1.0` / `240 dxa auto`, p. 79 rule 2) | Hardcoded in generator & COM hygiene | Intentional compression to prevent 3-page TOC spillover; visually clean with zero Thai diacritic clipping. |
| **Opening Heading Gap** | `1` blank line below `บทคัดย่อ` / `Abstract` / `กิตติกรรมประกาศ` / `สารบัญ` / `สารบัญตาราง` / `สารบัญภาพ` (`0` on P03 Approval top spacer!) | `2` blank lines below major chapter/bib headings (p. 80 rule 1, p. 82 rule 1) | Hardcoded | `1` blank line on P04–P10 looks balanced; **P03 missing 2.0" top opening is a P1 defect**. |
| **Foreign Terms in Thai Prose** | Raw English acronyms/metrics (`Mean`, `S.D.`, `RBAC`, `PDPA`, `Soft-Void`) in P04 Abstract TH | Thai term first with English in parentheses (p. 79 rule 6) | — | **P1 polish needed** on P04 Abstract TH (`ค่าเฉลี่ย`, `ส่วนเบี่ยงเบนมาตรฐาน`). |
| **Wet Committee Signatures** | 4 committee/approver names still `[กรอกข้อมูลจริง: ...]` + cramped `0.06"–0.11"` signature clearance | Original wet ink signatures required on every bound copy (p. 83 rule 2) | Unfilled in Section 3 of `00_ตอบคำถามฯ.txt` | **P0 blocker** before final printing & binding. |

---

## 3. Forensic Page-by-Page Audit (P01–P10)

### Page 01 (`report_p01.png`) — ปกนอก (Outer Cover)
- **OOXML / Geometry Facts:** Section 1 (`body[0..20]`); A4 Portrait `8.268 × 11.693 in` (`w:code="9"`); Margins `T=1.5"`, `L=1.5"`, `R=1.0"`, `B=1.0"`; Header/Footer empty (`header1.xml`, `footer1.xml`, unnumbered). Logo image `ปกนอก.png`: `200 × 200 px` RGBA, `150 DPI`, rendered at `1.35 × 1.35 in` (`wp:extent`). Text span: `y = 3.19–9.82 in`, `left_min = 1.62 in`, `right_min = 1.05 in`, `bottom_gap = 1.88 in` (`ws_bot = 16.0%`). Title TH `20 pt` bold (`sz=40`), Title EN `18 pt` bold (`sz=36`), `โดย` `16 pt` bold, Authors `16 pt` regular, College & Term `16 pt` bold.

| ID | Sev | Finding & Visual / OOXML Evidence | Concrete Fix Spec |
| --- | :---: | --- | --- |
| **FM-01** | **P1** | **Low-Resolution College Emblem (`200×200 px` → `148 DPI` at print size):** `ปกนอก.png` (`200×200 px`) stretched to `1.35 × 1.35 in` yields `148 DPI` (< `300 DPI` print standard and below `00_ตอบคำถามฯ.txt:345` guidance of `>= 600×600 px`). Inner motto `สุ.ส.นิ.ม.` and fine gold details appear soft on `report_p01.png`. | Replace `SPVC_Document/user_inputs/images/01_college_logo/ปกนอก.png` with a `>= 600×600 px` (`300 DPI`) transparent PNG or vector-exported crest. Add a `lint_spvc_input.py` warning when `logo_path` has `< 400 px` or effective DPI `< 250` at `1.35 in`. |
| **FM-02** | **P1** | **Awkward English Title Line Break (`(SPVC` Stranded at End of Line 2):** Visually on P01 (`[02]–[04]`), Line 2 ends with `Suphanburi Vocational College (SPVC` and Line 3 reads `Smart Receipt Desktop System)`, splitting the parenthetical system name across lines. | Support `metadata.project_title_en_lines` (list of explicit balanced lines, inverted-triangle style) in `generate_spvc_docx.py:2098-2105` (or embed `\n` handling). Split as: Line 1 `Development of a Desktop Tuition Receipt Issuing System` / Line 2 `for the Finance and Accounting Office, Suphanburi Vocational College` / Line 3 `(SPVC Smart Receipt Desktop System)`. |
| **FM-03** | **P2** | **Horizontal Visual Offset from Binding Margins (`L=1.5"` vs `R=1.0"`) & High Bottom Gap (`1.88"`):** Printable center sits at `x = 4.385 in` (`+0.25"` right of physical A4 center `4.134"`), making line 2 of EN title leave `1.62"` left vs `1.05"` right. Also bottom block stops at `y = 9.82"` (`bottom_gap = 1.88"`). | Document `L=1.5"` as intentional binding-spine compensation (and optionally support `settings.cover_symmetric_margins: true` for print-shop covers where the bindery centers the board). Increase bottom spacer in `build_cover(is_inside=False)` from `add_blank_line(3)` to `add_blank_line(4)` (`generate_spvc_docx.py:2149`) and place `level_th` and `department_th` on separate explicit centered lines. |
| **FM-04** | **P2** | **`โดย` Bold Weight Heavier Than Author Names:** `body[7]` (`โดย`) is `16 pt` bold while `body[9..10]` (author names) are `16 pt` regular, inverting visual emphasis. | In `generate_spvc_docx.py:2108`, set `bold=False` on `โดย` (or make both `โดย` and author names consistent weight per SPVC cover template). |

---

### Page 02 (`report_p02.png`) — ปกใน / ปกรอง (Inside Cover)
- **OOXML / Geometry Facts:** Section 2 (`body[21..44]`); A4 Portrait; SPVC margins; Unnumbered (`header2.xml`/`footer2.xml` empty). Starts with 2 empty paragraphs (`body[21..22]`) placing Thai title at `y = 2.14 in`; bottom line at `y = 9.65 in` (`bottom_gap = 2.04 in`). Includes student IDs and advisor block. Zero `(ถ้ามี)` markers.

| ID | Sev | Finding & Visual / OOXML Evidence | Concrete Fix Spec |
| --- | :---: | --- | --- |
| **FM-05** | **P1** | **Redundant Advisor Role Repetition:** Visually at center of `report_p02.png` (`body[34..35]`): bold heading **`ครูที่ปรึกษาโครงงาน`** is immediately followed by `นายณัญ กุลรัตน์ (ครูที่ปรึกษาโครงงาน)` — duplicating `"ครูที่ปรึกษาโครงงาน"` verbatim. | In `generate_spvc_docx.py:2132-2137`, suppress `({role})` whenever `role == "ครูที่ปรึกษาโครงงาน"` (matches the heading above) or `len(advisors) == 1`; only append `({role})` for distinct roles such as `ครูที่ปรึกษาร่วม` or `ครูประจำวิชาโครงงาน`. |
| **FM-06** | **P1** | **Jagged Misalignment of Author Names & Student IDs:** Lines `[06]–[07]` (`body[30..31]`) concatenate `f"{name_th}   รหัสนักศึกษา {sid}"` in centered paragraphs (`x = 2.87–5.88"` vs `x = 2.75–6.02"`), causing both the `นาย...` prefix and `รหัสนักศึกษา` to stagger vertically by `0.12–0.14 in`. | In `generate_spvc_docx.py:2111-2120`, when `is_inside=True` and `len(authors) >= 2` with `student_id`, render authors in a centered borderless 2-column table (e.g., `col_widths = [2.10, 2.00]` in, Col 1 left-aligned `name_th`, Col 2 left-aligned `รหัสนักศึกษา {sid}`, `top_dxa=10, bottom_dxa=10`) so both columns align vertically. |
| **FM-07** | **P1** | **Same English Title Awkward Parenthetical Split (`(SPVC` / `Smart Receipt...`):** Identical to `FM-02` on `body[25]`. | Fixed automatically by `FM-02` (`project_title_en_lines`). |

---

### Page 03 (`report_p03.png`) — ใบรับรองโครงงานพัฒนาสมรรถนะวิชาชีพ (Approval Page)
- **OOXML / Geometry Facts:** Section 3 (`body[45..58]`); A4 Portrait; SPVC margins; `pgNumType fmt="thaiLetters" start="1"`, `header3.xml` renders **`ก`** top-right (`y = 1.10 in`). Title (`body[45]`): `18 pt` bold at `y = 1.55 in` (**no `Heading 1`**, **no `0.5 in` top spacer**). Metadata table (`body[47]`): 6 rows, `5.77 in` (`[1.45, 4.32]`), `15 pt` (`sz=30`). Approval statement (`body[49]`): `16 pt`, `thaiDistribute`, `firstLine=0.5"`. Committee table (`body[52]`): 3 rows × 3 cols (`[1.92, 1.92, 1.93]`), `14.0 pt` (`sz=28`). Approver table (`body[55]`): 3 rows × 2 cols (`[2.88, 2.89]`), `14.5 pt` (`sz=29`). Date (`body[57]`): `15 pt` (`sz=30`) after `10 pt` spacer (`body[56]`). Bottom edge `y = 9.57 in` (`bottom_gap = 2.12 in`, `ws_bot = 18.1%`).

| ID | Sev | Finding & Visual / OOXML Evidence | Concrete Fix Spec |
| --- | :---: | --- | --- |
| **FM-08** | **P0** | **5 Unfilled Committee/Approver/Date Placeholders + Wrong Year (`พ.ศ. 2569` instead of `2570`):** Committee Chair, Member 1, Dept Head, Director, and Approval Date all contain `[กรอกข้อมูลจริง: ...]`. OVEC p. 83 mandates real committee signatures on every copy. Furthermore, defense is in Feb **2570** (`00_ตอบคำถามฯ.txt:155,178`), yet `approval_date_th` says `พ.ศ. 2569`. | Collect real names & defense date in `00_ตอบคำถามฯ.txt` (`COMMITTEE_CHAIR_NAME`, `COMMITTEE_MEMBER1_NAME`, `DEPARTMENT_HEAD_NAME`, `DIRECTOR_NAME`, `APPROVAL_DATE_TH`), update `metadata.approval` in YAML, and correct default year placeholder to `พ.ศ. 2570`. |
| **FM-09** | **P0** | **Approval Page (Page `ก`) Completely Omitted from Table of Contents (`สารบัญ`, P07):** `build_approval_page()` (`generate_spvc_docx.py:2175`) emits a plain centered paragraph instead of `Heading 1`, so P07 TOC jumps straight to `บทคัดย่อ ... ข` while leaving numbered page `ก` unaccounted for! | In `generate_spvc_docx.py:2175`, render the title via `self.add_opening_heading([("ใบรับรองโครงงานพัฒนาสมรรถนะวิชาชีพ", self.ch_title_sz)], include_in_toc=True, blank_lines_after=1)` (configurable via `settings.approval_in_toc: true` default) so `ใบรับรองโครงงานพัฒนาสมรรถนะวิชาชีพ ...... ก` appears cleanly as Entry 1 in TOC. |
| **FM-10** | **P1** | **Critically Cramped Wet-Signature Clearance Above `ลงชื่อ...` (`0.06"–0.11"` = `1.5–2.8 mm`!):** On `report_p03.png`, `คณะกรรมการสอบโครงงาน` ends at `y = 6.11"` and `ลงชื่อ...` sits at `y = 6.22"` (`0.11"` gap); `ผู้อนุมัติ` ends at `y = 8.06"` and `ลงชื่อ...` sits at `y = 8.12"` (**`0.06"` gap = 1.5 mm!**). Impossible to sign with a pen without overwriting the bold headings, despite **`2.12 in` of empty bottom margin**. | In `generate_spvc_docx.py:2276-2300`, add a `24–30 pt` exact vertical clearance (`self._add_exact_spacer(28, keep_with_next=True)` or `space_before_pt=28` on row 0 of `_sig_row`) between `คณะกรรมการสอบโครงงาน` / `ผู้อนุมัติ` and each `ลงชื่อ...` line (~`0.40 in` / `10 mm` wet-signature room). |
| **FM-11** | **P1** | **Inconsistent Top Opening Position (`y = 1.55"`) & Heading Size (`18 pt`) vs P04–P10 (`y = 2.06"`, `20 pt`):** P03 lacks `add_top_opening_spacer()`, starting `0.51 in` higher and `2 pt` smaller than every other opening page (`บทคัดย่อ`, `Abstract`, `กิตติกรรมประกาศ`, `สารบัญ`, etc.). | Resolved cleanly by `FM-09` (`add_opening_heading` at `20 pt` with `0.5 in` top spacer → `y = 2.00"`). Even with `+0.50"` top + `+0.78"` signature room (`+1.28"` total), bottom edge moves from `9.57"` to `~10.50"` — still cleanly within 1 page (`<= 10.69"`), especially once real names replace 2-line placeholders! |
| **FM-12** | **P1** | **4 Fragmented Font Sizes (`14.0`, `14.5`, `15.0`, `16.0 pt`) + Cramped 3-Column Committee Layout:** Committee signatures shrink to `14.0 pt` (`sz=28`), Approvers to `14.5 pt` (`sz=29`), Metadata/Date to `15.0 pt` (`sz=30`), Body to `16.0 pt`. Column 3 role wraps to orphan word `โครงงาน)`. | Standardize metadata table & date to `15–16 pt` and ALL signature rows to uniform `15 pt` (or `16 pt` once 2-line placeholders are replaced with real names); shorten col 3 role in YAML from `"กรรมการและเลขานุการ (ครูที่ปรึกษาโครงงาน)"` to `"กรรมการและเลขานุการ"` (advisor is already listed in row 4 of metadata table!) so all 3 roles fit cleanly on 1 line. |
| **FM-13** | **P1** | **Metadata Label/Value Redundancy (`ปีการศึกษา` \| `ภาคเรียนที่ 2 ปีการศึกษา 2569`):** `body[47]` row 5 repeats `"ปีการศึกษา"` in both columns. | Change left label in `generate_spvc_docx.py:2199` to `"ภาคเรียน / ปีการศึกษา"` with value `"ภาคเรียนที่ 2 ปีการศึกษา 2569"`, OR keep label `"ปีการศึกษา"` and strip prefix (`"2569"`). |

---

### Page 04 (`report_p04.png`) — บทคัดย่อ (Thai Abstract)
- **OOXML / Geometry Facts:** Section 4 (`body[59..68]`); `header4.xml` renders **`ข`** (`y = 1.10"`). Opening heading `บทคัดย่อ` (`Heading1`, `20 pt` bold) at `y = 2.06"`. Borderless 5-row KV table (`body[62]`, `grid=[1.30, 4.469]`, `16 pt`). Paragraph 1 (`body[64]`): `thaiDistribute`, `firstLine=0.5"`. Paragraph 2 (`body[65]`): **`jc=both`** (auto-switched due to long placeholder!). `คำสำคัญ:` (`body[67]`): `left=0.615"`, `hanging=0.615"` (line 2 at `x = 2.11"`). Bottom edge `y = 9.42"` (`bottom_gap = 2.27"`). Zero redundant metadata prefixes.

| ID | Sev | Finding & Visual / OOXML Evidence | Concrete Fix Spec |
| --- | :---: | --- | --- |
| **FM-14** | **P0** | **Unfilled Field-Evaluation Placeholders & Sample-Size Contradiction (`[กรอกข้อมูลจริง: N]` vs `SAMPLE_SIZE_N = 334`):** `body[65]` retains 4 placeholders (`N`, `มากที่สุด/มาก`, `Mean`, `S.D.`), whereas `00_ตอบคำถามฯ.txt:174` already records `SAMPLE_SIZE_N = 334` (Yamane from `2,500`). | Confirm whether `N = 334` (students/staff) or finance-staff-only sample will be surveyed; once collected via `00_ตอบคำถามฯ.txt` Section 5, replace all 4 placeholders in `abstract_th.paragraphs[1]` (and keep consistent with Ch. 1.4.3, 3.1.2, 4.3, 5.1). |
| **FM-15** | **P1** | **Missing `สถานศึกษา` Row in Thai Abstract Metadata Table (Asymmetric with P05 EN):** P04 has 5 rows (`ชื่อโครงงาน`, `ผู้จัดทำ`, `ครูที่ปรึกษา`, `สาขาวิชา`, `ปีการศึกษา`) and omits `สถานศึกษา`, whereas P05 has `Institution` and omits `Advisor`/`Department`. | In `generate_spvc_docx.py:2322-2328`, add `("สถานศึกษา", str(self.meta.get("college_name_th") or ""))` between `สาขาวิชา` and `ปีการศึกษา` so P04 and P05 share an identical 6-row metadata header. |
| **FM-16** | **P1** | **Mixed Alignment (`thaiDistribute` on Para 1 vs `both` on Para 2) + Non-OVEC English Metric Labels (`Mean =`, `S.D. =`):** Auto-fallback on long placeholders creates visibly looser word gaps on line `[19]` (`ระดับ [กรอกข้อมูลจริง: ...] (Mean = ... S.D. =`), and raw `Mean =` / `S.D. =` violates OVEC p. 79 rule 6 (Thai term first, English/symbol in parentheses). | In `college_finance_project.yaml:93`, rewrite metric phrasing in formal Thai academic style: `(ค่าเฉลี่ย = [กรอกข้อมูลจริง: ค่าเฉลี่ย], ส่วนเบี่ยงเบนมาตรฐาน = [กรอกข้อมูลจริง: ค่า S.D.])` (or `(x̄ = ..., S.D. = ...)` once real numbers are filled, which also eliminates the `both` fallback and restores uniform `thaiDistribute`). |

---

### Page 05 (`report_p05.png`) — Abstract (English Abstract)
- **OOXML / Geometry Facts:** Section 5 (`body[69..78]`); `header5.xml` renders **`ค`** (`y = 1.10"`). Opening heading `Abstract` (`Heading1`, `20 pt` bold) at `y = 2.10"`. Borderless **4-row** KV table (`body[72]`, `grid=[1.35, 4.419]`, `16 pt`). Paragraphs 1–2 (`body[74..75]`): `jc=both` (`JUSTIFY`), `firstLine=0.5"`. `Keywords:` (`body[77]`): `left=0.76"`, `hanging=0.76"` (line 2 at `x = 2.26"`). Bottom edge `y = 9.98"` (`bottom_gap = 1.71"`).

| ID | Sev | Finding & Visual / OOXML Evidence | Concrete Fix Spec |
| --- | :---: | --- | --- |
| **FM-17** | **P0** | **Missing `Advisor` and `Department` Rows in English Abstract Metadata Table:** Visually on `report_p05.png` (`body[72]`), only 4 rows render (`Project Title`, `Authors`, `Institution`, `Academic Year`), omitting `Advisor` and `Department` present on P04 TH! Root cause: `college_finance_project.yaml` lacks `metadata.department_en` and `metadata.advisors[0].name_en`, and `document_schema.yaml` fails to document either key. | (1) Add `department_en: "Information Technology (Computer Programmer)"` and `advisors[0].name_en: "[Fill: Advisor English Name]"` (confirm exact spelling of `นายณัญ กุลรัตน์`) in `college_finance_project.yaml`. (2) Document both keys in `resources/document_schema.yaml`. (3) Add a `lint_spvc_input.py` check warning if `include_english_abstract: true` lacks `department_en` or `advisors[].name_en`. (4) Tighten `abstract_en.paragraphs[0]` by ~1–2 lines so the 6-row table still maintains `bottom_gap >= 1.25 in` on 1 page. |
| **FM-18** | **P0** | **Unfilled Field-Evaluation Placeholders (`[Fill in: N/Mean/S.D./Highest/High]`):** Mirrors `FM-14`. | Update simultaneously with P04 TH once survey results are finalized (and standardize placeholder prefix to `[Fill: ...]` per schema). |
| **FM-19** | **P1** | **TH/EN Factual Content Drift:** P05 EN includes `"offline-first Windows application"`, `"3-role RBAC"`, and `"with verified SHA-256 integrity"` in Para 2 — phrases absent from P04 TH. | Synchronize `abstract_th` and `abstract_en` sentence-for-sentence so every scope, architecture, security, and benchmark claim has exact 1:1 TH/EN parity. |

---

### Page 06 (`report_p06.png`) — กิตติกรรมประกาศ (Acknowledgement)
- **OOXML / Geometry Facts:** Section 6 (`body[79..88]`); `header6.xml` renders **`ง`** (`y = 1.10"`). Opening heading `กิตติกรรมประกาศ` (`Heading1`, `20 pt` bold) at `y = 2.07"`. 3 body paragraphs (`body[82..84]`, `thaiDistribute`, `firstLine=0.5"`), 2 blank lines (`body[85..86]`), right-aligned sign-off `คณะผู้จัดทำ` (`body[87]`, `x = 6.57–7.26"`, `y = 7.15–7.35"`, matches 2 authors). Bottom edge `y = 7.35"` (`bottom_gap = 4.34"`).

| ID | Sev | Finding & Visual / OOXML Evidence | Concrete Fix Spec |
| --- | :---: | --- | --- |
| **FM-20** | **P2** | **Clean Layout; Minor Formality Polish Only:** P06 has zero visual distortions, zero orphan lines, crisp Thai wrapping, and proper `คณะผู้จัดทำ` sign-off. Minor polish: Paragraph 2 thanks executives generically (`ผู้บริหาร ครู อาจารย์`) rather than naming the College Director and Department Head once those names are collected in `00_ตอบคำถามฯ.txt`. | Optional: Once `DIRECTOR_NAME` and `DEPARTMENT_HEAD_NAME` are filled, name them explicitly in `acknowledgement.paragraphs[1]` (or via `EXTRA_ACKNOWLEDGEMENT`). |

---

### Pages 07–08 (`report_p07.png`, `report_p08.png`) — สารบัญ (Table of Contents)
- **OOXML / Geometry Facts:** Section 7 (`body[89..150]`); `titlePg=True`: Page 1 (`header8.xml`) renders **`จ`** (`y = 1.10"`), Page 2 (`header7.xml`) renders **`ฉ`** (`y = 1.10"`) + `18 pt` exact spacer + **`สารบัญ (ต่อ)`** (`y = 1.61"`, `20 pt` bold) + **`เรื่อง / หน้า`** (`y = 1.93"`, `16 pt` bold) + `6 pt` gap. Body uses `TOC \o "1-3" \h \z \u` (`body[94..148]`, 55 entries + 1 empty `body[149]`). Styles: `TOC1` (`left=0.35, hang=0.35`), `TOC2` (`left=0.65, hang=0.40`), `TOC3` (`left=1.00, hang=0.50`), all `TH Sarabun New 16 pt`, `exact 19.5 pt` (`390 dxa`), right dot-leader `5.77 in`. **Page numbers: 55/55 exact match (0 mismatches).** Bottom gaps: P07 `1.11 in`, P08 `1.54 in`.

| ID | Sev | Finding & Visual / OOXML Evidence | Concrete Fix Spec |
| --- | :---: | --- | --- |
| **FM-21** | **P1** | **Over-Indented Wrapped `TOC3` Entries (`2.1.4` on P07 & `3.4.5` on P08):** Visually on P07 `[22]–[23]`, `2.1.4 แนวคิด...` starts its text at `x ≈ 2.35"`, yet wrapped Line 2 (`และมาตรฐานการประเมินคุณภาพซอฟต์แวร์`) jumps right to **`x = 2.51"`** (`+0.16"` overshoot). Identical overshoot on P08 `[10]–[11]` (`3.4.5 ...` / `Workflow)` at **`x = 2.50"`**). Root cause: `TOC3` uses `left=1.00", hang=0.50"` (`first=0.50"`), overestimating `X.Y.Z ` width (`0.34"` in TH Sarabun New 16 pt). | Update `TOC2` and `TOC3` indents in BOTH `generate_spvc_docx.py:1637-1639` AND `export_and_render_pdf.py:237-239, 413-415`:<br>• `TOC1`: `left=0.55 in, hang=0.55 in` (`792/792 dxa`)<br>• `TOC2`: `left=0.50 in, hang=0.25 in` (`720/360 dxa`; first-line `0.25"`)<br>• `TOC3`: `left=0.85 in, hang=0.35 in` (`1224/504 dxa`; first-line `0.50"`, wrapped aligns under first char after `X.Y.Z `!). |
| **FM-22** | **P1** | **Tight Dot-Leader Collision on Near-Full Entries (`2.1.3` on P07, `4.1` & `ภาคผนวก ค` on P08):** On P07 `[21]` (`...(PDPA).....7`) and P08 `[16]` (`...(SPVC Smart Receipt).......23`), only 5–7 cramped dots separate the closing `)` from the page number with zero breathing margin. | Add `right_indent = 0.35 in` (`504 dxa`) to `TOC1`, `TOC2`, `TOC3`, and `TableofFigures` styles in `generate_spvc_docx.py:1614` & `export_and_render_pdf.py:270,490` while keeping the right dot-leader tab stop at `5.77 in` (`8308 dxa`). Word will wrap title text `0.35 in` before the page number column while right-aligning page numbers cleanly at `5.77 in`. |
| **FM-23** | **P1** | **Cramped Gap Between `สารบัญ (ต่อ)` and `เรื่อง / หน้า` on P08 (`0.09"` vs `0.38"` on P07):** Visually on `report_p08.png`, `เรื่อง` and `หน้า` (`y = 1.93"`) sit directly beneath `สารบัญ (ต่อ)` (`y = 1.61–1.84"`, gap `0.09"`), whereas P07 has a full blank line (`0.38"` gap). Root cause: `_configure_toc_continuation_header()` (`generate_spvc_docx.py:2476-2489`) omits a spacer between `p_title` and `p_cols`. | In `generate_spvc_docx.py:2481` (between `p_title` and `p_cols`), insert an exact `10–12 pt` spacer paragraph (`line=220, lineRule="exact"`) so `สารบัญ (ต่อ)` / `สารบัญตาราง (ต่อ)` / `สารบัญภาพ (ต่อ)` breathe cleanly above the column header row. |

*(Note: Missing `ใบรับรองโครงงานพัฒนาสมรรถนะวิชาชีพ` page `ก` in TOC is tracked as P0 `FM-09` above.)*

---

### Page 09 (`report_p09.png`) — สารบัญตาราง (List of Tables)
- **OOXML / Geometry Facts:** Section 8 (`body[151..168]`); `titlePg=True`: `header10.xml` renders **`ช`** (`y = 1.10"`). Opening heading `สารบัญตาราง` (`Heading1`, `20 pt` bold) at `y = 2.06"`; column headers **`ตารางที่`** / **`หน้า`** at `y = 2.68"`. Field: `TOC \h \z \t "SPVC Table Caption,1"` (`body[156..166]`, 11 entries + trailing empty `TableofFigures` `body[167]`). **All 11 entries populated with `st=TOC1`** + direct override `left=0.78", hanging=0.78"`. **Page numbers: 11/11 exact match (`8, 11, 20, 20, 22, 23, 31, 33, 34, 41, 44`), zero `(ต่อ)` leaks.** Bottom edge `y = 7.63"` (`bottom_gap = 4.06"`).

| ID | Sev | Finding & Visual / OOXML Evidence | Concrete Fix Spec |
| --- | :---: | --- | --- |
| **FM-24** | **P0** | **Unfilled Placeholder `[กรอกข้อมูลจริง]` Exposed in LOT (`ตารางที่ 8`):** Visually on `report_p09.png` line `[13]`: `System (N = [กรอกข้อมูลจริง]) ...... 33`. | Remove `(N = [กรอกข้อมูลจริง])` from `ตารางที่ 8` caption title (move `N = ...` into a table note or subtitle), OR fill real `N` from field survey before final export. |
| **FM-25** | **P1** | **Style Hijack (`st=TOC1` Instead of `TableofFigures`) + Fixed `0.78"` Hanging-Indent Overshoot on 1-Digit Tables (`ตารางที่ 1–9`):** Because the field uses `TOC \t "SPVC Table Caption,1"`, Word assigns `TOC1` (NOT `TableofFigures`) to all 11 entries! Clicking **Update Field** in MS Word resets every LOT entry to `TOC1` (`0.35"`), instantly shattering alignment. Furthermore, `export_and_render_pdf.py:318` hardcodes `0.78"` (correct for `ตารางที่ 10  ` at `x=2.30"`, but `+0.08"` too wide for `ตารางที่ 1–9` where line 1 title begins at `x=2.21"` while line 2 starts at `x=2.29"`). | (1) In `generate_spvc_docx.py:2528`, map LOT to a dedicated TOC level (e.g., `TOC \h \z \t "SPVC Table Caption,4"` with `TOC4` defined in `styles.xml` at `left=0.75", hang=0.75"` + `right_indent=0.35"`), OR use Word `SEQ` captions (`TOC \h \z \c "ตารางที่"`) which natively bind to `TableofFigures`! (2) In `export_and_render_pdf.py:317-319`, differentiate 1-digit (`0.71"`) vs 2-digit (`0.79"`) table numbers (or use a tab stop after `ตารางที่ X\t` at `0.82"` so every title aligns on one vertical axis). |
| **FM-26** | **P2** | **Dot-Leader Right Collision on `ตารางที่ 7` & `ตารางที่ 3` + Unused Continuation Header Cached `PAGE ม` (`header9.xml`):** `ตารางที่ 7` (`...31`) and `ตารางที่ 3` (`...20`) press dots tightly against the right parenthesis. `header9.xml` holds stale cached `PAGE ม` (harmless while 1 page; refreshes if LOT spans 2 pages). | Fixed automatically by `right_indent = 0.35 in` (`FM-22`). |

---

### Page 10 (`report_p10.png`) — สารบัญภาพ (List of Figures)
- **OOXML / Geometry Facts:** Section 9 (`body[169..187]`); `titlePg=True`: `header12.xml` renders **`ซ`** (`y = 1.10"`). Opening heading `สารบัญภาพ` (`Heading1`, `20 pt` bold) at `y = 2.06"`; column headers **`ภาพที่`** / **`หน้า`** at `y = 2.68"`. Field: `TOC \h \z \t "SPVC Figure Caption,1"` (`body[174..185]`, 12 entries + trailing empty `TableofFigures` `body[186]`). **All 12 entries populated with `st=TOC1`** + direct override `left=0.56", hanging=0.56"`. **Page numbers: 12/12 exact match (`15, 16, 17, 18, 19, 26, 27, 28, 28, 29, 29, 30`).** Bottom edge `y = 9.55"` (`bottom_gap = 2.14"`).

| ID | Sev | Finding & Visual / OOXML Evidence | Concrete Fix Spec |
| --- | :---: | --- | --- |
| **FM-27** | **P1** | **Hanging-Indent Undershoot on Double-Digit Figures (`ภาพที่ 10–12`) + `1-Space` vs `2-Space` Inconsistency with LOT + `st=TOC1` Hijack:** On `report_p10.png`, `ภาพที่ 10–12` line 1 titles start at `x ≈ 2.14"`, while wrapped line 2 drops LEFT to `x = 2.07"` (`-0.07"` undershoot because `0.56"` only fits 1-digit `ภาพที่ 1–9`). Additionally, figure captions use `1` space (`ภาพที่ 1 สถาปัตยกรรม...`) whereas table captions use `2` spaces (`ตารางที่ 1  เทคโนโลยี...`). Same `TOC1` Word `Update Field` fragility as `FM-25`. | (1) Standardize figure caption separator to 2 spaces (`ภาพที่ {n}  {title}`) matching OVEC p. 81 table rule & visual rhythm with P09 LOT. (2) Bind LOF field to `TOC \h \z \t "SPVC Figure Caption,5"` (`TOC5` style in `styles.xml`) or native `SEQ` (`TableofFigures`), and in `export_and_render_pdf.py:320-322` set hanging indent dynamically: `0.62"` (1-digit) / `0.70"` (2-digit) for 2-space captions (or `0.56"` / `0.64"` for 1-space). |
| **FM-28** | **P2** | **12 of 12 Figure Captions Wrap to 2 Lines (High Page Fill `y = 9.55"`):** Every single figure entry wraps onto 2 lines (24 lines total), leaving only `2.14"` bottom margin (adding 3 more figures would force a sparse 2nd LOF page). | Keep figure captions concise (`<= 68 chars`) when authoring future reports; move verbose explanatory clauses into the surrounding Ch. 3/4 narrative. |

---

### Process / Verification Artifact Finding
| ID | Sev | Finding & Evidence | Concrete Fix Spec |
| --- | :---: | --- | --- |
| **FM-29** | **P2** | **Stale `validation_report.json` (`pdf_pages: 58` vs actual `57`):** [validation_report.json](file:///D:/111Work/1111111/CollegeFinanceGodApp/SPVC_Document/output/verification/validation_report.json) (saved `1:37:22 PM`) predates the regenerated `.docx`/`.pdf` (`6:42–6:43 PM`, 57 pages). | Re-run `validate_spvc_docx.py --input <docx> --pdf <pdf> --report <json> --compact` after EVERY final Word COM PDF export so the JSON report never lags behind the PDF. |

---

## 4. Consolidated Code & YAML Fix Roadmap (Priority Order)

1. **YAML Data Fixes (`college_finance_project.yaml` + `00_ตอบคำถามฯ.txt`):**
   - Fill `metadata.approval` (4 missing names + correct `approval_date_th` to `พ.ศ. 2570`), shorten secretary role to `"กรรมการและเลขานุการ"`.
   - Add `metadata.department_en` and `metadata.advisors[].name_en` for P05 English Abstract parity.
   - Add `metadata.project_title_en_lines` (3 balanced lines keeping `(SPVC Smart Receipt Desktop System)` unbroken on line 3).
   - Replace `ปกนอก.png` (`200×200 px`) with a `>= 600×600 px` (`300 DPI`) emblem.
   - Remove `(N = [กรอกข้อมูลจริง])` from `ตารางที่ 8` caption title (or fill finalized survey results across P04, P05, Ch. 4.3, and `ตารางที่ 8`), and align P04 TH/P05 EN terminology + Thai statistical labels.
2. **Generator Fixes (`generate_spvc_docx.py`):**
   - `build_cover()` (`L2098–2169`): support `project_title_en_lines`; suppress duplicate `(role)` on Inside Cover when matching `"ครูที่ปรึกษาโครงงาน"`; render Inside Cover authors+IDs in a centered borderless 2-column table; put `level_th` and `department_th` on separate lines; add `+1` blank line above bottom block on Outer Cover.
   - `build_approval_page()` (`L2171–2310`): use `add_opening_heading(..., include_in_toc=True)` (`20 pt`, `y = 2.00"`), add `28 pt` wet-signature clearance above each `ลงชื่อ...` row, unify font sizes (`15–16 pt`), fix `ภาคเรียน / ปีการศึกษา` label.
   - `build_abstract_th()` (`L2322–2328`): add `สถานศึกษา` row for 6-row parity with Abstract EN.
   - `_configure_toc_continuation_header()` (`L2476–2490`): add `10–12 pt` exact spacer between `<Title> (ต่อ)` and column headers.
   - `init_styles()` (`L1637–1641`) & `build_list_of_tables/figures()` (`L2516–2551`): tune `TOC1/2/3` hanging indents (`0.55/0.55`, `0.50/0.25`, `0.85/0.35`), add `right_indent = 0.35 in` to prevent dot-leader collisions, and isolate LOT/LOF onto dedicated styles (`TOC4`/`TOC5` or native `SEQ`/`TableofFigures`) so Word `Update Field` never resets hanging indents.
3. **COM Hygiene & Validator Fixes (`export_and_render_pdf.py` + `validate_spvc_docx.py` + `lint_spvc_input.py`):**
   - Sync updated `TOC1..3` / `TOC4..5` indents + `right_indent = 0.35 in` + dynamic 1-digit vs 2-digit LOT/LOF hanging indents in `export_and_render_pdf.py`.
   - Add automated checks in `lint_spvc_input.py` / `validate_spvc_docx.py` for: logo resolution (`>= 400 px` / `>= 250 DPI`), `include_english_abstract` metadata parity (`department_en` + `advisors[].name_en`), Approval Page wet-signature vertical clearance (`>= 0.30 in`), Approval Page inclusion in TOC when `include_approval_page: true`, and zero placeholders inside LOT/LOF captions.
