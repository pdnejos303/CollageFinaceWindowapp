import datetime
import inspect
import os
import re
import sys
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Callable, Dict, List, Optional, Tuple
import customtkinter as ctk

from core import receipt_gallery
from core.config import (
    extract_academic_year_from_term,
    get_current_buddhist_year,
    get_default_term,
    normalize_template_style,
    save_config as _core_save_config,
)
from core.database import DatabaseManager
from core.models import UserSession
from exporters.docx_exporter import DocxReceiptExporter
from exporters.excel_exporter import ExcelFinanceExporter
from exporters.pdf_exporter import PdfReceiptExporter
from ui.components import (
    SearchableDropdown,
    ask_receipt_number_resolution as _core_ask_receipt_number_resolution,
    open_document_file as _core_open_document_file,
)
from ui.notifications import show_toast as _core_show_toast
from ui.theme import AppTheme

TEMPLATE_STYLE_OPTIONS = [
    "CLASSIC - ต้นฉบับทางการ (ตามแบบ EX 100%)",
    "MODERN - รูปแบบทันสมัย (อัปเกรด)",
]


def get_default_vc_fee_preset() -> List[Dict[str, Any]]:
    """Returns a fresh copy of the standard SPVC ปวช. receipt fee items."""
    return [
        {
            "fee_code": "ENV",
            "curriculum_name": "หลักสูตรในระบบ-ปวช",
            "item_name": "ค่ารักษาสภาพแวดล้อม",
            "quantity": 0.0,
            "unit_price": 330.0,
            "discount": 0.0,
            "line_total": 330.0,
        },
        {
            "fee_code": "NET",
            "curriculum_name": "หลักสูตรในระบบ-ปวช",
            "item_name": "ค่าใช้บริการอินเตอร์เน็ต",
            "quantity": 0.0,
            "unit_price": 300.0,
            "discount": 0.0,
            "line_total": 300.0,
        },
        {
            "fee_code": "TCH",
            "curriculum_name": "หลักสูตรในระบบ-ปวช",
            "item_name": "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ",
            "quantity": 0.0,
            "unit_price": 500.0,
            "discount": 0.0,
            "line_total": 500.0,
        },
    ]


def _resolve_views_hook(name: str, default_fn: Callable[..., Any]) -> Callable[..., Any]:
    """Resolves mockable facade hooks on ui.views when loaded, falling back to canonical functions."""
    views_mod = sys.modules.get("ui.views")
    if views_mod is not None:
        fn = getattr(views_mod, name, None)
        if callable(fn):
            return fn
    return default_fn


def _call_save_config(*args: Any, **kwargs: Any) -> Any:
    return _resolve_views_hook("save_config", _core_save_config)(*args, **kwargs)


def _call_open_document_file(*args: Any, **kwargs: Any) -> Any:
    return _resolve_views_hook("open_document_file", _core_open_document_file)(*args, **kwargs)


def _call_show_toast(*args: Any, **kwargs: Any) -> Any:
    return _resolve_views_hook("show_toast", _core_show_toast)(*args, **kwargs)


def _call_ask_receipt_number_resolution(*args: Any, **kwargs: Any) -> Any:
    return _resolve_views_hook("ask_receipt_number_resolution", _core_ask_receipt_number_resolution)(*args, **kwargs)


# Module-level alias so helper dialogs inside this module also honor ui.views.save_config patches
save_config = _call_save_config


class ConfigNotifyMixin:
    """Shared helper for views that notify MainWindow when config/term settings change."""

    def _notify_config_updated(self) -> None:
        cb = getattr(self, "_on_config_updated_callback", None)
        if callable(cb):
            try:
                cb()
            except Exception:
                pass


