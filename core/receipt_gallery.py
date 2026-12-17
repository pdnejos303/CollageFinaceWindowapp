"""Pure-Python backend services for scanning, matching, generating, filtering, and managing receipt images."""

from dataclasses import dataclass
import datetime
import os
import re
import shutil
from typing import Any, Dict, List, Optional, Tuple

from core.config import append_error_log, get_app_data_dir
from core.database import DatabaseManager

SUPPORTED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")

# Internal application / build directories that should never be scanned as receipt images
# if a user ever selects the workspace root as their export folder.
_IGNORED_GALLERY_DIRS = {
    ".git",
    ".github",
    ".agents",
    ".pytest_cache",
    "__pycache__",
    "build",
    "dist",
    "venv",
    ".venv",
    "node_modules",
    "SPVC_Document",
    "installer",
    "docs",
    "ui",
    "core",
    "exporters",
    "tests",
    "sample_imports",
}
_IGNORED_GALLERY_FILES = {
    "garuda_emblem.png",
}

# Regex patterns for extracting receipt numbers from exported image filenames.
_RECEIPT_PREFIX_RE = re.compile(
    r"(?:reprint[_\-\s]+)?receipt[_\-\s]+([^\s]+)",
    re.IGNORECASE,
)
_CODE_PREFIX_RE = re.compile(
    r"\b((?:RCP|RC|REC|INV)(?:[-_]?\d+)+)",
    re.IGNORECASE,
)
_LEADING_NUMERIC_RE = re.compile(
    r"^(\d{4,}(?:-\d+)*)(?:[_\s]|$)"
)
_INVALID_FILENAME_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_SEP_NORMALIZE_RE = re.compile(r"[/\\_\-\s.]+")
_NON_DIGIT_DASH_RE = re.compile(r"(?<!\d)-|-(?!\d)")
_TRAILING_DIGITS_RE = re.compile(r"^(.*?)(\d+)$")
_DATE_STAMP_8_RE = re.compile(r"^(?:19|20|25|26)\d{6}$")

# Lightweight module-level cache for fast folder index lookups on older PCs.
_GALLERY_CACHE_VERSION: int = 0
_FOLDER_SCAN_CACHE: Dict[Tuple[str, bool], Tuple[Tuple[str, bool, int, float, int, int], List[Tuple[str, str, float, str, str]]]] = {}


def _bump_gallery_cache_version() -> None:
    global _GALLERY_CACHE_VERSION
    _GALLERY_CACHE_VERSION += 1
    _FOLDER_SCAN_CACHE.clear()


@dataclass
class ReceiptImageRecord:
    """Metadata for a single receipt image file enriched with database info."""

    file_path: str
    filename: str
    folder: str
    rel_path: str
    ext: str
    size_bytes: int
    modified_ts: float
    modified_date_str: str
    receipt_no: str = ""
    student_name: str = ""
    class_group: str = ""
    year_level: str = ""
    receipt_date: str = ""
    net_total_amount: float = 0.0
    status: str = ""
    is_linked: bool = False
    student_code: str = ""
    term_code: str = ""


def resolve_gallery_folder(
    config: Optional[Dict[str, Any]] = None,
    folder: Optional[str] = None,
) -> str:
    """Resolve the active receipt gallery directory from an explicit path, config, or app data default."""
    if folder and str(folder).strip():
        return os.path.abspath(str(folder).strip())
    if isinstance(config, dict):
        raw = str(config.get("default_export_folder", "") or "").strip()
        if raw:
            return os.path.abspath(raw)
    return os.path.abspath(os.path.join(get_app_data_dir(), "exports_output"))


def normalize_receipt_no(receipt_no: str) -> str:
    """Normalize a receipt number to an uppercase canonical token with '-' separators."""
    raw = str(receipt_no or "").strip()
    if not raw:
        return ""
    norm = _SEP_NORMALIZE_RE.sub("-", raw).strip("-")
    return norm.upper()


def receipt_no_match_keys(receipt_no: str) -> List[str]:
    """
    Build ordered match keys from strictest to loosest for receipt_no matching.
    Handles case differences, separator differences ('/', '_', '-', spaces),
    omitted prefix separators ('RC-001' vs 'RC001'), and trailing zero-padding ('RC-00125' vs 'RC-125')
    without collapsing digit-separator-digit boundaries.
    """
    norm = normalize_receipt_no(receipt_no)
    if not norm:
        return []

    keys: List[str] = []

    def _add(k: str) -> None:
        if k and k not in keys:
            keys.append(k)

    # Tier 0: Exact normalized form (e.g. 'RCP-2569-0001', 'INV2026-001', '00042')
    _add(norm)

    # Tier 1: Compact form stripping separators except those between two digits
    compact = _NON_DIGIT_DASH_RE.sub("", norm)
    _add(compact)

    # Tier 2: Zero-unpadded numeric tokens preserving separator boundaries
    # (e.g. '2569-01' -> '2569-1', '0069-0001' -> '69-1', never colliding with '2569-10')
    m = _TRAILING_DIGITS_RE.match(norm)
    if m:
        pfx, digits = m.group(1), m.group(2)
        unpadded = str(int(digits))
        if unpadded != digits:
            norm_unpadded = f"{pfx}{unpadded}"
            _add(norm_unpadded)
            _add(_NON_DIGIT_DASH_RE.sub("", norm_unpadded))

    all_tokens_unpadded = re.sub(r"\d+", lambda m_num: str(int(m_num.group(0))), norm)
    if all_tokens_unpadded != norm:
        _add(all_tokens_unpadded)
        _add(_NON_DIGIT_DASH_RE.sub("", all_tokens_unpadded))

    return keys


