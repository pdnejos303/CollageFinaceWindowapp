import datetime
import os
import re
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Callable, Dict, List, Optional, Tuple
import customtkinter as ctk

from core import receipt_gallery
from core.config import (
    backup_database,
    combine_receipt_no,
    export_full_zip_backup,
    extract_academic_year_from_term,
    format_next_receipt_number,
    format_receipt_date_thai,
    format_thai_date_short,
    get_current_buddhist_year,
    get_default_config,
    get_default_term,
    normalize_template_style,
    restore_database,
    split_receipt_prefix_and_number,
    thai_baht_text,
)
from core.database import DatabaseManager, ReceiptNumberError
from core.models import UserSession
from core.security import SecurityManager
from exporters.docx_exporter import DocxReceiptExporter
from exporters.excel_exporter import ExcelFinanceExporter
from exporters.pdf_exporter import PdfReceiptExporter
from exporters.webhook_exporter import FinanceWebhookDispatcher
from ui.components import (
    DataTable,
    SearchableDropdown,
    SectionHeader,
    StatCard,
    choose_export_folder,
    format_export_folder_button_text,
)
from ui.notifications import highlight_missing_field
from ui.theme import AppTheme
from ui.view_helpers import (
    ConfigNotifyMixin,
    TEMPLATE_STYLE_OPTIONS,
    _call_ask_receipt_number_resolution as ask_receipt_number_resolution,
    _call_open_document_file as open_document_file,
    _call_save_config as save_config,
    _call_show_toast as show_toast,
    _center_modal_over_parent,
    _extract_first_synced_path,
    _format_payment_status_th,
    _get_term_options_with_active,
    _invoke_open_in_gallery,
    _open_new_academic_term_dialog,
    _open_promote_students_dialog,
    _safe_sync_batch_receipt_images,
    _safe_sync_single_receipt_image,
    _style_label_from_code,
    create_centered_modal,
    export_document_auto,
    get_default_vc_fee_preset,
    make_dropdown,
    make_entry,
)