def create_centered_modal(
    parent_widget: Any,
    title: str,
    width: int,
    height: int,
    fg_color: str = "#FFFFFF",
) -> Tuple[ctk.CTkToplevel, Callable[[], None]]:
    """Creates a transient, icon-branded, centered modal Toplevel with Escape/close handling."""
    modal = ctk.CTkToplevel(parent_widget)
    modal.title(title)
    modal.geometry(f"{width}x{height}")
    modal.resizable(False, False)
    modal.configure(fg_color=fg_color)
    try:
        modal.transient(parent_widget.winfo_toplevel())
    except Exception:
        pass

    try:
        from ui.icon_manager import IconManager
        IconManager.set_window_icon(modal)
    except Exception:
        pass

    try:
        modal.update_idletasks()
        top = parent_widget.winfo_toplevel()
        top_w = top.winfo_width()
        top_h = top.winfo_height()
        top_x = top.winfo_rootx() if hasattr(top, "winfo_rootx") else top.winfo_x()
        top_y = top.winfo_rooty() if hasattr(top, "winfo_rooty") else top.winfo_y()
        if top_w > 200 and top_h > 200:
            x = max(0, top_x + (top_w - width) // 2)
            y = max(0, top_y + (top_h - height) // 2)
        else:
            x = max(0, (modal.winfo_screenwidth() - width) // 2)
            y = max(0, (modal.winfo_screenheight() - height) // 2)
        modal.geometry(f"{width}x{height}+{x}+{y}")
    except Exception:
        modal.geometry(f"{width}x{height}")

    def close_modal() -> None:
        try:
            modal.grab_release()
        except Exception:
            pass
        modal.destroy()

    modal.protocol("WM_DELETE_WINDOW", close_modal)
    modal.bind("<Escape>", lambda _e: close_modal())
    try:
        modal.grab_set()
    except Exception:
        pass
    modal.after(50, lambda: [modal.lift(), modal.focus_force()])
    return modal, close_modal


def _invoke_open_in_gallery(
    callback: Optional[Callable[..., Any]],
    receipt_no: str,
    file_path: Optional[str] = None,
    auto_generate: bool = True,
) -> bool:
    """Safely invokes an on_open_in_gallery callback supporting both rich and 1-arg signatures."""
    if callback is None:
        return False
    kwargs: Dict[str, Any] = {}
    try:
        sig = inspect.signature(callback)
        params = sig.parameters
        has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
        if has_var_kw or "file_path" in params:
            kwargs["file_path"] = file_path
        if has_var_kw or "auto_generate" in params:
            kwargs["auto_generate"] = auto_generate
    except (TypeError, ValueError):
        kwargs = {"file_path": file_path, "auto_generate": auto_generate}
    result = callback(receipt_no, **kwargs)
    return True if result is None else bool(result)


def _safe_sync_single_receipt_image(
    db: DatabaseManager,
    config: Dict[str, Any],
    receipt_no: str,
    receipt_data: Optional[Dict[str, Any]] = None,
    overwrite: bool = True,
) -> Optional[str]:
    """Generates/updates a single receipt PNG in the gallery folder without failing callers."""
    clean_no = (receipt_no or "").strip()
    if not clean_no:
        return None
    sync_fn = getattr(receipt_gallery, "sync_receipt_image", None)
    if sync_fn is None:
        return None
    try:
        return sync_fn(
            db,
            config,
            clean_no,
            receipt_data=receipt_data,
            overwrite=overwrite,
            raise_on_error=False,
        )
    except Exception:
        return None


def _extract_first_synced_path(batch_sync: Dict[str, Any], preferred_no: str = "") -> Optional[str]:
    """Extracts the synced image path for preferred_no (or first entry) from sync_batch_receipt_images result."""
    paths = batch_sync.get("paths") if isinstance(batch_sync, dict) else None
    if isinstance(paths, dict):
        if preferred_no and preferred_no in paths:
            return paths[preferred_no]
        return next(iter(paths.values()), None)
    if isinstance(paths, (list, tuple)) and paths:
        return paths[0]
    return None


def _safe_sync_batch_receipt_images(
    db: DatabaseManager,
    config: Dict[str, Any],
    receipts: List[Any],
    overwrite: bool = False,
) -> Dict[str, Any]:
    """Generates/updates batch receipt PNGs in the gallery folder without failing callers."""
    if not receipts:
        return {"generated": 0, "existing": 0, "failed": 0, "paths": {}, "errors": []}
    batch_fn = getattr(receipt_gallery, "sync_batch_receipt_images", None)
    if batch_fn is None:
        return {"generated": 0, "existing": 0, "failed": 0, "paths": {}, "errors": []}
    try:
        res = batch_fn(db, config, receipts, overwrite=overwrite)
        return res if isinstance(res, dict) else {"generated": 0, "existing": 0, "failed": 0, "paths": {}, "errors": []}
    except Exception:
        return {"generated": 0, "existing": 0, "failed": 0, "paths": {}, "errors": []}


def _style_label_from_code(raw_code: Any) -> str:
    if normalize_template_style(raw_code) == "MODERN":
        return TEMPLATE_STYLE_OPTIONS[1]
    return TEMPLATE_STYLE_OPTIONS[0]



def export_document_auto(
    save_path: str,
    payload: Any,
    college_name: str,
    metadata: Dict[str, Any],
    is_batch: bool = False,
) -> str:
    """Exports receipt/report to PDF (.pdf) by default, or Word (.docx) if selected with comprehensive error handling."""
    if not save_path:
        raise ValueError("ไม่ได้ระบุตำแหน่งไฟล์สำหรับบันทึกเอกสาร (save_path is empty)")

    # Ensure target directory exists
    target_dir = os.path.dirname(os.path.abspath(save_path))
    os.makedirs(target_dir, exist_ok=True)

    # Check if target file is locked by another process (e.g. Adobe Acrobat) before rendering
    if os.path.exists(save_path):
        try:
            with open(save_path, "r+b"):
                pass
        except PermissionError:
            err_msg = (
                f"ไม่สามารถบันทึกทับไฟล์เดิมได้:\n{save_path}\n\n"
                f"⚠️ สาเหตุ: ไฟล์นี้กำลังเปิดใช้งานอยู่ในโปรแกรมอื่น (เช่น Adobe Acrobat, Edge หรือ Word)\n"
                f"กรุณาปิดโปรแกรมดังกล่าวก่อน แล้วกดลองใหม่อีกครั้งครับ"
            )
            messagebox.showerror("ไฟล์ถูกเปิดค้างอยู่ (Permission Denied)", err_msg)
            raise PermissionError(err_msg)
        except Exception as e:
            err_msg = f"ไม่สามารถเข้าถึงไฟล์เดิมเพื่อเขียนทับได้:\n{save_path}\n({e})"
            messagebox.showerror("เกิดข้อผิดพลาดในการเข้าถึงไฟล์", err_msg)
            raise

    try:
        if save_path.lower().endswith(".docx"):
            exporter = DocxReceiptExporter(save_path, college_name=college_name)
        else:
            exporter = PdfReceiptExporter(save_path, college_name=college_name)

        if is_batch:
            res = exporter.export_batch(payload, metadata=metadata)
        else:
            res = exporter.export(payload, metadata=metadata)

        if not os.path.exists(save_path) or os.path.getsize(save_path) == 0:
            err_msg = f"คำสั่งสร้างเอกสารทำงานเสร็จสิ้น แต่ไม่พบไฟล์บนดิสก์หรือไฟล์มีขนาด 0 ไบต์ที่:\n{save_path}"
            messagebox.showerror("ไม่พบไฟล์เอกสารหลังสร้าง", err_msg)
            raise IOError(err_msg)

        return res
    except PermissionError:
        raise
    except Exception as e:
        err_msg = f"เกิดข้อผิดพลาดขณะสร้างเอกสาร ({os.path.basename(save_path)}):\n{e}"
        messagebox.showerror("เกิดข้อผิดพลาดในการสร้างเอกสาร", err_msg)
        raise RuntimeError(err_msg) from e


def make_dropdown(
    parent,
    values: List[str],
    variable: ctk.StringVar,
    width: int = 160,
    height: int = 38,
    font_size: int = 13,
    bold: bool = True,
    command: Optional[Callable] = None,
    allow_custom: bool = True,
    on_search: Optional[Callable[[str], Optional[List[str]]]] = None,
) -> SearchableDropdown:
    """Unified, clean, ultra-lightweight corporate searchable dropdown."""
    weight = "bold" if bold else "normal"
    return SearchableDropdown(
        parent,
        values=values,
        variable=variable,
        width=width,
        height=height,
        corner_radius=AppTheme.RADIUS_INPUT,
        fg_color=AppTheme.COLOR_DROPDOWN_FG,
        button_color=AppTheme.COLOR_DROPDOWN_BTN,
        button_hover_color=AppTheme.COLOR_DROPDOWN_HOVER,
        text_color=AppTheme.COLOR_DROPDOWN_TEXT,
        dropdown_fg_color=AppTheme.COLOR_DROPDOWN_MENU,
        dropdown_hover_color=AppTheme.COLOR_SECONDARY_BG,
        dropdown_text_color=AppTheme.COLOR_TEXT,
        font=(AppTheme.FONT_FAMILY, font_size, weight),
        dropdown_font=(AppTheme.FONT_FAMILY, 13),
        command=command,
        allow_custom=allow_custom,
        on_search=on_search,
    )


def make_entry(
    parent,
    width: int = 140,
    height: int = 38,
    font_size: int = 13,
    bold: bool = True,
    placeholder_text: str = "",
) -> ctk.CTkEntry:
    """Unified, clean corporate text entry control."""
    weight = "bold" if bold else "normal"
    kwargs: Dict[str, Any] = {
        "width": width,
        "height": height,
        "corner_radius": AppTheme.RADIUS_INPUT,
        "border_width": 1,
        "fg_color": AppTheme.COLOR_INPUT_BG,
        "border_color": AppTheme.COLOR_INPUT_BORDER,
        "text_color": AppTheme.COLOR_TEXT,
        "font": (AppTheme.FONT_FAMILY, font_size, weight),
    }
    if placeholder_text:
        kwargs["placeholder_text"] = placeholder_text
    return ctk.CTkEntry(parent, **kwargs)


def _get_term_options_with_active(db: DatabaseManager, config: Dict[str, Any]) -> Tuple[List[str], str]:
    """Returns (term_options_list, active_term) with dynamic fallback and active term guaranteed present."""
    raw_terms = list(db.get_options("TERM") or [])
    if not raw_terms:
        raw_terms = [get_default_term(1), get_default_term(2)]
    active_term = str(config.get("current_semester") or "").strip()
    if not active_term and hasattr(db, "get_active_term_code"):
        try:
            active_term = str(db.get_active_term_code() or "").strip()
        except Exception:
            active_term = ""
    if not active_term:
        active_term = raw_terms[0]
    if active_term not in raw_terms:
        raw_terms = [active_term] + raw_terms
    return raw_terms, active_term


def _suggest_next_academic_term(current_term: str) -> Tuple[str, str]:
    """Suggests the next (term_code, academic_year) from the current term string."""
    raw = str(current_term or "").strip()
    m = re.match(r"^(\d+)\s*/\s*(\d{4})$", raw)
    if m:
        sem = int(m.group(1))
        yr = int(m.group(2))
        if sem == 1:
            return f"2/{yr}", str(yr)
        return f"1/{yr + 1}", str(yr + 1)
    m_yr = re.search(r"(\d{4})", raw)
    if m_yr:
        yr = int(m_yr.group(1))
        return f"1/{yr + 1}", str(yr + 1)
    byear = get_current_buddhist_year()
    return get_default_term(2), byear


def _format_payment_status_th(payment_status: str, academic_status: str = "ACTIVE") -> Tuple[str, str]:
    """Returns (Thai display label, DataTable row tag) for a student's per-term payment status."""
    acad = str(academic_status or "ACTIVE").strip().upper()
    if acad == "GRADUATED":
        return "จบการศึกษา", "VOIDED"
    st = str(payment_status or "UNPAID").strip().upper()
    if st == "PAID":
        return "ชำระแล้ว", "PAID"
    if st == "PARTIAL":
        return "ชำระบางส่วน", "PARTIAL"
    return "ยังไม่ชำระ", "UNPAID"


def _center_modal_over_parent(modal: ctk.CTkToplevel, parent_widget: Any, width: int, height: int):
    """Safely sizes and centers a CTkToplevel modal over its parent window."""
    try:
        top = parent_widget.winfo_toplevel()
        top.update_idletasks()
        px = top.winfo_rootx()
        py = top.winfo_rooty()
        pw = max(top.winfo_width(), width)
        ph = max(top.winfo_height(), height)
        x = max(20, px + (pw - width) // 2)
        y = max(20, py + (ph - height) // 2)
        modal.geometry(f"{width}x{height}+{x}+{y}")
    except Exception:
        modal.geometry(f"{width}x{height}")


def _open_new_academic_term_dialog(
    parent_view: ctk.CTkFrame,
    db: DatabaseManager,
    session: UserSession,
    config: Dict[str, Any],
    on_success: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> ctk.CTkToplevel:
    """Opens the 'เปิดภาคเรียนใหม่' modal workflow to activate a new term with fresh UNPAID enrollments."""
    current_term = str(config.get("current_semester") or "").strip()
    if not current_term and hasattr(db, "get_active_term_code"):
        try:
            current_term = str(db.get_active_term_code() or "").strip()
        except Exception:
            current_term = ""
    if not current_term:
        current_term = get_default_term(1)

    suggested_term, suggested_year = _suggest_next_academic_term(current_term)
    current_year = str(config.get("fiscal_year") or extract_academic_year_from_term(current_term))

    modal = ctk.CTkToplevel(parent_view)
    modal.title("🚀 เปิดภาคเรียนใหม่ (Open New Academic Term)")
    modal.resizable(False, False)
    modal.configure(fg_color="#FFFFFF")
    _center_modal_over_parent(modal, parent_view, 560, 445)
    try:
        modal.transient(parent_view.winfo_toplevel())
        modal.grab_set()
    except Exception:
        pass

    body = ctk.CTkFrame(modal, fg_color="transparent")
    body.pack(fill="both", expand=True, padx=22, pady=18)

    ctk.CTkLabel(
        body,
        text="🚀 เปิดภาคเรียนใหม่ (ขึ้นเทอม / ปีการศึกษาใหม่)",
        font=(AppTheme.FONT_FAMILY, 17, "bold"),
        text_color=AppTheme.COLOR_TEXT,
        anchor="w",
    ).pack(fill="x", pady=(0, 4))

    ctk.CTkLabel(
        body,
        text=f"ภาคเรียนปัจจุบัน: {current_term}  (ปีการศึกษา {current_year})",
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
        text_color=AppTheme.COLOR_PRIMARY_BLUE,
        anchor="w",
    ).pack(fill="x", pady=(0, 12))

    # Input card
    form = ctk.CTkFrame(
        body,
        corner_radius=AppTheme.RADIUS,
        fg_color="#F8FAFC",
        border_width=1,
        border_color=AppTheme.COLOR_BORDER,
    )
    form.pack(fill="x", pady=(0, 12))

    r1 = ctk.CTkFrame(form, fg_color="transparent")
    r1.pack(fill="x", padx=14, pady=(12, 6))
    ctk.CTkLabel(
        r1,
        text="ภาค/ปีการศึกษาใหม่:",
        width=150,
        anchor="w",
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
        text_color=AppTheme.COLOR_TEXT,
    ).pack(side="left")
    ent_new_term = make_entry(r1, width=160, height=36, font_size=14, bold=True, placeholder_text=f"เช่น {suggested_term}")
    ent_new_term.pack(side="left", padx=(0, 8))
    ent_new_term.insert(0, suggested_term)

    r2 = ctk.CTkFrame(form, fg_color="transparent")
    r2.pack(fill="x", padx=14, pady=(4, 8))
    ctk.CTkLabel(
        r2,
        text="ปีการศึกษา (พ.ศ.):",
        width=150,
        anchor="w",
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
        text_color=AppTheme.COLOR_TEXT,
    ).pack(side="left")
    ent_new_year = make_entry(r2, width=110, height=36, font_size=14, bold=True)
    ent_new_year.pack(side="left", padx=(0, 8))
    ent_new_year.insert(0, suggested_year)

    def _sync_year_from_term(_event=None):
        t_val = ent_new_term.get().strip()
        if "/" in t_val:
            yr_extracted = extract_academic_year_from_term(t_val)
            if yr_extracted:
                ent_new_year.delete(0, "end")
                ent_new_year.insert(0, yr_extracted)

    ent_new_term.bind("<KeyRelease>", _sync_year_from_term)

    # Quick pick buttons
    quick_row = ctk.CTkFrame(form, fg_color="transparent")
    quick_row.pack(fill="x", padx=14, pady=(0, 12))
    ctk.CTkLabel(
        quick_row,
        text="เลือกด่วน:",
        width=150,
        anchor="w",
        font=(AppTheme.FONT_FAMILY, 12),
        text_color=AppTheme.COLOR_TEXT_MUTED,
    ).pack(side="left")

    try:
        base_yr = int(current_year)
    except ValueError:
        base_yr = int(get_current_buddhist_year())

    def _pick_term(t_str: str, y_str: str):
        ent_new_term.delete(0, "end")
        ent_new_term.insert(0, t_str)
        ent_new_year.delete(0, "end")
        ent_new_year.insert(0, y_str)

    for lbl_t, yr_t in [
        (f"2/{base_yr}", str(base_yr)),
        (f"1/{base_yr + 1}", str(base_yr + 1)),
        (f"2/{base_yr + 1}", str(base_yr + 1)),
    ]:
        ctk.CTkButton(
            quick_row,
            text=lbl_t,
            width=76,
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=lambda t=lbl_t, y=yr_t: _pick_term(t, y),
        ).pack(side="left", padx=(0, 6))

    # Info / Assurance banner
    info_box = ctk.CTkFrame(
        body,
        corner_radius=AppTheme.RADIUS,
        fg_color="#EFF6FF",
        border_width=1,
        border_color="#BFDBFE",
    )
    info_box.pack(fill="x", pady=(0, 14))
    ctk.CTkLabel(
        info_box,
        text=(
            "📌 สิ่งที่ระบบจะดำเนินการเมื่อยืนยันเปิดภาคเรียนใหม่:\n"
            "• เพิ่มและตั้งค่าภาคเรียนใหม่เป็นภาคเรียนปัจจุบันของทั้งระบบทันที\n"
            "• นักศึกษาที่กำลังศึกษาอยู่ทุกคนจะเริ่มต้นสถานะ 'ยังไม่ชำระ (UNPAID / ฿0.00)' ในภาคเรียนใหม่\n"
            "• ข้อมูลการชำระเงินและใบเสร็จของภาคเรียนก่อนหน้าทั้งหมดจะถูกเก็บรักษาไว้ครบถ้วน ไม่ถูกลบ"
        ),
        font=(AppTheme.FONT_FAMILY, 12),
        text_color="#1E3A8A",
        justify="left",
        anchor="w",
        wraplength=490,
    ).pack(fill="x", padx=14, pady=10)

    def _confirm_open_term():
        new_term = ent_new_term.get().strip()
        new_year = ent_new_year.get().strip() or extract_academic_year_from_term(new_term)
        if not new_term:
            messagebox.showwarning("ระบุภาคเรียน", f"กรุณาระบุภาค/ปีการศึกษาใหม่ (เช่น {suggested_term})", parent=modal)
            return
        try:
            res = db.open_new_academic_term(
                term_code=new_term,
                academic_year=new_year,
                actor=session.username,
                role=session.role,
            )
        except Exception as exc:
            messagebox.showerror("เปิดภาคเรียนไม่สำเร็จ", f"ไม่สามารถเปิดภาคเรียนใหม่ได้:\n{exc}", parent=modal)
            return

        actual_term = str(res.get("term_code") or new_term).strip()
        actual_year = str(res.get("academic_year") or new_year).strip()
        config["current_semester"] = actual_term
        config["fiscal_year"] = actual_year
        try:
            save_config(config)
        except Exception:
            pass

        if on_success is not None:
            try:
                on_success(res)
            except Exception:
                pass

        try:
            modal.destroy()
        except Exception:
            pass

        messagebox.showinfo(
            "เปิดภาคเรียนใหม่สำเร็จ",
            f"เปิดภาคเรียนใหม่ '{actual_term}' (ปีการศึกษา {actual_year}) เรียบร้อยแล้ว!\n\n"
            f"• นักศึกษากำลังศึกษาทั้งหมด: {res.get('active_students', 0):,} คน\n"
            f"• สร้างรายการลงทะเบียนใหม่ (UNPAID / ฿0.00): {res.get('created_enrollments', 0):,} คน\n"
            f"• รายการที่มีอยู่แล้วในภาคเรียนนี้: {res.get('existing_enrollments', 0):,} คน\n"
            f"• ข้ามผู้จบการศึกษา: {res.get('skipped_graduated', 0):,} คน\n\n"
            f"ประวัติการชำระเงินของภาคเรียนก่อนหน้าทั้งหมดยังคงอยู่ครบถ้วน",
            parent=parent_view.winfo_toplevel(),
        )

    btn_row = ctk.CTkFrame(body, fg_color="transparent")
    btn_row.pack(fill="x", side="bottom")

    btn_confirm = ctk.CTkButton(
        btn_row,
        text="🚀 ยืนยันเปิดภาคเรียนใหม่",
        height=40,
        width=220,
        corner_radius=AppTheme.RADIUS,
        fg_color=AppTheme.COLOR_PRIMARY_BLUE,
        hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
        text_color="#FFFFFF",
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
        command=_confirm_open_term,
    )
    btn_confirm.pack(side="right")

    btn_cancel = ctk.CTkButton(
        btn_row,
        text="ยกเลิก",
        height=40,
        width=100,
        corner_radius=AppTheme.RADIUS,
        fg_color=AppTheme.COLOR_NEUTRAL_BTN,
        hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
        text_color=AppTheme.COLOR_TEXT_SECONDARY,
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
        command=modal.destroy,
    )
    btn_cancel.pack(side="right", padx=(0, 8))

    modal.ent_new_term = ent_new_term
    modal.ent_new_year = ent_new_year
    modal.btn_confirm = btn_confirm
    modal.confirm_action = _confirm_open_term
    return modal


def _open_promote_students_dialog(
    parent_view: ctk.CTkFrame,
    db: DatabaseManager,
    session: UserSession,
    config: Dict[str, Any],
    on_success: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> ctk.CTkToplevel:
    """Opens the 'เลื่อนชั้นปีอัตโนมัติ' preview & confirmation modal."""
    default_year = str(config.get("fiscal_year") or get_current_buddhist_year())

    modal = ctk.CTkToplevel(parent_view)
    modal.title("🎓 เลื่อนชั้นปีอัตโนมัติ (ขึ้นปีการศึกษาใหม่)")
    modal.resizable(False, False)
    modal.configure(fg_color="#FFFFFF")
    _center_modal_over_parent(modal, parent_view, 640, 560)
    try:
        modal.transient(parent_view.winfo_toplevel())
        modal.grab_set()
    except Exception:
        pass

    body = ctk.CTkFrame(modal, fg_color="transparent")
    body.pack(fill="both", expand=True, padx=22, pady=18)

    ctk.CTkLabel(
        body,
        text="🎓 เลื่อนชั้นปีอัตโนมัติ (ขึ้นปีการศึกษาใหม่)",
        font=(AppTheme.FONT_FAMILY, 17, "bold"),
        text_color=AppTheme.COLOR_TEXT,
        anchor="w",
    ).pack(fill="x", pady=(0, 2))

    ctk.CTkLabel(
        body,
        text="ตรวจสอบสรุปจำนวนนักศึกษาที่จะเลื่อนชั้นปีและจบการศึกษาก่อนยืนยันดำเนินการจริง",
        font=(AppTheme.FONT_FAMILY, 12),
        text_color=AppTheme.COLOR_TEXT_MUTED,
        anchor="w",
    ).pack(fill="x", pady=(0, 10))

    # Controls bar
    ctrl = ctk.CTkFrame(
        body,
        corner_radius=AppTheme.RADIUS,
        fg_color="#F8FAFC",
        border_width=1,
        border_color=AppTheme.COLOR_BORDER,
    )
    ctrl.pack(fill="x", pady=(0, 10))

    c_row1 = ctk.CTkFrame(ctrl, fg_color="transparent")
    c_row1.pack(fill="x", padx=14, pady=(10, 4))
    ctk.CTkLabel(
        c_row1,
        text="ปีการศึกษาที่บันทึก (พ.ศ.):",
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
        text_color=AppTheme.COLOR_TEXT,
    ).pack(side="left", padx=(0, 8))
    ent_promo_year = make_entry(c_row1, width=95, height=32, font_size=13, bold=True)
    ent_promo_year.pack(side="left", padx=(0, 12))
    ent_promo_year.insert(0, default_year)

    var_graduate = ctk.BooleanVar(value=True)
    chk_graduate = ctk.CTkCheckBox(
        ctrl,
        text="ปรับสถานะนักศึกษาชั้นปีสุดท้าย (ปวช.3 / ปวส.2 / ทล.บ.2) เป็น 'จบการศึกษา' (คงประวัติใบเสร็จไว้ทั้งหมด)",
        variable=var_graduate,
        font=(AppTheme.FONT_FAMILY, 12, "bold"),
        text_color=AppTheme.COLOR_TEXT_SECONDARY,
        fg_color=AppTheme.COLOR_PRIMARY_BLUE,
        hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
    )
    chk_graduate.pack(anchor="w", padx=14, pady=(4, 10))

    # Summary strip
    lbl_summary = ctk.CTkLabel(
        body,
        text="กำลังคำนวณรายการเลื่อนชั้นปี...",
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
        text_color=AppTheme.COLOR_PRIMARY_BLUE,
        anchor="w",
    )
    lbl_summary.pack(fill="x", pady=(0, 8))

    # Scrollable preview list
    preview_scroll = ctk.CTkScrollableFrame(
        body,
        fg_color="#F8FAFC",
        corner_radius=AppTheme.RADIUS,
        border_width=1,
        border_color=AppTheme.COLOR_BORDER,
        height=230,
    )
    preview_scroll.pack(fill="both", expand=True, pady=(0, 10))

    # Safety note
    ctk.CTkLabel(
        body,
        text="🔒 ปลอดภัย 100%: ประวัติใบเสร็จรับเงินและข้อมูลการชำระเงินทุกภาคเรียนที่ผ่านมาจะไม่ถูกลบหรือเปลี่ยนแปลง",
        font=(AppTheme.FONT_FAMILY, 12),
        text_color="#047857",
        anchor="w",
    ).pack(fill="x", pady=(0, 10))

    btn_row = ctk.CTkFrame(body, fg_color="transparent")
    btn_row.pack(fill="x", side="bottom")

    btn_confirm = ctk.CTkButton(
        btn_row,
        text="✅ ยืนยันเลื่อนชั้นปีอัตโนมัติ",
        height=40,
        width=230,
        corner_radius=AppTheme.RADIUS,
        fg_color=AppTheme.COLOR_PRIMARY_BLUE,
        hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
        text_color="#FFFFFF",
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
    )
    btn_confirm.pack(side="right")

    btn_cancel = ctk.CTkButton(
        btn_row,
        text="ยกเลิก",
        height=40,
        width=100,
        corner_radius=AppTheme.RADIUS,
        fg_color=AppTheme.COLOR_NEUTRAL_BTN,
        hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
        text_color=AppTheme.COLOR_TEXT_SECONDARY,
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
        command=modal.destroy,
    )
    btn_cancel.pack(side="right", padx=(0, 8))

    preview_holder: Dict[str, Any] = {}

    def _refresh_preview():
        for child in preview_scroll.winfo_children():
            child.destroy()
        yr_val = ent_promo_year.get().strip() or default_year
        try:
            prev = db.preview_promote_students(
                academic_year=yr_val,
                graduate_top_levels=bool(var_graduate.get()),
            )
        except Exception as exc:
            lbl_summary.configure(text=f"เกิดข้อผิดพลาดในการตรวจสอบข้อมูล: {exc}", text_color=AppTheme.COLOR_DANGER)
            btn_confirm.configure(state="disabled")
            return

        preview_holder["data"] = prev
        modal.preview_data = prev
        tot_act = int(prev.get("total_active", 0))
        prom_cnt = int(prev.get("promoted_count", 0))
        grad_cnt = int(prev.get("graduated_count", 0))
        skip_cnt = int(prev.get("skipped_count", 0))

        lbl_summary.configure(
            text=(
                f"นักศึกษาปัจจุบัน {tot_act:,} คน  •  "
                f"เลื่อนชั้นปี {prom_cnt:,} คน  •  "
                f"จบการศึกษา {grad_cnt:,} คน  •  "
                f"คงเดิม {skip_cnt:,} คน"
            ),
            text_color=AppTheme.COLOR_PRIMARY_BLUE,
        )

        transitions = prev.get("transitions") or []
        if not transitions:
            ctk.CTkLabel(
                preview_scroll,
                text="ไม่พบนักศึกษาที่เข้าเงื่อนไขการเลื่อนชั้นปีหรือจบการศึกษา",
                font=(AppTheme.FONT_FAMILY, 13),
                text_color=AppTheme.COLOR_TEXT_MUTED,
            ).pack(pady=30)
        else:
            for tr in transitions:
                action = str(tr.get("action") or "").upper()
                from_lvl = str(tr.get("from_level") or "-")
                to_lvl = str(tr.get("to_level") or "-")
                cnt = int(tr.get("count", 0))
                samples = tr.get("samples") or []

                if action == "GRADUATE":
                    bg_c = "#FEF3C7"
                    bd_c = "#FDE68A"
                    txt_c = "#92400E"
                    title_txt = f"🎓 {from_lvl}  ➔  จบการศึกษา ({to_lvl})"
                elif action == "PROMOTE":
                    bg_c = "#EFF6FF"
                    bd_c = "#BFDBFE"
                    txt_c = "#1E40AF"
                    title_txt = f"⬆️ {from_lvl}  ➔  {to_lvl}"
                else:
                    bg_c = "#FFFFFF"
                    bd_c = AppTheme.COLOR_BORDER
                    txt_c = AppTheme.COLOR_TEXT_SECONDARY
                    title_txt = f"• {from_lvl} (คงเดิม / ข้าม)"

                card = ctk.CTkFrame(
                    preview_scroll,
                    corner_radius=AppTheme.RADIUS,
                    fg_color=bg_c,
                    border_width=1,
                    border_color=bd_c,
                )
                card.pack(fill="x", padx=6, pady=4)
                top_r = ctk.CTkFrame(card, fg_color="transparent")
                top_r.pack(fill="x", padx=12, pady=(8, 4 if samples else 8))
                ctk.CTkLabel(
                    top_r,
                    text=title_txt,
                    font=(AppTheme.FONT_FAMILY, 13, "bold"),
                    text_color=txt_c,
                    anchor="w",
                ).pack(side="left")
                ctk.CTkLabel(
                    top_r,
                    text=f"{cnt:,} คน",
                    font=(AppTheme.FONT_FAMILY, 13, "bold"),
                    text_color=txt_c,
                    anchor="e",
                ).pack(side="right")

                if samples:
                    sample_strs = []
                    for sm in samples[:4]:
                        if isinstance(sm, dict):
                            sc = sm.get("student_code", "")
                            sn = sm.get("full_name", "")
                            sample_strs.append(f"{sc} {sn}".strip())
                        else:
                            sample_strs.append(str(sm))
                    more_txt = f" (+อีก {cnt - len(sample_strs):,} คน)" if cnt > len(sample_strs) else ""
                    ctk.CTkLabel(
                        card,
                        text="ตัวอย่าง: " + ", ".join(sample_strs) + more_txt,
                        font=(AppTheme.FONT_FAMILY, 11),
                        text_color=AppTheme.COLOR_TEXT_MUTED,
                        anchor="w",
                        wraplength=540,
                    ).pack(fill="x", padx=12, pady=(0, 8))

        total_affected = prom_cnt + grad_cnt
        if total_affected > 0:
            btn_confirm.configure(
                state="normal",
                text=f"✅ ยืนยันเลื่อนชั้นปี ({total_affected:,} คน)",
            )
        else:
            btn_confirm.configure(
                state="disabled",
                text="ไม่มีรายการที่ต้องดำเนินการ",
            )

    def _confirm_promote():
        yr_val = ent_promo_year.get().strip() or default_year
        grad_top = bool(var_graduate.get())
        try:
            res = db.promote_students(
                actor=session.username,
                role=session.role,
                academic_year=yr_val,
                graduate_top_levels=grad_top,
                dry_run=False,
            )
        except Exception as exc:
            messagebox.showerror("เลื่อนชั้นปีไม่สำเร็จ", f"ไม่สามารถดำเนินการเลื่อนชั้นปีได้:\n{exc}", parent=modal)
            return

        if on_success is not None:
            try:
                on_success(res)
            except Exception:
                pass

        try:
            modal.destroy()
        except Exception:
            pass

        prom_lines = [f"  • {k}: {v:,} คน" for k, v in (res.get("promotion_summary") or {}).items()]
        grad_lines = [f"  • {k} ➔ จบการศึกษา: {v:,} คน" for k, v in (res.get("graduation_summary") or {}).items()]
        detail_lines = "\n".join(prom_lines + grad_lines)
        messagebox.showinfo(
            "เลื่อนชั้นปีอัตโนมัติสำเร็จ",
            f"ดำเนินการเลื่อนชั้นปีสำหรับปีการศึกษา {res.get('academic_year', yr_val)} เรียบร้อยแล้ว!\n\n"
            f"• เลื่อนชั้นปีทั้งหมด: {res.get('promoted_count', 0):,} คน\n"
            f"• ปรับสถานะจบการศึกษา: {res.get('graduated_count', 0):,} คน\n"
            f"• คงเดิม/ข้าม: {res.get('skipped_count', 0):,} คน\n"
            + (f"\nรายละเอียด:\n{detail_lines}" if detail_lines else ""),
            parent=parent_view.winfo_toplevel(),
        )

    chk_graduate.configure(command=_refresh_preview)
    btn_confirm.configure(command=_confirm_promote)
    _refresh_preview()

    modal.ent_promo_year = ent_promo_year
    modal.var_graduate = var_graduate
    modal.btn_confirm = btn_confirm
    modal.refresh_preview = _refresh_preview
    modal.confirm_action = _confirm_promote
    return modal


def open_fee_preset_manager_dialog(
    parent_view,
    db: DatabaseManager,
    session: UserSession,
    on_changed: Optional[Callable[[], None]] = None,
    initial_items: Optional[List[Dict[str, Any]]] = None,
    initial_name: str = "",
):
    """
    Visual Manager for Editable 1-Click Fee Presets (จัดการชุดรายการค่าธรรมเนียมสำเร็จรูป).
    Allows creating, editing, and deleting presets that appear as 1-click buttons in POS & Batch views.
    """
    modal, close_modal = create_centered_modal(
        parent_view,
        "⚡ จัดการชุดรายการค่าธรรมเนียมสำเร็จรูป (Fee Presets)",
        width=980,
        height=660,
    )

    # Top Header Banner
    hdr = ctk.CTkFrame(modal, fg_color="#0F172A", corner_radius=0, height=58)
    hdr.pack(side="top", fill="x")
    hdr.pack_propagate(False)
    ctk.CTkLabel(
        hdr,
        text="⚡ จัดการชุดรายการค่าธรรมเนียมสำเร็จรูป (เพิ่ม / แก้ไข / ลบ ปุ่มคลิกเดียว)",
        font=(AppTheme.FONT_FAMILY, 16, "bold"),
        text_color="#FFFFFF",
    ).pack(side="left", padx=18, pady=12)

    ctk.CTkLabel(
        hdr,
        text="ชุดที่บันทึกไว้จะแสดงเป็นปุ่มลัดทันทีในหน้าออกใบเสร็จ",
        font=(AppTheme.FONT_FAMILY, 12),
        text_color="#94A3B8",
    ).pack(side="right", padx=18)

    # Bottom Footer
    footer = ctk.CTkFrame(modal, fg_color="#FFFFFF", corner_radius=0, height=56, border_width=1, border_color=AppTheme.COLOR_BORDER)
    footer.pack(side="bottom", fill="x")
    footer.pack_propagate(False)

    lbl_editor_total = ctk.CTkLabel(
        footer,
        text="รวมทั้งชุด: ฿0.00 (0 รายการ)",
        font=(AppTheme.FONT_FAMILY, 14, "bold"),
        text_color=AppTheme.COLOR_PRIMARY_BLUE,
    )
    lbl_editor_total.pack(side="left", padx=18)

    btn_close = ctk.CTkButton(
        footer,
        text="ปิดหน้าต่าง",
        width=110,
        height=36,
        corner_radius=AppTheme.RADIUS_BTN,
        fg_color=AppTheme.COLOR_NEUTRAL_BTN,
        hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
        text_color=AppTheme.COLOR_TEXT_SECONDARY,
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
        command=close_modal,
    )
    btn_close.pack(side="right", padx=(6, 18), pady=10)

    btn_save = ctk.CTkButton(
        footer,
        text="💾 บันทึกชุดสำเร็จรูป",
        width=190,
        height=36,
        corner_radius=AppTheme.RADIUS_BTN,
        fg_color=AppTheme.COLOR_PRIMARY_BLUE,
        hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
        text_color="#FFFFFF",
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
    )
    btn_save.pack(side="right", padx=6, pady=10)

    # Main Split Body
    body = ctk.CTkFrame(modal, fg_color=AppTheme.COLOR_BG, corner_radius=0)
    body.pack(fill="both", expand=True, padx=14, pady=12)
    body.grid_columnconfigure(0, weight=0, minsize=300)
    body.grid_columnconfigure(1, weight=1)
    body.grid_rowconfigure(0, weight=1)

    # Left Column: Saved Presets List
    left_card = ctk.CTkFrame(
        body,
        fg_color=AppTheme.COLOR_SURFACE,
        corner_radius=AppTheme.RADIUS,
        border_width=1,
        border_color=AppTheme.COLOR_BORDER,
    )
    left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

    l_top = ctk.CTkFrame(left_card, fg_color="transparent")
    l_top.pack(fill="x", padx=12, pady=(10, 6))
    ctk.CTkLabel(
        l_top,
        text="รายการชุดสำเร็จรูปทั้งหมด",
        font=(AppTheme.FONT_FAMILY, 13, "bold"),
        text_color=AppTheme.COLOR_TEXT,
    ).pack(side="left")

    btn_new_preset = ctk.CTkButton(
        l_top,
        text="➕ สร้างชุดใหม่",
        width=105,
        height=28,
        corner_radius=AppTheme.RADIUS_BTN,
        fg_color=AppTheme.COLOR_SUCCESS,
        hover_color=AppTheme.COLOR_SUCCESS_HOVER,
        text_color="#FFFFFF",
        font=(AppTheme.FONT_FAMILY, 11, "bold"),
    )
    btn_new_preset.pack(side="right")

    presets_scroll = ctk.CTkScrollableFrame(left_card, fg_color="#F8FAFC", corner_radius=0)
    presets_scroll.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    btn_delete_preset = ctk.CTkButton(
        left_card,
        text="🗑️ ลบชุดที่เลือกอยู่",
        height=32,
        corner_radius=AppTheme.RADIUS_BTN,
        fg_color=AppTheme.COLOR_DANGER_BG,
        hover_color="#FEE2E2",
        text_color=AppTheme.COLOR_DANGER,
        font=(AppTheme.FONT_FAMILY, 12, "bold"),
    )
    btn_delete_preset.pack(fill="x", padx=10, pady=(0, 10))

    # Right Column: Preset Editor
    right_card = ctk.CTkFrame(
        body,
        fg_color=AppTheme.COLOR_SURFACE,
        corner_radius=AppTheme.RADIUS,
        border_width=1,
        border_color=AppTheme.COLOR_BORDER,
    )
    right_card.grid(row=0, column=1, sticky="nsew")

    r_title = ctk.CTkFrame(right_card, fg_color="transparent")
    r_title.pack(fill="x", padx=14, pady=(10, 6))
    lbl_mode_badge = ctk.CTkLabel(
        r_title,
        text="✨ สร้างชุดรายการใหม่",
        font=(AppTheme.FONT_FAMILY, 14, "bold"),
        text_color=AppTheme.COLOR_ACCENT,
    )
    lbl_mode_badge.pack(side="left")

    meta_grid = ctk.CTkFrame(right_card, fg_color="transparent")
    meta_grid.pack(fill="x", padx=14, pady=(0, 8))
    meta_grid.grid_columnconfigure(1, weight=2)
    meta_grid.grid_columnconfigure(3, weight=1)

    ctk.CTkLabel(meta_grid, text="ชื่อชุดสำเร็จรูป:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY).grid(row=0, column=0, sticky="w", padx=(0, 6), pady=3)
    ent_preset_name = make_entry(meta_grid, height=32, font_size=12, bold=True, placeholder_text="เช่น ชุด ปวช.1 คอมพิวเตอร์ / ชุด ปวส. พิเศษ")
    ent_preset_name.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=3)

    curricula_opts = ["ทุกหลักสูตร"] + (db.get_options("CURRICULUM") or ["หลักสูตรในระบบ-ปวช", "หลักสูตรในระบบ-ปวส"])
    preset_curr_var = ctk.StringVar(value=curricula_opts[0])
    ctk.CTkLabel(meta_grid, text="กลุ่มหลักสูตร:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY).grid(row=0, column=2, sticky="w", padx=(0, 6), pady=3)
    opt_preset_curr = make_dropdown(meta_grid, values=curricula_opts, variable=preset_curr_var, width=180, height=32, font_size=12, bold=False)
    opt_preset_curr.grid(row=0, column=3, sticky="ew", pady=3)

    ctk.CTkLabel(meta_grid, text="คำอธิบายสั้นๆ:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY).grid(row=1, column=0, sticky="w", padx=(0, 6), pady=3)
    ent_preset_desc = make_entry(meta_grid, height=30, font_size=12, bold=False, placeholder_text="คำอธิบายเพิ่มเติม (ไม่บังคับ)")
    ent_preset_desc.grid(row=1, column=1, columnspan=3, sticky="ew", pady=3)

    # Quick Add Item Toolbar (Catalog picker + Custom input)
    add_bar = ctk.CTkFrame(right_card, fg_color="#F8FAFC", corner_radius=AppTheme.RADIUS, border_width=1, border_color=AppTheme.COLOR_BORDER)
    add_bar.pack(fill="x", padx=14, pady=(2, 8))

    r_cat = ctk.CTkFrame(add_bar, fg_color="transparent")
    r_cat.pack(fill="x", padx=10, pady=(8, 4))

    all_catalog = db.get_fee_catalog("ALL") or []
    cat_map: Dict[str, Dict[str, Any]] = {}
    cat_labels: List[str] = []
    for f in all_catalog:
        lbl = f"{f['fee_name']} ({float(f['default_price']):,.2f} บ.)"
        cat_map[lbl] = f
        cat_labels.append(lbl)
    if not cat_labels:
        cat_labels = ["(ยังไม่มีรายการในคลัง)"]

    pick_var = ctk.StringVar(value=cat_labels[0])
    ctk.CTkLabel(r_cat, text="เลือกจากคลัง:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(side="left", padx=(0, 6))
    opt_pick = make_dropdown(r_cat, values=cat_labels, variable=pick_var, width=320, height=30, font_size=12, bold=False)
    opt_pick.pack(side="left", fill="x", expand=True, padx=(0, 6))

    btn_add_from_cat = ctk.CTkButton(
        r_cat,
        text="+ เพิ่มจากคลัง",
        width=110,
        height=30,
        corner_radius=AppTheme.RADIUS_BTN,
        fg_color=AppTheme.COLOR_PRIMARY_BLUE,
        hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
        text_color="#FFFFFF",
        font=(AppTheme.FONT_FAMILY, 12, "bold"),
    )
    btn_add_from_cat.pack(side="left")

    r_cust = ctk.CTkFrame(add_bar, fg_color="transparent")
    r_cust.pack(fill="x", padx=10, pady=(2, 8))

    ent_cust_name = make_entry(r_cust, height=30, font_size=12, bold=False, placeholder_text="หรือพิมพ์ชื่อรายการเอง...")
    ent_cust_name.pack(side="left", fill="x", expand=True, padx=(0, 6))
    ent_cust_qty = make_entry(r_cust, width=65, height=30, font_size=12, bold=True, placeholder_text="จำนวน")
    ent_cust_qty.insert(0, "1")
    ent_cust_qty.pack(side="left", padx=(0, 6))
    ent_cust_price = make_entry(r_cust, width=95, height=30, font_size=12, bold=True, placeholder_text="ราคา (บ.)")
    ent_cust_price.insert(0, "0.00")
    ent_cust_price.pack(side="left", padx=(0, 6))

    btn_add_cust = ctk.CTkButton(
        r_cust,
        text="+ เพิ่มกำหนดเอง",
        width=110,
        height=30,
        corner_radius=AppTheme.RADIUS_BTN,
        fg_color=AppTheme.COLOR_SECONDARY_BG,
        hover_color=AppTheme.COLOR_SECONDARY_HOVER,
        border_width=1,
        border_color=AppTheme.COLOR_SECONDARY_BORDER,
        text_color=AppTheme.COLOR_SECONDARY_TEXT,
        font=(AppTheme.FONT_FAMILY, 12, "bold"),
    )
    btn_add_cust.pack(side="left")

    # Items List Header
    ihdr = ctk.CTkFrame(right_card, fg_color="#1E293B", corner_radius=0, height=28)
    ihdr.pack(fill="x", padx=14)
    ihdr.pack_propagate(False)
    ctk.CTkLabel(ihdr, text="  รายการค่าธรรมเนียมในชุดนี้", font=(AppTheme.FONT_FAMILY, 11, "bold"), text_color="#F8FAFC", anchor="w").pack(side="left", fill="x", expand=True, padx=(6, 4))
    ctk.CTkLabel(ihdr, text="จำนวน/นก.", width=72, font=(AppTheme.FONT_FAMILY, 11, "bold"), text_color="#F8FAFC", anchor="center").pack(side="left", padx=4)
    ctk.CTkLabel(ihdr, text="ราคา/หน่วย", width=96, font=(AppTheme.FONT_FAMILY, 11, "bold"), text_color="#F8FAFC", anchor="center").pack(side="left", padx=4)
    ctk.CTkLabel(ihdr, text="ลบ", width=44, font=(AppTheme.FONT_FAMILY, 11, "bold"), text_color="#F8FAFC", anchor="center").pack(side="left", padx=(4, 10))

    items_scroll = ctk.CTkScrollableFrame(right_card, fg_color="#F8FAFC", corner_radius=0, border_width=1, border_color=AppTheme.COLOR_BORDER)
    items_scroll.pack(fill="both", expand=True, padx=14, pady=(0, 10))

    state: Dict[str, Any] = {
        "selected_id": None,
        "items": [],
        "row_vars": [],
    }

    def _sync_state_from_row_vars():
        for idx, (qv, pv) in enumerate(state["row_vars"]):
            if idx >= len(state["items"]):
                break
            try:
                q_val = float((qv.get() or "0").replace(",", "").strip())
            except ValueError:
                q_val = 0.0
            try:
                p_val = max(0.0, float((pv.get() or "0").replace(",", "").strip()))
            except ValueError:
                p_val = float(state["items"][idx].get("unit_price", 0.0) or 0.0)
            state["items"][idx]["quantity"] = q_val
            state["items"][idx]["unit_price"] = p_val
            eff = q_val if q_val > 0 else 1.0
            state["items"][idx]["line_total"] = round(eff * p_val, 2)

    def _update_total_label():
        _sync_state_from_row_vars()
        tot = sum(float(i.get("line_total", 0.0) or 0.0) for i in state["items"])
        lbl_editor_total.configure(text=f"รวมทั้งชุด: ฿{tot:,.2f} บาท ({len(state['items'])} รายการ)")

    def _render_items():
        for w in items_scroll.winfo_children():
            w.destroy()
        state["row_vars"] = []
        if not state["items"]:
            ctk.CTkLabel(
                items_scroll,
                text="ยังไม่มีรายการในชุดนี้ — เลือกจากคลังหรือพิมพ์เพิ่มด้านบนได้เลย",
                font=(AppTheme.FONT_FAMILY, 12),
                text_color=AppTheme.COLOR_TEXT_MUTED,
            ).pack(pady=30)
            _update_total_label()
            return

        for idx, it in enumerate(state["items"]):
            bg = "#FFFFFF" if idx % 2 == 0 else "#F1F5F9"
            row = ctk.CTkFrame(items_scroll, fg_color=bg, corner_radius=0, height=34)
            row.pack(fill="x", pady=1, padx=2)
            row.pack_propagate(False)

            ctk.CTkLabel(
                row,
                text=f" {idx + 1}. {it.get('item_name', '')}",
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                text_color=AppTheme.COLOR_TEXT,
                anchor="w",
            ).pack(side="left", fill="x", expand=True, padx=(6, 4))

            q_init = float(it.get("quantity", 0.0) or 0.0)
            qv = ctk.StringVar(value=f"{q_init:g}" if q_init > 0 else "1")
            pv = ctk.StringVar(value=f"{float(it.get('unit_price', 0.0) or 0.0):.2f}")
            state["row_vars"].append((qv, pv))

            eq = ctk.CTkEntry(row, textvariable=qv, width=64, height=26, corner_radius=AppTheme.RADIUS_INPUT, border_width=1, border_color=AppTheme.COLOR_INPUT_BORDER, fg_color="#FFFFFF", font=(AppTheme.FONT_FAMILY, 12, "bold"), justify="center")
            eq.pack(side="left", padx=4)
            eq.bind("<KeyRelease>", lambda _e: _update_total_label())

            ep = ctk.CTkEntry(row, textvariable=pv, width=90, height=26, corner_radius=AppTheme.RADIUS_INPUT, border_width=1, border_color=AppTheme.COLOR_INPUT_BORDER, fg_color="#FFFFFF", font=(AppTheme.FONT_FAMILY, 12, "bold"), justify="right")
            ep.pack(side="left", padx=4)
            ep.bind("<KeyRelease>", lambda _e: _update_total_label())

            def _remove_at(i=idx):
                _sync_state_from_row_vars()
                if 0 <= i < len(state["items"]):
                    state["items"].pop(i)
                    _render_items()

            ctk.CTkButton(
                row,
                text="✕",
                width=34,
                height=24,
                corner_radius=AppTheme.RADIUS_BTN,
                fg_color=AppTheme.COLOR_DANGER_BG,
                hover_color="#FEE2E2",
                text_color=AppTheme.COLOR_DANGER,
                font=(AppTheme.FONT_FAMILY, 11, "bold"),
                command=_remove_at,
            ).pack(side="left", padx=(4, 6))

        _update_total_label()

    def _start_new(prefill_items: Optional[List[Dict[str, Any]]] = None, prefill_name: str = ""):
        state["selected_id"] = None
        state["items"] = [dict(it) for it in (prefill_items or [])]
        lbl_mode_badge.configure(text="✨ สร้างชุดรายการสำเร็จรูปใหม่")
        ent_preset_name.delete(0, "end")
        if prefill_name:
            ent_preset_name.insert(0, prefill_name)
        ent_preset_desc.delete(0, "end")
        preset_curr_var.set(curricula_opts[0])
        btn_delete_preset.configure(state="disabled")
        _render_items()
        _refresh_preset_list()

    def _load_preset_into_editor(preset: Dict[str, Any]):
        state["selected_id"] = int(preset["id"])
        state["items"] = [dict(it) for it in preset.get("items", [])]
        lbl_mode_badge.configure(text=f"✏️ กำลังแก้ไข: {preset['preset_name']}")
        ent_preset_name.delete(0, "end")
        ent_preset_name.insert(0, str(preset.get("preset_name", "")))
        ent_preset_desc.delete(0, "end")
        ent_preset_desc.insert(0, str(preset.get("description", "")))
        cval = str(preset.get("curriculum_name") or "ทุกหลักสูตร")
        preset_curr_var.set(cval if cval in curricula_opts else curricula_opts[0])
        btn_delete_preset.configure(state="normal")
        _render_items()
        _refresh_preset_list()

    def _refresh_preset_list():
        for w in presets_scroll.winfo_children():
            w.destroy()
        presets = db.get_fee_presets() if hasattr(db, "get_fee_presets") else []
        if not presets:
            ctk.CTkLabel(
                presets_scroll,
                text="ยังไม่มีชุดรายการสำเร็จรูป\nกด '➕ สร้างชุดใหม่' เพื่อเริ่มต้น",
                font=(AppTheme.FONT_FAMILY, 12),
                text_color=AppTheme.COLOR_TEXT_MUTED,
            ).pack(pady=24)
            return
        for p in presets:
            is_sel = state["selected_id"] == int(p["id"])
            card_bg = "#DBEAFE" if is_sel else "#FFFFFF"
            card_bd = AppTheme.COLOR_PRIMARY_BLUE if is_sel else AppTheme.COLOR_BORDER
            card = ctk.CTkFrame(
                presets_scroll,
                fg_color=card_bg,
                corner_radius=AppTheme.RADIUS,
                border_width=2 if is_sel else 1,
                border_color=card_bd,
            )
            card.pack(fill="x", pady=4, padx=4)

            btn_sel = ctk.CTkButton(
                card,
                text=f"⚡ {p['preset_name']}\n{p['item_count']} รายการ • ฿{float(p['total_amount']):,.2f}",
                anchor="w",
                height=52,
                corner_radius=0,
                fg_color="transparent",
                hover_color="#EFF6FF",
                text_color=AppTheme.COLOR_ACCENT if is_sel else AppTheme.COLOR_TEXT,
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                command=lambda pr=p: _load_preset_into_editor(pr),
            )
            btn_sel.pack(fill="x", padx=6, pady=4)

    def _add_from_catalog():
        _sync_state_from_row_vars()
        f = cat_map.get(pick_var.get())
        if not f:
            return
        cred = float(f.get("default_credits", 0.0) or 0.0)
        ctype = str(f.get("calc_type", "FIXED")).upper()
        q_val = cred if (ctype == "PER_CREDIT" and cred > 0) else 0.0
        p_val = float(f.get("default_price", 0.0) or 0.0)
        state["items"].append(
            {
                "fee_code": str(f.get("fee_code") or "CUSTOM"),
                "curriculum_name": str(f.get("curriculum_name") or ""),
                "item_name": str(f.get("fee_name") or ""),
                "quantity": q_val,
                "unit_price": p_val,
                "line_total": round((q_val if q_val > 0 else 1.0) * p_val, 2),
            }
        )
        _render_items()

    def _add_custom():
        _sync_state_from_row_vars()
        iname = ent_cust_name.get().strip()
        if not iname:
            highlight_missing_field(ent_cust_name, "กรุณาระบุชื่อรายการค่าธรรมเนียม", show_toast_msg=True)
            return
        try:
            q_val = float((ent_cust_qty.get() or "1").replace(",", "").strip())
            p_val = max(0.0, float((ent_cust_price.get() or "0").replace(",", "").strip()))
        except ValueError:
            highlight_missing_field(ent_cust_price, "กรุณาระบุจำนวนและราคาเป็นตัวเลข", show_toast_msg=True)
            return
        state["items"].append(
            {
                "fee_code": "CUSTOM",
                "curriculum_name": preset_curr_var.get(),
                "item_name": iname,
                "quantity": q_val if q_val > 1 else 0.0,
                "unit_price": p_val,
                "line_total": round((q_val if q_val > 0 else 1.0) * p_val, 2),
            }
        )
        ent_cust_name.delete(0, "end")
        ent_cust_qty.delete(0, "end")
        ent_cust_qty.insert(0, "1")
        ent_cust_price.delete(0, "end")
        ent_cust_price.insert(0, "0.00")
        _render_items()

    def _save_preset():
        _sync_state_from_row_vars()
        pname = ent_preset_name.get().strip()
        if not pname:
            highlight_missing_field(ent_preset_name, "กรุณาตั้งชื่อชุดรายการสำเร็จรูป", show_toast_msg=True)
            return
        if not state["items"]:
            messagebox.showwarning("ยังไม่มีรายการ", "กรุณาเพิ่มรายการค่าธรรมเนียมอย่างน้อย 1 รายการก่อนบันทึก", parent=modal)
            return
        # Normalize qty=1 fixed items back to 0.0 or keep >1 so display matches POS convention
        normalized_items = []
        for it in state["items"]:
            q = float(it.get("quantity", 0.0) or 0.0)
            p = float(it.get("unit_price", 0.0) or 0.0)
            normalized_items.append(
                {
                    "fee_code": it.get("fee_code", "CUSTOM"),
                    "curriculum_name": it.get("curriculum_name", preset_curr_var.get()),
                    "item_name": it.get("item_name", ""),
                    "quantity": q if q > 1 else 0.0,
                    "unit_price": p,
                }
            )
        try:
            saved_id = db.save_fee_preset(
                preset_name=pname,
                items=normalized_items,
                preset_id=state["selected_id"],
                description=ent_preset_desc.get().strip(),
                curriculum_name=preset_curr_var.get(),
                actor=getattr(session, "username", "admin"),
                role=getattr(session, "role", "ADMIN"),
            )
            saved_preset = db.get_fee_preset(saved_id)
            if saved_preset:
                _load_preset_into_editor(saved_preset)
            else:
                _refresh_preset_list()
            if on_changed is not None:
                on_changed()
            _call_show_toast(
                modal,
                "บันทึกชุดสำเร็จรูปแล้ว",
                f"ชุด '{pname}' ({len(normalized_items)} รายการ) พร้อมใช้งานทันที",
                kind="success",
            )
        except Exception as exc:
            messagebox.showerror("บันทึกไม่สำเร็จ", str(exc), parent=modal)

    def _delete_preset():
        if not state["selected_id"]:
            return
        pname = ent_preset_name.get().strip() or "ชุดนี้"
        if not messagebox.askyesno("ยืนยันการลบชุดสำเร็จรูป", f"ต้องการลบชุดรายการสำเร็จรูป '{pname}' ใช่หรือไม่?", parent=modal):
            return
        try:
            db.delete_fee_preset(
                state["selected_id"],
                actor=getattr(session, "username", "admin"),
                role=getattr(session, "role", "ADMIN"),
            )
            if on_changed is not None:
                on_changed()
            presets_left = db.get_fee_presets()
            if presets_left:
                _load_preset_into_editor(presets_left[0])
            else:
                _start_new()
            _call_show_toast(modal, "ลบชุดสำเร็จรูปแล้ว", f"ลบชุด '{pname}' เรียบร้อย", kind="info")
        except Exception as exc:
            messagebox.showerror("ลบไม่สำเร็จ", str(exc), parent=modal)

    btn_new_preset.configure(command=lambda: _start_new())
    btn_add_from_cat.configure(command=_add_from_catalog)
    btn_add_cust.configure(command=_add_custom)
    btn_save.configure(command=_save_preset)
    btn_delete_preset.configure(command=_delete_preset)

    if initial_items is not None:
        _start_new(prefill_items=initial_items, prefill_name=initial_name)
    else:
        existing_presets = db.get_fee_presets() if hasattr(db, "get_fee_presets") else []
        if existing_presets:
            _load_preset_into_editor(existing_presets[0])
        else:
            _start_new()

    modal.ent_preset_name = ent_preset_name
    modal.ent_cust_name = ent_cust_name
    modal.ent_cust_price = ent_cust_price
    modal.save_preset_action = _save_preset
    modal.add_custom_action = _add_custom
    modal.delete_preset_action = _delete_preset
    modal.start_new_action = _start_new
    modal.state = state
    return modal