def receipt_nos_match(a: str, b: str) -> bool:
    """Return True if two receipt numbers refer to the same receipt."""
    keys_a = receipt_no_match_keys(a)
    if not keys_a:
        return False
    keys_b = set(receipt_no_match_keys(b))
    if not keys_b:
        return False
    return any(k in keys_b for k in keys_a)


def _match_tier(a: str, b: str) -> Optional[int]:
    """
    Return the match quality tier (0 = best/exact, higher = looser) or None if not a match.
    """
    raw_a = str(a or "").strip()
    raw_b = str(b or "").strip()
    if not raw_a or not raw_b:
        return None
    if raw_a.casefold() == raw_b.casefold():
        return 0

    keys_a = receipt_no_match_keys(raw_a)
    keys_b = receipt_no_match_keys(raw_b)
    if not keys_a or not keys_b:
        return None

    pos_b = {k: idx for idx, k in enumerate(keys_b)}
    best: Optional[int] = None
    for idx_a, k in enumerate(keys_a):
        idx_b = pos_b.get(k)
        if idx_b is not None:
            tier = 1 + max(idx_a, idx_b)
            if best is None or tier < best:
                best = tier
    return best


def sanitize_receipt_no_for_filename(receipt_no: str) -> str:
    """Sanitize a receipt_no for safe cross-platform filenames while preserving matchability."""
    raw = str(receipt_no or "").strip()
    if not raw:
        return "UNKNOWN"
    # Replace path/special separators with '-' so extract_receipt_no_from_filename keeps the full token intact
    cleaned = _INVALID_FILENAME_CHARS_RE.sub("-", raw)
    cleaned = re.sub(r"\s+", "-", cleaned)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip(".-_ ")
    return cleaned or "UNKNOWN"


def build_receipt_image_filename(
    receipt_no: str,
    student_name: str = "",
    ext: str = ".png",
) -> str:
    """Build a canonical receipt image filename that always parses cleanly back to receipt_no."""
    safe_no = sanitize_receipt_no_for_filename(receipt_no)
    clean_ext = ext if ext.startswith(".") else f".{ext}"
    clean_ext = clean_ext.lower()
    if clean_ext not in SUPPORTED_IMAGE_EXTS:
        clean_ext = ".png"

    raw_name = str(student_name or "").strip()
    if raw_name:
        safe_name = _INVALID_FILENAME_CHARS_RE.sub("_", raw_name)
        safe_name = re.sub(r"[\s]+", "_", safe_name)
        safe_name = re.sub(r"_+", "_", safe_name).strip("._- ")
        if len(safe_name) > 40:
            safe_name = safe_name[:40].rstrip("._- ")
    else:
        safe_name = ""

    if safe_name:
        return f"Receipt_{safe_no}_{safe_name}{clean_ext}"
    return f"Receipt_{safe_no}{clean_ext}"


def extract_receipt_no_from_filename(filename: str) -> str:
    """Extract a receipt number from common receipt image filename patterns."""
    if not filename:
        return ""
    base = os.path.basename(str(filename).strip())
    stem, _ = os.path.splitext(base)
    if not stem:
        return ""

    match = _RECEIPT_PREFIX_RE.search(stem)
    if match:
        tail = match.group(1)
        parts = [p for p in tail.split("_") if p]
        if parts:
            first = parts[0].strip("- ")
            if first:
                has_digit = any(ch.isdigit() for ch in first)
                has_non_digit = any(not ch.isdigit() for ch in first)

                # Case A: prefix token has no digits (e.g. Receipt_RC_00125_สมชาย or Receipt_RCP_2569_0001_สมชาย)
                if not has_digit and len(parts) >= 2 and parts[1].isdigit():
                    collected = [first, parts[1]]
                    for nxt in parts[2:]:
                        if nxt.isdigit() and 2 <= len(nxt) <= 6 and not _DATE_STAMP_8_RE.match(nxt):
                            collected.append(nxt)
                        else:
                            break
                    return "_".join(collected).strip("-_ ")

                # Case B: alphanumeric prefix without '-' followed by a multi-digit sequence (e.g. Receipt_INV2026_001_สมชาย)
                if (
                    has_digit
                    and has_non_digit
                    and "-" not in first
                    and len(parts) >= 2
                    and parts[1].isdigit()
                    and 2 <= len(parts[1]) <= 6
                    and not _DATE_STAMP_8_RE.match(parts[1])
                ):
                    return f"{first}_{parts[1]}".strip("-_ ")

                return first

    match = _CODE_PREFIX_RE.search(stem)
    if match:
        return match.group(1).strip("-_ ")

    match = _LEADING_NUMERIC_RE.match(stem)
    if match:
        return match.group(1).strip("-_ ")

    return ""


def _resolve_db_receipt(db: Optional[DatabaseManager], receipt_no: str) -> Optional[Dict[str, Any]]:
    """Fetch a full receipt dict from DB by exact receipt_no first, then normalized fallback."""
    if db is None:
        return None
    clean_no = str(receipt_no or "").strip()
    if not clean_no:
        return None

    exact = db.get_receipt_by_no(clean_no)
    if exact is not None:
        return exact

    target_keys = receipt_no_match_keys(clean_no)
    if not target_keys:
        return None

    conn = None
    try:
        conn = db._connect()
        rows = conn.execute("SELECT receipt_no FROM receipts").fetchall()
    except Exception:
        return None
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    best_rno: Optional[str] = None
    best_tier: Optional[int] = None
    for row in rows:
        cand = str(row["receipt_no"] or "").strip()
        if not cand:
            continue
        tier = _match_tier(clean_no, cand)
        if tier is not None and (best_tier is None or tier < best_tier):
            best_tier = tier
            best_rno = cand
            if tier == 0:
                break

    if best_rno:
        return db.get_receipt_by_no(best_rno)
    return None


