import datetime
import json
import os
import re
import shutil
import sqlite3
import sys
import zipfile
from typing import Any, Dict, Optional, Tuple

def get_current_buddhist_year(dt: Optional[datetime.date] = None) -> str:
    """Returns the current Thai Buddhist Era (BE) year as a 4-digit string."""
    yr = dt.year if dt is not None else datetime.datetime.now().year
    byear = yr + 543 if yr < 2400 else yr
    return str(byear)


def get_default_term(semester: int = 1, dt: Optional[datetime.date] = None) -> str:
    """Returns the default academic term string for the current Buddhist year (e.g. '1/<BE_YEAR>')."""
    sem = str(semester).strip() if semester is not None else "1"
    sem = sem or "1"
    return f"{sem}/{get_current_buddhist_year(dt)}"


def extract_academic_year_from_term(term_code: Any, dt: Optional[datetime.date] = None) -> str:
    """Extracts the 4-digit Buddhist academic year from a term string (e.g. '2/2570' -> '2570')."""
    raw = str(term_code or "").strip()
    m = re.search(r"(\d{4})", raw)
    if m:
        yr = int(m.group(1))
        return str(yr + 543 if yr < 2400 else yr)
    return get_current_buddhist_year(dt)


DEFAULT_CONFIG: Dict[str, Any] = {
    "college_name": "วิทยาลัยอาชีวศึกษาสุพรรณบุรี",
    "college_address": "455 ถ.พระพันวษา ต.ท่าพี่เลี้ยง อ.เมืองสุพรรณบุรี จ.สุพรรณบุรี 72000",
    "college_tax_id": "0994000159721",
    "fiscal_year": get_current_buddhist_year(),
    "current_semester": get_default_term(1),
    "cashier_position": "ครู",
    "receipt_book_no": "7006",
    "receipt_prefix": "",
    "receipt_no_start": "700605433",
    "receipt_no_end": "700999999",
    "db_engine": "sqlite",
    "database_url": "",
    "webhook_url": "",
    "webhook_enabled": False,
    "webhook_alert_threshold": 50000.0,
    "auto_backup_on_exit": True,
    "auto_lock_minutes": 15,
    "default_export_folder": "",
    "evidence_folder": "",
    "theme_accent": "#000000",
    "bill_template_style": "CLASSIC",
    "show_course_registration": True,
    "tutorial_completed": False,
    "setup_completed": False,
}


def get_default_config(dt: Optional[datetime.date] = None) -> Dict[str, Any]:
    """Returns a fresh copy of DEFAULT_CONFIG with dynamic current Buddhist year and semester."""
    byear = get_current_buddhist_year(dt)
    cfg = DEFAULT_CONFIG.copy()
    cfg["fiscal_year"] = byear
    cfg["current_semester"] = f"1/{byear}"
    return cfg

APP_NAME = "CollegeFinanceGodApp"


def normalize_template_style(raw_style: Any = None) -> str:
    """Returns 'MODERN' for the upgraded modern layout or 'CLASSIC' for the original EXofBill layout."""
    s = str(raw_style or "").strip().upper()
    if "MODERN" in s or "ทันสมัย" in s or "อัปเกรด" in s or "V2" in s:
        return "MODERN"
    if "CLASSIC" in s or "ปกติ" in s or "ดั้งเดิม" in s or "V1" in s:
        return "CLASSIC"
    return "CLASSIC"


