# Forensic Audit Report — Chapter 2 (บทที่ 2 เอกสารและงานวิจัยที่เกี่ยวข้อง)

- **Target Document**: `SPVC_Document/output/SPVC_Project_Report_CollegeFinanceGodApp.docx` & `SPVC_Document/output/verification/SPVC_Project_Report_CollegeFinanceGodApp.pdf`
- **Source YAML**: `SPVC_Document/output/college_finance_project.yaml` (lines 214–325; `bibliography` lines 746–809)
- **Inspected Scope**: PDF Pages **P16–P22** (Document Pages **6–12**, 7 pages total; DOCX body elements `P[231]`–`P[265]`, 2 split tables across 4 `<w:tbl>` blocks)
- **Standards Audited Against**:
  1. **OVEC National Manual** (*คู่มือการจัดโครงงานพัฒนาสมรรถนะวิชาชีพ*, pp. 78–83; visually verified on `ovec_p22_m78.png`–`ovec_p26_m82.png` and `SPVC_Document/คู่มือการสร้างและฟอรแมท.md` lines 685–830)
  2. **SPVC 5-Chapter Outline** (`SPVC_Document/SPVC_Doucment.txt`, lines 8–12: `2.1`–`2.4`)
  3. **SPVC Generator & Rules** (`SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py`, `references/spvc_formatting_rules.md`, and live `requirements.txt`)

---

## 1. Executive Summary & Scorecard

While Chapter 2 passes all automated structural/margin gates (`validation_report.json`: `passed: true`, strict Portrait A4 `11906×16838 dxa`, exact `2.02"` opening top margin on P16, hidden opening page number, continuous Arabic `7`–`12`, exact `requirements.txt` version parity, and 100% 1:1 bibliography key presence), **visual + OOXML forensic inspection uncovered 18 concrete defects** (`5 P0`, `6 P1`, `7 P2`).

The most severe issues are:
1. **Duplicate in-text citations** violating OVEC p. 81 Rule 3.2 in **4 of 5 related studies** (§2.3) plus 2 institutional/statute citations (§2.1.1, §2.1.3).
2. **Missing visual Conceptual Framework Diagram** (`แผนภาพกรอบแนวคิดในการวิจัย`) in §2.4 — replaced solely by an awkwardly split 1+3 row text table that leaves **52.9% of P22 blank**.
3. **8 raw-English foreign institutional citations** omitting Thai framing before parentheses (OVEC p. 79 Rule 6 & p. 81 Rule 3.3).
4. **Raw developer folder artifact leak (`EXofBill`)** in Table 2 Row 1 (P21) and **missing `ที่มา:` source line** on Table 2 (P22, OVEC p. 81 Rule 1).
5. **Sub-pixel top-border dropout** on top-of-page tables (P18, P19, P22) at 1.5× PDF render (`sz="6"` = `0.75 pt` single border vs OVEC p. 81 Rule 6 `academic_double`), plus **2 Thai mid-word breaks** (`อะซิงโค / รนัส` on P19; `(วร / ยุทธ` on P20) and **zero `space_before`** above `Heading 3` (`2.1.1`–`2.1.4`).

| Dimension | Status | Defect Count | Key Findings |
| --- | --- | --- | --- |
| Opening Page Geometry (P16) | **PASS** | 0 P0 / 0 P1 / 1 P2 | `2.02"` top (`0.5"` spacer + `1.5"` margin), centered `20/18 pt` bold, 2 blank lines, intro para, hidden page no. |
| Subsections `2.1`–`2.4` Completeness | **FAIL (P0)** | 1 P0 / 1 P1 / 3 P2 | All 4 headings present, but §2.4 lacks visual IPO diagram; §2.1 stacked headings; §2.3 & §2.4 lack closing synthesis. |
| Tables (Table 1 & Table 2) | **FAIL (P0)** | 2 P0 / 3 P1 / 1 P2 | `EXofBill` leak, missing `ที่มา:` on Table 2, bad 1+3 split (52.9% blank P22), top-border dropout at 1.5×, `full_grid` vs OVEC `academic_double`, narrow `0.72"` Version col. |
| Citations & Bibliography Parity | **FAIL (P0)** | 2 P0 / 1 P1 / 1 P2 | 100% key presence (18/18 cited in Ch. 2), but 6 duplicate author/title citations (OVEC Rule 3.2) + 8 raw-English org citations (OVEC Rule 3.3). |
| Typography, Indents & Wrapping | **WARN (P1)** | 0 P0 / 2 P1 / 1 P2 | `Heading 3` `space_before=0 pt` crowding; 2 Thai mid-word breaks (`อะซิงโค/รนัส`, `วร/ยุทธ`); multi-line `2.1.4` no hanging indent. |