def _enrich_records_from_db(
    db: Optional[DatabaseManager],
    records: List[ReceiptImageRecord],
) -> None:
    """Bulk-enrich ReceiptImageRecord list from the database with exact + normalized fallback matching."""
    if db is None or not records:
        return

    unique_nos = sorted({rec.receipt_no for rec in records if rec.receipt_no})
    exact_map: Dict[str, Dict[str, Any]] = {}
    batch_size = 500
    conn = None
    try:
        conn = db._connect()
        if unique_nos:
            for start in range(0, len(unique_nos), batch_size):
                batch = unique_nos[start : start + batch_size]
                placeholders = ", ".join("?" for _ in batch)
                query = (
                    "SELECT receipt_no, student_code, term_code, snapshot_student_name, "
                    "snapshot_class_group, snapshot_education_level, receipt_date, "
                    "net_total_amount, status "
                    f"FROM receipts WHERE receipt_no IN ({placeholders})"
                )
                for row in conn.execute(query, tuple(batch)).fetchall():
                    rno = str(row["receipt_no"] or "")
                    if rno:
                        exact_map[rno] = dict(row)

        unmatched: List[ReceiptImageRecord] = []
        for rec in records:
            info = exact_map.get(rec.receipt_no) if rec.receipt_no else None
            if info:
                _apply_db_metadata(rec, info)
            else:
                unmatched.append(rec)

        if unmatched:
            # Build a normalized key lookup only when there are unmatched files.
            all_rows = conn.execute(
                "SELECT receipt_no, student_code, term_code, snapshot_student_name, "
                "snapshot_class_group, snapshot_education_level, receipt_date, "
                "net_total_amount, status FROM receipts"
            ).fetchall()
            if all_rows:
                key_index: Dict[str, Tuple[int, Dict[str, Any]]] = {}
                norm_rows: List[Tuple[str, Dict[str, Any]]] = []
                for row in all_rows:
                    row_dict = dict(row)
                    rno = str(row_dict.get("receipt_no") or "").strip()
                    if not rno:
                        continue
                    keys = receipt_no_match_keys(rno)
                    if keys:
                        norm_rows.append((keys[0], row_dict))
                    for tier_idx, k in enumerate(keys):
                        prev = key_index.get(k)
                        if prev is None or tier_idx < prev[0]:
                            key_index[k] = (tier_idx, row_dict)

                for rec in unmatched:
                    matched_info: Optional[Dict[str, Any]] = None
                    if rec.receipt_no:
                        best_score: Optional[int] = None
                        for idx_q, k in enumerate(receipt_no_match_keys(rec.receipt_no)):
                            hit = key_index.get(k)
                            if hit is not None:
                                score = max(idx_q, hit[0])
                                if best_score is None or score < best_score:
                                    best_score = score
                                    matched_info = hit[1]
                                    if score == 0:
                                        break
                    if matched_info is None:
                        # Fallback: check normalized filename stem for bounded receipt_no token (e.g. Receipt_7006_0042.png)
                        stem_norm = normalize_receipt_no(os.path.splitext(rec.filename)[0])
                        if stem_norm and any(ch.isdigit() for ch in stem_norm):
                            padded_stem = f"-{stem_norm}-"
                            best_len = 0
                            for db_norm, row_dict in norm_rows:
                                if len(db_norm) >= 4 and f"-{db_norm}-" in padded_stem:
                                    if len(db_norm) > best_len:
                                        best_len = len(db_norm)
                                        matched_info = row_dict
                    if matched_info is not None:
                        _apply_db_metadata(rec, matched_info)
    except Exception:
        return
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _apply_db_metadata(rec: ReceiptImageRecord, info: Dict[str, Any]) -> None:
    db_rno = str(info.get("receipt_no") or "").strip()
    if db_rno:
        rec.receipt_no = db_rno
    rec.student_name = str(info.get("snapshot_student_name") or "")
    rec.class_group = str(info.get("snapshot_class_group") or "")
    rec.year_level = str(info.get("snapshot_education_level") or "")
    rec.receipt_date = str(info.get("receipt_date") or "")
    rec.net_total_amount = float(info.get("net_total_amount") or 0.0)
    rec.status = str(info.get("status") or "")
    rec.student_code = str(info.get("student_code") or "")
    rec.term_code = str(info.get("term_code") or "")
    rec.is_linked = True


def _iter_image_files(root_real: str, recursive: bool) -> List[str]:
    """Safely collect supported image file paths under root_real."""
    found: List[str] = []
    if recursive:
        for dirpath, dirnames, filenames in os.walk(root_real, onerror=lambda _err: None):
            # Prune internal application/build folders so app assets never pollute the gallery
            dirnames[:] = [
                d for d in dirnames
                if d not in _IGNORED_GALLERY_DIRS and not d.startswith(".")
            ]
            for fname in filenames:
                if fname.lower() in _IGNORED_GALLERY_FILES:
                    continue
                if os.path.splitext(fname)[1].lower() in SUPPORTED_IMAGE_EXTS:
                    found.append(os.path.join(dirpath, fname))
        return found

    try:
        with os.scandir(root_real) as entries:
            for entry in entries:
                try:
                    if (
                        entry.is_file()
                        and entry.name.lower() not in _IGNORED_GALLERY_FILES
                        and os.path.splitext(entry.name)[1].lower() in SUPPORTED_IMAGE_EXTS
                    ):
                        found.append(entry.path)
                except OSError:
                    continue
    except OSError:
        return []

    return found