def thai_baht_text(amount: float) -> str:
    """Converts a numeric amount into standard Thai Baht text (e.g., 2500.00 -> 'สองพันห้าร้อยบาทถ้วน')."""
    try:
        val = round(float(amount), 2)
    except (ValueError, TypeError):
        return "ศูนย์บาทถ้วน"

    if val <= 0:
        return "ศูนย์บาทถ้วน"

    thai_num = ["ศูนย์", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า"]
    thai_pos = ["", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน", "ล้าน"]

    def _convert_int(n: int, has_higher: bool = False) -> str:
        if n == 0:
            return ""
        if n >= 1_000_000:
            millions = n // 1_000_000
            rem = n % 1_000_000
            return _convert_int(millions, has_higher=has_higher) + "ล้าน" + _convert_int(rem, has_higher=True)
        s = str(n)
        length = len(s)
        res = []
        for i, ch in enumerate(s):
            digit = int(ch)
            pos = length - i - 1
            if digit == 0:
                continue
            if pos == 1 and digit == 1:
                res.append("สิบ")
            elif pos == 1 and digit == 2:
                res.append("ยี่สิบ")
            elif pos == 0 and digit == 1 and (length > 1 or has_higher):
                res.append("เอ็ด")
            else:
                res.append(thai_num[digit] + thai_pos[pos])
        return "".join(res)

    baht_part = int(val)
    satang_part = int(round((val - baht_part) * 100))

    baht_str = _convert_int(baht_part) if baht_part > 0 else "ศูนย์"
    if satang_part == 0:
        return f"{baht_str}บาทถ้วน"
    return f"{baht_str}บาท{_convert_int(satang_part)}สตางค์"


def format_thai_date_short(dt: datetime.date = None) -> str:
    """Returns Thai Buddhist date in D/M/YYYY format matching EX (e.g., '30/10/2569')."""
    d = dt or datetime.date.today()
    byear = d.year + 543 if d.year < 2400 else d.year
    return f"{d.day}/{d.month}/{byear}"


def split_receipt_prefix_and_number(receipt_str: Any) -> Tuple[str, str]:
    """
    Splits a receipt number string into prefix (leading letters, symbols) and trailing digits.
    Handles alphanumeric prefixes, Thai text, hyphens, slashes, or pure numeric sequences.

    Examples:
        'RC-00125'     -> ('RC-', '00125')
        'INV2026/001'  -> ('INV2026/', '001')
        'บิล-05'       -> ('บิล-', '05')
        '700605433'    -> ('', '700605433')
        'REC'          -> ('REC', '')
        ''             -> ('', '')
    """
    raw = str(receipt_str or "").strip()
    if not raw:
        return "", ""
    m = re.match(r"^(.*?)(\d+)$", raw)
    if m:
        return m.group(1), m.group(2)
    return raw, ""


def format_next_receipt_number(num_str: Any, step: int = 1) -> str:
    """
    Increments a numeric string by `step` while preserving leading zeros and digit length.

    Examples:
        '00125' -> '00126'
        '0001'  -> '0002'
        '99'    -> '100'
        '700605433' -> '700605434'
    """
    s = str(num_str or "").strip()
    if not s or not s.isdigit():
        return "1"
    pad_len = len(s)
    next_val = max(0, int(s) + step)
    return f"{next_val:0{pad_len}d}"


def combine_receipt_no(prefix: Any, number_str: Any) -> str:
    """
    Combines prefix and number into a full receipt string without duplicate prefixing.

    Examples:
        combine_receipt_no('RC-', '0001') -> 'RC-0001'
        combine_receipt_no('RC-', 'RC-0001') -> 'RC-0001'
        combine_receipt_no('', '700605433') -> '700605433'
    """
    pfx = str(prefix or "").strip()
    num = str(number_str or "").strip()
    if not pfx:
        return num
    if num.startswith(pfx):
        return num
    return f"{pfx}{num}"


THAI_MONTHS_SHORT = [
    "", "ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.",
    "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."
]

THAI_MONTHS_LONG = [
    "", "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
    "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"
]


def parse_date_robust(val: Any) -> Optional[datetime.date]:
    """Robustly parses ISO (YYYY-MM-DD), Thai Buddhist (D/M/YYYY or DD/MM/YYYY), and timestamps into datetime.date."""
    if not val:
        return None
    if isinstance(val, datetime.datetime):
        return val.date()
    if isinstance(val, datetime.date):
        return val
    raw_s = str(val).strip()
    s = re.split(r"[ T]", raw_s)[0].strip()
    if not s or s == "-":
        return None
    try:
        sep = "-" if "-" in s else ("/" if "/" in s else None)
        if sep:
            p = [int(x) for x in s.split(sep) if x.strip()]
            if len(p) == 3:
                if p[0] > 1000:
                    y = p[0] - 543 if p[0] > 2400 else p[0]
                    m = p[1]
                    d = p[2]
                else:
                    d = p[0]
                    m = p[1]
                    y = p[2]
                    if y < 100:
                        y = (y + 2500) - 543 if (y + 2500) > 2400 else y + 2000
                    elif y > 2400:
                        y -= 543
                return datetime.date(y, m, d)
    except Exception:
        pass
    return None


def format_thai_date_padded(raw_date: Any = None) -> str:
    """Formats a date as two-digit padded Thai Buddhist date 'DD/MM/YYYY' (e.g. '09/11/2569')."""
    d = parse_date_robust(raw_date) or datetime.date.today()
    byear = d.year + 543 if d.year < 2400 else d.year
    return f"{d.day:02d}/{d.month:02d}/{byear}"


def format_thai_date_display(raw_date: Any = None) -> str:
    """Formats a date with Thai short month name (e.g. '09/11/2569 (9 พ.ย. 2569)')."""
    d = parse_date_robust(raw_date) or datetime.date.today()
    byear = d.year + 543 if d.year < 2400 else d.year
    m_txt = THAI_MONTHS_SHORT[d.month] if 1 <= d.month <= 12 else ""
    return f"{d.day:02d}/{d.month:02d}/{byear} ({d.day} {m_txt} {byear})"


def format_receipt_date_thai(raw_date: Any = None) -> str:
    """Converts any date string (ISO YYYY-MM-DD or DD/MM/YYYY) into Thai Buddhist DD/MM/YYYY (e.g. '30/10/2569')."""
    if not raw_date:
        return format_thai_date_short()
    d = parse_date_robust(raw_date)
    if d:
        byear = d.year + 543 if d.year < 2400 else d.year
        return f"{d.day}/{d.month}/{byear}"
    return str(raw_date).strip()


def get_resource_dir() -> str:
    """Returns the read-only bundled resource root (sys._MEIPASS when frozen, else repo root)."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    return os.path.abspath(os.path.dirname(os.path.dirname(__file__)))


def get_app_data_dir() -> str:
    """
    Returns the writable user data directory.
    - When frozen: %LOCALAPPDATA%\\CollegeFinanceGodApp on Windows (unless portable.flag exists next to sys.executable).
    - When running from source: repo root so dev/tests work unchanged.
    """
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        if os.path.exists(os.path.join(exe_dir, "portable.flag")):
            return exe_dir
        if sys.platform == "win32":
            local_app_data = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
        else:
            local_app_data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        app_dir = os.path.join(local_app_data, APP_NAME)
        os.makedirs(app_dir, exist_ok=True)
        return app_dir
    return os.path.abspath(os.path.dirname(os.path.dirname(__file__)))


def get_base_dir() -> str:
    """Backwards-compatible alias for read-only bundled resource directory."""
    return get_resource_dir()


def get_garuda_emblem_path(base_dir: str = None) -> str:
    """Returns the canonical path to the Garuda emblem image for official receipts."""
    base = base_dir or get_resource_dir()
    garuda_path = os.path.join(base, "data", "garuda_emblem.png")
    if os.path.exists(garuda_path):
        return garuda_path
    return ""


def get_data_dir(base_dir: str = None) -> str:
    base = base_dir or get_app_data_dir()
    data_dir = os.path.join(base, "data")
    os.makedirs(data_dir, exist_ok=True)
    return data_dir


def get_error_log_path(base_dir: str = None) -> str:
    """Returns the writable path of the persistent unhandled-error log (<data_dir>/error_log.txt)."""
    return os.path.join(get_data_dir(base_dir), "error_log.txt")


def append_error_log(text: str, base_dir: str = None) -> bool:
    """Appends text to the error log. Never raises; returns True on success."""
    try:
        with open(get_error_log_path(base_dir), "a", encoding="utf-8") as f:
            f.write(text)
        return True
    except Exception:
        return False


def get_config_path(base_dir: str = None) -> str:
    base = base_dir or get_app_data_dir()
    return os.path.join(base, "config.json")


def get_db_path(base_dir: str = None) -> str:
    return os.path.join(get_data_dir(base_dir), "college_finance.db")


def get_backups_dir(base_dir: str = None) -> str:
    backups_dir = os.path.join(get_data_dir(base_dir), "backups")
    os.makedirs(backups_dir, exist_ok=True)
    return backups_dir


CONFIG_PATH = get_config_path()
DB_PATH = get_db_path()


def load_config(base_dir: str = None) -> Dict[str, Any]:
    base = base_dir or get_app_data_dir()
    cfg = get_default_config()
    default_export = os.path.join(base, "exports_output")
    default_evidence = os.path.join(base, "data", "evidence")
    cfg["default_export_folder"] = default_export
    cfg["evidence_folder"] = default_evidence

    path = get_config_path(base)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                for k, v in loaded.items():
                    if k in cfg and v != "":
                        cfg[k] = v
                    elif k in cfg and isinstance(v, (bool, int, float)):
                        cfg[k] = v
                if "setup_completed" not in loaded and loaded.get("tutorial_completed") is True:
                    cfg["setup_completed"] = True
        except Exception as e:
            print(f"Warning: could not load config.json: {e}")

    for key, fallback in (("default_export_folder", default_export), ("evidence_folder", default_evidence)):
        try:
            os.makedirs(cfg[key], exist_ok=True)
        except Exception:
            cfg[key] = fallback
            os.makedirs(cfg[key], exist_ok=True)

    return cfg


def save_config(cfg: Dict[str, Any], base_dir: str = None) -> bool:
    path = get_config_path(base_dir)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    defaults = get_default_config()
    data = {k: cfg.get(k, defaults.get(k)) for k in defaults.keys()}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    return True


def backup_database(db_path: str, backup_root: str = None) -> str:
    if not os.path.exists(db_path):
        return ""
    base = backup_root or os.path.join(os.path.dirname(db_path), "backups")
    os.makedirs(base, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = os.path.join(base, f"spvc_receipt_backup_{stamp}.db")
    src_conn = None
    dst_conn = None
    try:
        src_conn = sqlite3.connect(db_path)
        dst_conn = sqlite3.connect(dest)
        with dst_conn:
            src_conn.backup(dst_conn)
    except Exception:
        if dst_conn:
            try:
                dst_conn.close()
            except Exception:
                pass
            dst_conn = None
        if src_conn:
            try:
                src_conn.close()
            except Exception:
                pass
            src_conn = None
        shutil.copy2(db_path, dest)
    finally:
        if dst_conn:
            try:
                dst_conn.close()
            except Exception:
                pass
        if src_conn:
            try:
                src_conn.close()
            except Exception:
                pass
    return dest


def export_full_zip_backup(db_path: str, evidence_dir: str, output_dir: str = None) -> str:
    hot_db = backup_database(db_path)
    out_folder = output_dir or os.path.join(os.path.dirname(db_path), "backups")
    os.makedirs(out_folder, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_path = os.path.join(out_folder, f"SPVC_FullBackup_{stamp}.zip")

    zip_abs = os.path.abspath(zip_path)
    hot_db_abs = os.path.abspath(hot_db) if hot_db else ""
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        if hot_db and os.path.exists(hot_db):
            zf.write(hot_db, arcname="college_finance.db")
        if evidence_dir and os.path.exists(evidence_dir):
            for root_dir, _, files in os.walk(evidence_dir):
                for file in files:
                    full_p = os.path.join(root_dir, file)
                    full_abs = os.path.abspath(full_p)
                    if full_abs == zip_abs or (hot_db_abs and full_abs == hot_db_abs):
                        continue
                    rel_p = os.path.relpath(full_p, os.path.dirname(evidence_dir))
                    zf.write(full_p, arcname=rel_p)
    return zip_path


def restore_database(source_backup_path: str, target_db_path: str) -> str:
    if not os.path.exists(source_backup_path):
        raise FileNotFoundError(f"ไม่พบไฟล์สำรองข้อมูล: {source_backup_path}")
    with open(source_backup_path, "rb") as f:
        header = f.read(16)
    if not header.startswith(b"SQLite format 3"):
        raise ValueError("ไฟล์ที่เลือกไม่ใช่ฐานข้อมูล SQLite ที่ถูกต้อง")

    chk_conn = sqlite3.connect(source_backup_path)
    res = chk_conn.execute("PRAGMA integrity_check;").fetchone()
    chk_conn.close()
    if not res or str(res[0]).lower() != "ok":
        raise ValueError("ไฟล์สำรองข้อมูลมีความเสียหาย (Integrity Check Failed)")

    if os.path.exists(target_db_path):
        backup_database(target_db_path)

    for suffix in ("-wal", "-shm"):
        aux = target_db_path + suffix
        if os.path.exists(aux):
            try:
                os.remove(aux)
            except Exception:
                pass

    shutil.copy2(source_backup_path, target_db_path)
    return target_db_path
