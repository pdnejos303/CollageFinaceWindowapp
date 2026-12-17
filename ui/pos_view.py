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
# VIEW 1: SMART RECEIPT POS (หน้า 1: ออกใบเสร็จรับเงิน - โทนสีสุภาพ เป็นมืออาชีพ)
# ==============================================================================
class SmartReceiptPOSView(ConfigNotifyMixin, ctk.CTkFrame):
    """
    Dual-Mode POS Receipt Issuing View matching official college specifications (EX 91693_0.jpg & EXofBill):
    - Mode 1: ออกใบเสร็จรายคน (เดี่ยว) — กรอกข้อมูล + ติ๊กเลือกหลายรายการค่าธรรมเนียมได้ในครั้งเดียว
    - Mode 2: ออกใบเสร็จทั้งห้อง (ยกห้อง Dynamic) — เลือกทั้งห้องและปรับค่าธรรมเนียมเฉพาะบุคคลได้
    """

    def __init__(
        self,
        parent,
        db: DatabaseManager,
        session: UserSession,
        config: Dict[str, Any],
        webhook: FinanceWebhookDispatcher,
        on_navigate: Optional[Callable[[str], None]] = None,
        on_open_in_gallery: Optional[Callable[..., Any]] = None,
        on_config_updated: Optional[Callable[[], None]] = None,
    ):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.session = session
        self.config = config
        self.webhook = webhook
        self.on_navigate = on_navigate
        self.on_open_in_gallery = on_open_in_gallery
        self._on_config_updated_callback = on_config_updated
        self._last_issued_receipt_no: Optional[str] = None
        self._last_issued_image_path: Optional[str] = None

        self.students: List[Dict[str, Any]] = []
        self.student_map: Dict[str, Dict[str, Any]] = {}
        self.cart_items: List[Dict[str, Any]] = []
        self.current_catalog: List[Dict[str, Any]] = []
        self.catalog_map: Dict[str, Dict[str, Any]] = {}
        self._fee_check_vars: Dict[str, ctk.BooleanVar] = {}
        self._fee_qty_vars: Dict[str, ctk.StringVar] = {}
        self._fee_price_vars: Dict[str, ctk.StringVar] = {}
        self._fee_picker_items: Dict[str, Dict[str, Any]] = {}
        self.active_mode = "normal"

        self.STUDENT_DROPDOWN_LIMIT = 200
        self._stu_search_job: Optional[str] = None
        self._batch_search_job: Optional[str] = None

        # Master & Dynamic Classroom State ("เลือกทั้งห้องได้ + dynamic เผื่อบางคนไม่เหมือนเพื่อน")
        self.batch_students_data: List[Dict[str, Any]] = []
        self.batch_check_vars: Dict[str, ctk.BooleanVar] = {}
        self.batch_custom_overrides: Dict[str, Dict[str, Any]] = {}
        self.batch_base_items: List[Dict[str, Any]] = get_default_vc_fee_preset()

        # Load master options
        self.curricula = self.db.get_options("CURRICULUM") or ["หลักสูตรในระบบ-ปวช"]
        self.faculties = self.db.get_options("FACULTY") or ["บริหารธุรกิจ / พาณิชยกรรม"]
        self.departments = self.db.get_options("DEPARTMENT") or ["การบัญชี"]
        self.class_levels = ["ทั้งหมด"] + (self.db.get_options("CLASS_LEVEL") or ["ปวช.1/1"])
        self.terms, _active_term_init = _get_term_options_with_active(self.db, self.config)
        cls_options = [c for c in self.class_levels if c != "ทั้งหมด"] or ["ปวช.1/1"]

        # ------------------------------------------------------------------
        # TOP HEADER: Title + 2-Mode Switcher (1.ออกใบเสร็จเดี่ยว  2.ออกใบเสร็จทั้งห้อง)
        # ------------------------------------------------------------------
        top_header = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        top_header.pack(side="top", fill="x", pady=(0, 14))
        self._top_header = top_header

        # Post-issue quick jump banner (shown after issuing a single or batch receipt)
        self.last_receipt_banner = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color="#ECFDF5",
            border_width=1,
            border_color="#A7F3D0",
        )
        banner_in = ctk.CTkFrame(self.last_receipt_banner, fg_color="transparent")
        banner_in.pack(fill="x", padx=14, pady=8)

        self.lbl_last_issued = ctk.CTkLabel(
            banner_in,
            text="",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color="#065F46",
            anchor="w",
        )
        self.lbl_last_issued.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.btn_open_last_gallery = ctk.CTkButton(
            banner_in,
            text="🖼️ เปิดดูในคลังภาพใบเสร็จ",
            width=180,
            height=30,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SUCCESS,
            hover_color=AppTheme.COLOR_SUCCESS_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.open_last_receipt_in_gallery,
        )
        self.btn_open_last_gallery.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            banner_in,
            text="✕",
            width=28,
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="transparent",
            hover_color="#D1FAE5",
            text_color="#047857",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self._hide_last_issued_banner,
        ).pack(side="left")

        th_in = ctk.CTkFrame(top_header, fg_color="transparent")
        th_in.pack(fill="x", padx=20, pady=12)
        th_in.grid_columnconfigure(0, weight=1)
        th_in.grid_columnconfigure(1, weight=0)

        t_box = ctk.CTkFrame(th_in, fg_color="transparent")
        t_box.grid(row=0, column=0, sticky="w", pady=2)

        ctk.CTkLabel(
            t_box,
            text="ออกใบเสร็จรับเงินค่าเทอม",
            font=AppTheme.FONT_TITLE,
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        ).pack(anchor="w")

        self.lbl_pos_subtitle = ctk.CTkLabel(
            t_box,
            text=f"{self.config.get('college_name', 'วิทยาลัยอาชีวศึกษาสุพรรณบุรี')} • ระบบออกใบเสร็จรับเงินค่าเทอมมาตรฐาน",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_MUTED,
            anchor="w",
        )
        self.lbl_pos_subtitle.pack(anchor="w")

        mode_box = ctk.CTkFrame(th_in, fg_color="transparent")
        mode_box.grid(row=0, column=1, sticky="e", pady=2)
        self.mode_switcher = mode_box

        self.btn_tab_normal = ctk.CTkButton(
            mode_box,
            text="ออกใบเสร็จเดี่ยว (รายคน)",
            width=165,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=lambda: self.set_mode("normal"),
        )
        self.btn_tab_normal.pack(side="left", padx=(0, 8))

        self.btn_tab_batch = ctk.CTkButton(
            mode_box,
            text="ออกใบเสร็จทั้งห้อง",
            width=155,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=lambda: self.set_mode("batch"),
        )
        self.btn_tab_batch.pack(side="left")

        # ------------------------------------------------------------------
        # MAIN BODY CONTAINER (Holds Normal Panel & Batch Panel)
        # ------------------------------------------------------------------
        self.body_container = ctk.CTkFrame(self, fg_color="transparent")
        self.body_container.pack(fill="both", expand=True)
        self.body_container.grid_rowconfigure(0, weight=1)
        self.body_container.grid_columnconfigure(0, weight=1)

        self.panel_normal = ctk.CTkFrame(self.body_container, fg_color="transparent")
        self.panel_batch = ctk.CTkFrame(self.body_container, fg_color="transparent")

        # ==================================================================
        # 1. NORMAL MODE PANEL (ส่วนปกติ: จัดเรียงเป็นสัดส่วน ด้านล่างเป็นตารางรายละเอียด)
        # ==================================================================
        # 1.1 แถบสรุปยอดและปุ่มสั่งการด้านล่างสุด (Packed Bottom First เพื่อให้อยู่ล่างสุดเสมอ)
        bottom_bar = ctk.CTkFrame(
            self.panel_normal,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER_STRONG,
        )
        bottom_bar.pack(side="bottom", fill="x", pady=(10, 0))

        btm_inner = ctk.CTkFrame(bottom_bar, fg_color="transparent")
        btm_inner.pack(fill="x", padx=18, pady=10)

        tot_box = ctk.CTkFrame(btm_inner, fg_color="transparent")
        tot_box.pack(side="left", fill="x", expand=True)

        self.lbl_net_total = ctk.CTkLabel(
            tot_box,
            text="ยอดรวมสุทธิ: ฿0.00 บาท",
            font=(AppTheme.FONT_FAMILY, 21, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
            anchor="w",
        )
        self.lbl_net_total.pack(anchor="w")

        self.lbl_baht_text = ctk.CTkLabel(
            tot_box,
            text="ตัวอักษร: (ศูนย์บาทถ้วน)",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_MUTED,
            anchor="w",
        )
        self.lbl_baht_text.pack(anchor="w")

        btn_box = ctk.CTkFrame(btm_inner, fg_color="transparent")
        btn_box.pack(side="right")

        self.pay_method_var = ctk.StringVar(value=self.config.get("payment_method", "เงินสด (Cash)"))
        make_dropdown(
            btn_box,
            values=["เงินสด (Cash)", "สแกน QR PromptPay", "โอนเข้าบัญชีวิทยาลัย"],
            variable=self.pay_method_var,
            width=155,
            height=AppTheme.CTRL_H_MD,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_box,
            text="ลบแถวที่เลือก",
            width=105,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.remove_selected_item,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_box,
            text="ล้างฟอร์ม",
            width=85,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_MUTED,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.reset_pos_form,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_box,
            text="บันทึกข้อมูล",
            width=115,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.save_receipt_only,
        ).pack(side="left", padx=(0, 6))

        self.btn_export_folder_normal = ctk.CTkButton(
            btn_box,
            text=format_export_folder_button_text(self.config),
            width=155,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self._pick_export_folder,
        )
        self.btn_export_folder_normal.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_box,
            text="บันทึก & พิมพ์ใบเสร็จ (.pdf)",
            width=210,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.issue_receipt_and_export,
        ).pack(side="left")

        # ==================================================================
        # 1.2 พื้นที่ Scrollable Body (เลื่อนขึ้น-ลงอิสระเหมือน Landing Page)
        # ==================================================================
        self.scroll_normal = ctk.CTkScrollableFrame(self.panel_normal, fg_color="transparent")
        self.scroll_normal.pack(side="top", fill="both", expand=True)
        self.pos_form = self.scroll_normal

        # การ์ดข้อมูลหัวใบเสร็จรับเงิน (ส่วนที่ 1 - ด้านบน)
        head_card = ctk.CTkFrame(
            self.scroll_normal,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        head_card.pack(side="top", fill="x", pady=(0, 10))

        # Title + Template Style Selector (moved out of bottom bar for cleaner action bar)
        h_header_box = ctk.CTkFrame(head_card, fg_color="transparent")
        h_header_box.pack(fill="x", padx=20, pady=(14, 8))

        ctk.CTkLabel(
            h_header_box,
            text="ส่วนที่ 1 : ข้อมูลหัวใบเสร็จรับเงิน",
            font=AppTheme.FONT_SECTION,
            text_color=AppTheme.COLOR_ACCENT,
            anchor="w",
        ).pack(side="left")

        self.tpl_style_var = ctk.StringVar(value=_style_label_from_code(self.config.get("bill_template_style", "CLASSIC")))
        make_dropdown(
            h_header_box,
            values=TEMPLATE_STYLE_OPTIONS,
            variable=self.tpl_style_var,
            width=210,
            height=AppTheme.CTRL_H_SM,
            font_size=12,
            bold=False,
            command=self._on_change_template_style,
        ).pack(side="right")

        ctk.CTkLabel(
            h_header_box,
            text="รูปแบบใบเสร็จ:",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="right", padx=(0, 6))

        # Quick Search Toolbar (แถบค้นหาเรียบ ไร้กรอบซ้อน เว้นระยะเหมาะสม)
        search_toolbar = ctk.CTkFrame(head_card, fg_color="transparent")
        search_toolbar.pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkLabel(
            search_toolbar,
            text="ค้นหานักศึกษา:",
            font=AppTheme.FONT_LABEL,
            text_color=AppTheme.COLOR_TEXT,
        ).pack(side="left", padx=(0, 8))

        self.filter_class_var = ctk.StringVar(value="ทั้งหมด")
        self.opt_filter_class = make_dropdown(
            search_toolbar,
            values=self.class_levels,
            variable=self.filter_class_var,
            width=115,
            height=AppTheme.CTRL_H_SM,
            font_size=12,
            bold=False,
            command=lambda _v: self.refresh_student_list(),
        )
        self.opt_filter_class.pack(side="left", padx=(0, 8))

        self.entry_stu_search = make_entry(
            search_toolbar,
            width=165,
            height=AppTheme.CTRL_H_SM,
            font_size=12,
            bold=False,
            placeholder_text="พิมพ์รหัส หรือ ชื่อ...",
        )
        self.entry_stu_search.pack(side="left", padx=(0, 8))
        self.entry_stu_search.bind("<KeyRelease>", self._schedule_student_search)

        self.stu_var = ctk.StringVar(value="")
        self.opt_student = make_dropdown(
            search_toolbar,
            values=["-"],
            variable=self.stu_var,
            width=260,
            height=AppTheme.CTRL_H_SM,
            font_size=12,
            bold=False,
            command=self.on_select_student,
            on_search=self._search_students_dropdown,
        )
        self.opt_student.pack(side="left", fill="x", expand=True)

        # ------------------------------------------------------------------
        # Header Fields Grid (เลย์เอาต์ตาราง 4 คอลัมน์สมมาตร ช่องกรอกสัดส่วนพอดี เป็นระเบียบ)
        # ------------------------------------------------------------------
        tbl_head = ctk.CTkFrame(head_card, fg_color="transparent")
        tbl_head.pack(fill="x", padx=18, pady=(2, 12))

        tbl_head.grid_columnconfigure(0, weight=0, minsize=145)
        tbl_head.grid_columnconfigure(1, weight=1, uniform="pos_grid")
        tbl_head.grid_columnconfigure(2, weight=0, minsize=145)
        tbl_head.grid_columnconfigure(3, weight=1, uniform="pos_grid")

        # Row 0: เลขที่ใบเสร็จรับเงิน  |  วันที่ออกใบเสร็จ
        ctk.CTkLabel(
            tbl_head,
            text="เลขที่ใบเสร็จรับเงิน:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=(0, 8), pady=5)

        f_rcp = ctk.CTkFrame(tbl_head, fg_color="transparent")
        f_rcp.grid(row=0, column=1, sticky="w", padx=(0, 16), pady=5)

        self.entry_rcp_no = make_entry(
            f_rcp,
            width=210,
            height=32,
            font_size=13,
            bold=True,
            placeholder_text="เลขที่ใบเสร็จ (เช่น 700605433)",
        )
        self.entry_rcp_no.pack(side="left", padx=(0, 6))
        self.entry_rcp_no.bind("<FocusOut>", self._on_receipt_no_focusout)

        self.btn_rcp_cfg = ctk.CTkButton(
            f_rcp,
            text="⚙️ กำหนด",
            width=72,
            height=32,
            corner_radius=AppTheme.RADIUS_BTN,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            command=self.open_receipt_no_config_modal,
        )
        self.btn_rcp_cfg.pack(side="left")

        ctk.CTkLabel(
            tbl_head,
            text="วันที่ออกใบเสร็จ:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            anchor="w",
        ).grid(row=0, column=2, sticky="w", padx=(0, 8), pady=5)

        self.entry_date = make_entry(tbl_head, width=160, height=32, font_size=13, bold=False)
        self.entry_date.grid(row=0, column=3, sticky="w", pady=5)
        self.entry_date.insert(0, format_thai_date_short())

        # Row 1: รหัสประจำตัวนักศึกษา  |  ได้รับเงินจาก (ชื่อ-สกุล)
        ctk.CTkLabel(
            tbl_head,
            text="รหัสประจำตัวนักศึกษา:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            anchor="w",
        ).grid(row=1, column=0, sticky="w", padx=(0, 8), pady=5)

        f_code = ctk.CTkFrame(tbl_head, fg_color="transparent")
        f_code.grid(row=1, column=1, sticky="w", padx=(0, 16), pady=5)

        self.entry_stu_code = make_entry(f_code, width=140, height=32, font_size=13, bold=True)
        self.entry_stu_code.pack(side="left", padx=(0, 6))
        self.entry_stu_code.bind("<Return>", self._lookup_student_by_code_entry)
        self.entry_stu_code.bind("<FocusOut>", self._lookup_student_by_code_entry)

        ctk.CTkButton(
            f_code,
            text="🔍 ดึงข้อมูล",
            width=80,
            height=32,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self._lookup_student_by_code_entry,
        ).pack(side="left")

        ctk.CTkLabel(
            tbl_head,
            text="ได้รับเงินจาก (ชื่อ-สกุล):",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            anchor="w",
        ).grid(row=1, column=2, sticky="w", padx=(0, 8), pady=5)

        self.entry_stu_name = make_entry(
            tbl_head,
            height=32,
            font_size=13,
            bold=True,
            placeholder_text="กรอกชื่อ-สกุลผู้ชำระเงิน หรือพิมพ์รหัสเพื่อค้นหา...",
        )
        self.entry_stu_name.grid(row=1, column=3, sticky="ew", pady=5)

        # Row 2: ภาค/ปีการศึกษา  |  คณะ
        ctk.CTkLabel(
            tbl_head,
            text="ภาค/ปีการศึกษา:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            anchor="w",
        ).grid(row=2, column=0, sticky="w", padx=(0, 8), pady=5)

        self.term_var = ctk.StringVar(value=self.config.get("current_semester", self.terms[0]))
        self.opt_term = make_dropdown(
            tbl_head,
            values=self.terms,
            variable=self.term_var,
            width=160,
            height=32,
            font_size=13,
        )
        self.opt_term.grid(row=2, column=1, sticky="w", padx=(0, 16), pady=5)

        ctk.CTkLabel(
            tbl_head,
            text="คณะ:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            anchor="w",
        ).grid(row=2, column=2, sticky="w", padx=(0, 8), pady=5)

        self.fac_var = ctk.StringVar(value=self.faculties[0])
        self.opt_faculty = make_dropdown(
            tbl_head,
            values=self.faculties,
            variable=self.fac_var,
            height=32,
            font_size=13,
            bold=False,
        )
        self.opt_faculty.grid(row=2, column=3, sticky="ew", pady=5)

        # Row 3: ชั้นปี / ห้อง  |  แผนกวิชา / สาขา
        ctk.CTkLabel(
            tbl_head,
            text="ชั้นปี / ห้องเรียน:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            anchor="w",
        ).grid(row=3, column=0, sticky="w", padx=(0, 8), pady=5)

        cls_options = [c for c in self.class_levels if c != "ทั้งหมด"] or ["ปวช.1/1"]
        self.cls_var = ctk.StringVar(value=cls_options[0])
        self.opt_cls = make_dropdown(
            tbl_head,
            values=cls_options,
            variable=self.cls_var,
            width=160,
            height=32,
            font_size=13,
            bold=False,
        )
        self.opt_cls.grid(row=3, column=1, sticky="w", padx=(0, 16), pady=5)

        ctk.CTkLabel(
            tbl_head,
            text="แผนกวิชา / สาขา:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            anchor="w",
        ).grid(row=3, column=2, sticky="w", padx=(0, 8), pady=5)

        self.dept_var = ctk.StringVar(value=self.departments[0])
        self.opt_dept = make_dropdown(
            tbl_head,
            values=self.departments,
            variable=self.dept_var,
            height=32,
            font_size=13,
            bold=False,
        )
        self.opt_dept.grid(row=3, column=3, sticky="ew", pady=5)

        # ==================================================================
        # 1.3 การ์ดเพิ่มรายการค่าธรรมเนียม (ส่วนที่ 2 - ชุดสำเร็จรูป + ติ๊กหลายรายการ + กำหนดเอง)
        # ==================================================================
        item_card = ctk.CTkFrame(
            self.scroll_normal,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        item_card.pack(side="top", fill="x", pady=(0, 8))
        self.part2_fee_card = item_card

        i_header_box = ctk.CTkFrame(item_card, fg_color="transparent")
        i_header_box.pack(fill="x", padx=18, pady=(10, 6))

        ctk.CTkLabel(
            i_header_box,
            text="ส่วนที่ 2 : เลือกและเพิ่มรายการค่าธรรมเนียมลงใบเสร็จ",
            font=AppTheme.FONT_SECTION,
            text_color=AppTheme.COLOR_ACCENT,
            anchor="w",
        ).pack(side="left")

        p_quick = ctk.CTkFrame(i_header_box, fg_color="transparent")
        p_quick.pack(side="right")

        self.btn_pull_student_credits = ctk.CTkButton(
            p_quick,
            text="📚 ดึงค่าหน่วยกิตจากรายวิชาที่ลง",
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#EEF2FF",
            hover_color="#E0E7FF",
            border_width=1,
            border_color="#C7D2FE",
            text_color="#3730A3",
            font=(AppTheme.FONT_FAMILY, 11, "bold"),
            command=self.add_credit_fees_from_registered_courses,
        )
        self.btn_pull_student_credits.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            p_quick,
            text="⚙️ ตั้งค่าราคา/หน่วยกิต",
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 11, "bold"),
            command=self._go_to_fee_settings,
        ).pack(side="left")

        # ------------------------------------------------------------------
        # 0. แถบชุดรายการสำเร็จรูปที่แก้ไขได้ (Editable 1-Click Fee Presets Bar)
        # ------------------------------------------------------------------
        preset_strip = ctk.CTkFrame(
            item_card,
            fg_color="#F8FAFC",
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        preset_strip.pack(fill="x", padx=18, pady=(0, 8))

        p_strip_in = ctk.CTkFrame(preset_strip, fg_color="transparent")
        p_strip_in.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(
            p_strip_in,
            text="⚡ ชุดสำเร็จรูป:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        ).pack(side="left", padx=(0, 8))

        self.preset_buttons_bar = ctk.CTkFrame(p_strip_in, fg_color="transparent")
        self.preset_buttons_bar.pack(side="left", fill="x", expand=True)

        self.btn_save_cart_as_preset = ctk.CTkButton(
            p_strip_in,
            text="💾 บันทึกตารางเป็นชุดใหม่",
            width=155,
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#ECFDF5",
            hover_color="#D1FAE5",
            border_width=1,
            border_color="#A7F3D0",
            text_color="#047857",
            font=(AppTheme.FONT_FAMILY, 11, "bold"),
            command=self.save_current_cart_as_preset,
        )
        self.btn_save_cart_as_preset.pack(side="right", padx=(6, 0))

        self.btn_manage_fee_presets = ctk.CTkButton(
            p_strip_in,
            text="✏️ เพิ่ม / แก้ไขชุดสำเร็จรูป",
            width=165,
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 11, "bold"),
            command=self.open_fee_preset_manager_modal,
        )
        self.btn_manage_fee_presets.pack(side="right")

        # ------------------------------------------------------------------
        # A. แผงติ๊กเลือกหลายรายการพร้อมกัน (Quick Multi-Select Fee Checklist)
        # ------------------------------------------------------------------
        picker_top = ctk.CTkFrame(item_card, fg_color="transparent")
        picker_top.pack(fill="x", padx=18, pady=(0, 6))

        ctk.CTkLabel(
            picker_top,
            text="หลักสูตร:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))

        self.curriculum_var = ctk.StringVar(value=self.curricula[0])
        self.opt_curriculum = make_dropdown(
            picker_top,
            values=["ทุกหลักสูตร"] + self.curricula + ["กำหนดเอง / อื่นๆ"],
            variable=self.curriculum_var,
            width=205,
            height=32,
            font_size=12,
            command=self.on_change_curriculum,
        )
        self.opt_curriculum.pack(side="left", padx=(0, 8))

        self.ent_fee_picker_search = make_entry(
            picker_top,
            width=170,
            height=32,
            font_size=12,
            bold=False,
            placeholder_text="🔍 ค้นหารายการค่าธรรมเนียม...",
        )
        self.ent_fee_picker_search.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.ent_fee_picker_search.bind("<KeyRelease>", lambda _e: self._render_fee_checklist())

        ctk.CTkButton(
            picker_top,
            text="☑️ ติ๊กทั้งหมด",
            width=92,
            height=32,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self._select_all_fee_checklist,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            picker_top,
            text="⬜ ล้างติ๊ก",
            width=78,
            height=32,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self._clear_fee_checklist,
        ).pack(side="left", padx=(0, 8))

        self.btn_add_checked_fees = ctk.CTkButton(
            picker_top,
            text="➕ เพิ่มที่ติ๊กทั้งหมด (0 รายการ)",
            width=225,
            height=32,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.add_checked_fees_to_cart,
        )
        self.btn_add_checked_fees.pack(side="left")

        # Checklist Column Header
        chk_hdr = ctk.CTkFrame(item_card, fg_color="#1E293B", corner_radius=0, height=28)
        chk_hdr.pack(fill="x", padx=18, pady=(0, 0))
        chk_hdr.pack_propagate(False)
        ctk.CTkLabel(chk_hdr, text="  ติ๊กเลือกรายการค่าธรรมเนียม (เลือกได้หลายรายการพร้อมกัน)", font=(AppTheme.FONT_FAMILY, 11, "bold"), text_color="#F8FAFC", anchor="w").pack(side="left", fill="x", expand=True, padx=(8, 4))
        ctk.CTkLabel(chk_hdr, text="หน่วยกิต/จำนวน", width=96, font=(AppTheme.FONT_FAMILY, 11, "bold"), text_color="#F8FAFC", anchor="center").pack(side="left", padx=4)
        ctk.CTkLabel(chk_hdr, text="ราคา/หน่วย (บ.)", width=106, font=(AppTheme.FONT_FAMILY, 11, "bold"), text_color="#F8FAFC", anchor="center").pack(side="left", padx=4)
        ctk.CTkLabel(chk_hdr, text="เพิ่มด่วน", width=78, font=(AppTheme.FONT_FAMILY, 11, "bold"), text_color="#F8FAFC", anchor="center").pack(side="left", padx=(4, 14))

        # Scrollable Multi-Select Fee Checklist (auto-sized dynamically so no giant blank gap)
        self.fee_checklist_scroll = ctk.CTkScrollableFrame(
            item_card,
            height=135,
            fg_color="#F8FAFC",
            corner_radius=0,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        self.fee_checklist_scroll.pack(fill="x", padx=18, pady=(0, 8))

        # ------------------------------------------------------------------
        # B. แถบเพิ่มรายการกำหนดเองแบบแถวเดียวกะทัดรัด (Compact Single-Row Custom Entry)
        # ------------------------------------------------------------------
        custom_box = ctk.CTkFrame(
            item_card,
            fg_color="#F8FAFC",
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        custom_box.pack(fill="x", padx=18, pady=(0, 10))

        r_cust = ctk.CTkFrame(custom_box, fg_color="transparent")
        r_cust.pack(fill="x", padx=10, pady=7)

        ctk.CTkLabel(
            r_cust,
            text="✏️ เพิ่มกำหนดเอง:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))

        self.fee_item_var = ctk.StringVar(value="")
        self.opt_fee_item = make_dropdown(
            r_cust,
            values=["-"],
            variable=self.fee_item_var,
            width=180,
            height=30,
            font_size=11,
            bold=False,
            command=self.on_select_fee_item,
        )
        self.opt_fee_item.pack(side="left", padx=(0, 6))

        self.entry_item_name = make_entry(
            r_cust,
            height=30,
            font_size=12,
            bold=True,
            placeholder_text="ชื่อรายการในใบเสร็จ...",
        )
        self.entry_item_name.pack(side="left", fill="x", expand=True, padx=(0, 6))

        ctk.CTkLabel(r_cust, text="จำนวน:", font=(AppTheme.FONT_FAMILY, 11, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(side="left", padx=(0, 3))
        self.entry_qty = make_entry(r_cust, width=60, height=30, font_size=12, bold=True)
        self.entry_qty.pack(side="left", padx=(0, 6))
        self.entry_qty.insert(0, "0")
        self.entry_qty.bind("<KeyRelease>", self._update_line_total_preview)

        ctk.CTkLabel(r_cust, text="ราคา:", font=(AppTheme.FONT_FAMILY, 11, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(side="left", padx=(0, 3))
        self.entry_unit_price = make_entry(r_cust, width=92, height=30, font_size=12, bold=True)
        self.entry_unit_price.pack(side="left", padx=(0, 6))
        self.entry_unit_price.insert(0, "0.00")
        self.entry_unit_price.bind("<KeyRelease>", self._update_line_total_preview)
        self.entry_unit_price.bind("<Return>", lambda _e: self.add_selected_fee_to_cart())

        badge_tot = ctk.CTkFrame(
            r_cust,
            height=30,
            width=92,
            corner_radius=AppTheme.RADIUS,
            fg_color="#EFF6FF",
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
        )
        badge_tot.pack(side="left", padx=(0, 6))
        badge_tot.pack_propagate(False)

        self.lbl_item_total = ctk.CTkLabel(
            badge_tot,
            text="฿0.00",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
            anchor="center",
        )
        self.lbl_item_total.pack(fill="both", expand=True)

        btn_add = ctk.CTkButton(
            r_cust,
            text="➕ เพิ่ม",
            height=30,
            width=82,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.add_selected_fee_to_cart,
        )
        btn_add.pack(side="left")

        # ==================================================================
        # 1.4 ส่วนที่แสดงรายละเอียดใบเสร็จรับเงิน (ตารางรายการค่าธรรมเนียม - ปรับความสูงอัตโนมัติไม่เหลือที่ว่าง)
        # ==================================================================
        table_card = ctk.CTkFrame(
            self.scroll_normal,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        table_card.pack(side="top", fill="x", pady=(0, 6))

        tbl_top = ctk.CTkFrame(table_card, fg_color="transparent")
        tbl_top.pack(fill="x", padx=18, pady=(10, 4))

        ctk.CTkLabel(
            tbl_top,
            text="📋 ส่วนที่ 3 : รายการค่าธรรมเนียมที่เลือกไว้ในใบเสร็จ",
            font=(AppTheme.FONT_FAMILY, 14, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
            anchor="w",
        ).pack(side="left")

        ctk.CTkButton(
            tbl_top,
            text="ล้างรายการทั้งหมด",
            width=112,
            height=26,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_DANGER_BG,
            hover_color="#FEE2E2",
            text_color=AppTheme.COLOR_DANGER,
            font=(AppTheme.FONT_FAMILY, 11, "bold"),
            command=self.clear_cart_items,
        ).pack(side="right", padx=(8, 0))

        self.lbl_cart_count = ctk.CTkLabel(
            tbl_top,
            text="📋 0 รายการ",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        )
        self.lbl_cart_count.pack(side="right")

        cols = [
            ("line_no", "ลำดับ", 70, "center"),
            ("item_name", "รายการค่าธรรมเนียมในใบเสร็จ", 500, "w"),
            ("quantity", "หน่วยกิต/จำนวน", 120, "center"),
            ("unit_price", "หน่วยละ (บาท)", 150, "e"),
            ("line_total", "จำนวนเงิน (บาท)", 170, "e"),
        ]
        self.table = DataTable(table_card, columns=cols, height=3, show_inspector=False)
        self.table.pack(side="top", fill="x", padx=8, pady=(0, 8))

        # ==================================================================
        # 2. DYNAMIC CLASSROOM BATCH PANEL (โหมดออกใบเสร็จทั้งห้อง & ปรับเฉพาะคน)
        # ==================================================================
        self._batch_panel_built = False
        self._batch_roster_data_version: int = -2

        # Start on Normal Mode by default
        self.set_mode("normal")

        # Initial data loading
        self.refresh_next_receipt_no()
        self.refresh_student_list()
        self._refresh_fee_preset_buttons()
        self.on_change_curriculum(self.curricula[0])
        self._last_data_version = getattr(self.db, "data_version", -1)

    def on_config_updated(self):
        """Immediately refreshes dropdown options, active term, receipt numbering, and rosters on config update."""
        self.curricula = self.db.get_options("CURRICULUM") or ["หลักสูตรในระบบ-ปวช"]
        self.faculties = self.db.get_options("FACULTY") or ["บริหารธุรกิจ / พาณิชยกรรม"]
        self.departments = self.db.get_options("DEPARTMENT") or ["การบัญชี"]
        self.class_levels = ["ทั้งหมด"] + (self.db.get_options("CLASS_LEVEL") or ["ปวช.1/1"])
        self.terms, active_term = _get_term_options_with_active(self.db, self.config)
        cls_options = [c for c in self.class_levels if c != "ทั้งหมด"] or ["ปวช.1/1"]

        if hasattr(self, "lbl_pos_subtitle"):
            try:
                self.lbl_pos_subtitle.configure(
                    text=f"{self.config.get('college_name', 'วิทยาลัยอาชีวศึกษาสุพรรณบุรี')} • ระบบออกใบเสร็จรับเงินค่าเทอมมาตรฐาน"
                )
            except Exception:
                pass

        if hasattr(self, "tpl_style_var"):
            self.tpl_style_var.set(_style_label_from_code(self.config.get("bill_template_style", "CLASSIC")))
        if hasattr(self, "pay_method_var"):
            pm = self.config.get("payment_method")
            if pm:
                self.pay_method_var.set(pm)

        if hasattr(self, "opt_term"):
            self.opt_term.configure(values=self.terms)
            self.term_var.set(active_term)
        if hasattr(self, "opt_faculty"):
            self.opt_faculty.configure(values=self.faculties)
            if self.fac_var.get() not in self.faculties:
                self.fac_var.set(self.faculties[0])
        if hasattr(self, "opt_dept"):
            self.opt_dept.configure(values=self.departments)
            if self.dept_var.get() not in self.departments:
                self.dept_var.set(self.departments[0])
        if hasattr(self, "opt_cls"):
            self.opt_cls.configure(values=cls_options)
            if self.cls_var.get() not in cls_options:
                self.cls_var.set(cls_options[0])
        if hasattr(self, "opt_filter_class"):
            self.opt_filter_class.configure(values=self.class_levels)
            if self.filter_class_var.get() not in self.class_levels:
                self.filter_class_var.set("ทั้งหมด")
        if hasattr(self, "opt_curriculum"):
            curr_vals = ["ทุกหลักสูตร"] + self.curricula + ["กำหนดเอง / อื่นๆ"]
            self.opt_curriculum.configure(values=curr_vals)
            if self.curriculum_var.get() not in curr_vals:
                self.curriculum_var.set(self.curricula[0])

        if getattr(self, "_batch_panel_built", False):
            if hasattr(self, "opt_batch_term"):
                self.opt_batch_term.configure(values=self.terms)
                self.batch_term_var.set(active_term)
            if hasattr(self, "opt_batch_room"):
                self.opt_batch_room.configure(values=cls_options)
                if self.batch_room_var.get() not in cls_options:
                    self.batch_room_var.set(cls_options[0])
            if hasattr(self, "opt_batch_dept"):
                dept_vals = ["ทั้งหมด"] + self.departments
                self.opt_batch_dept.configure(values=dept_vals)
                if self.batch_dept_var.get() not in dept_vals:
                    self.batch_dept_var.set("ทั้งหมด")
            if hasattr(self, "batch_pay_method_var"):
                pm = self.config.get("payment_method")
                if pm:
                    self.batch_pay_method_var.set(pm)
            self.refresh_batch_roster()

        self._refresh_export_folder_buttons()
        self.refresh_next_receipt_no()
        self.refresh_student_list()
        self._refresh_fee_preset_buttons()
        curr = self.curriculum_var.get() if hasattr(self, "curriculum_var") else self.curricula[0]
        self.on_change_curriculum(curr)
        self._last_data_version = getattr(self.db, "data_version", -1)

    def on_show(self):
        """Refreshes cached POS data only when underlying database data has changed."""
        self._refresh_export_folder_buttons()
        if getattr(self.db, "data_version", None) == getattr(self, "_last_data_version", -1):
            return
        self.refresh_next_receipt_no()
        self.refresh_student_list()
        self._refresh_fee_preset_buttons()
        curr = self.curriculum_var.get() if hasattr(self, "curriculum_var") else self.curricula[0]
        self.on_change_curriculum(curr)
        if self._batch_panel_built and self.active_mode == "batch":
            self.refresh_batch_roster()
        self._last_data_version = getattr(self.db, "data_version", -1)

    def _show_last_issued_banner(
        self,
        receipt_no: str,
        summary_text: str,
        image_path: Optional[str] = None,
    ):
        """Shows a compact banner allowing instant jump to Receipt Gallery for the latest receipt."""
        clean_no = (receipt_no or "").strip()
        if not clean_no:
            return
        self._last_issued_receipt_no = clean_no
        self._last_issued_image_path = image_path
        self.lbl_last_issued.configure(text=summary_text)
        try:
            if not self.last_receipt_banner.winfo_ismapped():
                self.last_receipt_banner.pack(
                    side="top",
                    fill="x",
                    pady=(0, 10),
                    after=self._top_header,
                )
        except Exception:
            pass

    def _hide_last_issued_banner(self):
        try:
            self.last_receipt_banner.pack_forget()
        except Exception:
            pass

    def open_last_receipt_in_gallery(self) -> bool:
        """Opens the most recently issued receipt directly in the Receipt Gallery view."""
        rcp_no = (self._last_issued_receipt_no or "").strip()
        if not rcp_no:
            return False
        if self.on_open_in_gallery is not None:
            return _invoke_open_in_gallery(
                self.on_open_in_gallery,
                rcp_no,
                file_path=self._last_issued_image_path,
                auto_generate=True,
            )
        img_path = _safe_sync_single_receipt_image(self.db, self.config, rcp_no, overwrite=False)
        if img_path:
            self._last_issued_image_path = img_path
        if self.on_navigate is not None:
            self.on_navigate("gallery")
            return True
        return bool(img_path)

    def set_mode(self, mode: str):
        """Switches between Single Receipt Mode ('normal') and Classroom Batch Mode ('batch')."""
        if mode not in ("normal", "batch"):
            mode = "normal"
        self.active_mode = mode

        for btn, key in [
            (self.btn_tab_normal, "normal"),
            (self.btn_tab_batch, "batch"),
        ]:
            if key == mode:
                btn.configure(
                    fg_color=AppTheme.COLOR_PRIMARY_BLUE,
                    text_color="#FFFFFF",
                    border_width=0,
                )
            else:
                btn.configure(
                    fg_color=AppTheme.COLOR_SECONDARY_BG,
                    border_width=1,
                    border_color=AppTheme.COLOR_SECONDARY_BORDER,
                    text_color=AppTheme.COLOR_SECONDARY_TEXT,
                )

        if mode == "normal":
            if self.panel_normal.winfo_manager() != "grid":
                self.panel_normal.grid(row=0, column=0, sticky="nsew")
            self.panel_normal.tkraise()
        elif mode == "batch":
            was_built = self._batch_panel_built
            if not was_built:
                self._build_batch_panel()
                self._batch_panel_built = True
            if self.panel_batch.winfo_manager() != "grid":
                self.panel_batch.grid(row=0, column=0, sticky="nsew")
            self.panel_batch.tkraise()
            curr_ver = getattr(self.db, "data_version", None)
            if not was_built or curr_ver is None or curr_ver != self._batch_roster_data_version:
                self.refresh_batch_roster()

    # ------------------------------------------------------------------
    # DYNAMIC CLASSROOM BATCH PANEL (เลือกทั้งห้อง + ปรับแต่งเฉพาะบุคคล)
    # ------------------------------------------------------------------
    def _build_batch_panel(self):
        """Builds the dynamic interactive classroom roster for issuing batch receipts with per-student customization."""
        # Top Card: Room Selector & Base Fee Configuration
        b_head_card = ctk.CTkFrame(
            self.panel_batch,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        b_head_card.pack(side="top", fill="x", pady=(0, 6))

        bh_in = ctk.CTkFrame(b_head_card, fg_color="transparent")
        bh_in.pack(fill="x", padx=16, pady=8)

        # Row 1: Dropdown Filters & Actions
        r1 = ctk.CTkFrame(bh_in, fg_color="transparent")
        r1.pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(
            r1,
            text="เลือกระดับชั้น / ห้องเรียน:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        ).pack(side="left", padx=(0, 6))

        cls_opts = [c for c in self.class_levels if c != "ทั้งหมด"] or ["ปวช.1/1"]
        self.batch_room_var = ctk.StringVar(value=cls_opts[0])
        self.opt_batch_room = make_dropdown(
            r1,
            values=cls_opts,
            variable=self.batch_room_var,
            width=150,
            height=36,
            font_size=13,
            command=lambda _v: self.refresh_batch_roster(),
        )
        self.opt_batch_room.pack(side="left", padx=(0, 12))

        ctk.CTkLabel(
            r1,
            text="แผนกวิชา / สาขา:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        ).pack(side="left", padx=(0, 6))

        self.batch_dept_var = ctk.StringVar(value="ทั้งหมด")
        self.opt_batch_dept = make_dropdown(
            r1,
            values=["ทั้งหมด"] + self.departments,
            variable=self.batch_dept_var,
            width=175,
            height=36,
            font_size=13,
            command=lambda _v: self.refresh_batch_roster(),
        )
        self.opt_batch_dept.pack(side="left", padx=(0, 12))

        ctk.CTkLabel(
            r1,
            text="ภาค/ปีการศึกษา:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        ).pack(side="left", padx=(0, 6))

        self.batch_term_var = ctk.StringVar(value=self.config.get("current_semester", self.terms[0]))
        self.opt_batch_term = make_dropdown(
            r1,
            values=self.terms,
            variable=self.batch_term_var,
            width=135,
            height=36,
            font_size=13,
            command=lambda _v: self.refresh_batch_roster(),
        )
        self.opt_batch_term.pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            r1,
            text="🔄 รีเฟรชรายชื่อ",
            width=120,
            height=36,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.refresh_batch_roster,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            r1,
            text="⚙️ ตั้งค่าเทอมมาตรฐานของห้อง",
            width=190,
            height=36,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self._open_batch_fee_preset_modal,
        ).pack(side="right")

        # Row 2: Base fee description & Excel import shortcut
        r2 = ctk.CTkFrame(bh_in, fg_color="transparent")
        r2.pack(fill="x")

        tot_base = sum(float(i["line_total"]) for i in self.batch_base_items)
        self.lbl_batch_base_fee_info = ctk.CTkLabel(
            r2,
            text=f"📌 ค่าเทอมมาตรฐานห้อง: ค่ารักษาภาพแวดล้อม (฿330), เน็ต (฿300), ครูผู้เชี่ยวชาญ (฿500) | รวม ฿{tot_base:,.2f} บาท",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
            anchor="w",
        )
        self.lbl_batch_base_fee_info.pack(side="left")

        ctk.CTkButton(
            r2,
            text="📥 นำเข้าไฟล์ Excel/CSV รายชื่อเด็กแทน",
            width=230,
            height=32,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12),
            command=self.import_and_issue_batch,
        ).pack(side="right")

        # Bottom Bar of Batch Panel (Summary & Issue CTA, Packed Bottom First)
        b_bottom_bar = ctk.CTkFrame(
            self.panel_batch,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER_STRONG,
        )
        b_bottom_bar.pack(side="bottom", fill="x", pady=(6, 0))

        bb_inner = ctk.CTkFrame(b_bottom_bar, fg_color="transparent")
        bb_inner.pack(fill="x", padx=16, pady=8)

        # Left: Totals & Receipts Count Info
        tot_b_box = ctk.CTkFrame(bb_inner, fg_color="transparent")
        tot_b_box.pack(side="left", fill="x", expand=True)

        self.lbl_batch_bottom_total = ctk.CTkLabel(
            tot_b_box,
            text="ยอดรวมทั้งห้องที่เลือก: ฿0.00 บาท",
            font=(AppTheme.FONT_FAMILY, 20, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
            anchor="w",
        )
        self.lbl_batch_bottom_total.pack(anchor="w")

        self.lbl_batch_bottom_baht = ctk.CTkLabel(
            tot_b_box,
            text="ตัวอักษร: (ศูนย์บาทถ้วน)",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_MUTED,
            anchor="w",
        )
        self.lbl_batch_bottom_baht.pack(anchor="w")

        self.lbl_batch_bottom_count = ctk.CTkLabel(
            tot_b_box,
            text="จำนวนใบเสร็จที่จะออก: 0 ฉบับ",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            anchor="w",
        )
        self.lbl_batch_bottom_count.pack(anchor="w")

        # Right: Payment method + Issue Batch Button
        act_b_box = ctk.CTkFrame(bb_inner, fg_color="transparent")
        act_b_box.pack(side="right")

        ctk.CTkLabel(
            act_b_box,
            text="ช่องทางชำระ:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 4))

        self.batch_pay_method_var = ctk.StringVar(value=self.config.get("payment_method", "เงินสด (Cash)"))
        make_dropdown(
            act_b_box,
            values=["เงินสด (Cash)", "สแกน QR PromptPay", "โอนเข้าบัญชีวิทยาลัย"],
            variable=self.batch_pay_method_var,
            width=155,
            height=38,
            font_size=12,
        ).pack(side="left", padx=(0, 10))

        self.btn_export_folder_batch = ctk.CTkButton(
            act_b_box,
            text=format_export_folder_button_text(self.config),
            width=165,
            height=42,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self._pick_export_folder,
        )
        self.btn_export_folder_batch.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            act_b_box,
            text="🖨️ ออกใบเสร็จให้นักศึกษาที่เลือกทั้งหมด ➔ รวม PDF เดียว",
            height=42,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 14, "bold"),
            command=self.execute_batch_roster_issue,
        ).pack(side="left")

        # Middle Toolbar: Quick Selection Tools + Search Filter + Stats Badge
        b_tool_card = ctk.CTkFrame(
            self.panel_batch,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE_ALT,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        b_tool_card.pack(side="top", fill="x", pady=(0, 6))

        bt_in = ctk.CTkFrame(b_tool_card, fg_color="transparent")
        bt_in.pack(fill="x", padx=14, pady=6)

        ctk.CTkButton(
            bt_in,
            text="☑️ เลือกทุกคนในห้อง (Select All)",
            width=180,
            height=34,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.select_all_batch_students,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            bt_in,
            text="⬜ ยกเลิกเลือกทั้งหมด",
            width=135,
            height=34,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.deselect_all_batch_students,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            bt_in,
            text="⚡ คืนค่ามาตรฐานทุกคน",
            width=150,
            height=34,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_MUTED,
            font=(AppTheme.FONT_FAMILY, 12),
            command=self.reset_all_batch_custom_overrides,
        ).pack(side="left", padx=(0, 14))

        self.entry_batch_search = make_entry(
            bt_in,
            width=190,
            height=34,
            font_size=12,
            bold=False,
            placeholder_text="🔍 ค้นหารายชื่อ/รหัสในห้อง...",
        )
        self.entry_batch_search.pack(side="left", padx=(0, 14))
        self.entry_batch_search.bind("<KeyRelease>", self._on_search_batch_roster)

        self.lbl_batch_stats_badge = ctk.CTkLabel(
            bt_in,
            text="👥 นักศึกษาในห้องนี้: 0 คน  |  ☑️ เลือก: 0 คน  |  💰 รวมทั้งสิ้น: ฿0.00 บาท",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
            anchor="e",
        )
        self.lbl_batch_stats_badge.pack(side="right")

        # Roster Area (Fixed Header + Scrollable Student Rows)
        b_roster_area = ctk.CTkFrame(
            self.panel_batch,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        b_roster_area.pack(side="top", fill="both", expand=True)

        # Header Row
        hdr_bar = ctk.CTkFrame(b_roster_area, fg_color="#1E293B", corner_radius=AppTheme.RADIUS, height=36)
        hdr_bar.pack(fill="x", padx=6, pady=(6, 2))
        hdr_bar.pack_propagate(False)

        ctk.CTkLabel(hdr_bar, text="เลือก", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#F8FAFC", width=60).pack(side="left", padx=(10, 0))
        ctk.CTkLabel(hdr_bar, text="ลำดับ", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#F8FAFC", width=50).pack(side="left")
        ctk.CTkLabel(hdr_bar, text="รหัสประจำตัว", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#F8FAFC", width=120, anchor="w").pack(side="left", padx=4)
        ctk.CTkLabel(hdr_bar, text="ชื่อ-สกุล นักศึกษา", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#F8FAFC", width=220, anchor="w").pack(side="left", padx=4)
        ctk.CTkLabel(hdr_bar, text="ห้อง / แผนกวิชา", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#F8FAFC", width=180, anchor="w").pack(side="left", padx=4)
        ctk.CTkLabel(hdr_bar, text="รูปแบบค่าธรรมเนียม / สถานะ (Dynamic)", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#F8FAFC", anchor="w").pack(side="left", fill="x", expand=True, padx=6)
        ctk.CTkLabel(hdr_bar, text="ยอดเงิน (บาท)", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#F8FAFC", width=125, anchor="e").pack(side="left", padx=8)
        ctk.CTkLabel(hdr_bar, text="ปรับเฉพาะคน", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#F8FAFC", width=140).pack(side="left", padx=(0, 6))

        # Scrollable rows frame
        self.batch_roster_scroll = ctk.CTkScrollableFrame(b_roster_area, fg_color="transparent")
        self.batch_roster_scroll.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def refresh_batch_roster(self):
        """Loads all students belonging to selected classroom/major/term and populates dynamic checklist."""
        room = self.batch_room_var.get() if hasattr(self, "batch_room_var") else "ALL"
        dept = self.batch_dept_var.get() if hasattr(self, "batch_dept_var") else "ทั้งหมด"
        selected_term = (
            self.batch_term_var.get().strip()
            if hasattr(self, "batch_term_var")
            else str(self.config.get("current_semester") or "")
        ) or None

        lvl = room if room != "ทั้งหมด" else "ALL"
        try:
            raw_students = self.db.get_students(level_filter=lvl, term_code=selected_term, limit=500)
        except TypeError:
            raw_students = self.db.get_students(level_filter=lvl, limit=500)

        if dept != "ทั้งหมด":
            raw_students = [
                s for s in raw_students
                if str(s.get("major", "")).strip() == dept or str(s.get("department", "")).strip() == dept or str(s.get("faculty", "")).strip() == dept
            ]

        self.batch_students_data = raw_students

        for s in self.batch_students_data:
            code = s["student_code"]
            if code not in self.batch_check_vars:
                self.batch_check_vars[code] = ctk.BooleanVar(value=True)

        self.render_batch_student_rows()
        self.recalculate_batch_totals()
        self._batch_roster_data_version = getattr(self.db, "data_version", -1)

    def _on_search_batch_roster(self, _event=None):
        if self._batch_search_job is not None:
            try:
                self.after_cancel(self._batch_search_job)
            except Exception:
                pass
        self._batch_search_job = self.after(200, self.render_batch_student_rows)

    def render_batch_student_rows(self):
        """Renders interactive student rows with checkboxes, custom overrides badges, and edit triggers."""
        self._batch_search_job = None
        for w in self.batch_roster_scroll.winfo_children():
            w.destroy()

        search_txt = self.entry_batch_search.get().strip().lower() if hasattr(self, "entry_batch_search") else ""
        base_amount = sum(float(i["line_total"]) for i in self.batch_base_items)
        displayed_students = []

        for s in self.batch_students_data:
            code = str(s.get("student_code", "")).strip()
            name = str(s.get("full_name", "")).strip()
            dept = str(s.get("major", "")).strip()
            if search_txt:
                if search_txt not in code.lower() and search_txt not in name.lower() and search_txt not in dept.lower():
                    continue
            displayed_students.append(s)

        if not displayed_students:
            no_box = ctk.CTkFrame(self.batch_roster_scroll, fg_color="transparent")
            no_box.pack(fill="x", pady=40)
            ctk.CTkLabel(
                no_box,
                text="⚠️ ไม่พบรายชื่อนักศึกษาในห้องนี้ หรือไม่ตรงกับคำค้นหา",
                font=(AppTheme.FONT_FAMILY, 15, "bold"),
                text_color=AppTheme.COLOR_TEXT_MUTED,
            ).pack()
            ctk.CTkLabel(
                no_box,
                text="สามารถกดปุ่ม '📥 นำเข้าไฟล์ Excel/CSV รายชื่อเด็กแทน' ด้านบน หรือไปที่เมนู '3. รายชื่อนักศึกษา' เพื่อเพิ่มข้อมูล",
                font=(AppTheme.FONT_FAMILY, 12),
                text_color=AppTheme.COLOR_TEXT_MUTED,
            ).pack(pady=(4, 0))
            return

        for idx, s in enumerate(displayed_students, start=1):
            code = s["student_code"]
            name = s["full_name"]
            dept = s.get("major") or s.get("department") or "-"
            cls_grp = s.get("class_group") or "-"

            if code not in self.batch_check_vars:
                self.batch_check_vars[code] = ctk.BooleanVar(value=True)

            var = self.batch_check_vars[code]

            if code in self.batch_custom_overrides:
                ovr = self.batch_custom_overrides[code]
                amt = float(ovr.get("amount", base_amount))
                rem = ovr.get("remark", "ปรับแต่งเฉพาะบุคคล")
                mode = ovr.get("mode", "custom")
                if mode == "free" or amt == 0:
                    status_text = "🎓 ทุนการศึกษา 100% (ฟรี)"
                    status_color = "#16A34A"
                elif mode == "half":
                    status_text = f"🌟 ทุนการศึกษา 50% (฿{amt:,.2f})"
                    status_color = "#D97706"
                else:
                    status_text = f"✏️ กำหนดเอง: {rem} (฿{amt:,.2f})"
                    status_color = "#2563EB"
            else:
                amt = base_amount
                paid_amt = float(s.get("paid_amount") or 0.0)
                p_stat = str(s.get("payment_status") or s.get("status") or "UNPAID").strip().upper()
                if p_stat == "PAID" or paid_amt > 0:
                    st_lbl, _ = _format_payment_status_th(p_stat, s.get("academic_status", "ACTIVE"))
                    status_text = f"✅ {st_lbl} (฿{paid_amt:,.2f}) • มาตรฐานห้อง"
                    status_color = "#16A34A" if p_stat == "PAID" else "#D97706"
                else:
                    status_text = f"ยังไม่ชำระ • มาตรฐานตามห้อง ({len(self.batch_base_items)} รายการ)"
                    status_color = AppTheme.COLOR_TEXT_SECONDARY

            row_bg = "#FFFFFF" if idx % 2 == 1 else AppTheme.COLOR_SURFACE_ALT
            row = ctk.CTkFrame(self.batch_roster_scroll, fg_color=row_bg, corner_radius=AppTheme.RADIUS, height=42)
            row.pack(fill="x", pady=2, padx=4)
            row.pack_propagate(False)

            # Checkbox
            f_chk = ctk.CTkFrame(row, fg_color="transparent", width=60)
            f_chk.pack(side="left", padx=(10, 0))
            f_chk.pack_propagate(False)
            ctk.CTkCheckBox(
                f_chk,
                text="",
                variable=var,
                width=24,
                height=24,
                checkbox_width=20,
                checkbox_height=20,
                command=self.recalculate_batch_totals,
            ).pack(anchor="center")

            # Number
            f_no = ctk.CTkFrame(row, fg_color="transparent", width=50)
            f_no.pack(side="left")
            f_no.pack_propagate(False)
            ctk.CTkLabel(f_no, text=str(idx), font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT_MUTED).pack(anchor="center")

            # Student Code
            f_code = ctk.CTkFrame(row, fg_color="transparent", width=120)
            f_code.pack(side="left")
            f_code.pack_propagate(False)
            ctk.CTkLabel(f_code, text=code, font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT, anchor="w").pack(side="left", padx=4)

            # Student Name
            f_name = ctk.CTkFrame(row, fg_color="transparent", width=220)
            f_name.pack(side="left")
            f_name.pack_propagate(False)
            ctk.CTkLabel(f_name, text=name, font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color=AppTheme.COLOR_TEXT, anchor="w").pack(side="left", padx=4)

            # Room / Major
            f_maj = ctk.CTkFrame(row, fg_color="transparent", width=180)
            f_maj.pack(side="left")
            f_maj.pack_propagate(False)
            ctk.CTkLabel(f_maj, text=f"{cls_grp} • {dept}", font=(AppTheme.FONT_FAMILY, 12), text_color=AppTheme.COLOR_TEXT_MUTED, anchor="w").pack(side="left", padx=4)

            # Status Badge
            f_stat = ctk.CTkFrame(row, fg_color="transparent")
            f_stat.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(f_stat, text=status_text, font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=status_color, anchor="w").pack(side="left", padx=6)

            # Amount
            f_amt = ctk.CTkFrame(row, fg_color="transparent", width=125)
            f_amt.pack(side="left")
            f_amt.pack_propagate(False)
            ctk.CTkLabel(f_amt, text=f"฿{amt:,.2f}", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color=AppTheme.COLOR_ACCENT, anchor="e").pack(side="right", padx=8)

            # Action Button: Edit student specific fee
            f_btn = ctk.CTkFrame(row, fg_color="transparent", width=140)
            f_btn.pack(side="left", padx=(0, 6))
            f_btn.pack_propagate(False)
            ctk.CTkButton(
                f_btn,
                text="✏️ ปรับเฉพาะคน",
                width=125,
                height=30,
                corner_radius=AppTheme.RADIUS,
                fg_color=AppTheme.COLOR_SECONDARY_BG,
                hover_color=AppTheme.COLOR_SECONDARY_HOVER,
                border_width=1,
                border_color=AppTheme.COLOR_SECONDARY_BORDER,
                text_color=AppTheme.COLOR_SECONDARY_TEXT,
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                command=lambda st=s: self.open_student_custom_modal(st),
            ).pack(anchor="center")

    def select_all_batch_students(self):
        """Selects all students in the room with one click."""
        for v in self.batch_check_vars.values():
            v.set(True)
        self.recalculate_batch_totals()

    def deselect_all_batch_students(self):
        """Deselects all students in the room."""
        for v in self.batch_check_vars.values():
            v.set(False)
        self.recalculate_batch_totals()

    def reset_all_batch_custom_overrides(self):
        """Resets all students in the room to standard room tuition."""
        self.batch_custom_overrides.clear()
        self.render_batch_student_rows()
        self.recalculate_batch_totals()
        self._batch_roster_data_version = getattr(self.db, "data_version", -1)

    def recalculate_batch_totals(self):
        """Calculates total amount and count of selected students in real time."""
        base_amount = sum(float(i["line_total"]) for i in self.batch_base_items)
        selected_count = 0
        total_amount = 0.0

        for s in self.batch_students_data:
            code = s["student_code"]
            if self.batch_check_vars.get(code) and self.batch_check_vars[code].get():
                selected_count += 1
                if code in self.batch_custom_overrides:
                    amt = float(self.batch_custom_overrides[code]["amount"])
                else:
                    amt = base_amount
                total_amount += amt

        tot_students = len(self.batch_students_data)
        if hasattr(self, "lbl_batch_stats_badge"):
            self.lbl_batch_stats_badge.configure(
                text=f"👥 นักศึกษาในห้องนี้: {tot_students} คน  |  ☑️ เลือก: {selected_count} คน  |  💰 รวมทั้งสิ้น: ฿{total_amount:,.2f} บาท"
            )
        if hasattr(self, "lbl_batch_bottom_total"):
            self.lbl_batch_bottom_total.configure(
                text=f"ยอดรวมทั้งห้องที่เลือก: ฿{total_amount:,.2f} บาท"
            )
        if hasattr(self, "lbl_batch_bottom_baht"):
            self.lbl_batch_bottom_baht.configure(
                text=f"ตัวอักษร: ({thai_baht_text(total_amount)})"
            )
        if hasattr(self, "lbl_batch_bottom_count"):
            prefix = self.config.get("receipt_prefix", "")
            start_no = self.config.get("receipt_no_start", "700605433")
            end_no = self.config.get("receipt_no_end", "700999999")
            first_no = self.db.get_next_receipt_no(prefix, start_no, end_no)
            if first_no.isdigit() and selected_count > 0:
                last_no = str(int(first_no) + selected_count - 1)
                self.lbl_batch_bottom_count.configure(
                    text=f"จำนวนใบเสร็จที่จะออก: {selected_count} ฉบับ  (เลขที่ {first_no} ถึง {last_no})"
                )
            else:
                self.lbl_batch_bottom_count.configure(
                    text=f"จำนวนใบเสร็จที่จะออก: {selected_count} ฉบับ"
                )

    def open_student_custom_modal(self, student: Dict[str, Any]):
        """Opens dynamic per-student customization modal for scholarships, custom fees, or waivers."""
        modal, close_modal = create_centered_modal(
            self,
            f"ปรับแต่งค่าธรรมเนียมเฉพาะบุคคล - {student.get('full_name')}",
            540,
            440,
        )

        # Top Accent Strip (Sky Blue)
        accent_bar = ctk.CTkFrame(modal, height=4, fg_color="#0284C7", corner_radius=0)
        accent_bar.pack(fill="x", side="top")

        # Bottom Button Footer Bar
        b_act = ctk.CTkFrame(modal, fg_color="#F8FAFC", height=54, corner_radius=0)
        b_act.pack(fill="x", side="bottom")
        b_act.pack_propagate(False)

        sep = ctk.CTkFrame(modal, height=1, fg_color="#E2E8F0", corner_radius=0)
        sep.pack(fill="x", side="bottom")

        # Main Body
        c = ctk.CTkFrame(modal, fg_color="transparent")
        c.pack(fill="both", expand=True, padx=22, pady=(14, 10))

        code = student["student_code"]
        name = student["full_name"]
        cls_grp = student.get("class_group", "")
        major = student.get("major", "")

        ctk.CTkLabel(
            c,
            text="✏️ ปรับแต่งค่าธรรมเนียมเฉพาะบุคคล (Dynamic)",
            font=(AppTheme.FONT_FAMILY, 16, "bold"),
            text_color="#0F172A",
        ).pack(anchor="w", pady=(0, 2))

        ctk.CTkLabel(
            c,
            text=f"นักศึกษา: {name} ({code})  |  ห้อง: {cls_grp} - {major}",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color="#64748B",
        ).pack(anchor="w", pady=(0, 10))

        std_amount = sum(float(i["line_total"]) for i in self.batch_base_items)

        card = ctk.CTkFrame(c, fg_color="#F8FAFC", corner_radius=8, border_width=1, border_color="#E2E8F0")
        card.pack(fill="both", expand=True, pady=(0, 6))

        opt_mode_var = ctk.StringVar(value="standard")
        custom_amt_var = ctk.StringVar(value=f"{std_amount:.2f}")
        custom_remark_var = ctk.StringVar(value="")

        if code in self.batch_custom_overrides:
            ovr = self.batch_custom_overrides[code]
            opt_mode_var.set(ovr.get("mode", "custom"))
            custom_amt_var.set(f"{ovr.get('amount', std_amount):.2f}")
            custom_remark_var.set(ovr.get("remark", ""))

        c_in = ctk.CTkFrame(card, fg_color="transparent")
        c_in.pack(fill="both", expand=True, padx=16, pady=10)

        entry_amt = make_entry(c_in, width=130, height=34, font_size=13)
        entry_rem = make_entry(c_in, height=34, font_size=13, placeholder_text="เช่น ทุนเรียนดี, ผ่อนชำระงวดแรก...")

        def on_choose_radio():
            m = opt_mode_var.get()
            if m == "standard":
                entry_amt.delete(0, "end")
                entry_amt.insert(0, f"{std_amount:.2f}")
                entry_rem.delete(0, "end")
                entry_rem.insert(0, "ค่าธรรมเนียมการศึกษามาตรฐาน")
            elif m == "free":
                entry_amt.delete(0, "end")
                entry_amt.insert(0, "0.00")
                entry_rem.delete(0, "end")
                entry_rem.insert(0, "ทุนการศึกษาเต็มจำนวน (100% ฟรี)")
            elif m == "half":
                entry_amt.delete(0, "end")
                entry_amt.insert(0, f"{std_amount / 2:.2f}")
                entry_rem.delete(0, "end")
                entry_rem.insert(0, "ทุนการศึกษา 50%")
            elif m == "custom":
                pass

        ctk.CTkRadioButton(
            c_in,
            text=f"1. ค่าเทอมมาตรฐานตามห้อง (฿{std_amount:,.2f} บาท)",
            variable=opt_mode_var,
            value="standard",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=on_choose_radio,
        ).pack(anchor="w", pady=3)

        ctk.CTkRadioButton(
            c_in,
            text="2. ทุนการศึกษาเต็มจำนวน 100% (ยกเว้นค่าเทอม = ฿0.00 บาท)",
            variable=opt_mode_var,
            value="free",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=on_choose_radio,
        ).pack(anchor="w", pady=3)

        ctk.CTkRadioButton(
            c_in,
            text=f"3. ทุนการศึกษา 50% (ชำระ ฿{std_amount / 2:,.2f} บาท)",
            variable=opt_mode_var,
            value="half",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=on_choose_radio,
        ).pack(anchor="w", pady=3)

        ctk.CTkRadioButton(
            c_in,
            text="4. กำหนดจำนวนเงินและหมายเหตุเอง (Custom Amount)",
            variable=opt_mode_var,
            value="custom",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=on_choose_radio,
        ).pack(anchor="w", pady=3)

        f_amt = ctk.CTkFrame(c_in, fg_color="transparent")
        f_amt.pack(fill="x", padx=16, pady=(6, 4))
        ctk.CTkLabel(f_amt, text="จำนวนเงินที่ต้องชำระ (บาท):", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#334155").pack(side="left", padx=(0, 8))
        entry_amt.pack(side="left")
        entry_amt.delete(0, "end")
        entry_amt.insert(0, custom_amt_var.get())

        f_rem = ctk.CTkFrame(c_in, fg_color="transparent")
        f_rem.pack(fill="x", padx=16, pady=(0, 6))
        ctk.CTkLabel(f_rem, text="หมายเหตุในใบเสร็จ:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#334155").pack(side="left", padx=(0, 8))
        entry_rem.pack(side="left", fill="x", expand=True)
        entry_rem.delete(0, "end")
        entry_rem.insert(0, custom_remark_var.get())

        def save_custom():
            m = opt_mode_var.get()
            if m == "standard":
                if code in self.batch_custom_overrides:
                    del self.batch_custom_overrides[code]
            else:
                try:
                    amt = float(entry_amt.get().strip().replace(",", "") or "0")
                except ValueError:
                    highlight_missing_field(entry_amt, "กรุณาระบุจำนวนเงินเป็นตัวเลข", show_toast_msg=True)
                    return
                rem = entry_rem.get().strip() or ("ทุนการศึกษา" if m != "custom" else "ค่าธรรมเนียมเฉพาะบุคคล")
                self.batch_custom_overrides[code] = {
                    "mode": m,
                    "amount": amt,
                    "remark": rem,
                }
            close_modal()
            self.render_batch_student_rows()
            self.recalculate_batch_totals()

        modal.bind("<Return>", lambda e: save_custom())
        modal.bind("<KP_Enter>", lambda e: save_custom())

        btn_save = ctk.CTkButton(
            b_act,
            text="💾 บันทึกการปรับแต่งสำหรับเด็กคนนี้",
            width=230,
            height=36,
            corner_radius=8,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=save_custom,
        )
        btn_save.pack(side="right", padx=(12, 20), pady=9)

        btn_cancel = ctk.CTkButton(
            b_act,
            text="ยกเลิก",
            width=95,
            height=36,
            corner_radius=8,
            fg_color="#FFFFFF",
            hover_color="#F1F5F9",
            border_color="#CBD5E1",
            border_width=1,
            text_color="#475569",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=close_modal,
        )
        btn_cancel.pack(side="right", padx=(0, 0), pady=9)

    def _open_batch_fee_preset_modal(self):
        """Allows selecting or customizing standard room tuition fees."""
        modal, close_modal = create_centered_modal(
            self,
            "⚙️ กำหนดค่าเทอมมาตรฐานของห้อง",
            560,
            420,
        )

        # Top Accent Strip (Navy)
        accent_bar = ctk.CTkFrame(modal, height=4, fg_color="#1E40AF", corner_radius=0)
        accent_bar.pack(fill="x", side="top")

        # Bottom Button Footer Bar
        b_act = ctk.CTkFrame(modal, fg_color="#F8FAFC", height=54, corner_radius=0)
        b_act.pack(fill="x", side="bottom")
        b_act.pack_propagate(False)

        sep = ctk.CTkFrame(modal, height=1, fg_color="#E2E8F0", corner_radius=0)
        sep.pack(fill="x", side="bottom")

        # Main Body
        c = ctk.CTkFrame(modal, fg_color="transparent")
        c.pack(fill="both", expand=True, padx=22, pady=(14, 10))

        ctk.CTkLabel(
            c,
            text="⚙️ กำหนดค่าเทอมมาตรฐานของห้อง",
            font=(AppTheme.FONT_FAMILY, 16, "bold"),
            text_color="#0F172A",
        ).pack(anchor="w", pady=(0, 2))

        ctk.CTkLabel(
            c,
            text="เลือกชุดค่าธรรมเนียมที่จะนำไปใช้กับนักศึกษาทุกคนในห้องนี้เป็นค่าเริ่มต้น:",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color="#64748B",
        ).pack(anchor="w", pady=(0, 10))

        card = ctk.CTkFrame(c, fg_color="#F8FAFC", corner_radius=8, border_width=1, border_color="#E2E8F0")
        card.pack(fill="both", expand=True, pady=(0, 6))

        preset_choice_var = ctk.StringVar(value="VC1")

        options = [
            ("VC1", "1. ค่าเทอม ปวช.1 (฿1,130.00 - สิ่งแวดล้อม 330, เน็ต 300, ครู 500)"),
            ("VC2", "2. ค่าเทอม ปวช.2-3 (฿1,130.00)"),
            ("HVC1", "3. ค่าเทอม ปวส.1 (฿1,550.00 - บำรุงการศึกษา 650, เน็ต 400, ครู 500)"),
            ("CART", f"4. ใช้รายการในตารางจากโหมดปกติ (มี {len(self.cart_items)} รายการ รวม ฿{sum(float(i['line_total']) for i in self.cart_items):,.2f} บ.)"),
            ("CUSTOM", "5. ระบุยอดเงินเหมาจ่ายเอง"),
        ]

        c_in = ctk.CTkFrame(card, fg_color="transparent")
        c_in.pack(fill="both", expand=True, padx=16, pady=10)

        for val, lbl in options:
            ctk.CTkRadioButton(
                c_in,
                text=lbl,
                variable=preset_choice_var,
                value=val,
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
            ).pack(anchor="w", pady=3)

        f_cust = ctk.CTkFrame(c_in, fg_color="transparent")
        f_cust.pack(fill="x", padx=16, pady=(4, 2))
        ctk.CTkLabel(f_cust, text="ยอดเงิน (บาท):", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#334155").pack(side="left", padx=(0, 6))
        entry_c_amt = make_entry(f_cust, width=120, height=34, font_size=13)
        entry_c_amt.pack(side="left")
        entry_c_amt.insert(0, "1130.00")

        def apply_preset():
            ch = preset_choice_var.get()
            if ch in ("VC1", "VC2"):
                self.batch_base_items = [
                    {"fee_code": "ENV", "curriculum_name": "หลักสูตรในระบบ-ปวช", "item_name": "ค่ารักษาภาพแวดล้อม", "quantity": 0.0, "unit_price": 330.0, "discount": 0.0, "line_total": 330.0},
                    {"fee_code": "NET", "curriculum_name": "หลักสูตรในระบบ-ปวช", "item_name": "ค่าใช้บริการอินเตอร์เน็ต", "quantity": 0.0, "unit_price": 300.0, "discount": 0.0, "line_total": 300.0},
                    {"fee_code": "TCH", "curriculum_name": "หลักสูตรในระบบ-ปวช", "item_name": "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", "quantity": 0.0, "unit_price": 500.0, "discount": 0.0, "line_total": 500.0},
                ]
            elif ch == "HVC1":
                self.batch_base_items = [
                    {"fee_code": "MAINT", "curriculum_name": "หลักสูตรในระบบ-ปวส", "item_name": "ค่าบำรุงการศึกษา", "quantity": 0.0, "unit_price": 650.0, "discount": 0.0, "line_total": 650.0},
                    {"fee_code": "NET_HVC", "curriculum_name": "หลักสูตรในระบบ-ปวส", "item_name": "ค่าบริการอินเตอร์เน็ตและเทคโนโลยี", "quantity": 0.0, "unit_price": 400.0, "discount": 0.0, "line_total": 400.0},
                    {"fee_code": "SPEC_TCH", "curriculum_name": "หลักสูตรในระบบ-ปวส", "item_name": "ค่าจ้างครูผู้เชี่ยวชาญเฉพาะทาง", "quantity": 0.0, "unit_price": 500.0, "discount": 0.0, "line_total": 500.0},
                ]
            elif ch == "CART":
                if not self.cart_items:
                    messagebox.showwarning("ไม่มีรายการ", "ยังไม่มีรายการในตารางโหมดปกติ กรุณาเพิ่มรายการก่อน")
                    return
                self.batch_base_items = [dict(i) for i in self.cart_items]
            elif ch == "CUSTOM":
                try:
                    amt = float(entry_c_amt.get().strip().replace(",", "") or "0")
                except ValueError:
                    highlight_missing_field(entry_c_amt, "กรุณาระบุจำนวนเงินเป็นตัวเลข", show_toast_msg=True)
                    return
                self.batch_base_items = [
                    {"fee_code": "CUSTOM_BATCH", "curriculum_name": self.batch_room_var.get(), "item_name": "ชำระค่าธรรมเนียมการศึกษา", "quantity": 1.0, "unit_price": amt, "discount": 0.0, "line_total": amt}
                ]

            tot = sum(float(i["line_total"]) for i in self.batch_base_items)
            items_desc = ", ".join(f"{i['item_name']} (฿{float(i['line_total']):,.0f})" for i in self.batch_base_items[:2])
            if len(self.batch_base_items) > 2:
                items_desc += f" และอีก {len(self.batch_base_items) - 2} รายการ"
            self.lbl_batch_base_fee_info.configure(
                text=f"📌 ค่าเทอมมาตรฐานห้อง: {items_desc} | รวม ฿{tot:,.2f} บาท"
            )
            close_modal()
            self.render_batch_student_rows()
            self.recalculate_batch_totals()

        modal.bind("<Return>", lambda e: apply_preset())
        modal.bind("<KP_Enter>", lambda e: apply_preset())

        btn_save = ctk.CTkButton(
            b_act,
            text="💾 ใช้ชุดค่าเทอมนี้กับห้อง",
            width=200,
            height=36,
            corner_radius=8,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=apply_preset,
        )
        btn_save.pack(side="right", padx=(12, 20), pady=9)

        btn_cancel = ctk.CTkButton(
            b_act,
            text="ยกเลิก",
            width=95,
            height=36,
            corner_radius=8,
            fg_color="#FFFFFF",
            hover_color="#F1F5F9",
            border_color="#CBD5E1",
            border_width=1,
            text_color="#475569",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=close_modal,
        )
        btn_cancel.pack(side="right", padx=(0, 0), pady=9)

    def execute_batch_roster_issue(self):
        """Issues official receipts for all checked students in the classroom roster with their specific dynamic fees."""
        base_amount = sum(float(i["line_total"]) for i in self.batch_base_items)
        selected_students = []
        for s in self.batch_students_data:
            code = s["student_code"]
            if self.batch_check_vars.get(code) and self.batch_check_vars[code].get():
                s_copy = dict(s)
                if code in self.batch_custom_overrides:
                    ovr = self.batch_custom_overrides[code]
                    if "items" in ovr and ovr["items"]:
                        s_copy["line_items"] = ovr["items"]
                    elif "amount" in ovr:
                        s_copy["custom_net_total"] = ovr["amount"]
                        s_copy["custom_remark"] = ovr.get("remark", "ค่าธรรมเนียมการศึกษาเฉพาะบุคคล")
                selected_students.append(s_copy)

        if not selected_students:
            messagebox.showwarning("ยังไม่ได้เลือกนักศึกษา", "กรุณากดเลือกนักศึกษาในห้องอย่างน้อย 1 คนก่อนออกใบเสร็จ")
            return

        room = self.batch_room_var.get()
        tot_amt = sum(float(s.get("custom_net_total", base_amount)) for s in selected_students)

        if not messagebox.askyesno(
            "ยืนยันการออกใบเสร็จยกห้อง",
            f"ยืนยันการออกใบเสร็จให้นักศึกษาห้อง '{room}'\n"
            f"จำนวนที่เลือก: {len(selected_students)} คน\n"
            f"ยอดเงินรวมทั้งสิ้น: ฿{tot_amt:,.2f} บาท ({thai_baht_text(tot_amt)})\n\n"
            f"ต้องการบันทึกและสร้างไฟล์ PDF รวมทั้งห้องใช่หรือไม่?",
        ):
            return

        self._run_batch_issue_and_export(
            parent_widget=self.winfo_toplevel(),
            students_list=selected_students,
            line_items=self.batch_base_items,
            payment_method=self.batch_pay_method_var.get(),
            term_code=self.batch_term_var.get(),
            receipt_date_override=format_thai_date_short(),
            label_tag=room,
            room_display=room,
            total_amount=tot_amt,
            after_success=lambda: (self.refresh_next_receipt_no(), self.refresh_batch_roster()),
        )

    # ------------------------------------------------------------------
    # EVENT HANDLERS & CORE POS LOGIC
    # ------------------------------------------------------------------
    def _go_to_fee_settings(self):
        if callable(self.on_navigate):
            self.on_navigate("settings:fees")
        else:
            messagebox.showinfo(
                "จัดการรายการค่าธรรมเนียม/หน่วยกิต",
                "ไปที่เมนู 'ตั้งค่าระบบ' -> แท็บ 'รายการค่าธรรมเนียม' เพื่อเพิ่มหรือแก้ไขรายการและราคาหน่วยกิต",
                parent=self.winfo_toplevel(),
            )

    def _refresh_fee_preset_buttons(self):
        """Rebuilds the dynamic 1-click Fee Preset buttons from the database."""
        if not hasattr(self, "preset_buttons_bar"):
            return
        for w in self.preset_buttons_bar.winfo_children():
            w.destroy()
        presets = self.db.get_fee_presets() if hasattr(self.db, "get_fee_presets") else []
        self._loaded_fee_presets = presets
        if not presets:
            ctk.CTkLabel(
                self.preset_buttons_bar,
                text="ยังไม่มีชุดสำเร็จรูป — กด '✏️ เพิ่ม / แก้ไขชุดสำเร็จรูป' เพื่อสร้างได้ทันที",
                font=(AppTheme.FONT_FAMILY, 11),
                text_color=AppTheme.COLOR_TEXT_MUTED,
            ).pack(side="left")
            return
        for p in presets:
            pid = p["id"]
            pname = str(p.get("preset_name", "ชุดสำเร็จรูป"))
            tot = float(p.get("total_amount", 0.0) or 0.0)
            btn_text = f"{pname} (฿{tot:,.0f})"
            ctk.CTkButton(
                self.preset_buttons_bar,
                text=btn_text,
                height=28,
                corner_radius=AppTheme.RADIUS_BTN,
                fg_color=AppTheme.COLOR_SECONDARY_BG,
                hover_color=AppTheme.COLOR_SECONDARY_HOVER,
                border_width=1,
                border_color=AppTheme.COLOR_SECONDARY_BORDER,
                text_color=AppTheme.COLOR_SECONDARY_TEXT,
                font=(AppTheme.FONT_FAMILY, 11, "bold"),
                command=lambda k=pid: self.load_fee_preset(k),
            ).pack(side="left", padx=(0, 6))

    def open_fee_preset_manager_modal(self):
        """Opens the visual Fee Preset Manager dialog to create, edit, or delete 1-click presets."""
        return open_fee_preset_manager_dialog(
            self,
            self.db,
            self.session,
            on_changed=self._refresh_fee_preset_buttons,
        )

    def save_current_cart_as_preset(self):
        """Opens the Fee Preset Manager pre-filled with the current receipt cart items."""
        if not self.cart_items:
            messagebox.showwarning(
                "ยังไม่มีรายการในตาราง",
                "กรุณาเพิ่มรายการค่าธรรมเนียมลงในตารางส่วนที่ 3 ก่อน อย่างน้อย 1 รายการ\nแล้วกด '💾 บันทึกตารางเป็นชุดใหม่' อีกครั้งครับ",
                parent=self.winfo_toplevel(),
            )
            return
        return open_fee_preset_manager_dialog(
            self,
            self.db,
            self.session,
            on_changed=self._refresh_fee_preset_buttons,
            initial_items=[dict(it) for it in self.cart_items],
            initial_name="",
        )

    def add_credit_fees_from_registered_courses(self):
        """Calculates per-credit theory/practice fees from the selected student's registered courses."""
        code = self.entry_stu_code.get().strip() if hasattr(self, "entry_stu_code") else ""
        if not code:
            messagebox.showinfo(
                "กรุณาเลือกนักศึกษาก่อน",
                "เลือกนักศึกษาในส่วนที่ 1 ก่อน แล้วกดปุ่มนี้เพื่อดึงจำนวนหน่วยกิตจากรายวิชาที่ลงทะเบียนไว้มาคำนวณค่าหน่วยกิตอัตโนมัติครับ",
                parent=self.winfo_toplevel(),
            )
            return
        courses = self.db.get_student_registered_courses(code) if hasattr(self.db, "get_student_registered_courses") else []
        if not courses:
            messagebox.showinfo(
                "ไม่พบรายวิชาลงทะเบียน",
                f"นักศึกษารหัส {code} ยังไม่มีรายวิชาที่ลงทะเบียนในระบบ",
                parent=self.winfo_toplevel(),
            )
            return

        total_cr = sum(int(float(c.get("credits", 0) or 0)) for c in courses)
        # Split credits proportionally by theory vs practice courses (or count theory/practice credits)
        theory_cr = 0
        practice_cr = 0
        for c in courses:
            th = int(float(c.get("theory_hours", 0) or 0))
            pr = int(float(c.get("practice_hours", 0) or 0))
            cr = int(float(c.get("credits", 0) or 0))
            if cr <= 0:
                continue
            if pr > 0 and th == 0:
                practice_cr += cr
            elif th > 0 and pr == 0:
                theory_cr += cr
            else:
                # Mixed theory+practice course: treat theory hours as theory credits, remainder as practice
                t_part = min(cr, th)
                p_part = max(0, cr - t_part)
                theory_cr += t_part
                practice_cr += p_part

        # Look up per-credit rates from fee_catalog (default 50 theory / 100 practice for ปวส.)
        all_fees = self.db.get_fee_catalog("ALL") or []
        theory_rate = 50.0
        practice_rate = 100.0
        for f in all_fees:
            fname = str(f.get("fee_name", ""))
            if str(f.get("calc_type", "")).upper() == "PER_CREDIT":
                if "ทฤษฎี" in fname and "ฤดูร้อน" not in fname:
                    theory_rate = float(f.get("default_price", 50.0) or 50.0)
                elif "ปฏิบัติ" in fname and "ฤดูร้อน" not in fname:
                    practice_rate = float(f.get("default_price", 100.0) or 100.0)

        added = 0
        if theory_cr > 0:
            self.cart_items.append(
                {
                    "fee_code": "SPVC-13",
                    "curriculum_name": "หลักสูตรในระบบ-ปวส",
                    "item_name": f"ค่าลงทะเบียนรายวิชาทฤษฎี ({theory_cr} นก. จาก {len(courses)} วิชา)",
                    "quantity": float(theory_cr),
                    "unit_price": theory_rate,
                    "discount": 0.0,
                    "line_total": round(theory_cr * theory_rate, 2),
                }
            )
            added += 1
        if practice_cr > 0:
            self.cart_items.append(
                {
                    "fee_code": "SPVC-12",
                    "curriculum_name": "หลักสูตรในระบบ-ปวส",
                    "item_name": f"ค่าลงทะเบียนรายวิชาปฏิบัติ ({practice_cr} นก. จาก {len(courses)} วิชา)",
                    "quantity": float(practice_cr),
                    "unit_price": practice_rate,
                    "discount": 0.0,
                    "line_total": round(practice_cr * practice_rate, 2),
                }
            )
            added += 1

        if added > 0:
            self.refresh_cart_ui()
            try:
                show_toast(
                    self.winfo_toplevel(),
                    "ดึงค่าหน่วยกิตจากรายวิชาแล้ว",
                    f"ลงทะเบียน {len(courses)} วิชา รวม {total_cr} นก. (ท.{theory_cr} / ป.{practice_cr})",
                    kind="success",
                )
            except Exception:
                pass
        else:
            messagebox.showinfo(
                "หน่วยกิตรวมเป็น 0",
                f"รายวิชาของนักศึกษา {code} มีหน่วยกิตรวม 0 หน่วยกิต",
                parent=self.winfo_toplevel(),
            )

    def _render_fee_checklist(self):
        """Renders interactive multi-select checkboxes for Part 2 fee catalog picking."""
        if not hasattr(self, "fee_checklist_scroll"):
            return
        for w in self.fee_checklist_scroll.winfo_children():
            w.destroy()

        q = self.ent_fee_picker_search.get().strip().lower() if hasattr(self, "ent_fee_picker_search") else ""
        self._fee_picker_items.clear()

        visible_items: List[Dict[str, Any]] = []
        for f in self.current_catalog:
            fname = str(f.get("fee_name", "")).strip()
            fcode = str(f.get("fee_code", "")).strip()
            if not fname:
                continue
            if q and q not in fname.lower() and q not in fcode.lower():
                continue
            visible_items.append(f)

        # Dynamically size checklist height so 1-3 items never leave giant wasted space
        if not visible_items:
            try:
                self.fee_checklist_scroll.configure(height=48)
            except Exception:
                pass
            ctk.CTkLabel(
                self.fee_checklist_scroll,
                text="ไม่พบรายการค่าธรรมเนียมในหลักสูตรที่เลือก — สามารถพิมพ์เพิ่มรายการกำหนดเองด้านล่างได้",
                font=(AppTheme.FONT_FAMILY, 12),
                text_color=AppTheme.COLOR_TEXT_MUTED,
            ).pack(pady=12)
            self._update_checked_fees_summary()
            return

        dyn_h = min(175, max(42, len(visible_items) * 38 + 6))
        try:
            self.fee_checklist_scroll.configure(height=dyn_h)
        except Exception:
            pass

        for idx, f in enumerate(visible_items):
            fkey = f"{f.get('fee_code', '')}::{f.get('fee_name', '')}"
            self._fee_picker_items[fkey] = f
            if fkey not in self._fee_check_vars:
                self._fee_check_vars[fkey] = ctk.BooleanVar(value=False)
            if fkey not in self._fee_qty_vars:
                cred = float(f.get("default_credits", 0) or 0)
                ctype = str(f.get("calc_type", "FIXED")).upper()
                init_q = f"{cred:.0f}" if (ctype == "PER_CREDIT" and cred > 0) else "1"
                self._fee_qty_vars[fkey] = ctk.StringVar(value=init_q)
            if fkey not in self._fee_price_vars:
                self._fee_price_vars[fkey] = ctk.StringVar(value=f"{float(f.get('default_price', 0.0)):.2f}")

            bg = "#FFFFFF" if idx % 2 == 0 else "#F1F5F9"
            row = ctk.CTkFrame(self.fee_checklist_scroll, fg_color=bg, corner_radius=0, height=36)
            row.pack(fill="x", pady=1, padx=2)
            row.pack_propagate(False)

            chk = ctk.CTkCheckBox(
                row,
                text=f" {f['fee_name']}",
                variable=self._fee_check_vars[fkey],
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                text_color=AppTheme.COLOR_TEXT,
                fg_color=AppTheme.COLOR_PRIMARY_BLUE,
                hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
                command=self._update_checked_fees_summary,
            )
            chk.pack(side="left", fill="x", expand=True, padx=(8, 4))

            ent_q = ctk.CTkEntry(
                row,
                textvariable=self._fee_qty_vars[fkey],
                width=78,
                height=26,
                corner_radius=AppTheme.RADIUS_INPUT,
                border_width=1,
                border_color=AppTheme.COLOR_INPUT_BORDER,
                fg_color="#FFFFFF",
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                justify="center",
            )
            ent_q.pack(side="left", padx=6)
            ent_q.bind("<KeyRelease>", lambda _e: self._update_checked_fees_summary())

            ent_p = ctk.CTkEntry(
                row,
                textvariable=self._fee_price_vars[fkey],
                width=96,
                height=26,
                corner_radius=AppTheme.RADIUS_INPUT,
                border_width=1,
                border_color=AppTheme.COLOR_INPUT_BORDER,
                fg_color="#FFFFFF",
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                justify="right",
            )
            ent_p.pack(side="left", padx=6)
            ent_p.bind("<KeyRelease>", lambda _e: self._update_checked_fees_summary())

            ctk.CTkButton(
                row,
                text="+ เพิ่ม",
                width=64,
                height=26,
                corner_radius=AppTheme.RADIUS_BTN,
                fg_color=AppTheme.COLOR_SECONDARY_BG,
                hover_color=AppTheme.COLOR_SECONDARY_HOVER,
                text_color=AppTheme.COLOR_SECONDARY_TEXT,
                font=(AppTheme.FONT_FAMILY, 11, "bold"),
                command=lambda k=fkey: self._quick_add_single_fee_from_picker(k),
            ).pack(side="left", padx=(4, 8))

        self._update_checked_fees_summary()

    def _compute_picker_item_line(self, fkey: str) -> Optional[Dict[str, Any]]:
        f = self._fee_picker_items.get(fkey)
        if not f:
            return None
        try:
            q_raw = float((self._fee_qty_vars[fkey].get() or "1").replace(",", "").strip())
        except ValueError:
            q_raw = 1.0
        try:
            p_raw = max(0.0, float((self._fee_price_vars[fkey].get() or "0").replace(",", "").strip()))
        except ValueError:
            p_raw = float(f.get("default_price", 0.0) or 0.0)
        eff_q = q_raw if q_raw > 0 else 1.0
        line_tot = round(eff_q * p_raw, 2)
        return {
            "fee_code": f.get("fee_code", "CUSTOM"),
            "curriculum_name": f.get("curriculum_name", self.curriculum_var.get()),
            "item_name": f.get("fee_name", ""),
            "quantity": q_raw if q_raw > 1 else 0.0,
            "unit_price": p_raw,
            "discount": 0.0,
            "line_total": line_tot,
        }

    def _update_checked_fees_summary(self):
        if not hasattr(self, "btn_add_checked_fees"):
            return
        cnt = 0
        subtotal = 0.0
        for fkey in self._fee_picker_items:
            v = self._fee_check_vars.get(fkey)
            if v is not None and v.get():
                line = self._compute_picker_item_line(fkey)
                if line:
                    cnt += 1
                    subtotal += float(line["line_total"])
        if cnt > 0:
            self.btn_add_checked_fees.configure(
                text=f"➕ เพิ่มที่ติ๊ก ({cnt} รายการ • ฿{subtotal:,.2f})"
            )
        else:
            self.btn_add_checked_fees.configure(text="➕ เพิ่มที่ติ๊กทั้งหมด (0 รายการ)")

    def _select_all_fee_checklist(self):
        for fkey in self._fee_picker_items:
            if fkey in self._fee_check_vars:
                self._fee_check_vars[fkey].set(True)
        self._update_checked_fees_summary()

    def _clear_fee_checklist(self):
        for v in self._fee_check_vars.values():
            v.set(False)
        self._update_checked_fees_summary()

    def _quick_add_single_fee_from_picker(self, fkey: str):
        line = self._compute_picker_item_line(fkey)
        if not line:
            return
        self.cart_items.append(line)
        self.refresh_cart_ui()
        try:
            show_toast(
                self.winfo_toplevel(),
                "เพิ่มรายการลงใบเสร็จแล้ว",
                f"{line['item_name']} (฿{line['line_total']:,.2f})",
                kind="success",
            )
        except Exception:
            pass

    def add_checked_fees_to_cart(self) -> int:
        """Adds all checked items in the Part 2 multi-select checklist to the receipt cart in one click."""
        added = 0
        added_total = 0.0
        for fkey in list(self._fee_picker_items.keys()):
            v = self._fee_check_vars.get(fkey)
            if v is not None and v.get():
                line = self._compute_picker_item_line(fkey)
                if line:
                    self.cart_items.append(line)
                    added += 1
                    added_total += float(line["line_total"])
                v.set(False)
        if added == 0:
            messagebox.showinfo(
                "ยังไม่ได้ติ๊กเลือกรายการ",
                "กรุณาติ๊กเลือกรายการค่าธรรมเนียมในกล่องด้านบนอย่างน้อย 1 รายการก่อนกดเพิ่ม",
                parent=self.winfo_toplevel(),
            )
            return 0
        self.refresh_cart_ui()
        self._update_checked_fees_summary()
        try:
            show_toast(
                self.winfo_toplevel(),
                "เพิ่มรายการค่าธรรมเนียมแล้ว",
                f"เพิ่ม {added} รายการ รวม ฿{added_total:,.2f} บาท",
                kind="success",
            )
        except Exception:
            pass
        return added

    def clear_cart_items(self):
        if not self.cart_items:
            return
        self.cart_items.clear()
        self.refresh_cart_ui()
    def _on_change_template_style(self, selected_label: str):
        self.config["bill_template_style"] = normalize_template_style(selected_label)
        save_config(self.config)

    def get_current_receipt_no(self) -> str:
        """Returns the current receipt number string from the single receipt entry."""
        if hasattr(self, "entry_rcp_no"):
            return self.entry_rcp_no.get().strip()
        pfx = self.config.get("receipt_prefix", "")
        num = self.config.get("receipt_no_start", "700605433")
        return combine_receipt_no(pfx, num)

    def _on_receipt_no_focusout(self, _event=None):
        """When cashier edits receipt number, parse prefix/number and remember in config."""
        if not hasattr(self, "entry_rcp_no"):
            return
        raw_val = self.entry_rcp_no.get().strip()
        if not raw_val:
            return
        pfx, num = split_receipt_prefix_and_number(raw_val)
        self.config["receipt_prefix"] = pfx
        if num:
            self.config["receipt_no_start"] = num
        save_config(self.config)

    def refresh_next_receipt_no(self):
        prefix = self.config.get("receipt_prefix", "")
        start_no = self.config.get("receipt_no_start", "700605433")
        end_no = self.config.get("receipt_no_end", "700999999")
        nxt = self.db.get_next_receipt_no(prefix, start_no=start_no, end_no=end_no)

        if hasattr(self, "entry_rcp_no"):
            self.entry_rcp_no.delete(0, "end")
            self.entry_rcp_no.insert(0, nxt)

    def _apply_receipt_number_resolution(self, err: ReceiptNumberError, parent=None) -> bool:
        """Shows one-click resolution dialog for ReceiptNumberError and applies the fix. Returns True to retry."""
        action, value = ask_receipt_number_resolution(parent or self.winfo_toplevel(), err)
        if action == "cancel" or not value:
            return False
        if action == "extend_range":
            self.config["receipt_no_end"] = value
            save_config(self.config)
            if hasattr(self, "adv_no_end"):
                try:
                    self.adv_no_end.delete(0, "end")
                    self.adv_no_end.insert(0, value)
                except Exception:
                    pass
            return True
        if action in ("use_next", "reset_low"):
            pfx, num = split_receipt_prefix_and_number(value)
            self.config["receipt_prefix"] = pfx
            self.config["receipt_no_start"] = num or value
            save_config(self.config)
            if hasattr(self, "entry_rcp_no"):
                self.entry_rcp_no.delete(0, "end")
                self.entry_rcp_no.insert(0, value)
            if hasattr(self, "adv_no_start"):
                try:
                    self.adv_no_start.delete(0, "end")
                    self.adv_no_start.insert(0, num or value)
                except Exception:
                    pass
            return True
        return False

    def open_receipt_no_config_modal(self):
        """Opens modal dialog to customize receipt prefix, starting number, and auto-increment."""
        modal, close_modal = create_centered_modal(
            self,
            "⚙️ กำหนดรูปแบบเลขที่และตัวอักษรออกบิล (Receipt Numbering Setup)",
            540,
            395,
        )

        # Top Accent Strip (4px)
        accent_bar = ctk.CTkFrame(modal, height=4, fg_color="#1E40AF", corner_radius=0)
        accent_bar.pack(fill="x", side="top")

        # Bottom Button Footer Bar
        b_bar = ctk.CTkFrame(modal, fg_color="#F8FAFC", height=54, corner_radius=0)
        b_bar.pack(fill="x", side="bottom")
        b_bar.pack_propagate(False)

        sep = ctk.CTkFrame(modal, height=1, fg_color="#E2E8F0", corner_radius=0)
        sep.pack(fill="x", side="bottom")

        # Main Body
        c = ctk.CTkFrame(modal, fg_color="transparent")
        c.pack(fill="both", expand=True, padx=24, pady=(16, 10))

        ctk.CTkLabel(
            c,
            text="⚙️ กำหนดรูปแบบเลขที่และตัวอักษรออกบิล",
            font=(AppTheme.FONT_FAMILY, 16, "bold"),
            text_color="#0F172A",
        ).pack(anchor="w", pady=(0, 2))

        ctk.CTkLabel(
            c,
            text="คุณสามารถเลือกตัวอักษรนำหน้า (Prefix) และเลขเริ่มต้น ระบบจะรันเลขอัตโนมัติเมื่อออกบิล",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color="#64748B",
            justify="left",
        ).pack(anchor="w", pady=(0, 12))

        f_grid = ctk.CTkFrame(c, fg_color="transparent")
        f_grid.pack(fill="x", pady=(0, 10))
        f_grid.columnconfigure(1, weight=1)

        # Row 0: Prefix
        ctk.CTkLabel(
            f_grid,
            text="ตัวอักษร / คำนำหน้า:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color="#334155",
            anchor="e",
            width=155,
        ).grid(row=0, column=0, sticky="e", padx=(0, 12), pady=4)

        cur_full = self.get_current_receipt_no()
        parsed_pfx, parsed_num = split_receipt_prefix_and_number(cur_full)
        cur_pfx = parsed_pfx or self.config.get("receipt_prefix", "")
        ent_m_pfx = make_entry(f_grid, width=120, height=34, font_size=13, bold=True)
        ent_m_pfx.grid(row=0, column=1, sticky="w", pady=4)
        ent_m_pfx.insert(0, cur_pfx)

        # Row 1: Start No
        ctk.CTkLabel(
            f_grid,
            text="เลขที่เริ่มต้น / รันต่อจาก:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color="#334155",
            anchor="e",
            width=155,
        ).grid(row=1, column=0, sticky="e", padx=(0, 12), pady=4)

        cur_num = parsed_num or self.config.get("receipt_no_start", "700605433")
        ent_m_num = make_entry(f_grid, width=180, height=34, font_size=13, bold=True)
        ent_m_num.grid(row=1, column=1, sticky="w", pady=4)
        ent_m_num.insert(0, cur_num)

        # Row 2: End No
        ctk.CTkLabel(
            f_grid,
            text="เลขที่สิ้นสุด (ตัวเลือก):",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color="#334155",
            anchor="e",
            width=155,
        ).grid(row=2, column=0, sticky="e", padx=(0, 12), pady=4)

        cur_end = str(self.config.get("receipt_no_end", "700999999"))
        ent_m_end = make_entry(f_grid, width=180, height=34, font_size=13)
        ent_m_end.grid(row=2, column=1, sticky="w", pady=4)
        ent_m_end.insert(0, cur_end)

        # Live Preview Box
        prev_box = ctk.CTkFrame(
            c,
            fg_color="#F8FAFC",
            corner_radius=8,
            border_width=1,
            border_color="#E2E8F0",
        )
        prev_box.pack(fill="x", pady=(2, 0))

        lbl_prev1 = ctk.CTkLabel(
            prev_box,
            text="",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color="#1E40AF",
        )
        lbl_prev1.pack(anchor="w", padx=14, pady=(8, 2))

        lbl_prev2 = ctk.CTkLabel(
            prev_box,
            text="",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color="#64748B",
        )
        lbl_prev2.pack(anchor="w", padx=14, pady=(0, 8))

        def update_preview(*_):
            p = ent_m_pfx.get().strip()
            n = ent_m_num.get().strip() or "1"
            _, n_digits = split_receipt_prefix_and_number(n)
            eff_n = n_digits or n
            b1 = combine_receipt_no(p, eff_n)
            n_next = format_next_receipt_number(eff_n)
            b2 = combine_receipt_no(p, n_next)
            n_next2 = format_next_receipt_number(eff_n, step=2)
            b3 = combine_receipt_no(p, n_next2)
            lbl_prev1.configure(text=f"📌 ตัวอย่างบิลนี้: {b1}")
            lbl_prev2.configure(text=f"➡️ บิลถัดไปจะรันอัตโนมัติ: {b2}  ➔  {b3}  ➔  ...")

        ent_m_pfx.bind("<KeyRelease>", update_preview)
        ent_m_num.bind("<KeyRelease>", update_preview)
        update_preview()

        def save_and_apply():
            new_pfx = ent_m_pfx.get().strip()
            new_num = ent_m_num.get().strip()
            new_end = ent_m_end.get().strip()

            if not new_num:
                highlight_missing_field(ent_m_num, "กรุณากรอกเลขที่เริ่มต้น", show_toast_msg=True)
                return

            sub_p, sub_n = split_receipt_prefix_and_number(new_num)
            if sub_p and not new_pfx:
                new_pfx = sub_p
                new_num = sub_n

            self.config["receipt_prefix"] = new_pfx
            self.config["receipt_no_start"] = new_num
            if new_end:
                self.config["receipt_no_end"] = new_end
            save_config(self.config)

            if hasattr(self, "entry_rcp_no"):
                self.entry_rcp_no.delete(0, "end")
                self.entry_rcp_no.insert(0, combine_receipt_no(new_pfx, new_num))

            if hasattr(self, "adv_no_start"):
                try:
                    self.adv_no_start.delete(0, "end")
                    self.adv_no_start.insert(0, new_num)
                except Exception:
                    pass
            if hasattr(self, "adv_no_end") and new_end:
                try:
                    self.adv_no_end.delete(0, "end")
                    self.adv_no_end.insert(0, new_end)
                except Exception:
                    pass

            if hasattr(self, "recalculate_batch_totals"):
                try:
                    self.recalculate_batch_totals()
                except Exception:
                    pass

            close_modal()
            messagebox.showinfo(
                "บันทึกสำเร็จ",
                f"ตั้งค่าเลขที่และตัวอักษรออกบิลเรียบร้อยแล้ว!\n\n"
                f"• ตัวอักษร/คำนำหน้า: '{new_pfx or '(ไม่มี - ตัวเลขล้วน)'}'\n"
                f"• เลขที่เริ่มต้น: '{new_num}'\n"
                f"• บิลฉบับนี้: '{combine_receipt_no(new_pfx, new_num)}'\n"
                f"ระบบจะรันต่อจากเลขนี้ให้อัตโนมัติเมื่อออกบิล",
                parent=self.winfo_toplevel(),
            )

        modal.bind("<Return>", lambda e: save_and_apply())
        modal.bind("<KP_Enter>", lambda e: save_and_apply())

        btn_save = ctk.CTkButton(
            b_bar,
            text="💾 บันทึกและใช้เลขนี้ทันที",
            width=190,
            height=36,
            corner_radius=8,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=save_and_apply,
        )
        btn_save.pack(side="right", padx=(12, 20), pady=9)

        btn_cancel = ctk.CTkButton(
            b_bar,
            text="ยกเลิก",
            width=95,
            height=36,
            corner_radius=8,
            fg_color="#FFFFFF",
            hover_color="#F1F5F9",
            border_color="#CBD5E1",
            border_width=1,
            text_color="#475569",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=close_modal,
        )
        btn_cancel.pack(side="right", padx=(0, 0), pady=9)

    def _schedule_student_search(self, _event=None):
        if self._stu_search_job is not None:
            try:
                self.after_cancel(self._stu_search_job)
            except Exception:
                pass
        self._stu_search_job = self.after(250, self.refresh_student_list)

    def _lookup_student_by_code_entry(self, _event=None):
        code = self.entry_stu_code.get().strip()
        if not code:
            return
        selected_term = (
            self.term_var.get().strip()
            if hasattr(self, "term_var")
            else str(self.config.get("current_semester") or "")
        ) or None
        try:
            stu = self.db.get_student_by_code(code, term_code=selected_term)
        except TypeError:
            stu = self.db.get_student_by_code(code)
        if stu:
            self.entry_stu_name.delete(0, "end")
            self.entry_stu_name.insert(0, stu.get("full_name", ""))
            fac = stu.get("faculty") or self.faculties[0]
            dept = stu.get("major") or self.departments[0]
            cls_g = stu.get("class_group") or "ปวช.1/1"
            self.fac_var.set(fac)
            self.dept_var.set(dept)
            self.cls_var.set(cls_g)
            if hasattr(self, "opt_faculty"):
                self.opt_faculty.set(fac)
            if hasattr(self, "opt_dept"):
                self.opt_dept.set(dept)
            if hasattr(self, "opt_cls"):
                self.opt_cls.set(cls_g)

    def _search_students_dropdown(self, query: str) -> List[str]:
        q = (query or "").strip()
        cls_filter = self.filter_class_var.get() if hasattr(self, "filter_class_var") else "ทั้งหมด"
        lvl = cls_filter if cls_filter != "ทั้งหมด" else "ALL"
        yr_filter = self.filter_year_var.get() if hasattr(self, "filter_year_var") else "ทั้งหมด"
        yr = yr_filter if yr_filter != "ทั้งหมด" else "ALL"
        selected_term = (
            self.term_var.get().strip()
            if hasattr(self, "term_var")
            else str(self.config.get("current_semester") or "")
        ) or None

        try:
            stus = self.db.get_students(
                search=q,
                level_filter=lvl,
                year_level_filter=yr,
                term_code=selected_term,
                limit=self.STUDENT_DROPDOWN_LIMIT,
                offset=0,
            )
        except TypeError:
            stus = self.db.get_students(
                search=q,
                level_filter=lvl,
                year_level_filter=yr,
                limit=self.STUDENT_DROPDOWN_LIMIT,
                offset=0,
            )
        labels = []
        for s in stus:
            lbl = f"{s['student_code']}  —  {s['full_name']} ({s['class_group']})"
            self.student_map[lbl] = s
            labels.append(lbl)
        return labels or ["(ไม่พบรายชื่อนักศึกษาที่ค้นหา)"]

    def refresh_student_list(self):
        self._stu_search_job = None
        cls_filter = self.filter_class_var.get() if hasattr(self, "filter_class_var") else "ทั้งหมด"
        lvl = cls_filter if cls_filter != "ทั้งหมด" else "ALL"
        yr_filter = self.filter_year_var.get() if hasattr(self, "filter_year_var") else "ทั้งหมด"
        yr = yr_filter if yr_filter != "ทั้งหมด" else "ALL"
        search_txt = self.entry_stu_search.get().strip() if hasattr(self, "entry_stu_search") else ""
        selected_term = (
            self.term_var.get().strip()
            if hasattr(self, "term_var")
            else str(self.config.get("current_semester") or "")
        ) or None

        try:
            total_matching = self.db.count_students(
                search=search_txt, level_filter=lvl, year_level_filter=yr, term_code=selected_term
            )
            self.students = self.db.get_students(
                search=search_txt,
                level_filter=lvl,
                year_level_filter=yr,
                term_code=selected_term,
                limit=self.STUDENT_DROPDOWN_LIMIT,
                offset=0,
            )
        except TypeError:
            total_matching = self.db.count_students(search=search_txt, level_filter=lvl, year_level_filter=yr)
            self.students = self.db.get_students(
                search=search_txt,
                level_filter=lvl,
                year_level_filter=yr,
                limit=self.STUDENT_DROPDOWN_LIMIT,
                offset=0,
            )
        self.student_map.clear()
        labels = []
        for s in self.students:
            lbl = f"{s['student_code']}  —  {s['full_name']} ({s['class_group']})"
            self.student_map[lbl] = s
            labels.append(lbl)

        if not labels:
            labels = ["ไม่พบรายชื่อนักศึกษาที่ค้นหา"]
            if hasattr(self, "opt_student"):
                self.opt_student.configure(values=labels)
                self.stu_var.set(labels[0])
            return

        if total_matching > len(self.students):
            labels.append(
                f"--- แสดง {len(self.students):,} จาก {total_matching:,} คน (พิมพ์ค้นหาหรือเลือกห้องเรียนเพื่อกรองเพิ่ม) ---"
            )

        if hasattr(self, "opt_student"):
            self.opt_student.configure(values=labels)
            self.stu_var.set(labels[0])

    def on_select_student(self, label: str):
        if not label or label.startswith("---") or "(ไม่พบ" in label:
            return
        stu = self.student_map.get(label)
        if not stu:
            code_cand = label.split("—")[0].split("-")[0].strip()
            selected_term = (
                self.term_var.get().strip()
                if hasattr(self, "term_var")
                else str(self.config.get("current_semester") or "")
            ) or None
            try:
                stu = self.db.get_student_by_code(code_cand, term_code=selected_term)
            except TypeError:
                stu = self.db.get_student_by_code(code_cand)
        if not stu:
            return
        self.entry_stu_name.delete(0, "end")
        self.entry_stu_name.insert(0, stu.get("full_name", ""))
        self.entry_stu_code.delete(0, "end")
        self.entry_stu_code.insert(0, stu.get("student_code", ""))

        fac = stu.get("faculty") or self.faculties[0]
        dept = stu.get("major") or self.departments[0]
        cls_g = stu.get("class_group") or "ปวช.1/1"
        self.fac_var.set(fac)
        self.dept_var.set(dept)
        self.cls_var.set(cls_g)
        if hasattr(self, "opt_faculty"):
            self.opt_faculty.set(fac)
        if hasattr(self, "opt_dept"):
            self.opt_dept.set(dept)
        if hasattr(self, "opt_cls"):
            self.opt_cls.set(cls_g)

    def on_change_curriculum(self, curriculum_name: str):
        if "กำหนดเอง" in curriculum_name or "อื่นๆ" in curriculum_name:
            labels = ["(กำหนดชื่อรายการและจำนวนเงินเอง)"]
            self.current_catalog = []
            self.catalog_map.clear()
            if hasattr(self, "opt_fee_item"):
                self.opt_fee_item.configure(values=labels)
                self.fee_item_var.set(labels[0])
            self._render_fee_checklist()
            return

        flt = "ALL" if curriculum_name == "ทุกหลักสูตร" else curriculum_name
        self.current_catalog = self.db.get_fee_catalog(curriculum_filter=flt)
        self.catalog_map.clear()
        labels = []
        for f in self.current_catalog:
            lbl = f"{f['fee_name']} ({float(f['default_price']):,.2f} บ.)"
            self.catalog_map[lbl] = f
            self.catalog_map[f["fee_name"]] = f
            labels.append(lbl)

        self._render_fee_checklist()

        if not labels:
            labels = ["ไม่มีรายการในหลักสูตรนี้"]
            if hasattr(self, "opt_fee_item"):
                self.opt_fee_item.configure(values=labels)
                self.fee_item_var.set(labels[0])
            return

        if hasattr(self, "opt_fee_item"):
            self.opt_fee_item.configure(values=labels)
            self.fee_item_var.set(labels[0])
            self.on_select_fee_item(labels[0])

    def on_select_fee_item(self, label: str):
        fee = self.catalog_map.get(label)
        if not fee:
            return
        item_name = fee.get("fee_name", "")
        if hasattr(self, "entry_item_name"):
            self.entry_item_name.delete(0, "end")
            self.entry_item_name.insert(0, item_name)
        cred = float(fee.get("default_credits", 0))
        self.entry_qty.delete(0, "end")
        self.entry_qty.insert(0, f"{cred:.0f}" if cred > 0 else "0")
        self.entry_unit_price.delete(0, "end")
        self.entry_unit_price.insert(0, f"{float(fee.get('default_price', 0)):.2f}")
        self._update_line_total_preview()

    def _update_line_total_preview(self, _event=None):
        try:
            qty_s = self.entry_qty.get().strip().replace(",", "") if hasattr(self, "entry_qty") else "0"
            price_s = self.entry_unit_price.get().strip().replace(",", "") if hasattr(self, "entry_unit_price") else "0"
            q = float(qty_s or "0")
            p = float(price_s or "0")
            eff = q if q > 0 else 1.0
            tot = round(eff * p, 2)
            if hasattr(self, "lbl_item_total"):
                self.lbl_item_total.configure(text=f"฿{tot:,.2f}")
        except Exception:
            if hasattr(self, "lbl_item_total"):
                self.lbl_item_total.configure(text="฿0.00")

    def add_selected_fee_to_cart(self):
        item_name = ""
        if hasattr(self, "entry_item_name"):
            item_name = self.entry_item_name.get().strip()
        if not item_name and hasattr(self, "fee_item_var"):
            val = self.fee_item_var.get().strip()
            if val not in ("-", "ไม่มีรายการในหลักสูตรนี้", "(กำหนดชื่อรายการและจำนวนเงินเอง)"):
                fee = self.catalog_map.get(val)
                item_name = fee["fee_name"] if fee else val.split(" (")[0]

        if not item_name:
            target = getattr(self, "entry_item_name", getattr(self, "opt_fee_item", None))
            if target:
                highlight_missing_field(target, "กรุณาระบุชื่อรายการค่าธรรมเนียม", show_toast_msg=True)
            return

        try:
            qty = float(self.entry_qty.get().strip().replace(",", "") or "0")
            unit_price = float(self.entry_unit_price.get().strip().replace(",", "") or "0")
        except ValueError:
            highlight_missing_field(self.entry_unit_price, "กรุณาระบุจำนวนหน่วยกิตและราคาเป็นตัวเลข", show_toast_msg=True)
            return

        if unit_price < 0:
            highlight_missing_field(self.entry_unit_price, "ราคาไม่สามารถติดลบได้", show_toast_msg=True)
            return

        fee = self.catalog_map.get(item_name) or self.catalog_map.get(self.fee_item_var.get())
        fee_code = fee["fee_code"] if fee else "CUSTOM"
        curr_name = fee.get("curriculum_name", self.curriculum_var.get()) if fee else self.curriculum_var.get()

        eff_qty = qty if qty > 0 else 1.0
        line_total = round(eff_qty * unit_price, 2)

        self.cart_items.append(
            {
                "fee_code": fee_code,
                "curriculum_name": curr_name,
                "item_name": item_name,
                "quantity": qty,
                "unit_price": unit_price,
                "discount": 0.0,
                "line_total": line_total,
            }
        )
        self.refresh_cart_ui()
        if hasattr(self, "entry_item_name"):
            self.entry_item_name.delete(0, "end")
        self.entry_qty.delete(0, "end")
        self.entry_qty.insert(0, "0")
        self.entry_unit_price.delete(0, "end")
        self.entry_unit_price.insert(0, "0.00")
        if hasattr(self, "lbl_item_total"):
            self.lbl_item_total.configure(text="฿0.00")
        if hasattr(self, "entry_item_name"):
            self.entry_item_name.focus()

    def remove_selected_item(self):
        vals = self.table.get_selected_values()
        if not vals:
            if self.cart_items:
                self.cart_items.pop()
                self.refresh_cart_ui()
            return
        try:
            idx = int(vals[0]) - 1
            if 0 <= idx < len(self.cart_items):
                self.cart_items.pop(idx)
                self.refresh_cart_ui()
        except Exception:
            pass

    def reset_pos_form(self):
        self.cart_items.clear()
        self.refresh_cart_ui()
        self.refresh_next_receipt_no()
        self.entry_stu_code.delete(0, "end")
        self.entry_stu_name.delete(0, "end")
        if hasattr(self, "entry_item_name"):
            self.entry_item_name.delete(0, "end")
        if hasattr(self, "entry_qty"):
            self.entry_qty.delete(0, "end")
            self.entry_qty.insert(0, "0")
        if hasattr(self, "entry_unit_price"):
            self.entry_unit_price.delete(0, "end")
            self.entry_unit_price.insert(0, "0.00")

    def refresh_cart_ui(self):
        rows = []
        net_total = 0.0
        for idx, it in enumerate(self.cart_items, start=1):
            it["line_no"] = idx
            eff_q = float(it["quantity"]) if float(it["quantity"]) > 0 else 1.0
            line_tot = round(eff_q * float(it["unit_price"]), 2)
            it["line_total"] = line_tot
            net_total += line_tot
            q_display = f"{float(it['quantity']):,.0f}" if float(it["quantity"]) > 0 else "0"
            rows.append(
                (
                    [
                        str(idx),
                        it["item_name"],
                        q_display,
                        f"฿{float(it['unit_price']):,.2f}",
                        f"฿{line_tot:,.2f}",
                    ],
                    "PAID",
                )
            )
        self.table.set_rows(rows)
        try:
            # Dynamically compact Part 3 table height so 0-3 items never leave giant blank space
            dyn_rows = min(8, max(3, len(self.cart_items)))
            self.table.tree.configure(height=dyn_rows)
        except Exception:
            pass
        self.lbl_net_total.configure(text=f"ยอดรวมสุทธิ: ฿{net_total:,.2f} บาท")
        self.lbl_baht_text.configure(text=f"ตัวอักษร: ({thai_baht_text(net_total)})")
        if hasattr(self, "lbl_cart_count"):
            self.lbl_cart_count.configure(text=f"📋 {len(self.cart_items)} รายการ")
        if hasattr(self, "lbl_batch_cart_info"):
            self.lbl_batch_cart_info.configure(
                text=f"รายการในตาราง: {len(self.cart_items)} รายการ  |  ยอดรวมคนละ: ฿{net_total:,.2f} บาท ({thai_baht_text(net_total)})"
            )

    def save_receipt_only(self):
        """Saves receipt record into the database without prompting for file export."""
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if not SecurityManager.has_permission(role, "students.pay"):
            messagebox.showwarning(
                "ไม่มีสิทธิ์ออกใบเสร็จ",
                "สิทธิ์ผู้ใช้งานปัจจุบันของคุณไม่สามารถออกใบเสร็จรับเงินได้ (โหมดตรวจสอบอ่านอย่างเดียว)",
                parent=self.winfo_toplevel(),
            )
            return
        stu_code = self.entry_stu_code.get().strip()
        stu_name = self.entry_stu_name.get().strip()
        if not stu_name:
            highlight_missing_field(self.entry_stu_name, "กรุณากรอกชื่อผู้ชำระเงินในช่อง 'ได้รับเงินจาก'", show_toast_msg=True)
            return
        if not self.cart_items:
            messagebox.showwarning("ยังไม่มีรายการ", "กรุณากดปุ่ม '➕ เพิ่มรายการลงใบเสร็จ' อย่างน้อย 1 รายการ", parent=self.winfo_toplevel())
            return

        while True:
            rcp_no = self.get_current_receipt_no()
            rcp_prefix, _ = split_receipt_prefix_and_number(rcp_no)
            try:
                saved = self.db.issue_flexible_receipt(
                    student_code=stu_code or "EXTERNAL",
                    line_items=self.cart_items,
                    payment_method=self.pay_method_var.get(),
                    actor=self.session.username,
                    cashier_name=self.session.full_name,
                    role=self.session.role,
                    book_no=self.config.get("receipt_book_no", "7006"),
                    term_code=self.term_var.get(),
                    receipt_prefix=rcp_prefix,
                    receipt_no_override=rcp_no,
                    receipt_date_override=self.entry_date.get().strip(),
                    cashier_position=self.config.get("cashier_position", "ครู"),
                    custom_payer_name=stu_name,
                    custom_faculty=self.fac_var.get(),
                    custom_major=self.dept_var.get(),
                    custom_class_group=self.cls_var.get(),
                    start_no=self.config.get("receipt_no_start", "700605433"),
                    end_no=self.config.get("receipt_no_end", "700999999"),
                )
                break
            except ReceiptNumberError as rne:
                if not self._apply_receipt_number_resolution(rne):
                    return
            except Exception as e:
                messagebox.showerror("เกิดข้อผิดพลาดในการบันทึก", f"ไม่สามารถบันทึกข้อมูลได้:\n{e}", parent=self.winfo_toplevel())
                return

        try:
            # Auto-advance sequence and remember user-chosen prefix & number
            issued_no = saved.get("receipt_no", rcp_no)
            used_pfx, used_num = split_receipt_prefix_and_number(issued_no)
            next_num = format_next_receipt_number(used_num)
            self.config["receipt_prefix"] = used_pfx
            self.config["receipt_no_start"] = next_num
            save_config(self.config)

            saved_img_path = _safe_sync_single_receipt_image(
                self.db, self.config, issued_no, receipt_data=saved, overwrite=True
            )
            self._show_last_issued_banner(
                issued_no,
                f"✅ บันทึกใบเสร็จล่าสุดแล้ว: {issued_no} ({saved.get('full_name', '')})",
                image_path=saved_img_path,
            )

            want_print = messagebox.askyesno(
                "บันทึกข้อมูลสำเร็จ",
                f"บันทึกข้อมูลใบเสร็จรับเงินเรียบร้อยแล้ว!\n"
                f"• เลขที่ใบเสร็จ: {saved['receipt_no']}\n"
                f"• ผู้ชำระ: {saved['full_name']}\n"
                f"• ยอดสุทธิ: ฿{float(saved['net_total_amount']):,.2f} บาท\n\n"
                f"🖨️ ต้องการสร้างไฟล์และเปิดพิมพ์ใบเสร็จ (.pdf) ตอนนี้เลยหรือไม่?",
                parent=self.winfo_toplevel(),
            )
            if want_print:
                self._export_and_open_saved_receipt(saved)
            self.reset_pos_form()
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการบันทึก", f"ไม่สามารถบันทึกข้อมูลได้:\n{e}", parent=self.winfo_toplevel())

    def _export_and_open_saved_receipt(self, saved: Dict[str, Any]):
        out_dir = self.config.get("default_export_folder", os.getcwd())
        os.makedirs(out_dir, exist_ok=True)
        rcp_no = saved.get("receipt_no", "Receipt")
        stu_name = saved.get("full_name", "")
        safe_name = re.sub(r"[^\w\-_]", "_", stu_name) if stu_name else "Student"
        default_filename = f"Receipt_{rcp_no}_{safe_name}.pdf"

        save_path = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            title="เลือกตำแหน่งบันทึกไฟล์ใบเสร็จรับเงิน (.pdf)",
            initialdir=out_dir,
            initialfile=default_filename,
            defaultextension=".pdf",
            filetypes=[
                ("PDF Document (*.pdf)", "*.pdf"),
                ("Word Document (*.docx)", "*.docx"),
            ],
        )
        if not save_path:
            messagebox.showinfo(
                "ยกเลิกการพิมพ์",
                "ยกเลิกการส่งออกไฟล์ใบเสร็จ (ข้อมูลยังคงถูกบันทึกไว้ในระบบเรียบร้อยแล้ว สามารถสั่งพิมพ์ย้อนหลังได้ทุกเมื่อ)",
                parent=self.winfo_toplevel(),
            )
            return

        self.config["default_export_folder"] = os.path.dirname(save_path)
        save_config(self.config)
        self._refresh_export_folder_buttons()

        try:
            export_document_auto(
                save_path,
                saved,
                college_name=self.config.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
                metadata=self.config,
                is_batch=False,
            )
            saved_img_path = _safe_sync_single_receipt_image(
                self.db, self.config, rcp_no, receipt_data=saved, overwrite=True
            )
            self._show_last_issued_banner(
                rcp_no,
                f"✅ บันทึกภาพใบเสร็จล่าสุดแล้ว: {rcp_no} ({saved.get('full_name', '')})",
                image_path=saved_img_path,
            )
            open_ok = open_document_file(save_path, parent=self.winfo_toplevel())
            messagebox.showinfo(
                "ส่งออกเอกสารสำเร็จ",
                f"สร้างไฟล์ใบเสร็จเลขที่ {rcp_no} เรียบร้อยแล้วที่:\n{save_path}\n\n"
                + ("(ระบบได้เปิดไฟล์เอกสารขึ้นมาให้พร้อมพิมพ์เรียบร้อยแล้ว)" if open_ok else "(กรุณาเปิดไฟล์ดังกล่าวเพื่อสั่งพิมพ์)"),
                parent=self.winfo_toplevel(),
            )
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการพิมพ์ใบเสร็จ", f"ไม่สามารถสร้างหรือเปิดไฟล์เอกสารได้:\n{e}", parent=self.winfo_toplevel())

    def _refresh_export_folder_buttons(self):
        """Updates the export-folder button labels in both normal and batch POS bars."""
        label = format_export_folder_button_text(self.config)
        for attr in ("btn_export_folder_normal", "btn_export_folder_batch"):
            btn = getattr(self, attr, None)
            if btn is not None:
                btn.configure(text=label)

    def _pick_export_folder(self):
        """Lets the cashier pick the default folder for saving exported receipts."""
        choose_export_folder(
            self.winfo_toplevel(),
            self.config,
            on_updated=lambda _: self._refresh_export_folder_buttons(),
        )

    def issue_receipt_and_export(self):
        """Saves receipt record into the database AND exports official PDF matching EX."""
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if not SecurityManager.has_permission(role, "students.pay"):
            messagebox.showwarning(
                "ไม่มีสิทธิ์ออกใบเสร็จ",
                "สิทธิ์ผู้ใช้งานปัจจุบันของคุณไม่สามารถออกใบเสร็จรับเงินได้ (โหมดตรวจสอบอ่านอย่างเดียว)",
                parent=self.winfo_toplevel(),
            )
            return
        stu_code = self.entry_stu_code.get().strip()
        stu_name = self.entry_stu_name.get().strip()
        if not stu_name:
            highlight_missing_field(self.entry_stu_name, "กรุณากรอกชื่อผู้ชำระเงินในช่อง 'ได้รับเงินจาก'", show_toast_msg=True)
            return
        if not self.cart_items:
            messagebox.showwarning("ยังไม่มีรายการในใบเสร็จ", "กรุณากดปุ่ม '➕ เพิ่มรายการลงใบเสร็จ' อย่างน้อย 1 รายการ", parent=self.winfo_toplevel())
            return

        rcp_no = self.get_current_receipt_no()
        out_dir = self.config.get("default_export_folder", os.getcwd())
        os.makedirs(out_dir, exist_ok=True)
        safe_name = re.sub(r"[^\w\-_]", "_", stu_name) if stu_name else "Student"
        default_filename = f"Receipt_{rcp_no}_{safe_name}.pdf"

        save_path = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            title="เลือกตำแหน่งบันทึกไฟล์ใบเสร็จรับเงิน (.pdf)",
            initialdir=out_dir,
            initialfile=default_filename,
            defaultextension=".pdf",
            filetypes=[
                ("PDF Document (*.pdf)", "*.pdf"),
                ("Word Document (*.docx)", "*.docx"),
            ],
        )
        if not save_path:
            messagebox.showinfo(
                "ยกเลิกการออกใบเสร็จ",
                "คุณได้ยกเลิกการเลือกตำแหน่งบันทึกไฟล์ ข้อมูลใบเสร็จจึงยังไม่ถูกบันทึกและยังไม่มีการพิมพ์เอกสาร",
                parent=self.winfo_toplevel(),
            )
            return

        self.config["default_export_folder"] = os.path.dirname(save_path)
        save_config(self.config)
        self._refresh_export_folder_buttons()

        while True:
            rcp_no = self.get_current_receipt_no()
            rcp_prefix, _ = split_receipt_prefix_and_number(rcp_no)
            try:
                saved = self.db.issue_flexible_receipt(
                    student_code=stu_code or "EXTERNAL",
                    line_items=self.cart_items,
                    payment_method=self.pay_method_var.get(),
                    actor=self.session.username,
                    cashier_name=self.session.full_name,
                    role=self.session.role,
                    book_no=self.config.get("receipt_book_no", "7006"),
                    term_code=self.term_var.get(),
                    receipt_prefix=rcp_prefix,
                    receipt_no_override=rcp_no,
                    receipt_date_override=self.entry_date.get().strip(),
                    cashier_position=self.config.get("cashier_position", "ครู"),
                    custom_payer_name=stu_name,
                    custom_faculty=self.fac_var.get(),
                    custom_major=self.dept_var.get(),
                    custom_class_group=self.cls_var.get(),
                    start_no=self.config.get("receipt_no_start", "700605433"),
                    end_no=self.config.get("receipt_no_end", "700999999"),
                )
                break
            except ReceiptNumberError as rne:
                if not self._apply_receipt_number_resolution(rne):
                    return
            except Exception as e:
                messagebox.showerror("เกิดข้อผิดพลาดในการออกใบเสร็จ", f"ไม่สามารถออกใบเสร็จได้:\n{e}", parent=self.winfo_toplevel())
                return

        try:
            # Auto-advance sequence and remember user-chosen prefix & number
            issued_no = saved.get("receipt_no", rcp_no)
            used_pfx, used_num = split_receipt_prefix_and_number(issued_no)
            next_num = format_next_receipt_number(used_num)
            self.config["receipt_prefix"] = used_pfx
            self.config["receipt_no_start"] = next_num
            save_config(self.config)

            export_document_auto(
                save_path,
                saved,
                college_name=self.config.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
                metadata=self.config,
                is_batch=False,
            )

            saved_img_path = _safe_sync_single_receipt_image(
                self.db, self.config, issued_no, receipt_data=saved, overwrite=True
            )
            self._show_last_issued_banner(
                issued_no,
                f"✅ บันทึกภาพใบเสร็จล่าสุดแล้ว: {issued_no} ({saved.get('full_name', '')})",
                image_path=saved_img_path,
            )

            open_ok = open_document_file(save_path, parent=self.winfo_toplevel())

            messagebox.showinfo(
                "ออกใบเสร็จสำเร็จ",
                f"เลขที่ใบเสร็จ: {saved['receipt_no']}\n"
                f"ผู้ชำระ: {saved['full_name']}\n"
                f"ยอดสุทธิ: ฿{float(saved['net_total_amount']):,.2f} บาท\n\n"
                f"ไฟล์ใบเสร็จบันทึกอยู่ที่:\n{save_path}\n\n"
                + ("(ระบบได้เปิดไฟล์เอกสารขึ้นมาให้พร้อมพิมพ์เรียบร้อยแล้ว)" if open_ok else "(กรุณาเปิดไฟล์ดังกล่าวเพื่อสั่งพิมพ์)"),
                parent=self.winfo_toplevel(),
            )
            self.reset_pos_form()
        except PermissionError as pe:
            messagebox.showerror(
                "บันทึกไฟล์ไม่สำเร็จ (ไฟล์ถูกเปิดใช้งานอยู่)",
                f"ไม่สามารถเขียนทับไฟล์ได้:\n{save_path}\n\n"
                f"⚠️ ไฟล์นี้กำลังถูกเปิดใช้งานอยู่ในโปรแกรมอื่น (เช่น Adobe Acrobat, Edge, หรือ Word)\n"
                f"กรุณาปิดโปรแกรมดังกล่าวก่อน แล้วกดออกใบเสร็จใหม่อีกครั้ง",
                parent=self.winfo_toplevel(),
            )
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการออกใบเสร็จ", f"ไม่สามารถออกใบเสร็จได้:\n{e}", parent=self.winfo_toplevel())

    # ------------------------------------------------------------------
    # BATCH IMPORT & FEE PRESET HELPERS
    # ------------------------------------------------------------------
    def import_and_issue_batch(self):
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if not SecurityManager.has_permission(role, "students.pay") or not SecurityManager.has_permission(role, "students.manage"):
            messagebox.showwarning(
                "ไม่มีสิทธิ์ดำเนินการ",
                "สิทธิ์ผู้ใช้งานปัจจุบันของคุณไม่สามารถนำเข้ารายชื่อหรือออกใบเสร็จรับเงินยกห้องได้",
                parent=self.winfo_toplevel(),
            )
            return
        active_items = self.cart_items if self.cart_items else self.batch_base_items
        if not active_items:
            messagebox.showwarning(
                "ไม่มีรายการในใบเสร็จ",
                "กรุณาเพิ่มรายการค่าธรรมเนียมก่อนนำเข้าเพื่อออกใบเสร็จ",
            )
            return
        file_path = filedialog.askopenfilename(
            title="เลือกไฟล์รายชื่อนักศึกษา (Excel .xlsx หรือ .csv)",
            filetypes=[("Excel / CSV Files", "*.xlsx *.csv")],
        )
        if not file_path:
            return
        res = self.db.bulk_import_students(
            file_path=file_path,
            actor=self.session.username,
            role=self.session.role,
            default_faculty=self.fac_var.get(),
            default_major=self.dept_var.get(),
            default_class_group=self.cls_var.get(),
        )
        codes = res.get("student_codes", [])
        if not codes:
            messagebox.showwarning("ไม่พบข้อมูล", "ไม่พบรายชื่อนักศึกษาในไฟล์ที่เลือก")
            return
        self.refresh_student_list()
        imported_students = self.db.get_students_by_codes(codes)
        net_total = sum(float(i["line_total"]) for i in active_items)
        if not messagebox.askyesno(
            "นำเข้ารายชื่อสำเร็จ",
            f"นำเข้ารายชื่อสำเร็จ {len(imported_students)} คน!\nยอดคนละ ฿{net_total:,.2f} บาท\nต้องการออกใบเสร็จให้ทุกคนทันทีหรือไม่?",
        ):
            return
        self._run_batch_issue_and_export(
            parent_widget=self,
            students_list=imported_students,
            line_items=active_items,
            payment_method=self.pay_method_var.get(),
            term_code=self.term_var.get(),
            receipt_date_override=self.entry_date.get().strip(),
            label_tag="ImportedClass",
            after_success=self.reset_pos_form,
        )

    def load_fee_preset(self, preset_key: Any):
        self.cart_items.clear()
        preset_title = str(preset_key)
        db_preset = self.db.get_fee_preset(preset_key) if hasattr(self.db, "get_fee_preset") else None
        if db_preset and db_preset.get("items"):
            preset_title = str(db_preset.get("preset_name") or preset_key)
            self.cart_items = [dict(it) for it in db_preset["items"]]
        elif preset_key in ("VC1", "VC2"):
            # Fallback if DB does not have seeded preset yet
            preset_title = "ชุด ปวช. มาตรฐาน"
            self.cart_items = get_default_vc_fee_preset()
        elif preset_key == "HVC1":
            preset_title = "ชุด ปวส. มาตรฐาน"
            self.cart_items = [
                {
                    "fee_code": "MAINT",
                    "curriculum_name": "หลักสูตรในระบบ-ปวส",
                    "item_name": "ค่าบำรุงการศึกษา",
                    "quantity": 0.0,
                    "unit_price": 650.0,
                    "discount": 0.0,
                    "line_total": 650.0,
                },
                {
                    "fee_code": "NET_HVC",
                    "curriculum_name": "หลักสูตรในระบบ-ปวส",
                    "item_name": "ค่าบริการอินเตอร์เน็ตและเทคโนโลยี",
                    "quantity": 0.0,
                    "unit_price": 400.0,
                    "discount": 0.0,
                    "line_total": 400.0,
                },
                {
                    "fee_code": "SPEC_TCH",
                    "curriculum_name": "หลักสูตรในระบบ-ปวส",
                    "item_name": "ค่าจ้างครูผู้เชี่ยวชาญเฉพาะทาง",
                    "quantity": 0.0,
                    "unit_price": 500.0,
                    "discount": 0.0,
                    "line_total": 500.0,
                },
            ]
        elif preset_key == "WORKSHOP":
            preset_title = "ชุดค่าวัสดุฝึก"
            self.cart_items = [
                {
                    "fee_code": "MAT",
                    "curriculum_name": "ค่าวัสดุฝึกสำเร็จรูป",
                    "item_name": "ค่าวัสดุฝึกสำเร็จรูปและอุปกรณ์ภาคปฏิบัติ",
                    "quantity": 1.0,
                    "unit_price": 600.0,
                    "discount": 0.0,
                    "line_total": 600.0,
                }
            ]

        self.refresh_cart_ui()
        net = sum(i["line_total"] for i in self.cart_items)
        try:
            show_toast(
                self.winfo_toplevel(),
                f"โหลด '{preset_title}' แล้ว",
                f"เพิ่ม {len(self.cart_items)} รายการ รวม ฿{net:,.2f} บาท",
                kind="success",
            )
        except Exception:
            pass

    def open_batch_class_modal(self):
        """Switches to Dedicated Batch Classroom View if available, or Batch Mode."""
        if self.on_navigate:
            self.on_navigate("batch_pos")
            return
        self.set_mode("batch")

    def _run_batch_issue_and_export(
        self,
        *,
        parent_widget: Any,
        students_list: List[Dict[str, Any]],
        line_items: List[Dict[str, Any]],
        payment_method: str,
        term_code: str,
        receipt_date_override: str,
        label_tag: str,
        room_display: Optional[str] = None,
        total_amount: Optional[float] = None,
        after_success: Optional[Callable[[], Any]] = None,
    ):
        """Shared batch receipt issuance, document export, sequence advance, and gallery sync workflow."""
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if not SecurityManager.has_permission(role, "students.pay"):
            messagebox.showwarning(
                "ไม่มีสิทธิ์ออกใบเสร็จ",
                "สิทธิ์ผู้ใช้งานปัจจุบันของคุณไม่สามารถออกใบเสร็จรับเงินยกห้องได้ (โหมดตรวจสอบอ่านอย่างเดียว)",
                parent=parent_widget,
            )
            return
        out_dir = self.config.get("default_export_folder", os.getcwd())
        os.makedirs(out_dir, exist_ok=True)
        safe_tag = label_tag.replace("/", "-").replace(" ", "_")
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        default_filename = f"BatchReceipts_{safe_tag}_{len(students_list)}students_{stamp}.pdf"

        save_path = filedialog.asksaveasfilename(
            parent=parent_widget,
            title="เลือกตำแหน่งบันทึกไฟล์ใบเสร็จยกห้อง (.pdf)",
            initialdir=out_dir,
            initialfile=default_filename,
            defaultextension=".pdf",
            filetypes=[
                ("PDF Document (*.pdf)", "*.pdf"),
                ("Word Document (*.docx)", "*.docx"),
            ],
        )
        if not save_path:
            messagebox.showinfo(
                "ยกเลิกการออกใบเสร็จยกห้อง",
                "คุณได้ยกเลิกการเลือกตำแหน่งบันทึกไฟล์ เอกสารจึงยังไม่ถูกบันทึกหรือพิมพ์",
                parent=parent_widget,
            )
            return

        self.config["default_export_folder"] = os.path.dirname(save_path)
        save_config(self.config)
        self._refresh_export_folder_buttons()

        while True:
            try:
                issued_list = self.db.issue_batch_class_receipts(
                    students_list=students_list,
                    line_items=line_items,
                    payment_method=payment_method,
                    actor=self.session.username,
                    cashier_name=self.session.full_name,
                    role=self.session.role,
                    term_code=term_code,
                    book_no=self.config.get("receipt_book_no", "7006"),
                    cashier_position=self.config.get("cashier_position", "ครู"),
                    receipt_prefix=self.config.get("receipt_prefix", ""),
                    start_no=self.config.get("receipt_no_start", "700605433"),
                    end_no=self.config.get("receipt_no_end", "700999999"),
                    receipt_date_override=receipt_date_override,
                )
                break
            except ReceiptNumberError as rne:
                if not self._apply_receipt_number_resolution(rne, parent=parent_widget):
                    return
            except Exception as e:
                messagebox.showerror("เกิดข้อผิดพลาด", f"ไม่สามารถออกใบเสร็จยกห้องได้:\n{e}", parent=parent_widget)
                return

        try:
            export_document_auto(
                save_path,
                issued_list,
                college_name=self.config.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
                metadata=self.config,
                is_batch=True,
            )

            first_no = issued_list[0]["receipt_no"]
            last_no = issued_list[-1]["receipt_no"]
            used_pfx, used_num = split_receipt_prefix_and_number(last_no)
            next_num = format_next_receipt_number(used_num)
            self.config["receipt_prefix"] = used_pfx
            self.config["receipt_no_start"] = next_num
            save_config(self.config)
            batch_sync = _safe_sync_batch_receipt_images(self.db, self.config, issued_list, overwrite=False)
            first_img = _extract_first_synced_path(batch_sync, first_no)
            room_txt = f" {room_display}" if room_display else ""
            self._show_last_issued_banner(
                first_no,
                f"✅ บันทึกภาพใบเสร็จยกห้อง{room_txt}เข้าคลังภาพแล้ว ({len(issued_list)} ฉบับ: {first_no} – {last_no})",
                image_path=first_img,
            )
            if callable(after_success):
                after_success()

            open_ok = open_document_file(save_path, parent=parent_widget)
            if room_display and total_amount is not None:
                msg_body = (
                    f"ออกใบเสร็จให้นักศึกษาห้อง {room_display} สำเร็จครบถ้วน!\n\n"
                    f"จำนวนที่ออก: {len(issued_list)} ฉบับ\n"
                    f"เลขที่ใบเสร็จ: {first_no} ถึง {last_no}\n"
                    f"ยอดรวมทั้งสิ้น: ฿{total_amount:,.2f} บาท\n\n"
                    f"ไฟล์ใบเสร็จรวมพร้อมพิมพ์อยู่ที่:\n{save_path}\n\n"
                )
            else:
                msg_body = (
                    f"ออกใบเสร็จครบทั้งห้องจำนวน: {len(issued_list)} ฉบับ\n"
                    f"เลขที่ใบเสร็จ: {first_no} ถึง {last_no}\n\n"
                    f"ไฟล์ใบเสร็จรวมทั้งห้องพร้อมพิมพ์บันทึกอยู่ที่:\n{save_path}\n\n"
                )
            messagebox.showinfo(
                "ออกใบเสร็จยกห้องสำเร็จ!",
                msg_body + ("(ระบบได้เปิดไฟล์เอกสารขึ้นมาให้พร้อมพิมพ์เรียบร้อยแล้ว)" if open_ok else ""),
                parent=parent_widget,
            )
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาด", f"ไม่สามารถออกใบเสร็จยกห้องได้:\n{e}", parent=parent_widget)

    def _execute_batch_receipts(self, parent_widget, students_list: List[Dict[str, Any]], label_tag: str):
        self._run_batch_issue_and_export(
            parent_widget=parent_widget,
            students_list=students_list,
            line_items=self.cart_items,
            payment_method=self.pay_method_var.get(),
            term_code=self.term_var.get(),
            receipt_date_override=self.entry_date.get().strip(),
            label_tag=label_tag,
            after_success=self.reset_pos_form,
        )