def compute_gallery_folder_signature(
    folder: str,
    recursive: bool = True,
) -> Tuple[str, bool, int, float, int]:
    """
    Compute a fast folder signature: (root_real, recursive, file_count, max_mtime, total_size).
    Detects added, deleted, renamed, and in-place overwritten receipt images with minimal I/O.
    """
    if not folder or not str(folder).strip():
        return ("", bool(recursive), 0, 0.0, 0)
    abs_folder = os.path.abspath(str(folder).strip())
    if not os.path.isdir(abs_folder):
        return (abs_folder, bool(recursive), 0, 0.0, 0)

    root_real = os.path.realpath(abs_folder)
    count = 0
    max_mtime = 0.0
    total_size = 0

    def _scan_dir(path: str) -> None:
        nonlocal count, max_mtime, total_size
        try:
            with os.scandir(path) as it:
                for entry in it:
                    try:
                        if entry.is_file(follow_symlinks=False):
                            if (
                                entry.name.lower() not in _IGNORED_GALLERY_FILES
                                and os.path.splitext(entry.name)[1].lower() in SUPPORTED_IMAGE_EXTS
                            ):
                                st = entry.stat(follow_symlinks=False)
                                count += 1
                                total_size += int(st.st_size)
                                mt = float(st.st_mtime)
                                if mt > max_mtime:
                                    max_mtime = mt
                        elif recursive and entry.is_dir(follow_symlinks=False):
                            if entry.name not in _IGNORED_GALLERY_DIRS and not entry.name.startswith("."):
                                _scan_dir(entry.path)
                    except OSError:
                        continue
        except OSError:
            return

    _scan_dir(root_real)
    return (root_real, bool(recursive), count, max_mtime, total_size)


def _get_lightweight_folder_entries(
    folder: str,
    recursive: bool = True,
) -> List[Tuple[str, str, float, str, str]]:
    """
    Return cached list of (file_path, filename, modified_ts, extracted_receipt_no, normalized_stem)
    for all supported image files in folder. Zero PIL opens, zero DB queries.
    """
    if not folder or not os.path.isdir(folder):
        return []

    root_real = os.path.realpath(folder)
    sig = compute_gallery_folder_signature(root_real, recursive=recursive)
    full_sig = (*sig, _GALLERY_CACHE_VERSION)
    cache_key = (root_real, bool(recursive))
    cached = _FOLDER_SCAN_CACHE.get(cache_key)
    if cached is not None and cached[0] == full_sig:
        return cached[1]

    entries: List[Tuple[str, str, float, str, str]] = []
    for full_path in _iter_image_files(root_real, recursive=recursive):
        try:
            st = os.stat(full_path)
        except OSError:
            continue
        fname = os.path.basename(full_path)
        extracted = extract_receipt_no_from_filename(fname)
        stem_norm = normalize_receipt_no(os.path.splitext(fname)[0])
        entries.append((full_path, fname, float(st.st_mtime), extracted, stem_norm))

    entries.sort(key=lambda item: (item[2], item[1]), reverse=True)
    # Keep cache bounded
    if len(_FOLDER_SCAN_CACHE) > 16:
        _FOLDER_SCAN_CACHE.clear()
    _FOLDER_SCAN_CACHE[cache_key] = (full_sig, entries)
    return entries


def get_linked_receipt_image_map(
    folder: Optional[str] = None,
    receipt_nos: Optional[List[str]] = None,
    config: Optional[Dict[str, Any]] = None,
    recursive: bool = True,
) -> Dict[str, str]:
    """
    Fast single-pass lookup mapping receipt numbers to their best/newest image path in the gallery folder.
    - When `receipt_nos` is provided, returns `{raw_receipt_no: best_file_path}` for matched items.
    - When `receipt_nos` is None, returns `{normalized_receipt_no: best_file_path}` for all extracted images.
    """
    target_folder = resolve_gallery_folder(config=config, folder=folder)
    entries = _get_lightweight_folder_entries(target_folder, recursive=recursive)
    if not entries:
        return {}

    # Build key -> best (tier, -mtime, file_path) index from folder entries (already newest-first)
    key_best: Dict[str, Tuple[int, float, str]] = {}
    for file_path, _fname, mtime, extracted, _stem_norm in entries:
        if not extracted:
            continue
        for tier_idx, k in enumerate(receipt_no_match_keys(extracted)):
            prev = key_best.get(k)
            if prev is None or tier_idx < prev[0] or (tier_idx == prev[0] and mtime > prev[1]):
                key_best[k] = (tier_idx, mtime, file_path)

    if receipt_nos is None:
        # Return primary normalized key -> best path
        result_all: Dict[str, str] = {}
        seen_norm: Dict[str, Tuple[float, str]] = {}
        for file_path, _fname, mtime, extracted, _stem_norm in entries:
            if not extracted:
                continue
            norm = normalize_receipt_no(extracted)
            if not norm:
                continue
            prev = seen_norm.get(norm)
            if prev is None or mtime > prev[0]:
                seen_norm[norm] = (mtime, file_path)
        for norm, (_mt, fp) in seen_norm.items():
            result_all[norm] = fp
        return result_all

    result: Dict[str, str] = {}
    for raw_no in receipt_nos:
        rno = str(raw_no or "").strip()
        if not rno:
            continue
        best_path: Optional[str] = None
        best_rank: Optional[Tuple[int, float]] = None
        q_keys = receipt_no_match_keys(rno)
        for idx_q, k in enumerate(q_keys):
            hit = key_best.get(k)
            if hit is not None:
                tier = max(idx_q, hit[0])
                rank = (tier, -hit[1])
                if best_rank is None or rank < best_rank:
                    best_rank = rank
                    best_path = hit[2]
                    if tier == 0:
                        break
        if best_path is None and q_keys:
            # Fallback: bounded token match in filename stem (e.g., Receipt_7006_0042.png vs 7006/0042)
            target_norm = q_keys[0]
            if len(target_norm) >= 3:
                needle = f"-{target_norm}-"
                for file_path, _fname, _mtime, _extracted, stem_norm in entries:
                    if stem_norm and needle in f"-{stem_norm}-":
                        best_path = file_path
                        break
        if best_path is not None:
            result[rno] = best_path
    return result


