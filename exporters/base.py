import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

from core.config import (
    format_receipt_date_thai,
    get_default_term,
    thai_baht_text,
)


def safe_float(val: Any, default: float = 0.0) -> float:
    """Safely convert any value to float, handling None, empty string, or invalid formats."""
    if val is None or val == "":
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def safe_int(val: Any, default: int = 0) -> int:
    """Safely convert any value to int, handling None, empty string, or invalid formats."""
    if val is None or val == "":
        return default
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default


def safe_str(val: Any, default: str = "") -> str:
    """Safely convert any value to string, handling None."""
    if val is None:
        return default
    return str(val).strip()


def clean_signer_name(raw_name: Any) -> str:
    """Strips trailing parenthetical role tags from cashier/signer names."""
    cleaned = re.sub(r"\s*\(.*?\)\s*$", "", str(raw_name or "").strip())
    return cleaned or "เจ้าหน้าที่การเงิน"


def resolve_faculty_and_major(data: Any) -> Tuple[str, str]:
    """Resolves canonical (faculty, major) strings across live and snapshot receipt dicts."""
    if not isinstance(data, dict):
        return "พาณิชยกรรม/บริหารธุรกิจ", "เทคโนโลยีธุรกิจดิจิทัล"
    faculty = (
        data.get("faculty")
        or data.get("snapshot_department")
        or data.get("snapshot_faculty")
        or "พาณิชยกรรม/บริหารธุรกิจ"
    )
    major = (
        data.get("major")
        or data.get("snapshot_major")
        or "เทคโนโลยีธุรกิจดิจิทัล"
    )
    return str(faculty).strip() or "-", str(major).strip() or "-"


def normalize_receipt_items(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Returns normalized receipt line-item dicts, synthesizing a single fallback line if empty."""
    items = data.get("items") or []
    if items:
        return [it if isinstance(it, dict) else {} for it in items]
    amt_raw = data.get("net_total_amount") if data.get("net_total_amount") is not None else data.get("amount")
    amt_v = safe_float(amt_raw)
    return [
        {
            "line_no": 1,
            "item_name": safe_str(data.get("title") or "ชำระค่าธรรมเนียมการศึกษา"),
            "quantity": 1,
            "unit_price": amt_v,
            "discount": 0.0,
            "line_total": amt_v,
        }
    ]


def extract_common_receipt_fields(
    data: Dict[str, Any],
    meta: Optional[Dict[str, Any]] = None,
    college_name: str = "",
) -> Dict[str, Any]:
    """Single source of truth for normalizing official receipt header/body fields across PDF, DOCX, and PNG."""
    m = meta if isinstance(meta, dict) else {}
    d = data if isinstance(data, dict) else {}

    college = (college_name or m.get("college_name") or "วิทยาลัยอาชีวศึกษาสุพรรณบุรี").strip()
    rcp_no = str(d.get("receipt_no", d.get("tx_code", "-")) or "-").strip()
    raw_date = d.get("receipt_date", d.get("tx_date", ""))
    rcp_date_th = format_receipt_date_thai(raw_date)
    term_code = safe_str(d.get("term_code") or d.get("term") or m.get("current_semester") or get_default_term())
    stu_name = str(d.get("full_name") or d.get("snapshot_student_name") or "-").strip()
    stu_code = str(d.get("student_code") or "-").strip()
    cls_grp = str(
        d.get("class_group")
        or d.get("snapshot_class_group")
        or d.get("education_level")
        or d.get("snapshot_education_level")
        or "ปวช.1"
    ).strip()
    faculty_name, major_name = resolve_faculty_and_major(d)
    position = str(d.get("cashier_position") or m.get("cashier_position") or "ครู").strip()
    raw_status = str(d.get("receipt_status", d.get("status", "ISSUED")) or "ISSUED").upper()
    net_raw = d.get("net_total_amount") if d.get("net_total_amount") is not None else d.get("amount")
    net_val = safe_float(net_raw)
    baht_txt = str(d.get("amount_text_th") or "").strip() or thai_baht_text(net_val)

    return {
        "college": college,
        "rcp_no": rcp_no,
        "rcp_date_th": rcp_date_th,
        "term_code": term_code,
        "stu_name": stu_name,
        "stu_code": stu_code,
        "cls_grp": cls_grp,
        "faculty_name": faculty_name,
        "major_name": major_name,
        "position": position,
        "raw_status": raw_status,
        "net_val": net_val,
        "baht_txt": baht_txt,
        "items": normalize_receipt_items(d),
        "remark": safe_str(d.get("remark")),
        "void_reason": safe_str(d.get("void_reason")),
        "voided_at": safe_str(d.get("voided_at")),
    }


class BaseFinanceExporter(ABC):
    """Abstract base class for reusable financial report exporters."""

    def __init__(self, save_path: str, college_name: str = "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"):
        if not save_path or not str(save_path).strip():
            raise ValueError("save_path must be a non-empty string path.")
        self.save_path = str(save_path).strip()
        self.college_name = (college_name or "วิทยาลัยอาชีวศึกษาสุพรรณบุรี").strip()

    @abstractmethod
    def export(self, data: Any, metadata: Dict[str, Any] = None) -> str:
        """Generates the output file and returns the saved path."""
        pass
