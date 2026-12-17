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