def find_matching_records(
    records: List[ReceiptImageRecord],
    receipt_no: str,
    file_path: Optional[str] = None,
) -> List[ReceiptImageRecord]:
    """
    Find matching ReceiptImageRecord objects ordered best-first:
    1. Exact realpath match with `file_path` (if provided)
    2. Strictest receipt_no match tier (exact -> normalized -> compact -> zero-unpadded -> stem token)
    3. Newest `modified_ts`
    """
    if not records:
        return []

    target_real = os.path.realpath(file_path) if file_path and str(file_path).strip() else ""
    clean_no = str(receipt_no or "").strip()
    norm_target = normalize_receipt_no(clean_no)
    needle = f"-{norm_target}-" if len(norm_target) >= 3 else ""

    ranked: List[Tuple[int, float, str, ReceiptImageRecord]] = []
    for rec in records:
        if target_real and os.path.realpath(rec.file_path) == target_real:
            ranked.append((-1, -rec.modified_ts, rec.filename, rec))
            continue

        if not clean_no:
            continue

        tier = _match_tier(clean_no, rec.receipt_no)
        if tier is None:
            extracted = extract_receipt_no_from_filename(rec.filename)
            if extracted:
                tier = _match_tier(clean_no, extracted)
        if tier is None and needle:
            stem_norm = normalize_receipt_no(os.path.splitext(rec.filename)[0])
            if stem_norm and needle in f"-{stem_norm}-":
                tier = 10

        if tier is not None:
            ranked.append((tier, -rec.modified_ts, rec.filename, rec))

    ranked.sort(key=lambda item: (item[0], item[1], item[2]))
    return [item[3] for item in ranked]


def find_best_receipt_image(
    receipt_no: str,
    folder: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
    recursive: bool = True,
    records: Optional[List[ReceiptImageRecord]] = None,
) -> Optional[str]:
    """Return the best/newest image file path matching `receipt_no`, or None if not found."""
    clean_no = str(receipt_no or "").strip()
    if not clean_no:
        return None

    if records is not None:
        matches = find_matching_records(records, clean_no)
        return matches[0].file_path if matches else None

    linked = get_linked_receipt_image_map(
        folder=folder,
        receipt_nos=[clean_no],
        config=config,
        recursive=recursive,
    )
    return linked.get(clean_no)


def scan_receipt_images(
    folder: str,
    db: Optional[DatabaseManager] = None,
    recursive: bool = True,
) -> List[ReceiptImageRecord]:
    """Scan a folder for supported receipt images and enrich them from the database."""
    if not folder or not os.path.isdir(folder):
        return []

    root_real = os.path.realpath(folder)
    image_paths = _iter_image_files(root_real, recursive=recursive)
    if not image_paths:
        return []

    records: List[ReceiptImageRecord] = []
    for full_path in image_paths:
        try:
            st = os.stat(full_path)
        except OSError:
            continue

        filename = os.path.basename(full_path)
        ext = os.path.splitext(filename)[1].lower()
        modified_ts = float(st.st_mtime)
        modified_date_str = datetime.datetime.fromtimestamp(modified_ts).strftime("%Y-%m-%d")
        rel_path = os.path.relpath(full_path, root_real)
        receipt_no = extract_receipt_no_from_filename(filename)

        records.append(
            ReceiptImageRecord(
                file_path=full_path,
                filename=filename,
                folder=os.path.dirname(full_path),
                rel_path=rel_path,
                ext=ext,
                size_bytes=int(st.st_size),
                modified_ts=modified_ts,
                modified_date_str=modified_date_str,
                receipt_no=receipt_no,
            )
        )

    _enrich_records_from_db(db, records)

    records.sort(key=lambda r: (r.modified_ts, r.filename), reverse=True)
    return records