# ==============================================================================
# VIEW 3: RECEIPT REGISTER & DAILY REPORT (หน้า 3: ประวัติ & ยกเลิกใบเสร็จ)
# ==============================================================================
class ReceiptRegisterView(ctk.CTkFrame):
    """
    Minimal Receipt History & Void View with Unified Corporate Palette:
    - Top bar: เลือกวันที่ออกใบเสร็จ + ค้นหา + ยอดรวมสุทธิ + ปุ่ม 'พิมพ์รายงานประจำวัน'
    - Center: ตารางใบเสร็จ
    - Bottom bar: เลขใบเสร็จที่เลือก + ปุ่ม 'พิมพ์ใบเสร็จซ้ำ (.docx)' + ปุ่ม 'ยกเลิกใบเสร็จ (Void)'
    """

    def __init__(
        self,
        parent,
        db: DatabaseManager,
        session: UserSession,
        config: Dict[str, Any],
        on_navigate: Optional[Callable[[str], None]] = None,
        on_open_in_gallery: Optional[Callable[..., Any]] = None,
    ):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.session = session
        self.config = config
        self.on_navigate = on_navigate
        self.on_open_in_gallery = on_open_in_gallery
        self._linked_image_map: Dict[str, str] = {}
        self._last_gallery_sig: Optional[Any] = None
        self._current_page_receipts: Dict[str, Dict[str, Any]] = {}
        self._can_void: bool = SecurityManager.has_permission(
            getattr(self.session, "role", "") if self.session is not None else "",
            "ledger.void",
        )

        header = SectionHeader(
            self,
            "ประวัติใบเสร็จ & รายงานประจำวัน",
            "เลือกวันที่เพื่อดูสรุปยอดรายวัน • ดับเบิลคลิกแถวหรือคลิก 'คลังภาพ' เพื่อเปิดดูใบเสร็จในคลังภาพใบเสร็จ",
        )
        header.pack(fill="x", pady=(0, 10))
        header.add_action_button(
            "ส่งออกรายงาน Excel",
            self.export_excel_report,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        )
        header.add_action_button(
            "พิมพ์รายงานประจำวัน (.pdf)",
            self.export_daily_closing_docx,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
        )

        # Sub-tab switcher: ประวัติใบเสร็จ & รายงาน | ประวัติการทำงาน (Audit Log)
        subtab_bar = ctk.CTkFrame(self, fg_color="transparent")
        subtab_bar.pack(fill="x", pady=(0, 8))

        self.active_subtab = "receipts"
        self._audit_panel_built = False
        self._audit_has_perm = False
        self._audit_search_job: Optional[str] = None
        self._audit_data_version: int = -2

        self.btn_subtab_receipts = ctk.CTkButton(
            subtab_bar,
            text="ประวัติใบเสร็จ & รายงาน",
            height=36,
            corner_radius=AppTheme.RADIUS_BTN,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            command=lambda: self.switch_subtab("receipts"),
        )
        self.btn_subtab_receipts.pack(side="left", padx=(0, 8))

        self.btn_subtab_audit = ctk.CTkButton(
            subtab_bar,
            text="ประวัติการทำงาน (Audit Log)",
            height=36,
            corner_radius=AppTheme.RADIUS_BTN,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            command=lambda: self.switch_subtab("audit"),
        )
        self.btn_subtab_audit.pack(side="left")

        self.subtab_container = ctk.CTkFrame(self, fg_color="transparent")
        self.subtab_container.pack(fill="both", expand=True)
        self.subtab_container.grid_rowconfigure(0, weight=1)
        self.subtab_container.grid_columnconfigure(0, weight=1)

        self.panel_receipts = ctk.CTkFrame(self.subtab_container, fg_color="transparent")
        self.panel_audit = ctk.CTkFrame(self.subtab_container, fg_color="transparent")
        self.panel_receipts.grid(row=0, column=0, sticky="nsew")

        # ------------------------------------------------------------------
        # BOTTOM ACTION BAR: Reprint or Void Selected Receipt
        # ------------------------------------------------------------------
        action_bar = ctk.CTkFrame(
            self.panel_receipts,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        action_bar.pack(side="bottom", fill="x", pady=(12, 0))

        ab_in = ctk.CTkFrame(action_bar, fg_color="transparent")
        ab_in.pack(fill="x", padx=14, pady=10)

        ctk.CTkLabel(
            ab_in,
            text="เลขที่:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))

        self.ent_void_no = make_entry(
            ab_in,
            width=118,
            height=AppTheme.CTRL_H_MD,
            font_size=13,
            placeholder_text="คลิกเลือก...",
        )
        self.ent_void_no.pack(side="left", padx=(0, 6))

        self.btn_open_gallery = ctk.CTkButton(
            ab_in,
            text="🖼️ ดูในคลังภาพ",
            width=124,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SUCCESS,
            hover_color=AppTheme.COLOR_SUCCESS_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.open_selected_in_gallery,
        )
        self.btn_open_gallery.pack(side="left", padx=(0, 6))

        self.btn_reprint = ctk.CTkButton(
            ab_in,
            text="🖨️ พิมพ์ซ้ำ (.pdf)",
            width=136,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.reprint_selected_receipt,
        )
        self.btn_reprint.pack(side="left", padx=(0, 10))

        # Pack btn_void on the right FIRST so ent_void_reason can never push it off-screen
        self.btn_void = ctk.CTkButton(
            ab_in,
            text="🚫 ยกเลิก (Void)" if self._can_void else "🔒 ยกเลิก (เฉพาะ Admin)",
            width=158 if not self._can_void else 132,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_DANGER_BG if self._can_void else AppTheme.COLOR_NEUTRAL_BTN,
            hover_color="#FEE2E2" if self._can_void else AppTheme.COLOR_NEUTRAL_BTN,
            border_width=1,
            border_color=AppTheme.COLOR_DANGER_BORDER if self._can_void else AppTheme.COLOR_BORDER,
            text_color=AppTheme.COLOR_DANGER if self._can_void else AppTheme.COLOR_TEXT_MUTED,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            state="normal" if self._can_void else "disabled",
            command=self.void_by_number,
        )
        self.btn_void.pack(side="right")

        ctk.CTkLabel(
            ab_in,
            text="สาเหตุ:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))
        self.ent_void_reason = make_entry(ab_in, width=120, height=AppTheme.CTRL_H_MD, font_size=12, bold=False)
        self.ent_void_reason.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.ent_void_reason.insert(0, "รายการคลาดเคลื่อน / ออกใบเสร็จใหม่")
        if not self._can_void:
            self.ent_void_reason.configure(state="disabled")

        # ------------------------------------------------------------------
        # TOP DATE, PERIOD & UNIVERSAL SEARCH BAR
        # ------------------------------------------------------------------
        top_bar = ctk.CTkFrame(
            self.panel_receipts,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        top_bar.pack(side="top", fill="x", pady=(0, 10))

        tb_in = ctk.CTkFrame(top_bar, fg_color="transparent")
        tb_in.pack(fill="x", padx=16, pady=10)

        # Row 1: Universal Search (expand=True) + Date Scope Dropdown + Dynamic Date Container + Status Dropdown + Reset Button
        row1 = ctk.CTkFrame(tb_in, fg_color="transparent")
        row1.pack(fill="x", pady=(0, 8))

        self.page_size = 100
        self.current_page = 1
        self._search_job: Optional[str] = None

        self.ent_search = make_entry(
            row1,
            height=36,
            bold=False,
            placeholder_text="🔍 ค้นหาเลขที่ใบเสร็จ / รหัสนักศึกษา / ชื่อ-นามสกุล / แผนกวิชา / วันที่...",
        )
        self.ent_search.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.ent_search.bind("<KeyRelease>", self._schedule_search)

        # Scope Mode Dropdown
        self.period_mode_options = [
            "ทั้งหมด (ทุกวัน)",
            "วันนี้",
            "เมื่อวาน",
            "7 วันล่าสุด",
            "เดือนนี้",
            "เลือกวันที่ระบุ...",
            "กำหนดช่วงวันที่...",
        ]
        self.period_mode_var = ctk.StringVar(value="ทั้งหมด (ทุกวัน)")
        self.opt_period_mode = make_dropdown(
            row1,
            values=self.period_mode_options,
            variable=self.period_mode_var,
            width=150,
            height=36,
            font_size=12,
            command=self._on_period_mode_change,
        )
        self.opt_period_mode.pack(side="left", padx=(0, 6))

        # Dynamic Container for Specific Date or Custom Date Range (Only packed when needed)
        self.date_ctrl_frame = ctk.CTkFrame(row1, fg_color="transparent", width=0, height=36)

        # Cached Formatted Distinct Dates
        self.formatted_dates: List[Dict[str, str]] = []
        self.date_label_to_iso: Dict[str, str] = {}
        self.date_var = ctk.StringVar(value="ทั้งหมด")

        # Specific Date Dropdown (unpacked initially)
        self.opt_date = make_dropdown(
            self.date_ctrl_frame,
            values=["ทั้งหมด"],
            variable=self.date_var,
            width=175,
            height=36,
            font_size=12,
            command=lambda _v: self._reset_and_refresh(),
        )

        # Custom Range Sub-frame (unpacked initially)
        self.range_ctrl_frame = ctk.CTkFrame(self.date_ctrl_frame, fg_color="transparent")
        ctk.CTkLabel(
            self.range_ctrl_frame,
            text="จาก:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(2, 4))
        self.ent_date_from = make_entry(
            self.range_ctrl_frame,
            width=95,
            height=36,
            font_size=12,
            bold=False,
            placeholder_text="วว/ดด/ปปปป",
        )
        self.ent_date_from.pack(side="left", padx=(0, 4))
        self.ent_date_from.bind("<Return>", lambda _e: self._reset_and_refresh())

        ctk.CTkLabel(
            self.range_ctrl_frame,
            text="ถึง:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(2, 4))
        self.ent_date_to = make_entry(
            self.range_ctrl_frame,
            width=95,
            height=36,
            font_size=12,
            bold=False,
            placeholder_text="วว/ดด/ปปปป",
        )
        self.ent_date_to.pack(side="left", padx=(0, 4))
        self.ent_date_to.bind("<Return>", lambda _e: self._reset_and_refresh())

        self.btn_apply_range = ctk.CTkButton(
            self.range_ctrl_frame,
            text="🔍 กรอง",
            width=58,
            height=36,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self._reset_and_refresh,
        )
        self.btn_apply_range.pack(side="left")

        self._refresh_date_options()

        # Term Filter Dropdown
        _reg_terms, _ = _get_term_options_with_active(self.db, self.config)
        self.term_var = ctk.StringVar(value="ทุกภาคเรียน")
        self.opt_term = make_dropdown(
            row1,
            values=["ทุกภาคเรียน"] + _reg_terms,
            variable=self.term_var,
            width=125,
            height=36,
            font_size=12,
            command=lambda _v: self._reset_and_refresh(),
        )
        self.opt_term.pack(side="left", padx=(0, 6))

        # Status Filter Dropdown
        self.status_var = ctk.StringVar(value="สถานะ: ทั้งหมด")
        self.opt_status = make_dropdown(
            row1,
            values=["สถานะ: ทั้งหมด", "ปกติ (ISSUED)", "ยกเลิกแล้ว (VOID)"],
            variable=self.status_var,
            width=140,
            height=36,
            font_size=12,
            command=lambda _v: self._reset_and_refresh(),
        )
        self.opt_status.pack(side="left", padx=(0, 6))

        # Clear All Filters Button
        self.btn_reset_filters = ctk.CTkButton(
            row1,
            text="🔄 ล้างตัวกรอง",
            width=90,
            height=36,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.reset_all_filters,
        )
        self.btn_reset_filters.pack(side="left")

        # Row 2: Quick Preset Chips + Live Multi-Selection Stats + Financial Summary
        row2 = ctk.CTkFrame(tb_in, fg_color="transparent")
        row2.pack(fill="x")

        preset_box = ctk.CTkFrame(row2, fg_color="transparent")
        preset_box.pack(side="left")

        self.PERIOD_PRESETS = [
            ("ALL", "ทั้งหมด"),
            ("TODAY", "วันนี้"),
            ("YESTERDAY", "เมื่อวาน"),
            ("THIS_WEEK", "7 วันล่าสุด"),
            ("THIS_MONTH", "เดือนนี้"),
        ]
        self.active_preset_key = "ALL"
        self.chip_buttons: Dict[str, ctk.CTkButton] = {}
        for key, lbl in self.PERIOD_PRESETS:
            btn = ctk.CTkButton(
                preset_box,
                text=lbl,
                width=64 if len(lbl) <= 4 else 80,
                height=30,
                corner_radius=AppTheme.RADIUS,
                font=(AppTheme.FONT_FAMILY, 12),
                fg_color=AppTheme.COLOR_PRIMARY_BLUE if key == "ALL" else AppTheme.COLOR_SECONDARY_BG,
                hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER if key == "ALL" else AppTheme.COLOR_SECONDARY_HOVER,
                text_color="#FFFFFF" if key == "ALL" else AppTheme.COLOR_SECONDARY_TEXT,
                command=lambda k=key: self._on_preset_click(k),
            )
            btn.pack(side="left", padx=(0, 6))
            self.chip_buttons[key] = btn

        self.lbl_summary = ctk.CTkLabel(
            row2,
            text="ยอดรับสุทธิ: ฿0.00 บาท (0 ฉบับ)",
            font=(AppTheme.FONT_FAMILY, 14, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        )
        self.lbl_summary.pack(side="right")

        self.lbl_selection = ctk.CTkLabel(
            row2,
            text="",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_PRIMARY_BLUE,
        )
        self.lbl_selection.pack(side="right", padx=(0, 16))

        cols = [
            ("receipt_no", "เลขที่ใบเสร็จ", 98, "center"),
            ("receipt_date", "วันที่", 86, "center"),
            ("student_code", "รหัส นศ.", 88, "center"),
            ("snapshot_student_name", "ชื่อ-นามสกุล", 150, "w"),
            ("snapshot_class_group", "ชั้น/ห้อง", 74, "center"),
            ("item_summary", "รายการค่าธรรมเนียม", 165, "w"),
            ("net_total_amount", "ยอดรวม", 90, "e"),
            ("status", "สถานะ", 74, "center"),
            ("gallery_link", "คลังภาพ", 112, "center"),
        ]
        self.table = DataTable(
            self.panel_receipts,
            columns=cols,
            height=12,
            on_select=self.on_select_row,
            show_inspector=False,
            page_size=self.page_size,
            on_page_change=self.on_page_change,
            show_pagination=True,
        )
        self.table.pack(side="top", fill="both", expand=True)
        self.receipts_table = self.table
        self._gallery_col_id = f"#{len(cols)}"
        self.table.tree.bind("<Double-1>", self._on_tree_double_click, add=True)
        self.table.tree.bind("<ButtonRelease-1>", self._on_tree_click_release, add=True)
        self.table.tree.bind("<Motion>", self._on_tree_motion, add=True)
        self.table.tree.bind("<Return>", self._on_tree_return, add=True)
        self.table.tree.bind("<Button-3>", self._on_tree_right_click, add=True)

        self.refresh_receipts()

    def _compute_gallery_sig(self) -> Optional[Any]:
        resolve_fn = getattr(receipt_gallery, "resolve_gallery_folder", None)
        sig_fn = getattr(receipt_gallery, "compute_gallery_folder_signature", None)
        if resolve_fn is None or sig_fn is None:
            return None
        try:
            folder = resolve_fn(self.config)
            return sig_fn(folder, recursive=True)
        except Exception:
            return None

    def on_config_updated(self):
        """Immediately refreshes term filter options and reloads receipts & audit logs."""
        reg_terms, _ = _get_term_options_with_active(self.db, self.config)
        all_opts = ["ทุกภาคเรียน"] + reg_terms
        if hasattr(self, "opt_term"):
            self.opt_term.configure(values=all_opts)
            if self.term_var.get() not in all_opts:
                self.term_var.set("ทุกภาคเรียน")
        self._refresh_date_options()
        self.refresh_receipts()
        if self._audit_panel_built:
            self.refresh_audit_logs()

    def on_show(self):
        """Reloads receipt register (and audit log if built) when DB or gallery folder changes."""
        db_ver = getattr(self.db, "data_version", None)
        db_changed = db_ver != getattr(self, "_last_data_version", -1)
        curr_gal_sig = self._compute_gallery_sig()
        gal_changed = curr_gal_sig is not None and curr_gal_sig != self._last_gallery_sig
        if not db_changed and not gal_changed:
            return
        if db_changed:
            self._refresh_date_options()
        self.refresh_receipts()
        if db_changed and self._audit_panel_built:
            self.refresh_audit_logs()

    def switch_subtab(self, subtab_key: str):
        """Switches between Receipt Register and Audit Log sub-tabs."""
        self.active_subtab = subtab_key

        for btn, key in [
            (self.btn_subtab_receipts, "receipts"),
            (self.btn_subtab_audit, "audit"),
        ]:
            if key == subtab_key:
                btn.configure(
                    fg_color=AppTheme.COLOR_PRIMARY_BLUE,
                    hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
                    text_color="#FFFFFF",
                    border_width=0,
                )
            else:
                btn.configure(
                    fg_color=AppTheme.COLOR_SECONDARY_BG,
                    hover_color=AppTheme.COLOR_SECONDARY_HOVER,
                    border_width=1,
                    border_color=AppTheme.COLOR_SECONDARY_BORDER,
                    text_color=AppTheme.COLOR_SECONDARY_TEXT,
                )

        if subtab_key == "receipts":
            if self.panel_receipts.winfo_manager() != "grid":
                self.panel_receipts.grid(row=0, column=0, sticky="nsew")
            self.panel_receipts.tkraise()
        elif subtab_key == "audit":
            was_built = self._audit_panel_built
            if not was_built:
                self._build_audit_panel()
                self._audit_panel_built = True
            if self.panel_audit.winfo_manager() != "grid":
                self.panel_audit.grid(row=0, column=0, sticky="nsew")
            self.panel_audit.tkraise()
            curr_ver = getattr(self.db, "data_version", None)
            if not was_built or curr_ver is None or curr_ver != self._audit_data_version:
                self.refresh_audit_logs()

    def _build_audit_panel(self):
        """Lazily builds the Audit Log inspection tab inside ReceiptRegisterView."""
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if not SecurityManager.has_permission(role, "audit.view"):
            self._audit_has_perm = False
            card = ctk.CTkFrame(
                self.panel_audit,
                corner_radius=AppTheme.RADIUS,
                fg_color=AppTheme.COLOR_SURFACE,
                border_width=1,
                border_color=AppTheme.COLOR_BORDER,
            )
            card.pack(fill="both", expand=True, pady=12)
            ctk.CTkLabel(
                card,
                text="คุณไม่มีสิทธิ์เข้าถึงประวัติการทำงาน (Audit Log)",
                font=(AppTheme.FONT_FAMILY, 15, "bold"),
                text_color=AppTheme.COLOR_TEXT_SECONDARY,
            ).pack(expand=True, pady=40)
            return

        self._audit_has_perm = True

        top_bar = ctk.CTkFrame(
            self.panel_audit,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        top_bar.pack(side="top", fill="x", pady=(0, 10))

        tb_in = ctk.CTkFrame(top_bar, fg_color="transparent")
        tb_in.pack(fill="x", padx=16, pady=10)

        row1 = ctk.CTkFrame(tb_in, fg_color="transparent")
        row1.pack(fill="x", pady=(0, 6))

        self.ent_audit_search = make_entry(
            row1,
            height=36,
            bold=False,
            placeholder_text="ค้นหาผู้ทำรายการ / กิจกรรม / เป้าหมาย / รายละเอียด...",
        )
        self.ent_audit_search.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.ent_audit_search.bind("<KeyRelease>", self._schedule_audit_search)
        self.ent_audit_search.bind("<Return>", lambda _e: self.refresh_audit_logs())

        action_opts = ["ทั้งหมด"] + self.db.get_audit_action_types()
        self.audit_action_var = ctk.StringVar(value="ทั้งหมด")
        self.opt_audit_action = make_dropdown(
            row1,
            values=action_opts,
            variable=self.audit_action_var,
            width=180,
            height=36,
            font_size=12,
            command=lambda _v: self.refresh_audit_logs(),
        )
        self.opt_audit_action.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(
            row1,
            text="จาก:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 4))
        self.ent_audit_date_from = make_entry(
            row1,
            width=105,
            height=36,
            font_size=12,
            bold=False,
            placeholder_text="YYYY-MM-DD",
        )
        self.ent_audit_date_from.pack(side="left", padx=(0, 6))
        self.ent_audit_date_from.bind("<Return>", lambda _e: self.refresh_audit_logs())

        ctk.CTkLabel(
            row1,
            text="ถึง:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 4))
        self.ent_audit_date_to = make_entry(
            row1,
            width=105,
            height=36,
            font_size=12,
            bold=False,
            placeholder_text="YYYY-MM-DD",
        )
        self.ent_audit_date_to.pack(side="left", padx=(0, 8))
        self.ent_audit_date_to.bind("<Return>", lambda _e: self.refresh_audit_logs())

        ctk.CTkButton(
            row1,
            text="รีเฟรช",
            width=85,
            height=36,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.refresh_audit_logs,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            row1,
            text="ตรวจสอบความถูกต้อง (Hash Chain)",
            width=215,
            height=36,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.verify_audit_chain,
        ).pack(side="left")

        row2 = ctk.CTkFrame(tb_in, fg_color="transparent")
        row2.pack(fill="x")
        self.lbl_audit_count = ctk.CTkLabel(
            row2,
            text="แสดง 0 รายการล่าสุด",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        )
        self.lbl_audit_count.pack(side="left")

        audit_cols = [
            ("id", "ID", 65, "center"),
            ("timestamp", "วัน-เวลา", 165, "center"),
            ("actor", "ผู้ทำรายการ", 120, "center"),
            ("role", "สิทธิ์", 90, "center"),
            ("action", "กิจกรรม", 150, "center"),
            ("target", "เป้าหมาย", 160, "w"),
            ("detail", "รายละเอียด", 320, "w"),
        ]
        self.audit_table = DataTable(
            self.panel_audit,
            columns=audit_cols,
            height=14,
            show_inspector=True,
        )
        self.audit_table.pack(side="top", fill="both", expand=True)

    def _schedule_audit_search(self, _event=None):
        if self._audit_search_job is not None:
            try:
                self.after_cancel(self._audit_search_job)
            except Exception:
                pass
        self._audit_search_job = self.after(250, self.refresh_audit_logs)

    def refresh_audit_logs(self):
        """Loads filtered audit log entries into the Audit Log DataTable."""
        self._audit_search_job = None
        if not self._audit_panel_built or not self._audit_has_perm:
            return
        action_opts = ["ทั้งหมด"] + self.db.get_audit_action_types()
        self.opt_audit_action.configure(values=action_opts)

        search_txt = self.ent_audit_search.get().strip()
        action_flt = self.audit_action_var.get()
        date_from = self.ent_audit_date_from.get().strip()
        date_to = self.ent_audit_date_to.get().strip()

        logs = self.db.get_audit_logs(
            limit=200,
            search=search_txt,
            action_filter=action_flt,
            date_from=date_from,
            date_to=date_to,
        )
        rows = []
        for entry in logs:
            action_str = str(entry.get("action") or "")
            tag = "VOIDED" if "VOID" in action_str or "DELETE" in action_str else "PAID"
            rows.append(
                (
                    [
                        str(entry.get("id", "")),
                        str(entry.get("timestamp", "")),
                        str(entry.get("actor", "")),
                        str(entry.get("role", "")),
                        action_str,
                        str(entry.get("target", "")),
                        str(entry.get("detail", "")),
                    ],
                    tag,
                )
            )
        self.audit_table.set_rows(rows)
        self.lbl_audit_count.configure(text=f"แสดง {len(rows):,} รายการ")
        self._audit_data_version = getattr(self.db, "data_version", -1)

    def verify_audit_chain(self):
        """Verifies the SHA-256 audit log hash chain and displays the result."""
        ok, count, msg = self.db.verify_audit_integrity()
        if ok:
            messagebox.showinfo(
                "การตรวจสอบความสมบูรณ์สำเร็จ",
                f"สถานะ: {msg}\nจำนวนรายการ Audit Logs: {count:,} รายการ\nลูกโซ่ SHA-256 Hash Chain สมบูรณ์ 100%",
                parent=self.winfo_toplevel(),
            )
        else:
            messagebox.showerror("ตรวจพบความผิดปกติ", msg, parent=self.winfo_toplevel())

    def _refresh_date_options(self):
        try:
            self.formatted_dates = self.db.get_distinct_receipt_dates_formatted()
            self.date_label_to_iso = {item["label"]: item["iso"] for item in self.formatted_dates}
            date_options = ["ทั้งหมด"] + [item["label"] for item in self.formatted_dates]
            if hasattr(self, "opt_date"):
                self.opt_date.configure(values=date_options)
        except Exception:
            pass

    def _update_chip_styles(self):
        for k, btn in self.chip_buttons.items():
            if k == self.active_preset_key:
                btn.configure(
                    fg_color=AppTheme.COLOR_PRIMARY_BLUE,
                    text_color="#FFFFFF",
                    hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
                )
            else:
                btn.configure(
                    fg_color=AppTheme.COLOR_SECONDARY_BG,
                    text_color=AppTheme.COLOR_SECONDARY_TEXT,
                    hover_color=AppTheme.COLOR_SECONDARY_HOVER,
                )

    def _on_preset_click(self, key: str):
        self.active_preset_key = key
        label_map = {
            "ALL": "ทั้งหมด (ทุกวัน)",
            "TODAY": "วันนี้",
            "YESTERDAY": "เมื่อวาน",
            "THIS_WEEK": "7 วันล่าสุด",
            "THIS_MONTH": "เดือนนี้",
        }
        mode_label = label_map.get(key, "ทั้งหมด (ทุกวัน)")
        self.period_mode_var.set(mode_label)
        self.opt_date.pack_forget()
        self.range_ctrl_frame.pack_forget()
        self.date_ctrl_frame.pack_forget()
        self._update_chip_styles()
        self._reset_and_refresh()

    def _on_period_mode_change(self, mode: str):
        rev_presets = {
            "ทั้งหมด (ทุกวัน)": "ALL",
            "ทั้งหมด": "ALL",
            "วันนี้": "TODAY",
            "เมื่อวาน": "YESTERDAY",
            "7 วันล่าสุด": "THIS_WEEK",
            "เดือนนี้": "THIS_MONTH",
        }
        if mode in rev_presets:
            self.active_preset_key = rev_presets[mode]
            self.opt_date.pack_forget()
            self.range_ctrl_frame.pack_forget()
            self.date_ctrl_frame.pack_forget()
        elif mode == "เลือกวันที่ระบุ...":
            self.active_preset_key = "CUSTOM_DATE"
            self.range_ctrl_frame.pack_forget()
            self.date_ctrl_frame.pack(side="left", padx=(0, 6), after=self.opt_period_mode)
            self.opt_date.pack(side="left")
        elif mode == "กำหนดช่วงวันที่...":
            self.active_preset_key = "CUSTOM_RANGE"
            self.opt_date.pack_forget()
            self.date_ctrl_frame.pack(side="left", padx=(0, 6), after=self.opt_period_mode)
            self.range_ctrl_frame.pack(side="left")
        else:
            self.active_preset_key = "ALL"
            self.opt_date.pack_forget()
            self.range_ctrl_frame.pack_forget()
            self.date_ctrl_frame.pack_forget()
        self._update_chip_styles()
        self._reset_and_refresh()

    def _clear_filters_state(self):
        """Resets all filter controls to unfiltered defaults without triggering a table refresh."""
        if self._search_job is not None:
            try:
                self.after_cancel(self._search_job)
            except Exception:
                pass
            self._search_job = None
        self.active_preset_key = "ALL"
        self.period_mode_var.set("ทั้งหมด (ทุกวัน)")
        if hasattr(self, "term_var"):
            self.term_var.set("ทุกภาคเรียน")
        self.status_var.set("สถานะ: ทั้งหมด")
        self.date_var.set("ทั้งหมด")
        self.ent_search.delete(0, "end")
        self.ent_date_from.delete(0, "end")
        self.ent_date_to.delete(0, "end")
        self.opt_date.pack_forget()
        self.range_ctrl_frame.pack_forget()
        self.date_ctrl_frame.pack_forget()
        self._update_chip_styles()

    def reset_all_filters(self):
        self._clear_filters_state()
        self._reset_and_refresh()

    def _get_active_date_filter(self) -> Tuple[str, str, str]:
        if self.active_preset_key in ("TODAY", "YESTERDAY", "THIS_WEEK", "THIS_MONTH"):
            return self.active_preset_key, "", ""
        if self.active_preset_key == "CUSTOM_DATE":
            val = self.date_var.get()
            if not val or val == "ทั้งหมด":
                return "", "", ""
            iso_d = self.date_label_to_iso.get(val, val)
            return iso_d, "", ""
        if self.active_preset_key == "CUSTOM_RANGE":
            d_from = self.ent_date_from.get().strip()
            d_to = self.ent_date_to.get().strip()
            return "", d_from, d_to
        val = self.date_var.get()
        if val and val != "ทั้งหมด":
            iso_d = self.date_label_to_iso.get(val, val)
            return iso_d, "", ""
        return "", "", ""

    def _schedule_search(self, _event=None):
        if self._search_job is not None:
            try:
                self.after_cancel(self._search_job)
            except Exception:
                pass
        self._search_job = self.after(250, self._reset_and_refresh)

    def _reset_and_refresh(self):
        self._search_job = None
        self.current_page = 1
        self.refresh_receipts()

    def on_page_change(self, new_page: int):
        self.current_page = max(1, int(new_page))
        self.refresh_receipts()

    def refresh_receipts(self):
        date_pref, d_from, d_to = self._get_active_date_filter()
        search_txt = self.ent_search.get().strip()
        status_txt = self.status_var.get()
        if status_txt.startswith("สถานะ: "):
            status_txt = status_txt[7:].strip()
        if status_txt == "ทั้งหมด":
            status_txt = "ทั้งหมด"
        selected_term = self.term_var.get().strip() if hasattr(self, "term_var") else "ทุกภาคเรียน"
        term_flt = "" if selected_term in ("", "ทุกภาคเรียน", "ทั้งหมด") else selected_term

        try:
            stats = self.db.get_receipts_stats(
                status_filter=status_txt,
                search=search_txt,
                date_prefix=date_pref,
                date_from=d_from,
                date_to=d_to,
                term_code=term_flt,
            )
        except TypeError:
            stats = self.db.get_receipts_stats(
                status_filter=status_txt,
                search=search_txt,
                date_prefix=date_pref,
                date_from=d_from,
                date_to=d_to,
            )
        total_count = stats["total_count"]
        valid_count = stats["valid_count"]
        void_count = stats.get("void_count", 0)
        total_amt = stats["total_amount"]

        max_pages = max(1, (total_count + self.page_size - 1) // self.page_size)
        if self.current_page > max_pages:
            self.current_page = max_pages

        offset = (self.current_page - 1) * self.page_size
        try:
            receipts = self.db.get_receipts(
                status_filter=status_txt,
                search=search_txt,
                date_prefix=date_pref,
                date_from=d_from,
                date_to=d_to,
                term_code=term_flt,
                limit=self.page_size,
                offset=offset,
            )
        except TypeError:
            receipts = self.db.get_receipts(
                status_filter=status_txt,
                search=search_txt,
                date_prefix=date_pref,
                date_from=d_from,
                date_to=d_to,
                limit=self.page_size,
                offset=offset,
            )

        # Single fast folder pass to resolve linked gallery images for rows on this page
        page_rcp_nos = [str(r.get("receipt_no") or "") for r in receipts if r.get("receipt_no")]
        linked_map: Dict[str, str] = {}
        lookup_fn = getattr(receipt_gallery, "get_linked_receipt_image_map", None)
        if lookup_fn is not None and page_rcp_nos:
            try:
                linked_map = lookup_fn(
                    receipt_nos=page_rcp_nos,
                    config=self.config,
                    recursive=True,
                ) or {}
            except Exception:
                linked_map = {}
        self._linked_image_map = linked_map
        self._last_gallery_sig = self._compute_gallery_sig()
        self._current_page_receipts = {
            str(r["receipt_no"]): r for r in receipts if r.get("receipt_no")
        }

        rows = []
        for r in receipts:
            st = r.get("status", "ISSUED")
            amt = float(r.get("net_total_amount", 0))
            tag = "PAID" if st == "ISSUED" else "VOIDED"
            rcp_no = str(r["receipt_no"])
            has_img = rcp_no in linked_map
            gallery_cell = "🖼️ มีภาพ" if has_img else "📄 เปิดดูภาพ"
            rows.append(
                (
                    [
                        rcp_no,
                        format_receipt_date_thai(r["receipt_date"]),
                        r["student_code"],
                        r["snapshot_student_name"],
                        r["snapshot_class_group"],
                        r.get("item_summary", "-"),
                        f"฿{amt:,.2f}",
                        "ปกติ" if st == "ISSUED" else "ยกเลิกแล้ว",
                        gallery_cell,
                    ],
                    tag,
                )
            )
        self.table.set_rows(rows, total_count=total_count, page=self.current_page)
        self._last_data_version = getattr(self.db, "data_version", -1)
        summary_str = f"ยอดรับสุทธิ: ฿{total_amt:,.2f} บาท ({valid_count:,} ฉบับ)"
        if void_count > 0:
            summary_str += f" • ยกเลิก {void_count:,} ฉบับ"
        self.lbl_summary.configure(text=summary_str)
        self.on_select_row([])
        self._last_data_version = getattr(self.db, "data_version", -1)

    def on_select_row(self, vals: Optional[List[str]] = None):
        selected_rows = self.table.get_all_selected_values()
        count = len(selected_rows)
        if count == 0:
            self.ent_void_no.delete(0, "end")
            self.lbl_selection.configure(text="")
            if hasattr(self, "btn_open_gallery"):
                self.btn_open_gallery.configure(text="🖼️ ดูในคลังภาพ")
            self.btn_reprint.configure(text="🖨️ พิมพ์ซ้ำ (.pdf)")
            if self._can_void:
                self.btn_void.configure(text="🚫 ยกเลิก (Void)")
            return
        if count == 1:
            rcp_no = selected_rows[0][0]
            amt_str = selected_rows[0][6]
            self.ent_void_no.delete(0, "end")
            self.ent_void_no.insert(0, rcp_no)
            self.lbl_selection.configure(text=f"📌 เลือก 1 ฉบับ: {rcp_no} ({amt_str})")
            if hasattr(self, "btn_open_gallery"):
                self.btn_open_gallery.configure(text="🖼️ ดูภาพใบนี้")
            self.btn_reprint.configure(text="🖨️ พิมพ์ใบนี้ซ้ำ")
            if self._can_void:
                self.btn_void.configure(text="🚫 ยกเลิกใบนี้")
        else:
            rcp_nos = [r[0] for r in selected_rows]
            total_sel = 0.0
            for r in selected_rows:
                try:
                    amt_cleaned = r[6].replace("฿", "").replace(",", "").strip()
                    total_sel += float(amt_cleaned)
                except Exception:
                    pass
            self.ent_void_no.delete(0, "end")
            self.ent_void_no.insert(0, ", ".join(rcp_nos))
            self.lbl_selection.configure(
                text=f"📌 เลือกอยู่ {count:,} ฉบับ (รวม ฿{total_sel:,.2f})"
            )
            if hasattr(self, "btn_open_gallery"):
                self.btn_open_gallery.configure(text="🖼️ ดูในคลังภาพ")
            self.btn_reprint.configure(text=f"🖨️ พิมพ์ซ้ำ ({count:,})")
            if self._can_void:
                self.btn_void.configure(text=f"🚫 ยกเลิก ({count:,})")

    # ------------------------------------------------------------------
    # GALLERY LINKAGE & BIDIRECTIONAL DEEP-LINKING
    # ------------------------------------------------------------------
    def _receipt_no_from_tree_item(self, iid: str) -> str:
        if not iid:
            return ""
        try:
            vals = self.table.tree.item(iid).get("values") or []
            return str(vals[0]).strip() if vals else ""
        except Exception:
            return ""

    def _on_tree_motion(self, event):
        try:
            region = self.table.tree.identify_region(event.x, event.y)
            col = self.table.tree.identify_column(event.x)
            row = self.table.tree.identify_row(event.y)
            if region == "cell" and row and col == self._gallery_col_id:
                self.table.tree.configure(cursor="hand2")
            else:
                self.table.tree.configure(cursor="")
        except Exception:
            pass

    def _on_tree_double_click(self, event):
        region = self.table.tree.identify_region(event.x, event.y)
        if region in ("heading", "separator"):
            return
        iid = self.table.tree.identify_row(event.y)
        rcp_no = self._receipt_no_from_tree_item(iid)
        if not rcp_no:
            return
        self.table.tree.selection_set(iid)
        self.table.tree.focus(iid)
        self.on_select_row()
        self.open_receipt_in_gallery(rcp_no)

    def _on_tree_click_release(self, event):
        if getattr(self.table, "_is_dragging", False):
            return
        ctrl_held = bool(event.state & 0x0004)
        shift_held = bool(event.state & 0x0001)
        if ctrl_held or shift_held:
            return
        region = self.table.tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        col = self.table.tree.identify_column(event.x)
        if col != self._gallery_col_id:
            return
        iid = self.table.tree.identify_row(event.y)
        rcp_no = self._receipt_no_from_tree_item(iid)
        if not rcp_no:
            return
        self.table.tree.selection_set(iid)
        self.table.tree.focus(iid)
        self.on_select_row()
        self.open_receipt_in_gallery(rcp_no)

    def _on_tree_return(self, _event=None):
        self.open_selected_in_gallery()
        return "break"

    def _on_tree_right_click(self, event):
        iid = self.table.tree.identify_row(event.y)
        if not iid:
            return
        rcp_no = self._receipt_no_from_tree_item(iid)
        if not rcp_no:
            return
        if iid not in self.table.tree.selection():
            self.table.tree.selection_set(iid)
            self.table.tree.focus(iid)
            self.on_select_row()

        menu = tk.Menu(self, tearoff=0)
        menu.add_command(
            label=f"🖼️ เปิดดูในคลังภาพใบเสร็จ ({rcp_no})",
            command=lambda no=rcp_no: self.open_receipt_in_gallery(no),
        )
        menu.add_command(
            label="📄 ดูรายละเอียดใบเสร็จ",
            command=lambda no=rcp_no: self.open_receipt_detail_modal(no),
        )
        menu.add_command(
            label="🖨️ พิมพ์ใบเสร็จซ้ำ (.pdf)",
            command=self.reprint_selected_receipt,
        )
        menu.add_separator()
        menu.add_command(
            label="🚫 ยกเลิกใบเสร็จ (Void)" if self._can_void else "🔒 ยกเลิกใบเสร็จ (เฉพาะ Admin)",
            command=self.void_by_number,
            state="normal" if self._can_void else "disabled",
        )
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except Exception:
                pass

    def open_receipt_in_gallery(
        self,
        receipt_no: str,
        file_path: Optional[str] = None,
        auto_generate: bool = True,
    ) -> bool:
        """Opens the specified receipt in Receipt Gallery (auto-generating its PNG if needed)."""
        rcp_no = (receipt_no or "").strip()
        if not rcp_no:
            messagebox.showwarning(
                "เลือกใบเสร็จ",
                "กรุณาคลิกเลือกใบเสร็จในตารางก่อนเปิดดูในคลังภาพใบเสร็จ",
                parent=self.winfo_toplevel(),
            )
            return False

        linked_path = file_path or self._linked_image_map.get(rcp_no)
        if self.on_open_in_gallery is not None:
            return _invoke_open_in_gallery(
                self.on_open_in_gallery,
                rcp_no,
                file_path=linked_path,
                auto_generate=auto_generate,
            )

        # Standalone fallback when MainWindow callback is not wired
        resolved_path = linked_path
        if not resolved_path or not os.path.isfile(resolved_path):
            ensure_fn = getattr(receipt_gallery, "ensure_receipt_image", None)
            find_fn = getattr(receipt_gallery, "find_best_receipt_image", None)
            try:
                if auto_generate and ensure_fn is not None:
                    resolved_path, _created = ensure_fn(self.db, self.config, rcp_no)
                elif find_fn is not None:
                    resolved_path = find_fn(rcp_no, config=self.config)
            except Exception:
                resolved_path = None

        if resolved_path:
            self._linked_image_map[rcp_no] = resolved_path
            if self.on_navigate is not None:
                self.on_navigate("gallery")
                return True
            try:
                show_toast(
                    self.winfo_toplevel(),
                    "สร้างภาพใบเสร็จพร้อมแล้ว",
                    f"ใบเสร็จ {rcp_no} พร้อมดูในคลังภาพใบเสร็จแล้ว",
                    kind="success",
                )
            except Exception:
                pass
            return True

        try:
            show_toast(
                self.winfo_toplevel(),
                "ไม่พบภาพใบเสร็จ",
                f"ไม่พบข้อมูลหรือภาพสำหรับใบเสร็จเลขที่ {rcp_no}",
                kind="warning",
            )
        except Exception:
            pass
        return False

    def open_selected_in_gallery(self) -> bool:
        """Opens the currently selected receipt row (or typed receipt_no) in Receipt Gallery."""
        selected_rows = self.table.get_all_selected_values()
        rcp_no = ""
        if selected_rows and selected_rows[0]:
            rcp_no = str(selected_rows[0][0]).strip()
        else:
            raw = self.ent_void_no.get().strip()
            if raw:
                rcp_no = raw.split(",")[0].strip()
        if not rcp_no:
            messagebox.showwarning(
                "เลือกใบเสร็จ",
                "กรุณาคลิกเลือกใบเสร็จในตารางก่อนเปิดดูในคลังภาพใบเสร็จ",
                parent=self.winfo_toplevel(),
            )
            return False
        return self.open_receipt_in_gallery(rcp_no)

    def open_receipt_detail_modal(self, receipt_no: str):
        """Shows receipt metadata and line items with a direct button to open in Receipt Gallery."""
        rcp_no = (receipt_no or "").strip()
        if not rcp_no:
            return
        data = self.db.get_receipt_by_no(rcp_no)
        if not data:
            messagebox.showerror("ไม่พบข้อมูล", f"ไม่พบใบเสร็จเลขที่ {rcp_no}", parent=self.winfo_toplevel())
            return

        modal = ctk.CTkToplevel(self)
        modal.title(f"รายละเอียดใบเสร็จรับเงิน • {rcp_no}")
        modal.geometry("620x480")
        modal.resizable(True, True)
        modal.configure(fg_color=AppTheme.COLOR_SURFACE)
        try:
            modal.transient(self.winfo_toplevel())
            modal.grab_set()
        except Exception:
            pass

        body = ctk.CTkFrame(modal, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=16)

        st = str(data.get("status", "ISSUED"))
        is_void = st != "ISSUED"
        st_label = "ยกเลิกแล้ว (VOID)" if is_void else "ปกติ (ISSUED)"
        st_color = AppTheme.COLOR_DANGER if is_void else AppTheme.COLOR_SUCCESS

        top_row = ctk.CTkFrame(body, fg_color="transparent")
        top_row.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(
            top_row,
            text=f"ใบเสร็จเลขที่ {rcp_no}",
            font=(AppTheme.FONT_FAMILY, 17, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        ).pack(side="left")
        ctk.CTkLabel(
            top_row,
            text=st_label,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=st_color,
        ).pack(side="right")

        role = getattr(self.session, "role", "") if self.session is not None else ""
        can_reveal_pdpa = SecurityManager.has_permission(role, "pdpa.reveal")
        raw_cid = ""
        try:
            stu_code = str(data.get("student_code") or "").strip()
            if stu_code and hasattr(self.db, "get_student_by_code"):
                stu_info = self.db.get_student_by_code(stu_code)
                if stu_info and stu_info.get("citizen_id"):
                    raw_cid = str(stu_info["citizen_id"]).strip()
        except Exception:
            pass

        pay_method_str = str(data.get("payment_method") or "-")
        raw_pay_ref = str(data.get("payment_ref") or "").strip()
        raw_bank_ref = raw_pay_ref or (
            str(self.config.get("bank_account") or "").strip()
            if ("โอน" in pay_method_str or "ธนาคาร" in pay_method_str or "QR" in pay_method_str.upper())
            else ""
        )

        def _build_meta_text(reveal: bool = False) -> str:
            lines = [
                f"วันที่ออกใบเสร็จ: {format_receipt_date_thai(data.get('receipt_date', ''))}",
                f"ผู้ชำระเงิน: {data.get('snapshot_student_name', '-')} (รหัส {data.get('student_code', '-')})",
            ]
            if raw_cid:
                disp_cid = SecurityManager.format_citizen_id_pdpa(raw_cid, role=role, reveal=reveal)
                if disp_cid:
                    lines.append(f"เลขบัตรประชาชน (PDPA): {disp_cid}")
            lines.append(
                f"ชั้น/ห้อง: {data.get('snapshot_class_group', '-')}  •  แผนกวิชา: {data.get('snapshot_major', '') or data.get('snapshot_department', '-')}"
            )
            lines.append(
                f"ช่องทางชำระ: {pay_method_str}  •  ผู้รับเงิน: {data.get('cashier_name', '-')}"
            )
            if raw_bank_ref:
                disp_bank = SecurityManager.format_bank_account_pdpa(raw_bank_ref, role=role, reveal=reveal)
                if disp_bank:
                    lines.append(f"เลขที่บัญชี/อ้างอิง (PDPA): {disp_bank}")
            lines.append(f"ยอดสุทธิ: ฿{float(data.get('net_total_amount', 0.0)):,.2f} บาท")
            if is_void and data.get("void_reason"):
                lines.append(f"สาเหตุการยกเลิก: {data.get('void_reason')}")
            return "\n".join(lines)

        lbl_meta = ctk.CTkLabel(
            body,
            text=_build_meta_text(reveal=False),
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            justify="left",
            anchor="w",
        )
        lbl_meta.pack(fill="x", pady=(0, 8))

        if (raw_cid or raw_bank_ref) and can_reveal_pdpa:
            reveal_var = ctk.BooleanVar(value=False)

            def _toggle_modal_pdpa():
                lbl_meta.configure(text=_build_meta_text(reveal=bool(reveal_var.get())))

            ctk.CTkCheckBox(
                body,
                text="แสดงข้อมูลส่วนบุคคลเต็ม (PDPA Admin)",
                variable=reveal_var,
                font=(AppTheme.FONT_FAMILY, 12),
                text_color=AppTheme.COLOR_TEXT_SECONDARY,
                fg_color=AppTheme.COLOR_PRIMARY_BLUE,
                hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
                command=_toggle_modal_pdpa,
            ).pack(anchor="w", pady=(0, 8))

        items_box = ctk.CTkScrollableFrame(
            body,
            fg_color=AppTheme.COLOR_SURFACE_ALT,
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        items_box.pack(fill="both", expand=True, pady=(0, 12))

        for idx, it in enumerate(data.get("items") or [], 1):
            row_f = ctk.CTkFrame(items_box, fg_color="transparent")
            row_f.pack(fill="x", padx=10, pady=3)
            ctk.CTkLabel(
                row_f,
                text=f"{idx}. {it.get('item_name', '-')}",
                font=(AppTheme.FONT_FAMILY, 12),
                text_color=AppTheme.COLOR_TEXT,
                anchor="w",
            ).pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(
                row_f,
                text=f"฿{float(it.get('line_total', 0.0)):,.2f}",
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                text_color=AppTheme.COLOR_ACCENT,
            ).pack(side="right")

        btn_row = ctk.CTkFrame(body, fg_color="transparent")
        btn_row.pack(fill="x")

        def _jump_gallery():
            try:
                modal.destroy()
            except Exception:
                pass
            self.open_receipt_in_gallery(rcp_no)

        ctk.CTkButton(
            btn_row,
            text="🖼️ เปิดดูในคลังภาพใบเสร็จ",
            height=36,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SUCCESS,
            hover_color=AppTheme.COLOR_SUCCESS_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=_jump_gallery,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row,
            text="ปิด",
            width=88,
            height=36,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=modal.destroy,
        ).pack(side="right")

    def _select_receipt_in_table(self, target_no: str) -> bool:
        """Selects and scrolls to target_no in the currently rendered DataTable page."""
        clean = (target_no or "").strip()
        if not clean:
            return False
        match_fn = getattr(receipt_gallery, "receipt_nos_match", None)
        exact_iid = None
        norm_iid = None
        for iid in self.table.tree.get_children(""):
            row_no = self._receipt_no_from_tree_item(iid)
            if not row_no:
                continue
            if row_no == clean:
                exact_iid = iid
                break
            if norm_iid is None and match_fn is not None:
                try:
                    if match_fn(row_no, clean):
                        norm_iid = iid
                except Exception:
                    pass
        chosen = exact_iid or norm_iid
        if not chosen:
            return False
        self.table.tree.selection_set(chosen)
        self.table.tree.focus(chosen)
        self.table.tree.see(chosen)
        vals = [str(v) for v in (self.table.tree.item(chosen).get("values") or [])]
        self.on_select_row(vals)
        return True

    def _resolve_db_receipt_for_focus(self, receipt_no: str) -> Optional[Dict[str, Any]]:
        """Resolves a DB receipt by exact receipt_no or normalized fallback."""
        clean = (receipt_no or "").strip()
        if not clean:
            return None
        rec = self.db.get_receipt_by_no(clean)
        if rec is not None:
            return rec

        match_fn = getattr(receipt_gallery, "receipt_nos_match", None)
        if match_fn is None:
            return None

        # Fast lightweight lookup of (id, receipt_no) to find normalized match
        try:
            with self.db._connect() as conn:
                rows = conn.execute("SELECT id, receipt_no FROM receipts ORDER BY id DESC").fetchall()
            for row in rows:
                rno = str(row["receipt_no"] or "")
                if rno and match_fn(rno, clean):
                    return self.db.get_receipt_by_no(rno)
        except Exception:
            try:
                for cand in self.db.get_receipts(include_items=False):
                    rno = str(cand.get("receipt_no") or "")
                    if rno and match_fn(rno, clean):
                        return cand
            except Exception:
                pass
        return None

    def _find_receipt_page(self, receipt_id: int, use_active_filters: bool) -> Optional[int]:
        """Computes the 1-based page number of receipt_id under ORDER BY id DESC."""
        if use_active_filters:
            date_pref, d_from, d_to = self._get_active_date_filter()
            search_txt = self.ent_search.get().strip()
            status_txt = self.status_var.get()
            if status_txt.startswith("สถานะ: "):
                status_txt = status_txt[7:].strip()
        else:
            date_pref, d_from, d_to, search_txt, status_txt = "", "", "", "", "ทั้งหมด"

        try:
            where_sql, params = self.db._build_receipts_where(
                status_filter=status_txt,
                search=search_txt,
                date_prefix=date_pref,
                date_from=d_from,
                date_to=d_to,
            )
            join_kw = " AND " if where_sql.strip() else " WHERE "
            with self.db._connect() as conn:
                exists_row = conn.execute(
                    f"SELECT 1 FROM receipts{where_sql}{join_kw}id = ? LIMIT 1",
                    list(params) + [int(receipt_id)],
                ).fetchone()
                if not exists_row:
                    return None
                rank_row = conn.execute(
                    f"SELECT COUNT(*) AS cnt FROM receipts{where_sql}{join_kw}id > ?",
                    list(params) + [int(receipt_id)],
                ).fetchone()
                rank = int(rank_row["cnt"] or 0) if rank_row else 0
                return (rank // max(1, int(self.page_size))) + 1
        except Exception:
            try:
                all_rows = self.db.get_receipts(
                    status_filter=status_txt,
                    search=search_txt,
                    date_prefix=date_pref,
                    date_from=d_from,
                    date_to=d_to,
                    include_items=False,
                )
                for idx, row in enumerate(all_rows):
                    if int(row.get("id", -1)) == int(receipt_id):
                        return (idx // max(1, int(self.page_size))) + 1
            except Exception:
                pass
            return None

    def focus_receipt(self, receipt_no: str) -> bool:
        """
        Switches to the receipts subtab, clears blocking filters if needed, jumps to the
        exact page containing receipt_no, and selects & scrolls to that row.
        """
        target = (receipt_no or "").strip()
        if not target:
            return False

        if self._search_job is not None:
            try:
                self.after_cancel(self._search_job)
            except Exception:
                pass
            self._search_job = None

        if self.active_subtab != "receipts":
            self.switch_subtab("receipts")

        rec = self._resolve_db_receipt_for_focus(target)
        if rec is None:
            if self._select_receipt_in_table(target):
                return True
            try:
                show_toast(
                    self.winfo_toplevel(),
                    "ไม่พบใบเสร็จในประวัติ",
                    f"ไม่พบข้อมูลใบเสร็จเลขที่ {target} ในฐานข้อมูลประวัติใบเสร็จ",
                    kind="warning",
                )
            except Exception:
                pass
            return False

        canonical_no = str(rec["receipt_no"])
        target_id = int(rec["id"])

        # Fast path: already present on current rendered page and DB unchanged
        db_ver = getattr(self.db, "data_version", None)
        if db_ver == getattr(self, "_last_data_version", -1):
            if self._select_receipt_in_table(canonical_no):
                return True

        # Check if visible under current filters; if blocked, clear all filters
        target_page = self._find_receipt_page(target_id, use_active_filters=True)
        if target_page is None:
            self._clear_filters_state()
            target_page = self._find_receipt_page(target_id, use_active_filters=False)
            if target_page is None:
                target_page = 1

        self.current_page = target_page
        self.refresh_receipts()
        found = self._select_receipt_in_table(canonical_no)
        if not found:
            # Safety retry with all filters cleared if data shifted concurrently
            self._clear_filters_state()
            self.current_page = self._find_receipt_page(target_id, use_active_filters=False) or 1
            self.refresh_receipts()
            found = self._select_receipt_in_table(canonical_no)
        return found

    def void_by_number(self):
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if not SecurityManager.has_permission(role, "ledger.void"):
            messagebox.showwarning(
                "ไม่มีสิทธิ์ยกเลิกใบเสร็จ",
                "สิทธิ์ผู้ใช้งานปัจจุบันของคุณไม่สามารถยกเลิกใบเสร็จ (Void) ได้\n"
                "เฉพาะผู้ดูแลระบบ / หัวหน้างานการเงิน (ADMIN) เท่านั้นที่มีสิทธิ์ยกเลิกใบเสร็จ",
                parent=self.winfo_toplevel(),
            )
            return

        selected_rows = self.table.get_all_selected_values()
        if selected_rows:
            rcp_nos = [r[0] for r in selected_rows if r and r[0]]
        else:
            raw = self.ent_void_no.get().strip()
            rcp_nos = [x.strip() for x in raw.split(",") if x.strip()] if raw else []

        reason = self.ent_void_reason.get().strip() or "ยกเลิกใบเสร็จ"
        if not rcp_nos:
            messagebox.showwarning("ระบุเลขที่ใบเสร็จ", "กรุณาคลิกเลือกใบเสร็จในตาราง หรือพิมพ์เลขใบเสร็จก่อนยกเลิก")
            return

        if len(rcp_nos) == 1:
            rcp_no = rcp_nos[0]
            if not messagebox.askyesno(
                "ยืนยันยกเลิกใบเสร็จ",
                f"ต้องการยกเลิกใบเสร็จเลขที่ '{rcp_no}' ใช่หรือไม่?\nสาเหตุ: {reason}",
            ):
                return
            try:
                self.db.void_receipt(rcp_no, reason, self.session.username, self.session.role)
                _safe_sync_single_receipt_image(self.db, self.config, rcp_no, overwrite=True)
                self._refresh_date_options()
                self.refresh_receipts()
                messagebox.showinfo("ยกเลิกสำเร็จ", f"ยกเลิกใบเสร็จเลขที่ {rcp_no} เรียบร้อยแล้ว")
            except Exception as e:
                messagebox.showerror("ไม่สามารถยกเลิกได้", str(e))
        else:
            sample_str = ", ".join(rcp_nos[:4]) + ("..." if len(rcp_nos) > 4 else "")
            if not messagebox.askyesno(
                "ยืนยันยกเลิกหลายใบเสร็จ",
                f"คุณกำลังจะยกเลิกใบเสร็จทั้งหมด {len(rcp_nos)} ฉบับ:\n({sample_str})\n\nสาเหตุ: {reason}\n\nต้องการดำเนินการต่อหรือไม่?",
            ):
                return
            success_count = 0
            fail_count = 0
            for no in rcp_nos:
                try:
                    self.db.void_receipt(no, reason, self.session.username, self.session.role)
                    _safe_sync_single_receipt_image(self.db, self.config, no, overwrite=True)
                    success_count += 1
                except Exception:
                    fail_count += 1
            self._refresh_date_options()
            self.refresh_receipts()
            msg = f"ยกเลิกใบเสร็จเรียบร้อยแล้ว {success_count} ฉบับ"
            if fail_count > 0:
                msg += f" (ไม่สำเร็จ {fail_count} ฉบับ)"
            messagebox.showinfo("ผลการยกเลิกใบเสร็จ", msg)

    def reprint_selected_receipt(self):
        selected_rows = self.table.get_all_selected_values()
        if selected_rows:
            rcp_nos = [r[0] for r in selected_rows if r and r[0]]
        else:
            raw = self.ent_void_no.get().strip()
            rcp_nos = [x.strip() for x in raw.split(",") if x.strip()] if raw else []

        if not rcp_nos:
            messagebox.showwarning("เลือกใบเสร็จ", "กรุณาคลิกเลือกใบเสร็จในตารางก่อนสั่งพิมพ์ซ้ำ")
            return

        out_dir = self.config.get("default_export_folder", os.getcwd())
        os.makedirs(out_dir, exist_ok=True)

        if len(rcp_nos) == 1:
            rcp_no = rcp_nos[0]
            data = self.db.get_receipt_by_no(rcp_no)
            if not data:
                messagebox.showerror("ไม่พบข้อมูล", f"ไม่พบใบเสร็จเลขที่ {rcp_no}", parent=self.winfo_toplevel())
                return
            path = filedialog.asksaveasfilename(
                parent=self.winfo_toplevel(),
                title="เลือกตำแหน่งบันทึกไฟล์ใบเสร็จซ้ำ (.pdf)",
                initialdir=out_dir,
                initialfile=f"Reprint_Receipt_{rcp_no}.pdf",
                defaultextension=".pdf",
                filetypes=[
                    ("PDF Document (*.pdf)", "*.pdf"),
                    ("Word Document (*.docx)", "*.docx"),
                ],
            )
            if not path:
                messagebox.showinfo("ยกเลิกการพิมพ์ซ้ำ", "คุณได้ยกเลิกการเลือกตำแหน่งบันทึกไฟล์ เอกสารจึงยังไม่ถูกส่งออก", parent=self.winfo_toplevel())
                return
            self.config["default_export_folder"] = os.path.dirname(path)
            save_config(self.config)
            try:
                export_document_auto(
                    path,
                    data,
                    college_name=self.config.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
                    metadata=self.config,
                    is_batch=False,
                )
                _safe_sync_single_receipt_image(
                    self.db, self.config, rcp_no, receipt_data=data, overwrite=True
                )
                self.refresh_receipts()
                open_ok = open_document_file(path, parent=self.winfo_toplevel())
                messagebox.showinfo(
                    "พิมพ์ใบเสร็จซ้ำสำเร็จ",
                    f"บันทึกไฟล์ใบเสร็จเลขที่ {rcp_no} เรียบร้อยแล้วที่:\n{path}\n\n"
                    + ("(ระบบได้เปิดไฟล์เอกสารขึ้นมาให้พร้อมพิมพ์เรียบร้อยแล้ว)" if open_ok else ""),
                    parent=self.winfo_toplevel(),
                )
            except Exception as e:
                messagebox.showerror("เกิดข้อผิดพลาดในการพิมพ์ซ้ำ", f"ไม่สามารถสร้างหรือเปิดไฟล์เอกสารได้:\n{e}", parent=self.winfo_toplevel())
        else:
            receipts_data = []
            for no in rcp_nos:
                d = self.db.get_receipt_by_no(no)
                if d:
                    receipts_data.append(d)
            if not receipts_data:
                messagebox.showerror("ไม่พบข้อมูล", "ไม่พบข้อมูลใบเสร็จที่เลือก", parent=self.winfo_toplevel())
                return
            path = filedialog.asksaveasfilename(
                parent=self.winfo_toplevel(),
                title=f"เลือกตำแหน่งบันทึกไฟล์ใบเสร็จรวม {len(receipts_data)} ฉบับ (.pdf)",
                initialdir=out_dir,
                initialfile=f"Batch_Receipts_{len(receipts_data)}_items.pdf",
                defaultextension=".pdf",
                filetypes=[
                    ("PDF Document (*.pdf)", "*.pdf"),
                    ("Word Document (*.docx)", "*.docx"),
                ],
            )
            if not path:
                messagebox.showinfo("ยกเลิกการพิมพ์ซ้ำ", "คุณได้ยกเลิกการเลือกตำแหน่งบันทึกไฟล์ เอกสารจึงยังไม่ถูกส่งออก", parent=self.winfo_toplevel())
                return
            self.config["default_export_folder"] = os.path.dirname(path)
            save_config(self.config)
            try:
                export_document_auto(
                    path,
                    receipts_data,
                    college_name=self.config.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
                    metadata=self.config,
                    is_batch=True,
                )
                _safe_sync_batch_receipt_images(self.db, self.config, receipts_data, overwrite=True)
                self.refresh_receipts()
                open_ok = open_document_file(path, parent=self.winfo_toplevel())
                messagebox.showinfo(
                    "พิมพ์ใบเสร็จซ้ำสำเร็จ",
                    f"รวมไฟล์ใบเสร็จจำนวน {len(receipts_data)} ฉบับ บันทึกอยู่ที่:\n{path}\n\n"
                    + ("(ระบบได้เปิดไฟล์เอกสารขึ้นมาให้พร้อมพิมพ์เรียบร้อยแล้ว)" if open_ok else ""),
                    parent=self.winfo_toplevel(),
                )
            except Exception as e:
                messagebox.showerror("เกิดข้อผิดพลาดในการพิมพ์ซ้ำ", f"ไม่สามารถสร้างหรือเปิดไฟล์เอกสารได้:\n{e}", parent=self.winfo_toplevel())

    def export_daily_closing_docx(self):
        date_pref, d_from, d_to = self._get_active_date_filter()
        target_date = date_pref if date_pref else datetime.date.today().isoformat()
        closing = self.db.get_daily_closing_summary(
            date_prefix=date_pref if not (d_from or d_to) else None,
            date_from=d_from,
            date_to=d_to,
        )
        closing["report_type"] = "DAILY_CLOSING"
        disp_date = closing.get("date", target_date)
        closing["doc_title"] = f"รายงานสรุปการรับเงินค่าเทอมประจำวัน ({disp_date})"
        closing["recorded_by"] = self.session.full_name

        out_dir = self.config.get("default_export_folder", os.getcwd())
        os.makedirs(out_dir, exist_ok=True)
        safe_tag = str(disp_date).replace("/", "-").replace(" ", "_")
        path = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            title="เลือกตำแหน่งบันทึกรายงานประจำวัน (.pdf)",
            initialdir=out_dir,
            initialfile=f"SPVC_DailyReport_{safe_tag}.pdf",
            defaultextension=".pdf",
            filetypes=[
                ("PDF Document (*.pdf)", "*.pdf"),
                ("Word Document (*.docx)", "*.docx"),
            ],
        )
        if not path:
            messagebox.showinfo("ยกเลิกการพิมพ์รายงาน", "คุณได้ยกเลิกการเลือกตำแหน่งบันทึกไฟล์", parent=self.winfo_toplevel())
            return
        self.config["default_export_folder"] = os.path.dirname(path)
        save_config(self.config)
        try:
            export_document_auto(
                path,
                closing,
                college_name=self.config.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
                metadata=self.config,
                is_batch=False,
            )
            open_ok = open_document_file(path, parent=self.winfo_toplevel())
            messagebox.showinfo(
                "พิมพ์รายงานประจำวันสำเร็จ",
                f"สร้างไฟล์รายงานสรุปยอดประจำวัน ({disp_date}) เรียบร้อยที่:\n{path}\n\n"
                + ("(ระบบได้เปิดไฟล์เอกสารขึ้นมาให้พร้อมพิมพ์เรียบร้อยแล้ว)" if open_ok else ""),
                parent=self.winfo_toplevel(),
            )
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการพิมพ์รายงาน", f"ไม่สามารถสร้างหรือพิมพ์รายงานได้:\n{e}", parent=self.winfo_toplevel())

    def export_excel_report(self):
        out_dir = self.config.get("default_export_folder", os.getcwd())
        os.makedirs(out_dir, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            title="เลือกตำแหน่งบันทึกรายงาน Excel (.xlsx)",
            initialdir=out_dir,
            initialfile=f"SPVC_Receipt_Report_{stamp}.xlsx",
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook (*.xlsx)", "*.xlsx")],
        )
        if not path:
            messagebox.showinfo("ยกเลิกการส่งออก Excel", "คุณได้ยกเลิกการเลือกตำแหน่งบันทึกไฟล์", parent=self.winfo_toplevel())
            return
        self.config["default_export_folder"] = os.path.dirname(path)
        save_config(self.config)
        date_pref, d_from, d_to = self._get_active_date_filter()
        search_txt = self.ent_search.get().strip()
        st_val = self.status_var.get()
        if st_val.startswith("สถานะ: "):
            st_val = st_val[7:].strip()
        payload = {
            "summary": self.db.get_dashboard_summary(),
            "transactions": self.db.get_receipts(
                status_filter=st_val,
                search=search_txt,
                date_prefix=date_pref,
                date_from=d_from,
                date_to=d_to,
            ),
            "students": self.db.get_students(search=search_txt),
            "budgets": [],
        }
        try:
            ExcelFinanceExporter(path, college_name=self.config.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี")).export(
                payload, metadata=self.config
            )
            open_ok = open_document_file(path, parent=self.winfo_toplevel())
            messagebox.showinfo(
                "ส่งออก Excel สำเร็จ",
                f"บันทึกไฟล์รายงาน Excel เรียบร้อยที่:\n{path}\n\n"
                + ("(ระบบได้เปิดไฟล์เอกสารขึ้นมาเรียบร้อยแล้ว)" if open_ok else ""),
                parent=self.winfo_toplevel(),
            )
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการส่งออก Excel", f"ไม่สามารถสร้างไฟล์ Excel ได้:\n{e}", parent=self.winfo_toplevel())