---

## 2. OOXML & Rendered PDF Telemetry (Pages 16–22)

Measured from `word/document.xml`, `word/styles.xml`, and `inspect_source_data.py --layout --pages 16-22`:

| PDF Page | Doc Page | Section / Elements | Paper & Orient | Margins (T / B / L / R in) | Bottom WS % | Lines / Chars | Images | Critical Visual Observations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **P16** | *(6, hidden)* | `P[231]`–`P[240]` (Title, Intro, `2.1`, `2.1.1`, `2.1.2`) | A4 Portrait (`595.4×841.8 pt`) | `2.02` / `1.46` / `1.49` / `0.95` | 12.5% | 25 / 1,689 | 0 | Clean 2.0" drop & 2 blank lines; `2.1.1` stacked under `2.1`; `2.1.2` crowded (`space_before=0`); duplicate `สอศ.` in-text citation. |
| **P17** | `7` | `P[241]`–`P[246]` (`2.1.3`, `2.1.4`, `2.2` intro) | A4 Portrait | `1.52` / `1.14` / `1.50` / `0.95` | 9.8% | 30 / 2,231 | 0 | `2.1.4` crowded & 2nd line unhung; duplicate PDPA title + `2562. 2562`; 8 raw-English org citations (NIST, ISO, 6 Python libs). |
| **P18** | `8` | `P[247]`, `TBL[248]` (Table 1 rows 1–7) | A4 Portrait | `1.51` / `4.26` / `1.51` / `1.12` | **36.4%** | 20 / 929 | 0 | Top border invisible at 1.5× (`top_dark=0.0`); caption hanging indent accurate (`Δ=0.006"`); `3.x (Built- / in)` wrap; `full_grid` lacks OVEC single-bottom split indicator. |
| **P19** | `9` | `P[249]`, `TBL[250]` (Table 1 rows 8–12), `P[251]`–`P[254]` (`ที่มา:`, `2.3`, Study 1) | A4 Portrait | `1.52` / `1.40` / `1.49` / `0.95` | 12.0% | 29 / 1,763 | 0 | Top border invisible at 1.5×; mid-word break `อะซิงโค / รนัส`; `ที่มา:` touches bottom border & 2nd line unhung; Study 1 duplicate author+year citation. |
| **P20** | `10` | `P[254]` cont., `P[255]`–`P[257]` (Studies 2–4) | A4 Portrait | `1.55` / `1.12` / `1.49` / `0.95` | 9.6% | 31 / 2,403 | 0 | Studies 2, 3, 4 ALL duplicate full author+year in parentheses; mid-name break `(วร / ยุทธ`; Study 2 missing article ID `: e2613`. |
| **P21** | `11` | `P[258]`–`P[261]`, `TBL[262]` (Study 5, `2.4`, Table 2 row 1) | A4 Portrait | `1.54` / `2.06` / `1.50` / `0.95` | 17.6% | 27 / 1,705 | 0 | No synthesis after Study 5; no visual IPO diagram in §2.4; raw folder name `EXofBill` leaked in Table 2 Row 1; unnecessary split after Row 1 (`split_at_rows: [1]`). |
| **P22** | `12` | `P[263]`, `TBL[264]` (Table 2 rows 2–4), `P[265]` (`sectPr`) | A4 Portrait | `1.52` / `6.19` / `1.51` / `1.02` | **52.9%** | 14 / 633 | 0 | Over half page blank due to forced 1+3 split; top border invisible at 1.5×; **missing `ที่มา:` source line**; no closing narrative for §2.4. |

### Key OOXML Measurements Verified
- **Section Properties (`P[230]` & `P[265]`)**: `pgSz w=11906 h=16838 code=9 orient=portrait`; `pgMar top=1.5" left=1.5" right=1.0" bottom=1.0" header=1.0" footer=0.5"`; `<w:titlePg/>` active (hides page number on P16, displays Arabic `7`–`12` on P17–P22).
- **Chapter 2 Opening (`P[231]`–`P[234]`)**: `P[231]` exact spacer `line="720" lineRule="exact"` (`0.50 in`, `keepNext`); `P[232]` `Heading1` (`center`, `20 pt` bold `บทที่ 2` + `<w:br/>` + `18 pt` bold `เอกสารและงานวิจัยที่เกี่ยวข้อง`, rendered at `y = 2.019"`); `P[233]`–`P[234]` = 2 blank paragraphs.
- **Heading Hierarchy**:
  - `Heading2` (`2.1`, `2.2`, `2.3`, `2.4`): `16 pt` bold (`w:b`+`w:bCs`), left `0.0"`, `space_before = 320 dxa` (`16 pt`), `keepNext`, `keepLines`.
  - `Heading3` (`2.1.1`–`2.1.4`): `16 pt` bold (`w:b`+`w:bCs`), `ind left="720"` (`0.50 in` SPVC numbered; OVEC p. 80 Rule 3 is `0.75 in` / char 12), **`space_before = 0` (`sp={}`)**, no hanging indent.