def ensure_receipt_image(
    db: Optional[DatabaseManager],
    config: Optional[Dict[str, Any]],
    receipt_no: str,
    receipt_data: Optional[Dict[str, Any]] = None,
    folder: Optional[str] = None,
    force_regenerate: bool = False,
    recursive: bool = True,
) -> Tuple[Optional[str], bool]:
    """
    Ensure a receipt image exists in the gallery folder for `receipt_no`.

    Returns `(file_path, was_generated)`:
    - If a matching image already exists and `force_regenerate` is False -> `(existing_path, False)`.
    - Otherwise renders an official Thai PNG receipt into the gallery folder using Pillow -> `(saved_path, True)`.
    - If `receipt_no` is not found in DB (and no `receipt_data` given) -> `(existing_path_or_None, False)`.
    """
    target_folder = resolve_gallery_folder(config=config, folder=folder)
    clean_no = str(receipt_no or "").strip()
    if not clean_no and isinstance(receipt_data, dict):
        clean_no = str(receipt_data.get("receipt_no") or receipt_data.get("tx_code") or "").strip()
    if not clean_no:
        return None, False

    existing_path = find_best_receipt_image(
        clean_no,
        folder=target_folder,
        config=config,
        recursive=recursive,
    )
    if existing_path and not force_regenerate:
        return existing_path, False

    data = receipt_data if isinstance(receipt_data, dict) else _resolve_db_receipt(db, clean_no)
    if not data:
        return existing_path, False

    canonical_no = str(data.get("receipt_no") or clean_no).strip()
    stu_name = str(data.get("full_name") or data.get("snapshot_student_name") or "").strip()
    os.makedirs(target_folder, exist_ok=True)

    # Reuse existing PNG path in-place on regeneration to avoid duplicate stale images
    out_path = ""
    if existing_path and existing_path.lower().endswith(".png"):
        try:
            _resolve_within_root(existing_path, target_folder, "existing_path")
            out_path = existing_path
        except ValueError:
            out_path = ""
    if not out_path:
        out_path = os.path.join(
            target_folder,
            build_receipt_image_filename(canonical_no, student_name=stu_name, ext=".png"),
        )

    prev_mtime: Optional[float] = None
    if existing_path:
        try:
            prev_mtime = float(os.stat(existing_path).st_mtime)
        except OSError:
            prev_mtime = None

    from exporters.image_exporter import render_receipt_to_image

    saved_path = render_receipt_to_image(data, out_path, config=config)

    # Ensure regenerated PNG always has a strictly newer mtime so signature caches and
    # best-image selection immediately prefer the freshly rendered version.
    if prev_mtime is not None:
        try:
            new_mtime = float(os.stat(saved_path).st_mtime)
            if new_mtime <= prev_mtime:
                bumped = prev_mtime + 0.05
                os.utime(saved_path, (bumped, bumped))
        except OSError:
            pass

    _bump_gallery_cache_version()
    return saved_path, True


def sync_receipt_image(
    db: Optional[DatabaseManager],
    config: Optional[Dict[str, Any]],
    receipt_no: str,
    receipt_data: Optional[Dict[str, Any]] = None,
    folder: Optional[str] = None,
    overwrite: bool = True,
    raise_on_error: bool = False,
) -> Optional[str]:
    """
    Safe one-line helper for POS, Reprint, and Void flows to create or refresh the gallery PNG.
    Never raises by default (`raise_on_error=False`) so receipt issuance/voiding cannot be blocked.
    """
    try:
        path, _generated = ensure_receipt_image(
            db=db,
            config=config,
            receipt_no=receipt_no,
            receipt_data=receipt_data,
            folder=folder,
            force_regenerate=overwrite,
        )
        return path
    except Exception as exc:
        append_error_log(f"[receipt_gallery.sync_receipt_image] receipt_no={receipt_no}: {exc}\n")
        if raise_on_error:
            raise
        return None


def sync_missing_receipt_images_from_db(
    db: Optional[DatabaseManager],
    config: Optional[Dict[str, Any]],
    folder: Optional[str] = None,
    exclude_nos: Optional[Any] = None,
    limit: int = 250,
    recursive: bool = True,
) -> Dict[str, Any]:
    """
    Ensures every issued/exported receipt stored in the database has a rendered PNG image
    inside the active gallery folder so exported receipts always appear in Receipt Gallery.
    """
    empty_res: Dict[str, Any] = {
        "generated": 0,
        "existing": 0,
        "failed": 0,
        "paths": {},
        "errors": [],
    }
    if db is None:
        return empty_res

    target_folder = resolve_gallery_folder(config=config, folder=folder)
    os.makedirs(target_folder, exist_ok=True)

    excluded_norms = set()
    if exclude_nos:
        for no in exclude_nos:
            n = normalize_receipt_no(str(no or ""))
            if n:
                excluded_norms.add(n)

    conn = None
    try:
        conn = db._connect()
        rows = conn.execute(
            "SELECT receipt_no FROM receipts ORDER BY id DESC LIMIT ?",
            (max(1, int(limit)),),
        ).fetchall()
        all_nos = [str(r["receipt_no"] or "").strip() for r in rows if str(r["receipt_no"] or "").strip()]
    except Exception as exc:
        append_error_log(f"[receipt_gallery.sync_missing_receipt_images_from_db] query failed: {exc}\n")
        return empty_res
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    if not all_nos:
        return empty_res

    candidate_nos = [
        rno for rno in all_nos
        if normalize_receipt_no(rno) not in excluded_norms
    ]
    if not candidate_nos:
        return empty_res

    existing_map = get_linked_receipt_image_map(
        folder=target_folder,
        receipt_nos=candidate_nos,
        config=config,
        recursive=recursive,
    )
    missing_nos = [rno for rno in candidate_nos if rno not in existing_map]
    if not missing_nos:
        return {
            "generated": 0,
            "existing": len(existing_map),
            "failed": 0,
            "paths": existing_map,
            "errors": [],
        }

    res = sync_batch_receipt_images(
        db=db,
        config=config,
        receipts=missing_nos,
        folder=target_folder,
        overwrite=False,
    )
    res["existing"] = int(res.get("existing", 0)) + len(existing_map)
    return res


