import csv
import datetime
import hashlib
import os
import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from core.config import (
    THAI_MONTHS_LONG,
    THAI_MONTHS_SHORT,
    extract_academic_year_from_term,
    format_receipt_date_thai,
    get_current_buddhist_year,
    get_db_path,
    get_default_term,
    parse_date_robust,
    split_receipt_prefix_and_number,
    thai_baht_text,
)
from core.security import SecurityManager

try:
    import openpyxl
except ImportError:
    openpyxl = None

try:
    import psycopg2
except ImportError:
    psycopg2 = None


def derive_year_level_and_education_level(class_group: str, default_year: int = 1, default_edu: str = "ปวช.1") -> Tuple[int, str]:
    if not class_group:
        return default_year, default_edu
    cg = str(class_group).strip()
    m = re.search(r'(ปวช|ปวส|ทล\.บ)\.?\s*(\d+)', cg)
    if m:
        prefix = m.group(1)
        yr = int(m.group(2))
        return yr, f"{prefix}.{yr}"
    m2 = re.search(r'(\d+)\s*/', cg)
    if m2:
        return int(m2.group(1)), default_edu
    m3 = re.search(r'(\d+)', cg)
    if m3:
        return int(m3.group(1)), default_edu
    return default_year, default_edu


_PROMOTION_MAX_YEAR: Dict[str, int] = {
    "ปวช": 3,
    "ปวส": 2,
    "ทล.บ": 2,
}


def _compute_payment_status(paid_amount: float, total_fee: float) -> str:
    paid = round(float(paid_amount or 0.0), 2)
    fee = round(float(total_fee or 0.0), 2)
    if fee <= 0 or paid >= fee:
        return "PAID"
    if paid > 0:
        return "PARTIAL"
    return "UNPAID"


def compute_student_promotion(
    education_level: str,
    class_group: str,
    year_level: int = 1,
    graduate_top_levels: bool = True,
) -> Dict[str, Any]:
    """
    Computes the next academic level transition for a single student.
    Rules:
      - ปวช.1 -> ปวช.2, ปวช.2 -> ปวช.3, ปวช.3 -> GRADUATE
      - ปวส.1 -> ปวส.2, ปวส.2 -> GRADUATE
      - ทล.บ.1 -> ทล.บ.2, ทล.บ.2 -> GRADUATE
    Preserves room/suffix variants in class_group (e.g. 'ปวช.1/2 (ทวิภาคี)' -> 'ปวช.2/2 (ทวิภาคี)').
    """
    edu_raw = str(education_level or "").strip()
    cg_raw = str(class_group or "").strip()
    cur_yr_int = int(year_level or 1)

    m = re.search(r"(ปวช|ปวส|ทล\.บ)\.?\s*(\d+)", edu_raw)
    if not m:
        m = re.search(r"(ปวช|ปวส|ทล\.บ)\.?\s*(\d+)", cg_raw)

    if not m:
        return {
            "action": "SKIP",
            "from_education_level": edu_raw or cg_raw or "-",
            "to_education_level": edu_raw or cg_raw or "-",
            "from_class_group": cg_raw,
            "to_class_group": cg_raw,
            "from_year_level": cur_yr_int,
            "to_year_level": cur_yr_int,
        }

    prefix = m.group(1)
    yr = int(m.group(2))
    from_edu = f"{prefix}.{yr}"
    max_yr = _PROMOTION_MAX_YEAR.get(prefix)

    if max_yr is None or yr <= 0 or yr > max_yr:
        return {
            "action": "SKIP",
            "from_education_level": from_edu,
            "to_education_level": from_edu,
            "from_class_group": cg_raw,
            "to_class_group": cg_raw,
            "from_year_level": yr,
            "to_year_level": yr,
        }

    if yr == max_yr:
        if graduate_top_levels:
            return {
                "action": "GRADUATE",
                "from_education_level": from_edu,
                "to_education_level": "จบการศึกษา (GRADUATED)",
                "from_class_group": cg_raw,
                "to_class_group": cg_raw,
                "from_year_level": yr,
                "to_year_level": yr,
            }
        return {
            "action": "SKIP",
            "from_education_level": from_edu,
            "to_education_level": from_edu,
            "from_class_group": cg_raw,
            "to_class_group": cg_raw,
            "from_year_level": yr,
            "to_year_level": yr,
        }

    next_yr = yr + 1
    to_edu = f"{prefix}.{next_yr}"

    if not cg_raw:
        to_cg = to_edu
    elif re.search(r"(ปวช|ปวส|ทล\.บ)\.?\s*\d+", cg_raw):
        to_cg = re.sub(r"(ปวช|ปวส|ทล\.บ)\.?\s*\d+", to_edu, cg_raw, count=1)
    elif re.match(rf"^{yr}(\s*/)", cg_raw):
        to_cg = re.sub(rf"^{yr}(\s*/)", rf"{next_yr}\1", cg_raw, count=1)
    elif cg_raw == str(yr):
        to_cg = str(next_yr)
    else:
        to_cg = to_edu

    return {
        "action": "PROMOTE",
        "from_education_level": from_edu,
        "to_education_level": to_edu,
        "from_class_group": cg_raw,
        "to_class_group": to_cg,
        "from_year_level": yr,
        "to_year_level": next_yr,
    }


class ReceiptNumberError(ValueError):
    """Structured error for receipt number validation/conflict with suggested resolutions."""

    def __init__(
        self,
        message: str,
        reason: str = "DUPLICATE",
        receipt_no: str = "",
        suggested_next_no: str = "",
        suggested_reset_no: str = "",
        end_no: str = "",
        count_needed: int = 1,
    ):
        super().__init__(message)
        self.reason = reason
        self.receipt_no = receipt_no
        self.suggested_next_no = suggested_next_no
        self.suggested_reset_no = suggested_reset_no
        self.end_no = end_no
        self.count_needed = count_needed