- **Table Geometry (`TBL[248]`, `TBL[250]`, `TBL[262]`, `TBL[264]`)**:
  - Total width = `8308 dxa` (`5.7694 in`, exact fit within `5.77 in` printable width), `tblLayout="fixed"`, `jc="center"`, `tblCellMar top=36 bottom=36 left=75 right=75 dxa`.
  - Table 1 (`15 pt` cells): `gridCol = [1.15", 1.45", 0.7201", 2.4493"]`, `hdr=True`, `cantSplit=True`, header `kwn=True`, header shading `#EEF2F7`.
  - Table 2 (`16 pt` inherited cells): `gridCol = [1.85", 1.9993", 1.9201"]`, `hdr=True`, `cantSplit=True`, header `kwn=True`, header shading `#EEF2F7`.
  - Borders on all 4 chunks: `tblBorders` `top/left/bottom/right single sz="6"`, `insideH/insideV single sz="4"`; header row `tcBorders` `top/left/bottom/right single sz="6"`.
  - **Caption Hanging Alignment**: `P[247]` (`ตารางที่ 1`) & `P[261]` (`ตารางที่ 2`) use `SPVCTableCaption` with `ind left="1035" hanging="1035"` (`0.7188"`). On P18, `ต` starts at `1.5072"`, `เ` (`เทคโนโลยี`) at `2.2264"`, and wrapped line 2 `D` (`Desktop`) at `2.2321"` (`Δ = 0.0057"` ≈ `0.4 pt` — **exact alignment PASS**).

---

## 3. Page-by-Page Forensic Audit (P16–P22)

### Page 16 (Doc Page 6 — Chapter 2 Opening, `2.1`, `2.1.1`, `2.1.2`)
- **PASS**: Exact `2.02"` top margin to `บทที่ 2`, centered `20 pt`/`18 pt` bold without underline, single-line chapter title (`เอกสารและงานวิจัยที่เกี่ยวข้อง`, inverted-triangle split unnecessary), 2 blank lines below title, hidden page number, lead-in intro paragraph (`firstLine = 0.50"`), `thaiDistribute` balanced with zero over-stretched lines. `ซอมเมอร์วิลล์ (Sommerville. 2016 : 29-34)` and `ซอมเมอร์วิลล์ (Sommerville. 2016 : 156-158)` are textbook OVEC p. 81 Rule 3.3 citations.
- **DEFECT [P0-3] (L12–L13)**: `แนวปฏิบัติของสำนักงานคณะกรรมการการอาชีวศึกษา (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 ก; 2563 ข)` duplicates the corporate author name right after stating it in prose (OVEC p. 81 Rule 3.2 violation). Should be `สำนักงานคณะกรรมการการอาชีวศึกษา (2563 ก; 2563 ข)`.
- **DEFECT [P1-4] (L15)**: `2.1.2 วงจรการพัฒนาระบบ (System Development Life Cycle: SDLC)` sits directly beneath `อาชีวศึกษาสุพรรณบุรี. 2569)` with `space_before = 0 pt`, creating visual crowding.
- **DEFECT [P2-1] (L06–L07)**: `2.1 แนวคิดและทฤษฎีที่เกี่ยวข้อง` is immediately followed by `2.1.1` with zero lead-in sentence (stacked headings).

### Page 17 (Doc Page 7 — `2.1.3`, `2.1.4`, `2.2` Intro)
- **PASS**: Page number `7` at top-right `1.0"`, `2.1.3` starts cleanly at `y = 1.52"`, clean paragraph flow, `2.2` properly separated with `space_before = 16 pt`.
- **DEFECT [P0-3] (L02–L03)**: `ตามพระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562 (พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562. 2562 : 52-95)` repeats the full Act title inside parentheses AND creates the awkward double-year `พ.ศ. 2562. 2562`.
- **DEFECT [P0-3] (L05–L06, L17–L18, L24–L29)**: 8 foreign organizational citations lack Thai name/transliteration before the foreign parenthetical (OVEC p. 79 Rule 6 & p. 81 Rule 3.3): `National Institute of Standards and Technology`, `International Organization for Standardization`, `Python Software Foundation`, `CustomTkinter`, `SQLite Consortium`, `FPDF2 Development Team`, `OpenPyXL Development Team`, `Pytest Development Team`. Seven of these eight also lack page/section identifiers (acceptable for online manuals/versioned docs if explicitly noted, though ISO/IEC 25010:2023 should cite clause/page range).
- **DEFECT [P1-4] (L11)**: `2.1.4` sits flush below `2.1.3` (`space_before = 0 pt`).
- **DEFECT [P2-2] (L11–L12)**: `2.1.4` wraps onto 2 lines (`และมาตรฐานการประเมินคุณภาพซอฟต์แวร์`) aligned under `2` (`xL = 2.011"`) instead of hanging under `แนวคิด`.