def sync_batch_receipt_images(
    db: Optional[DatabaseManager],
    config: Optional[Dict[str, Any]],
    receipts: List[Any],
    folder: Optional[str] = None,
    overwrite: bool = False,
) -> Dict[str, Any]:
    """
    Fast batch PNG generation/sync for classroom batch receipt issuance.
    Accepts a list of receipt dicts or receipt_no strings and reuses loaded fonts/emblem in memory.
    """
    target_folder = resolve_gallery_folder(config=config, folder=folder)
    os.makedirs(target_folder, exist_ok=True)

    generated = 0
    existing = 0
    failed = 0
    paths: Dict[str, str] = {}
    errors: List[str] = []

    if not receipts:
        return {
            "generated": 0,
            "existing": 0,
            "failed": 0,
            "paths": paths,
            "errors": errors,
        }

    # Pre-resolve receipt numbers once for O(1) existing-file checks
    norm_items: List[Tuple[str, Optional[Dict[str, Any]]]] = []
    for item in receipts:
        if isinstance(item, dict):
            rno = str(item.get("receipt_no") or item.get("tx_code") or "").strip()
            norm_items.append((rno, item))
        else:
            rno = str(item or "").strip()
            norm_items.append((rno, None))

    existing_map = get_linked_receipt_image_map(
        folder=target_folder,
        receipt_nos=[rno for rno, _ in norm_items if rno],
        config=config,
        recursive=True,
    )

    from exporters.image_exporter import render_receipt_to_image

    for rno, rcp_dict in norm_items:
        if not rno:
            failed += 1
            errors.append("Empty receipt_no")
            continue
        try:
            found_path = existing_map.get(rno)
            if found_path and not overwrite:
                paths[rno] = found_path
                existing += 1
                continue

            data = rcp_dict if isinstance(rcp_dict, dict) else _resolve_db_receipt(db, rno)
            if not data:
                if found_path:
                    paths[rno] = found_path
                    existing += 1
                else:
                    failed += 1
                    errors.append(f"{rno}: receipt not found in database")
                continue

            canonical_no = str(data.get("receipt_no") or rno).strip()
            stu_name = str(data.get("full_name") or data.get("snapshot_student_name") or "").strip()
            out_path = ""
            if found_path and found_path.lower().endswith(".png"):
                try:
                    _resolve_within_root(found_path, target_folder, "found_path")
                    out_path = found_path
                except ValueError:
                    out_path = ""
            if not out_path:
                out_path = os.path.join(
                    target_folder,
                    build_receipt_image_filename(canonical_no, student_name=stu_name, ext=".png"),
                )

            saved_path = render_receipt_to_image(data, out_path, config=config)
            paths[rno] = saved_path
            generated += 1
        except Exception as exc:
            failed += 1
            errors.append(f"{rno}: {exc}")

    if generated > 0:
        _bump_gallery_cache_version()

    return {
        "generated": generated,
        "existing": existing,
        "failed": failed,
        "paths": paths,
        "errors": errors,
    }


def get_gallery_filter_options(records: List[ReceiptImageRecord]) -> Dict[str, List[str]]:
    """Return sorted unique class_groups and year_levels for gallery dropdowns."""
    class_groups = sorted({rec.class_group.strip() for rec in records if rec.class_group and rec.class_group.strip()})
    year_levels = sorted({rec.year_level.strip() for rec in records if rec.year_level and rec.year_level.strip()})
    return {
        "class_groups": class_groups,
        "year_levels": year_levels,
    }


def filter_receipt_images(
    records: List[ReceiptImageRecord],
    query: str = "",
    class_group: str = "",
    year_level: str = "",
    date_str: str = "",
) -> List[ReceiptImageRecord]:
    """Filter scanned receipt image records by text query, class, year level, and date."""
    q = (query or "").strip().lower()
    cg = (class_group or "").strip()
    yl = (year_level or "").strip()
    ds = (date_str or "").strip().lower()

    filtered: List[ReceiptImageRecord] = []
    for rec in records:
        if cg and rec.class_group.strip() != cg:
            continue
        if yl and rec.year_level.strip() != yl:
            continue
        if ds:
            r_date = (rec.receipt_date or "").lower()
            m_date = (rec.modified_date_str or "").lower()
            if not (r_date.startswith(ds) or m_date.startswith(ds)):
                continue
        if q:
            haystack = " ".join(
                [
                    rec.receipt_no,
                    rec.student_name,
                    rec.student_code,
                    rec.class_group,
                    rec.year_level,
                    rec.receipt_date,
                    rec.filename,
                    rec.rel_path,
                ]
            ).lower()
            if q not in haystack:
                continue
        filtered.append(rec)

    return filtered


def _resolve_within_root(
    path: str,
    allowed_root: Optional[str],
    label: str = "path",
) -> str:
    """Resolve path with realpath and enforce allowed_root containment if provided."""
    if not path or not str(path).strip():
        raise ValueError(f"Invalid {label}: path cannot be empty")

    real_path = os.path.realpath(path)
    if allowed_root is not None and str(allowed_root).strip():
        real_root = os.path.realpath(allowed_root)
        try:
            common = os.path.commonpath([real_root, real_path])
        except ValueError as exc:
            raise ValueError(
                f"Path traversal detected: {path} is outside allowed root {allowed_root}"
            ) from exc
        if common != real_root:
            raise ValueError(
                f"Path traversal detected: {path} is outside allowed root {allowed_root}"
            )

    return real_path


def _resolve_unique_dest_path(dest_path: str, overwrite: bool) -> str:
    """Return dest_path if overwrite is True or unused, otherwise append a numeric suffix."""
    if overwrite or not os.path.exists(dest_path):
        return dest_path

    stem, ext = os.path.splitext(dest_path)
    counter = 1
    while True:
        candidate = f"{stem}_{counter}{ext}"
        if not os.path.exists(candidate):
            return candidate
        counter += 1


