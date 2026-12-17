#!/usr/bin/env python3
"""
apply_user_inputs.py — Sync Thai TXT forms & images in SPVC_Document/user_inputs/
into SPVC single-file YAML (`college_finance_project.yaml`) OR modular project
directory (`meta.yaml` + `chapters/*.md`) safely (Zero-Vision workflow — never
requires reading image/PDF files directly).

Usage:
    python SPVC_Document/user_inputs/apply_user_inputs.py --dry-run
    python SPVC_Document/user_inputs/apply_user_inputs.py
    python SPVC_Document/user_inputs/apply_user_inputs.py --yaml path/to/project_or_dir [--compact]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    import yaml
except ImportError:
    print("[ERROR] PyYAML is required. Install with: pip install pyyaml", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Helpers: Parsing KEY: VALUE TXT forms
# ---------------------------------------------------------------------------

def is_unfilled(val: Optional[str]) -> bool:
    """Return True if value is empty or still a template placeholder like [...]."""
    if val is None:
        return True
    s = val.strip()
    if not s:
        return True
    if s.startswith("[") and s.endswith("]"):
        return True
    if "พิมพ์คำตอบที่นี่" in s or "กรอกข้อมูลจริง" in s or "Fill in:" in s:
        return True
    return False


def is_none_answer(val: Optional[str]) -> bool:
    """Return True if the user explicitly wrote 'ไม่มี' / 'none' / '-'."""
    if not val:
        return False
    return val.strip().lower() in {"ไม่มี", "none", "n/a", "-", "ไม่ระบุ"}


def parse_kv_file(path: Path, *, allow_equals: bool = False) -> Dict[str, str]:
    """Parse a KEY: VALUE (or optional KEY = VALUE) text form, ignoring comments (#) and blank lines."""
    data: Dict[str, str] = {}
    if not path.exists():
        return data
    text = path.read_text(encoding="utf-8-sig")
    sep = "=" if allow_equals else ":"
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("="):
            continue
        if sep not in line:
            continue
        key, val = line.split(sep, 1)
        key = key.strip()
        val = val.strip()
        if re.fullmatch(r"[A-Z0-9_]+", key):
            data[key] = val
    return data


# ---------------------------------------------------------------------------
# Statistics: Boonchom Srisa-ard (2560) 5-level scale
# ---------------------------------------------------------------------------

def interpret_mean_th(mean: float) -> str:
    if mean >= 4.51:
        return "มากที่สุด"
    if mean >= 3.51:
        return "มาก"
    if mean >= 2.51:
        return "ปานกลาง"
    if mean >= 1.51:
        return "น้อย"
    return "น้อยที่สุด"


def interpret_mean_en(mean: float) -> str:
    if mean >= 4.51:
        return "Highest"
    if mean >= 3.51:
        return "High"
    if mean >= 2.51:
        return "Moderate"
    if mean >= 1.51:
        return "Low"
    return "Lowest"


def parse_counts(raw: str) -> Optional[List[int]]:
    """Parse 'n5, n4, n3, n2, n1' into 5 non-negative integers."""
    if is_unfilled(raw):
        return None
    parts = [p.strip() for p in re.split(r"[,\s/]+", raw.strip()) if p.strip()]
    if len(parts) != 5:
        return None
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return None
    if any(n < 0 for n in nums) or sum(nums) == 0:
        return None
    return nums


def compute_stats_from_counts(count_rows: List[List[int]]) -> Tuple[float, float, int]:
    """
    Compute sample Mean and sample S.D. (ddof=1) from one or more 5-level count rows.
    Each row is [n5, n4, n3, n2, n1].
    Returns (mean, sd, total_responses_per_item_avg).
    """
    scores: List[float] = []
    weights = [5, 4, 3, 2, 1]
    for row in count_rows:
        for w, cnt in zip(weights, row):
            scores.extend([float(w)] * cnt)
    n = len(scores)
    if n == 0:
        return 0.0, 0.0, 0
    mean = sum(scores) / n
    if n > 1:
        var = sum((x - mean) ** 2 for x in scores) / (n - 1)
        sd = math.sqrt(var)
    else:
        sd = 0.0
    avg_n = round(n / len(count_rows))
    return mean, sd, avg_n


def compute_survey_summary(kv02: Dict[str, str]) -> Optional[Dict[str, Any]]:
    """
    Build survey summary from either Method A (raw Q01..Q16 counts)
    or Method B (direct DIM1..DIM4 & OVERALL Mean/S.D.).
    """
    # Check Method A (raw 5-level counts across 4 dimensions x 4 items)
    dim_defs = [
        ("1", [f"Q{i:02d}_COUNTS" for i in range(1, 5)]),
        ("2", [f"Q{i:02d}_COUNTS" for i in range(5, 9)]),
        ("3", [f"Q{i:02d}_COUNTS" for i in range(9, 13)]),
        ("4", [f"Q{i:02d}_COUNTS" for i in range(13, 17)]),
    ]
    all_raw_rows: List[List[int]] = []
    dim_stats: Dict[str, Dict[str, Any]] = {}
    any_method_a = False

    for d_key, q_keys in dim_defs:
        rows: List[List[int]] = []
        for qk in q_keys:
            parsed = parse_counts(kv02.get(qk, ""))
            if parsed is not None:
                rows.append(parsed)
                all_raw_rows.append(parsed)
                any_method_a = True
        if rows:
            m, sd, n_est = compute_stats_from_counts(rows)
            dim_stats[d_key] = {
                "mean": m,
                "sd": sd,
                "level_th": interpret_mean_th(m),
                "level_en": interpret_mean_en(m),
                "n_est": n_est,
            }

    if any_method_a and len(dim_stats) == 4:
        om, osd, n_est = compute_stats_from_counts(all_raw_rows)
        sample_n = kv02.get("SURVEY_SAMPLE_N", "")
        n_val = sample_n.strip() if not is_unfilled(sample_n) else str(n_est)
        return {
            "method": "A (computed from 16-item raw counts)",
            "sample_n": n_val,
            "dims": dim_stats,
            "overall": {
                "mean": om,
                "sd": osd,
                "level_th": interpret_mean_th(om),
                "level_en": interpret_mean_en(om),
            },
        }

    # Check Method B (direct Mean / S.D.)
    def _parse_float(key: str) -> Optional[float]:
        raw = kv02.get(key, "")
        if is_unfilled(raw):
            return None
        try:
            return float(raw.strip())
        except ValueError:
            return None

    direct_dims: Dict[str, Dict[str, Any]] = {}
    for d in ("1", "2", "3", "4"):
        dm = _parse_float(f"DIM{d}_MEAN")
        dsd = _parse_float(f"DIM{d}_SD")
        if dm is not None and dsd is not None:
            direct_dims[d] = {
                "mean": dm,
                "sd": dsd,
                "level_th": interpret_mean_th(dm),
                "level_en": interpret_mean_en(dm),
            }

    om = _parse_float("OVERALL_MEAN")
    osd = _parse_float("OVERALL_SD")
    if direct_dims or (om is not None and osd is not None):
        if om is None and len(direct_dims) == 4:
            om = sum(v["mean"] for v in direct_dims.values()) / 4.0
        if osd is None and len(direct_dims) == 4:
            osd = sum(v["sd"] for v in direct_dims.values()) / 4.0
        sample_n = kv02.get("SURVEY_SAMPLE_N", "")
        return {
            "method": "B (direct Mean/S.D.)",
            "sample_n": sample_n.strip() if not is_unfilled(sample_n) else None,
            "dims": direct_dims,
            "overall": {
                "mean": om,
                "sd": osd,
                "level_th": interpret_mean_th(om) if om is not None else None,
                "level_en": interpret_mean_en(om) if om is not None else None,
            } if om is not None else None,
        }

    return None


# ---------------------------------------------------------------------------
# Image detection
# ---------------------------------------------------------------------------

def detect_images(inputs_dir: Path, yaml_dir: Path, *, flexible: bool = False) -> Dict[str, Optional[str]]:
    found: Dict[str, Optional[str]] = {
        "logo": None,
        "author1_photo": None,
        "author2_photo": None,
        "extra_evidence_count": 0,
    }
    img_exts = {".png", ".jpg", ".jpeg", ".webp"}
    logo_dir = inputs_dir / "images" / "01_college_logo"
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        cand = logo_dir / f"spvc_logo{ext}"
        if cand.exists():
            try:
                found["logo"] = os.path.relpath(cand, yaml_dir).replace("\\", "/")
            except ValueError:
                found["logo"] = str(cand).replace("\\", "/")
            break
    if flexible and not found["logo"] and logo_dir.is_dir():
        cands = sorted(p for p in logo_dir.iterdir() if p.is_file() and p.suffix.lower() in img_exts)
        if cands:
            try:
                found["logo"] = os.path.relpath(cands[0], yaml_dir).replace("\\", "/")
            except ValueError:
                found["logo"] = str(cands[0]).replace("\\", "/")

    photo_dir = inputs_dir / "images" / "02_author_photos"
    for idx in (1, 2):
        for ext in (".png", ".jpg", ".jpeg"):
            cand = photo_dir / f"author{idx}{ext}"
            if cand.exists():
                try:
                    found[f"author{idx}_photo"] = os.path.relpath(cand, yaml_dir).replace("\\", "/")
                except ValueError:
                    found[f"author{idx}_photo"] = str(cand).replace("\\", "/")
                break
    if flexible and photo_dir.is_dir() and (not found["author1_photo"] or not found["author2_photo"]):
        p_cands = sorted(p for p in photo_dir.iterdir() if p.is_file() and p.suffix.lower() in img_exts)
        for p in p_cands:
            rel_p = os.path.relpath(p, yaml_dir).replace("\\", "/")
            if not found["author1_photo"] and ("ภัคพล" in p.stem or "author1" in p.stem.lower()):
                found["author1_photo"] = rel_p
            elif not found["author2_photo"] and ("พงศ์พัฒน์" in p.stem or "พงพพัฒน์" in p.stem or "author2" in p.stem.lower()):
                found["author2_photo"] = rel_p
        for p in p_cands:
            rel_p = os.path.relpath(p, yaml_dir).replace("\\", "/")
            if rel_p in (found["author1_photo"], found["author2_photo"]):
                continue
            if not found["author1_photo"]:
                found["author1_photo"] = rel_p
            elif not found["author2_photo"]:
                found["author2_photo"] = rel_p

    ev_dir = inputs_dir / "images" / "03_extra_evidence"
    if ev_dir.exists():
        ev_files = [
            p for p in ev_dir.iterdir()
            if p.is_file() and p.suffix.lower() in img_exts
        ]
        found["extra_evidence_count"] = len(ev_files)
    return found


# ---------------------------------------------------------------------------
# YAML Patchers
# ---------------------------------------------------------------------------

def _replace_placeholder_in_text(text: str, pattern: str, replacement: str) -> str:
    return re.sub(pattern, lambda _: replacement, text)


def _find_section(doc: Dict[str, Any], chapter_num: int, section_id: str) -> Optional[Dict[str, Any]]:
    for ch in doc.get("chapters", []):
        if ch.get("number") == chapter_num:
            for sec in ch.get("sections", []):
                if str(sec.get("id")) == section_id:
                    return sec
    return None


def apply_patches(
    doc: Dict[str, Any],
    kv01: Dict[str, str],
    kv02: Dict[str, str],
    kv03: Dict[str, str],
    images: Dict[str, Any],
) -> Tuple[List[str], List[str]]:
    """
    Patch `doc` in-place from parsed forms.
    Returns (applied_changes, advisories_and_confirmations).
    """
    changes: List[str] = []
    notes: List[str] = []

    meta = doc.setdefault("metadata", {})
    settings = doc.setdefault("settings", {})

    # 1. Logo image
    if images.get("logo"):
        meta["logo_path"] = images["logo"]
        changes.append(f"metadata.logo_path -> {images['logo']}")

    # 2. General project metadata
    simple_meta_map = {
        "LEVEL_TH": "level_th",
        "DEPARTMENT_TH": "department_th",
        "COURSE_CODE_TH": "course_code_th",
        "SEMESTER_TH": "semester_th",
        "ACADEMIC_YEAR_TH": "academic_year_th",
        "ACADEMIC_YEAR_EN": "academic_year_en",
    }
    for k_in, k_yaml in simple_meta_map.items():
        val = kv01.get(k_in, "")
        if not is_unfilled(val):
            if k_in == "DEPARTMENT_TH" and not is_unfilled(kv01.get("MAJOR_WORK_TH", "")) and not is_none_answer(kv01.get("MAJOR_WORK_TH", "")):
                val = f"{val} {kv01['MAJOR_WORK_TH'].strip()}"
            if meta.get(k_yaml) != val:
                meta[k_yaml] = val
                changes.append(f"metadata.{k_yaml} -> {val}")

    # 3. Authors (1 or 2)
    authors = meta.get("authors", [])
    if not isinstance(authors, list):
        authors = []
        meta["authors"] = authors

    num_authors_raw = kv01.get("NUM_AUTHORS", "")
    num_authors: Optional[int] = None
    if not is_unfilled(num_authors_raw):
        m = re.search(r"[12]", num_authors_raw)
        if m:
            num_authors = int(m.group(0))

    if num_authors == 1 and len(authors) > 1:
        del authors[1:]
        if isinstance(doc.get("acknowledgement"), dict) and doc["acknowledgement"].get("sign_off") == "คณะผู้จัดทำ":
            doc["acknowledgement"]["sign_off"] = "ผู้จัดทำ"
        changes.append("metadata.authors -> trimmed to 1 solo author (and acknowledgement sign_off -> ผู้จัดทำ)")

    for idx in (1, 2):
        if num_authors == 1 and idx == 2:
            continue
        if len(authors) < idx:
            continue
        a = authors[idx - 1]
        bio = a.setdefault("bio", {})
        prefix = f"AUTHOR{idx}_"
        for src, dst in [("NAME_TH", "name_th"), ("NAME_EN", "name_en"), ("STUDENT_ID", "student_id")]:
            v = kv01.get(prefix + src, "")
            if not is_unfilled(v):
                a[dst] = v
                changes.append(f"metadata.authors[{idx-1}].{dst} -> {v}")
        for src, dst in [("BIRTH_DATE", "birth_date"), ("ADDRESS", "address"), ("CONTACT", "contact")]:
            v = kv01.get(prefix + src, "")
            if not is_unfilled(v):
                bio[dst] = v
                changes.append(f"metadata.authors[{idx-1}].bio.{dst} -> {v}")
        prev_edu = kv01.get(prefix + "PREV_EDUCATION", "")
        if not is_unfilled(prev_edu):
            edu_list = bio.setdefault("education", [])
            if edu_list:
                edu_list[0] = prev_edu
            else:
                edu_list.append(prev_edu)
            changes.append(f"metadata.authors[{idx-1}].bio.education[0] -> {prev_edu}")
        cls_lvl = kv01.get(prefix + "CLASS_LEVEL", "")
        if not is_unfilled(cls_lvl):
            edu_list = bio.setdefault("education", [])
            entry = f"กำลังศึกษาระดับ {cls_lvl} วิทยาลัยอาชีวศึกษาสุพรรณบุรี"
            if len(edu_list) >= 2:
                edu_list[1] = entry
            else:
                edu_list.append(entry)
            changes.append(f"metadata.authors[{idx-1}].bio.education[1] -> {entry}")
        photo_rel = images.get(f"author{idx}_photo")
        if photo_rel and bio.get("photo_path") != photo_rel:
            bio["photo_path"] = photo_rel
            changes.append(f"metadata.authors[{idx-1}].bio.photo_path -> {photo_rel}")

    # 4. Advisors & Approval committee
    advisors = meta.get("advisors", [])
    adv1 = kv01.get("ADVISOR1_NAME", "")
    adv2 = kv01.get("ADVISOR2_NAME", "")
    if not is_unfilled(adv1) and advisors:
        advisors[0]["name"] = adv1
        changes.append(f"metadata.advisors[0].name -> {adv1}")
        # Also update approval committee secretary & acknowledgement if still placeholder
        ack_paras = doc.get("acknowledgement", {}).get("paragraphs", [])
        if ack_paras:
            new_p0 = _replace_placeholder_in_text(
                ack_paras[0],
                r"\[กรอกข้อมูลจริง:[^\]]*ครูที่ปรึกษา[^\]]*\]",
                adv1,
            )
            if new_p0 != ack_paras[0]:
                ack_paras[0] = new_p0
                changes.append(f"acknowledgement.paragraphs[0] advisor -> {adv1}")

    if not is_unfilled(adv2):
        if is_none_answer(adv2):
            if len(advisors) > 1:
                del advisors[1:]
                changes.append("metadata.advisors -> removed optional co-advisor")
        elif len(advisors) > 1:
            advisors[1]["name"] = adv2
            advisors[1]["role"] = str(advisors[1].get("role", "ครูที่ปรึกษาร่วม")).replace(" (ถ้ามี)", "").strip()
            changes.append(f"metadata.advisors[1].name -> {adv2}")

    approval = meta.get("approval", {})
    committee = approval.get("committee", [])
    if len(committee) >= 1 and not is_unfilled(kv01.get("COMMITTEE_CHAIR_NAME", "")):
        committee[0]["name"] = kv01["COMMITTEE_CHAIR_NAME"]
        changes.append(f"metadata.approval.committee[0].name -> {kv01['COMMITTEE_CHAIR_NAME']}")
    if len(committee) >= 2 and not is_unfilled(kv01.get("COMMITTEE_MEMBER1_NAME", "")):
        committee[1]["name"] = kv01["COMMITTEE_MEMBER1_NAME"]
        changes.append(f"metadata.approval.committee[1].name -> {kv01['COMMITTEE_MEMBER1_NAME']}")
    if len(committee) >= 3 and not is_unfilled(adv1):
        committee[2]["name"] = adv1
        changes.append(f"metadata.approval.committee[2].name -> {adv1}")

    if not is_unfilled(kv01.get("DEPARTMENT_HEAD_NAME", "")) and isinstance(approval.get("department_head"), dict):
        approval["department_head"]["name"] = kv01["DEPARTMENT_HEAD_NAME"]
        changes.append(f"metadata.approval.department_head.name -> {kv01['DEPARTMENT_HEAD_NAME']}")
    if not is_unfilled(kv01.get("DIRECTOR_NAME", "")) and isinstance(approval.get("director"), dict):
        approval["director"]["name"] = kv01["DIRECTOR_NAME"]
        changes.append(f"metadata.approval.director.name -> {kv01['DIRECTOR_NAME']}")
    if not is_unfilled(kv01.get("APPROVAL_DATE_TH", "")):
        approval["approval_date_th"] = kv01["APPROVAL_DATE_TH"]
        changes.append(f"metadata.approval.approval_date_th -> {kv01['APPROVAL_DATE_TH']}")

    # 5. Extra acknowledgement
    extra_ack = kv01.get("EXTRA_ACKNOWLEDGEMENT", "")
    if not is_unfilled(extra_ack) and not is_none_answer(extra_ack):
        ack_paras = doc.setdefault("acknowledgement", {}).setdefault("paragraphs", [])
        if extra_ack not in ack_paras:
            insert_pos = max(len(ack_paras) - 1, 0)
            ack_paras.insert(insert_pos, extra_ack)
            changes.append("acknowledgement.paragraphs -> inserted custom thank-you paragraph")

    # 6. Ch 1.1 problem stats & Ch 1.4.3 / Ch 3.1 / Ch 3.3 / Ch 3.4.6 / Ch 3.5
    prob_stats = kv01.get("PROBLEM_STATS_TEXT", "")
    if not is_unfilled(prob_stats):
        sec11 = _find_section(doc, 1, "1.1")
        if sec11:
            for b in sec11.get("blocks", []):
                if b.get("type") == "paragraph" and "[กรอกข้อมูลจริง:" in b.get("text", ""):
                    b["text"] = _replace_placeholder_in_text(b["text"], r"\[กรอกข้อมูลจริง:[^\]]+\]", prob_stats)
                    changes.append("Ch 1.1 problem statistics updated")
                    break

    sample_n = kv01.get("SAMPLE_SIZE_N", "")
    if is_unfilled(sample_n):
        sample_n = kv02.get("SURVEY_SAMPLE_N", "")
    study_period = kv01.get("STUDY_PERIOD_TH", "")
    pop_desc = kv01.get("POPULATION_DESC", "")
    sample_breakdown = kv01.get("SAMPLE_BREAKDOWN", "")

    sec14 = _find_section(doc, 1, "1.4")
    if sec14 and (not is_unfilled(sample_n) or not is_unfilled(study_period)):
        for b in sec14.get("blocks", []):
            if b.get("type") == "paragraph" and "ประชากรและกลุ่มตัวอย่าง" in b.get("text", ""):
                txt = b["text"]
                if not is_unfilled(sample_n):
                    txt = _replace_placeholder_in_text(txt, r"\[กรอกข้อมูลจริง:[^\]]*กลุ่มตัวอย่าง[^\]]*\]", f"{sample_n} คน")
                if not is_unfilled(study_period):
                    txt = _replace_placeholder_in_text(txt, r"\[กรอกข้อมูลจริง:[^\]]*สัปดาห์[^\]]*\]", study_period)
                if txt != b["text"]:
                    b["text"] = txt
                    changes.append("Ch 1.4.3 sample size / study period updated")

    sec31 = _find_section(doc, 3, "3.1")
    if sec31:
        for b in sec31.get("blocks", []):
            if b.get("type") != "paragraph":
                continue
            txt = b.get("text", "")
            orig = txt
            if "ประชากรที่ใช้ในการวิจัย" in txt and not is_unfilled(pop_desc):
                txt = _replace_placeholder_in_text(txt, r"\[กรอกข้อมูลจริง:[^\]]+\]", pop_desc)
            if "กลุ่มตัวอย่างที่ใช้ในการประเมิน" in txt:
                if not is_unfilled(sample_n):
                    txt = _replace_placeholder_in_text(txt, r"\[กรอกข้อมูลจริง:[^\]]*กลุ่มตัวอย่าง[^\]]*\]", f"{sample_n} คน")
                if not is_unfilled(sample_breakdown):
                    txt = _replace_placeholder_in_text(txt, r"\[กรอกข้อมูลจริง:[^\]]*หัวหน้างานการเงิน[^\]]*\]", sample_breakdown)
            if txt != orig:
                b["text"] = txt
                changes.append("Ch 3.1 population/sample updated")

    # Ch 3.3 IOC
    ioc_experts = [kv01.get(f"IOC_EXPERT_{i}", "") for i in (1, 2, 3)]
    filled_experts = [e for e in ioc_experts if not is_unfilled(e)]
    ioc_range = kv01.get("IOC_RANGE_TH", "")
    if is_unfilled(ioc_range) and not is_unfilled(kv02.get("IOC_MIN_SCORE", "")) and not is_unfilled(kv02.get("IOC_MAX_SCORE", "")):
        ioc_range = f"{kv02['IOC_MIN_SCORE']}–{kv02['IOC_MAX_SCORE']}"
    sec33 = _find_section(doc, 3, "3.3")
    if sec33 and (filled_experts or not is_unfilled(ioc_range)):
        for b in sec33.get("blocks", []):
            if b.get("type") == "list":
                items = b.get("items", [])
                for i, item in enumerate(items):
                    if "IOC" in item and "[กรอกข้อมูลจริง:" in item:
                        txt = item
                        if filled_experts:
                            exp_str = f"{len(filled_experts)} ท่าน ได้แก่ " + ", ".join(filled_experts)
                            txt = _replace_placeholder_in_text(txt, r"\[กรอกข้อมูลจริง:[^\]]*ท่าน[^\]]*\]", exp_str)
                        if not is_unfilled(ioc_range):
                            txt = _replace_placeholder_in_text(txt, r"\[กรอกข้อมูลจริง:[^\]]*IOC[^\]]*\]", f"โดยมีค่า IOC อยู่ในช่วง {ioc_range}")
                        if txt != item:
                            items[i] = txt
                            changes.append("Ch 3.3 IOC experts/range updated")

    # Ch 3.4.6 Schedule (Table 3) and Budget (Table 4)
    sec34 = _find_section(doc, 3, "3.4")
    if sec34:
        any_sched_or_budget_filled = (
            any(not is_unfilled(kv01.get(f"SCHEDULE_{i}", "")) for i in range(1, 8))
            or not is_unfilled(kv01.get("BUDGET_TOTAL_AMOUNT", ""))
            or any(
                not is_unfilled(kv01.get(k, ""))
                for k in ("BUDGET_PRINT_AMOUNT", "BUDGET_OFFICE_AMOUNT", "BUDGET_MISC_AMOUNT")
            )
        )
        for b in sec34.get("blocks", []):
            btype = b.get("type")
            if btype == "paragraph" and "ผู้จัดทำระบุวันที่และยอดค่าใช้จ่ายตามจริงก่อนส่งเล่ม" in b.get("text", ""):
                if any_sched_or_budget_filled:
                    b["text"] = re.sub(r"\s*\(ผู้จัดทำระบุวันที่และยอดค่าใช้จ่ายตามจริงก่อนส่งเล่ม\)", "", b["text"])
                    changes.append("Ch 3.4.6 removed schedule/budget placeholder instruction")
                continue
            if btype != "table":
                continue
            title = b.get("title", "")
            rows = b.get("rows", [])
            if "แผนการดำเนินงาน" in title:
                for idx in range(1, 8):
                    sv = kv01.get(f"SCHEDULE_{idx}", "")
                    # Guard: only overwrite col 2 on legacy 4-column schedule tables (preserve 20-col Gantt grids)
                    if not is_unfilled(sv) and idx - 1 < len(rows) and len(rows[idx - 1]) == 4:
                        rows[idx - 1][2] = sv
                        changes.append(f"Table 3 (Schedule) row {idx} -> {sv}")
                    if num_authors == 1 and idx - 1 < len(rows) and len(rows[idx - 1]) == 4 and rows[idx - 1][3] == "คณะผู้จัดทำ":
                        rows[idx - 1][3] = "ผู้จัดทำ"
            elif "งบประมาณ" in title:
                budget_map = [
                    (1, "BUDGET_PRINT_QTY", "BUDGET_PRINT_AMOUNT"),
                    (2, "BUDGET_OFFICE_QTY", "BUDGET_OFFICE_AMOUNT"),
                    (3, "BUDGET_MISC_QTY", "BUDGET_MISC_AMOUNT"),
                ]
                parsed_amounts: List[float] = []
                for r_idx, k_qty, k_amt in budget_map:
                    if r_idx < len(rows):
                        qv = kv01.get(k_qty, "")
                        av = kv01.get(k_amt, "")
                        if not is_unfilled(qv):
                            rows[r_idx][2] = qv
                            changes.append(f"Table 4 (Budget) row {r_idx+1} qty -> {qv}")
                        if not is_unfilled(av):
                            rows[r_idx][3] = av
                            changes.append(f"Table 4 (Budget) row {r_idx+1} amount -> {av}")
                            try:
                                parsed_amounts.append(float(av.replace(",", "").strip()))
                            except ValueError:
                                pass
                tot_v = kv01.get("BUDGET_TOTAL_AMOUNT", "")
                if not is_unfilled(tot_v) and len(rows) >= 5:
                    rows[-1][3] = tot_v
                    changes.append(f"Table 4 (Budget) total -> {tot_v}")
                elif len(parsed_amounts) == 3 and len(rows) >= 5:
                    auto_tot = f"{sum(parsed_amounts):,.2f}"
                    rows[-1][3] = auto_tot
                    changes.append(f"Table 4 (Budget) total (auto-summed) -> {auto_tot}")

    # Ch 3.5 sample N
    sec35 = _find_section(doc, 3, "3.5")
    if sec35 and not is_unfilled(sample_n):
        for b in sec35.get("blocks", []):
            if b.get("type") == "list":
                items = b.get("items", [])
                for i, item in enumerate(items):
                    if "[กรอกข้อมูลจริง: N]" in item:
                        items[i] = item.replace("[กรอกข้อมูลจริง: N]", str(sample_n))
                        changes.append(f"Ch 3.5 sample N -> {sample_n}")

    # 7. Survey Satisfaction Results (02_ผลแบบสอบถามและIOC.txt)
    survey = compute_survey_summary(kv02)
    if survey:
        sn = survey.get("sample_n") or (sample_n if not is_unfilled(sample_n) else "[กรอกข้อมูลจริง: N]")
        overall = survey.get("overall")
        dims = survey.get("dims", {})

        # Patch Ch 4.3 Table 8 & intro paragraph
        sec43 = _find_section(doc, 4, "4.3")
        if sec43:
            for b in sec43.get("blocks", []):
                if b.get("type") == "paragraph" and ("[กรอกข้อมูลจริง:" in b.get("text", "") or "SPVC_Document/user_inputs/" in b.get("text", "")):
                    txt43 = b["text"].replace("[กรอกข้อมูลจริง: N]", str(sn))
                    txt43 = re.sub(r"\s*\(ผู้จัดทำนำค่าเฉลี่ย[^)]*\)", "", txt43)
                    b["text"] = txt43
                elif b.get("type") == "table" and "ความพึงพอใจ" in b.get("title", ""):
                    b["title"] = re.sub(r"\[กรอกข้อมูลจริง[^\]]*\]", str(sn), b["title"])
                    rows = b.get("rows", [])
                    for idx_d, d_key in enumerate(("1", "2", "3", "4")):
                        if d_key in dims and idx_d < len(rows):
                            ds = dims[d_key]
                            rows[idx_d][1] = f"{ds['mean']:.2f}"
                            rows[idx_d][2] = f"{ds['sd']:.2f}"
                            rows[idx_d][3] = ds["level_th"]
                    if overall and len(rows) >= 5:
                        rows[4][1] = f"{overall['mean']:.2f}"
                        rows[4][2] = f"{overall['sd']:.2f}"
                        rows[4][3] = overall["level_th"]
                    b["note"] = "เกณฑ์การแปลผลตามแนวคิดของบุญชม ศรีสะอาด (2560 : 121)"
                    changes.append(f"Ch 4.3 Table 8 patched via {survey['method']} (N={sn})")
            extra_comments = kv02.get("SURVEY_EXTRA_COMMENTS", "")
            if not is_unfilled(extra_comments) and not is_none_answer(extra_comments):
                comment_p = f"**ข้อเสนอแนะเพิ่มเติมจากกลุ่มตัวอย่าง:** {extra_comments}"
                if not any(extra_comments in str(b.get("text", "")) for b in sec43.get("blocks", [])):
                    sec43.setdefault("blocks", []).append({"type": "paragraph", "text": comment_p})
                    changes.append("Ch 4.3 appended survey extra comments")

        # Patch Abstract TH/EN, Ch 4.4 Table 9 Obj 3, Ch 5.1 Obj 3
        if overall:
            m_str = f"{overall['mean']:.2f}"
            sd_str = f"{overall['sd']:.2f}"
            lvl_th = overall["level_th"]
            lvl_en = overall["level_en"]

            abs_th = doc.get("abstract_th", {}).get("paragraphs", [])
            for i, p in enumerate(abs_th):
                if "[กรอกข้อมูลจริง:" in p:
                    p = p.replace("[กรอกข้อมูลจริง: N]", str(sn))
                    p = p.replace("[กรอกข้อมูลจริง: มากที่สุด/มาก]", lvl_th)
                    p = p.replace("[กรอกข้อมูลจริง: ค่าเฉลี่ย Mean]", m_str)
                    p = p.replace("[กรอกข้อมูลจริง: ค่า S.D.]", sd_str)
                    abs_th[i] = p
                    changes.append(f"abstract_th patched (N={sn}, Mean={m_str}, S.D.={sd_str}, {lvl_th})")

            abs_en = doc.get("abstract_en", {}).get("paragraphs", [])
            for i, p in enumerate(abs_en):
                if "[Fill in:" in p:
                    p = p.replace("[Fill in: N]", str(sn))
                    p = p.replace("[Fill in: Mean]", m_str)
                    p = p.replace("[Fill in: S.D.]", sd_str)
                    p = p.replace("[Fill in: Highest/High]", lvl_en)
                    abs_en[i] = p
                    changes.append(f"abstract_en patched (N={sn}, Mean={m_str}, S.D.={sd_str}, {lvl_en})")

            sec44 = _find_section(doc, 4, "4.4")
            if sec44:
                passed_h2 = overall["mean"] >= 3.51
                status_txt = "บรรลุตามสมมติฐาน" if passed_h2 else "ต่ำกว่าเกณฑ์สมมติฐาน"
                for b in sec44.get("blocks", []):
                    if b.get("type") == "table" and len(b.get("rows", [])) >= 3:
                        b["rows"][2][1] = (
                            f"ประเมินจากกลุ่มตัวอย่างจำนวน {sn} คน ได้ค่าเฉลี่ยรวม {m_str} "
                            f"(S.D. = {sd_str}) อยู่ในระดับ{lvl_th}"
                            + (" (สูงกว่าเกณฑ์สมมติฐาน 3.51)" if passed_h2 else "")
                        )
                        b["rows"][2][2] = status_txt
                        changes.append("Ch 4.4 Table 9 Objective 3 patched")

            sec51 = _find_section(doc, 5, "5.1")
            if sec51:
                for b in sec51.get("blocks", []):
                    if b.get("type") == "list":
                        items = b.get("items", [])
                        for i, it in enumerate(items):
                            if "ด้านการประเมินความพึงพอใจ" in it and "[กรอกข้อมูลจริง:" in it:
                                items[i] = (
                                    f"**ด้านการประเมินความพึงพอใจของผู้ใช้งาน:** กลุ่มตัวอย่างจำนวน {sn} คน "
                                    f"มีความพึงพอใจต่อระบบโดยรวมอยู่ในระดับ{lvl_th} มีค่าเฉลี่ยเท่ากับ {m_str} "
                                    f"และส่วนเบี่ยงเบนมาตรฐานเท่ากับ {sd_str} "
                                    + ("ซึ่งเป็นไปตามสมมติฐานข้อที่ 2" if overall["mean"] >= 3.51 else "ซึ่งควรปรับปรุงเพิ่มเติม")
                                )
                                changes.append("Ch 5.1 Objective 3 summary patched")

    # 8. Related Research (03_งานวิจัยที่เกี่ยวข้อง.txt) -> Ch 2.3 + Bibliography
    studies: List[Dict[str, str]] = []
    for i in range(1, 6):
        author = kv03.get(f"STUDY{i}_AUTHOR", "")
        year = kv03.get(f"STUDY{i}_YEAR", "")
        title = kv03.get(f"STUDY{i}_TITLE", "")
        source = kv03.get(f"STUDY{i}_SOURCE", "")
        city = kv03.get(f"STUDY{i}_CITY", "")
        findings = kv03.get(f"STUDY{i}_FINDINGS", "")
        lang = kv03.get(f"STUDY{i}_LANG", "TH").strip().upper()
        if not is_unfilled(author) and not is_unfilled(title):
            studies.append({
                "lang": lang,
                "author": author,
                "year": year if not is_unfilled(year) else "",
                "title": title,
                "source": source if not is_unfilled(source) else "",
                "city": city if not is_unfilled(city) else "",
                "findings": findings if not is_unfilled(findings) else "",
            })

    if studies:
        sec23 = _find_section(doc, 2, "2.3")
        if sec23:
            blocks = sec23.get("blocks", [])
            existing_23_txt = "\n".join(str(b.get("text", "")) for b in blocks if isinstance(b, dict))
            had_placeholder_23 = any("[กรอกข้อมูลจริง:" in str(b.get("text", "")) for b in blocks if isinstance(b, dict))
            # Remove placeholder paragraph(s) and append real study summaries not already present
            blocks = [b for b in blocks if "[กรอกข้อมูลจริง:" not in str(b.get("text", ""))]
            added_23 = 0
            for st in studies:
                if st["title"] in existing_23_txt:
                    continue
                yr_txt = f" ({st['year']})" if st["year"] else ""
                p_txt = f"{st['author']}{yr_txt} ได้ศึกษาวิจัยเรื่อง \"{st['title']}\" {st['findings']}".strip()
                blocks.append({"type": "paragraph", "text": p_txt})
                added_23 += 1
            sec23["blocks"] = blocks
            if added_23 > 0 or had_placeholder_23:
                changes.append(f"Ch 2.3 updated with {added_23 or len(studies)} related studies")

        bib = doc.setdefault("bibliography", {})
        thai_bib = bib.setdefault("thai", [])
        eng_bib = bib.setdefault("english", [])
        # Remove placeholder Thai bib entry
        orig_th_len = len(thai_bib)
        thai_bib[:] = [e for e in thai_bib if "[กรอกข้อมูลจริง:" not in str(e.get("author", ""))]
        removed_bib_ph = len(thai_bib) != orig_th_len
        existing_bib_titles = {
            str(e.get("title", "")).strip().rstrip(".").casefold()
            for e in (thai_bib + eng_bib)
            if isinstance(e, dict)
        }
        added_bib = 0
        for st in studies:
            norm_title = st["title"].strip().rstrip(".").casefold()
            if norm_title in existing_bib_titles:
                continue
            entry = {
                "author": f"{st['author']}.",
                "title": f"{st['title']}.",
                "rest": f"{st['city']} : {st['source']}, {st['year']}.".lstrip(" :"),
            }
            target_list = eng_bib if st["lang"] == "EN" else thai_bib
            if entry not in target_list:
                target_list.append(entry)
                existing_bib_titles.add(norm_title)
                added_bib += 1
        # Keep Thai (Royal Institute dictionary order) and English (A-Z) bibliographies sorted
        # while keeping "_______." attached to its preceding author.
        _thai_leading = set("เแโใไ")
        _thai_base_seq = "กขฃคฅฆงจฉชซฌญฎฏฐฑฒณดตถทธนบปผฝพฟภมยรฤลฦวศษสหฬอฮะัาำิีึืุูเแโใไ"
        _thai_base_rank = {ch: i for i, ch in enumerate(_thai_base_seq)}
        _thai_diac_rank = {ch: i for i, ch in enumerate("็่้๊๋์")}

        def _thai_sort_key(text: str) -> Tuple[List[int], List[int], str]:
            chars = list(text.strip())
            reordered: List[str] = []
            ci = 0
            while ci < len(chars):
                ch = chars[ci]
                if ch in _thai_leading and ci + 1 < len(chars) and ("\u0E01" <= chars[ci + 1] <= "\u0E2E"):
                    reordered.append(chars[ci + 1])
                    reordered.append(ch)
                    ci += 2
                else:
                    reordered.append(ch)
                    ci += 1
            primary: List[int] = []
            secondary: List[int] = []
            for ch in reordered:
                if ch in _thai_diac_rank:
                    secondary.append(_thai_diac_rank[ch])
                elif ch in _thai_base_rank:
                    primary.append(_thai_base_rank[ch])
                elif ch.isspace() or ch in ".,;:()[]\"'-–—":
                    continue
                else:
                    primary.append(1000 + ord(ch.lower()))
            return (primary, secondary, text.strip().lower())

        def _sort_bib_preserve_repeat(entries: List[Dict[str, Any]], *, is_thai: bool) -> List[Dict[str, Any]]:
            groups: List[List[Dict[str, Any]]] = []
            for e in entries:
                auth = str(e.get("author", "")).strip()
                if auth.startswith("_") and groups:
                    groups[-1].append(e)
                else:
                    groups.append([e])
            if is_thai:
                groups.sort(key=lambda g: _thai_sort_key(str(g[0].get("author", "") or g[0].get("title", ""))))
            else:
                groups.sort(key=lambda g: str(g[0].get("author", "") or g[0].get("title", "")).strip().lower())
            return [item for grp in groups for item in grp]

        if added_bib > 0 or removed_bib_ph:
            thai_bib[:] = _sort_bib_preserve_repeat(thai_bib, is_thai=True)
            eng_bib[:] = _sort_bib_preserve_repeat(eng_bib, is_thai=False)
            changes.append(f"bibliography updated and sorted with {added_bib or len(studies)} related study entries")

    # 9. Confirmation questions (3 items)
    c1 = kv01.get("CONFIRM_RECEIPT_HEADER", "")
    if not is_unfilled(c1):
        notes.append(f"[ยืนยันข้อ 1 — หัวใบเสร็จ]: ผู้ใช้เลือก '{c1}' (ตรวจสอบ exporters/pdf_exporter.py หากต้องเปลี่ยนข้อความหัวเอกสาร)")
    c2 = kv01.get("CONFIRM_SPVC_STYLE", "")
    if not is_unfilled(c2):
        if "100%" in c2 or "สอศ" in c2:
            settings["front_matter_page_numbers"] = "none"
            settings["table_prefix"] = "ตาราง"
            settings["table_border_style"] = "academic_double"
            changes.append("settings -> switched to strict OVEC 100% style (no front-matter page numbers, academic_double tables)")
        else:
            notes.append("[ยืนยันข้อ 2 — สไตล์รายงาน]: ยืนยันใช้สไตล์ SPVC v1.1 (ก ข ค + ตารางเส้นเต็ม 'ตารางที่ X') ตามเดิม")
    c3 = kv01.get("CONFIRM_USER_MANUAL", "")
    if not is_unfilled(c3):
        notes.append(f"[ยืนยันข้อ 3 — คู่มือการใช้งาน (สอศ. ข้อ 3.3)]: ผู้ใช้ตอบ '{c3}'")

    auto_studies = kv03.get("AUTO_FILL_VERIFIED_STUDIES", "")
    if not studies and not is_unfilled(auto_studies) and auto_studies.strip().upper().startswith("YES"):
        notes.append("[งานวิจัยที่เกี่ยวข้อง]: ผู้ใช้ขอให้ช่วยสืบค้นและคัดเลือกงานวิจัยจริงจาก ThaiLIS/TCI")

    return changes, notes


# ---------------------------------------------------------------------------
# Main CLI
# ---------------------------------------------------------------------------

def _resolve_target_yaml(yaml_arg: Path) -> Tuple[Optional[Path], bool]:
    """Resolve either a single YAML file or a modular project directory (meta.yaml / project.yaml)."""
    if yaml_arg.is_dir():
        for cand in ("meta.yaml", "meta.yml", "project.yaml", "project.yml"):
            p = yaml_arg / cand
            if p.is_file():
                return p, True
        return None, True
    return (yaml_arg if yaml_arg.is_file() else None), False


def main() -> int:
    script_dir = Path(__file__).resolve().parent
    default_yaml = script_dir.parent / "output" / "college_finance_project.yaml"

    parser = argparse.ArgumentParser(
        description="Apply Thai user input forms & images from SPVC_Document/user_inputs/ into SPVC YAML or modular meta.yaml (Zero-Vision safe)."
    )
    parser.add_argument("--inputs-dir", type=Path, default=script_dir, help="Path to user_inputs folder")
    parser.add_argument("--yaml", type=Path, default=default_yaml, help="Path to target YAML file or modular project directory")
    parser.add_argument("--form00", action="store_true", help="Also parse 00_ตอบคำถามและกรอกข้อมูลจริง.txt (= format) and flexible image filenames")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying the YAML file")
    parser.add_argument("--compact", action="store_true", help="Output compact single-line JSON summary (token-efficient)")
    args = parser.parse_args()

    target_yaml, is_modular = _resolve_target_yaml(args.yaml)
    if target_yaml is None:
        print(f"[ERROR] Target YAML (or modular meta.yaml) not found: {args.yaml}", file=sys.stderr)
        return 1

    f01 = args.inputs_dir / "01_ข้อมูลโครงงานและผู้จัดทำ.txt"
    f02 = args.inputs_dir / "02_ผลแบบสอบถามและIOC.txt"
    f03 = args.inputs_dir / "03_งานวิจัยที่เกี่ยวข้อง.txt"

    kv01 = parse_kv_file(f01)
    kv02 = parse_kv_file(f02)
    kv03 = parse_kv_file(f03)
    if args.form00:
        f00 = args.inputs_dir / "00_ตอบคำถามและกรอกข้อมูลจริง.txt"
        kv00 = parse_kv_file(f00, allow_equals=True)
        for k, v in kv00.items():
            if not is_unfilled(v):
                if k == "Q01_NUM_AUTHORS":
                    kv01.setdefault("NUM_AUTHORS", v)
                elif k.startswith(("Q", "DIM", "OVERALL", "SURVEY_", "IOC_")) and k not in kv02:
                    kv02[k] = v
                elif k.startswith("STUDY") and k not in kv03:
                    kv03[k] = v
                elif is_unfilled(kv01.get(k)):
                    kv01[k] = v
    images = detect_images(args.inputs_dir, target_yaml.parent, flexible=args.form00)

    with target_yaml.open("r", encoding="utf-8-sig") as fh:
        doc = yaml.safe_load(fh)
    if not isinstance(doc, dict):
        print(f"[ERROR] Target YAML root must be a mapping: {target_yaml}", file=sys.stderr)
        return 1

    changes, notes = apply_patches(doc, kv01, kv02, kv03, images)
    if (is_modular or doc.get("chapters_dir")) and not doc.get("chapters"):
        notes.append(
            f"[Modular mode]: patched {target_yaml.name} (metadata/settings/abstract/acknowledgement/bibliography); "
            "chapter prose lives in chapters/*.md."
        )

    # Count remaining placeholders accurately (including [กรอกข้อมูลจริง] without colon)
    rendered_yaml = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=1000)
    remaining = len(re.findall(r"\[กรอกข้อมูลจริง[^\]]*\]|\[Fill in[^\]]*\]", rendered_yaml))

    saved = False
    backup_name: Optional[str] = None
    if not args.dry_run and changes:
        backup_path = target_yaml.with_suffix(target_yaml.suffix + ".bak")
        shutil.copy2(target_yaml, backup_path)
        target_yaml.write_text(rendered_yaml, encoding="utf-8")
        saved = True
        backup_name = backup_path.name

    if args.compact:
        payload = {
            "mode": "dry_run" if args.dry_run else "apply",
            "target": target_yaml.name,
            "modular": bool(is_modular or doc.get("chapters_dir")),
            "saved": saved,
            "changes_count": len(changes),
            "changes": changes,
            "notes": notes,
            "remaining_placeholders": remaining,
        }
        print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        return 0

    mode_label = "DRY-RUN (no files modified)" if args.dry_run else "APPLY"
    print("=" * 74)
    print(f"SPVC User Inputs Sync [{mode_label}]")
    print("=" * 74)
    print(f"Inputs folder : {args.inputs_dir}")
    print(f"Target YAML   : {target_yaml}")
    print(f"Parsed keys   : form01={len(kv01)}, form02={len(kv02)}, form03={len(kv03)}")
    print(f"Detected logo : {images['logo'] or '(none — place spvc_logo.png in images/01_college_logo/)'}")
    print(f"Author photos : p1={bool(images['author1_photo'])}, p2={bool(images['author2_photo'])}, extra_evidence={images['extra_evidence_count']}")
    print("-" * 74)
    if changes:
        print(f"Planned / Applied Changes ({len(changes)}):")
        for c in changes:
            print(f"  + {c}")
    else:
        print("No filled fields detected yet (all template placeholders are still untouched).")
    if notes:
        print("-" * 74)
        print("Confirmations & Notes:")
        for n in notes:
            print(f"  * {n}")
    print("-" * 74)
    print(f"Remaining [กรอกข้อมูลจริง / Fill in] placeholders in YAML: {remaining}")

    if saved and backup_name:
        print(f"[SAVED] Updated {target_yaml} (backup saved to {backup_name})")
    elif args.dry_run:
        print("[DRY-RUN] YAML file was NOT modified. Remove --dry-run to apply.")
    print("=" * 74)
    return 0


if __name__ == "__main__":
    sys.exit(main())