### Page 18 (Doc Page 8 — `ตารางที่ 1` Chunk 1, Rows 1–7)
- **PASS**: Caption starts flush at `y = 1.514"`, hanging indent aligns line 2 (`Desktop System`) within `0.4 pt` of `เทคโนโลยี`, table width `5.77"` stays inside margins, all versions match `requirements.txt` 100%, `w:tblHeader` + `cantSplit` + header `keepNext` set properly.
- **DEFECT [P1-2] (Top Border Dropout + OVEC Rule 6)**: At `1.5×` render (`report_p18.png`), the table's top black rule above `#EEF2F7` shading is **100% invisible** (`top_dark = 0.0`, while `1.0` at `3.0×`), making vertical borders appear to float out of a borderless grey header. Additionally, `table_border_style: "full_grid"` deviates from OVEC p. 81 Rule 6 (`academic_double`: double top rule + single bottom rule on split page 1).
- **DEFECT [P1-5] (Column Width & Pagination Balance)**: `เวอร์ชัน` column (`0.72"`) splits `3.x (Built-` / `in)` awkwardly; hardcoded `split_at_rows: [7, 5]` leaves **36.4% (`4.26"`) empty space** at the bottom of P18 when 1–2 more rows easily fit.

### Page 19 (Doc Page 9 — `ตารางที่ 1 (ต่อ)` Chunk 2, `ที่มา:`, `2.3`, Study 1)
- **PASS**: Continuation header `ตารางที่ 1 (ต่อ)` starts at `y = 1.517"`, excluded from LOT (`Normal` bold, not `SPVCTableCaption`), repeated shaded header row, `ที่มา:` printed once below final chunk (`14 pt`), `2.3` cleanly spaced (`space_before = 16 pt`).
- **DEFECT [P1-2] (Top Border Dropout + OVEC Rule 6)**: Identical `1.5×` top-border invisibility (`top_dark = 0.0`) above the shaded header row; lacks OVEC double bottom rule on final chunk.
- **DEFECT [P1-3] (L07–L08, Row 10 Col 4)**: **Thai mid-word break** — `ส่ง JSON แจ้งเตือนธุรกรรมแบบอะซิงโค` / `รนัสไปยัง LINE / Discord / n8n` chops **`อะซิงโครนัส`** across lines (violates OVEC p. 79 Rule 4).
- **DEFECT [P1-5] (Col 3)**: `Standard` / `Lib` and `6.10.0 /` / `6.x` wrap onto 2 lines due to `0.72"` column width.
- **DEFECT [P2-3] (L14–L15, `P[251]`)**: `ที่มา:` has `space_before = 0 pt` (practically touching Table 1's bottom rule) and line 2 (`System เวอร์ชัน 2.0.0 (2569)`) wraps flush-left under `ที่มา:` instead of hanging under `รวบรวม...`.
- **DEFECT [P0-1] (L22–L24)**: Study 1 (`สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา`) duplicates the full author+year inside parentheses after already naming them with `(2568)`, and omits article ID `: e2047`.

### Page 20 (Doc Page 10 — `2.3` Studies 2–4)
- **PASS**: Clean margins (`1.55"/1.12"/1.49"/0.95"`), consistent `0.50"` paragraph indents, no orphan headings, strong relevance tie-backs to the developed system.
- **DEFECT [P0-1] (L02–L04, L11–L13, L21–L23)**: **ALL THREE studies on P20 repeat the full author list + year in parentheses** immediately after the narrative author+year — direct violation of OVEC p. 81 Rule 3.2! Study 2 also omits article ID `: e2613`.
- **DEFECT [P1-3] (L12–L13)**: **Mid-name Thai line break** in `(วร` / `ยุทธ วงศ์ประเสริฐ...)` caused by `add_thai_zwsp()` injecting `\u200b` inside `วร\u200bยุทธ` (violates OVEC p. 79 Rule 4).
- **DEFECT [P1-6] (L11, L21)**: English comma `,` placed between Thai author names in running narrative (`วรยุทธ วงศ์ประเสริฐ, นัฎจรี เจริญสุข และชูศักดิ์ เอกเพชร`; `ณรงค์ ทารัตน์, วิสุมาลี พรมสวัสดิ์ และธานินทร์ กองลุน`). Also verify live publication timeline of Study 2 (`กันยายน–ธันวาคม 2569`).

### Page 21 (Doc Page 11 — `2.3` Study 5, `2.4`, `ตารางที่ 2` Chunk 1 Row 1)
- **PASS**: Study 5 (`สุวาร์โน, เซียฮาน และลิม (Suwarno, Siahaan, and Lim. 2026 : 1417-1424)`) follows OVEC p. 81 Rule 3.3 cleanly without duplicating the parenthetical citation; mid-page Table 2 top border renders visibly at both 1.5× and 3.0×.
- **DEFECT [P0-2] (§2.4)**: **No visual Conceptual Framework Diagram (`แผนภาพกรอบแนวคิดในการวิจัย`)** — §2.4 relies solely on a plain text table (`ตารางที่ 2`).
- **DEFECT [P0-4] (L25, Table 2 Row 1 Col 1)**: **Internal dev artifact leak** — `(เอกสารตัวอย่างอ้างอิงภายใน EXofBill)` exposes a raw local directory name in a formal academic report.
- **DEFECT [P1-1] (Table 2 Split)**: Hardcoded `split_at_rows: [1]` forces a tiny 4-row table to split 1 row on P21 and 3 rows on P22 instead of staying intact on one page (OVEC p. 81 Rule 1 & Rule 5).
- **DEFECT [P2-4] (End of §2.3)**: Abrupt transition from Study 5 into `2.4` with no synthesis paragraph summarizing common findings & research gap across the 5 studies.

### Page 22 (Doc Page 12 — `ตารางที่ 2 (ต่อ)` Chunk 2 Rows 2–4)
- **PASS**: Continuation header `ตารางที่ 2 (ต่อ)` at `y = 1.517"`, repeated header row, clean section break (`P[265]`) before Chapter 3.
- **DEFECT [P0-5] (Below Table 2)**: **Missing `ที่มา:` source line** — violates OVEC p. 81 Rule 1 (*"ตารางประกอบด้วย ลำดับที่ของตาราง ชื่อของตาราง ส่วนข้อความและที่มาของตาราง"*).
- **DEFECT [P1-1] (Sparse Half-Empty Page)**: Because Table 2 was split 1+3, **52.9% of P22 (`bottom = 6.19"`) is empty whitespace**.
- **DEFECT [P1-2] (Top Border Dropout + OVEC Rule 6)**: Top border invisible at `1.5×` (`top_dark = 0.0`); lacks OVEC double bottom rule on final chunk.
- **DEFECT [P2-5] (End of §2.4)**: Chapter 2 ends abruptly after Table 2 with zero closing narrative interpreting the IPO framework or bridging to Chapter 3.

---

## 4. Complete In-Text Citation vs. Bibliography 1:1 Audit Matrix (Chapter 2)

Every parenthetical/narrative citation in Chapter 2 (23 year-tokens across 18 unique references) cross-checked against `bibliography` (`college_finance_project.yaml:746–809`):

| # | Page / Sec | Current In-Text Text | Matched Bibliography Key | OVEC p. 81 Verdict | Required Fix |
| --- | --- | --- | --- | --- | --- |
| 1–2 | P16 / `2.1.1` | `สำนักงานคณะกรรมการการอาชีวศึกษา (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 ก; 2563 ข)` | `คณะกรรมการการอาชีวศึกษา, สำนักงาน.` (`2563 ก`, `2563 ข`) | **FAIL (P0-3)** Duplicate corporate author (Rule 3.2) | `สำนักงานคณะกรรมการการอาชีวศึกษา (2563 ก; 2563 ข)` |
| 3 | P16 / `2.1.1` | `(วิทยาลัยอาชีวศึกษาสุพรรณบุรี. 2569)` | `วิทยาลัยอาชีวศึกษาสุพรรณบุรี.` (`2569`) | **PASS** (whole-doc institutional rule; add `: 1-5` if specific pages cited) | Keep or append page range if citing specific clause |
| 4–5 | P16 / `2.1.2` | `ซอมเมอร์วิลล์ (Sommerville. 2016 : 29-34)` & `(Sommerville. 2016 : 156-158)` | `Sommerville, Ian.` (`2016`) | **PASS (Exemplar)** Exact OVEC Rule 3.3 | None |
| 6 | P17 / `2.1.3` | `พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562 (พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562. 2562 : 52-95)` | `พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562.` (`2562`) | **FAIL (P0-3)** Duplicate Act title + `2562. 2562` | `พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562 (2562 : 52-95)` |
| 7 | P17 / `2.1.3` | `มาตรฐาน NIST SP 800-132 (National Institute of Standards and Technology. 2010 : 6-8)` | `National Institute of Standards and Technology.` (`2010`) | **FAIL (P0-3)** Missing Thai org framing before foreign parens (Rule 3.3) | `มาตรฐาน NIST SP 800-132 ของสถาบันมาตรฐานและเทคโนโลยีแห่งชาติสหรัฐอเมริกา (National Institute of Standards and Technology. 2010 : 6-8)` |
| 8 | P17 / `2.1.4` | `ISO/IEC 25010:2023 (International Organization for Standardization. 2023)` | `International Organization for Standardization.` (`2023`) | **FAIL (P0-3)** Missing Thai org framing + page/clause | `มาตรฐาน ISO/IEC 25010:2023 ขององค์การระหว่างประเทศว่าด้วยการมาตรฐาน (International Organization for Standardization. 2023 : 10-18)` |
| 9–14 | P17 / `2.2` | `(Python Software Foundation. 2026)`, `(CustomTkinter. 2026)`, `(SQLite Consortium. 2026)`, `(FPDF2 Development Team. 2026)`, `(OpenPyXL Development Team. 2026)`, `(Pytest Development Team. 2026)` | All 6 present in `bibliography.english` | **FAIL (P0-3)** 6 raw-English corporate citations without Thai framing (Rule 3.3); also verify publication years in bib `rest` (only Accessed year shown) | Introduce Thai label before each (e.g. `มูลนิธิซอฟต์แวร์ไพธอน (Python Software Foundation. 2026)`) or cite official documentation consistently |
| 15 | P19 / `2.3` | `สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา (2568) ... (สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา. 2568)` | `สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา.` (`2568`) | **FAIL (P0-1)** Duplicate author+year (Rule 3.2) + missing `: e2047` | `สุคนธ์ บุญจันทร์ และฉัตรปรินท์ ปานสุขรดา (2568 : e2047) ได้ศึกษาวิจัยเรื่อง “...” โดยมีวัตถุประสงค์...` |
| 16 | P20 / `2.3` | `พัชราพร ด่านธนธรณ์ และนันทวรรณ ชาญวิชา (2569) ... (พัชราพร ด่านธนธรณ์ และนันทวรรณ ชาญวิชา. 2569)` | `พัชราพร ด่านธนธรณ์ และนันทวรรณ ชาญวิชา.` (`2569`) | **FAIL (P0-1)** Duplicate author+year (Rule 3.2) + missing `: e2613` | `พัชราพร ด่านธนธรณ์ และนันทวรรณ ชาญวิชา (2569 : e2613) ได้ศึกษาวิจัยเรื่อง “...” โดยมีวัตถุประสงค์...` |
| 17 | P20 / `2.3` | `วรยุทธ วงศ์ประเสริฐ, นัฎจรี เจริญสุข และชูศักดิ์ เอกเพชร (2566) ... (วร / ยุทธ ... 2566 : 767-778)` | `วรยุทธ วงศ์ประเสริฐ, นัฎจรี เจริญสุข และชูศักดิ์ เอกเพชร.` (`2566`) | **FAIL (P0-1 + P1-3 + P1-6)** Duplicate author+year + mid-name break + Thai comma | `วรยุทธ วงศ์ประเสริฐ นัฎจรี เจริญสุข และชูศักดิ์ เอกเพชร (2566 : 767-778) ได้ศึกษาวิจัยเรื่อง “...” โดยมีวัตถุประสงค์...` |
| 18 | P20 / `2.3` | `ณรงค์ ทารัตน์, วิสุมาลี พรมสวัสดิ์ และธานินทร์ กองลุน (2562) ... (ณรงค์ ทารัตน์ ... 2562 : 14-28)` | `ณรงค์ ทารัตน์, วิสุมาลี พรมสวัสดิ์ และธานินทร์ กองลุน.` (`2562`) | **FAIL (P0-1 + P1-6)** Duplicate author+year + Thai comma | `ณรงค์ ทารัตน์ วิสุมาลี พรมสวัสดิ์ และธานินทร์ กองลุน (2562 : 14-28) ได้ศึกษาวิจัยเรื่อง “...” โดยมีวัตถุประสงค์...` |
| 19 | P21 / `2.3` | `สุวาร์โน, เซียฮาน และลิม (Suwarno, Siahaan, and Lim. 2026 : 1417-1424)` | `Suwarno, Siahaan, Mangapul, and Lim, Vincent.` (`2026`) | **PASS (minor P1-6)** Clean Rule 3.3 (no duplication); prefer removing comma in Thai transliteration `สุวาร์โน เซียฮาน และลิม` | `สุวาร์โน เซียฮาน และลิม (Suwarno, Siahaan, and Lim. 2026 : 1417-1424)` |

*(Note: The 19th bibliography entry, `บุญชม ศรีสะอาด (2560)`, is cited in Chapter 3 — 1:1 global parity holds, with zero uncited bibliography entries and zero APA `,` year separators in Chapter 2.)*

---

## 5. Prioritized Defect Register & Concrete Fix Specifications

### Priority Summary
- **P0 (5 Critical)**: `P0-1` Duplicate citations in §2.3 (Studies 1–4); `P0-2` Missing visual Conceptual Framework Diagram in §2.4; `P0-3` Duplicate agency/statute citations + 8 raw-English org citations without Thai framing; `P0-4` Raw folder leak `EXofBill` in Table 2; `P0-5` Missing `ที่มา:` source line on Table 2.
- **P1 (6 Visual/Format)**: `P1-1` Forced 1+3 split of 4-row Table 2 (52.9% blank P22); `P1-2` Top-border dropout at 1.5× (`sz="6"`) + `full_grid` vs OVEC `academic_double`; `P1-3` Mid-word Thai breaks (`อะซิงโค/รนัส`, `วร/ยุทธ`); `P1-4` Zero `space_before` on `Heading 3` (`2.1.1`–`2.1.4`); `P1-5` Narrow `0.72"` Version col + 36.4% blank P18; `P1-6` English commas between Thai names in prose.
- **P2 (7 Polish)**: `P2-1` Stacked `2.1`→`2.1.1` headings; `P2-2` Multi-line `2.1.4` no hanging indent; `P2-3` `ที่มา:` zero top gap & unhung line 2; `P2-4` Missing §2.3 synthesis paragraph; `P2-5` Missing §2.4 closing narrative; `P2-6` Explicit SPVC-vs-OVEC switch documentation; `P2-7` Verify 2569/2026 future issue date on Study 2.

---

### Concrete Patch A — `SPVC_Document/output/college_finance_project.yaml`

1. **Line 21–22 (Advisor OVEC Option Check)**: If strict OVEC p. 81 compliance is desired, set:
   ```yaml
   table_prefix: "ตาราง"                 # SPVC default: "ตารางที่"
   table_border_style: "academic_double" # SPVC default: "full_grid" (fix sz="8" below)
   ```
2. **Lines 219–242 (§2.1)**:
   - Insert lead-in paragraph under `2.1` before `2.1.1` (`P2-1`).
   - Line 226: replace `ของสำนักงานคณะกรรมการการอาชีวศึกษา (สำนักงานคณะกรรมการการอาชีวศึกษา. 2563 ก; 2563 ข)` → `ของสำนักงานคณะกรรมการการอาชีวศึกษา (2563 ก; 2563 ข)` (`P0-3`).
   - Line 236: replace `ตามพระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562 (พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562. 2562 : 52-95)` → `ตามพระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562 (2562 : 52-95)` (`P0-3`).
   - Line 236: replace `มาตรฐาน NIST SP 800-132 (National Institute of Standards and Technology. 2010 : 6-8)` → `มาตรฐาน NIST SP 800-132 ของสถาบันมาตรฐานและเทคโนโลยีแห่งชาติสหรัฐอเมริกา (National Institute of Standards and Technology. 2010 : 6-8)` (`P0-3`).
   - Line 239: tighten `2.1.4` title to 1 line: `2.1.4 แนวคิดการออกแบบส่วนติดต่อผู้ใช้ (UI/UX) และมาตรฐานคุณภาพซอฟต์แวร์` (`P2-2`).
   - Line 241: add Thai org name before ISO citation (`P0-3`).
3. **Lines 246–272 (§2.2 & Table 1)**:
   - Line 247: wrap foreign developer teams with Thai labels per OVEC p. 81 Rule 3.3 (`P0-3`).
   - Line 251: change `split_at_rows: [7, 5]` → `split_at_rows: [8, 4]` to balance P18/P19 (`P1-5`).
   - Line 257: change `col_widths_in: [1.15, 1.45, 0.72, 2.45]` → `col_widths_in: [1.10, 1.42, 0.90, 2.35]` (sum = `5.77"`) so `3.x (Built-in)`, `Standard Lib`, `6.10.0 / 6.x` stay cleanly unwrapped (`P1-5`).
4. **Lines 279–289 (§2.3)**:
   - Remove the 4 redundant parenthetical citations in Studies 1–4, move `: e2047`, `: e2613`, `: 767-778`, `: 14-28` into the narrative parentheses, and remove English commas between Thai names (`P0-1`, `P1-3`, `P1-6`).
   - Append a 1-paragraph synthesis block (`สรุปงานวิจัยที่เกี่ยวข้อง`) after Study 5 synthesizing how all 5 studies shape the database, e-Receipt, RBAC, and SHA-256 hash-chain design (`P2-4`).
5. **Lines 290–325 (§2.4 & Table 2)**:
   - Add a `type: "figure"` block (`id: "fig_conceptual_framework"`, `path: "figures/fig_ch2_conceptual_framework.png"`, `width_in: 5.65`, `caption: "กรอบแนวคิดในการวิจัย (Input–Process–Output) ของระบบ SPVC Smart Receipt Desktop System"`, `source: "สังเคราะห์โดยคณะผู้จัดทำ (2569)"`) (`P0-2`).
   - On Table 2: **delete `split_at_rows: [1]`**, add `page_break_before: true` (if kept alongside figure), remove `(เอกสารตัวอย่างอ้างอิงภายใน EXofBill)` → `(ต้นแบบใบเสร็จรับเงินงานการเงินและบัญชี)`, add `source: "สังเคราะห์จากสภาพปัญหาและกรอบแนวคิดในการวิจัยของระบบ SPVC Smart Receipt Desktop System (2569)"`, and append a closing explanation paragraph (`P0-4`, `P0-5`, `P1-1`, `P2-5`).

---

### Concrete Patch B — `SPVC_Document/spvc-project-doc/scripts/generate_spvc_docx.py` & `lint_spvc_input.py`

1. **Prevent Top-Border Dropout in `set_table_full_grid_borders()` (`generate_spvc_docx.py:951–974`, fixes `P1-2`)**:
   - Increase outer `<w:tblBorders>` `top`/`bottom` and header `<w:tcBorders>` `top`/`bottom` from `sz="6"` (`0.75 pt`) to **`sz="8"` (`1.0 pt`)** so top borders above `#EEF2F7` shading never drop out at 108–150 DPI PDF renders.
2. **Add Vertical Separation on `Heading 3` (`generate_spvc_docx.py:2739–2753`, fixes `P1-4` & `P2-2`)**:
   - Pass `space_before_pt=8.0` on L2 (`Heading 3`) subheadings when the immediately preceding element is NOT a `Heading 2` (Word auto-suppresses `space_before` at top of page!).
   - Optionally compute hanging indent for numbered `Heading 3` prefixes (e.g. `2.1.4 `) so multi-line L2 subheadings align cleanly under the title text rather than under the digit.
3. **Polish Table `ที่มา:` / `หมายเหตุ:` Spacing & Hanging Indent (`generate_spvc_docx.py:3572–3579`, fixes `P2-3`)**:
   - Add `space_before_pt=4.0` and hanging indent (`left_in=0.40`, `first_line_in=-0.40` for `ที่มา: `; `0.62` for `หมายเหตุ: `) so wrapped line 2 aligns cleanly under the source text and never touches the table's bottom border.
4. **Protect Loanwords & Proper Names in `add_thai_zwsp()` (`generate_spvc_docx.py`, fixes `P1-3`)**:
   - Add `อะซิงโครนัส`, `ซิงโครนัส`, `เดสก์ท็อป`, `ไลบรารี`, `คอมพิวเตอร์` to the protected dictionary/compound list, and avoid injecting `\u200b` inside short 2–3 syllable Thai proper names (e.g., `วรยุทธ`, `นัฎจรี`, `สุวาร์โน`).
5. **Upgrade `lint_spvc_input.py` Citation & Hygiene Checks (prevents regression of `P0-1`, `P0-3`, `P0-4`, `P0-5`)**:
   - Flag **duplicate narrative+parenthetical citations** (`Author (YYYY) ... (Author. YYYY...)`).
   - Flag **bare English parenthetical citations** lacking a preceding Thai transliteration/name (OVEC p. 81 Rule 3.3).
   - Warn when any table in Ch. 2–5 omits `source:` (OVEC p. 81 Rule 1) or uses `split_at_rows` on a table with `<= 5` rows.
   - Generate `fig_ch2_conceptual_framework.png` in `SPVC_Document/output/figures/generate_diagrams.py` (300 DPI, Portrait `5.65"`, TH Sarabun New, crisp black IPO arrows).