class DatabaseManager:
    """
    High-Performance Database Manager for Suphanburi Vocational College (SPVC)
    Supports:
    - 100% Configurable Master Dropdown Options (master_options)
    - 6 Curricula & 25+ Real SPVC Fee Items (fee_catalog)
    - Single & Full-Classroom Batch Receipt Issuing (receipts + receipt_items)
    - Full Student CRUD + Atomic Excel/CSV Bulk Import
    """

    def __init__(self, db_path: Optional[str] = None, database_url: str = ""):
        self.db_path = db_path or get_db_path()
        self.database_url = (database_url or "").strip()
        self.engine = "postgresql" if (self.database_url.startswith("postgres") and psycopg2 is not None) else "sqlite"
        self.data_version: int = 0
        self._options_cache: Dict[str, List[str]] = {}
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self.initialize_schema()
        self.seed_defaults_if_empty()
        self._ensure_academic_terms_and_enrollments()

    def invalidate_cache(self) -> None:
        """Clear cached options and bump data_version (e.g., after DB restore)."""
        self._options_cache.clear()
        self.data_version += 1

    @staticmethod
    def _sql_normalize_date(raw_val: Any) -> str:
        d = parse_date_robust(raw_val)
        return d.isoformat() if d else ""

    @staticmethod
    def _sql_thai_date(raw_val: Any) -> str:
        d = parse_date_robust(raw_val)
        if not d:
            return str(raw_val or "")
        byear = d.year + 543 if d.year < 2400 else d.year
        m_txt = THAI_MONTHS_SHORT[d.month] if 1 <= d.month <= 12 else ""
        m_long = THAI_MONTHS_LONG[d.month] if 1 <= d.month <= 12 else ""
        raw_s = str(raw_val or "")
        return f"{d.day}/{d.month}/{byear} {d.day:02d}/{d.month:02d}/{byear} {d.day} {m_txt} {byear} {d.day} {m_long} {byear} {d.isoformat()} {raw_s}"

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA cache_size = -64000;")
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.create_function("sqlite_normalize_date", 1, self._sql_normalize_date)
        conn.create_function("sqlite_thai_date", 1, self._sql_thai_date)
        return conn

    def initialize_schema(self):
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS master_options (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    option_value TEXT NOT NULL,
                    sort_order INTEGER DEFAULT 10,
                    UNIQUE(category, option_value)
                );

                CREATE TABLE IF NOT EXISTS academic_terms (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    term_code TEXT UNIQUE NOT NULL,
                    term_name TEXT NOT NULL,
                    academic_year TEXT NOT NULL DEFAULT '',
                    is_current INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    position TEXT DEFAULT 'ครู',
                    role TEXT NOT NULL DEFAULT 'ADMIN',
                    department TEXT NOT NULL DEFAULT 'งานการเงินและบัญชี',
                    active INTEGER DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_code TEXT UNIQUE NOT NULL,
                    full_name TEXT NOT NULL,
                    citizen_id TEXT NOT NULL DEFAULT '',
                    education_level TEXT NOT NULL DEFAULT 'ปวช.1',
                    class_group TEXT NOT NULL DEFAULT 'ปวช.1/1',
                    faculty TEXT NOT NULL DEFAULT 'พาณิชยกรรม',
                    major TEXT NOT NULL DEFAULT 'การบัญชี',
                    year_level INTEGER NOT NULL DEFAULT 1,
                    scholarship_type TEXT DEFAULT 'ปกติ (Regular)',
                    registered_credits INTEGER NOT NULL DEFAULT 20,
                    total_fee REAL NOT NULL DEFAULT 0.0,
                    paid_amount REAL NOT NULL DEFAULT 0.0,
                    status TEXT NOT NULL DEFAULT 'UNPAID',
                    phone TEXT DEFAULT '',
                    academic_status TEXT NOT NULL DEFAULT 'ACTIVE',
                    graduated_year TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS fee_catalog (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fee_code TEXT UNIQUE NOT NULL,
                    curriculum_name TEXT NOT NULL DEFAULT 'หลักสูตรในระบบ-ปวช',
                    fee_name TEXT NOT NULL,
                    calc_type TEXT NOT NULL DEFAULT 'FIXED',
                    default_credits REAL NOT NULL DEFAULT 0.0,
                    default_price REAL NOT NULL DEFAULT 0.0,
                    education_level TEXT NOT NULL DEFAULT 'ALL',
                    is_waivable_15yr INTEGER DEFAULT 0,
                    sort_order INTEGER DEFAULT 10,
                    is_active INTEGER DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS student_enrollments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    term_code TEXT NOT NULL,
                    registered_credits INTEGER NOT NULL DEFAULT 20,
                    total_fee REAL NOT NULL DEFAULT 0.0,
                    discount_amount REAL NOT NULL DEFAULT 0.0,
                    net_fee REAL NOT NULL DEFAULT 0.0,
                    paid_amount REAL NOT NULL DEFAULT 0.0,
                    balance_amount REAL NOT NULL DEFAULT 0.0,
                    payment_status TEXT NOT NULL DEFAULT 'UNPAID',
                    note TEXT DEFAULT '',
                    UNIQUE(student_id, term_code),
                    FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS receipts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    receipt_no TEXT UNIQUE NOT NULL,
                    book_no TEXT NOT NULL DEFAULT '7006',
                    receipt_date TEXT NOT NULL,
                    term_code TEXT NOT NULL DEFAULT '',
                    student_id INTEGER,
                    student_code TEXT NOT NULL,
                    snapshot_student_name TEXT NOT NULL,
                    snapshot_education_level TEXT NOT NULL DEFAULT 'ปวช.1',
                    snapshot_class_group TEXT NOT NULL DEFAULT '',
                    snapshot_department TEXT NOT NULL DEFAULT '',
                    snapshot_major TEXT NOT NULL DEFAULT '',
                    subtotal_amount REAL NOT NULL DEFAULT 0.0,
                    discount_amount REAL NOT NULL DEFAULT 0.0,
                    net_total_amount REAL NOT NULL DEFAULT 0.0,
                    amount_text_th TEXT NOT NULL DEFAULT '',
                    payment_method TEXT NOT NULL DEFAULT 'เงินสด (Cash)',
                    payment_ref TEXT DEFAULT '',
                    evidence_path TEXT DEFAULT '',
                    cashier_username TEXT NOT NULL DEFAULT 'admin',
                    cashier_name TEXT NOT NULL DEFAULT 'เจ้าหน้าที่การเงิน',
                    cashier_position TEXT NOT NULL DEFAULT 'ครู',
                    status TEXT NOT NULL DEFAULT 'ISSUED',
                    void_reason TEXT DEFAULT '',
                    voided_at TEXT DEFAULT '',
                    voided_by TEXT DEFAULT '',
                    printed_count INTEGER DEFAULT 1,
                    remark TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS receipt_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    receipt_id INTEGER NOT NULL,
                    line_no INTEGER NOT NULL DEFAULT 1,
                    fee_code TEXT NOT NULL DEFAULT 'CUSTOM',
                    curriculum_name TEXT NOT NULL DEFAULT '',
                    item_name TEXT NOT NULL,
                    quantity REAL NOT NULL DEFAULT 1.0,
                    unit_price REAL NOT NULL DEFAULT 0.0,
                    discount REAL NOT NULL DEFAULT 0.0,
                    line_total REAL NOT NULL DEFAULT 0.0,
                    FOREIGN KEY(receipt_id) REFERENCES receipts(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    role TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    curr_hash TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS course_catalog (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    course_code TEXT UNIQUE NOT NULL,
                    course_name TEXT NOT NULL,
                    theory_hours INTEGER NOT NULL DEFAULT 0,
                    practice_hours INTEGER NOT NULL DEFAULT 2,
                    credits INTEGER NOT NULL DEFAULT 1,
                    major TEXT NOT NULL DEFAULT 'เทคโนโลยีธุรกิจดิจิทัล',
                    class_level TEXT NOT NULL DEFAULT 'ปวช.1',
                    sort_order INTEGER DEFAULT 10
                );

                CREATE TABLE IF NOT EXISTS student_course_registrations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_code TEXT NOT NULL,
                    term_code TEXT NOT NULL DEFAULT '',
                    line_no INTEGER NOT NULL DEFAULT 1,
                    course_code TEXT NOT NULL,
                    course_name TEXT NOT NULL,
                    theory_hours INTEGER NOT NULL DEFAULT 0,
                    practice_hours INTEGER NOT NULL DEFAULT 2,
                    credits INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS course_sets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    set_name TEXT UNIQUE NOT NULL,
                    class_level TEXT NOT NULL DEFAULT '',
                    major TEXT NOT NULL DEFAULT '',
                    academic_year TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS course_set_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    set_id INTEGER NOT NULL,
                    line_no INTEGER NOT NULL DEFAULT 1,
                    course_code TEXT NOT NULL,
                    course_name TEXT NOT NULL,
                    theory_hours INTEGER NOT NULL DEFAULT 0,
                    practice_hours INTEGER NOT NULL DEFAULT 2,
                    credits INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY(set_id) REFERENCES course_sets(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS fee_presets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    preset_code TEXT UNIQUE NOT NULL,
                    preset_name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    curriculum_name TEXT NOT NULL DEFAULT 'ทุกหลักสูตร',
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS fee_preset_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    preset_id INTEGER NOT NULL,
                    line_no INTEGER NOT NULL DEFAULT 1,
                    fee_code TEXT NOT NULL DEFAULT 'CUSTOM',
                    curriculum_name TEXT NOT NULL DEFAULT '',
                    item_name TEXT NOT NULL,
                    quantity REAL NOT NULL DEFAULT 0.0,
                    unit_price REAL NOT NULL DEFAULT 0.0,
                    FOREIGN KEY(preset_id) REFERENCES fee_presets(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_fee_preset_items_preset ON fee_preset_items(preset_id, line_no);

                CREATE INDEX IF NOT EXISTS idx_master_options_cat ON master_options(category, sort_order);
                CREATE INDEX IF NOT EXISTS idx_students_code_name ON students(student_code, full_name, class_group, status);
                CREATE INDEX IF NOT EXISTS idx_students_dept_level ON students(education_level, faculty, major);
                CREATE INDEX IF NOT EXISTS idx_students_status_fee ON students(status, total_fee, paid_amount);
                CREATE INDEX IF NOT EXISTS idx_students_class_code ON students(class_group, student_code);
                CREATE INDEX IF NOT EXISTS idx_students_major_code ON students(major, student_code);
                CREATE INDEX IF NOT EXISTS idx_enrollments_term_stu ON student_enrollments(term_code, student_id);
                CREATE INDEX IF NOT EXISTS idx_enrollments_term_status ON student_enrollments(term_code, payment_status);
                CREATE INDEX IF NOT EXISTS idx_receipts_no_date ON receipts(receipt_no, receipt_date, status);
                CREATE INDEX IF NOT EXISTS idx_receipts_status_amt ON receipts(status, net_total_amount);
                CREATE INDEX IF NOT EXISTS idx_receipts_date_id ON receipts(receipt_date, id DESC);
                CREATE INDEX IF NOT EXISTS idx_receipts_num_no ON receipts(CAST(receipt_no AS INTEGER)) WHERE receipt_no GLOB '[0-9]*';
                CREATE INDEX IF NOT EXISTS idx_receipts_student ON receipts(student_code, term_code);
                CREATE INDEX IF NOT EXISTS idx_receipt_items_rcp ON receipt_items(receipt_id, line_no);
                CREATE INDEX IF NOT EXISTS idx_stu_course_reg ON student_course_registrations(student_code, term_code);
                CREATE INDEX IF NOT EXISTS idx_course_set_items_set ON course_set_items(set_id, line_no);
                """
            )

            # Safe schema migrations for existing SQLite files
            term_cols = [r["name"] for r in conn.execute("PRAGMA table_info(academic_terms)").fetchall()]
            if "academic_year" not in term_cols:
                conn.execute("ALTER TABLE academic_terms ADD COLUMN academic_year TEXT NOT NULL DEFAULT ''")
            if "created_at" not in term_cols:
                conn.execute("ALTER TABLE academic_terms ADD COLUMN created_at TEXT NOT NULL DEFAULT ''")

            stu_cols = [r["name"] for r in conn.execute("PRAGMA table_info(students)").fetchall()]
            if "academic_status" not in stu_cols:
                conn.execute("ALTER TABLE students ADD COLUMN academic_status TEXT NOT NULL DEFAULT 'ACTIVE'")
            if "graduated_year" not in stu_cols:
                conn.execute("ALTER TABLE students ADD COLUMN graduated_year TEXT NOT NULL DEFAULT ''")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_students_academic_status ON students(academic_status, education_level)")

            fee_cols = [r["name"] for r in conn.execute("PRAGMA table_info(fee_catalog)").fetchall()]
            if "curriculum_name" not in fee_cols:
                conn.execute("ALTER TABLE fee_catalog ADD COLUMN curriculum_name TEXT DEFAULT 'หลักสูตรในระบบ-ปวช'")
            if "default_credits" not in fee_cols:
                conn.execute("ALTER TABLE fee_catalog ADD COLUMN default_credits REAL DEFAULT 0.0")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_fee_catalog_curr ON fee_catalog(curriculum_name, is_active)")

            rcp_cols = [r["name"] for r in conn.execute("PRAGMA table_info(receipts)").fetchall()]
            if "cashier_position" not in rcp_cols:
                conn.execute("ALTER TABLE receipts ADD COLUMN cashier_position TEXT DEFAULT 'ครู'")

            item_cols = [r["name"] for r in conn.execute("PRAGMA table_info(receipt_items)").fetchall()]
            if "curriculum_name" not in item_cols:
                conn.execute("ALTER TABLE receipt_items ADD COLUMN curriculum_name TEXT DEFAULT ''")

            conn.commit()

    # ------------------------------------------------------------------
    # Master Dropdown Options (Configurable in Settings)
    # ------------------------------------------------------------------
    def get_options(self, category: str) -> List[str]:
        cat = (category or "").strip().upper()
        cached = self._options_cache.get(cat)
        if cached is not None:
            return list(cached)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT option_value FROM master_options WHERE category = ? ORDER BY sort_order ASC, id ASC",
                (cat,),
            ).fetchall()
            opts = [r["option_value"] for r in rows]

            if cat == "TERM":
                import datetime
                base_year = datetime.datetime.now().year + 543
                standard_terms = []
                for yr in range(base_year - 2, base_year + 5):
                    for sem in ("1", "2", "ฤดูร้อน"):
                        standard_terms.append(f"{sem}/{yr}")
                for t in standard_terms:
                    if t not in opts:
                        opts.append(t)

                def _term_sort_key(t: str):
                    parts = t.split("/")
                    if len(parts) == 2 and parts[1].isdigit():
                        yr = int(parts[1])
                        sem_map = {"1": 1, "2": 2, "ฤดูร้อน": 3}
                        sem = sem_map.get(parts[0], 9)
                        return (yr, sem, t)
                    return (9999, 9, t)

                opts.sort(key=_term_sort_key)

            self._options_cache[cat] = list(opts)
            return list(opts)

    def add_option(self, category: str, value: str, actor: str = "admin", role: str = "ADMIN") -> bool:
        if not SecurityManager.has_permission(role, "settings.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถเพิ่มตัวเลือก Dropdown ของระบบได้")
        val = (value or "").strip()
        cat = (category or "").strip().upper()
        if not cat or not val:
            raise ValueError("กรุณาระบุข้อมูลตัวเลือกที่ต้องการเพิ่ม")
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO master_options (category, option_value) VALUES (?, ?)",
                (cat, val),
            )
            conn.commit()
        self._options_cache.pop(cat, None)
        self.data_version += 1
        self.log_audit(actor, role, "OPTION_ADD", f"{cat}:{val}", f"Added dropdown option '{val}' to {cat}")
        return True

    def update_option(
        self, category: str, old_value: str, new_value: str, actor: str = "admin", role: str = "ADMIN"
    ) -> bool:
        if not SecurityManager.has_permission(role, "settings.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถแก้ไขตัวเลือก Dropdown ของระบบได้")
        old_val = (old_value or "").strip()
        new_val = (new_value or "").strip()
        cat = (category or "").strip().upper()
        if not cat or not new_val:
            raise ValueError("กรุณาระบุข้อมูลตัวเลือกใหม่")
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE master_options SET option_value = ? WHERE category = ? AND option_value = ?",
                (new_val, cat, old_val),
            )
            if cur.rowcount == 0:
                conn.execute(
                    "INSERT OR IGNORE INTO master_options (category, option_value) VALUES (?, ?)",
                    (cat, new_val),
                )
            conn.commit()
        self._options_cache.pop(cat, None)
        self.data_version += 1
        self.log_audit(actor, role, "OPTION_UPDATE", f"{cat}:{new_val}", f"Updated option from '{old_val}' to '{new_val}' in {cat}")
        return True

    def delete_option(self, category: str, value: str, actor: str = "admin", role: str = "ADMIN") -> bool:
        if not SecurityManager.has_permission(role, "settings.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถลบตัวเลือก Dropdown ของระบบได้")
        val = (value or "").strip()
        cat = (category or "").strip().upper()
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM master_options WHERE category = ? AND option_value = ?",
                (cat, val),
            )
            conn.commit()
        self._options_cache.pop(cat, None)
        self.data_version += 1
        self.log_audit(actor, role, "OPTION_DELETE", f"{cat}:{val}", f"Removed dropdown option '{val}' from {cat}")
        return True

    # ------------------------------------------------------------------
    # Audit Log
    # ------------------------------------------------------------------
    def log_audit(self, actor: str, role: str, action: str, target: str, detail: str):
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            row = conn.execute("SELECT curr_hash FROM audit_logs ORDER BY id DESC LIMIT 1").fetchone()
            prev_hash = row["curr_hash"] if row else "GENESIS_0000000000000000"
            raw_payload = f"{timestamp}|{actor}|{role}|{action}|{target}|{detail}|{prev_hash}"
            curr_hash = hashlib.sha256(raw_payload.encode("utf-8")).hexdigest()[:24].upper()
            conn.execute(
                """
                INSERT INTO audit_logs (timestamp, actor, role, action, target, detail, prev_hash, curr_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (timestamp, actor, role, action, target, detail, prev_hash, curr_hash),
            )
            conn.commit()

    def verify_audit_integrity(self) -> Tuple[bool, int, str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM audit_logs ORDER BY id ASC").fetchall()
        expected_prev = "GENESIS_0000000000000000"
        for r in rows:
            if r["prev_hash"] != expected_prev:
                return False, len(rows), f"Chain broken at Audit ID #{r['id']}"
            raw = f"{r['timestamp']}|{r['actor']}|{r['role']}|{r['action']}|{r['target']}|{r['detail']}|{r['prev_hash']}"
            calc_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24].upper()
            if calc_hash != r["curr_hash"]:
                return False, len(rows), f"Hash mismatch at Audit ID #{r['id']}"
            expected_prev = r["curr_hash"]
        return True, len(rows), "OK (ฐานข้อมูลสมบูรณ์ 100%)"

    def get_audit_logs(
        self,
        limit: int = 200,
        search: str = "",
        action_filter: str = "ALL",
        date_from: str = "",
        date_to: str = "",
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        where_clauses: List[str] = []
        params: List[Any] = []

        act = (action_filter or "").strip()
        if act and act.upper() != "ALL" and act != "ทั้งหมด":
            where_clauses.append("action = ?")
            params.append(act)

        df = (date_from or "").strip()
        if df:
            where_clauses.append("substr(timestamp, 1, 10) >= ?")
            params.append(df)

        dt = (date_to or "").strip()
        if dt:
            where_clauses.append("substr(timestamp, 1, 10) <= ?")
            params.append(dt)

        q = (search or "").strip().lower()
        if q:
            where_clauses.append(
                "(INSTR(LOWER(COALESCE(actor, '')), ?) > 0 OR "
                "INSTR(LOWER(COALESCE(role, '')), ?) > 0 OR "
                "INSTR(LOWER(COALESCE(action, '')), ?) > 0 OR "
                "INSTR(LOWER(COALESCE(target, '')), ?) > 0 OR "
                "INSTR(LOWER(COALESCE(detail, '')), ?) > 0)"
            )
            params.extend([q, q, q, q, q])

        sql = "SELECT * FROM audit_logs"
        if where_clauses:
            sql += " WHERE " + " AND ".join(where_clauses)
        sql += " ORDER BY id DESC LIMIT ? OFFSET ?"
        params.extend([max(1, int(limit)), max(0, int(offset))])

        with self._connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
            return [dict(r) for r in rows]

    def get_audit_action_types(self) -> List[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT action FROM audit_logs WHERE action IS NOT NULL AND action != '' ORDER BY action ASC"
            ).fetchall()
            return [r["action"] for r in rows]

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------
    def authenticate(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        u = (username or "").strip()
        if not u or not password:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ? AND active = 1", (u,)
            ).fetchone()
            if not row:
                return None
            if SecurityManager.verify_password(password, row["password_hash"]):
                return dict(row)
            return None

    # ------------------------------------------------------------------
    # Default Seed Data Matching EX Screenshots (วิทยาลัยอาชีวศึกษาสุพรรณบุรี)
    # ------------------------------------------------------------------
    def seed_defaults_if_empty(self):
        curr_be_int = int(get_current_buddhist_year())
        default_term_1 = f"1/{curr_be_int}"
        default_term_2 = f"2/{curr_be_int}"
        with self._connect() as conn:
            opt_cnt = conn.execute("SELECT COUNT(*) as c FROM master_options").fetchone()["c"]
            if opt_cnt == 0:
                default_options = [
                    # 6 หลักสูตรตามภาพ EX (91698_0.jpg)
                    ("CURRICULUM", "หลักสูตรในระบบ-ปวช", 1),
                    ("CURRICULUM", "หลักสูตรในระบบ-ปวส", 2),
                    ("CURRICULUM", "หลักสูตรปริญญาตรี", 3),
                    ("CURRICULUM", "ค่าวัสดุฝึกสำเร็จรูป", 4),
                    ("CURRICULUM", "หลักสูตรระยะสั้น", 5),
                    ("CURRICULUM", "อื่นๆ", 6),
                    # คณะ / ประเภทวิชา
                    ("FACULTY", "บริหารธุรกิจ / พาณิชยกรรม", 1),
                    ("FACULTY", "คหกรรมศาสตร์", 2),
                    ("FACULTY", "ศิลปกรรม", 3),
                    ("FACULTY", "อุตสาหกรรมท่องเที่ยวและการโรงแรม", 4),
                    ("FACULTY", "เทคโนโลยีสารสนเทศและการสื่อสาร", 5),
                    # แผนกวิชา / สาขาวิชา
                    ("DEPARTMENT", "การบัญชี", 1),
                    ("DEPARTMENT", "การตลาด", 2),
                    ("DEPARTMENT", "เทคโนโลยีธุรกิจดิจิทัล / คอมพิวเตอร์ธุรกิจ", 3),
                    ("DEPARTMENT", "การเลขานุการ / การจัดการสำนักงาน", 4),
                    ("DEPARTMENT", "ธุรกิจค้าปลีก", 5),
                    ("DEPARTMENT", "อาหารและโภชนาการ", 6),
                    ("DEPARTMENT", "คหกรรมศาสตร์ทั่วไป", 7),
                    ("DEPARTMENT", "แฟชั่นและสิ่งทอ", 8),
                    ("DEPARTMENT", "คอมพิวเตอร์กราฟิก", 9),
                    ("DEPARTMENT", "วิจิตรศิลป์ / การออกแบบ", 10),
                    ("DEPARTMENT", "การโรงแรม", 11),
                    ("DEPARTMENT", "การท่องเที่ยว", 12),
                    ("DEPARTMENT", "เทคโนโลยีสารสนเทศ", 13),
                    # ชั้นปี / ห้องเรียน
                    ("CLASS_LEVEL", "ปวช.1/1", 1),
                    ("CLASS_LEVEL", "ปวช.1/2", 2),
                    ("CLASS_LEVEL", "ปวช.2/1", 3),
                    ("CLASS_LEVEL", "ปวช.2/2", 4),
                    ("CLASS_LEVEL", "ปวช.3/1", 5),
                    ("CLASS_LEVEL", "ปวส.1/1", 6),
                    ("CLASS_LEVEL", "ปวส.1/2 (ทวิภาคี)", 7),
                    ("CLASS_LEVEL", "ปวส.2/1", 8),
                    ("CLASS_LEVEL", "ปวส.2/2 (ทวิภาคี)", 9),
                    ("CLASS_LEVEL", "ทล.บ.1/1", 10),
                    ("CLASS_LEVEL", "ทล.บ.2/1", 11),
                    # ภาค/ปีการศึกษา (dynamic Buddhist Era year)
                    ("TERM", f"1/{curr_be_int}", 1),
                    ("TERM", f"2/{curr_be_int}", 2),
                    ("TERM", f"ฤดูร้อน/{curr_be_int}", 3),
                    ("TERM", f"1/{curr_be_int + 1}", 4),
                    # ตำแหน่งผู้รับเงิน
                    ("CASHIER_POSITION", "ครู", 1),
                    ("CASHIER_POSITION", "เจ้าหน้าที่การเงิน", 2),
                    ("CASHIER_POSITION", "หัวหน้างานการเงินและบัญชี", 3),
                ]
                conn.executemany(
                    "INSERT OR IGNORE INTO master_options (category, option_value, sort_order) VALUES (?, ?, ?)",
                    default_options,
                )

            user_count = conn.execute("SELECT COUNT(*) as c FROM users").fetchone()["c"]
            if user_count == 0:
                users = [
                    ("admin", SecurityManager.hash_password("admin123"), "นางสาวสุพรรณี ศรีอาชีวะ", "ครู", "ADMIN", "งานการเงิน วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
                    ("finance", SecurityManager.hash_password("fin123"), "คุณกนกวรรณ รับชำระค่าเทอม", "เจ้าหน้าที่การเงิน", "FINANCE", "งานการเงิน วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
                    ("auditor", SecurityManager.hash_password("audit123"), "นายตรวจสอบ ภายใน", "ผู้ตรวจสอบภายใน", "AUDITOR", "งานตรวจสอบภายใน วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
                ]
                conn.executemany(
                    "INSERT INTO users (username, password_hash, full_name, position, role, department) VALUES (?, ?, ?, ?, ?, ?)",
                    users,
                )
            else:
                has_auditor = conn.execute(
                    "SELECT 1 FROM users WHERE username = 'auditor' LIMIT 1"
                ).fetchone()
                if not has_auditor:
                    conn.execute(
                        "INSERT OR IGNORE INTO users (username, password_hash, full_name, position, role, department) VALUES (?, ?, ?, ?, ?, ?)",
                        ("auditor", SecurityManager.hash_password("audit123"), "นายตรวจสอบ ภายใน", "ผู้ตรวจสอบภายใน", "AUDITOR", "งานตรวจสอบภายใน วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
                    )

            # Seed the 25+ Real SPVC Fee Items from EX (91700_0.jpg)
            fee_count = conn.execute("SELECT COUNT(*) as c FROM fee_catalog").fetchone()["c"]
            if fee_count == 0:
                real_spvc_fees = [
                    # (fee_code, curriculum_name, fee_name, calc_type, default_credits, default_price)
                    ("SPVC-01", "หลักสูตรในระบบ-ปวช", "ค่าคู่มือนักเรียนนักศึกษาใหม่", "FIXED", 0, 100.0),
                    ("SPVC-02", "หลักสูตรในระบบ-ปวช", "ค่าวารสารประชาสัมพันธ์", "FIXED", 0, 20.0),
                    ("SPVC-03", "หลักสูตรในระบบ-ปวช", "ค่าบำรุงห้องสมุด", "FIXED", 0, 50.0),
                    ("SPVC-04", "หลักสูตรในระบบ-ปวช", "ค่าบำรุงสุขภาพหรือห้องพยาบาลหรือค่าตรวจโรค", "FIXED", 0, 50.0),
                    ("SPVC-05", "หลักสูตรในระบบ-ปวช", "เงินรายได้สถานศึกษา", "FIXED", 0, 300.0),
                    ("SPVC-06", "หลักสูตรในระบบ-ปวช", "ค่ารักษาสภาพแวดล้อม", "FIXED", 0, 200.0),
                    ("SPVC-07", "หลักสูตรในระบบ-ปวช", "ค่าใช้บริการอินเตอร์เน็ต", "FIXED", 0, 300.0),
                    ("SPVC-08", "หลักสูตรในระบบ-ปวช", "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", "FIXED", 0, 500.0),
                    ("SPVC-09", "หลักสูตรในระบบ-ปวช", "ค่ากีฬานันทนาการ", "FIXED", 0, 100.0),
                    ("SPVC-10", "หลักสูตรในระบบ-ปวช", "ค่าเพิ่มมาตรฐานคุณภาพของสถานศึกษา", "FIXED", 0, 200.0),
                    ("SPVC-11", "หลักสูตรในระบบ-ปวช", "ค่าประกันอุบัติเหตุนักเรียน/นักศึกษา", "FIXED", 0, 250.0),
                    # ปวส.
                    ("SPVC-12", "หลักสูตรในระบบ-ปวส", "ค่าลงทะเบียนรายวิชาปฏิบัติ (หน่วยกิตละ 100)", "PER_CREDIT", 20, 100.0),
                    ("SPVC-13", "หลักสูตรในระบบ-ปวส", "ค่าลงทะเบียนรายวิชาทฤษฎี (หน่วยกิตละ 50)", "PER_CREDIT", 18, 50.0),
                    ("SPVC-14", "หลักสูตรในระบบ-ปวส", "ค่ารักษาสภาพแวดล้อม (ปวส.)", "FIXED", 0, 330.0),
                    ("SPVC-15", "หลักสูตรในระบบ-ปวส", "ค่าใช้บริการอินเตอร์เน็ต (ปวส.)", "FIXED", 0, 300.0),
                    ("SPVC-16", "หลักสูตรในระบบ-ปวส", "เงินรายได้สถานศึกษา (ปวส.)", "FIXED", 0, 300.0),
                    ("SPVC-17", "หลักสูตรในระบบ-ปวส", "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ (ปวส.)", "FIXED", 0, 500.0),
                    ("SPVC-18", "หลักสูตรในระบบ-ปวส", "ค่าบำรุงห้องสมุด (ปวส.)", "FIXED", 0, 50.0),
                    ("SPVC-19", "หลักสูตรในระบบ-ปวส", "ค่าบำรุงสุขภาพหรือห้องพยาบาล (ปวส.)", "FIXED", 0, 50.0),
                    # ปริญญาตรี (ทล.บ.)
                    ("SPVC-20", "หลักสูตรปริญญาตรี", "ค่าหน่วยกิตระดับปริญญาตรี (ทล.บ.)", "PER_CREDIT", 18, 300.0),
                    ("SPVC-21", "หลักสูตรปริญญาตรี", "ค่าธรรมเนียมบำรุงการศึกษาปริญญาตรี", "FIXED", 0, 2500.0),
                    # ค่าวัสดุฝึกสำเร็จรูป
                    ("SPVC-22", "ค่าวัสดุฝึกสำเร็จรูป", "ค่าวัสดุฝึกหรืออุปกรณ์การศึกษา", "FIXED", 0, 20.0),
                    ("SPVC-23", "ค่าวัสดุฝึกสำเร็จรูป", "ค่าชุดฝึกปฏิบัติการวิชาชีพสำเร็จรูป", "FIXED", 0, 450.0),
                    # หลักสูตรระยะสั้น
                    ("SPVC-24", "หลักสูตรระยะสั้น", "ค่าลงทะเบียนเรียนหลักสูตรวิชาชีพระยะสั้น", "FIXED", 0, 300.0),
                    # อื่นๆ (ตามภาพ 91700_0.jpg)
                    ("SPVC-25", "อื่นๆ", "ค่าลงหน่วยกิตรายวิชาทฤษฎีภาคฤดูร้อน", "PER_CREDIT", 3, 250.0),
                    ("SPVC-26", "อื่นๆ", "ค่าลงทะเบียนเรียนรายวิชาปฏิบัติภาคฤดูร้อน", "PER_CREDIT", 3, 300.0),
                    ("SPVC-27", "อื่นๆ", "ค่าปรับในกรณีที่มีการลงทะเบียนรายวิชาช้ากว่ากำหนด", "FIXED", 0, 50.0),
                    ("SPVC-28", "อื่นๆ", "ค่าลงทะเบียนโอนรายวิชาเรียนภาคฤดูร้อน", "FIXED", 0, 150.0),
                    ("SPVC-29", "อื่นๆ", "เรียนซ้ำภาคฤดูร้อน", "FIXED", 0, 250.0),
                    ("SPVC-30", "อื่นๆ", "ค่าลงทะเบียนรายวิชาปรับพื้นฐาน", "FIXED", 0, 50.0),
                    ("SPVC-31", "อื่นๆ", "ค่าสอบเทียบความรู้หรือประสบการณ์", "FIXED", 0, 10.0),
                    ("SPVC-32", "อื่นๆ", "ค่าลงทะเบียนเพื่อรักษาสภาพการเป็นนักเรียน", "FIXED", 0, 100.0),
                    ("SPVC-33", "อื่นๆ", "ค่าคืนสภาพการเป็นนักเรียน", "FIXED", 0, 100.0),
                    ("SPVC-34", "อื่นๆ", "ค่าออกสำเนาระเบียนแสดงผลการเรียน", "FIXED", 0, 20.0),
                    ("SPVC-35", "อื่นๆ", "ค่าคู่มือรับสมัครศึกษาต่อ", "FIXED", 0, 50.0),
                ]
                for idx, (code, curr, name, ctype, cred, price) in enumerate(real_spvc_fees, start=1):
                    conn.execute(
                        """
                        INSERT INTO fee_catalog
                        (fee_code, curriculum_name, fee_name, calc_type, default_credits, default_price, sort_order, is_active)
                        VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                        """,
                        (code, curr, name, ctype, cred, price, idx),
                    )

            stu_count = conn.execute("SELECT COUNT(*) as c FROM students").fetchone()["c"]
            if stu_count == 0:
                students = [
                    ("692020101", "นายธนภัทร ศรีสุพรรณ", "1729900123456", "ปวช.1", "ปวช.1/1", "บริหารธุรกิจ / พาณิชยกรรม", "การบัญชี", 1, "เรียนฟรี 15 ปี (ปวช.)", 18, 950.0, 950.0, "PAID", "081-234-5678"),
                    ("692020102", "นางสาวพิมชนก วงศ์สุวรรณ", "1729900234567", "ปวช.1", "ปวช.1/1", "บริหารธุรกิจ / พาณิชยกรรม", "การบัญชี", 1, "เรียนฟรี 15 ปี (ปวช.)", 18, 950.0, 0.0, "UNPAID", "089-876-5432"),
                    ("692020103", "นางสาวกมลชนก สุพรรณภูมิ", "1729900234599", "ปวช.1", "ปวช.1/1", "บริหารธุรกิจ / พาณิชยกรรม", "การบัญชี", 1, "เรียนฟรี 15 ปี (ปวช.)", 18, 950.0, 0.0, "UNPAID", "089-111-2233"),
                    ("692090101", "นายกิตติพงศ์ เจริญยิ่ง", "1729900345678", "ปวช.2", "ปวช.2/1", "ศิลปกรรม", "คอมพิวเตอร์กราฟิก", 2, "ปกติ (Regular)", 20, 1570.0, 0.0, "UNPAID", "082-345-6789"),
                    ("693020101", "นางสาวชนากานต์ อัศวเดช", "1729900456789", "ปวส.1", "ปวส.1/1", "บริหารธุรกิจ / พาณิชยกรรม", "การบัญชี", 1, "ปกติ (Regular)", 20, 3230.0, 3230.0, "PAID", "086-112-3344"),
                    ("693020201", "นายณัฐวุฒิ ทองคำแท้", "1729900567890", "ปวส.1", "ปวส.1/2 (ทวิภาคี)", "บริหารธุรกิจ / พาณิชยกรรม", "การตลาด", 1, "ทวิภาคี (Dual Vocational)", 19, 2850.0, 0.0, "UNPAID", "084-556-7788"),
                    ("693040101", "นางสาวอริสรา ใจสว่าง", "1729900678901", "ปวส.2", "ปวส.2/1", "คหกรรมศาสตร์", "อาหารและโภชนาการ", 2, "กยศ. (Student Loan)", 21, 3450.0, 0.0, "UNPAID", "085-667-8899"),
                ]
                conn.executemany(
                    """
                    INSERT INTO students
                    (student_code, full_name, citizen_id, education_level, class_group, faculty, major, year_level, scholarship_type, registered_credits, total_fee, paid_amount, status, phone)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    students,
                )

            rcp_count = conn.execute("SELECT COUNT(*) as c FROM receipts").fetchone()["c"]
            if rcp_count == 0:
                today_iso = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                sample_rcp = [
                    (
                        "700605433", "7006", today_iso, default_term_1, 1, "692020101",
                        "นายธนภัทร ศรีสุพรรณ", "ปวช.1", "ปวช.1/1", "บริหารธุรกิจ / พาณิชยกรรม", "การบัญชี",
                        950.0, 0.0, 950.0, thai_baht_text(950.0),
                        "เงินสด (Cash)", "", "", "admin", "นางสาวสุพรรณี ศรีอาชีวะ", "ครู", "ISSUED", "",
                        [
                            (1, "SPVC-01", "หลักสูตรในระบบ-ปวช", "ค่าคู่มือนักเรียนนักศึกษาใหม่", 0, 100.0, 0.0, 100.0),
                            (2, "SPVC-03", "หลักสูตรในระบบ-ปวช", "ค่าบำรุงห้องสมุด", 0, 50.0, 0.0, 50.0),
                            (3, "SPVC-05", "หลักสูตรในระบบ-ปวช", "เงินรายได้สถานศึกษา", 0, 300.0, 0.0, 300.0),
                            (4, "SPVC-06", "หลักสูตรในระบบ-ปวช", "ค่ารักษาสภาพแวดล้อม", 0, 200.0, 0.0, 200.0),
                            (5, "SPVC-07", "หลักสูตรในระบบ-ปวช", "ค่าใช้บริการอินเตอร์เน็ต", 0, 300.0, 0.0, 300.0),
                        ],
                    ),
                ]
                for (
                    r_no, b_no, r_date, t_code, s_id, s_code, s_name, s_lvl, s_cls, s_fac, s_maj,
                    sub_amt, disc_amt, net_amt, txt_th, p_method, p_ref, ev_p, c_user, c_name, c_pos, st, rem, items
                ) in sample_rcp:
                    cur = conn.execute(
                        """
                        INSERT INTO receipts
                        (receipt_no, book_no, receipt_date, term_code, student_id, student_code,
                         snapshot_student_name, snapshot_education_level, snapshot_class_group, snapshot_department, snapshot_major,
                         subtotal_amount, discount_amount, net_total_amount, amount_text_th,
                         payment_method, payment_ref, evidence_path, cashier_username, cashier_name, cashier_position, status, remark)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            r_no, b_no, r_date, t_code, s_id, s_code, s_name, s_lvl, s_cls, s_fac, s_maj,
                            sub_amt, disc_amt, net_amt, txt_th, p_method, p_ref, ev_p, c_user, c_name, c_pos, st, rem
                        ),
                    )
                    rcp_id = cur.lastrowid
                    for ln, f_code, curr_n, i_name, qty, u_price, disc, l_tot in items:
                        conn.execute(
                            """
                            INSERT INTO receipt_items
                            (receipt_id, line_no, fee_code, curriculum_name, item_name, quantity, unit_price, discount, line_total)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (rcp_id, ln, f_code, curr_n, i_name, qty, u_price, disc, l_tot),
                        )

            # Ensure EXofBill reference data (69219100049 / Receipt 700605308) exists
            conn.executemany(
                "INSERT OR IGNORE INTO master_options (category, option_value, sort_order) VALUES (?, ?, ?)",
                [
                    ("FACULTY", "พาณิชยกรรม/บริหารธุรกิจ", 1),
                    ("DEPARTMENT", "เทคโนโลยีธุรกิจดิจิทัล", 2),
                    ("CLASS_LEVEL", "ปวช.1", 0),
                ],
            )
            ex_stu = conn.execute("SELECT id FROM students WHERE student_code = '69219100049'").fetchone()
            if not ex_stu:
                cur_s = conn.execute(
                    """
                    INSERT INTO students
                    (student_code, full_name, citizen_id, education_level, class_group, faculty, major, year_level, scholarship_type, registered_credits, total_fee, paid_amount, status, phone)
                    VALUES ('69219100049', 'นางสาวปรันดา เจียศิริพันธ์', '1729900999999', 'ปวช.1', 'ปวช.1', 'พาณิชยกรรม/บริหารธุรกิจ', 'เทคโนโลยีธุรกิจดิจิทัล', 1, 'เรียนฟรี 15 ปี (ปวช.)', 19, 1130.0, 1130.0, 'PAID', '')
                    """
                )
                ex_stu_id = cur_s.lastrowid
            else:
                ex_stu_id = ex_stu["id"]

            ex_rcp = conn.execute("SELECT id FROM receipts WHERE receipt_no = '700605308'").fetchone()
            if not ex_rcp:
                cur_r = conn.execute(
                    """
                    INSERT INTO receipts
                    (receipt_no, book_no, receipt_date, term_code, student_id, student_code,
                     snapshot_student_name, snapshot_education_level, snapshot_class_group, snapshot_department, snapshot_major,
                     subtotal_amount, discount_amount, net_total_amount, amount_text_th,
                     payment_method, payment_ref, evidence_path, cashier_username, cashier_name, cashier_position, status, remark)
                    VALUES ('700605308', '7006', '2026-10-30', ?, ?, '69219100049',
                            'นางสาวปรันดา เจียศิริพันธ์', 'ปวช.1', 'ปวช.1', 'พาณิชยกรรม/บริหารธุรกิจ', 'เทคโนโลยีธุรกิจดิจิทัล',
                            1130.0, 0.0, 1130.0, ?, 'เงินสด (Cash)', '', '', 'admin', 'นางสาวสุพรรณี ศรีอาชีวะ', 'ครู', 'ISSUED', '')
                    """,
                    (default_term_2, ex_stu_id, thai_baht_text(1130.0)),
                )
                ex_rcp_id = cur_r.lastrowid
                ex_items = [
                    (1, "SPVC-06", "หลักสูตรในระบบ-ปวช", "ค่ารักษาสภาพแวดล้อม", 1.0, 330.0, 0.0, 330.0),
                    (2, "SPVC-07", "หลักสูตรในระบบ-ปวช", "ค่าใช้บริการอินเตอร์เน็ต", 1.0, 300.0, 0.0, 300.0),
                    (3, "SPVC-08", "หลักสูตรในระบบ-ปวช", "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", 1.0, 500.0, 0.0, 500.0),
                ]
                conn.executemany(
                    """
                    INSERT INTO receipt_items
                    (receipt_id, line_no, fee_code, curriculum_name, item_name, quantity, unit_price, discount, line_total)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [(ex_rcp_id, *it) for it in ex_items],
                )

            # Seed the 11 Official Courses from EXofBill (อศท.28)
            ex_courses = [
                ("20000-1102", "ภาษาไทยเพื่ออาชีพ", 0, 2, 1, "เทคโนโลยีธุรกิจดิจิทัล", "ปวช.1", 1),
                ("20000-1203", "การฟังและการพูดภาษาอังกฤษ", 0, 2, 1, "เทคโนโลยีธุรกิจดิจิทัล", "ปวช.1", 2),
                ("20000-1222", "ภาษาจีนเพื่อการสื่อสารในชีวิตประจำวัน", 0, 2, 1, "เทคโนโลยีธุรกิจดิจิทัล", "ปวช.1", 3),
                ("20000-1501", "หน้าที่พลเมืองและศีลธรรม", 2, 0, 2, "เทคโนโลยีธุรกิจดิจิทัล", "ปวช.1", 4),
                ("20001-1003", "ธุรกิจเบื้องต้น", 1, 2, 2, "เทคโนโลยีธุรกิจดิจิทัล", "ปวช.1", 5),
                ("20001-1005", "การใช้เทคโนโลยีดิจิทัลเพื่ออาชีพ", 2, 2, 3, "เทคโนโลยีธุรกิจดิจิทัล", "ปวช.1", 6),
                ("21910-2004", "โปรแกรมประมวลผลคำ", 1, 2, 2, "เทคโนโลยีธุรกิจดิจิทัล", "ปวช.1", 7),
                ("21910-2005", "โปรแกรมตารางคำนวณ", 1, 2, 2, "เทคโนโลยีธุรกิจดิจิทัล", "ปวช.1", 8),
                ("21910-2006", "โปรแกรมนำเสนอ", 2, 2, 3, "เทคโนโลยีธุรกิจดิจิทัล", "ปวช.1", 9),
                ("21910-2009", "คณิตศาสตร์คอมพิวเตอร์", 1, 2, 2, "เทคโนโลยีธุรกิจดิจิทัล", "ปวช.1", 10),
                ("20000-2002", "กิจกรรมลูกเสือวิสามัญ 2", 0, 2, 0, "เทคโนโลยีธุรกิจดิจิทัล", "ปวช.1", 11),
            ]
            conn.executemany(
                """
                INSERT OR IGNORE INTO course_catalog
                (course_code, course_name, theory_hours, practice_hours, credits, major, class_level, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ex_courses,
            )

            reg_cnt = conn.execute(
                "SELECT COUNT(*) as c FROM student_course_registrations WHERE student_code = '69219100049'"
            ).fetchone()["c"]
            if reg_cnt == 0:
                for ln_idx, (ccode, cname, th, pr, cr, _mj, _cl, _so) in enumerate(ex_courses, start=1):
                    conn.execute(
                        """
                        INSERT INTO student_course_registrations
                        (student_code, term_code, line_no, course_code, course_name, theory_hours, practice_hours, credits)
                        VALUES ('69219100049', ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (default_term_2, ln_idx, ccode, cname, th, pr, cr),
                    )

            # Seed reusable Course Sets (กลุ่ม/ชุดรายวิชาสำหรับใช้ซ้ำทั้งห้อง) if empty
            set_cnt = conn.execute("SELECT COUNT(*) as c FROM course_sets").fetchone()["c"]
            if set_cnt == 0:
                now_ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                byear_str = str(curr_be_int)
                default_sets = [
                    (
                        f"ปวช.1 เทคโนโลยีธุรกิจดิจิทัล ปี {byear_str}",
                        "ปวช.1",
                        "เทคโนโลยีธุรกิจดิจิทัล",
                        byear_str,
                        "ชุดรายวิชามาตรฐานหลักสูตรต้นฉบับ 11 วิชา (19 หน่วยกิต)",
                        [(c[0], c[1], c[2], c[3], c[4]) for c in ex_courses],
                    ),
                    (
                        f"ปวช.1 คอมพิวเตอร์โปรแกรมเมอร์ ปี {byear_str}",
                        "ปวช.1",
                        "เทคโนโลยีสารสนเทศ",
                        byear_str,
                        "ชุดรายวิชาพื้นฐานและคอมพิวเตอร์สำหรับสาขาคอมพิวเตอร์โปรแกรมเมอร์",
                        [
                            ("20000-1102", "ภาษาไทยเพื่ออาชีพ", 0, 2, 1),
                            ("20000-1203", "การฟังและการพูดภาษาอังกฤษ", 0, 2, 1),
                            ("20000-1501", "หน้าที่พลเมืองและศีลธรรม", 2, 0, 2),
                            ("20001-1005", "การใช้เทคโนโลยีดิจิทัลเพื่ออาชีพ", 2, 2, 3),
                            ("21910-2009", "คณิตศาสตร์คอมพิวเตอร์", 1, 2, 2),
                            ("21910-2004", "โปรแกรมประมวลผลคำ", 1, 2, 2),
                            ("21910-2005", "โปรแกรมตารางคำนวณ", 1, 2, 2),
                            ("20000-2002", "กิจกรรมลูกเสือวิสามัญ 2", 0, 2, 0),
                        ],
                    ),
                ]
                for s_name, s_cls, s_maj, s_yr, s_desc, s_items in default_sets:
                    cur_set = conn.execute(
                        """
                        INSERT OR IGNORE INTO course_sets (set_name, class_level, major, academic_year, description, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (s_name, s_cls, s_maj, s_yr, s_desc, now_ts),
                    )
                    if cur_set.lastrowid:
                        sid = int(cur_set.lastrowid)
                        conn.executemany(
                            """
                            INSERT INTO course_set_items
                            (set_id, line_no, course_code, course_name, theory_hours, practice_hours, credits)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            [(sid, idx, it[0], it[1], it[2], it[3], it[4]) for idx, it in enumerate(s_items, start=1)],
                        )

            # Seed editable 1-click Fee Presets (ชุดรายการค่าธรรมเนียมสำเร็จรูป) if empty
            preset_cnt = conn.execute("SELECT COUNT(*) as c FROM fee_presets").fetchone()["c"]
            if preset_cnt == 0:
                now_ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                default_presets = [
                    (
                        "VC1",
                        "ชุด ปวช. มาตรฐาน",
                        "ค่าธรรมเนียมพื้นฐานระดับ ปวช. (เรียนฟรี 15 ปี เก็บเฉพาะค่าสนับสนุน)",
                        "หลักสูตรในระบบ-ปวช",
                        1,
                        [
                            ("SPVC-06", "หลักสูตรในระบบ-ปวช", "ค่ารักษาสภาพแวดล้อม", 0.0, 330.0),
                            ("SPVC-07", "หลักสูตรในระบบ-ปวช", "ค่าใช้บริการอินเตอร์เน็ต", 0.0, 300.0),
                            ("SPVC-08", "หลักสูตรในระบบ-ปวช", "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", 0.0, 500.0),
                        ],
                    ),
                    (
                        "HVC1",
                        "ชุด ปวส. มาตรฐาน",
                        "ค่าบำรุงการศึกษาและค่าสนับสนุนพื้นฐานระดับ ปวส. (เพิ่มหน่วยกิตได้ภายหลัง)",
                        "หลักสูตรในระบบ-ปวส",
                        2,
                        [
                            ("MAINT", "หลักสูตรในระบบ-ปวส", "ค่าบำรุงการศึกษา", 0.0, 650.0),
                            ("NET_HVC", "หลักสูตรในระบบ-ปวส", "ค่าบริการอินเตอร์เน็ตและเทคโนโลยี", 0.0, 400.0),
                            ("SPEC_TCH", "หลักสูตรในระบบ-ปวส", "ค่าจ้างครูผู้เชี่ยวชาญเฉพาะทาง", 0.0, 500.0),
                        ],
                    ),
                    (
                        "WORKSHOP",
                        "ชุดค่าวัสดุฝึก",
                        "ค่าวัสดุฝึกสำเร็จรูปและอุปกรณ์ภาคปฏิบัติ",
                        "ค่าวัสดุฝึกสำเร็จรูป",
                        3,
                        [
                            ("MAT", "ค่าวัสดุฝึกสำเร็จรูป", "ค่าวัสดุฝึกสำเร็จรูปและอุปกรณ์ภาคปฏิบัติ", 1.0, 600.0),
                        ],
                    ),
                ]
                for p_code, p_name, p_desc, p_curr, p_ord, p_items in default_presets:
                    cur_p = conn.execute(
                        """
                        INSERT OR IGNORE INTO fee_presets
                        (preset_code, preset_name, description, curriculum_name, sort_order, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (p_code, p_name, p_desc, p_curr, p_ord, now_ts),
                    )
                    if cur_p.lastrowid:
                        pid = int(cur_p.lastrowid)
                        conn.executemany(
                            """
                            INSERT INTO fee_preset_items
                            (preset_id, line_no, fee_code, curriculum_name, item_name, quantity, unit_price)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            [(pid, idx, it[0], it[1], it[2], it[3], it[4]) for idx, it in enumerate(p_items, start=1)],
                        )
            conn.commit()

        with self._connect() as conn:
            a_count = conn.execute("SELECT COUNT(*) as c FROM audit_logs").fetchone()["c"]
        if a_count == 0:
            self.log_audit("SYSTEM", "SYSTEM", "SYSTEM_INIT", "DATABASE", "Initialized SPVC Smart Receipt Database.")

    # ------------------------------------------------------------------
    # Academic Terms & Per-Term Student Enrollments
    # ------------------------------------------------------------------
    def _get_active_term_code_conn(self, conn: sqlite3.Connection) -> str:
        row = conn.execute(
            "SELECT term_code FROM academic_terms WHERE is_current = 1 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if row and str(row["term_code"] or "").strip():
            return str(row["term_code"]).strip()
        any_row = conn.execute("SELECT term_code FROM academic_terms ORDER BY id DESC LIMIT 1").fetchone()
        if any_row and str(any_row["term_code"] or "").strip():
            return str(any_row["term_code"]).strip()
        return get_default_term(1)

    def _ensure_term_exists_conn(
        self,
        conn: sqlite3.Connection,
        term_code: str,
        is_current: int = 0,
        term_name: Optional[str] = None,
        academic_year: Optional[str] = None,
    ) -> str:
        clean_term = (term_code or "").strip() or get_default_term(1)
        eff_year = (str(academic_year).strip() if academic_year else "") or extract_academic_year_from_term(clean_term)
        eff_name = (term_name or "").strip() or f"ภาคเรียนที่ {clean_term}"
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        existing = conn.execute("SELECT id, is_current FROM academic_terms WHERE term_code = ?", (clean_term,)).fetchone()
        if not existing:
            conn.execute(
                """
                INSERT INTO academic_terms (term_code, term_name, academic_year, is_current, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_term, eff_name, eff_year, int(is_current), now_str),
            )
        else:
            if is_current:
                conn.execute(
                    "UPDATE academic_terms SET is_current = 1, term_name = COALESCE(NULLIF(?, ''), term_name), academic_year = COALESCE(NULLIF(?, ''), academic_year) WHERE term_code = ?",
                    (eff_name if term_name else "", eff_year, clean_term),
                )
        conn.execute(
            "INSERT OR IGNORE INTO master_options (category, option_value) VALUES ('TERM', ?)",
            (clean_term,),
        )
        return clean_term

    def _ensure_enrollment_conn(
        self,
        conn: sqlite3.Connection,
        stu_row: Any,
        term_code: str,
        initial_paid: Optional[float] = None,
        default_fee: Optional[float] = None,
    ) -> sqlite3.Row:
        s_id = int(stu_row["id"])
        existing = conn.execute(
            "SELECT * FROM student_enrollments WHERE student_id = ? AND term_code = ?",
            (s_id, term_code),
        ).fetchone()
        if existing:
            return existing

        fee = round(float(default_fee if default_fee is not None else (stu_row["total_fee"] or 0.0)), 2)
        paid = round(float(initial_paid if initial_paid is not None else 0.0), 2)
        bal = max(0.0, round(fee - paid, 2))
        p_status = _compute_payment_status(paid, fee)
        credits = int(stu_row["registered_credits"] or 20)

        conn.execute(
            """
            INSERT OR IGNORE INTO student_enrollments
            (student_id, term_code, registered_credits, total_fee, discount_amount, net_fee, paid_amount, balance_amount, payment_status, note)
            VALUES (?, ?, ?, ?, 0.0, ?, ?, ?, ?, '')
            """,
            (s_id, term_code, credits, fee, fee, paid, bal, p_status),
        )
        return conn.execute(
            "SELECT * FROM student_enrollments WHERE student_id = ? AND term_code = ?",
            (s_id, term_code),
        ).fetchone()

    def _sync_students_mirror_conn(self, conn: sqlite3.Connection, active_term: str, update_total_fee: bool = False) -> None:
        """Keep legacy students.paid_amount / students.status synced to the active term's student_enrollments."""
        rows = conn.execute(
            """
            SELECT se.student_id, se.total_fee, se.paid_amount, se.payment_status
            FROM student_enrollments se
            INNER JOIN students s ON s.id = se.student_id
            WHERE se.term_code = ? AND COALESCE(s.academic_status, 'ACTIVE') = 'ACTIVE'
            """,
            (active_term,),
        ).fetchall()
        if update_total_fee:
            conn.executemany(
                "UPDATE students SET total_fee = ?, paid_amount = ?, status = ? WHERE id = ?",
                [(float(r["total_fee"] or 0.0), float(r["paid_amount"] or 0.0), str(r["payment_status"] or "UNPAID"), int(r["student_id"])) for r in rows],
            )
        else:
            conn.executemany(
                "UPDATE students SET paid_amount = ?, status = ? WHERE id = ?",
                [(float(r["paid_amount"] or 0.0), str(r["payment_status"] or "UNPAID"), int(r["student_id"])) for r in rows],
            )

    def _ensure_academic_terms_and_enrollments_conn(self, conn: sqlite3.Connection) -> str:
        """
        Idempotently ensures:
        1. At least one active academic_terms row exists (is_current = 1).
        2. Any term_code referenced by historical receipts exists in academic_terms.
        3. All active students have a student_enrollments row for the active term (backfilling existing
           students.paid_amount / students.status without losing any payment history).
        4. Any historical receipts for non-active terms are reflected in student_enrollments if missing.
        """
        cur_row = conn.execute(
            "SELECT term_code FROM academic_terms WHERE is_current = 1 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if cur_row and str(cur_row["term_code"] or "").strip():
            active_term = str(cur_row["term_code"]).strip()
        else:
            any_row = conn.execute("SELECT id, term_code FROM academic_terms ORDER BY id DESC LIMIT 1").fetchone()
            if any_row and str(any_row["term_code"] or "").strip():
                active_term = str(any_row["term_code"]).strip()
                conn.execute("UPDATE academic_terms SET is_current = 1 WHERE id = ?", (any_row["id"],))
            else:
                active_term = get_default_term(1)
                self._ensure_term_exists_conn(conn, active_term, is_current=1)

        # Ensure all distinct receipt term_codes exist in academic_terms
        rcp_terms = conn.execute(
            "SELECT DISTINCT term_code FROM receipts WHERE term_code IS NOT NULL AND TRIM(term_code) != ''"
        ).fetchall()
        for rt in rcp_terms:
            tc = str(rt["term_code"]).strip()
            if tc:
                self._ensure_term_exists_conn(conn, tc, is_current=1 if tc == active_term else 0)

        # Backfill active term enrollments for active students missing a row (preserving students.paid_amount/status)
        missing_students = conn.execute(
            """
            SELECT s.*
            FROM students s
            LEFT JOIN student_enrollments se
              ON se.student_id = s.id AND se.term_code = ?
            WHERE se.id IS NULL AND COALESCE(s.academic_status, 'ACTIVE') = 'ACTIVE'
            """,
            (active_term,),
        ).fetchall()
        for stu in missing_students:
            fee = round(float(stu["total_fee"] or 0.0), 2)
            paid = round(float(stu["paid_amount"] or 0.0), 2)
            bal = max(0.0, round(fee - paid, 2))
            p_status = str(stu["status"] or "").strip().upper()
            if p_status not in ("PAID", "PARTIAL", "UNPAID"):
                p_status = _compute_payment_status(paid, fee)
            conn.execute(
                """
                INSERT OR IGNORE INTO student_enrollments
                (student_id, term_code, registered_credits, total_fee, discount_amount, net_fee, paid_amount, balance_amount, payment_status, note)
                VALUES (?, ?, ?, ?, 0.0, ?, ?, ?, ?, '')
                """,
                (int(stu["id"]), active_term, int(stu["registered_credits"] or 20), fee, fee, paid, bal, p_status),
            )

        # Backfill non-active term enrollments for students who already have receipts in those terms
        other_term_sums = conn.execute(
            """
            SELECT r.student_id, r.term_code,
                   COALESCE(SUM(CASE WHEN r.status = 'ISSUED' THEN r.net_total_amount ELSE 0.0 END), 0.0) AS paid_sum,
                   s.total_fee, s.registered_credits
            FROM receipts r
            INNER JOIN students s ON s.id = r.student_id
            LEFT JOIN student_enrollments se
              ON se.student_id = r.student_id AND se.term_code = r.term_code
            WHERE r.student_id IS NOT NULL
              AND r.term_code IS NOT NULL
              AND TRIM(r.term_code) != ''
              AND r.term_code != ?
              AND se.id IS NULL
            GROUP BY r.student_id, r.term_code
            """,
            (active_term,),
        ).fetchall()
        for row in other_term_sums:
            fee = round(float(row["total_fee"] or 0.0), 2)
            paid = round(float(row["paid_sum"] or 0.0), 2)
            bal = max(0.0, round(fee - paid, 2))
            p_status = _compute_payment_status(paid, fee)
            conn.execute(
                """
                INSERT OR IGNORE INTO student_enrollments
                (student_id, term_code, registered_credits, total_fee, discount_amount, net_fee, paid_amount, balance_amount, payment_status, note)
                VALUES (?, ?, ?, ?, 0.0, ?, ?, ?, ?, '')
                """,
                (int(row["student_id"]), str(row["term_code"]).strip(), int(row["registered_credits"] or 20), fee, fee, paid, bal, p_status),
            )

        return active_term

    def _ensure_academic_terms_and_enrollments(self) -> str:
        with self._connect() as conn:
            active_term = self._ensure_academic_terms_and_enrollments_conn(conn)
            conn.commit()
        return active_term

    def get_active_term_code(self) -> str:
        with self._connect() as conn:
            return self._get_active_term_code_conn(conn)

    def get_active_term(self) -> Dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM academic_terms WHERE is_current = 1 ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not row:
                active_code = self._ensure_academic_terms_and_enrollments_conn(conn)
                conn.commit()
                row = conn.execute(
                    "SELECT * FROM academic_terms WHERE term_code = ? LIMIT 1", (active_code,)
                ).fetchone()
            d = dict(row)
            if not d.get("academic_year"):
                d["academic_year"] = extract_academic_year_from_term(d.get("term_code", ""))
            return d

    def list_academic_terms(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    t.id,
                    t.term_code,
                    t.term_name,
                    t.academic_year,
                    t.is_current,
                    t.created_at,
                    COUNT(se.id) AS enrolled_count,
                    COALESCE(SUM(CASE WHEN se.payment_status = 'PAID' THEN 1 ELSE 0 END), 0) AS paid_count,
                    COALESCE(SUM(CASE WHEN se.payment_status = 'PARTIAL' THEN 1 ELSE 0 END), 0) AS partial_count,
                    COALESCE(SUM(CASE WHEN se.payment_status = 'UNPAID' THEN 1 ELSE 0 END), 0) AS unpaid_count
                FROM academic_terms t
                LEFT JOIN student_enrollments se ON se.term_code = t.term_code
                GROUP BY t.id, t.term_code, t.term_name, t.academic_year, t.is_current, t.created_at
                ORDER BY t.is_current DESC, t.id DESC
                """
            ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                if not d.get("academic_year"):
                    d["academic_year"] = extract_academic_year_from_term(d.get("term_code", ""))
                result.append(d)
            return result

    def open_new_academic_term(
        self,
        term_code: str,
        academic_year: Optional[str] = None,
        default_fee: Optional[float] = None,
        term_name: Optional[str] = None,
        actor: str = "admin",
        role: str = "ADMIN",
    ) -> Dict[str, Any]:
        """
        Opens and activates a new academic term atomically:
        - Preserves all past terms' student_enrollments and receipts untouched.
        - Inserts/activates the academic_terms row (is_current = 1) and adds TERM dropdown option.
        - Creates fresh UNPAID (paid_amount = 0) student_enrollments for all ACTIVE (non-graduated) students
          who do not already have an enrollment for this term.
        - Syncs legacy students.paid_amount / students.status mirrors to the newly active term.
        """
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถเปิดภาคเรียนใหม่ได้")
        clean_term = (term_code or "").strip()
        if not clean_term:
            raise ValueError("กรุณาระบุภาคเรียนที่ต้องการเปิดใหม่ (เช่น 2/2569 หรือ 1/2570)")

        eff_year = (str(academic_year).strip() if academic_year else "") or extract_academic_year_from_term(clean_term)
        eff_name = (term_name or "").strip() or f"ภาคเรียนที่ {clean_term}"
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        created_count = 0
        existing_count = 0
        active_count = 0
        skipped_graduated = 0

        with self._connect() as conn:
            conn.execute("BEGIN TRANSACTION;")
            try:
                previous_term = self._ensure_academic_terms_and_enrollments_conn(conn)

                conn.execute("UPDATE academic_terms SET is_current = 0")
                existing_term = conn.execute(
                    "SELECT id FROM academic_terms WHERE term_code = ?", (clean_term,)
                ).fetchone()
                if existing_term:
                    conn.execute(
                        """
                        UPDATE academic_terms
                        SET term_name = ?, academic_year = ?, is_current = 1
                        WHERE term_code = ?
                        """,
                        (eff_name, eff_year, clean_term),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO academic_terms (term_code, term_name, academic_year, is_current, created_at)
                        VALUES (?, ?, ?, 1, ?)
                        """,
                        (clean_term, eff_name, eff_year, now_str),
                    )

                conn.execute(
                    "INSERT OR IGNORE INTO master_options (category, option_value) VALUES ('TERM', ?)",
                    (clean_term,),
                )

                skipped_graduated = int(
                    conn.execute(
                        "SELECT COUNT(*) AS c FROM students WHERE COALESCE(academic_status, 'ACTIVE') != 'ACTIVE'"
                    ).fetchone()["c"]
                    or 0
                )

                active_students = conn.execute(
                    "SELECT * FROM students WHERE COALESCE(academic_status, 'ACTIVE') = 'ACTIVE'"
                ).fetchall()
                active_count = len(active_students)

                for stu in active_students:
                    existing_enr = conn.execute(
                        "SELECT id FROM student_enrollments WHERE student_id = ? AND term_code = ?",
                        (int(stu["id"]), clean_term),
                    ).fetchone()
                    if existing_enr:
                        existing_count += 1
                    else:
                        fee = round(float(default_fee if default_fee is not None else (stu["total_fee"] or 0.0)), 2)
                        p_status = _compute_payment_status(0.0, fee)
                        bal = max(0.0, fee)
                        conn.execute(
                            """
                            INSERT INTO student_enrollments
                            (student_id, term_code, registered_credits, total_fee, discount_amount, net_fee, paid_amount, balance_amount, payment_status, note)
                            VALUES (?, ?, ?, ?, 0.0, ?, 0.0, ?, ?, '')
                            """,
                            (int(stu["id"]), clean_term, int(stu["registered_credits"] or 20), fee, fee, bal, p_status),
                        )
                        created_count += 1

                self._sync_students_mirror_conn(conn, clean_term, update_total_fee=(default_fee is not None))
                conn.commit()
            except Exception:
                conn.rollback()
                raise

        self._options_cache.pop("TERM", None)
        self.data_version += 1
        self.log_audit(
            actor,
            role,
            "TERM_OPENED",
            clean_term,
            f"Opened academic term {clean_term} (year {eff_year}): {created_count} new UNPAID enrollments, {existing_count} preserved, {skipped_graduated} graduated skipped.",
        )

        return {
            "term_code": clean_term,
            "term_name": eff_name,
            "academic_year": eff_year,
            "previous_term": previous_term,
            "created_enrollments": created_count,
            "existing_enrollments": existing_count,
            "active_students": active_count,
            "skipped_graduated": skipped_graduated,
        }

    def switch_active_term(
        self,
        term_code: str,
        create_if_missing: bool = True,
        actor: str = "admin",
        role: str = "ADMIN",
    ) -> Dict[str, Any]:
        """Switches the active term and syncs students.paid_amount / students.status to that term's enrollment state."""
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถเปลี่ยนภาคเรียนปัจจุบันได้")
        clean_term = (term_code or "").strip()
        if not clean_term:
            raise ValueError("กรุณาระบุภาคเรียนที่ต้องการเปลี่ยน")

        if create_if_missing:
            return self.open_new_academic_term(term_code=clean_term, actor=actor, role=role)

        with self._connect() as conn:
            row = conn.execute("SELECT * FROM academic_terms WHERE term_code = ?", (clean_term,)).fetchone()
            if not row:
                raise ValueError(f"ไม่พบภาคเรียน '{clean_term}' ในระบบ")
            previous_term = self._get_active_term_code_conn(conn)
            conn.execute("UPDATE academic_terms SET is_current = 0")
            conn.execute("UPDATE academic_terms SET is_current = 1 WHERE term_code = ?", (clean_term,))
            self._sync_students_mirror_conn(conn, clean_term, update_total_fee=False)
            conn.commit()
            eff_name = str(row["term_name"] or f"ภาคเรียนที่ {clean_term}")
            eff_year = str(row["academic_year"] or extract_academic_year_from_term(clean_term))

        self.data_version += 1
        self.log_audit(actor, role, "TERM_SWITCHED", clean_term, f"Switched active term from {previous_term} to {clean_term}")
        return {
            "term_code": clean_term,
            "term_name": eff_name,
            "academic_year": eff_year,
            "previous_term": previous_term,
            "created_enrollments": 0,
            "existing_enrollments": 0,
            "active_students": 0,
            "skipped_graduated": 0,
        }

    def get_student_enrollment(self, student_code: str, term_code: Optional[str] = None) -> Optional[Dict[str, Any]]:
        clean_code = (student_code or "").strip()
        if not clean_code:
            return None
        with self._connect() as conn:
            eff_term = (term_code or "").strip() or self._get_active_term_code_conn(conn)
            row = conn.execute(
                """
                SELECT se.*, s.student_code, s.full_name, s.education_level, s.class_group, s.academic_status
                FROM student_enrollments se
                INNER JOIN students s ON s.id = se.student_id
                WHERE s.student_code = ? AND se.term_code = ?
                LIMIT 1
                """,
                (clean_code, eff_term),
            ).fetchone()
            return dict(row) if row else None

    def get_student_enrollments(self, student_code: str) -> List[Dict[str, Any]]:
        clean_code = (student_code or "").strip()
        if not clean_code:
            return []
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT se.*, s.student_code, s.full_name, COALESCE(t.is_current, 0) AS is_current_term
                FROM student_enrollments se
                INNER JOIN students s ON s.id = se.student_id
                LEFT JOIN academic_terms t ON t.term_code = se.term_code
                WHERE s.student_code = ?
                ORDER BY se.id DESC
                """,
                (clean_code,),
            ).fetchall()
            return [dict(r) for r in rows]

    def recalculate_student_enrollment(
        self, student_code: str, term_code: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Recalculates a student's paid_amount/balance/payment_status for a term from ISSUED receipts."""
        clean_code = (student_code or "").strip()
        if not clean_code:
            return None
        with self._connect() as conn:
            stu = conn.execute("SELECT * FROM students WHERE student_code = ? LIMIT 1", (clean_code,)).fetchone()
            if not stu:
                return None
            active_term = self._get_active_term_code_conn(conn)
            eff_term = (term_code or "").strip() or active_term
            enr = self._ensure_enrollment_conn(conn, stu, eff_term)
            paid_row = conn.execute(
                """
                SELECT COALESCE(SUM(net_total_amount), 0.0) AS paid_sum
                FROM receipts
                WHERE student_id = ? AND term_code = ? AND status = 'ISSUED'
                """,
                (int(stu["id"]), eff_term),
            ).fetchone()
            new_paid = round(float(paid_row["paid_sum"] or 0.0), 2)
            eff_fee = round(float(enr["net_fee"] if enr["net_fee"] is not None else enr["total_fee"]), 2)
            new_bal = max(0.0, round(eff_fee - new_paid, 2))
            new_st = _compute_payment_status(new_paid, eff_fee)
            conn.execute(
                """
                UPDATE student_enrollments
                SET paid_amount = ?, balance_amount = ?, payment_status = ?
                WHERE student_id = ? AND term_code = ?
                """,
                (new_paid, new_bal, new_st, int(stu["id"]), eff_term),
            )
            if eff_term == active_term and str(stu["academic_status"] or "ACTIVE") == "ACTIVE":
                conn.execute(
                    "UPDATE students SET paid_amount = ?, status = ? WHERE id = ?",
                    (new_paid, new_st, int(stu["id"])),
                )
            conn.commit()
            updated = conn.execute(
                "SELECT * FROM student_enrollments WHERE student_id = ? AND term_code = ?",
                (int(stu["id"]), eff_term),
            ).fetchone()
            return dict(updated) if updated else None

    # ------------------------------------------------------------------
    # Fee Catalog Management (Grouped by 6 Curricula from EX)
    # ------------------------------------------------------------------
    def get_fee_catalog(self, curriculum_filter: str = "ALL", active_only: bool = True) -> List[Dict[str, Any]]:
        query = "SELECT * FROM fee_catalog WHERE 1=1"
        params: List[Any] = []
        if active_only:
            query += " AND is_active = 1"
        if curriculum_filter and curriculum_filter not in ("ALL", "ทุกหลักสูตร"):
            query += " AND curriculum_name = ?"
            params.append(curriculum_filter.strip())
        query += " ORDER BY sort_order ASC, id ASC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def upsert_fee_item(
        self,
        fee_code: str,
        fee_name: str,
        calc_type: str = "FIXED",
        default_price: float = 0.0,
        is_waivable_15yr: int = 0,
        actor: str = "admin",
        role: str = "ADMIN",
        curriculum_name: str = "หลักสูตรในระบบ-ปวช",
        default_credits: float = 0.0,
    ) -> bool:
        if not SecurityManager.has_permission(role, "settings.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถแก้ไขรายการค่าธรรมเนียมได้")
        name_clean = (fee_name or "").strip()
        if not name_clean:
            raise ValueError("กรุณาระบุชื่อรายการค่าธรรมเนียม")
        code_clean = (fee_code or "").strip().upper()
        with self._connect() as conn:
            if not code_clean:
                cnt = conn.execute("SELECT COUNT(*) as c FROM fee_catalog").fetchone()["c"]
                code_clean = f"SPVC-{cnt + 1:02d}"

            existing = conn.execute("SELECT id FROM fee_catalog WHERE fee_code = ?", (code_clean,)).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE fee_catalog
                    SET curriculum_name = ?, fee_name = ?, calc_type = ?, default_credits = ?, default_price = ?, is_waivable_15yr = ?, is_active = 1
                    WHERE fee_code = ?
                    """,
                    (curriculum_name.strip(), name_clean, calc_type, float(default_credits), float(default_price), int(is_waivable_15yr), code_clean),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO fee_catalog
                    (fee_code, curriculum_name, fee_name, calc_type, default_credits, default_price, is_waivable_15yr, is_active)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (code_clean, curriculum_name.strip(), name_clean, calc_type, float(default_credits), float(default_price), int(is_waivable_15yr)),
                )
            conn.commit()
        self.data_version += 1
        self.log_audit(actor, role, "FEE_UPSERT", code_clean, f"[{curriculum_name}] {name_clean} = {default_price:,.2f} THB")
        return True

    def delete_fee_item(self, fee_code: str, actor: str = "admin", role: str = "ADMIN") -> bool:
        if not SecurityManager.has_permission(role, "settings.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถลบรายการค่าธรรมเนียมได้")
        with self._connect() as conn:
            conn.execute("DELETE FROM fee_catalog WHERE fee_code = ?", (fee_code.strip(),))
            conn.commit()
        self.data_version += 1
        self.log_audit(actor, role, "FEE_DELETE", fee_code, f"Deleted fee item {fee_code}")
        return True

    def build_default_receipt_items_for_student(self, student: Dict[str, Any]) -> List[Dict[str, Any]]:
        cls_grp = str(student.get("class_group", "ปวช.1/1"))
        if "ปวส" in cls_grp:
            return [
                {"fee_code": "SPVC-14", "curriculum_name": "หลักสูตรในระบบ-ปวส", "item_name": "ค่ารักษาสภาพแวดล้อม (ปวส.)", "quantity": 0.0, "unit_price": 330.0, "discount": 0.0, "line_total": 330.0},
                {"fee_code": "SPVC-15", "curriculum_name": "หลักสูตรในระบบ-ปวส", "item_name": "ค่าใช้บริการอินเตอร์เน็ต (ปวส.)", "quantity": 0.0, "unit_price": 300.0, "discount": 0.0, "line_total": 300.0},
                {"fee_code": "SPVC-16", "curriculum_name": "หลักสูตรในระบบ-ปวส", "item_name": "เงินรายได้สถานศึกษา (ปวส.)", "quantity": 0.0, "unit_price": 300.0, "discount": 0.0, "line_total": 300.0},
            ]
        return [
            {"fee_code": "SPVC-03", "curriculum_name": "หลักสูตรในระบบ-ปวช", "item_name": "ค่าบำรุงห้องสมุด", "quantity": 0.0, "unit_price": 50.0, "discount": 0.0, "line_total": 50.0},
            {"fee_code": "SPVC-05", "curriculum_name": "หลักสูตรในระบบ-ปวช", "item_name": "เงินรายได้สถานศึกษา", "quantity": 0.0, "unit_price": 300.0, "discount": 0.0, "line_total": 300.0},
            {"fee_code": "SPVC-06", "curriculum_name": "หลักสูตรในระบบ-ปวช", "item_name": "ค่ารักษาสภาพแวดล้อม", "quantity": 0.0, "unit_price": 200.0, "discount": 0.0, "line_total": 200.0},
            {"fee_code": "SPVC-07", "curriculum_name": "หลักสูตรในระบบ-ปวช", "item_name": "ค่าใช้บริการอินเตอร์เน็ต", "quantity": 0.0, "unit_price": 300.0, "discount": 0.0, "line_total": 300.0},
            {"fee_code": "SPVC-09", "curriculum_name": "หลักสูตรในระบบ-ปวช", "item_name": "ค่ากีฬานันทนาการ", "quantity": 0.0, "unit_price": 100.0, "discount": 0.0, "line_total": 100.0},
        ]

    # ------------------------------------------------------------------
    # Receipt Numbering (Supports custom letters/prefix & auto-incrementing numbers)
    # ------------------------------------------------------------------
    def get_next_receipt_no(self, prefix: str = "", start_no: str = "700605433", end_no: str = "700999999") -> str:
        """
        Determines the next sequential receipt number based on prefix, starting number,
        and existing receipts stored in the database.

        If prefix is supplied (e.g. 'RC-', 'INV-', 'บิล-') or present in start_no:
            - Extracts prefix and numeric portion.
            - Scans existing receipts matching this prefix.
            - Finds the highest trailing number used so far.
            - Increments by 1 (preserving padding length).
        If no prefix (pure numeric, e.g. '700605433'):
            - Scans MAX(CAST(receipt_no AS INTEGER)) for numeric receipts.
            - Increments by 1 (preserving padding length).
        """
        pfx_in = (prefix or "").strip()
        start_in = (start_no or "700605433").strip()

        parsed_pfx, parsed_num = split_receipt_prefix_and_number(start_in)

        if pfx_in:
            eff_prefix = pfx_in
            eff_num = parsed_num if parsed_num else (start_in if start_in.isdigit() else "1")
        elif parsed_pfx:
            eff_prefix = parsed_pfx
            eff_num = parsed_num or "1"
        else:
            eff_prefix = ""
            eff_num = start_in or "1"

        start_int = int(eff_num) if eff_num.isdigit() else 1
        pad_len = len(eff_num) if eff_num.isdigit() else 5
        max_seen = start_int - 1

        with self._connect() as conn:
            if eff_prefix:
                rows = conn.execute(
                    "SELECT receipt_no FROM receipts WHERE receipt_no LIKE ? ORDER BY length(receipt_no) DESC, receipt_no DESC LIMIT 2000",
                    (f"{eff_prefix}%",),
                ).fetchall()
                for r in rows:
                    r_no = str(r["receipt_no"]).strip()
                    suffix = r_no[len(eff_prefix):]
                    m = re.match(r"^(\d+)", suffix)
                    if m:
                        val = int(m.group(1))
                        if val > max_seen:
                            max_seen = val
            else:
                max_row = conn.execute(
                    "SELECT MAX(CAST(receipt_no AS INTEGER)) as max_no FROM receipts WHERE receipt_no GLOB '[0-9]*'"
                ).fetchone()
                if max_row and max_row["max_no"] is not None:
                    max_seen = max(max_seen, int(max_row["max_no"]))

        next_int = max(start_int, max_seen + 1)
        next_num_str = f"{next_int:0{pad_len}d}"
        return f"{eff_prefix}{next_num_str}"

    def _suggest_receipt_numbers(
        self,
        conn: Optional[sqlite3.Connection],
        receipt_no: str,
        count_needed: int = 1,
        receipt_prefix: str = "",
        start_no: str = "",
    ) -> Tuple[str, str]:
        """Compute (suggested_next_no, suggested_reset_no) avoiding existing receipt numbers."""
        pfx, num_str = split_receipt_prefix_and_number((receipt_no or "").strip())
        if not pfx and receipt_prefix:
            pfx = receipt_prefix.strip()
        if not num_str and start_no:
            s_pfx, s_num = split_receipt_prefix_and_number(start_no.strip())
            pfx = pfx or s_pfx
            num_str = s_num

        pad_len = len(num_str) if (num_str and num_str.isdigit()) else 5
        needed = max(1, int(count_needed or 1))
        used_ints = set()
        max_seen = 0

        def _scan(c: sqlite3.Connection) -> None:
            nonlocal max_seen
            if pfx:
                rows = c.execute(
                    "SELECT receipt_no FROM receipts WHERE receipt_no LIKE ?",
                    (f"{pfx}%",),
                ).fetchall()
                for r in rows:
                    suffix = str(r["receipt_no"]).strip()[len(pfx):]
                    m = re.match(r"^(\d+)$", suffix)
                    if m:
                        val = int(m.group(1))
                        used_ints.add(val)
                        if val > max_seen:
                            max_seen = val
            else:
                rows = c.execute(
                    "SELECT receipt_no FROM receipts WHERE receipt_no GLOB '[0-9]*'"
                ).fetchall()
                for r in rows:
                    s = str(r["receipt_no"]).strip()
                    if s.isdigit():
                        val = int(s)
                        used_ints.add(val)
                        if val > max_seen:
                            max_seen = val

        if conn is not None:
            _scan(conn)
        else:
            with self._connect() as tmp_conn:
                _scan(tmp_conn)

        next_start = max(1, max_seen + 1)
        suggested_next = f"{pfx}{next_start:0{pad_len}d}"

        reset_start = 1
        while any((reset_start + i) in used_ints for i in range(needed)):
            reset_start += 1
        suggested_reset = f"{pfx}{reset_start:0{pad_len}d}"

        return suggested_next, suggested_reset

    def _normalize_line_items(self, line_items: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], float, float, float]:
        if not line_items:
            raise ValueError("กรุณาเพิ่มรายการค่าธรรมเนียมในใบเสร็จอย่างน้อย 1 รายการ")

        normalized_items = []
        subtotal = 0.0
        total_discount = 0.0
        net_total = 0.0

        for idx, item in enumerate(line_items, start=1):
            raw_qty = item.get("quantity")
            raw_price = item.get("unit_price")
            raw_disc = item.get("discount")
            try:
                qty = round(float(raw_qty if raw_qty is not None else 0.0), 2)
            except (ValueError, TypeError):
                qty = 0.0
            try:
                u_price = round(float(raw_price if raw_price is not None else 0.0), 2)
            except (ValueError, TypeError):
                u_price = 0.0
            try:
                disc = round(float(raw_disc if raw_disc is not None else 0.0), 2)
            except (ValueError, TypeError):
                disc = 0.0

            eff_qty = qty if qty > 0 else 1.0
            gross_line = round(eff_qty * u_price, 2)
            line_tot = max(0.0, round(gross_line - disc, 2))
            subtotal += gross_line
            total_discount += disc
            net_total += line_tot
            normalized_items.append(
                {
                    "line_no": idx,
                    "fee_code": str(item.get("fee_code") or "CUSTOM").strip() or "CUSTOM",
                    "curriculum_name": str(item.get("curriculum_name") or "").strip(),
                    "item_name": str(item.get("item_name") or "ค่าธรรมเนียมการศึกษา").strip(),
                    "quantity": qty,
                    "unit_price": u_price,
                    "discount": disc,
                    "line_total": line_tot,
                }
            )

        subtotal = round(subtotal, 2)
        total_discount = round(total_discount, 2)
        net_total = round(net_total, 2)
        if net_total < 0:
            raise ValueError("ยอดรวมเป็นเงินในใบเสร็จต้องไม่ต่ำกว่า 0.00 บาท")

        return normalized_items, subtotal, total_discount, net_total

    def _insert_receipt_record_conn(
        self,
        conn: sqlite3.Connection,
        *,
        receipt_no: str,
        book_no: str,
        receipt_date: str,
        term_code: str,
        student_id: Optional[int],
        student_code: str,
        student_name: str,
        education_level: str,
        class_group: str,
        department: str,
        major: str,
        subtotal: float,
        discount: float,
        net_total: float,
        baht_text: str,
        payment_method: str,
        payment_ref: str,
        evidence_path: str,
        actor: str,
        cashier_name: str,
        cashier_position: str,
        remark: str,
        normalized_items: List[Dict[str, Any]],
    ) -> int:
        """Inserts a receipt header and its line items into an active transaction and returns receipt_id."""
        cur = conn.execute(
            """
            INSERT INTO receipts
            (receipt_no, book_no, receipt_date, term_code, student_id, student_code,
             snapshot_student_name, snapshot_education_level, snapshot_class_group, snapshot_department, snapshot_major,
             subtotal_amount, discount_amount, net_total_amount, amount_text_th,
             payment_method, payment_ref, evidence_path, cashier_username, cashier_name, cashier_position, status, remark)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ISSUED', ?)
            """,
            (
                receipt_no,
                book_no,
                receipt_date,
                term_code,
                student_id,
                student_code,
                student_name,
                education_level,
                class_group,
                department,
                major,
                subtotal,
                discount,
                net_total,
                baht_text,
                payment_method,
                payment_ref,
                evidence_path,
                actor,
                cashier_name,
                cashier_position,
                remark,
            ),
        )
        receipt_id = int(cur.lastrowid)
        conn.executemany(
            """
            INSERT INTO receipt_items
            (receipt_id, line_no, fee_code, curriculum_name, item_name, quantity, unit_price, discount, line_total)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    receipt_id,
                    it["line_no"],
                    it["fee_code"],
                    it["curriculum_name"],
                    it["item_name"],
                    it["quantity"],
                    it["unit_price"],
                    it["discount"],
                    it["line_total"],
                )
                for it in normalized_items
            ],
        )
        return receipt_id

    @staticmethod
    def _apply_student_payment_conn(
        conn: sqlite3.Connection,
        *,
        student_id: int,
        term_code: str,
        active_term: str,
        old_paid: float,
        added_amount: float,
        total_fee: float,
    ) -> Tuple[float, float, str]:
        """Updates student_enrollments (and legacy students mirror when term_code == active_term)."""
        new_paid = round(old_paid + added_amount, 2)
        new_status = _compute_payment_status(new_paid, total_fee)
        new_balance = max(0.0, round(total_fee - new_paid, 2))
        conn.execute(
            """
            UPDATE student_enrollments
            SET paid_amount = ?, balance_amount = ?, payment_status = ?
            WHERE student_id = ? AND term_code = ?
            """,
            (new_paid, new_balance, new_status, student_id, term_code),
        )
        if term_code == active_term:
            conn.execute(
                "UPDATE students SET paid_amount = ?, status = ? WHERE id = ?",
                (new_paid, new_status, student_id),
            )
        return new_paid, new_balance, new_status

    def issue_flexible_receipt(
        self,
        student_code: str,
        line_items: List[Dict[str, Any]],
        payment_method: str,
        actor: str,
        cashier_name: str,
        role: str = "FINANCE",
        term_code: Optional[str] = None,
        book_no: str = "7006",
        receipt_prefix: str = "",
        receipt_no_override: str = "",
        receipt_date_override: str = "",
        cashier_position: str = "ครู",
        payment_ref: str = "",
        evidence_path: str = "",
        remark: str = "",
        update_tuition_balance: bool = True,
        custom_payer_name: str = "",
        custom_faculty: str = "",
        custom_major: str = "",
        custom_class_group: str = "",
        start_no: str = "700605433",
        end_no: str = "700999999",
    ) -> Dict[str, Any]:
        if not SecurityManager.has_permission(role, "students.pay"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถออกใบเสร็จรับเงินได้")
        normalized_items, subtotal, total_discount, net_total = self._normalize_line_items(line_items)

        baht_str = thai_baht_text(net_total)
        d_override = (receipt_date_override or "").strip()
        now_str = d_override if d_override else datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        r_override = (receipt_no_override or "").strip()
        receipt_no = r_override if r_override else self.get_next_receipt_no(receipt_prefix, start_no, end_no)

        if not receipt_no:
            sug_next, sug_reset = self._suggest_receipt_numbers(
                None, start_no, count_needed=1, receipt_prefix=receipt_prefix, start_no=start_no
            )
            raise ReceiptNumberError(
                "กรุณาระบุเลขที่ใบเสร็จรับเงิน",
                reason="EMPTY",
                receipt_no="",
                suggested_next_no=sug_next,
                suggested_reset_no=sug_reset,
                end_no=end_no,
                count_needed=1,
            )

        _, r_num = split_receipt_prefix_and_number(receipt_no)
        _, e_num = split_receipt_prefix_and_number(end_no)
        if r_num.isdigit() and e_num.isdigit() and int(e_num) > 0:
            if int(r_num) > int(e_num):
                sug_next, sug_reset = self._suggest_receipt_numbers(
                    None, receipt_no, count_needed=1, receipt_prefix=receipt_prefix, start_no=start_no
                )
                raise ReceiptNumberError(
                    f"เลขที่ใบเสร็จ {receipt_no} เกินช่วงเลขที่ใบเสร็จสิ้นสุด ({end_no}) ที่ตั้งค่าไว้ กรุณาขยายช่วงเลขใบเสร็จในหน้าตั้งค่า",
                    reason="OUT_OF_RANGE",
                    receipt_no=receipt_no,
                    suggested_next_no=sug_next,
                    suggested_reset_no=sug_reset,
                    end_no=end_no,
                    count_needed=1,
                )

        s_code_in = (student_code or "").strip()
        custom_payer = (custom_payer_name or "").strip()
        custom_faculty_clean = (custom_faculty or "").strip()
        custom_major_clean = (custom_major or "").strip()
        custom_class_clean = (custom_class_group or "").strip()
        pref_clean = (payment_ref or "").strip()
        rem_clean = (remark or "").strip()

        with self._connect() as conn:
            active_term = self._get_active_term_code_conn(conn)
            eff_term = (term_code or "").strip() or active_term
            self._ensure_term_exists_conn(conn, eff_term, is_current=1 if eff_term == active_term else 0)

            stu = conn.execute("SELECT * FROM students WHERE student_code = ?", (s_code_in,)).fetchone() if s_code_in else None
            enr = None
            if stu:
                s_id = stu["id"]
                s_code = stu["student_code"]
                s_name = custom_payer or stu["full_name"]
                s_lvl = stu["education_level"]
                s_cls = custom_class_clean or stu["class_group"]
                s_dept = custom_faculty_clean or stu["faculty"]
                s_maj = custom_major_clean or stu["major"]
                enr = self._ensure_enrollment_conn(
                    conn,
                    stu,
                    eff_term,
                    initial_paid=float(stu["paid_amount"] or 0.0) if eff_term == active_term else 0.0,
                )
                old_paid = float(enr["paid_amount"] or 0.0)
                total_fee = float(enr["net_fee"] if enr["net_fee"] is not None else (enr["total_fee"] or stu["total_fee"] or 0.0))
            else:
                if not custom_payer:
                    raise ValueError(f"ไม่พบรหัสนักศึกษา '{student_code}' (หากเป็นผู้ชำระทั่วไป กรุณากรอกช่อง 'ได้รับเงินจาก')")
                s_id = None
                s_code = s_code_in or "EXTERNAL"
                s_name = custom_payer
                s_lvl = custom_class_clean or "ปวช.1"
                s_cls = custom_class_clean or "ปวช.1/1"
                s_dept = custom_faculty_clean or "บริหารธุรกิจ / พาณิชยกรรม"
                s_maj = custom_major_clean or "การบัญชี"
                old_paid = 0.0
                total_fee = net_total

            try:
                receipt_id = self._insert_receipt_record_conn(
                    conn,
                    receipt_no=receipt_no,
                    book_no=book_no,
                    receipt_date=now_str,
                    term_code=eff_term,
                    student_id=s_id,
                    student_code=s_code,
                    student_name=s_name,
                    education_level=s_lvl,
                    class_group=s_cls,
                    department=s_dept,
                    major=s_maj,
                    subtotal=subtotal,
                    discount=total_discount,
                    net_total=net_total,
                    baht_text=baht_str,
                    payment_method=payment_method,
                    payment_ref=pref_clean,
                    evidence_path=evidence_path or "",
                    actor=actor,
                    cashier_name=cashier_name,
                    cashier_position=cashier_position,
                    remark=rem_clean,
                    normalized_items=normalized_items,
                )
            except sqlite3.IntegrityError as exc:
                if "receipt_no" in str(exc) or "UNIQUE" in str(exc).upper():
                    sug_next, sug_reset = self._suggest_receipt_numbers(
                        conn, receipt_no, count_needed=1, receipt_prefix=receipt_prefix, start_no=start_no
                    )
                    raise ReceiptNumberError(
                        f"เลขที่ใบเสร็จ {receipt_no} มีอยู่ในระบบแล้ว (ซ้ำ)",
                        reason="DUPLICATE",
                        receipt_no=receipt_no,
                        suggested_next_no=sug_next,
                        suggested_reset_no=sug_reset,
                        end_no=end_no,
                        count_needed=1,
                    ) from exc
                raise

            new_paid = old_paid
            new_status = _compute_payment_status(old_paid, total_fee) if stu else "PAID"
            new_balance = max(0.0, round(total_fee - old_paid, 2)) if stu else 0.0

            if stu and update_tuition_balance:
                new_paid, new_balance, new_status = self._apply_student_payment_conn(
                    conn,
                    student_id=s_id,
                    term_code=eff_term,
                    active_term=active_term,
                    old_paid=old_paid,
                    added_amount=net_total,
                    total_fee=total_fee,
                )

            conn.commit()
            term_code = eff_term

        self.data_version += 1
        self.log_audit(
            actor,
            role,
            "RECEIPT_ISSUED",
            receipt_no,
            f"Issued receipt {receipt_no} for {s_name} ({s_code}): {net_total:,.2f} THB",
        )

        return {
            "receipt_id": receipt_id,
            "receipt_no": receipt_no,
            "tx_code": receipt_no,
            "book_no": book_no,
            "receipt_date": now_str,
            "tx_date": now_str,
            "term_code": term_code,
            "student_code": s_code,
            "full_name": s_name,
            "snapshot_student_name": s_name,
            "education_level": s_lvl,
            "snapshot_education_level": s_lvl,
            "class_group": s_cls,
            "snapshot_class_group": s_cls,
            "faculty": s_dept,
            "snapshot_department": s_dept,
            "major": s_maj,
            "snapshot_major": s_maj,
            "subtotal_amount": subtotal,
            "discount_amount": total_discount,
            "net_total_amount": net_total,
            "amount": net_total,
            "amount_text_th": baht_str,
            "total_fee": total_fee,
            "paid_amount": new_paid,
            "balance": new_balance,
            "payment_method": payment_method,
            "payment_ref": payment_ref,
            "status": new_status,
            "receipt_status": "ISSUED",
            "recorded_by": cashier_name,
            "cashier_position": cashier_position,
            "evidence_path": evidence_path or "",
            "remark": remark,
            "items": normalized_items,
        }

    def issue_batch_class_receipts(
        self,
        students_list: List[Dict[str, Any]],
        line_items: List[Dict[str, Any]],
        payment_method: str,
        actor: str,
        cashier_name: str,
        role: str = "ADMIN",
        term_code: Optional[str] = None,
        book_no: str = "7006",
        receipt_prefix: str = "",
        cashier_position: str = "ครู",
        start_no: str = "700605433",
        end_no: str = "700999999",
        receipt_date_override: str = "",
    ) -> List[Dict[str, Any]]:
        """Issues identical receipt items for a whole classroom/group of students inside a single atomic transaction."""
        if not SecurityManager.has_permission(role, "students.pay"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถออกใบเสร็จรับเงินยกห้องได้")
        if not students_list:
            raise ValueError("ไม่มีรายชื่อนักเรียน/นักศึกษาในกลุ่มที่เลือก")
        normalized_items, subtotal, total_discount, net_total = self._normalize_line_items(line_items)
        baht_str = thai_baht_text(net_total)
        d_override = (receipt_date_override or "").strip()
        now_str = d_override if d_override else datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        first_no_str = self.get_next_receipt_no(receipt_prefix, start_no, end_no)
        b_prefix, b_num_str = split_receipt_prefix_and_number(first_no_str)
        pad_len = len(b_num_str) if b_num_str else 5
        start_int = int(b_num_str) if (b_num_str and b_num_str.isdigit()) else 1

        _, e_num_str = split_receipt_prefix_and_number(end_no)
        end_int = int(e_num_str) if (e_num_str and e_num_str.isdigit() and int(e_num_str) > 0) else 0

        if not first_no_str:
            sug_next, sug_reset = self._suggest_receipt_numbers(
                None, start_no, count_needed=len(students_list), receipt_prefix=receipt_prefix, start_no=start_no
            )
            raise ReceiptNumberError(
                "กรุณาระบุเลขที่ใบเสร็จเริ่มต้น",
                reason="EMPTY",
                receipt_no="",
                suggested_next_no=sug_next,
                suggested_reset_no=sug_reset,
                end_no=end_no,
                count_needed=len(students_list),
            )

        if end_int > 0 and (start_int + len(students_list) - 1) > end_int:
            cnt = len(students_list)
            sug_next, sug_reset = self._suggest_receipt_numbers(
                None, first_no_str, count_needed=cnt, receipt_prefix=receipt_prefix, start_no=start_no
            )
            raise ReceiptNumberError(
                f"เลขที่ใบเสร็จจะเกินช่วงสิ้นสุด ({end_no}) ที่ตั้งค่าไว้ กรุณาขยายช่วงเลขใบเสร็จในหน้าตั้งค่า",
                reason="OUT_OF_RANGE",
                receipt_no=first_no_str,
                suggested_next_no=sug_next,
                suggested_reset_no=sug_reset,
                end_no=end_no,
                count_needed=cnt,
            )

        issued_receipts: List[Dict[str, Any]] = []
        with self._connect() as conn:
            conn.execute("BEGIN TRANSACTION;")
            try:
                active_term = self._get_active_term_code_conn(conn)
                eff_term = (term_code or "").strip() or active_term
                self._ensure_term_exists_conn(conn, eff_term, is_current=1 if eff_term == active_term else 0)

                for idx, stu_in in enumerate(students_list):
                    curr_num = start_int + idx
                    receipt_no = f"{b_prefix}{curr_num:0{pad_len}d}"

                    s_code_in = str(stu_in["student_code"]).strip()
                    stu = conn.execute("SELECT * FROM students WHERE student_code = ?", (s_code_in,)).fetchone()
                    if stu:
                        s_id = stu["id"]
                        s_code = stu["student_code"]
                        s_name = str(stu_in.get("full_name", "")).strip() or stu["full_name"]
                        s_lvl = stu["education_level"]
                        s_cls = str(stu_in.get("class_group", "")).strip() or stu["class_group"]
                        s_dept = str(stu_in.get("faculty", "")).strip() or stu["faculty"]
                        s_maj = str(stu_in.get("major", "")).strip() or stu["major"]
                        enr = self._ensure_enrollment_conn(
                            conn,
                            stu,
                            eff_term,
                            initial_paid=float(stu["paid_amount"] or 0.0) if eff_term == active_term else 0.0,
                        )
                        old_paid = float(enr["paid_amount"] or 0.0)
                        total_fee = float(enr["net_fee"] if enr["net_fee"] is not None else (enr["total_fee"] or stu["total_fee"] or 0.0))
                    else:
                        s_id = None
                        s_code = s_code_in or "EXTERNAL"
                        s_name = str(stu_in.get("full_name", "")).strip() or s_code
                        s_lvl = str(stu_in.get("class_group", "")).strip() or "ปวช.1"
                        s_cls = str(stu_in.get("class_group", "")).strip() or "ปวช.1/1"
                        s_dept = str(stu_in.get("faculty", "")).strip() or "บริหารธุรกิจ / พาณิชยกรรม"
                        s_maj = str(stu_in.get("major", "")).strip() or "การบัญชี"
                        old_paid = 0.0
                        total_fee = net_total

                    # Dynamic per-student line items support ("เผื่อบางคนไม่เหมือนเพื่อน")
                    stu_custom_items = stu_in.get("line_items") or stu_in.get("custom_items")
                    if stu_custom_items:
                        stu_norm_items, s_subtotal, s_discount, s_net = self._normalize_line_items(stu_custom_items)
                    elif "custom_net_total" in stu_in:
                        s_net = round(float(stu_in["custom_net_total"]), 2)
                        s_subtotal = s_net
                        s_discount = 0.0
                        custom_title = stu_in.get("custom_remark") or "ชำระค่าธรรมเนียมการศึกษา (กำหนดเฉพาะบุคคล)"
                        stu_norm_items = [
                            {
                                "line_no": 1,
                                "fee_code": "CUSTOM_BATCH",
                                "curriculum_name": str(stu_in.get("class_group", "")),
                                "item_name": custom_title,
                                "quantity": 1.0,
                                "unit_price": s_net,
                                "discount": 0.0,
                                "line_total": s_net,
                            }
                        ]
                    else:
                        stu_norm_items = normalized_items
                        s_subtotal = subtotal
                        s_discount = total_discount
                        s_net = net_total

                    s_baht_str = thai_baht_text(s_net)

                    receipt_id = self._insert_receipt_record_conn(
                        conn,
                        receipt_no=receipt_no,
                        book_no=book_no,
                        receipt_date=now_str,
                        term_code=eff_term,
                        student_id=s_id,
                        student_code=s_code,
                        student_name=s_name,
                        education_level=s_lvl,
                        class_group=s_cls,
                        department=s_dept,
                        major=s_maj,
                        subtotal=s_subtotal,
                        discount=s_discount,
                        net_total=s_net,
                        baht_text=s_baht_str,
                        payment_method=payment_method,
                        payment_ref="",
                        evidence_path="",
                        actor=actor,
                        cashier_name=cashier_name,
                        cashier_position=cashier_position,
                        remark=stu_in.get("remark", ""),
                        normalized_items=stu_norm_items,
                    )

                    new_paid = old_paid
                    new_status = "PAID"
                    new_balance = 0.0
                    if stu:
                        new_paid, new_balance, new_status = self._apply_student_payment_conn(
                            conn,
                            student_id=s_id,
                            term_code=eff_term,
                            active_term=active_term,
                            old_paid=old_paid,
                            added_amount=s_net,
                            total_fee=total_fee,
                        )

                    issued_receipts.append(
                        {
                            "receipt_id": receipt_id,
                            "receipt_no": receipt_no,
                            "tx_code": receipt_no,
                            "book_no": book_no,
                            "receipt_date": now_str,
                            "tx_date": now_str,
                            "term_code": eff_term,
                            "student_code": s_code,
                            "full_name": s_name,
                            "snapshot_student_name": s_name,
                            "education_level": s_lvl,
                            "snapshot_education_level": s_lvl,
                            "class_group": s_cls,
                            "snapshot_class_group": s_cls,
                            "faculty": s_dept,
                            "snapshot_department": s_dept,
                            "major": s_maj,
                            "snapshot_major": s_maj,
                            "subtotal_amount": s_subtotal,
                            "discount_amount": s_discount,
                            "net_total_amount": s_net,
                            "amount": s_net,
                            "amount_text_th": s_baht_str,
                            "total_fee": total_fee,
                            "paid_amount": new_paid,
                            "balance": new_balance,
                            "payment_method": payment_method,
                            "payment_ref": "",
                            "status": new_status,
                            "receipt_status": "ISSUED",
                            "recorded_by": cashier_name,
                            "cashier_position": cashier_position,
                            "evidence_path": "",
                            "remark": stu_in.get("remark", ""),
                            "items": [dict(it) for it in stu_norm_items],
                        }
                    )
                conn.commit()
            except sqlite3.IntegrityError as exc:
                conn.rollback()
                if "receipt_no" in str(exc) or "UNIQUE" in str(exc).upper():
                    sug_next, sug_reset = self._suggest_receipt_numbers(
                        conn,
                        receipt_no,
                        count_needed=len(students_list),
                        receipt_prefix=receipt_prefix,
                        start_no=start_no,
                    )
                    raise ReceiptNumberError(
                        f"เลขที่ใบเสร็จ {receipt_no} มีอยู่ในระบบแล้ว (ซ้ำ)",
                        reason="DUPLICATE",
                        receipt_no=receipt_no,
                        suggested_next_no=sug_next,
                        suggested_reset_no=sug_reset,
                        end_no=end_no,
                        count_needed=len(students_list),
                    ) from exc
                raise
            except Exception:
                conn.rollback()
                raise

        if issued_receipts:
            self.data_version += 1
            self.log_audit(
                actor,
                role,
                "RECEIPT_BATCH_ISSUED",
                f"{issued_receipts[0]['receipt_no']}..{issued_receipts[-1]['receipt_no']}",
                f"Batch issued {len(issued_receipts)} receipts ({net_total:,.2f} THB each).",
            )
        return issued_receipts

    def record_tuition_payment(
        self,
        student_code: str,
        pay_amount: float,
        payment_method: str,
        actor: str,
        role: str,
        note: str = "",
        evidence_path: str = "",
    ) -> Dict[str, Any]:
        if pay_amount <= 0:
            raise ValueError("จำนวนเงินที่ชำระต้องมากกว่า 0 บาท")
        line_items = [
            {
                "fee_code": "SPVC-05",
                "item_name": note.strip() if note.strip() else "ชำระค่าธรรมเนียมการศึกษารายภาคเรียน",
                "quantity": 1.0,
                "unit_price": float(pay_amount),
                "discount": 0.0,
            }
        ]
        return self.issue_flexible_receipt(
            student_code=student_code,
            line_items=line_items,
            payment_method=payment_method,
            actor=actor,
            cashier_name=actor,
            role=role,
            evidence_path=evidence_path,
            remark=note,
        )

    # ------------------------------------------------------------------
    # Receipts Register, Date Filtering (like EX 91694_0.jpg), & Voiding
    # ------------------------------------------------------------------
    def get_distinct_receipt_dates(self) -> List[str]:
        """Returns distinct ISO date strings (YYYY-MM-DD) from all existing receipts in descending order."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT sqlite_normalize_date(receipt_date) as d FROM receipts "
                "WHERE sqlite_normalize_date(receipt_date) != '' ORDER BY d DESC LIMIT 365"
            ).fetchall()
            return [r["d"] for r in rows if r["d"]]

    def get_distinct_receipt_dates_formatted(self) -> List[Dict[str, str]]:
        """Returns formatted distinct receipt dates suitable for UI dropdowns with Thai Buddhist formatting."""
        iso_dates = self.get_distinct_receipt_dates()
        today = datetime.date.today()
        today_iso = today.isoformat()
        if today_iso not in iso_dates:
            iso_dates.insert(0, today_iso)

        res: List[Dict[str, str]] = []
        for iso_d in iso_dates:
            d_obj = parse_date_robust(iso_d)
            if not d_obj:
                continue
            byear = d_obj.year + 543 if d_obj.year < 2400 else d_obj.year
            m_txt = THAI_MONTHS_SHORT[d_obj.month] if 1 <= d_obj.month <= 12 else ""
            thai_short = f"{d_obj.day:02d}/{d_obj.month:02d}/{byear}"
            if d_obj == today:
                label = f"{thai_short} (วันนี้)"
            elif d_obj == today - datetime.timedelta(days=1):
                label = f"{thai_short} (เมื่อวาน)"
            else:
                label = f"{thai_short} ({d_obj.day} {m_txt} {byear})"
            res.append({
                "iso": iso_d,
                "thai": thai_short,
                "label": label,
            })
        return res

    def _build_receipts_where(
        self,
        status_filter: str = "ALL",
        search: str = "",
        date_prefix: str = "",
        date_from: str = "",
        date_to: str = "",
        term_code: str = "",
    ) -> Tuple[str, List[Any]]:
        where_sql = " WHERE 1=1"
        params: List[Any] = []

        tc_clean = (term_code or "").strip()
        if tc_clean and tc_clean.upper() != "ALL" and tc_clean not in ("ทั้งหมด", "ทุกภาคเรียน"):
            where_sql += " AND term_code = ?"
            params.append(tc_clean)

        # Status filter
        if status_filter and status_filter not in ("ALL", "ทั้งหมด"):
            st_clean = status_filter.upper()
            if "VOID" in st_clean or "ยกเลิก" in status_filter:
                where_sql += " AND status IN ('VOIDED', 'CANCELLED')"
            elif "ISSUED" in st_clean or "ปกติ" in status_filter:
                where_sql += " AND status = 'ISSUED'"
            else:
                where_sql += " AND status = ?"
                params.append(status_filter)

        # Date filtering: Range or Preset
        today = datetime.date.today()
        d_start: Optional[datetime.date] = None
        d_end: Optional[datetime.date] = None

        if date_prefix:
            dp_clean = date_prefix.strip().upper()
            if dp_clean in ("TODAY", "วันนี้"):
                d_start = today
                d_end = today
            elif dp_clean in ("YESTERDAY", "เมื่อวาน"):
                d_start = today - datetime.timedelta(days=1)
                d_end = d_start
            elif dp_clean in ("THIS_WEEK", "7 วันล่าสุด", "WEEK"):
                d_start = today - datetime.timedelta(days=6)
                d_end = today
            elif dp_clean in ("THIS_MONTH", "เดือนนี้", "MONTH"):
                d_start = datetime.date(today.year, today.month, 1)
                d_end = today
            elif dp_clean in ("ALL", "ทั้งหมด", "ทุกวัน"):
                pass
            else:
                # Try parsing as exact date
                parsed_d = parse_date_robust(date_prefix)
                if parsed_d:
                    d_start = parsed_d
                    d_end = parsed_d

        # Explicit date_from / date_to override or set bounds
        if date_from and str(date_from).strip():
            parsed_from = parse_date_robust(date_from)
            if parsed_from:
                d_start = parsed_from
        if date_to and str(date_to).strip():
            parsed_to = parse_date_robust(date_to)
            if parsed_to:
                d_end = parsed_to

        if d_start and d_end and d_start == d_end:
            where_sql += " AND sqlite_normalize_date(receipt_date) = ?"
            params.append(d_start.isoformat())
        else:
            if d_start:
                where_sql += " AND sqlite_normalize_date(receipt_date) >= ?"
                params.append(d_start.isoformat())
            if d_end:
                where_sql += " AND sqlite_normalize_date(receipt_date) <= ?"
                params.append(d_end.isoformat())

        # If date_prefix was a partial string (e.g. YYYY-MM) that didn't resolve to a full date
        dp = str(date_prefix or "").strip()
        if not d_start and not d_end and dp and dp not in ("ALL", "ทั้งหมด", "ทุกวัน"):
            where_sql += " AND (sqlite_normalize_date(receipt_date) LIKE ? OR receipt_date LIKE ? OR sqlite_thai_date(receipt_date) LIKE ?)"
            params.extend([f"%{dp}%", f"%{dp}%", f"%{dp}%"])

        # Universal search: matches receipt_no, student_code, student_name, class_group, department, major, and date!
        search_clean = (search or "").strip()
        if search_clean:
            q = f"%{search_clean}%"
            where_sql += (
                " AND (receipt_no LIKE ? OR student_code LIKE ? OR snapshot_student_name LIKE ?"
                " OR snapshot_class_group LIKE ? OR snapshot_department LIKE ? OR snapshot_major LIKE ?"
                " OR receipt_date LIKE ? OR sqlite_thai_date(receipt_date) LIKE ?)"
            )
            params.extend([q, q, q, q, q, q, q, q])

        return where_sql, params

    def get_receipts_stats(
        self,
        status_filter: str = "ALL",
        search: str = "",
        date_prefix: str = "",
        date_from: str = "",
        date_to: str = "",
        term_code: str = "",
    ) -> Dict[str, Any]:
        """Fast SQL aggregation for total count, valid ISSUED count, and net total amount across 100k+ receipts."""
        where_sql, params = self._build_receipts_where(
            status_filter, search, date_prefix, date_from, date_to, term_code=term_code
        )
        sql = (
            "SELECT COUNT(*) as total_count, "
            "COALESCE(SUM(CASE WHEN status = 'ISSUED' THEN 1 ELSE 0 END), 0) as valid_count, "
            "COALESCE(SUM(CASE WHEN status IN ('VOIDED', 'CANCELLED') THEN 1 ELSE 0 END), 0) as void_count, "
            "COALESCE(SUM(CASE WHEN status = 'ISSUED' THEN net_total_amount ELSE 0.0 END), 0.0) as total_amount "
            f"FROM receipts{where_sql}"
        )
        with self._connect() as conn:
            row = conn.execute(sql, params).fetchone()
        return {
            "total_count": int(row["total_count"] or 0),
            "valid_count": int(row["valid_count"] or 0),
            "void_count": int(row["void_count"] or 0),
            "total_amount": round(float(row["total_amount"] or 0.0), 2),
        }

    def get_receipts(
        self,
        status_filter: str = "ALL",
        search: str = "",
        date_prefix: str = "",
        date_from: str = "",
        date_to: str = "",
        limit: Optional[int] = None,
        offset: int = 0,
        include_items: bool = True,
        term_code: str = "",
    ) -> List[Dict[str, Any]]:
        """
        Fetches receipts with zero N+1 queries by batch-loading receipt_items in bulk.
        Supports optional LIMIT/OFFSET pagination for instant UI rendering.
        """
        where_sql, params = self._build_receipts_where(
            status_filter, search, date_prefix, date_from, date_to, term_code=term_code
        )
        query = f"SELECT * FROM receipts{where_sql} ORDER BY id DESC"
        if limit is not None and limit > 0:
            query += " LIMIT ? OFFSET ?"
            params.extend([int(limit), max(0, int(offset))])

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
            if not rows:
                return []

            items_by_rcp: Dict[int, List[Dict[str, Any]]] = {}
            if include_items:
                rcp_ids = [r["id"] for r in rows]
                if len(rcp_ids) <= 900:
                    placeholders = ",".join("?" for _ in rcp_ids)
                    item_rows = conn.execute(
                        f"SELECT * FROM receipt_items WHERE receipt_id IN ({placeholders}) ORDER BY receipt_id ASC, line_no ASC",
                        rcp_ids,
                    ).fetchall()
                elif len(rcp_ids) <= 5000:
                    item_rows = []
                    for i in range(0, len(rcp_ids), 900):
                        chunk = rcp_ids[i : i + 900]
                        placeholders = ",".join("?" for _ in chunk)
                        item_rows.extend(
                            conn.execute(
                                f"SELECT * FROM receipt_items WHERE receipt_id IN ({placeholders}) ORDER BY receipt_id ASC, line_no ASC",
                                chunk,
                            ).fetchall()
                        )
                else:
                    # Single full scan is much faster than many IN queries when fetching >5,000 receipts
                    rcp_id_set = set(rcp_ids)
                    all_item_rows = conn.execute(
                        "SELECT * FROM receipt_items ORDER BY receipt_id ASC, line_no ASC"
                    ).fetchall()
                    item_rows = [ir for ir in all_item_rows if ir["receipt_id"] in rcp_id_set]

                for it in item_rows:
                    rid = it["receipt_id"]
                    if rid not in items_by_rcp:
                        items_by_rcp[rid] = []
                    items_by_rcp[rid].append(dict(it))

            result = []
            for r in rows:
                d = dict(r)
                items = items_by_rcp.get(d["id"], [])
                d["items"] = items
                d["item_summary"] = ", ".join(f"{it['item_name']} ({it['line_total']:,.0f})" for it in items)
                d["tx_code"] = d["receipt_no"]
                d["tx_date"] = d["receipt_date"]
                d["tx_type"] = "INCOME"
                d["category"] = d["snapshot_department"]
                d["title"] = f"{d['snapshot_student_name']} - {d['item_summary']}"
                d["amount"] = d["net_total_amount"]
                d["ref_code"] = d["student_code"]
                d["recorded_by"] = d["cashier_name"]
                d["full_name"] = d["snapshot_student_name"]
                d["class_group"] = d["snapshot_class_group"]
                d["faculty"] = d["snapshot_department"]
                d["major"] = d["snapshot_major"]
                result.append(d)
            return result

    def get_receipt_by_no(self, receipt_no: str) -> Optional[Dict[str, Any]]:
        clean_no = (receipt_no or "").strip()
        if not clean_no:
            return None
        with self._connect() as conn:
            r = conn.execute("SELECT * FROM receipts WHERE receipt_no = ? LIMIT 1", (clean_no,)).fetchone()
            if not r:
                return None
            d = dict(r)
            items = [
                dict(it)
                for it in conn.execute(
                    "SELECT * FROM receipt_items WHERE receipt_id = ? ORDER BY line_no ASC",
                    (d["id"],),
                ).fetchall()
            ]
            d["items"] = items
            d["item_summary"] = ", ".join(f"{it['item_name']} ({it['line_total']:,.0f})" for it in items)
            d["tx_code"] = d["receipt_no"]
            d["tx_date"] = d["receipt_date"]
            d["tx_type"] = "INCOME"
            d["category"] = d["snapshot_department"]
            d["title"] = f"{d['snapshot_student_name']} - {d['item_summary']}"
            d["amount"] = d["net_total_amount"]
            d["ref_code"] = d["student_code"]
            d["recorded_by"] = d["cashier_name"]
            d["full_name"] = d["snapshot_student_name"]
            d["class_group"] = d["snapshot_class_group"]
            d["faculty"] = d["snapshot_department"]
            d["major"] = d["snapshot_major"]
            return d

    def void_receipt(self, receipt_no: str, reason: str, actor: str, role: str) -> bool:
        if not SecurityManager.has_permission(role, "ledger.void"):
            raise PermissionError(
                "สิทธิ์ผู้ใช้งานของคุณไม่สามารถยกเลิกใบเสร็จได้ (เฉพาะผู้ดูแลระบบ/หัวหน้าการเงิน ADMIN เท่านั้น)"
            )
        clean_no = (receipt_no or "").strip()
        clean_reason = (reason or "").strip()
        if not clean_no:
            raise ValueError("กรุณาระบุเลขที่ใบเสร็จที่ต้องการยกเลิก")
        if not clean_reason:
            raise ValueError("กรุณาระบุเหตุผลในการยกเลิกใบเสร็จ")

        with self._connect() as conn:
            rcp = conn.execute("SELECT * FROM receipts WHERE receipt_no = ?", (clean_no,)).fetchone()
            if not rcp:
                raise ValueError(f"ไม่พบเลขที่ใบเสร็จ {clean_no}")
            if rcp["status"] == "VOIDED":
                raise ValueError(f"ใบเสร็จเลขที่ {clean_no} ถูกยกเลิกไปแล้ว")

            now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                """
                UPDATE receipts
                SET status = 'VOIDED', void_reason = ?, voided_at = ?, voided_by = ?
                WHERE receipt_no = ?
                """,
                (clean_reason, now_str, actor, clean_no),
            )

            if rcp["student_id"]:
                active_term = self._get_active_term_code_conn(conn)
                eff_term = (rcp["term_code"] or "").strip() or active_term
                stu = conn.execute("SELECT * FROM students WHERE id = ?", (rcp["student_id"],)).fetchone()
                if stu:
                    enr = conn.execute(
                        "SELECT * FROM student_enrollments WHERE student_id = ? AND term_code = ?",
                        (stu["id"], eff_term),
                    ).fetchone()
                    if enr:
                        rev_paid = max(0.0, round(float(enr["paid_amount"] or 0.0) - float(rcp["net_total_amount"] or 0.0), 2))
                        total_fee = float(enr["net_fee"] if enr["net_fee"] is not None else (enr["total_fee"] or stu["total_fee"] or 0.0))
                        new_st = _compute_payment_status(rev_paid, total_fee)
                        new_bal = max(0.0, round(total_fee - rev_paid, 2))
                        conn.execute(
                            """
                            UPDATE student_enrollments
                            SET paid_amount = ?, balance_amount = ?, payment_status = ?
                            WHERE student_id = ? AND term_code = ?
                            """,
                            (rev_paid, new_bal, new_st, stu["id"], eff_term),
                        )
                        if eff_term == active_term:
                            conn.execute(
                                "UPDATE students SET paid_amount = ?, status = ? WHERE id = ?",
                                (rev_paid, new_st, stu["id"]),
                            )
                    elif eff_term == active_term:
                        rev_paid = max(0.0, round(float(stu["paid_amount"] or 0.0) - float(rcp["net_total_amount"] or 0.0), 2))
                        total_fee = float(stu["total_fee"] or 0.0)
                        new_st = _compute_payment_status(rev_paid, total_fee)
                        conn.execute(
                            "UPDATE students SET paid_amount = ?, status = ? WHERE id = ?",
                            (rev_paid, new_st, stu["id"]),
                        )
            conn.commit()

        self.data_version += 1
        self.log_audit(actor, role, "RECEIPT_VOID", receipt_no, f"Voided receipt {receipt_no}. Reason: {reason.strip()}")
        return True

    @staticmethod
    def _parse_receipt_date_obj(raw_date: Any) -> Optional[datetime.date]:
        return parse_date_robust(raw_date)

    def get_dashboard_filter_metadata(self) -> Dict[str, List[str]]:
        """Retrieves dynamic dropdown options for dashboard filtering: terms, levels, departments."""
        with self._connect() as conn:
            terms = self.get_options("TERM") or [get_default_term(1), get_default_term(2)]

            # Distinct levels from students and receipts
            db_levels = [
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT education_level FROM students WHERE education_level IS NOT NULL AND education_level != ''"
                ).fetchall()
            ]
            rcp_levels = [
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT snapshot_education_level FROM receipts WHERE snapshot_education_level IS NOT NULL AND snapshot_education_level != ''"
                ).fetchall()
            ]
            std_levels = ["ปวช.1", "ปวช.2", "ปวช.3", "ปวส.1", "ปวส.2"]
            all_levels: List[str] = []
            for lvl in std_levels + db_levels + rcp_levels:
                lvl_clean = str(lvl).strip()
                if lvl_clean and lvl_clean not in all_levels:
                    all_levels.append(lvl_clean)

            # Distinct departments/majors from options, students, and receipts
            opt_depts = self.get_options("DEPARTMENT") or []
            stu_majors = [
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT major FROM students WHERE major IS NOT NULL AND major != ''"
                ).fetchall()
            ]
            rcp_majors = [
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT snapshot_major FROM receipts WHERE snapshot_major IS NOT NULL AND snapshot_major != ''"
                ).fetchall()
            ]
            all_depts: List[str] = []
            for d in opt_depts + stu_majors + rcp_majors:
                d_clean = str(d).strip()
                if d_clean and d_clean not in all_depts:
                    all_depts.append(d_clean)
            all_depts.sort()

            return {
                "terms": terms,
                "levels": all_levels,
                "departments": all_depts,
            }

    def get_dashboard_analytics(
        self,
        term_filter: str = "ALL",
        period_filter: str = "ALL",
        level_filter: str = "ALL",
        department_filter: str = "ALL",
    ) -> Dict[str, Any]:
        """
        Comprehensive financial & operational analytics for the Executive Dashboard.
        Supports filtering by term ('ALL', '1/2569'), period ('ALL', 'TODAY', 'THIS_WEEK', 'THIS_MONTH'),
        education level ('ALL', 'ปวช.1', 'ปวส.1', etc.), and department ('ALL', 'การบัญชี', etc.).
        """
        today = datetime.date.today()
        week_ago = today - datetime.timedelta(days=7)

        # 1. Base Query for Receipts with Term, Level, and Department Filters
        sql = "SELECT * FROM receipts WHERE 1=1"
        params: List[Any] = []

        if term_filter and term_filter not in ("ALL", "ทั้งหมด", ""):
            sql += " AND term_code = ?"
            params.append(term_filter.strip())

        if level_filter and level_filter not in ("ALL", "ทั้งหมด", "ทุกระดับชั้น", ""):
            lvl_clean = level_filter.strip()
            sql += " AND (snapshot_education_level = ? OR snapshot_education_level LIKE ? OR snapshot_class_group LIKE ?)"
            params.extend([lvl_clean, f"%{lvl_clean}%", f"%{lvl_clean}%"])

        if department_filter and department_filter not in ("ALL", "ทั้งหมด", "ทุกแผนกวิชา", ""):
            dept_clean = department_filter.strip()
            sql += " AND (snapshot_department = ? OR snapshot_major = ? OR snapshot_department LIKE ? OR snapshot_major LIKE ? OR snapshot_class_group LIKE ?)"
            params.extend([dept_clean, dept_clean, f"%{dept_clean}%", f"%{dept_clean}%", f"%{dept_clean}%"])

        sql += " ORDER BY id DESC"

        # 2. Student Aggregations Filtered by Term (via student_enrollments), Level, and Department
        with self._connect() as conn:
            all_term_receipts = [dict(r) for r in conn.execute(sql, params).fetchall()]

            active_term = self._get_active_term_code_conn(conn)
            has_specific_term = bool(term_filter and term_filter not in ("ALL", "ทั้งหมด", ""))
            eff_term = term_filter.strip() if has_specific_term else active_term
            is_active_term = (eff_term == active_term)

            paid_expr = "COALESCE(se.paid_amount, s.paid_amount)" if is_active_term else "COALESCE(se.paid_amount, 0.0)"
            status_expr = (
                "COALESCE(se.payment_status, s.status)"
                if is_active_term
                else "COALESCE(se.payment_status, CASE WHEN COALESCE(se.total_fee, s.total_fee) <= 0 THEN 'PAID' ELSE 'UNPAID' END)"
            )
            academic_cond = (
                "(COALESCE(s.academic_status, 'ACTIVE') = 'ACTIVE' OR se.id IS NOT NULL)"
                if (has_specific_term and not is_active_term)
                else "COALESCE(s.academic_status, 'ACTIVE') = 'ACTIVE'"
            )

            stu_sql = f"""
                SELECT
                    COUNT(*) as total_cnt,
                    COALESCE(SUM(COALESCE(se.total_fee, s.total_fee)), 0.0) as tf,
                    COALESCE(SUM({paid_expr}), 0.0) as pa,
                    COALESCE(SUM(CASE WHEN {status_expr} = 'PAID' THEN 1 ELSE 0 END), 0) as paid_cnt,
                    COALESCE(SUM(CASE WHEN {status_expr} = 'PARTIAL' THEN 1 ELSE 0 END), 0) as partial_cnt,
                    COALESCE(SUM(CASE WHEN {status_expr} = 'UNPAID' THEN 1 ELSE 0 END), 0) as unpaid_cnt
                FROM students s
                LEFT JOIN student_enrollments se
                  ON se.student_id = s.id AND se.term_code = ?
                WHERE {academic_cond}
            """
            stu_params: List[Any] = [eff_term]

            if level_filter and level_filter not in ("ALL", "ทั้งหมด", "ทุกระดับชั้น", ""):
                lvl_clean = level_filter.strip()
                stu_sql += " AND (s.education_level = ? OR s.education_level LIKE ? OR s.class_group LIKE ?)"
                stu_params.extend([lvl_clean, f"%{lvl_clean}%", f"%{lvl_clean}%"])

            if department_filter and department_filter not in ("ALL", "ทั้งหมด", "ทุกแผนกวิชา", ""):
                dept_clean = department_filter.strip()
                stu_sql += " AND (s.major = ? OR s.faculty = ? OR s.major LIKE ? OR s.faculty LIKE ? OR s.class_group LIKE ?)"
                stu_params.extend([dept_clean, dept_clean, f"%{dept_clean}%", f"%{dept_clean}%", f"%{dept_clean}%"])

            stu_row = conn.execute(stu_sql, stu_params).fetchone()

        # 3. Filter Receipts by Period & Calculate Today, Monthly, and All-Time Totals
        period_clean = (period_filter or "ALL").upper()
        filtered_receipts: List[Dict[str, Any]] = []
        today_income = 0.0
        today_receipt_count = 0
        month_income = 0.0
        month_receipt_count = 0
        all_time_income = 0.0
        all_time_receipt_count = 0

        for r in all_term_receipts:
            d = self._parse_receipt_date_obj(r.get("receipt_date"))
            amt = float(r.get("net_total_amount") or 0.0)
            is_valid = (r.get("status") == "ISSUED")

            if is_valid:
                all_time_income += amt
                all_time_receipt_count += 1

                # Track today's stats (for active term/level/dept)
                if d == today:
                    today_income += amt
                    today_receipt_count += 1

                # Track monthly stats (for active term/level/dept)
                if d is not None and d.year == today.year and d.month == today.month:
                    month_income += amt
                    month_receipt_count += 1

            # Match period filter
            if period_clean in ("TODAY", "วันนี้"):
                if d == today:
                    filtered_receipts.append(r)
            elif period_clean in ("THIS_WEEK", "7 วันล่าสุด", "WEEK"):
                if d is not None and d >= week_ago:
                    filtered_receipts.append(r)
            elif period_clean in ("THIS_MONTH", "เดือนนี้", "MONTH"):
                if d is not None and d.year == today.year and d.month == today.month:
                    filtered_receipts.append(r)
            else:
                filtered_receipts.append(r)

        # 4. Aggregations on Filtered Receipts
        total_income = 0.0
        receipt_count = 0
        void_receipt_count = 0
        method_map: Dict[str, Dict[str, Any]] = {}
        level_map: Dict[str, Dict[str, Any]] = {}
        dept_map: Dict[str, Dict[str, Any]] = {}
        valid_receipt_ids: List[int] = []

        for r in filtered_receipts:
            status = r.get("status", "ISSUED")
            amt = float(r.get("net_total_amount") or 0.0)

            if status == "ISSUED":
                total_income += amt
                receipt_count += 1
                valid_receipt_ids.append(r["id"])

                # Group by payment method
                pm = r.get("payment_method") or "เงินสด (Cash)"
                if pm not in method_map:
                    method_map[pm] = {"name": pm, "amount": 0.0, "count": 0}
                method_map[pm]["amount"] += amt
                method_map[pm]["count"] += 1

                # Group by education level
                lvl = r.get("snapshot_education_level") or "ปวช.1"
                if lvl not in level_map:
                    level_map[lvl] = {"level": lvl, "amount": 0.0, "count": 0}
                level_map[lvl]["amount"] += amt
                level_map[lvl]["count"] += 1

                # Group by department/major
                dept = r.get("snapshot_major") or r.get("snapshot_department") or "ทั่วไป"
                if dept not in dept_map:
                    dept_map[dept] = {"name": dept, "amount": 0.0, "count": 0}
                dept_map[dept]["amount"] += amt
                dept_map[dept]["count"] += 1

            elif status == "VOIDED":
                void_receipt_count += 1

        total_income = round(total_income, 2)
        today_income = round(today_income, 2)
        month_income = round(month_income, 2)
        all_time_income = round(all_time_income, 2)
        avg_receipt_amount = round(total_income / receipt_count, 2) if receipt_count > 0 else 0.0

        # Build list for payment methods
        by_payment_method: List[Dict[str, Any]] = []
        for m_data in method_map.values():
            pct = round((m_data["amount"] / total_income * 100.0), 1) if total_income > 0 else 0.0
            by_payment_method.append({
                "name": m_data["name"],
                "amount": round(m_data["amount"], 2),
                "count": m_data["count"],
                "percent": pct,
            })
        by_payment_method.sort(key=lambda x: x["amount"], reverse=True)

        # Build list for education levels
        by_education_level: List[Dict[str, Any]] = []
        for l_data in level_map.values():
            pct = round((l_data["amount"] / total_income * 100.0), 1) if total_income > 0 else 0.0
            by_education_level.append({
                "level": l_data["level"],
                "amount": round(l_data["amount"], 2),
                "count": l_data["count"],
                "percent": pct,
            })
        by_education_level.sort(key=lambda x: x["amount"], reverse=True)

        # Build list for departments
        by_department: List[Dict[str, Any]] = []
        for d_data in dept_map.values():
            pct = round((d_data["amount"] / total_income * 100.0), 1) if total_income > 0 else 0.0
            by_department.append({
                "name": d_data["name"],
                "amount": round(d_data["amount"], 2),
                "count": d_data["count"],
                "percent": pct,
            })
        by_department.sort(key=lambda x: x["amount"], reverse=True)

        # 5. Top 5 Fee Items
        top_fee_items: List[Dict[str, Any]] = []
        if valid_receipt_ids:
            with self._connect() as conn:
                item_counts: Dict[str, Dict[str, Any]] = {}
                for i in range(0, len(valid_receipt_ids), 900):
                    chunk = valid_receipt_ids[i : i + 900]
                    placeholders = ",".join("?" for _ in chunk)
                    fee_sql = f"""
                        SELECT item_name, 
                               COALESCE(SUM(quantity), 0) as qty, 
                               COALESCE(SUM(line_total), 0.0) as total
                        FROM receipt_items
                        WHERE receipt_id IN ({placeholders})
                        GROUP BY item_name
                    """
                    for fr in conn.execute(fee_sql, chunk).fetchall():
                        iname = fr["item_name"]
                        if iname not in item_counts:
                            item_counts[iname] = {"item_name": iname, "qty": 0.0, "total": 0.0}
                        item_counts[iname]["qty"] += float(fr["qty"])
                        item_counts[iname]["total"] += float(fr["total"])

                sorted_fees = sorted(item_counts.values(), key=lambda x: x["total"], reverse=True)[:5]
                for fr in sorted_fees:
                    f_total = round(float(fr["total"]), 2)
                    f_pct = round((f_total / total_income * 100.0), 1) if total_income > 0 else 0.0
                    top_fee_items.append({
                        "item_name": fr["item_name"],
                        "quantity": int(fr["qty"]) if float(fr["qty"]).is_integer() else float(fr["qty"]),
                        "total": f_total,
                        "percent": f_pct,
                    })

        # 6. Student & Tuition Stats
        total_stu = int(stu_row["total_cnt"] or 0)
        tf = round(float(stu_row["tf"] or 0.0), 2)
        pa = round(float(stu_row["pa"] or 0.0), 2)
        paid_stu = int(stu_row["paid_cnt"] or 0)
        partial_stu = int(stu_row["partial_cnt"] or 0)
        unpaid_stu = int(stu_row["unpaid_cnt"] or 0)
        outstanding_ar = max(0.0, round(tf - pa, 2))
        collection_rate = round((pa / tf * 100.0), 1) if tf > 0 else 0.0

        # Recent 15 receipts
        recent_receipts = filtered_receipts[:15]

        period_labels = {
            "ALL": "ข้อมูลทั้งหมด",
            "TODAY": "วันนี้",
            "THIS_WEEK": "7 วันล่าสุด",
            "THIS_MONTH": "เดือนนี้",
        }
        active_period_label = period_labels.get(period_clean, period_clean)

        thai_months = [
            "", "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
            "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"
        ]
        thai_month_name = thai_months[today.month] if 1 <= today.month <= 12 else ""
        thai_year_num = today.year + 543
        month_label_thai = f"{thai_month_name} {thai_year_num}"

        return {
            "term_filter": term_filter,
            "period_filter": period_filter,
            "period_label": active_period_label,
            "level_filter": level_filter,
            "department_filter": department_filter,
            "level_label": level_filter if level_filter not in ("ALL", "ทั้งหมด", "") else "ทุกระดับชั้น",
            "department_label": department_filter if department_filter not in ("ALL", "ทั้งหมด", "") else "ทุกแผนกวิชา",
            "total_income": total_income,
            "receipt_count": receipt_count,
            "void_receipt_count": void_receipt_count,
            "today_income": today_income,
            "today_receipt_count": today_receipt_count,
            "month_income": month_income,
            "month_receipt_count": month_receipt_count,
            "month_label_thai": month_label_thai,
            "all_time_income": all_time_income,
            "all_time_receipt_count": all_time_receipt_count,
            "avg_receipt_amount": avg_receipt_amount,
            "student_count": total_stu,
            "paid_student_count": paid_stu,
            "partial_student_count": partial_stu,
            "unpaid_student_count": unpaid_stu,
            "total_tuition_expected": tf,
            "total_tuition_collected": pa,
            "outstanding_receivables": outstanding_ar,
            "collection_rate_percent": collection_rate,
            "by_payment_method": by_payment_method,
            "by_education_level": by_education_level,
            "by_department": by_department,
            "top_fee_items": top_fee_items,
            "recent_receipts": recent_receipts,
        }

    def get_dashboard_summary(self, term_code: Optional[str] = None) -> Dict[str, Any]:
        clean_term = (term_code or "").strip()
        has_term_filter = bool(clean_term and clean_term.upper() != "ALL" and clean_term != "ทั้งหมด")
        with self._connect() as conn:
            active_term = self._get_active_term_code_conn(conn)
            eff_term = clean_term if has_term_filter else active_term
            is_active_term = (eff_term == active_term)

            if has_term_filter:
                inc_row = conn.execute(
                    "SELECT COUNT(*) as cnt, COALESCE(SUM(net_total_amount), 0.0) as total FROM receipts WHERE status = 'ISSUED' AND term_code = ?",
                    (eff_term,),
                ).fetchone()
                void_cnt = conn.execute(
                    "SELECT COUNT(*) as cnt FROM receipts WHERE status = 'VOIDED' AND term_code = ?",
                    (eff_term,),
                ).fetchone()["cnt"]
            else:
                inc_row = conn.execute(
                    "SELECT COUNT(*) as cnt, COALESCE(SUM(net_total_amount), 0.0) as total FROM receipts WHERE status = 'ISSUED'"
                ).fetchone()
                void_cnt = conn.execute(
                    "SELECT COUNT(*) as cnt FROM receipts WHERE status = 'VOIDED'"
                ).fetchone()["cnt"]

            paid_expr = "COALESCE(se.paid_amount, s.paid_amount)" if is_active_term else "COALESCE(se.paid_amount, 0.0)"
            status_expr = (
                "COALESCE(se.payment_status, s.status)"
                if is_active_term
                else "COALESCE(se.payment_status, CASE WHEN COALESCE(se.total_fee, s.total_fee) <= 0 THEN 'PAID' ELSE 'UNPAID' END)"
            )
            academic_cond = (
                "(COALESCE(s.academic_status, 'ACTIVE') = 'ACTIVE' OR se.id IS NOT NULL)"
                if (has_term_filter and not is_active_term)
                else "COALESCE(s.academic_status, 'ACTIVE') = 'ACTIVE'"
            )

            stu_row = conn.execute(
                f"""
                SELECT
                    COUNT(*) as cnt,
                    COALESCE(SUM(COALESCE(se.total_fee, s.total_fee)), 0.0) as tf,
                    COALESCE(SUM({paid_expr}), 0.0) as pa,
                    COALESCE(SUM(CASE WHEN {status_expr} != 'PAID' THEN 1 ELSE 0 END), 0) as unpaid_cnt
                FROM students s
                LEFT JOIN student_enrollments se
                  ON se.student_id = s.id AND se.term_code = ?
                WHERE {academic_cond}
                """,
                (eff_term,),
            ).fetchone()

        total_income = float(inc_row["total"])
        total_fee = float(stu_row["tf"])
        paid_fee = float(stu_row["pa"])
        unpaid_cnt = int(stu_row["unpaid_cnt"] or 0)
        outstanding_ar = max(0.0, round(total_fee - paid_fee, 2))

        return {
            "term_code": eff_term,
            "total_income": total_income,
            "total_expense": 0.0,
            "net_balance": total_income,
            "receipt_count": inc_row["cnt"],
            "void_receipt_count": void_cnt,
            "student_count": stu_row["cnt"],
            "unpaid_student_count": unpaid_cnt,
            "total_tuition_expected": total_fee,
            "total_tuition_collected": paid_fee,
            "outstanding_receivables": outstanding_ar,
            "budget_allocated": total_fee,
            "budget_spent": paid_fee,
            "pending_requisitions": unpaid_cnt,
        }

    def get_daily_closing_summary(
        self,
        date_prefix: str = None,
        date_from: str = "",
        date_to: str = "",
    ) -> Dict[str, Any]:
        target_date = date_prefix if date_prefix is not None else datetime.datetime.now().strftime("%Y-%m-%d")
        receipts = self.get_receipts(
            status_filter="ISSUED",
            date_prefix=target_date,
            date_from=date_from,
            date_to=date_to,
        )

        income_total = 0.0
        by_method: Dict[str, float] = {}
        by_fee_item: Dict[str, float] = {}

        for r in receipts:
            amt = float(r.get("net_total_amount") or 0.0)
            method = r.get("payment_method") or "เงินสด (Cash)"
            income_total += amt
            by_method[method] = round(by_method.get(method, 0.0) + amt, 2)
            for it in r.get("items", []):
                iname = it.get("item_name") or "ค่าธรรมเนียมการศึกษา"
                by_fee_item[iname] = round(by_fee_item.get(iname, 0.0) + float(it.get("line_total") or 0.0), 2)

        display_date = target_date or "ทั้งหมด"
        if date_from and date_to:
            display_date = f"{format_receipt_date_thai(date_from)} - {format_receipt_date_thai(date_to)}"
        elif target_date and target_date not in ("ALL", "ทั้งหมด"):
            display_date = format_receipt_date_thai(target_date)

        return {
            "date": display_date,
            "tx_count": len(receipts),
            "income_total": round(income_total, 2),
            "expense_total": 0.0,
            "net_daily": round(income_total, 2),
            "income_by_method": by_method,
            "income_by_fee_item": by_fee_item,
            "transactions": receipts,
        }


    # ------------------------------------------------------------------
    # Student CRUD (Create, Read, Update, Delete, + Bulk Excel/CSV Import)
    # ------------------------------------------------------------------
    def get_distinct_student_years(self) -> List[str]:
        """Returns available admission / cohort years dynamically based on current Buddhist year."""
        found = set()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT substr(student_code, 1, 2) AS yr FROM students WHERE length(student_code) >= 2 ORDER BY yr DESC"
            ).fetchall()
            for r in rows:
                pfx = str(r["yr"]).strip()
                if pfx.isdigit() and len(pfx) == 2:
                    found.add(pfx)
        curr_be = int(get_current_buddhist_year())
        century = curr_be // 100
        for offset in range(4):
            found.add(f"{(curr_be - offset) % 100:02d}")
        sorted_pfx = sorted(list(found), reverse=True)
        return [f"ปี {century}{p} (รุ่น {p})" for p in sorted_pfx]

    def _build_students_where(
        self,
        search: str = "",
        status_filter: str = "ALL",
        level_filter: str = "ALL",
        dept_filter: str = "ALL",
        major_filter: str = "ALL",
        year_level_filter: str = "ALL",
        admission_year_filter: str = "ALL",
        year_filter: str = "ALL",
        include_graduated: bool = False,
        academic_status_filter: Optional[str] = None,
        status_expr: str = "s.status",
        is_historical_term: bool = False,
    ) -> Tuple[str, List[Any]]:
        where_sql = " WHERE 1=1"
        params: List[Any] = []

        acad_f = (academic_status_filter or "").strip().upper()
        if acad_f in ("GRADUATED", "จบการศึกษา"):
            where_sql += " AND COALESCE(s.academic_status, 'ACTIVE') = 'GRADUATED'"
        elif acad_f in ("INACTIVE",):
            where_sql += " AND COALESCE(s.academic_status, 'ACTIVE') = 'INACTIVE'"
        elif acad_f in ("ALL", "ทั้งหมด") or include_graduated:
            pass
        else:
            if is_historical_term:
                where_sql += " AND (COALESCE(s.academic_status, 'ACTIVE') = 'ACTIVE' OR se.id IS NOT NULL)"
            else:
                where_sql += " AND COALESCE(s.academic_status, 'ACTIVE') = 'ACTIVE'"

        search_clean = (search or "").strip()
        if search_clean:
            q = f"%{search_clean}%"
            where_sql += " AND (s.student_code LIKE ? OR s.full_name LIKE ? OR s.faculty LIKE ? OR s.major LIKE ? OR s.class_group LIKE ?)"
            params.extend([q, q, q, q, q])
        if status_filter and status_filter not in ("ALL", "ทั้งหมด"):
            where_sql += f" AND {status_expr} = ?"
            params.append(status_filter)
        if level_filter and level_filter not in ("ALL", "ทุกระดับชั้น", "ทุกชั้นปี"):
            where_sql += " AND (s.class_group LIKE ? OR s.education_level LIKE ?)"
            params.extend([f"%{level_filter}%", f"%{level_filter}%"])
        if dept_filter and dept_filter not in ("ALL", "ทุกคณะ", "ทุกแผนกวิชา"):
            where_sql += " AND (s.faculty = ? OR s.major = ?)"
            params.extend([dept_filter, dept_filter])
        if major_filter and major_filter not in ("ALL", "ทุกสาขาวิชา", "ทุกแผนกวิชา"):
            where_sql += " AND s.major = ?"
            params.append(major_filter)

        # Filter by year level (ชั้นปี เช่น ปี 1, ปี 2, ปี 3, ปี 4)
        eff_yr_lvl = year_level_filter
        if (not eff_yr_lvl or eff_yr_lvl in ("ALL", "ทั้งหมด")) and year_filter and year_filter not in ("ALL", "ทั้งหมด"):
            eff_yr_lvl = year_filter

        if eff_yr_lvl and eff_yr_lvl not in ("ALL", "ทั้งหมด", "ทุกชั้นปี"):
            m = re.search(r"(\d+)", str(eff_yr_lvl))
            if m:
                target_yr = int(m.group(1))
                where_sql += " AND (s.year_level = ? OR (COALESCE(s.year_level, 0) = 0 AND (s.class_group LIKE ? OR s.education_level LIKE ?)))"
                params.extend([target_yr, f"%{target_yr}/%", f"%.{target_yr}%"])
            else:
                where_sql += " AND (s.class_group LIKE ? OR s.education_level LIKE ?)"
                params.extend([f"%{eff_yr_lvl}%", f"%{eff_yr_lvl}%"])

        # Filter by admission / cohort year (ปีที่เข้าศึกษา / รุ่น เช่น ปี 2569 (รุ่น 69) -> รหัสขึ้นต้น 69)
        if admission_year_filter and admission_year_filter not in ("ALL", "ทั้งหมด", "ทุกรุ่น", "ทุกปีการศึกษา"):
            digits = re.findall(r"\d+", str(admission_year_filter))
            cohort = None
            for d in digits:
                if len(d) == 4 and (d.startswith("25") or d.startswith("20")):
                    cohort = d[-2:]
                    break
                elif len(d) == 2:
                    cohort = d
                    break
            if not cohort and digits:
                cohort = digits[0]
            if cohort:
                where_sql += " AND s.student_code LIKE ?"
                params.append(f"{cohort}%")

        return where_sql, params

    @staticmethod
    def _format_student_row(row: sqlite3.Row, eff_term: str) -> Dict[str, Any]:
        d = dict(row)
        if "_eff_total_fee" in d:
            d["total_fee"] = d.pop("_eff_total_fee")
        if "_eff_paid_amount" in d:
            d["paid_amount"] = d.pop("_eff_paid_amount")
        if "_eff_status" in d:
            d["status"] = d.pop("_eff_status")
        d.setdefault("education_level", "ปวช.1")
        d.setdefault("class_group", "ปวช.1/1")
        d.setdefault("registered_credits", 20)
        d.setdefault("academic_status", "ACTIVE")
        d.setdefault("graduated_year", "")
        d["term_code"] = eff_term
        d["total_fee"] = round(float(d.get("total_fee") or 0.0), 2)
        d["paid_amount"] = round(float(d.get("paid_amount") or 0.0), 2)
        d["balance"] = max(0.0, round(d["total_fee"] - d["paid_amount"], 2))
        return d

    def _resolve_student_term_expressions_conn(
        self, conn: sqlite3.Connection, term_code: Optional[str]
    ) -> Tuple[str, bool, bool, str, str]:
        """Resolves (eff_term, has_explicit_term, is_active_term, paid_expr, status_expr) for student queries."""
        active_term = self._get_active_term_code_conn(conn)
        tc_in = (term_code or "").strip()
        has_explicit_term = bool(tc_in and tc_in.upper() != "ALL" and tc_in != "ทั้งหมด")
        eff_term = tc_in if has_explicit_term else active_term
        is_active_term = eff_term == active_term
        paid_expr = "COALESCE(se.paid_amount, s.paid_amount)" if is_active_term else "COALESCE(se.paid_amount, 0.0)"
        status_expr = (
            "COALESCE(se.payment_status, s.status)"
            if is_active_term
            else "COALESCE(se.payment_status, CASE WHEN COALESCE(se.total_fee, s.total_fee) <= 0 THEN 'PAID' ELSE 'UNPAID' END)"
        )
        return eff_term, has_explicit_term, is_active_term, paid_expr, status_expr

    def count_students(
        self,
        search: str = "",
        status_filter: str = "ALL",
        level_filter: str = "ALL",
        dept_filter: str = "ALL",
        major_filter: str = "ALL",
        year_level_filter: str = "ALL",
        admission_year_filter: str = "ALL",
        year_filter: str = "ALL",
        term_code: Optional[str] = None,
        include_graduated: bool = False,
        academic_status_filter: Optional[str] = None,
    ) -> int:
        with self._connect() as conn:
            eff_term, has_explicit_term, is_active_term, _paid_expr, status_expr = (
                self._resolve_student_term_expressions_conn(conn, term_code)
            )
            where_sql, params = self._build_students_where(
                search=search,
                status_filter=status_filter,
                level_filter=level_filter,
                dept_filter=dept_filter,
                major_filter=major_filter,
                year_level_filter=year_level_filter,
                admission_year_filter=admission_year_filter,
                year_filter=year_filter,
                include_graduated=include_graduated,
                academic_status_filter=academic_status_filter,
                status_expr=status_expr,
                is_historical_term=(has_explicit_term and not is_active_term),
            )
            row = conn.execute(
                f"""
                SELECT COUNT(*) as c
                FROM students s
                LEFT JOIN student_enrollments se
                  ON se.student_id = s.id AND se.term_code = ?
                {where_sql}
                """,
                [eff_term, *params],
            ).fetchone()
            return int(row["c"] or 0)

    def get_student_by_code(self, student_code: str, term_code: Optional[str] = None) -> Optional[Dict[str, Any]]:
        clean = (student_code or "").strip()
        if not clean:
            return None
        with self._connect() as conn:
            eff_term, _has_explicit, _is_active, paid_expr, status_expr = (
                self._resolve_student_term_expressions_conn(conn, term_code)
            )
            r = conn.execute(
                f"""
                SELECT s.*,
                       COALESCE(se.total_fee, s.total_fee) AS _eff_total_fee,
                       {paid_expr} AS _eff_paid_amount,
                       {status_expr} AS _eff_status
                FROM students s
                LEFT JOIN student_enrollments se
                  ON se.student_id = s.id AND se.term_code = ?
                WHERE s.student_code = ?
                LIMIT 1
                """,
                (eff_term, clean),
            ).fetchone()
            if not r:
                return None
            return self._format_student_row(r, eff_term)

    def get_students_by_codes(self, student_codes: List[str], term_code: Optional[str] = None) -> List[Dict[str, Any]]:
        clean_codes = [str(c).strip() for c in student_codes if str(c).strip()]
        if not clean_codes:
            return []
        result = []
        with self._connect() as conn:
            eff_term, _has_explicit, _is_active, paid_expr, status_expr = (
                self._resolve_student_term_expressions_conn(conn, term_code)
            )
            for i in range(0, len(clean_codes), 900):
                chunk = clean_codes[i : i + 900]
                placeholders = ",".join("?" for _ in chunk)
                rows = conn.execute(
                    f"""
                    SELECT s.*,
                           COALESCE(se.total_fee, s.total_fee) AS _eff_total_fee,
                           {paid_expr} AS _eff_paid_amount,
                           {status_expr} AS _eff_status
                    FROM students s
                    LEFT JOIN student_enrollments se
                      ON se.student_id = s.id AND se.term_code = ?
                    WHERE s.student_code IN ({placeholders})
                    ORDER BY s.student_code ASC
                    """,
                    [eff_term, *chunk],
                ).fetchall()
                for r in rows:
                    result.append(self._format_student_row(r, eff_term))
        return result

    def get_students(
        self,
        search: str = "",
        status_filter: str = "ALL",
        level_filter: str = "ALL",
        dept_filter: str = "ALL",
        major_filter: str = "ALL",
        limit: Optional[int] = None,
        offset: int = 0,
        year_level_filter: str = "ALL",
        admission_year_filter: str = "ALL",
        year_filter: str = "ALL",
        term_code: Optional[str] = None,
        include_graduated: bool = False,
        academic_status_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            eff_term, has_explicit_term, is_active_term, paid_expr, status_expr = (
                self._resolve_student_term_expressions_conn(conn, term_code)
            )
            where_sql, params = self._build_students_where(
                search=search,
                status_filter=status_filter,
                level_filter=level_filter,
                dept_filter=dept_filter,
                major_filter=major_filter,
                year_level_filter=year_level_filter,
                admission_year_filter=admission_year_filter,
                year_filter=year_filter,
                include_graduated=include_graduated,
                academic_status_filter=academic_status_filter,
                status_expr=status_expr,
                is_historical_term=(has_explicit_term and not is_active_term),
            )
            query = f"""
                SELECT s.*,
                       COALESCE(se.total_fee, s.total_fee) AS _eff_total_fee,
                       {paid_expr} AS _eff_paid_amount,
                       {status_expr} AS _eff_status
                FROM students s
                LEFT JOIN student_enrollments se
                  ON se.student_id = s.id AND se.term_code = ?
                {where_sql}
                ORDER BY s.student_code ASC
            """
            query_params: List[Any] = [eff_term, *params]
            if limit is not None and limit > 0:
                query += " LIMIT ? OFFSET ?"
                query_params.extend([int(limit), max(0, int(offset))])

            rows = conn.execute(query, query_params).fetchall()
            return [self._format_student_row(r, eff_term) for r in rows]

    def add_student(
        self,
        student_code: str,
        full_name: str,
        citizen_id: str = "",
        faculty: str = "บริหารธุรกิจ / พาณิชยกรรม",
        major: str = "การบัญชี",
        year_level: int = 1,
        scholarship_type: str = "ปกติ (Regular)",
        total_fee: float = 950.0,
        phone: str = "",
        actor: str = "admin",
        role: str = "ADMIN",
        education_level: str = "ปวช.1",
        class_group: str = "ปวช.1/1",
        registered_credits: int = 20,
    ) -> bool:
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถเพิ่มข้อมูลนักศึกษาได้")
        code = (student_code or "").strip()
        name = (full_name or "").strip()
        if not code or not name:
            raise ValueError("กรุณากรอกรหัสประจำตัวนักศึกษาและชื่อ-นามสกุล")
        status = "PAID" if total_fee <= 0 else "UNPAID"
        derived_yr, derived_edu = derive_year_level_and_education_level(
            class_group, default_year=int(year_level), default_edu="ปวช.1"
        )
        eff_yr = int(year_level) if year_level != 1 else derived_yr
        eff_edu = derived_edu if (education_level in ("", "ปวช.1") and derived_edu) else (education_level.strip() or derived_edu)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO students
                (student_code, full_name, citizen_id, education_level, class_group, faculty, major, year_level, scholarship_type, registered_credits, total_fee, paid_amount, status, phone, academic_status, graduated_year)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.0, ?, ?, 'ACTIVE', '')
                """,
                (
                    code,
                    name,
                    (citizen_id or "").strip(),
                    eff_edu,
                    (class_group or "ปวช.1/1").strip(),
                    (faculty or "บริหารธุรกิจ / พาณิชยกรรม").strip(),
                    (major or "การบัญชี").strip(),
                    int(eff_yr),
                    scholarship_type,
                    int(registered_credits),
                    float(total_fee),
                    status,
                    (phone or "").strip(),
                ),
            )
            new_stu_id = cur.lastrowid
            active_term = self._get_active_term_code_conn(conn)
            self._ensure_term_exists_conn(conn, active_term, is_current=1)
            bal = max(0.0, round(float(total_fee), 2))
            conn.execute(
                """
                INSERT OR IGNORE INTO student_enrollments
                (student_id, term_code, registered_credits, total_fee, discount_amount, net_fee, paid_amount, balance_amount, payment_status, note)
                VALUES (?, ?, ?, ?, 0.0, ?, 0.0, ?, ?, '')
                """,
                (new_stu_id, active_term, int(registered_credits), float(total_fee), float(total_fee), bal, status),
            )
            conn.execute("INSERT OR IGNORE INTO master_options (category, option_value) VALUES ('FACULTY', ?)", (faculty.strip(),))
            conn.execute("INSERT OR IGNORE INTO master_options (category, option_value) VALUES ('DEPARTMENT', ?)", (major.strip(),))
            conn.execute("INSERT OR IGNORE INTO master_options (category, option_value) VALUES ('CLASS_LEVEL', ?)", (class_group.strip(),))
            conn.commit()
        for cat in ("FACULTY", "DEPARTMENT", "CLASS_LEVEL"):
            self._options_cache.pop(cat, None)
        self.data_version += 1
        self.log_audit(actor, role, "STUDENT_CREATE", code, f"Added student {name} [{class_group}] Year {eff_yr}")
        return True

    def update_student(
        self,
        student_code: str,
        full_name: str,
        faculty: str,
        major: str,
        class_group: str,
        year_level: Optional[int] = None,
        education_level: str = "",
        actor: str = "admin",
        role: str = "ADMIN",
        citizen_id: Optional[str] = None,
    ) -> bool:
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถแก้ไขข้อมูลนักศึกษาได้")
        code = (student_code or "").strip()
        if not code:
            raise ValueError("กรุณาเลือกหรือระบุรหัสประจำตัวนักศึกษาที่ต้องการแก้ไข")
        derived_yr, derived_edu = derive_year_level_and_education_level(class_group)
        eff_yr = int(year_level) if year_level is not None else derived_yr
        eff_edu = education_level.strip() if education_level else derived_edu
        with self._connect() as conn:
            if citizen_id is not None:
                cur = conn.execute(
                    """
                    UPDATE students
                    SET full_name = ?, citizen_id = ?, faculty = ?, major = ?, class_group = ?, education_level = ?, year_level = ?
                    WHERE student_code = ?
                    """,
                    (full_name.strip(), (citizen_id or "").strip(), faculty.strip(), major.strip(), class_group.strip(), eff_edu, eff_yr, code),
                )
            else:
                cur = conn.execute(
                    """
                    UPDATE students
                    SET full_name = ?, faculty = ?, major = ?, class_group = ?, education_level = ?, year_level = ?
                    WHERE student_code = ?
                    """,
                    (full_name.strip(), faculty.strip(), major.strip(), class_group.strip(), eff_edu, eff_yr, code),
                )
            if cur.rowcount == 0:
                raise ValueError(f"ไม่พบรหัสนักศึกษา {code}")
            conn.commit()
        self.data_version += 1
        self.log_audit(actor, role, "STUDENT_UPDATE", code, f"Updated student {full_name} [{class_group}] Year {eff_yr}")
        return True

    def delete_student(self, student_code: str, actor: str = "admin", role: str = "ADMIN") -> bool:
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถลบข้อมูลนักศึกษาได้")
        code = (student_code or "").strip()
        if not code:
            raise ValueError("กรุณาเลือกนักศึกษาที่ต้องการลบ")
        with self._connect() as conn:
            conn.execute("DELETE FROM students WHERE student_code = ?", (code,))
            conn.commit()
        self.data_version += 1
        self.log_audit(actor, role, "STUDENT_DELETE", code, f"Deleted student {code}")
        return True

    def bulk_import_students(
        self,
        file_path: str,
        actor: str,
        role: str,
        default_faculty: str = "บริหารธุรกิจ / พาณิชยกรรม",
        default_major: str = "การบัญชี",
        default_class_group: str = "ปวช.1/1",
    ) -> Dict[str, Any]:
        """
        Imports students from .csv or .xlsx and returns both counts AND the imported student dicts
        so the caller can immediately issue receipts for the whole imported file if desired!
        """
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถนำเข้าข้อมูลนักศึกษาได้")
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"ไม่พบไฟล์: {file_path}")

        ext = os.path.splitext(file_path)[1].lower()
        raw_rows: List[List[Any]] = []

        if ext == ".csv":
            content = None
            for enc in ("utf-8-sig", "utf-8", "cp874", "tis-620"):
                try:
                    with open(file_path, "r", encoding=enc) as f:
                        content = f.read()
                    break
                except (UnicodeDecodeError, UnicodeError):
                    continue
            if content is None:
                with open(file_path, "r", encoding="utf-8-sig", errors="replace") as f:
                    content = f.read()
            import io
            reader = csv.reader(io.StringIO(content))
            for idx, row in enumerate(reader):
                if idx == 0 and any("student" in str(c).lower() or "รหัส" in str(c) or "ชื่อ" in str(c) for c in row):
                    continue
                if row and str(row[0]).strip():
                    raw_rows.append(row)
        elif ext == ".xlsx":
            if openpyxl is None:
                raise RuntimeError("ต้องติดตั้งไลบรารี openpyxl เพื่อนำเข้าไฟล์ .xlsx")
            wb = openpyxl.load_workbook(file_path, data_only=True, read_only=True)
            ws = wb.active
            for idx, row in enumerate(ws.iter_rows(values_only=True)):
                if not row or row[0] is None:
                    continue
                if idx == 0 and ("student" in str(row[0]).lower() or "รหัส" in str(row[0]) or "ชื่อ" in str(row[0])):
                    continue
                raw_rows.append(list(row))
            wb.close()
        else:
            raise ValueError("รองรับเฉพาะไฟล์นามสกุล .csv หรือ .xlsx เท่านั้น")

        inserted = 0
        updated = 0
        imported_codes: List[str] = []
        seen_faculties = set()
        seen_majors = set()
        seen_classes = set()

        with self._connect() as conn:
            existing_map = {
                r["student_code"]: float(r["paid_amount"])
                for r in conn.execute("SELECT student_code, paid_amount FROM students").fetchall()
            }
            to_insert: List[Tuple[Any, ...]] = []
            to_update: List[Tuple[Any, ...]] = []

            conn.execute("BEGIN TRANSACTION;")
            try:
                for r in raw_rows:
                    code = str(r[0]).strip()
                    name = str(r[1]).strip() if len(r) > 1 and r[1] else "ไม่ระบุชื่อ"
                    cid = str(r[2]).strip() if len(r) > 2 and r[2] else ""
                    fac = str(r[3]).strip() if len(r) > 3 and r[3] else default_faculty
                    maj = str(r[4]).strip() if len(r) > 4 and r[4] else default_major
                    yr_raw = str(r[5]).strip() if len(r) > 5 and r[5] is not None else "1"
                    yr = int(yr_raw) if yr_raw.isdigit() else 1
                    sch = str(r[6]).strip() if len(r) > 6 and r[6] else "ปกติ (Regular)"
                    try:
                        fee = float(r[7]) if len(r) > 7 and r[7] is not None else 950.0
                    except ValueError:
                        fee = 950.0
                    phone = str(r[8]).strip() if len(r) > 8 and r[8] else ""
                    edu_lvl = str(r[9]).strip() if len(r) > 9 and r[9] else default_class_group
                    cls_grp = str(r[10]).strip() if len(r) > 10 and r[10] else default_class_group

                    if code in existing_map:
                        paid = existing_map[code]
                        st_status = "PAID" if paid >= fee else ("PARTIAL" if paid > 0 else "UNPAID")
                        to_update.append((name, cid, edu_lvl, cls_grp, fac, maj, yr, sch, fee, st_status, phone, code))
                        updated += 1
                    else:
                        st_status = "PAID" if fee <= 0 else "UNPAID"
                        to_insert.append((code, name, cid, edu_lvl, cls_grp, fac, maj, yr, sch, fee, st_status, phone))
                        existing_map[code] = 0.0
                        inserted += 1

                    imported_codes.append(code)
                    if fac:
                        seen_faculties.add(fac)
                    if maj:
                        seen_majors.add(maj)
                    if cls_grp:
                        seen_classes.add(cls_grp)

                if to_insert:
                    conn.executemany(
                        """
                        INSERT INTO students
                        (student_code, full_name, citizen_id, education_level, class_group, faculty, major, year_level, scholarship_type, total_fee, paid_amount, status, phone)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.0, ?, ?)
                        """,
                        to_insert,
                    )
                if to_update:
                    conn.executemany(
                        """
                        UPDATE students
                        SET full_name = ?, citizen_id = ?, education_level = ?, class_group = ?, faculty = ?, major = ?, year_level = ?, scholarship_type = ?, total_fee = ?, status = ?, phone = ?
                        WHERE student_code = ?
                        """,
                        to_update,
                    )

                if seen_faculties:
                    conn.executemany(
                        "INSERT OR IGNORE INTO master_options (category, option_value) VALUES ('FACULTY', ?)",
                        [(f,) for f in seen_faculties],
                    )
                if seen_majors:
                    conn.executemany(
                        "INSERT OR IGNORE INTO master_options (category, option_value) VALUES ('DEPARTMENT', ?)",
                        [(m,) for m in seen_majors],
                    )
                if seen_classes:
                    conn.executemany(
                        "INSERT OR IGNORE INTO master_options (category, option_value) VALUES ('CLASS_LEVEL', ?)",
                        [(c,) for c in seen_classes],
                    )
                # Ensure active term enrollments exist and match imported students' fees/statuses
                active_term = self._get_active_term_code_conn(conn)
                self._ensure_term_exists_conn(conn, active_term, is_current=1)
                if imported_codes:
                    for i in range(0, len(imported_codes), 900):
                        chunk = imported_codes[i : i + 900]
                        ph = ",".join("?" for _ in chunk)
                        imp_rows = conn.execute(
                            f"SELECT id, registered_credits, total_fee, paid_amount, status FROM students WHERE student_code IN ({ph})",
                            chunk,
                        ).fetchall()
                        for ir in imp_rows:
                            enr = conn.execute(
                                "SELECT id, paid_amount FROM student_enrollments WHERE student_id = ? AND term_code = ?",
                                (int(ir["id"]), active_term),
                            ).fetchone()
                            fee_val = round(float(ir["total_fee"] or 0.0), 2)
                            if enr:
                                paid_val = round(float(enr["paid_amount"] or 0.0), 2)
                                bal_val = max(0.0, round(fee_val - paid_val, 2))
                                st_val = _compute_payment_status(paid_val, fee_val)
                                conn.execute(
                                    """
                                    UPDATE student_enrollments
                                    SET total_fee = ?, net_fee = ?, balance_amount = ?, payment_status = ?
                                    WHERE id = ?
                                    """,
                                    (fee_val, fee_val, bal_val, st_val, int(enr["id"])),
                                )
                            else:
                                paid_val = round(float(ir["paid_amount"] or 0.0), 2)
                                bal_val = max(0.0, round(fee_val - paid_val, 2))
                                st_val = _compute_payment_status(paid_val, fee_val)
                                conn.execute(
                                    """
                                    INSERT OR IGNORE INTO student_enrollments
                                    (student_id, term_code, registered_credits, total_fee, discount_amount, net_fee, paid_amount, balance_amount, payment_status, note)
                                    VALUES (?, ?, ?, ?, 0.0, ?, ?, ?, ?, '')
                                    """,
                                    (int(ir["id"]), active_term, int(ir["registered_credits"] or 20), fee_val, fee_val, paid_val, bal_val, st_val),
                                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise

        for cat in ("FACULTY", "DEPARTMENT", "CLASS_LEVEL"):
            self._options_cache.pop(cat, None)
        self.data_version += 1
        self.log_audit(
            actor,
            role,
            "STUDENT_BULK_IMPORT",
            os.path.basename(file_path),
            f"Bulk imported {inserted + updated} students ({inserted} new, {updated} updated).",
        )
        return {
            "inserted": inserted,
            "updated": updated,
            "total": inserted + updated,
            "student_codes": imported_codes,
        }

    # ------------------------------------------------------------------
    # Automatic Student Year Promotion (เลื่อนชั้นปีอัตโนมัติ)
    # ------------------------------------------------------------------
    def _plan_student_promotions(
        self,
        conn: sqlite3.Connection,
        academic_year: Optional[str] = None,
        graduate_top_levels: bool = True,
        level_filter: str = "ALL",
        sample_limit: int = 10,
    ) -> Dict[str, Any]:
        eff_year = (str(academic_year).strip() if academic_year else "") or get_current_buddhist_year()
        sql = "SELECT * FROM students WHERE COALESCE(academic_status, 'ACTIVE') = 'ACTIVE'"
        params: List[Any] = []
        lvl_f = (level_filter or "").strip()
        if lvl_f and lvl_f not in ("ALL", "ทั้งหมด", "ทุกระดับชั้น", "ทุกชั้นปี"):
            sql += " AND (education_level LIKE ? OR class_group LIKE ?)"
            params.extend([f"%{lvl_f}%", f"%{lvl_f}%"])
        sql += " ORDER BY education_level ASC, class_group ASC, student_code ASC"

        rows = conn.execute(sql, params).fetchall()

        promoted_count = 0
        graduated_count = 0
        skipped_count = 0
        details: List[Dict[str, Any]] = []
        group_map: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
        promotion_summary: Dict[str, int] = {}
        graduation_summary: Dict[str, int] = {}

        for stu in rows:
            plan = compute_student_promotion(
                education_level=stu["education_level"],
                class_group=stu["class_group"],
                year_level=int(stu["year_level"] or 1),
                graduate_top_levels=graduate_top_levels,
            )
            action = plan["action"]
            item = {
                "student_id": int(stu["id"]),
                "student_code": str(stu["student_code"]),
                "full_name": str(stu["full_name"]),
                "from_education_level": plan["from_education_level"],
                "to_education_level": plan["to_education_level"],
                "from_class_group": plan["from_class_group"],
                "to_class_group": plan["to_class_group"],
                "from_year_level": int(plan["from_year_level"]),
                "to_year_level": int(plan["to_year_level"]),
                "action": action,
            }
            details.append(item)

            if action == "PROMOTE":
                promoted_count += 1
                pkey = f"{plan['from_education_level']} -> {plan['to_education_level']}"
                promotion_summary[pkey] = promotion_summary.get(pkey, 0) + 1
            elif action == "GRADUATE":
                graduated_count += 1
                gkey = plan["from_education_level"]
                graduation_summary[gkey] = graduation_summary.get(gkey, 0) + 1
            else:
                skipped_count += 1

            g_tuple = (action, plan["from_education_level"], plan["to_education_level"])
            if g_tuple not in group_map:
                group_map[g_tuple] = {
                    "from_level": plan["from_education_level"],
                    "to_level": plan["to_education_level"],
                    "action": action,
                    "count": 0,
                    "samples": [],
                }
            group_map[g_tuple]["count"] += 1
            if len(group_map[g_tuple]["samples"]) < sample_limit:
                group_map[g_tuple]["samples"].append(
                    {
                        "student_code": item["student_code"],
                        "full_name": item["full_name"],
                        "from_education_level": item["from_education_level"],
                        "to_education_level": item["to_education_level"],
                        "from_class_group": item["from_class_group"],
                        "to_class_group": item["to_class_group"],
                        "from_year_level": item["from_year_level"],
                        "to_year_level": item["to_year_level"],
                        "action": action,
                    }
                )

        action_order = {"PROMOTE": 0, "GRADUATE": 1, "SKIP": 2}
        transitions = sorted(
            group_map.values(),
            key=lambda g: (action_order.get(g["action"], 9), g["from_level"]),
        )

        return {
            "academic_year": eff_year,
            "total_active": len(rows),
            "promoted_count": promoted_count,
            "graduated_count": graduated_count,
            "skipped_count": skipped_count,
            "transitions": transitions,
            "promotion_summary": promotion_summary,
            "graduation_summary": graduation_summary,
            "details": details,
            "executed": False,
        }

    def preview_promote_students(
        self,
        academic_year: Optional[str] = None,
        graduate_top_levels: bool = True,
        level_filter: str = "ALL",
    ) -> Dict[str, Any]:
        """Dry-run preview of automatic student year promotion without modifying any database rows."""
        with self._connect() as conn:
            return self._plan_student_promotions(
                conn,
                academic_year=academic_year,
                graduate_top_levels=graduate_top_levels,
                level_filter=level_filter,
            )

    def promote_students(
        self,
        actor: str = "admin",
        role: str = "ADMIN",
        academic_year: Optional[str] = None,
        graduate_top_levels: bool = True,
        level_filter: str = "ALL",
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """
        Atomically promotes active students to the next academic year level:
        - ปวช.1 -> ปวช.2, ปวช.2 -> ปวช.3, ปวส.1 -> ปวส.2, ทล.บ.1 -> ทล.บ.2
        - Marks top-level students (ปวช.3, ปวส.2, ทล.บ.2) as academic_status='GRADUATED'
          while preserving 100% of their receipts and historical student_enrollments.
        """
        if dry_run:
            return self.preview_promote_students(
                academic_year=academic_year,
                graduate_top_levels=graduate_top_levels,
                level_filter=level_filter,
            )
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถเลื่อนชั้นปีนักศึกษาได้")

        with self._connect() as conn:
            conn.execute("BEGIN TRANSACTION;")
            try:
                plan = self._plan_student_promotions(
                    conn,
                    academic_year=academic_year,
                    graduate_top_levels=graduate_top_levels,
                    level_filter=level_filter,
                )
                eff_year = plan["academic_year"]
                new_classes = set()

                for item in plan["details"]:
                    if item["action"] == "PROMOTE":
                        conn.execute(
                            """
                            UPDATE students
                            SET education_level = ?, class_group = ?, year_level = ?
                            WHERE id = ?
                            """,
                            (
                                item["to_education_level"],
                                item["to_class_group"],
                                int(item["to_year_level"]),
                                int(item["student_id"]),
                            ),
                        )
                        if item["to_class_group"]:
                            new_classes.add(item["to_class_group"])
                    elif item["action"] == "GRADUATE":
                        conn.execute(
                            """
                            UPDATE students
                            SET academic_status = 'GRADUATED', graduated_year = ?
                            WHERE id = ?
                            """,
                            (eff_year, int(item["student_id"])),
                        )

                if new_classes:
                    conn.executemany(
                        "INSERT OR IGNORE INTO master_options (category, option_value) VALUES ('CLASS_LEVEL', ?)",
                        [(c,) for c in sorted(new_classes)],
                    )

                conn.commit()
            except Exception:
                conn.rollback()
                raise

        plan["executed"] = True
        self._options_cache.pop("CLASS_LEVEL", None)
        self.data_version += 1

        summary_parts = [f"{k}: {v}" for k, v in plan["promotion_summary"].items()]
        grad_parts = [f"{k}: {v}" for k, v in plan["graduation_summary"].items()]
        detail_msg = (
            f"Promoted {plan['promoted_count']} students ({', '.join(summary_parts) or 'none'}), "
            f"graduated {plan['graduated_count']} ({', '.join(grad_parts) or 'none'}), "
            f"skipped {plan['skipped_count']}."
        )
        self.log_audit(actor, role, "STUDENT_PROMOTE", eff_year, detail_msg)
        return plan

    def get_distinct_student_departments(self) -> List[str]:
        return self.get_options("DEPARTMENT")

    def get_transactions(self, tx_type: str = "ALL", search: str = "") -> List[Dict[str, Any]]:
        return self.get_receipts(search=search)

    def void_transaction(self, tx_code: str, reason: str, actor: str, role: str) -> bool:
        return self.void_receipt(tx_code, reason, actor, role)

    # ------------------------------------------------------------------
    # Course Registration (บัตรลงทะเบียนรายวิชา อศท.28)
    # ------------------------------------------------------------------
    def get_course_catalog(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM course_catalog ORDER BY sort_order ASC, id ASC").fetchall()
            return [dict(r) for r in rows]

    def upsert_course_catalog(
        self,
        course_code: str,
        course_name: str,
        theory_hours: int = 0,
        practice_hours: int = 2,
        credits: int = 1,
        major: str = "เทคโนโลยีธุรกิจดิจิทัล",
        class_level: str = "ปวช.1",
        actor: str = "admin",
        role: str = "ADMIN",
    ) -> bool:
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถแก้ไขรายวิชาในระบบได้")
        code = (course_code or "").strip()
        name = (course_name or "").strip()
        if not code or not name:
            raise ValueError("กรุณากรอกรหัสวิชาและชื่อวิชา")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO course_catalog (course_code, course_name, theory_hours, practice_hours, credits, major, class_level)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(course_code) DO UPDATE SET
                    course_name = excluded.course_name,
                    theory_hours = excluded.theory_hours,
                    practice_hours = excluded.practice_hours,
                    credits = excluded.credits,
                    major = excluded.major,
                    class_level = excluded.class_level
                """,
                (code, name, int(theory_hours), int(practice_hours), int(credits), major.strip(), class_level.strip()),
            )
            conn.commit()
        self.data_version += 1
        self.log_audit(actor, role, "COURSE_UPSERT", code, f"Saved course {code} {name} ({theory_hours}-{practice_hours}-{credits})")
        return True

    def delete_course_catalog(
        self,
        course_code: str,
        actor: str = "admin",
        role: str = "ADMIN",
    ) -> bool:
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถลบรายวิชาในระบบได้")
        code = (course_code or "").strip()
        if not code:
            return False
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM course_catalog WHERE course_code = ?", (code,))
            conn.commit()
            deleted = cur.rowcount > 0
        if deleted:
            self.data_version += 1
            self.log_audit(actor, role, "COURSE_DELETE", code, f"Deleted course {code} from catalog")
        return deleted

    def get_course_sets(
        self,
        search: str = "",
        class_level: str = "",
        academic_year: str = "",
    ) -> List[Dict[str, Any]]:
        """Returns all reusable course sets with their child items and credit totals."""
        with self._connect() as conn:
            where = []
            params: List[Any] = []
            q = (search or "").strip().lower()
            if q:
                where.append(
                    "(LOWER(set_name) LIKE ? OR LOWER(major) LIKE ? OR LOWER(class_level) LIKE ? OR LOWER(academic_year) LIKE ?)"
                )
                like_q = f"%{q}%"
                params.extend([like_q, like_q, like_q, like_q])
            if class_level and class_level not in ("ALL", "ทั้งหมด"):
                where.append("class_level = ?")
                params.append(class_level.strip())
            if academic_year and academic_year not in ("ALL", "ทั้งหมด"):
                where.append("academic_year = ?")
                params.append(academic_year.strip())

            sql = "SELECT * FROM course_sets"
            if where:
                sql += " WHERE " + " AND ".join(where)
            sql += " ORDER BY id DESC"
            set_rows = conn.execute(sql, tuple(params)).fetchall()
            if not set_rows:
                return []

            set_ids = [int(r["id"]) for r in set_rows]
            ph = ",".join("?" for _ in set_ids)
            item_rows = conn.execute(
                f"SELECT * FROM course_set_items WHERE set_id IN ({ph}) ORDER BY set_id ASC, line_no ASC, id ASC",
                tuple(set_ids),
            ).fetchall()
            items_by_set: Dict[int, List[Dict[str, Any]]] = {sid: [] for sid in set_ids}
            for ir in item_rows:
                items_by_set[int(ir["set_id"])].append(dict(ir))

            results: List[Dict[str, Any]] = []
            for r in set_rows:
                d = dict(r)
                items = items_by_set.get(int(r["id"]), [])
                d["items"] = items
                d["course_count"] = len(items)
                d["total_theory"] = sum(int(it.get("theory_hours", 0) or 0) for it in items)
                d["total_practice"] = sum(int(it.get("practice_hours", 0) or 0) for it in items)
                d["total_credits"] = sum(int(it.get("credits", 0) or 0) for it in items)
                results.append(d)
            return results

    def get_course_set_by_id(self, set_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM course_sets WHERE id = ?", (int(set_id),)).fetchone()
            if not row:
                return None
            items = [
                dict(ir)
                for ir in conn.execute(
                    "SELECT * FROM course_set_items WHERE set_id = ? ORDER BY line_no ASC, id ASC",
                    (int(set_id),),
                ).fetchall()
            ]
            d = dict(row)
            d["items"] = items
            d["course_count"] = len(items)
            d["total_theory"] = sum(int(it.get("theory_hours", 0) or 0) for it in items)
            d["total_practice"] = sum(int(it.get("practice_hours", 0) or 0) for it in items)
            d["total_credits"] = sum(int(it.get("credits", 0) or 0) for it in items)
            return d

    def save_course_set(
        self,
        set_name: str,
        items: List[Dict[str, Any]],
        class_level: str = "",
        major: str = "",
        academic_year: str = "",
        description: str = "",
        set_id: Optional[int] = None,
        actor: str = "admin",
        role: str = "ADMIN",
    ) -> int:
        """Creates or updates a reusable course set (e.g., 'ปวช.1 คอมพิวเตอร์โปรแกรมเมอร์ ปี 2569')."""
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถจัดการชุดรายวิชาได้")
        clean_name = (set_name or "").strip()
        if not clean_name:
            raise ValueError("กรุณาระบุชื่อชุดรายวิชา (เช่น ปวช.1 คอมพิวเตอร์โปรแกรมเมอร์ ปี 2569)")
        if not items:
            raise ValueError("กรุณาเลือกรายวิชาอย่างน้อย 1 วิชาในชุดรายวิชา")

        now_ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            target_id = int(set_id) if set_id is not None else None
            if target_id is None:
                existing = conn.execute(
                    "SELECT id FROM course_sets WHERE set_name = ?",
                    (clean_name,),
                ).fetchone()
                if existing:
                    target_id = int(existing["id"])

            if target_id is not None:
                conn.execute(
                    """
                    UPDATE course_sets
                    SET set_name = ?, class_level = ?, major = ?, academic_year = ?, description = ?
                    WHERE id = ?
                    """,
                    (
                        clean_name,
                        (class_level or "").strip(),
                        (major or "").strip(),
                        (academic_year or "").strip(),
                        (description or "").strip(),
                        target_id,
                    ),
                )
                conn.execute("DELETE FROM course_set_items WHERE set_id = ?", (target_id,))
            else:
                cur = conn.execute(
                    """
                    INSERT INTO course_sets (set_name, class_level, major, academic_year, description, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        clean_name,
                        (class_level or "").strip(),
                        (major or "").strip(),
                        (academic_year or "").strip(),
                        (description or "").strip(),
                        now_ts,
                    ),
                )
                target_id = int(cur.lastrowid)

            for idx, c in enumerate(items, start=1):
                ccode = str(c.get("course_code", "")).strip()
                cname = str(c.get("course_name", "")).strip()
                if not ccode or not cname:
                    continue
                th = int(float(c.get("theory_hours", 0) or 0))
                pr = int(float(c.get("practice_hours", 0) or 0))
                cr = int(float(c.get("credits", 0) or 0))
                conn.execute(
                    """
                    INSERT INTO course_set_items
                    (set_id, line_no, course_code, course_name, theory_hours, practice_hours, credits)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (target_id, idx, ccode, cname, th, pr, cr),
                )
                # Keep course_catalog in sync so newly added courses are available everywhere
                conn.execute(
                    """
                    INSERT OR IGNORE INTO course_catalog
                    (course_code, course_name, theory_hours, practice_hours, credits, major, class_level)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (ccode, cname, th, pr, cr, (major or "").strip() or "ทั่วไป", (class_level or "").strip() or "ปวช.1"),
                )
            conn.commit()

        self.data_version += 1
        self.log_audit(
            actor,
            role,
            "COURSE_SET_SAVE",
            clean_name,
            f"Saved course set '{clean_name}' ({len(items)} courses)",
        )
        return target_id

    def delete_course_set(
        self,
        set_id: int,
        actor: str = "admin",
        role: str = "ADMIN",
    ) -> bool:
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถลบชุดรายวิชาได้")
        with self._connect() as conn:
            row = conn.execute("SELECT set_name FROM course_sets WHERE id = ?", (int(set_id),)).fetchone()
            if not row:
                return False
            sname = str(row["set_name"])
            conn.execute("DELETE FROM course_set_items WHERE set_id = ?", (int(set_id),))
            conn.execute("DELETE FROM course_sets WHERE id = ?", (int(set_id),))
            conn.commit()
        self.data_version += 1
        self.log_audit(actor, role, "COURSE_SET_DELETE", sname, f"Deleted course set '{sname}'")
        return True

    def apply_course_set_to_classroom(
        self,
        set_id: int,
        class_group: str,
        term_code: str = "",
        major_filter: str = "ALL",
        actor: str = "admin",
        role: str = "ADMIN",
    ) -> Dict[str, Any]:
        """Applies a saved course set to every active student in a classroom and updates their registered credits."""
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถกำหนดชุดรายวิชาให้ห้องเรียนได้")
        cset = self.get_course_set_by_id(set_id)
        if not cset or not cset.get("items"):
            raise ValueError("ไม่พบชุดรายวิชาหรือชุดรายวิชานี้ยังไม่มีรายวิชา")

        cls_clean = (class_group or "").strip()
        if not cls_clean or cls_clean in ("ALL", "ทั้งหมด"):
            raise ValueError("กรุณาเลือกห้องเรียนที่ต้องการกำหนดชุดรายวิชา")

        students = self.get_students(
            level_filter=cls_clean,
            major_filter=major_filter if major_filter not in ("", "ทั้งหมด") else "ALL",
            limit=1000,
            offset=0,
        )
        if not students:
            raise ValueError(f"ไม่พบรายชื่อนักศึกษาในห้อง '{cls_clean}'")

        items = cset["items"]
        total_credits = sum(int(float(c.get("credits", 0) or 0)) for c in items)
        with self._connect() as conn:
            eff_term = (term_code or "").strip() or self._get_active_term_code_conn(conn)
            for stu in students:
                scode = str(stu["student_code"]).strip()
                sid = int(stu["id"])
                conn.execute("DELETE FROM student_course_registrations WHERE student_code = ?", (scode,))
                for idx, c in enumerate(items, start=1):
                    conn.execute(
                        """
                        INSERT INTO student_course_registrations
                        (student_code, term_code, line_no, course_code, course_name, theory_hours, practice_hours, credits)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            scode,
                            eff_term,
                            idx,
                            str(c.get("course_code", "")).strip(),
                            str(c.get("course_name", "")).strip(),
                            int(float(c.get("theory_hours", 0) or 0)),
                            int(float(c.get("practice_hours", 0) or 0)),
                            int(float(c.get("credits", 0) or 0)),
                        ),
                    )
                conn.execute(
                    "UPDATE students SET registered_credits = ? WHERE id = ?",
                    (total_credits, sid),
                )
                conn.execute(
                    "UPDATE student_enrollments SET registered_credits = ? WHERE student_id = ? AND term_code = ?",
                    (total_credits, sid, eff_term),
                )
            conn.commit()

        self.data_version += 1
        self.log_audit(
            actor,
            role,
            "COURSE_SET_APPLY_ROOM",
            f"{cls_clean}:{cset['set_name']}",
            f"Applied course set '{cset['set_name']}' ({len(items)} courses, {total_credits} credits) to {len(students)} students in {cls_clean}",
        )
        return {
            "set_name": cset["set_name"],
            "class_group": cls_clean,
            "student_count": len(students),
            "course_count": len(items),
            "total_credits": total_credits,
        }

    def get_student_registered_courses(self, student_code: str, term_code: Optional[str] = None) -> List[Dict[str, Any]]:
        clean_code = (student_code or "").strip()
        if not clean_code:
            return []
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM student_course_registrations WHERE student_code = ? ORDER BY line_no ASC, id ASC",
                (clean_code,),
            ).fetchall()
            if rows:
                return [dict(r) for r in rows]
            # Default fallback to the 11 SPVC courses from EXofBill so any selected student has a ready template
            cat = conn.execute("SELECT * FROM course_catalog ORDER BY sort_order ASC, id ASC").fetchall()
            return [dict(c) for c in cat]

    def save_student_registered_courses(
        self,
        student_code: str,
        term_code: str,
        courses_list: List[Dict[str, Any]],
        actor: str = "admin",
        role: str = "ADMIN",
    ) -> bool:
        if not SecurityManager.has_permission(role, "students.manage"):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถบันทึกรายวิชาลงทะเบียนของนักศึกษาได้")
        code = (student_code or "").strip()
        if not code:
            raise ValueError("กรุณาเลือกนักศึกษา")
        total_credits = sum(int(float(c.get("credits", 0) or 0)) for c in courses_list)
        with self._connect() as conn:
            eff_term = (term_code or "").strip() or self._get_active_term_code_conn(conn)
            conn.execute("DELETE FROM student_course_registrations WHERE student_code = ?", (code,))
            for idx, c in enumerate(courses_list, start=1):
                conn.execute(
                    """
                    INSERT INTO student_course_registrations
                    (student_code, term_code, line_no, course_code, course_name, theory_hours, practice_hours, credits)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        code,
                        eff_term,
                        idx,
                        str(c.get("course_code", "")).strip(),
                        str(c.get("course_name", "")).strip(),
                        int(float(c.get("theory_hours", 0))),
                        int(float(c.get("practice_hours", 0))),
                        int(float(c.get("credits", 0))),
                    ),
                )
            stu_row = conn.execute("SELECT id FROM students WHERE student_code = ?", (code,)).fetchone()
            if stu_row:
                sid = int(stu_row["id"])
                conn.execute("UPDATE students SET registered_credits = ? WHERE id = ?", (total_credits, sid))
                conn.execute(
                    "UPDATE student_enrollments SET registered_credits = ? WHERE student_id = ? AND term_code = ?",
                    (total_credits, sid, eff_term),
                )
            conn.commit()
        self.data_version += 1
        self.log_audit(actor, role, "COURSE_REGISTER", code, f"Registered {len(courses_list)} courses ({total_credits} credits) for {code}")
        return True

    # ------------------------------------------------------------------
    # Editable 1-Click Fee Presets (ชุดรายการค่าธรรมเนียมสำเร็จรูป)
    # ------------------------------------------------------------------
    def _hydrate_fee_preset_row(self, conn: sqlite3.Connection, row: sqlite3.Row) -> Dict[str, Any]:
        preset = dict(row)
        raw_items = conn.execute(
            "SELECT * FROM fee_preset_items WHERE preset_id = ? ORDER BY line_no ASC, id ASC",
            (int(preset["id"]),),
        ).fetchall()
        items: List[Dict[str, Any]] = []
        total_amount = 0.0
        for it in raw_items:
            d = dict(it)
            qty = float(d.get("quantity", 0.0) or 0.0)
            unit_price = float(d.get("unit_price", 0.0) or 0.0)
            eff_q = qty if qty > 0 else 1.0
            line_total = round(eff_q * unit_price, 2)
            total_amount += line_total
            items.append(
                {
                    "fee_code": str(d.get("fee_code") or "CUSTOM"),
                    "curriculum_name": str(d.get("curriculum_name") or preset.get("curriculum_name") or ""),
                    "item_name": str(d.get("item_name") or ""),
                    "quantity": qty,
                    "unit_price": unit_price,
                    "discount": 0.0,
                    "line_total": line_total,
                }
            )
        preset["items"] = items
        preset["item_count"] = len(items)
        preset["total_amount"] = round(total_amount, 2)
        return preset

    def get_fee_presets(self) -> List[Dict[str, Any]]:
        """Returns all saved 1-click fee presets with their line items and computed totals."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM fee_presets ORDER BY sort_order ASC, id ASC"
            ).fetchall()
            return [self._hydrate_fee_preset_row(conn, r) for r in rows]

    def get_fee_preset(self, key_or_id: Any) -> Optional[Dict[str, Any]]:
        """Looks up a fee preset by numeric id, preset_code, or exact preset_name."""
        if key_or_id is None:
            return None
        with self._connect() as conn:
            row = None
            if isinstance(key_or_id, int) or (isinstance(key_or_id, str) and key_or_id.strip().isdigit()):
                row = conn.execute("SELECT * FROM fee_presets WHERE id = ?", (int(key_or_id),)).fetchone()
            if row is None:
                key_s = str(key_or_id).strip()
                if key_s == "VC2":
                    key_s = "VC1"
                row = conn.execute(
                    "SELECT * FROM fee_presets WHERE preset_code = ? OR preset_name = ? LIMIT 1",
                    (key_s, key_s),
                ).fetchone()
            if not row:
                return None
            return self._hydrate_fee_preset_row(conn, row)

    def save_fee_preset(
        self,
        preset_name: str,
        items: List[Dict[str, Any]],
        preset_id: Optional[int] = None,
        preset_code: str = "",
        description: str = "",
        curriculum_name: str = "ทุกหลักสูตร",
        actor: str = "admin",
        role: str = "ADMIN",
    ) -> int:
        """Creates or updates a reusable 1-click fee preset with its list of fee items."""
        if not (SecurityManager.has_permission(role, "students.pay") or SecurityManager.has_permission(role, "settings.manage")):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถจัดการชุดรายการค่าธรรมเนียมสำเร็จรูปได้")
        clean_name = (preset_name or "").strip()
        if not clean_name:
            raise ValueError("กรุณาระบุชื่อชุดรายการสำเร็จรูป")
        clean_items: List[Dict[str, Any]] = []
        for it in (items or []):
            iname = str(it.get("item_name") or it.get("fee_name") or "").strip()
            if not iname:
                continue
            qty = float(it.get("quantity", 0.0) or 0.0)
            price = max(0.0, float(it.get("unit_price", it.get("default_price", 0.0)) or 0.0))
            clean_items.append(
                {
                    "fee_code": str(it.get("fee_code") or "CUSTOM").strip() or "CUSTOM",
                    "curriculum_name": str(it.get("curriculum_name") or curriculum_name or "").strip(),
                    "item_name": iname,
                    "quantity": qty,
                    "unit_price": price,
                }
            )
        if not clean_items:
            raise ValueError("กรุณาเลือกหรือเพิ่มรายการค่าธรรมเนียมอย่างน้อย 1 รายการในชุดนี้")

        now_ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            target_id = int(preset_id) if preset_id else None
            if target_id:
                existing = conn.execute("SELECT id, preset_code FROM fee_presets WHERE id = ?", (target_id,)).fetchone()
                if not existing:
                    target_id = None
            if target_id:
                conn.execute(
                    """
                    UPDATE fee_presets
                    SET preset_name = ?, description = ?, curriculum_name = ?
                    WHERE id = ?
                    """,
                    (clean_name, (description or "").strip(), (curriculum_name or "ทุกหลักสูตร").strip(), target_id),
                )
                conn.execute("DELETE FROM fee_preset_items WHERE preset_id = ?", (target_id,))
            else:
                code_base = (preset_code or "").strip().upper()
                if not code_base:
                    code_base = f"PRESET_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}"
                candidate_code = code_base
                suffix = 1
                while conn.execute("SELECT 1 FROM fee_presets WHERE preset_code = ?", (candidate_code,)).fetchone():
                    suffix += 1
                    candidate_code = f"{code_base}_{suffix}"
                max_ord_row = conn.execute("SELECT COALESCE(MAX(sort_order), 0) as m FROM fee_presets").fetchone()
                next_ord = int(max_ord_row["m"] or 0) + 1
                cur = conn.execute(
                    """
                    INSERT INTO fee_presets
                    (preset_code, preset_name, description, curriculum_name, sort_order, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        candidate_code,
                        clean_name,
                        (description or "").strip(),
                        (curriculum_name or "ทุกหลักสูตร").strip(),
                        next_ord,
                        now_ts,
                    ),
                )
                target_id = int(cur.lastrowid)

            conn.executemany(
                """
                INSERT INTO fee_preset_items
                (preset_id, line_no, fee_code, curriculum_name, item_name, quantity, unit_price)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        target_id,
                        idx,
                        it["fee_code"],
                        it["curriculum_name"],
                        it["item_name"],
                        it["quantity"],
                        it["unit_price"],
                    )
                    for idx, it in enumerate(clean_items, start=1)
                ],
            )
            conn.commit()
        self.data_version += 1
        self.log_audit(actor, role, "FEE_PRESET_SAVE", clean_name, f"Saved fee preset '{clean_name}' ({len(clean_items)} items)")
        return target_id

    def delete_fee_preset(
        self,
        preset_id: int,
        actor: str = "admin",
        role: str = "ADMIN",
    ) -> bool:
        if not (SecurityManager.has_permission(role, "students.pay") or SecurityManager.has_permission(role, "settings.manage")):
            raise PermissionError("สิทธิ์ผู้ใช้งานของคุณไม่สามารถลบชุดรายการค่าธรรมเนียมสำเร็จรูปได้")
        with self._connect() as conn:
            row = conn.execute("SELECT preset_name FROM fee_presets WHERE id = ?", (int(preset_id),)).fetchone()
            if not row:
                return False
            pname = str(row["preset_name"])
            conn.execute("DELETE FROM fee_preset_items WHERE preset_id = ?", (int(preset_id),))
            conn.execute("DELETE FROM fee_presets WHERE id = ?", (int(preset_id),))
            conn.commit()
        self.data_version += 1
        self.log_audit(actor, role, "FEE_PRESET_DELETE", pname, f"Deleted fee preset '{pname}'")
        return True