def copy_receipt_image(
    src_path: str,
    dest_path: str,
    overwrite: bool = False,
) -> str:
    """Safely copy a receipt image to dest_path, handling collisions and same-file cases."""
    if not src_path or not str(src_path).strip():
        raise ValueError("Source path cannot be empty")
    if not dest_path or not str(dest_path).strip():
        raise ValueError("Destination path cannot be empty")

    src_real = os.path.realpath(src_path)
    if not os.path.isfile(src_real):
        raise FileNotFoundError(f"Source image not found: {src_path}")

    dest_real = os.path.realpath(dest_path)
    if os.path.isdir(dest_real):
        dest_real = os.path.join(dest_real, os.path.basename(src_real))

    if src_real == dest_real:
        if overwrite:
            return src_real
        dest_real = _resolve_unique_dest_path(dest_real, overwrite=False)
    else:
        dest_real = _resolve_unique_dest_path(dest_real, overwrite=overwrite)

    parent_dir = os.path.dirname(dest_real)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)

    shutil.copy2(src_real, dest_real)
    _bump_gallery_cache_version()
    return os.path.realpath(dest_real)


def move_receipt_image(
    src_path: str,
    dest_dir: str,
    overwrite: bool = False,
    allowed_root: Optional[str] = None,
) -> str:
    """Safely move a receipt image into dest_dir with optional allowed_root traversal guard."""
    src_real = _resolve_within_root(src_path, allowed_root, "src_path")
    if not os.path.isfile(src_real):
        raise FileNotFoundError(f"Source image not found: {src_path}")

    dest_dir_real = _resolve_within_root(dest_dir, allowed_root, "dest_dir")
    if os.path.exists(dest_dir_real) and not os.path.isdir(dest_dir_real):
        raise ValueError(f"Destination is not a directory: {dest_dir}")
    os.makedirs(dest_dir_real, exist_ok=True)

    target_path = os.path.join(dest_dir_real, os.path.basename(src_real))
    if os.path.realpath(target_path) == src_real:
        return src_real

    target_path = _resolve_unique_dest_path(target_path, overwrite=overwrite)
    if overwrite and os.path.exists(target_path):
        os.remove(target_path)

    shutil.move(src_real, target_path)
    _bump_gallery_cache_version()
    return os.path.realpath(target_path)


def rename_receipt_image(
    src_path: str,
    new_stem: str,
    allowed_root: Optional[str] = None,
) -> str:
    """Safely rename a receipt image using a sanitized stem while keeping its extension."""
    src_real = _resolve_within_root(src_path, allowed_root, "src_path")
    if not os.path.isfile(src_real):
        raise FileNotFoundError(f"Source image not found: {src_path}")

    raw_stem = str(new_stem or "").strip()
    meaningful = re.sub(r'[<>:"/\\|?*\x00-\x1f.\s]', "", raw_stem)
    clean_stem = _INVALID_FILENAME_CHARS_RE.sub("_", raw_stem).strip(" .")
    if not meaningful or not clean_stem or clean_stem in {".", ".."}:
        raise ValueError(f"Invalid new filename stem: {new_stem!r}")

    _, ext = os.path.splitext(src_real)
    target_path = os.path.join(os.path.dirname(src_real), f"{clean_stem}{ext}")
    if os.path.realpath(target_path) == src_real:
        return src_real

    target_path = _resolve_unique_dest_path(target_path, overwrite=False)
    os.replace(src_real, target_path)
    _bump_gallery_cache_version()
    return os.path.realpath(target_path)


def delete_receipt_image(
    file_path: str,
    allowed_root: Optional[str] = None,
) -> bool:
    """Safely delete a supported receipt image file within allowed_root."""
    real_path = _resolve_within_root(file_path, allowed_root, "file_path")
    if not os.path.exists(real_path):
        return False
    if not os.path.isfile(real_path):
        raise ValueError(f"Target path is not a file: {file_path}")

    ext = os.path.splitext(real_path)[1].lower()
    if ext not in SUPPORTED_IMAGE_EXTS:
        raise ValueError(f"Refusing to delete unsupported file type: {ext or '<none>'}")

    os.remove(real_path)
    _bump_gallery_cache_version()
    return True


def migrate_receipt_folder(
    src_dir: str,
    dest_dir: str,
    move_files: bool = False,
) -> Dict[str, Any]:
    """Copy or move all supported receipt images from src_dir to dest_dir."""
    if not src_dir or not os.path.isdir(src_dir):
        return {
            "processed": 0,
            "skipped": 0,
            "errors": [f"Source directory does not exist: {src_dir}"],
        }
    if not dest_dir or not str(dest_dir).strip():
        return {
            "processed": 0,
            "skipped": 0,
            "errors": ["Destination directory cannot be empty"],
        }

    src_real = os.path.realpath(src_dir)
    dest_real = os.path.realpath(dest_dir)
    if src_real == dest_real:
        return {"processed": 0, "skipped": 0, "errors": []}

    try:
        os.makedirs(dest_real, exist_ok=True)
    except OSError as exc:
        return {"processed": 0, "skipped": 0, "errors": [str(exc)]}

    processed = 0
    skipped = 0
    errors: List[str] = []

    try:
        with os.scandir(src_real) as entries:
            for entry in entries:
                try:
                    if not entry.is_file():
                        skipped += 1
                        continue
                    ext = os.path.splitext(entry.name)[1].lower()
                    if ext not in SUPPORTED_IMAGE_EXTS:
                        skipped += 1
                        continue

                    if move_files:
                        move_receipt_image(entry.path, dest_real, overwrite=False)
                    else:
                        copy_receipt_image(
                            entry.path,
                            os.path.join(dest_real, entry.name),
                            overwrite=False,
                        )
                    processed += 1
                except (OSError, ValueError) as exc:
                    errors.append(f"{entry.name}: {exc}")
    except OSError as exc:
        errors.append(str(exc))

    if processed > 0:
        _bump_gallery_cache_version()

    return {
        "processed": processed,
        "skipped": skipped,
        "errors": errors,
    }
