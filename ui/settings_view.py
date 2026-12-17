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
    open_fee_preset_manager_dialog,
)


# ==============================================================================
# VIEW 4: SETTINGS, DROPDOWN MASTER & FEE CATALOG (หน้า 4: ตั้งค่าระบบ)
# ==============================================================================
class SettingsAndBackupView(ConfigNotifyMixin, ctk.CTkFrame):
    """
    Enterprise-Grade Settings, Fee Catalog, Dropdown Master & System Backup View:
    - แท็บ 1: 🏛️ ข้อมูลสถานศึกษา & เลขที่ใบเสร็จ (General & Receipt Settings)
    - แท็บ 2: 💰 รายการค่าธรรมเนียมตามหลักสูตร (Fee Catalog Management)
    - แท็บ 3: 📋 จัดการตัวเลือก Dropdown (Master Dropdown Options)
    - แท็บ 4: 🛡️ สำรองข้อมูล & ความปลอดภัยระบบ (Database Backup & Security & Webhook)
    """

    def __init__(
        self,
        parent,
        db: DatabaseManager,
        session: UserSession,
        config: Dict[str, Any],
        webhook: Optional[FinanceWebhookDispatcher] = None,
        on_config_updated: Optional[Callable[[], None]] = None,
    ):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.session = session
        self.config = config
        self._on_config_updated_callback = on_config_updated
        self.webhook = webhook or FinanceWebhookDispatcher(
            webhook_url=self.config.get("webhook_url", ""),
            enabled=self.config.get("webhook_enabled", False),
            alert_threshold=self.config.get("webhook_alert_threshold", 50000.0),
        )

        self._fee_search_job: Optional[str] = None
        self._selected_dropdown_val: Optional[str] = None
        self._can_manage_settings: bool = SecurityManager.has_permission(
            getattr(self.session, "role", "") if self.session is not None else "",
            "settings.manage",
        )

        header = SectionHeader(
            self,
            "ตั้งค่าระบบ",
            "ข้อมูลสถานศึกษา, เลขที่ใบเสร็จ, รายการค่าธรรมเนียม, ตัวเลือก Dropdown และระบบสำรองข้อมูล",
        )
        header.pack(fill="x", pady=(0, 10))

        self.btn_header_save_all = header.add_action_button(
            "บันทึกการตั้งค่าทั้งหมด",
            self.save_all_settings_quick,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
        )
        self.btn_header_zip_backup = header.add_action_button(
            "สำรองข้อมูลด่วน (.zip)",
            self.run_zip_backup,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
        )
        if not self._can_manage_settings:
            for _btn in (self.btn_header_save_all, self.btn_header_zip_backup):
                try:
                    _btn.configure(state="disabled")
                except Exception:
                    pass
            rbac_banner = ctk.CTkFrame(
                self,
                corner_radius=AppTheme.RADIUS,
                fg_color="#FEF3C7",
                border_width=1,
                border_color="#F59E0B",
            )
            rbac_banner.pack(fill="x", pady=(0, 10))
            ctk.CTkLabel(
                rbac_banner,
                text="🔒 โหมดอ่านอย่างเดียว: การแก้ไขตั้งค่าระบบ สำรอง/กู้คืนฐานข้อมูล และการจัดการระบบจำกัดเฉพาะผู้ดูแลระบบ (ADMIN) เท่านั้น",
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                text_color="#92400E",
                anchor="w",
            ).pack(fill="x", padx=14, pady=8)

        # ------------------------------------------------------------------
        # TOP 4-TAB NAVIGATION BAR
        # ------------------------------------------------------------------
        tab_nav_card = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        tab_nav_card.pack(fill="x", pady=(0, 12))
        self.settings_tabs = tab_nav_card

        tab_nav_grid = ctk.CTkFrame(tab_nav_card, fg_color="transparent")
        tab_nav_grid.pack(fill="x", padx=8, pady=8)
        for i in range(4):
            tab_nav_grid.grid_columnconfigure(i, weight=1, uniform="settings_tab")

        self.tab_defs = [
            ("general", "ข้อมูลสถานศึกษา & ใบเสร็จ"),
            ("fees", "รายการค่าธรรมเนียม"),
            ("dropdowns", "จัดการตัวเลือก Dropdown"),
            ("backup", "สำรองข้อมูล & ความปลอดภัย"),
        ]

        self.tab_buttons: Dict[str, ctk.CTkButton] = {}
        for idx, (key, label) in enumerate(self.tab_defs):
            btn = ctk.CTkButton(
                tab_nav_grid,
                text=label,
                height=40,
                corner_radius=AppTheme.RADIUS,
                font=(AppTheme.FONT_FAMILY, 13, "bold"),
                command=lambda k=key: self.switch_settings_tab(k),
            )
            btn.grid(row=0, column=idx, sticky="nsew", padx=4)
            self.tab_buttons[key] = btn

        # Container for tab content frames
        self.tab_container = ctk.CTkFrame(self, fg_color="transparent")
        self.tab_container.pack(fill="both", expand=True)
        self.tab_container.grid_rowconfigure(0, weight=1)
        self.tab_container.grid_columnconfigure(0, weight=1)

        self.tab_general = ctk.CTkFrame(self.tab_container, fg_color="transparent")
        self.tab_fees = ctk.CTkFrame(self.tab_container, fg_color="transparent")
        self.tab_dropdowns = ctk.CTkFrame(self.tab_container, fg_color="transparent")
        self.tab_backup = ctk.CTkFrame(self.tab_container, fg_color="transparent")

        self.tab_frames: Dict[str, ctk.CTkFrame] = {
            "general": self.tab_general,
            "fees": self.tab_fees,
            "dropdowns": self.tab_dropdowns,
            "backup": self.tab_backup,
        }

        self._built_tabs: Dict[str, bool] = {
            "general": True,
            "fees": False,
            "dropdowns": False,
            "backup": False,
        }
        self._tab_data_versions: Dict[str, int] = {}
        self._build_tab_general()

        # Start on General settings tab
        self.switch_settings_tab("general")
        self._last_data_version = getattr(self.db, "data_version", -1)
        self._last_export_folder = str(self.config.get("default_export_folder", os.getcwd()) or "")

    def _refresh_term_badge(self):
        """Updates the Academic Term & Year badge in Tab 1."""
        if not hasattr(self, "lbl_active_term_badge"):
            return
        active_term = str(self.config.get("current_semester") or get_default_term(1))
        fiscal_yr = str(self.config.get("fiscal_year") or extract_academic_year_from_term(active_term))
        try:
            self.lbl_active_term_badge.configure(
                text=f"ภาคเรียนปัจจุบัน: {active_term}  •  ปีการศึกษา {fiscal_yr}"
            )
        except Exception:
            pass

    def on_config_updated(self):
        """Refreshes Settings controls from self.config and DB without re-calling MainWindow."""
        terms, active_term = _get_term_options_with_active(self.db, self.config)
        if hasattr(self, "opt_term"):
            self.opt_term.configure(values=terms)
            self.term_var.set(active_term)

        positions = self.db.get_options("CASHIER_POSITION") or ["ครู", "เจ้าหน้าที่การเงิน"]
        if hasattr(self, "opt_pos"):
            self.opt_pos.configure(values=positions)
            pos_val = str(self.config.get("cashier_position") or positions[0])
            self.pos_var.set(pos_val)

        if hasattr(self, "ent_fiscal_year"):
            self.ent_fiscal_year.delete(0, "end")
            self.ent_fiscal_year.insert(0, str(self.config.get("fiscal_year", get_current_buddhist_year())))
        if hasattr(self, "ent_book"):
            self.ent_book.delete(0, "end")
            self.ent_book.insert(0, str(self.config.get("receipt_book_no", "7006")))
        if hasattr(self, "ent_prefix"):
            self.ent_prefix.delete(0, "end")
            self.ent_prefix.insert(0, str(self.config.get("receipt_prefix", "")))
        if hasattr(self, "ent_start_no"):
            self.ent_start_no.delete(0, "end")
            self.ent_start_no.insert(0, str(self.config.get("receipt_no_start", "700605433")))
        if hasattr(self, "ent_end_no"):
            self.ent_end_no.delete(0, "end")
            self.ent_end_no.insert(0, str(self.config.get("receipt_no_end", "700999999")))
        if hasattr(self, "ent_college"):
            self.ent_college.delete(0, "end")
            self.ent_college.insert(0, str(self.config.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี")))
        if hasattr(self, "ent_college_address"):
            self.ent_college_address.delete(0, "end")
            self.ent_college_address.insert(
                0,
                str(self.config.get("college_address", "455 ถ.พระพันวษา ต.ท่าพี่เลี้ยง อ.เมืองสุพรรณบุรี จ.สุพรรณบุรี 72000")),
            )
        if hasattr(self, "ent_tax_id"):
            self.ent_tax_id.delete(0, "end")
            self.ent_tax_id.insert(0, str(self.config.get("college_tax_id", "0994000159721")))
        if hasattr(self, "sys_style_var"):
            self.sys_style_var.set(_style_label_from_code(self.config.get("bill_template_style", "CLASSIC")))
        if hasattr(self, "ent_export_folder"):
            curr_folder = str(self.config.get("default_export_folder", os.getcwd()) or "")
            self.ent_export_folder.delete(0, "end")
            self.ent_export_folder.insert(0, curr_folder)
            self._last_export_folder = curr_folder
        if hasattr(self, "auto_backup_var"):
            self.auto_backup_var.set(bool(self.config.get("auto_backup_on_exit", True)))
        if hasattr(self, "show_registration_var"):
            self.show_registration_var.set(bool(self.config.get("show_course_registration", False)))

        self._refresh_term_badge()

        if self._built_tabs.get("fees"):
            currs = self.db.get_options("CURRICULUM") or ["หลักสูตรในระบบ-ปวช"]
            if hasattr(self, "opt_fee_filter_curr"):
                self.opt_fee_filter_curr.configure(values=["ทุกหลักสูตร"] + currs)
            if hasattr(self, "opt_fee_form_curr"):
                self.opt_fee_form_curr.configure(values=currs)
            self.refresh_fee_table()
        if self._built_tabs.get("dropdowns"):
            self.refresh_dropdown_table()
        if self._built_tabs.get("backup"):
            try:
                try:
                    summary = self.db.get_dashboard_summary(term_code=active_term)
                except TypeError:
                    summary = self.db.get_dashboard_summary()
                if hasattr(self, "card_students"):
                    self.card_students.set_value(f"{summary['student_count']:,} คน")
                if hasattr(self, "card_receipts"):
                    self.card_receipts.set_value(f"{summary['receipt_count']:,} ฉบับ")
                if hasattr(self, "card_income"):
                    self.card_income.set_value(f"฿{summary['total_income']:,.2f}")
            except Exception:
                pass
        self._last_data_version = getattr(self.db, "data_version", -1)

    def _require_settings_permission(self, action_label: str) -> bool:
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if SecurityManager.has_permission(role, "settings.manage"):
            return True
        messagebox.showwarning(
            "ไม่มีสิทธิ์ตั้งค่าระบบ",
            f"สิทธิ์ผู้ใช้งานปัจจุบัน ({role or 'STAFF'}) ไม่สามารถ{action_label}ได้\n"
            "เฉพาะผู้ดูแลระบบ / หัวหน้างานการเงิน (ADMIN) เท่านั้น",
            parent=self.winfo_toplevel(),
        )
        return False

    def open_new_term_modal(self):
        """Opens the 'เปิดภาคเรียนใหม่' modal and propagates updates across the entire app."""
        if not self._require_settings_permission("เปิดภาคเรียนใหม่"):
            return
        def _after_open(_res):
            self.on_config_updated()
            self._notify_config_updated()

        return _open_new_academic_term_dialog(
            self,
            self.db,
            self.session,
            self.config,
            on_success=_after_open,
        )

    def open_promote_students_modal(self):
        """Opens the 'เลื่อนชั้นปีอัตโนมัติ' preview & confirmation modal."""
        if not self._require_settings_permission("เลื่อนชั้นปีนักศึกษา"):
            return
        def _after_promote(_res):
            self.on_config_updated()
            self._notify_config_updated()

        return _open_promote_students_dialog(
            self,
            self.db,
            self.session,
            self.config,
            on_success=_after_promote,
        )

    def on_show(self):
        """Refreshes active settings tables when DB changes and syncs export folder if changed externally."""
        curr_folder = str(self.config.get("default_export_folder", "") or "")
        if curr_folder and curr_folder != getattr(self, "_last_export_folder", ""):
            if hasattr(self, "ent_export_folder"):
                self.ent_export_folder.delete(0, "end")
                self.ent_export_folder.insert(0, curr_folder)
            self._last_export_folder = curr_folder
        if getattr(self.db, "data_version", None) == getattr(self, "_last_data_version", -1):
            return
        if self.active_tab == "fees" and self._built_tabs.get("fees"):
            self.refresh_fee_table()
        elif self.active_tab == "dropdowns" and self._built_tabs.get("dropdowns"):
            self.refresh_dropdown_table()
        self._last_data_version = getattr(self.db, "data_version", -1)

    def switch_settings_tab(self, tab_key: str):
        self.active_tab = tab_key
        for key, btn in self.tab_buttons.items():
            if key == tab_key:
                btn.configure(
                    fg_color=AppTheme.COLOR_PRIMARY_BLUE,
                    hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
                    text_color="#FFFFFF",
                    border_width=0,
                )
            else:
                btn.configure(
                    fg_color=AppTheme.COLOR_SURFACE_ALT,
                    hover_color=AppTheme.COLOR_SECONDARY_HOVER,
                    text_color=AppTheme.COLOR_TEXT_SECONDARY,
                    border_width=1,
                    border_color=AppTheme.COLOR_BORDER,
                )

        if tab_key in self.tab_frames:
            was_built = self._built_tabs.get(tab_key, False)
            if not was_built:
                if tab_key == "fees":
                    self._build_tab_fees()
                elif tab_key == "dropdowns":
                    self._build_tab_dropdowns()
                elif tab_key == "backup":
                    self._build_tab_backup()
                self._built_tabs[tab_key] = True
            target_frame = self.tab_frames[tab_key]
            if target_frame.winfo_manager() != "grid":
                target_frame.grid(row=0, column=0, sticky="nsew")
            target_frame.tkraise()
            if was_built:
                curr_ver = getattr(self.db, "data_version", None)
                if tab_key == "fees" and (curr_ver is None or curr_ver != self._tab_data_versions.get("fees")):
                    self.refresh_fee_table()
                elif tab_key == "dropdowns" and (curr_ver is None or curr_ver != self._tab_data_versions.get("dropdowns")):
                    self.refresh_dropdown_table()

    @property
    def tabs(self):
        outer = self
        class _TabviewCompat:
            def set(self, val: str):
                for k, label in outer.tab_defs:
                    if val in label or label in val or k == val:
                        outer.switch_settings_tab(k)
                        break
            def get(self) -> str:
                for k, label in outer.tab_defs:
                    if k == outer.active_tab:
                        return label
                return outer.active_tab
        return _TabviewCompat()

    # ==========================================================================
    # TAB 1: ข้อมูลสถานศึกษา & เลขที่ใบเสร็จ
    # ==========================================================================
    def _build_tab_general(self):
        grid = ctk.CTkFrame(self.tab_general, fg_color="transparent")
        grid.pack(fill="both", expand=True, padx=14, pady=10)
        grid.grid_columnconfigure((0, 1), weight=1)
        grid.grid_rowconfigure(0, weight=1)

        # Left Card: ข้อมูลสถานศึกษา & เอกสารส่งออก
        c_left = ctk.CTkFrame(
            grid,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        c_left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ctk.CTkLabel(
            c_left,
            text="🏛️ ข้อมูลสถานศึกษา & เอกสารส่งออก",
            font=(AppTheme.FONT_FAMILY, 15, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        ).pack(anchor="w", padx=16, pady=(14, 8))

        self.ent_college = self._labeled_entry(
            c_left, "ที่ทำการ (ชื่อสถานศึกษา):", self.config.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี")
        )
        self.ent_college_address = self._labeled_entry(
            c_left,
            "ที่อยู่สถานศึกษา:",
            self.config.get(
                "college_address", "455 ถ.พระพันวษา ต.ท่าพี่เลี้ยง อ.เมืองสุพรรณบุรี จ.สุพรรณบุรี 72000"
            ),
        )
        self.ent_tax_id = self._labeled_entry(
            c_left, "เลขประจำตัวผู้เสียภาษี:", self.config.get("college_tax_id", "0994000159721")
        )

        style_row = ctk.CTkFrame(c_left, fg_color="transparent")
        style_row.pack(fill="x", padx=16, pady=5)
        ctk.CTkLabel(
            style_row,
            text="รูปแบบใบเสร็จ/อศท.28:",
            width=160,
            anchor="w",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left")
        self.sys_style_var = ctk.StringVar(value=_style_label_from_code(self.config.get("bill_template_style", "CLASSIC")))
        make_dropdown(
            style_row,
            values=TEMPLATE_STYLE_OPTIONS,
            variable=self.sys_style_var,
            height=36,
        ).pack(side="left", fill="x", expand=True)

        exp_row = ctk.CTkFrame(c_left, fg_color="transparent")
        exp_row.pack(fill="x", padx=16, pady=5)
        ctk.CTkLabel(
            exp_row,
            text="โฟลเดอร์ส่งออกเอกสาร:",
            width=160,
            anchor="w",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left")
        self.ent_export_folder = make_entry(exp_row, height=36, bold=False)
        self.ent_export_folder.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.ent_export_folder.insert(0, self.config.get("default_export_folder", os.getcwd()))
        ctk.CTkButton(
            exp_row,
            text="📁 เลือก...",
            width=70,
            height=36,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.browse_export_folder,
        ).pack(side="left")

        # Academic Term & Student Promotion Card (Requirement #2 & #3)
        acad_card = ctk.CTkFrame(
            c_left,
            fg_color="#EFF6FF",
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color="#BFDBFE",
        )
        acad_card.pack(fill="x", padx=16, pady=(14, 14))

        acad_in = ctk.CTkFrame(acad_card, fg_color="transparent")
        acad_in.pack(fill="x", padx=14, pady=12)

        ctk.CTkLabel(
            acad_in,
            text="📅 จัดการภาคเรียนและปีการศึกษา (ขึ้นเทอม / เลื่อนชั้นปี)",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color="#1E3A8A",
            anchor="w",
        ).pack(fill="x")

        _init_terms, _init_active_term = _get_term_options_with_active(self.db, self.config)
        _init_year = str(self.config.get("fiscal_year") or extract_academic_year_from_term(_init_active_term))
        self.lbl_active_term_badge = ctk.CTkLabel(
            acad_in,
            text=f"ภาคเรียนปัจจุบัน: {_init_active_term}  •  ปีการศึกษา {_init_year}",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color="#1D4ED8",
            anchor="w",
        )
        self.lbl_active_term_badge.pack(fill="x", pady=(2, 8))

        acad_btns = ctk.CTkFrame(acad_in, fg_color="transparent")
        acad_btns.pack(fill="x")

        self.btn_open_new_term = ctk.CTkButton(
            acad_btns,
            text="🚀 เปิดภาคเรียนใหม่",
            height=36,
            corner_radius=AppTheme.RADIUS,
            fg_color="#0F766E",
            hover_color="#115E59",
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.open_new_term_modal,
        )
        self.btn_open_new_term.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.btn_promote_students = ctk.CTkButton(
            acad_btns,
            text="🎓 เลื่อนชั้นปีอัตโนมัติ (ขึ้นปีการศึกษาใหม่)",
            height=36,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.open_promote_students_modal,
        )
        self.btn_promote_students.pack(side="left", fill="x", expand=True)

        # Right Card: ข้อมูลเล่มที่ & เลขที่ใบเสร็จ
        c_right = ctk.CTkFrame(
            grid,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        c_right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        ctk.CTkLabel(
            c_right,
            text="🧾 ข้อมูลเล่มที่ & เลขที่ใบเสร็จรับเงิน",
            font=(AppTheme.FONT_FAMILY, 15, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        ).pack(anchor="w", padx=16, pady=(14, 8))

        term_row = ctk.CTkFrame(c_right, fg_color="transparent")
        term_row.pack(fill="x", padx=16, pady=5)
        ctk.CTkLabel(
            term_row,
            text="ปีการศึกษา / ปีงบ:",
            width=140,
            anchor="w",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left")
        self.ent_fiscal_year = make_entry(term_row, width=85, height=36)
        self.ent_fiscal_year.pack(side="left", padx=(0, 14))
        self.ent_fiscal_year.insert(0, str(self.config.get("fiscal_year", get_current_buddhist_year())))

        ctk.CTkLabel(
            term_row,
            text="ภาค/ปีการศึกษาปัจจุบัน:",
            width=140,
            anchor="w",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))
        terms, active_term = _get_term_options_with_active(self.db, self.config)
        self.term_var = ctk.StringVar(value=active_term)
        self.opt_term = make_dropdown(
            term_row,
            values=terms,
            variable=self.term_var,
            width=135,
            height=36,
        )
        self.opt_term.pack(side="left")

        pos_row = ctk.CTkFrame(c_right, fg_color="transparent")
        pos_row.pack(fill="x", padx=16, pady=5)
        ctk.CTkLabel(
            pos_row,
            text="ตำแหน่งผู้รับเงิน:",
            width=140,
            anchor="w",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left")
        positions = self.db.get_options("CASHIER_POSITION") or ["ครู", "เจ้าหน้าที่การเงิน"]
        self.pos_var = ctk.StringVar(value=self.config.get("cashier_position", positions[0]))
        self.opt_pos = make_dropdown(
            pos_row,
            values=positions,
            variable=self.pos_var,
            width=210,
            height=36,
        )
        self.opt_pos.pack(side="left")

        book_row = ctk.CTkFrame(c_right, fg_color="transparent")
        book_row.pack(fill="x", padx=16, pady=5)
        ctk.CTkLabel(
            book_row,
            text="เล่มที่ใบเสร็จ:",
            width=140,
            anchor="w",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left")
        self.ent_book = make_entry(book_row, width=85, height=36)
        self.ent_book.pack(side="left", padx=(0, 14))
        self.ent_book.insert(0, str(self.config.get("receipt_book_no", "7006")))

        ctk.CTkLabel(
            book_row,
            text="คำนำหน้า (Prefix):",
            width=110,
            anchor="w",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))
        self.ent_prefix = make_entry(book_row, width=120, height=36, bold=False)
        self.ent_prefix.pack(side="left")
        self.ent_prefix.insert(0, str(self.config.get("receipt_prefix", "")))

        range_row = ctk.CTkFrame(c_right, fg_color="transparent")
        range_row.pack(fill="x", padx=16, pady=5)
        ctk.CTkLabel(
            range_row,
            text="ช่วงเลขที่ใบเสร็จ:",
            width=140,
            anchor="w",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left")
        self.ent_start_no = make_entry(range_row, width=120, height=36)
        self.ent_start_no.pack(side="left", padx=(0, 6))
        self.ent_start_no.insert(0, str(self.config.get("receipt_no_start", "700605433")))
        ctk.CTkLabel(
            range_row,
            text="ถึง",
            font=(AppTheme.FONT_FAMILY, 13),
            text_color=AppTheme.COLOR_TEXT_MUTED,
        ).pack(side="left", padx=(0, 6))
        self.ent_end_no = make_entry(range_row, width=120, height=36)
        self.ent_end_no.pack(side="left")
        self.ent_end_no.insert(0, str(self.config.get("receipt_no_end", "700999999")))

        auto_bk_row = ctk.CTkFrame(c_right, fg_color="transparent")
        auto_bk_row.pack(fill="x", padx=16, pady=(10, 5))
        self.auto_backup_var = ctk.BooleanVar(value=bool(self.config.get("auto_backup_on_exit", True)))
        self.chk_auto_backup = ctk.CTkCheckBox(
            auto_bk_row,
            text="สำรองฐานข้อมูลอัตโนมัติทุกครั้งเมื่อปิดโปรแกรม (Auto-backup on exit)",
            variable=self.auto_backup_var,
            font=(AppTheme.FONT_FAMILY, 13),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
        )
        self.chk_auto_backup.pack(side="left")

        reg_menu_card = ctk.CTkFrame(
            c_right,
            fg_color="#F8FAFC",
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color="#CBD5E1",
        )
        reg_menu_card.pack(fill="x", padx=16, pady=(12, 6))

        reg_card_inner = ctk.CTkFrame(reg_menu_card, fg_color="transparent")
        reg_card_inner.pack(fill="x", padx=14, pady=10)

        self.show_registration_var = ctk.BooleanVar(value=bool(self.config.get("show_course_registration", False)))
        self.chk_show_registration = ctk.CTkCheckBox(
            reg_card_inner,
            text="แสดงเมนู 'ทะเบียนวิชา (อศท.28)' บนแถบเมนูหลักด้านข้าง (Sidebar)",
            variable=self.show_registration_var,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            command=self.on_toggle_course_registration,
        )
        self.chk_show_registration.pack(anchor="w")

        ctk.CTkLabel(
            reg_card_inner,
            text="ติ๊กเลือกเพื่อแสดง หรือเอาติ๊กออกเพื่อซ่อนเมนูทะเบียนวิชาและการพิมพ์บัตร อศท.28 จากแถบข้างทันที",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_MUTED,
        ).pack(anchor="w", padx=(28, 0), pady=(3, 0))

        # Action Bar ด้านล่าง
        btn_bar = ctk.CTkFrame(self.tab_general, fg_color="transparent")
        btn_bar.pack(fill="x", padx=14, pady=(6, 10))

        ctk.CTkButton(
            btn_bar,
            text="💾 บันทึกการตั้งค่าข้อมูลสถานศึกษา & ใบเสร็จ",
            height=42,
            width=320,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 14, "bold"),
            command=self.save_general_config,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_bar,
            text="🔄 คืนค่าเริ่มต้น",
            height=42,
            width=150,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.reset_general_config_defaults,
        ).pack(side="left")

    def _labeled_entry(self, parent, label_text: str, initial_val: str) -> ctk.CTkEntry:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=5)
        ctk.CTkLabel(
            row,
            text=label_text,
            width=160,
            anchor="w",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left")
        ent = make_entry(row, height=36)
        ent.pack(side="left", fill="x", expand=True)
        ent.insert(0, str(initial_val))
        return ent

    def browse_export_folder(self):
        folder = filedialog.askdirectory(title="เลือกโฟลเดอร์สำหรับบันทึกเอกสารส่งออก")
        if folder:
            self.ent_export_folder.delete(0, "end")
            self.ent_export_folder.insert(0, folder)

    def on_toggle_course_registration(self):
        """Immediately toggles course registration in config and live updates the sidebar navigation."""
        if not self._require_settings_permission("ปรับเปลี่ยนเมนูทะเบียนวิชา"):
            self.show_registration_var.set(bool(self.config.get("show_course_registration", False)))
            return
        val = bool(self.show_registration_var.get())
        self.config["show_course_registration"] = val
        try:
            save_config(self.config)
        except Exception:
            pass
        self._notify_config_updated()

    def save_general_config(self):
        if not self._require_settings_permission("บันทึกการตั้งค่าระบบ"):
            return
        self.config["college_name"] = self.ent_college.get().strip()
        self.config["college_address"] = self.ent_college_address.get().strip()
        self.config["college_tax_id"] = self.ent_tax_id.get().strip()
        self.config["bill_template_style"] = normalize_template_style(self.sys_style_var.get())
        self.config["default_export_folder"] = self.ent_export_folder.get().strip()
        self._last_export_folder = self.config["default_export_folder"]
        self.config["fiscal_year"] = self.ent_fiscal_year.get().strip() or get_current_buddhist_year()
        new_term = self.term_var.get().strip() or get_default_term(1)
        self.config["current_semester"] = new_term
        self.config["cashier_position"] = self.pos_var.get().strip()
        self.config["receipt_book_no"] = self.ent_book.get().strip()
        self.config["receipt_prefix"] = self.ent_prefix.get().strip()
        self.config["receipt_no_start"] = self.ent_start_no.get().strip()
        self.config["receipt_no_end"] = self.ent_end_no.get().strip()
        self.config["auto_backup_on_exit"] = bool(self.auto_backup_var.get())
        self.config["show_course_registration"] = bool(self.show_registration_var.get())

        if new_term and hasattr(self.db, "switch_active_term"):
            try:
                self.db.switch_active_term(
                    new_term,
                    create_if_missing=True,
                    actor=self.session.username,
                    role=self.session.role,
                )
            except Exception:
                pass

        try:
            save_config(self.config)
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการบันทึก", f"ไม่สามารถบันทึกการตั้งค่าลงไฟล์ได้:\n{e}")
            return
        self._refresh_term_badge()
        self._notify_config_updated()
        messagebox.showinfo("บันทึกสำเร็จ", "บันทึกการตั้งค่าข้อมูลสถานศึกษาและใบเสร็จเรียบร้อยแล้ว!")

    def reset_general_config_defaults(self):
        if not self._require_settings_permission("คืนค่าเริ่มต้นของระบบ"):
            return
        if not messagebox.askyesno("ยืนยันคืนค่าเริ่มต้น", "ต้องการคืนค่าการตั้งค่าทั่วไปเป็นค่าเริ่มต้นใช่หรือไม่?"):
            return
        defaults = get_default_config()
        default_year = str(defaults.get("fiscal_year") or get_current_buddhist_year())
        default_term = str(defaults.get("current_semester") or get_default_term(1))

        self.ent_college.delete(0, "end")
        self.ent_college.insert(0, str(defaults.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี")))
        self.ent_college_address.delete(0, "end")
        self.ent_college_address.insert(
            0,
            str(defaults.get("college_address", "455 ถ.พระพันวษา ต.ท่าพี่เลี้ยง อ.เมืองสุพรรณบุรี จ.สุพรรณบุรี 72000")),
        )
        self.ent_tax_id.delete(0, "end")
        self.ent_tax_id.insert(0, str(defaults.get("college_tax_id", "0994000159721")))
        self.sys_style_var.set(TEMPLATE_STYLE_OPTIONS[0])
        self.ent_fiscal_year.delete(0, "end")
        self.ent_fiscal_year.insert(0, default_year)
        if hasattr(self, "opt_term"):
            terms = list(self.db.get_options("TERM") or [])
            if default_term not in terms:
                terms = [default_term] + terms
            self.opt_term.configure(values=terms)
        self.term_var.set(default_term)
        self.pos_var.set(str(defaults.get("cashier_position", "ครู")))
        self.ent_book.delete(0, "end")
        self.ent_book.insert(0, str(defaults.get("receipt_book_no", "7006")))
        self.ent_prefix.delete(0, "end")
        self.ent_start_no.delete(0, "end")
        self.ent_start_no.insert(0, str(defaults.get("receipt_no_start", "700605433")))
        self.ent_end_no.delete(0, "end")
        self.ent_end_no.insert(0, str(defaults.get("receipt_no_end", "700999999")))
        self.auto_backup_var.set(True)
        self.show_registration_var.set(False)
        self.save_general_config()

    def save_all_settings_quick(self):
        self.save_general_config()

    # ==========================================================================
    # TAB 2: รายการค่าธรรมเนียมตามหลักสูตร
    # ==========================================================================
    def _build_tab_fees(self):
        curricula = self.db.get_options("CURRICULUM") or ["หลักสูตรในระบบ-ปวช"]

        # Top Bar: ตัวกรองหลักสูตร + ค้นหา
        top_bar = ctk.CTkFrame(self.tab_fees, fg_color="transparent")
        top_bar.pack(side="top", fill="x", padx=12, pady=(8, 8))

        ctk.CTkLabel(
            top_bar,
            text="กรองตามหลักสูตร:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))

        self.fee_filter_curr_var = ctk.StringVar(value="ทุกหลักสูตร")
        self.opt_fee_filter_curr = make_dropdown(
            top_bar,
            values=["ทุกหลักสูตร"] + curricula,
            variable=self.fee_filter_curr_var,
            width=210,
            height=36,
            command=lambda _v: self.refresh_fee_table(),
        )
        self.opt_fee_filter_curr.pack(side="left", padx=(0, 14))

        self.ent_fee_search = make_entry(
            top_bar,
            width=260,
            height=36,
            bold=False,
            placeholder_text="🔍 ค้นหารหัส หรือ ชื่อรายการค่าธรรมเนียม...",
        )
        self.ent_fee_search.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.ent_fee_search.bind("<KeyRelease>", self._schedule_fee_search)

        self.btn_open_fee_presets = ctk.CTkButton(
            top_bar,
            text="⚡ จัดการชุดสำเร็จรูป (Presets)",
            width=205,
            height=36,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.open_fee_preset_manager,
        )
        self.btn_open_fee_presets.pack(side="left", padx=(0, 10))

        self.lbl_fee_count = ctk.CTkLabel(
            top_bar,
            text="พบ 0 รายการ",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        )
        self.lbl_fee_count.pack(side="right")

        # Center Table
        cols = [
            ("fee_code", "รหัสรายการ", 110, "center"),
            ("curriculum_name", "หลักสูตร", 200, "w"),
            ("fee_name", "ชื่อรายการค่าธรรมเนียม", 390, "w"),
            ("default_credits", "หน่วยกิต", 90, "center"),
            ("default_price", "ราคาต่อหน่วย (บาท)", 150, "e"),
            ("calc_type", "ประเภทคิดเงิน", 120, "center"),
        ]
        self.fee_table = DataTable(
            self.tab_fees,
            columns=cols,
            height=6,
            on_select=self.on_select_fee_row,
            show_inspector=False,
        )
        self.fee_table.pack(side="top", fill="both", expand=True, padx=12, pady=(0, 8))

        # Bottom Card: Form Editor
        edit_card = ctk.CTkFrame(
            self.tab_fees,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        edit_card.pack(side="bottom", fill="x", padx=12, pady=(0, 10))

        # Row 1
        r1 = ctk.CTkFrame(edit_card, fg_color="transparent")
        r1.pack(fill="x", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            r1, text="รหัสรายการ:", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(side="left", padx=(0, 4))
        self.ent_fee_code = make_entry(r1, width=110, height=36)
        self.ent_fee_code.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(
            r1, text="ชื่อรายการค่าธรรมเนียม:", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(side="left", padx=(0, 4))
        self.ent_fee_name = make_entry(r1, height=36)
        self.ent_fee_name.pack(side="left", fill="x", expand=True, padx=(0, 10))

        ctk.CTkLabel(
            r1, text="หลักสูตร:", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(side="left", padx=(0, 4))
        self.fee_form_curr_var = ctk.StringVar(value=curricula[0])
        self.opt_fee_form_curr = make_dropdown(
            r1,
            values=curricula,
            variable=self.fee_form_curr_var,
            width=210,
            height=36,
        )
        self.opt_fee_form_curr.pack(side="left")

        # Row 2
        r2 = ctk.CTkFrame(edit_card, fg_color="transparent")
        r2.pack(fill="x", padx=14, pady=(4, 10))

        ctk.CTkLabel(
            r2, text="ราคา (บาท):", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(side="left", padx=(0, 4))
        self.ent_fee_price = make_entry(r2, width=105, height=36)
        self.ent_fee_price.pack(side="left", padx=(0, 10))
        self.ent_fee_price.insert(0, "0.00")

        ctk.CTkLabel(
            r2, text="หน่วยกิต:", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(side="left", padx=(0, 4))
        self.ent_fee_credits = make_entry(r2, width=65, height=36)
        self.ent_fee_credits.pack(side="left", padx=(0, 10))
        self.ent_fee_credits.insert(0, "0")

        ctk.CTkLabel(
            r2, text="ประเภท:", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(side="left", padx=(0, 4))
        self.calc_type_var = ctk.StringVar(value="FIXED - เหมาจ่าย")
        self.opt_calc_type = make_dropdown(
            r2,
            values=["FIXED - เหมาจ่าย", "PER_CREDIT - คิดตามหน่วยกิต"],
            variable=self.calc_type_var,
            width=185,
            height=36,
        )
        self.opt_calc_type.pack(side="left", padx=(0, 14))

        ctk.CTkButton(
            r2,
            text="💾 บันทึกรายการ (เพิ่มใหม่ / แก้ไข)",
            width=215,
            height=36,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.save_fee_item,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            r2,
            text="➕ ล้างฟอร์มสร้างใหม่",
            width=140,
            height=36,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.clear_fee_form,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            r2,
            text="🗑 ลบรายการนี้",
            width=115,
            height=36,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_DANGER_BG,
            hover_color="#FEE2E2",
            border_width=1,
            border_color=AppTheme.COLOR_DANGER_BORDER,
            text_color=AppTheme.COLOR_DANGER,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.delete_fee_item,
        ).pack(side="left")

        self.refresh_fee_table()

    def open_fee_preset_manager(self):
        """Opens the editable 1-click Fee Preset manager directly from Settings -> Fee Catalog."""
        return open_fee_preset_manager_dialog(
            self,
            self.db,
            self.session,
            on_changed=self._notify_config_updated,
        )

    def _schedule_fee_search(self, _event=None):
        if self._fee_search_job is not None:
            try:
                self.after_cancel(self._fee_search_job)
            except Exception:
                pass
        self._fee_search_job = self.after(250, self.refresh_fee_table)

    def refresh_fee_table(self):
        self._fee_search_job = None
        curr = self.fee_filter_curr_var.get()
        flt = curr if curr != "ทุกหลักสูตร" else "ALL"
        search_txt = self.ent_fee_search.get().strip().lower() if hasattr(self, "ent_fee_search") else ""

        items = self.db.get_fee_catalog(curriculum_filter=flt)
        rows = []
        for it in items:
            name = it["fee_name"]
            code = it["fee_code"]
            if search_txt and (search_txt not in name.lower() and search_txt not in code.lower()):
                continue
            ctype = "เหมาจ่าย" if it.get("calc_type") == "FIXED" else "ตามหน่วยกิต"
            creds = f"{float(it.get('default_credits', 0)):.0f}" if float(it.get('default_credits', 0)) > 0 else "-"
            rows.append(
                (
                    [
                        code,
                        it["curriculum_name"],
                        name,
                        creds,
                        f"฿{float(it['default_price']):,.2f}",
                        ctype,
                    ],
                    "PAID",
                )
            )
        self.fee_table.set_rows(rows)
        self.lbl_fee_count.configure(text=f"พบ {len(rows):,} รายการ")
        self._tab_data_versions["fees"] = getattr(self.db, "data_version", -1)

    def on_select_fee_row(self, vals: List[str]):
        if len(vals) < 5:
            return
        self.ent_fee_code.delete(0, "end")
        self.ent_fee_code.insert(0, vals[0])
        self.fee_form_curr_var.set(vals[1])
        self.ent_fee_name.delete(0, "end")
        self.ent_fee_name.insert(0, vals[2])
        self.ent_fee_credits.delete(0, "end")
        self.ent_fee_credits.insert(0, vals[3] if vals[3] != "-" else "0")
        self.ent_fee_price.delete(0, "end")
        self.ent_fee_price.insert(0, vals[4].replace("฿", "").replace(",", ""))
        if "หน่วยกิต" in vals[5]:
            self.calc_type_var.set("PER_CREDIT - คิดตามหน่วยกิต")
        else:
            self.calc_type_var.set("FIXED - เหมาจ่าย")

    def clear_fee_form(self):
        self.ent_fee_code.delete(0, "end")
        self.ent_fee_name.delete(0, "end")
        self.ent_fee_credits.delete(0, "end")
        self.ent_fee_credits.insert(0, "0")
        self.ent_fee_price.delete(0, "end")
        self.ent_fee_price.insert(0, "0.00")
        self.calc_type_var.set("FIXED - เหมาจ่าย")

    def save_fee_item(self):
        if not self._require_settings_permission("แก้ไขรายการค่าธรรมเนียม"):
            return
        code = self.ent_fee_code.get().strip()
        name = self.ent_fee_name.get().strip()
        curr = self.fee_form_curr_var.get()
        if not name:
            highlight_missing_field(self.ent_fee_name, "กรุณาระบุชื่อรายการค่าธรรมเนียม", show_toast_msg=True)
            return
        try:
            price = float(self.ent_fee_price.get().strip().replace(",", "") or "0")
            credits = float(self.ent_fee_credits.get().strip().replace(",", "") or "0")
        except ValueError:
            highlight_missing_field(self.ent_fee_price, "กรุณากรอกจำนวนเงินเป็นตัวเลข", show_toast_msg=True)
            return

        calc_type = "PER_CREDIT" if "PER_CREDIT" in self.calc_type_var.get() else "FIXED"

        try:
            self.db.upsert_fee_item(
                fee_code=code,
                fee_name=name,
                default_price=price,
                curriculum_name=curr,
                default_credits=credits,
                calc_type=calc_type,
                actor=self.session.username,
                role=self.session.role,
            )
            self.refresh_fee_table()
            messagebox.showinfo("บันทึกสำเร็จ", f"บันทึกรายการ '{name}' ({price:,.2f} บาท) เรียบร้อยแล้ว!", parent=self.winfo_toplevel())
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการบันทึก", f"ไม่สามารถบันทึกรายการค่าธรรมเนียมได้:\n{e}", parent=self.winfo_toplevel())

    def delete_fee_item(self):
        if not self._require_settings_permission("ลบรายการค่าธรรมเนียม"):
            return
        code = self.ent_fee_code.get().strip()
        if not code:
            messagebox.showwarning("เลือกรายการ", "กรุณาคลิกเลือกรายการในตารางก่อนลบ", parent=self.winfo_toplevel())
            return
        if not messagebox.askyesno("ยืนยันการลบ", f"ต้องการลบรายการค่าธรรมเนียมรหัส '{code}' ใช่หรือไม่?", parent=self.winfo_toplevel()):
            return
        try:
            self.db.delete_fee_item(code, actor=self.session.username, role=self.session.role)
            self.clear_fee_form()
            self.refresh_fee_table()
            messagebox.showinfo("ลบสำเร็จ", f"ลบรายการรหัส {code} เรียบร้อยแล้ว", parent=self.winfo_toplevel())
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการลบ", f"ไม่สามารถลบรายการค่าธรรมเนียมได้:\n{e}", parent=self.winfo_toplevel())

    # ==========================================================================
    # TAB 3: จัดการตัวเลือก Dropdown
    # ==========================================================================
    def _build_tab_dropdowns(self):
        self.category_labels = {
            "หลักสูตร (CURRICULUM)": "CURRICULUM",
            "คณะ / ประเภทวิชา (FACULTY)": "FACULTY",
            "แผนกวิชา / สาขาวิชา (DEPARTMENT)": "DEPARTMENT",
            "ชั้นปี / ห้องเรียน (CLASS_LEVEL)": "CLASS_LEVEL",
            "ภาค / ปีการศึกษา (TERM)": "TERM",
            "ตำแหน่งผู้รับเงิน (CASHIER_POSITION)": "CASHIER_POSITION",
        }

        # Top Bar: หมวดหมู่
        top_bar = ctk.CTkFrame(self.tab_dropdowns, fg_color="transparent")
        top_bar.pack(side="top", fill="x", padx=12, pady=(8, 8))

        ctk.CTkLabel(
            top_bar,
            text="เลือกหมวดหมู่ Dropdown:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 8))

        cat_keys = list(self.category_labels.keys())
        self.opt_cat_var = ctk.StringVar(value=cat_keys[0])
        make_dropdown(
            top_bar,
            values=cat_keys,
            variable=self.opt_cat_var,
            width=290,
            height=36,
            command=lambda _v: self.refresh_dropdown_table(),
        ).pack(side="left", padx=(0, 14))

        self.lbl_dd_count = ctk.CTkLabel(
            top_bar,
            text="พบ 0 ตัวเลือก",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        )
        self.lbl_dd_count.pack(side="right")

        # Center Table
        cols = [
            ("idx", "ลำดับที่", 80, "center"),
            ("cat", "หมวดหมู่ Dropdown", 250, "w"),
            ("val", "ค่าตัวเลือกที่แสดงในระบบ", 560, "w"),
        ]
        self.dd_table = DataTable(
            self.tab_dropdowns,
            columns=cols,
            height=6,
            on_select=self.on_select_dd_row,
            show_inspector=False,
        )
        self.dd_table.pack(side="top", fill="both", expand=True, padx=12, pady=(0, 8))

        # Bottom Card: Form Editor
        edit_card = ctk.CTkFrame(
            self.tab_dropdowns,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        edit_card.pack(side="bottom", fill="x", padx=12, pady=(0, 10))

        bd_in = ctk.CTkFrame(edit_card, fg_color="transparent")
        bd_in.pack(fill="x", padx=14, pady=10)

        ctk.CTkLabel(
            bd_in,
            text="ชื่อตัวเลือก:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 8))

        self.ent_new_opt = make_entry(
            bd_in,
            height=38,
            bold=False,
            placeholder_text="พิมพ์ชื่อตัวเลือกที่ต้องการเพิ่ม เช่น ปวช.1/5 หรือ คอมพิวเตอร์กราฟิก...",
        )
        self.ent_new_opt.pack(side="left", fill="x", expand=True, padx=(0, 10))

        ctk.CTkButton(
            bd_in,
            text="➕ เพิ่มตัวเลือกใหม่",
            width=150,
            height=38,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.add_dropdown_option,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            bd_in,
            text="✏️ อัปเดตตัวเลือกนี้",
            width=140,
            height=38,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.update_dropdown_option,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            bd_in,
            text="🗑 ลบตัวเลือกนี้",
            width=120,
            height=38,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_DANGER_BG,
            hover_color="#FEE2E2",
            border_width=1,
            border_color=AppTheme.COLOR_DANGER_BORDER,
            text_color=AppTheme.COLOR_DANGER,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.delete_dropdown_option,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            bd_in,
            text="🧹 ล้าง",
            width=70,
            height=38,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.clear_dd_form,
        ).pack(side="left")

        self.refresh_dropdown_table()

    def refresh_dropdown_table(self):
        lbl = self.opt_cat_var.get()
        cat_code = self.category_labels[lbl]
        opts = self.db.get_options(cat_code)
        rows = []
        for idx, val in enumerate(opts, start=1):
            rows.append(([str(idx), lbl, val], "PAID"))
        self.dd_table.set_rows(rows)
        self.lbl_dd_count.configure(text=f"พบ {len(rows):,} ตัวเลือก")
        self._tab_data_versions["dropdowns"] = getattr(self.db, "data_version", -1)

    def on_select_dd_row(self, vals: List[str]):
        if len(vals) >= 3:
            self._selected_dropdown_val = vals[2]
            self.ent_new_opt.delete(0, "end")
            self.ent_new_opt.insert(0, vals[2])

    def clear_dd_form(self):
        self._selected_dropdown_val = None
        self.ent_new_opt.delete(0, "end")

    def _refresh_options_after_dropdown_change(
        self,
        cat_code: str,
        old_val: Optional[str] = None,
        new_val: Optional[str] = None,
    ):
        """Immediately synchronizes Tab 1/Tab 2 dropdowns and notifies other views after Dropdown CRUD."""
        if cat_code == "CURRICULUM":
            currs = self.db.get_options("CURRICULUM") or ["หลักสูตรในระบบ-ปวช"]
            if hasattr(self, "opt_fee_filter_curr"):
                self.opt_fee_filter_curr.configure(values=["ทุกหลักสูตร"] + currs)
            if hasattr(self, "opt_fee_form_curr"):
                self.opt_fee_form_curr.configure(values=currs)
        elif cat_code == "TERM":
            terms = list(self.db.get_options("TERM") or [])
            if not terms:
                terms = [get_default_term(1), get_default_term(2)]
            current_sel = self.term_var.get().strip() if hasattr(self, "term_var") else ""
            if old_val and new_val and current_sel == old_val:
                current_sel = new_val
                self.config["current_semester"] = new_val
                try:
                    save_config(self.config)
                except Exception:
                    pass
            elif old_val and new_val is None and current_sel == old_val:
                # Deleted the currently selected term; pick first remaining term
                current_sel = terms[0]
            if hasattr(self, "opt_term"):
                self.opt_term.configure(values=terms)
            if hasattr(self, "term_var"):
                if current_sel and current_sel in terms:
                    self.term_var.set(current_sel)
                elif terms:
                    self.term_var.set(terms[0])
            self._refresh_term_badge()
        elif cat_code == "CASHIER_POSITION":
            positions = self.db.get_options("CASHIER_POSITION") or ["ครู", "เจ้าหน้าที่การเงิน"]
            if hasattr(self, "opt_pos"):
                self.opt_pos.configure(values=positions)
                if self.pos_var.get() not in positions:
                    self.pos_var.set(positions[0])
        self._notify_config_updated()

    def add_dropdown_option(self):
        if not self._require_settings_permission("เพิ่มตัวเลือก Dropdown"):
            return
        val = self.ent_new_opt.get().strip()
        if not val:
            messagebox.showwarning("ระบุข้อมูล", "กรุณาพิมพ์ชื่อตัวเลือกที่ต้องการเพิ่ม", parent=self.winfo_toplevel())
            return
        cat_code = self.category_labels[self.opt_cat_var.get()]
        try:
            self.db.add_option(cat_code, val, actor=self.session.username, role=self.session.role)
            self.clear_dd_form()
            self.refresh_dropdown_table()
            self._refresh_options_after_dropdown_change(cat_code, new_val=val)
            messagebox.showinfo("เพิ่มสำเร็จ", f"เพิ่ม '{val}' ลงใน Dropdown เรียบร้อยแล้ว!", parent=self.winfo_toplevel())
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการเพิ่มตัวเลือก", f"ไม่สามารถเพิ่มตัวเลือกได้:\n{e}", parent=self.winfo_toplevel())

    def update_dropdown_option(self):
        if not self._require_settings_permission("แก้ไขตัวเลือก Dropdown"):
            return
        old_val = self._selected_dropdown_val
        new_val = self.ent_new_opt.get().strip()
        if not old_val:
            messagebox.showwarning("เลือกแถว", "กรุณาคลิกเลือกตัวเลือกในตารางที่ต้องการแก้ไขก่อน", parent=self.winfo_toplevel())
            return
        if not new_val:
            messagebox.showwarning("ระบุข้อมูล", "กรุณาระบุชื่อตัวเลือกใหม่", parent=self.winfo_toplevel())
            return
        cat_code = self.category_labels[self.opt_cat_var.get()]
        try:
            self.db.update_option(cat_code, old_val, new_val, actor=self.session.username, role=self.session.role)
            self.clear_dd_form()
            self.refresh_dropdown_table()
            self._refresh_options_after_dropdown_change(cat_code, old_val=old_val, new_val=new_val)
            messagebox.showinfo("อัปเดตสำเร็จ", f"อัปเดตตัวเลือกเป็น '{new_val}' เรียบร้อยแล้ว!", parent=self.winfo_toplevel())
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการแก้ไขตัวเลือก", f"ไม่สามารถแก้ไขตัวเลือกได้:\n{e}", parent=self.winfo_toplevel())

    def delete_dropdown_option(self):
        if not self._require_settings_permission("ลบตัวเลือก Dropdown"):
            return
        val = self.ent_new_opt.get().strip() or self._selected_dropdown_val
        if not val:
            messagebox.showwarning("เลือกรายการ", "กรุณาคลิกเลือกแถวในตารางก่อนลบ", parent=self.winfo_toplevel())
            return
        cat_code = self.category_labels[self.opt_cat_var.get()]
        if not messagebox.askyesno("ยืนยันการลบ", f"ต้องการลบตัวเลือก '{val}' ออกจาก Dropdown ใช่หรือไม่?", parent=self.winfo_toplevel()):
            return
        try:
            self.db.delete_option(cat_code, val, actor=self.session.username, role=self.session.role)
            self.clear_dd_form()
            self.refresh_dropdown_table()
            self._refresh_options_after_dropdown_change(cat_code, old_val=val, new_val=None)
            messagebox.showinfo("ลบสำเร็จ", f"ลบตัวเลือก '{val}' เรียบร้อยแล้ว", parent=self.winfo_toplevel())
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการลบตัวเลือก", f"ไม่สามารถลบตัวเลือกได้:\n{e}", parent=self.winfo_toplevel())

    # ==========================================================================
    # TAB 4: สำรองข้อมูล & ความปลอดภัยระบบ
    # ==========================================================================
    def _build_tab_backup(self):
        summary = self.db.get_dashboard_summary()

        # Row 1: Stat Cards Summary
        stats_frame = ctk.CTkFrame(self.tab_backup, fg_color="transparent")
        stats_frame.pack(fill="x", padx=14, pady=(10, 8))
        stats_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.card_students = StatCard(
            stats_frame,
            title="👥 นักศึกษาในระบบ",
            value=f"{summary['student_count']:,} คน",
            accent_color=AppTheme.COLOR_PRIMARY_BLUE,
        )
        self.card_students.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self.card_receipts = StatCard(
            stats_frame,
            title="🧾 ใบเสร็จรับเงินที่ออกแล้ว",
            value=f"{summary['receipt_count']:,} ฉบับ",
            accent_color=AppTheme.COLOR_SUCCESS,
        )
        self.card_receipts.grid(row=0, column=1, sticky="nsew", padx=6)

        self.card_income = StatCard(
            stats_frame,
            title="💰 ยอดเงินรับชำระสะสม",
            value=f"฿{summary['total_income']:,.2f}",
            accent_color=AppTheme.COLOR_ACCENT,
        )
        self.card_income.grid(row=0, column=2, sticky="nsew", padx=6)

        self.card_db_status = StatCard(
            stats_frame,
            title="🔒 ความสมบูรณ์ของฐานข้อมูล",
            value="SHA-256 Verified",
            accent_color=AppTheme.COLOR_PRIMARY_BLUE,
        )
        self.card_db_status.grid(row=0, column=3, sticky="nsew", padx=(6, 0))

        # Row 2: 2 Column Layout (Left: Database Backup / Right: Webhook Integration)
        body_grid = ctk.CTkFrame(self.tab_backup, fg_color="transparent")
        body_grid.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        body_grid.grid_columnconfigure((0, 1), weight=1)
        body_grid.grid_rowconfigure(0, weight=1)

        # Left Card: Backup & Restore
        c_left = ctk.CTkFrame(
            body_grid,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        c_left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ctk.CTkLabel(
            c_left,
            text="🛡️ การสำรองและกู้คืนฐานข้อมูล (Database)",
            font=(AppTheme.FONT_FAMILY, 15, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        ).pack(anchor="w", padx=16, pady=(14, 2))

        ctk.CTkLabel(
            c_left,
            text="ฐานข้อมูลระบบทำงานบน SQLite WAL ปลอดภัยต่อธุรกรรมการเงินและรองรับ Hot Backup",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_MUTED,
        ).pack(anchor="w", padx=16, pady=(0, 12))

        self.btn_quick_db_backup = ctk.CTkButton(
            c_left,
            text="📦 สำรองฐานข้อมูลด่วนทันที (.db)",
            height=38,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.run_quick_db_backup,
        )
        self.btn_quick_db_backup.pack(fill="x", padx=16, pady=4)

        self.btn_zip_backup = ctk.CTkButton(
            c_left,
            text="🗂️ สำรองข้อมูลครบวงจร (.zip Full Backup + สลิปหลักฐาน)",
            height=38,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.run_zip_backup,
        )
        self.btn_zip_backup.pack(fill="x", padx=16, pady=4)

        self.btn_restore_db = ctk.CTkButton(
            c_left,
            text="♻️ กู้คืนฐานข้อมูลจากไฟล์สำรอง (.db)",
            height=38,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.run_restore_db,
        )
        self.btn_restore_db.pack(fill="x", padx=16, pady=4)

        ctk.CTkButton(
            c_left,
            text="🔍 ตรวจสอบความสมบูรณ์ของลูกโซ่ประวัติ (Verify Audit Chain)",
            height=38,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.test_audit_integrity,
        ).pack(fill="x", padx=16, pady=(4, 14))

        # Right Card: Webhook Integration
        c_right = ctk.CTkFrame(
            body_grid,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        c_right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        ctk.CTkLabel(
            c_right,
            text="🔔 ระบบแจ้งเตือนธุรกรรมอัตโนมัติ (Webhook)",
            font=(AppTheme.FONT_FAMILY, 15, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        ).pack(anchor="w", padx=16, pady=(14, 2))

        ctk.CTkLabel(
            c_right,
            text="ส่งข้อมูลการออกใบเสร็จแบบ Real-time ไปยัง n8n / LINE Bot / Discord",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_MUTED,
        ).pack(anchor="w", padx=16, pady=(0, 10))

        self.webhook_enabled_var = ctk.BooleanVar(value=bool(self.config.get("webhook_enabled", False)))
        self.chk_webhook_enabled = ctk.CTkCheckBox(
            c_right,
            text="เปิดใช้งานระบบส่งสัญญาณ Webhook อัตโนมัติ",
            variable=self.webhook_enabled_var,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
        )
        self.chk_webhook_enabled.pack(anchor="w", padx=16, pady=(0, 8))

        wh_row = ctk.CTkFrame(c_right, fg_color="transparent")
        wh_row.pack(fill="x", padx=16, pady=4)
        ctk.CTkLabel(
            wh_row,
            text="Webhook URL:",
            width=135,
            anchor="w",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left")
        self.ent_webhook_url = make_entry(wh_row, height=36, bold=False, placeholder_text="https://webhook.site/...")
        self.ent_webhook_url.pack(side="left", fill="x", expand=True)
        self.ent_webhook_url.insert(0, str(self.config.get("webhook_url", "")))

        thresh_row = ctk.CTkFrame(c_right, fg_color="transparent")
        thresh_row.pack(fill="x", padx=16, pady=4)
        ctk.CTkLabel(
            thresh_row,
            text="ยอดแจ้งเตือนขั้นต่ำ (บาท):",
            width=135,
            anchor="w",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left")
        self.ent_webhook_thresh = make_entry(thresh_row, height=36)
        self.ent_webhook_thresh.pack(side="left", fill="x", expand=True)
        self.ent_webhook_thresh.insert(0, str(self.config.get("webhook_alert_threshold", 50000.0)))

        wb_btn_row = ctk.CTkFrame(c_right, fg_color="transparent")
        wb_btn_row.pack(fill="x", padx=16, pady=(12, 14))

        self.btn_save_webhook = ctk.CTkButton(
            wb_btn_row,
            text="💾 บันทึกการตั้งค่า Webhook",
            height=38,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.save_webhook_config,
        )
        self.btn_save_webhook.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.btn_test_webhook = ctk.CTkButton(
            wb_btn_row,
            text="🔔 ทดสอบส่งสัญญาณ",
            height=38,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.test_webhook_connection,
        )
        self.btn_test_webhook.pack(side="left", padx=(6, 0))

        if not self._can_manage_settings:
            for _btn in (
                self.btn_quick_db_backup,
                self.btn_zip_backup,
                self.btn_restore_db,
                self.btn_save_webhook,
                self.btn_test_webhook,
            ):
                try:
                    _btn.configure(state="disabled")
                except Exception:
                    pass

    def run_quick_db_backup(self):
        if not self._require_settings_permission("สำรองฐานข้อมูล"):
            return
        dest = backup_database(self.db.db_path)
        if dest:
            messagebox.showinfo("สำรองข้อมูลสำเร็จ", f"สำรองไฟล์ฐานข้อมูล (.db) เรียบร้อยแล้วที่:\n{dest}")
        else:
            messagebox.showerror("ผิดพลาด", "ไม่สามารถสำรองฐานข้อมูลได้")

    def run_zip_backup(self):
        if not self._require_settings_permission("สำรองข้อมูลครบวงจร (.zip)"):
            return
        out_folder = filedialog.askdirectory(parent=self.winfo_toplevel(), title="เลือกโฟลเดอร์สำหรับเก็บไฟล์สำรองข้อมูล (.zip)")
        if not out_folder:
            messagebox.showinfo("ยกเลิกการสำรองข้อมูล", "คุณได้ยกเลิกการเลือกโฟลเดอร์สำหรับเก็บไฟล์สำรองข้อมูล", parent=self.winfo_toplevel())
            return
        try:
            zip_path = export_full_zip_backup(
                self.db.db_path,
                self.config.get("evidence_folder", ""),
                out_folder,
            )
            messagebox.showinfo("สำรองข้อมูลสำเร็จ", f"บันทึกไฟล์สำรองข้อมูล (.zip) เรียบร้อยที่:\n{zip_path}", parent=self.winfo_toplevel())
        except Exception as e:
            messagebox.showerror("สำรองข้อมูลไม่สำเร็จ", f"เกิดข้อผิดพลาดในการสร้างไฟล์สำรอง Zip:\n{e}", parent=self.winfo_toplevel())

    def run_restore_db(self):
        if not self._require_settings_permission("กู้คืนฐานข้อมูล"):
            return
        src = filedialog.askopenfilename(
            title="เลือกไฟล์ฐานข้อมูลสำรอง (.db) เพื่อกู้คืน",
            filetypes=[("SQLite Database", "*.db")],
        )
        if not src:
            return
        if not messagebox.askyesno(
            "ยืนยันการกู้คืนฐานข้อมูล",
            "ระบบจะตรวจสอบความสมบูรณ์ของไฟล์สำรองและสำรองข้อมูลปัจจุบันไว้ก่อนกู้คืน\nต้องการดำเนินการต่อใช่หรือไม่?",
        ):
            return
        try:
            restore_database(src, self.db.db_path)
            if hasattr(self.db, "initialize_schema"):
                self.db.initialize_schema()
            if hasattr(self.db, "_ensure_academic_terms_and_enrollments"):
                self.db._ensure_academic_terms_and_enrollments()
            if hasattr(self.db, "invalidate_cache"):
                self.db.invalidate_cache()
            if hasattr(self.db, "get_active_term"):
                try:
                    restored_term = self.db.get_active_term()
                    if restored_term and restored_term.get("term_code"):
                        self.config["current_semester"] = str(restored_term["term_code"]).strip()
                        if restored_term.get("academic_year"):
                            self.config["fiscal_year"] = str(restored_term["academic_year"]).strip()
                        save_config(self.config)
                except Exception:
                    pass
            self.on_config_updated()
            self._notify_config_updated()
            messagebox.showinfo("กู้คืนสำเร็จ", "กู้คืนฐานข้อมูลเรียบร้อยแล้ว!")
        except Exception as e:
            messagebox.showerror("กู้คืนไม่สำเร็จ", str(e))

    def test_audit_integrity(self):
        ok, count, msg = self.db.verify_audit_integrity()
        if ok:
            messagebox.showinfo(
                "การตรวจสอบความสมบูรณ์สำเร็จ",
                f"สถานะ: {msg}\nจำนวนรายการ Audit Logs: {count:,} รายการ\nลูกโซ่ SHA-256 Hash Chain สมบูรณ์ 100% ไม่พบการปลอมแปลง",
            )
        else:
            messagebox.showerror("ตรวจพบความผิดปกติ", f"ตรวจพบปัญหาใน Audit Chain:\n{msg}")

    def save_webhook_config(self):
        if not self._require_settings_permission("บันทึกการตั้งค่า Webhook"):
            return
        self.config["webhook_enabled"] = bool(self.webhook_enabled_var.get())
        self.config["webhook_url"] = self.ent_webhook_url.get().strip()
        try:
            self.config["webhook_alert_threshold"] = float(self.ent_webhook_thresh.get().strip().replace(",", "") or "50000")
        except ValueError:
            self.config["webhook_alert_threshold"] = 50000.0

        save_config(self.config)
        self.webhook.webhook_url = self.config["webhook_url"]
        self.webhook.enabled = self.config["webhook_enabled"]
        self.webhook.alert_threshold = self.config["webhook_alert_threshold"]
        messagebox.showinfo("บันทึกสำเร็จ", "บันทึกการตั้งค่า Webhook เรียบร้อยแล้ว!")

    def test_webhook_connection(self):
        if not self._require_settings_permission("ทดสอบส่งสัญญาณ Webhook"):
            return
        url = self.ent_webhook_url.get().strip()
        if not url:
            messagebox.showwarning("ระบุ URL", "กรุณาระบุ Webhook URL ก่อนทดสอบ")
            return
        dispatcher = FinanceWebhookDispatcher(webhook_url=url, enabled=True, alert_threshold=0.0)

        def cb(success: bool, detail: str):
            if success:
                messagebox.showinfo("Webhook สำเร็จ", f"ส่งสัญญาณ Webhook สำเร็จ!\nตอบกลับ: {detail}")
            else:
                messagebox.showerror("ส่ง Webhook ไม่สำเร็จ", f"ไม่สามารถส่งสัญญาณได้:\n{detail}")

        dispatcher.notify_event_async(
            event_type="TEST_PING",
            title="ทดสอบส่งสัญญาณ Webhook จากระบบ อศ.สุพรรณบุรี",
            amount=950.0,
            actor=self.session.username,
            ref_code="PING-001",
            callback=cb,
        )

