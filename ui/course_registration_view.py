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
# VIEW 5: COURSE REGISTRATION CARD VIEW (บัตรลงทะเบียนรายวิชา อศท.28 + ชุดรายวิชา)
# ==============================================================================
class CourseRegistrationView(ctk.CTkFrame):
    """
    Course Registration, Reusable Course Sets & Official 'บัตรลงทะเบียนรายวิชา (อศท.28)':
    - Guided 3-step Flow: ① เพิ่มนักศึกษา -> ② จัดรายวิชา / เซ็ทวิชาทั้งห้อง -> ③ ออกใบเสร็จรับเงิน
    - Multi-select Course Checklist Modal (ติ๊กเลือกหลายวิชาพร้อมกัน + เพิ่มวิชา/หน่วยกิตใหม่เข้าคลังได้ทันที)
    - Reusable Course Sets (กลุ่ม/ชุดรายวิชา เช่น 'ปวช.1 คอมพิวเตอร์โปรแกรมเมอร์ ปี 2569') ใช้ซ้ำทั้งห้องได้ในคลิกเดียว
    - Direct shortcut to Settings -> Fee Catalog / Credits (ตั้งค่าหน่วยกิตและค่าธรรมเนียม)
    - Exports Official 'บัตรลงทะเบียนรายวิชา (อศท.28)' (.pdf / .docx)
    """

    def __init__(
        self,
        parent,
        db: DatabaseManager,
        session: UserSession,
        config: Dict[str, Any],
        on_navigate: Optional[Callable[[str], None]] = None,
    ):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.session = session
        self.config = config
        self.on_navigate = on_navigate

        self.STUDENT_DROPDOWN_LIMIT = 200
        self._stu_search_job: Optional[str] = None
        self.students: List[Dict[str, Any]] = []
        self.student_map: Dict[str, Dict[str, Any]] = {}
        self.course_catalog: List[Dict[str, Any]] = self.db.get_course_catalog()
        self.course_map: Dict[str, Dict[str, Any]] = {}
        self.course_sets: List[Dict[str, Any]] = []
        self.course_set_map: Dict[str, Dict[str, Any]] = {}
        self.registered_courses: List[Dict[str, Any]] = []

        _role = getattr(self.session, "role", "") if self.session is not None else ""
        self._can_manage: bool = SecurityManager.has_permission(_role, "students.manage")

        # ------------------------------------------------------------------
        # HEADER
        # ------------------------------------------------------------------
        header = SectionHeader(
            self,
            "ทะเบียนวิชา & ชุดรายวิชา (อศท.28)",
            "ติ๊กเลือกรายวิชาไว จัดกลุ่มชุดรายวิชาใช้ซ้ำทั้งห้อง และพิมพ์บัตรลงทะเบียนรายวิชา (อศท.28)",
        )
        header.pack(fill="x", pady=(0, 8))

        self.btn_open_checklist = header.add_action_button(
            "☑️ ติ๊กเลือกรายวิชาหลายวิชา",
            self.open_course_checklist_modal,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
        )
        self.btn_manage_sets = header.add_action_button(
            "📦 จัดการชุดรายวิชา (เซ็ท)",
            self.open_course_set_manager_modal,
            fg_color="#0F766E",
            hover_color="#115E59",
            text_color="#FFFFFF",
        )
        self.btn_go_credits = header.add_action_button(
            "⚙️ ตั้งค่าหน่วยกิต/ค่าธรรมเนียม",
            self.go_to_fee_credits_settings,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
        )
        header.add_action_button(
            "โหลดต้นฉบับ (11 วิชา)",
            self.load_default_ex_courses,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        )

        # ------------------------------------------------------------------
        # WORKFLOW STEPPER BAR (Flow: 1 เพิ่มนักศึกษา -> 2 จัดรายวิชา/เซ็ท -> 3 ออกใบเสร็จ)
        # ------------------------------------------------------------------
        flow_bar = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color="#EFF6FF",
            border_width=1,
            border_color="#BFDBFE",
        )
        flow_bar.pack(side="top", fill="x", pady=(0, 8))

        fl_in = ctk.CTkFrame(flow_bar, fg_color="transparent")
        fl_in.pack(fill="x", padx=14, pady=6)

        ctk.CTkLabel(
            fl_in,
            text="ขั้นตอนการทำงาน:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color="#1E3A8A",
        ).pack(side="left", padx=(0, 10))

        self.btn_flow_students = ctk.CTkButton(
            fl_in,
            text="① เพิ่ม/จัดการนักศึกษา",
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#FFFFFF",
            hover_color="#DBEAFE",
            border_width=1,
            border_color="#93C5FD",
            text_color="#1D4ED8",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=lambda: self._navigate("students"),
        )
        self.btn_flow_students.pack(side="left", padx=(0, 6))

        ctk.CTkLabel(fl_in, text="➔", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color="#3B82F6").pack(side="left", padx=(0, 6))

        ctk.CTkLabel(
            fl_in,
            text=" ② จัดรายวิชา / สร้างเซ็ททั้งห้อง (กำลังทำ) ",
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
        ).pack(side="left", padx=(0, 6))

        ctk.CTkLabel(fl_in, text="➔", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color="#3B82F6").pack(side="left", padx=(0, 6))

        self.btn_flow_pos = ctk.CTkButton(
            fl_in,
            text="③ ออกใบเสร็จ (เดี่ยว)",
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#FFFFFF",
            hover_color="#DBEAFE",
            border_width=1,
            border_color="#93C5FD",
            text_color="#1D4ED8",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=lambda: self._navigate("pos:normal"),
        )
        self.btn_flow_pos.pack(side="left", padx=(0, 6))

        self.btn_flow_batch = ctk.CTkButton(
            fl_in,
            text="🏫 ออกใบเสร็จทั้งห้อง",
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#FFFFFF",
            hover_color="#DBEAFE",
            border_width=1,
            border_color="#93C5FD",
            text_color="#1D4ED8",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=lambda: self._navigate("batch_pos"),
        )
        self.btn_flow_batch.pack(side="left")

        # ------------------------------------------------------------------
        # BOTTOM BAR: Total Credits + Save / Print อศท.28 Buttons
        # ------------------------------------------------------------------
        btm_bar = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER_STRONG,
        )
        btm_bar.pack(side="bottom", fill="x", pady=(10, 0))

        btm_in = ctk.CTkFrame(btm_bar, fg_color="transparent")
        btm_in.pack(fill="x", padx=18, pady=10)

        self.lbl_totals = ctk.CTkLabel(
            btm_in,
            text="รวม: ท. 0 | ป. 0 | นก. 0  •  ค่าธรรมเนียม ฿1,130.00",
            font=(AppTheme.FONT_FAMILY, 14, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        )
        self.lbl_totals.pack(side="left")

        btn_box = ctk.CTkFrame(btm_in, fg_color="transparent")
        btn_box.pack(side="right")

        self.reg_style_var = ctk.StringVar(value=_style_label_from_code(self.config.get("bill_template_style", "CLASSIC")))
        make_dropdown(
            btn_box,
            values=TEMPLATE_STYLE_OPTIONS,
            variable=self.reg_style_var,
            width=185,
            height=AppTheme.CTRL_H_MD,
            command=self._on_change_reg_style,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_box,
            text="ลบวิชาที่เลือก",
            width=102,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.remove_selected_course,
        ).pack(side="left", padx=(0, 6))

        self.btn_save_only = ctk.CTkButton(
            btn_box,
            text="💾 บันทึกรายวิชา",
            width=130,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.save_registered_courses_only,
        )
        self.btn_save_only.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_box,
            text="บันทึก & พิมพ์ อศท.28 (.pdf)",
            width=215,
            height=AppTheme.CTRL_H_LG,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.save_and_export_registration_card,
        ).pack(side="left")

        # ------------------------------------------------------------------
        # STEP 1: Student & Curriculum Metadata Card
        # ------------------------------------------------------------------
        stu_card = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        stu_card.pack(side="top", fill="x", pady=(0, 8))
        self.registration_form = stu_card

        r_search = ctk.CTkFrame(stu_card, fg_color="transparent")
        r_search.pack(fill="x", padx=16, pady=(10, 6))

        ctk.CTkLabel(
            r_search,
            text="🔍 ค้นหานักศึกษา:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        ).pack(side="left", padx=(0, 6))

        self.ent_stu_search = make_entry(
            r_search,
            width=170,
            height=36,
            bold=False,
            placeholder_text="พิมพ์รหัส หรือ ชื่อ...",
        )
        self.ent_stu_search.pack(side="left", padx=(0, 12))
        self.ent_stu_search.bind("<KeyRelease>", self._schedule_student_search)

        ctk.CTkLabel(
            r_search,
            text="เลือกนักศึกษา:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        ).pack(side="left", padx=(0, 8))

        self.stu_var = ctk.StringVar(value="-")
        self.opt_stu = make_dropdown(
            r_search,
            values=["-"],
            variable=self.stu_var,
            height=36,
            font_size=13,
            command=self.on_select_student,
            on_search=self._search_students_dropdown,
        )
        self.opt_stu.pack(side="left", fill="x", expand=True)

        info_panel = ctk.CTkFrame(stu_card, fg_color="transparent", border_width=0)
        info_panel.pack(fill="x", padx=16, pady=(0, 10))

        # แถว 1: รหัสนักศึกษา | ชื่อ-นามสกุล | ระดับชั้น
        r1_grid = ctk.CTkFrame(info_panel, fg_color="transparent")
        r1_grid.pack(fill="x", pady=(2, 4))
        r1_grid.grid_columnconfigure(1, weight=0)
        r1_grid.grid_columnconfigure(3, weight=1)
        r1_grid.grid_columnconfigure(5, weight=0)

        ctk.CTkLabel(r1_grid, text="รหัสนักศึกษา:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT).grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        self.ent_code = make_entry(r1_grid, width=130, height=34, font_size=13, bold=True)
        self.ent_code.grid(row=0, column=1, sticky="w", padx=(0, 14), pady=2)
        self.ent_code.bind("<Return>", self._lookup_student_by_code_entry)
        self.ent_code.bind("<FocusOut>", self._lookup_student_by_code_entry)

        ctk.CTkLabel(r1_grid, text="ชื่อ-นามสกุล:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT).grid(row=0, column=2, sticky="w", padx=(0, 6), pady=2)
        self.ent_name = make_entry(r1_grid, height=34, font_size=13, bold=True)
        self.ent_name.grid(row=0, column=3, sticky="ew", padx=(0, 14), pady=2)

        ctk.CTkLabel(r1_grid, text="ระดับชั้น/ห้อง:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT).grid(row=0, column=4, sticky="w", padx=(0, 6), pady=2)
        self.ent_cls = make_entry(r1_grid, width=110, height=34, font_size=13)
        self.ent_cls.grid(row=0, column=5, sticky="e", pady=2)

        # แถว 2: สาขาวิชา | ประเภทวิชา | กลุ่มอาชีพ | ปีการศึกษา
        r2_grid = ctk.CTkFrame(info_panel, fg_color="transparent")
        r2_grid.pack(fill="x", pady=(2, 2))
        r2_grid.grid_columnconfigure(1, weight=1)
        r2_grid.grid_columnconfigure(3, weight=1)
        r2_grid.grid_columnconfigure(5, weight=1)
        r2_grid.grid_columnconfigure(7, weight=0)

        ctk.CTkLabel(r2_grid, text="สาขาวิชา:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT).grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        self.ent_major = make_entry(r2_grid, height=34, font_size=13)
        self.ent_major.grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=2)

        ctk.CTkLabel(r2_grid, text="ประเภทวิชา:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT).grid(row=0, column=2, sticky="w", padx=(0, 6), pady=2)
        self.ent_subj_type = make_entry(r2_grid, height=34, font_size=12, bold=False)
        self.ent_subj_type.grid(row=0, column=3, sticky="ew", padx=(0, 12), pady=2)
        self.ent_subj_type.insert(0, "อุตสาหกรรมดิจิทัลและเทคโนโลยีสารสนเทศ")

        ctk.CTkLabel(r2_grid, text="กลุ่มอาชีพ:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT).grid(row=0, column=4, sticky="w", padx=(0, 6), pady=2)
        self.ent_career = make_entry(r2_grid, height=34, font_size=12, bold=False)
        self.ent_career.grid(row=0, column=5, sticky="ew", padx=(0, 12), pady=2)
        self.ent_career.insert(0, "ธุรกิจดิจิทัลและพาณิชย์อิเล็กทรอนิกส์")

        ctk.CTkLabel(r2_grid, text="ปีการศึกษา:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT).grid(row=0, column=6, sticky="w", padx=(0, 6), pady=2)
        self.ent_year = make_entry(r2_grid, width=72, height=34, font_size=13)
        self.ent_year.grid(row=0, column=7, sticky="e", pady=2)
        self.ent_year.insert(0, str(self.config.get("fiscal_year", get_current_buddhist_year())))

        # ------------------------------------------------------------------
        # STEP 2: COURSE SET BAR (กลุ่มรายวิชาใช้ซ้ำทั้งห้อง) + QUICK MULTI-SELECT
        # ------------------------------------------------------------------
        set_card = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color="#F0FDF4",
            border_width=1,
            border_color="#BBF7D0",
        )
        set_card.pack(side="top", fill="x", pady=(0, 8))

        sc_in = ctk.CTkFrame(set_card, fg_color="transparent")
        sc_in.pack(fill="x", padx=14, pady=8)

        ctk.CTkLabel(
            sc_in,
            text="📦 ชุดรายวิชา (เซ็ทใช้ซ้ำทั้งห้อง):",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color="#166534",
        ).pack(side="left", padx=(0, 8))

        self.course_set_var = ctk.StringVar(value="-")
        self.opt_course_set = make_dropdown(
            sc_in,
            values=["-"],
            variable=self.course_set_var,
            width=300,
            height=34,
            font_size=12,
        )
        self.opt_course_set.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.btn_load_set = ctk.CTkButton(
            sc_in,
            text="⚡ โหลดชุดนี้",
            width=105,
            height=34,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#15803D",
            hover_color="#166534",
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.load_selected_course_set,
        )
        self.btn_load_set.pack(side="left", padx=(0, 6))

        self.btn_apply_set_room = ctk.CTkButton(
            sc_in,
            text="🏫 ใช้ชุดนี้กับทั้งห้อง",
            width=148,
            height=34,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.open_apply_set_to_room_modal,
        )
        self.btn_apply_set_room.pack(side="left", padx=(0, 6))

        self.btn_save_as_set = ctk.CTkButton(
            sc_in,
            text="💾 บันทึกตารางเป็นชุดใหม่",
            width=160,
            height=34,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#FFFFFF",
            hover_color="#DCFCE7",
            border_width=1,
            border_color="#86EFAC",
            text_color="#166534",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.open_save_current_as_set_modal,
        )
        self.btn_save_as_set.pack(side="left")

        # ------------------------------------------------------------------
        # STEP 3: QUICK SINGLE / CUSTOM COURSE ENTRY BAR (ยังคงเพิ่มเองได้เร็ว)
        # ------------------------------------------------------------------
        add_bar = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        add_bar.pack(side="top", fill="x", pady=(0, 8))

        ab_in = ctk.CTkFrame(add_bar, fg_color="transparent")
        ab_in.pack(fill="x", padx=14, pady=8)

        ctk.CTkButton(
            ab_in,
            text="☑️ ติ๊กเลือกหลายวิชา",
            width=150,
            height=34,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.open_course_checklist_modal,
        ).pack(side="left", padx=(0, 10))

        self.course_pick_var = ctk.StringVar(value="-")
        self.opt_course_pick = make_dropdown(
            ab_in,
            values=["-"],
            variable=self.course_pick_var,
            width=210,
            height=34,
            font_size=12,
            command=self.on_pick_catalog_course,
        )
        self.opt_course_pick.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(ab_in, text="รหัส:", font=(AppTheme.FONT_FAMILY, 12), text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(side="left", padx=(0, 3))
        self.ent_c_code = make_entry(ab_in, width=95, height=34, font_size=12)
        self.ent_c_code.pack(side="left", padx=(0, 6))

        ctk.CTkLabel(ab_in, text="ชื่อวิชา:", font=(AppTheme.FONT_FAMILY, 12), text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(side="left", padx=(0, 3))
        self.ent_c_name = make_entry(ab_in, width=155, height=34, font_size=12)
        self.ent_c_name.pack(side="left", fill="x", expand=True, padx=(0, 6))

        ctk.CTkLabel(ab_in, text="ท.:", font=(AppTheme.FONT_FAMILY, 12), text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(side="left", padx=(0, 2))
        self.ent_c_t = make_entry(ab_in, width=38, height=34, font_size=12)
        self.ent_c_t.pack(side="left", padx=(0, 4))

        ctk.CTkLabel(ab_in, text="ป.:", font=(AppTheme.FONT_FAMILY, 12), text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(side="left", padx=(0, 2))
        self.ent_c_p = make_entry(ab_in, width=38, height=34, font_size=12)
        self.ent_c_p.pack(side="left", padx=(0, 4))

        ctk.CTkLabel(ab_in, text="นก.:", font=(AppTheme.FONT_FAMILY, 12), text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(side="left", padx=(0, 2))
        self.ent_c_cr = make_entry(ab_in, width=38, height=34, font_size=12)
        self.ent_c_cr.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            ab_in,
            text="➕ เพิ่ม",
            width=74,
            height=34,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.add_course_to_table,
        ).pack(side="left")

        # ------------------------------------------------------------------
        # REGISTERED COURSES TABLE
        # ------------------------------------------------------------------
        cols = [
            ("line_no", "ลำดับที่", 70, "center"),
            ("course_code", "รหัสวิชา", 140, "center"),
            ("course_name", "ชื่อวิชา", 450, "w"),
            ("theory_hours", "ท. (ทฤษฎี)", 100, "center"),
            ("practice_hours", "ป. (ปฏิบัติ)", 100, "center"),
            ("credits", "นก. (หน่วยกิต)", 110, "center"),
        ]
        self.table = DataTable(self, columns=cols, height=7, show_inspector=False)
        self.table.pack(side="top", fill="both", expand=True)

        self._refresh_course_catalog_dropdown()
        self.refresh_course_sets_dropdown()
        self.refresh_student_dropdown(prefer_code="69219100049")
        self._last_data_version = getattr(self.db, "data_version", -1)

    # ------------------------------------------------------------------
    # NAVIGATION & LIFECYCLE
    # ------------------------------------------------------------------
    def _navigate(self, target: str) -> None:
        if callable(self.on_navigate):
            self.on_navigate(target)

    def go_to_fee_credits_settings(self) -> None:
        """Navigates directly to Settings -> Fee Catalog (รายการค่าธรรมเนียมและหน่วยกิต)."""
        if callable(self.on_navigate):
            self.on_navigate("settings:fees")
        else:
            messagebox.showinfo(
                "ตั้งค่าหน่วยกิตและค่าธรรมเนียม",
                "ไปที่เมนู 'ตั้งค่าระบบ' -> แท็บ 'รายการค่าธรรมเนียม' เพื่อกำหนดราคาต่อหน่วยกิตและรายการค่าเทอม",
                parent=self.winfo_toplevel(),
            )

    def focus_student(self, student_code: str) -> bool:
        """Selects and loads a specific student by student_code (e.g., when jumping from Students view)."""
        code = (student_code or "").strip()
        if not code:
            return False
        if hasattr(self, "ent_stu_search"):
            self.ent_stu_search.delete(0, "end")
        self.refresh_student_dropdown(prefer_code=code)
        stu = self.db.get_student_by_code(code)
        if stu:
            self._populate_student_fields(stu)
            return True
        return False

    def on_config_updated(self):
        """Refreshes academic year, template style, course catalog, sets, and student list."""
        if hasattr(self, "ent_year"):
            self.ent_year.delete(0, "end")
            self.ent_year.insert(0, str(self.config.get("fiscal_year", get_current_buddhist_year())))
        if hasattr(self, "reg_style_var"):
            self.reg_style_var.set(_style_label_from_code(self.config.get("bill_template_style", "CLASSIC")))
        self._refresh_course_catalog_dropdown()
        self.refresh_course_sets_dropdown()
        self.refresh_student_dropdown()
        self._last_data_version = getattr(self.db, "data_version", -1)

    def on_show(self):
        """Reloads catalog, course sets, and student dropdown only if DB data changed."""
        if getattr(self.db, "data_version", None) == getattr(self, "_last_data_version", -1):
            return
        self._refresh_course_catalog_dropdown()
        self.refresh_course_sets_dropdown()
        self.refresh_student_dropdown()
        self._last_data_version = getattr(self.db, "data_version", -1)

    def _refresh_course_catalog_dropdown(self) -> None:
        self.course_catalog = self.db.get_course_catalog()
        self.course_map.clear()
        course_labels = []
        for c in self.course_catalog:
            clbl = f"{c['course_code']} — {c['course_name']} ({c['theory_hours']}-{c['practice_hours']}-{c['credits']})"
            self.course_map[clbl] = c
            course_labels.append(clbl)
        if not course_labels:
            course_labels = ["-"]
        if hasattr(self, "opt_course_pick"):
            self.opt_course_pick.configure(values=course_labels)
            if self.course_pick_var.get() not in course_labels:
                self.course_pick_var.set(course_labels[0])
                self.on_pick_catalog_course(course_labels[0])

    def refresh_course_sets_dropdown(self, prefer_set_name: str = "") -> None:
        """Refreshes the saved Course Sets dropdown."""
        self.course_sets = self.db.get_course_sets() if hasattr(self.db, "get_course_sets") else []
        self.course_set_map.clear()
        labels: List[str] = []
        preferred_label = ""
        for cs in self.course_sets:
            lbl = f"{cs['set_name']} ({cs['course_count']} วิชา • {cs['total_credits']} นก.)"
            self.course_set_map[lbl] = cs
            labels.append(lbl)
            if prefer_set_name and cs["set_name"] == prefer_set_name:
                preferred_label = lbl
        if not labels:
            labels = ["(ยังไม่มีชุดรายวิชา — กด 'จัดการชุดรายวิชา' เพื่อสร้าง)"]
        if hasattr(self, "opt_course_set"):
            self.opt_course_set.configure(values=labels)
            if preferred_label:
                self.course_set_var.set(preferred_label)
            elif self.course_set_var.get() not in labels:
                self.course_set_var.set(labels[0])

    # ------------------------------------------------------------------
    # STUDENT SEARCH & SELECTION
    # ------------------------------------------------------------------
    def _schedule_student_search(self, _event=None):
        if self._stu_search_job is not None:
            try:
                self.after_cancel(self._stu_search_job)
            except Exception:
                pass
        self._stu_search_job = self.after(250, self.refresh_student_dropdown)

    def _lookup_student_by_code_entry(self, _event=None):
        code = self.ent_code.get().strip()
        if not code:
            return
        stu = self.db.get_student_by_code(code)
        if stu:
            self._populate_student_fields(stu)

    def _search_students_dropdown(self, query: str) -> List[str]:
        q = (query or "").strip()
        stus = self.db.get_students(search=q, limit=40, offset=0)
        labels = []
        for s in stus:
            lbl = f"{s['student_code']} — {s['full_name']} ({s.get('class_group', '')})"
            self.student_map[lbl] = s
            labels.append(lbl)
        return labels or ["(ไม่พบรายชื่อนักศึกษาที่ค้นหา)"]

    def refresh_student_dropdown(self, prefer_code: str = ""):
        self._stu_search_job = None
        search_txt = self.ent_stu_search.get().strip() if hasattr(self, "ent_stu_search") else ""
        total_matching = self.db.count_students(search=search_txt)
        self.students = self.db.get_students(search=search_txt, limit=self.STUDENT_DROPDOWN_LIMIT, offset=0)

        if prefer_code and not any(s["student_code"] == prefer_code for s in self.students):
            pref_stu = self.db.get_student_by_code(prefer_code)
            if pref_stu:
                self.students.insert(0, pref_stu)

        self.student_map.clear()
        stu_labels = []
        default_lbl = ""
        for s in self.students:
            lbl = f"{s['student_code']} — {s['full_name']} ({s['class_group']})"
            self.student_map[lbl] = s
            stu_labels.append(lbl)
            if prefer_code and s["student_code"] == prefer_code:
                default_lbl = lbl

        if not stu_labels:
            stu_labels = ["ไม่พบรายชื่อนักศึกษาที่ค้นหา"]
            self.opt_stu.configure(values=stu_labels)
            self.stu_var.set(stu_labels[0])
            return

        if total_matching > len(self.students):
            stu_labels.append(f"--- แสดง {len(self.students):,} จาก {total_matching:,} คน (พิมพ์ค้นหาเพื่อกรองเพิ่ม) ---")

        if not default_lbl:
            default_lbl = stu_labels[0]
        self.opt_stu.configure(values=stu_labels)
        self.stu_var.set(default_lbl)
        self.on_select_student(default_lbl)

    def on_pick_catalog_course(self, label: str):
        c = self.course_map.get(label)
        if not c:
            return
        self.ent_c_code.delete(0, "end")
        self.ent_c_code.insert(0, c["course_code"])
        self.ent_c_name.delete(0, "end")
        self.ent_c_name.insert(0, c["course_name"])
        self.ent_c_t.delete(0, "end")
        self.ent_c_t.insert(0, str(c["theory_hours"]))
        self.ent_c_p.delete(0, "end")
        self.ent_c_p.insert(0, str(c["practice_hours"]))
        self.ent_c_cr.delete(0, "end")
        self.ent_c_cr.insert(0, str(c["credits"]))

    def _populate_student_fields(self, stu: Dict[str, Any]):
        self.ent_code.delete(0, "end")
        self.ent_code.insert(0, stu.get("student_code", ""))
        self.ent_name.delete(0, "end")
        self.ent_name.insert(0, stu.get("full_name", ""))
        cls_val = stu.get("class_group", "ปวช.1/2")
        if cls_val == "ปวช.1" and stu.get("student_code") == "69219100049":
            cls_val = "ปวช. 1/2"
        self.ent_cls.delete(0, "end")
        self.ent_cls.insert(0, cls_val)
        self.ent_major.delete(0, "end")
        self.ent_major.insert(0, stu.get("major", "เทคโนโลยีธุรกิจดิจิทัล"))

        self.registered_courses = self.db.get_student_registered_courses(stu["student_code"])
        self.refresh_table_ui()

    def on_select_student(self, label: str):
        stu = self.student_map.get(label)
        if not stu:
            return
        self._populate_student_fields(stu)

    # ------------------------------------------------------------------
    # MULTI-SELECT CHECKLIST MODAL (ติ๊กเลือกรายวิชาหลายวิชา + เพิ่มวิชาเข้าคลัง)
    # ------------------------------------------------------------------
    def open_course_checklist_modal(self):
        """Opens a fast searchable multi-select checkbox modal to tick multiple courses at once."""
        modal, close_modal = create_centered_modal(
            self,
            "☑️ ติ๊กเลือกรายวิชาหลายวิชา (Quick Course Checklist)",
            820,
            620,
        )

        # Top accent bar
        ctk.CTkFrame(modal, height=4, fg_color=AppTheme.COLOR_PRIMARY_BLUE, corner_radius=0).pack(fill="x", side="top")

        # Bottom footer bar
        footer = ctk.CTkFrame(modal, fg_color="#F8FAFC", height=58, corner_radius=0)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)
        ctk.CTkFrame(modal, height=1, fg_color="#E2E8F0", corner_radius=0).pack(fill="x", side="bottom")

        body = ctk.CTkFrame(modal, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=(14, 10))

        # Header title + quick link to settings credits
        hdr = ctk.CTkFrame(body, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(
            hdr,
            text="☑️ ติ๊กเลือกรายวิชาที่ต้องการลงทะเบียน (ติ๊กหลายวิชาได้พร้อมกัน)",
            font=(AppTheme.FONT_FAMILY, 16, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        ).pack(side="left")

        ctk.CTkButton(
            hdr,
            text="⚙️ ไปหน้าตั้งค่าหน่วยกิต/ค่าธรรมเนียม ➔",
            height=30,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=lambda: (close_modal(), self.go_to_fee_credits_settings()),
        ).pack(side="right")

        # Filter & Select-All toolbar
        flt = ctk.CTkFrame(body, fg_color="transparent")
        flt.pack(fill="x", pady=(0, 8))

        ent_q = make_entry(flt, height=34, font_size=12, bold=False, placeholder_text="🔍 ค้นหารหัสวิชา หรือ ชื่อวิชา...")
        ent_q.pack(side="left", fill="x", expand=True, padx=(0, 8))

        existing_codes = {str(c.get("course_code", "")).strip() for c in self.registered_courses}
        check_vars: Dict[str, ctk.BooleanVar] = {}
        catalog_by_code: Dict[str, Dict[str, Any]] = {}

        lbl_live_summary = ctk.CTkLabel(
            footer,
            text="เลือกแล้ว 0 วิชา • ท. 0 | ป. 0 | นก. 0",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        )
        lbl_live_summary.pack(side="left", padx=20)

        def _update_summary():
            sel_items = [catalog_by_code[k] for k, v in check_vars.items() if v.get() and k in catalog_by_code]
            t_sum = sum(int(float(x.get("theory_hours", 0) or 0)) for x in sel_items)
            p_sum = sum(int(float(x.get("practice_hours", 0) or 0)) for x in sel_items)
            c_sum = sum(int(float(x.get("credits", 0) or 0)) for x in sel_items)
            lbl_live_summary.configure(
                text=f"เลือกแล้ว {len(sel_items)} วิชา  •  ท. {t_sum} | ป. {p_sum} | นก. {c_sum}"
            )

        scroll_list = ctk.CTkScrollableFrame(
            body,
            fg_color="#F8FAFC",
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        scroll_list.pack(fill="both", expand=True, pady=(0, 10))

        def _render_checklist(_event=None):
            for w in scroll_list.winfo_children():
                w.destroy()
            q = ent_q.get().strip().lower()
            catalog = self.db.get_course_catalog()
            catalog_by_code.clear()
            visible = []
            for item in catalog:
                cc = str(item["course_code"]).strip()
                catalog_by_code[cc] = item
                if cc not in check_vars:
                    check_vars[cc] = ctk.BooleanVar(value=(cc in existing_codes))
                if q and q not in cc.lower() and q not in str(item["course_name"]).lower():
                    continue
                visible.append(item)

            if not visible:
                ctk.CTkLabel(
                    scroll_list,
                    text="ไม่พบรายวิชาที่ค้นหา — สามารถเพิ่มรายวิชาใหม่เข้าคลังได้จากแถบด้านล่าง",
                    font=(AppTheme.FONT_FAMILY, 13),
                    text_color=AppTheme.COLOR_TEXT_MUTED,
                ).pack(pady=30)
            else:
                for idx, item in enumerate(visible):
                    cc = str(item["course_code"]).strip()
                    bg = "#FFFFFF" if idx % 2 == 0 else "#F1F5F9"
                    row = ctk.CTkFrame(scroll_list, fg_color=bg, corner_radius=0, height=38)
                    row.pack(fill="x", pady=1, padx=2)
                    row.pack_propagate(False)

                    chk = ctk.CTkCheckBox(
                        row,
                        text=f" {cc}  —  {item['course_name']}",
                        variable=check_vars[cc],
                        font=(AppTheme.FONT_FAMILY, 13, "bold"),
                        text_color=AppTheme.COLOR_TEXT,
                        fg_color=AppTheme.COLOR_PRIMARY_BLUE,
                        hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
                        command=_update_summary,
                    )
                    chk.pack(side="left", fill="x", expand=True, padx=10)

                    meta_lbl = f"ท.{item['theory_hours']}  ป.{item['practice_hours']}  นก.{item['credits']}"
                    ctk.CTkLabel(
                        row,
                        text=meta_lbl,
                        width=135,
                        font=(AppTheme.FONT_FAMILY, 12, "bold"),
                        text_color=AppTheme.COLOR_PRIMARY_BLUE,
                        anchor="e",
                    ).pack(side="right", padx=12)
            _update_summary()

        def _select_all():
            q = ent_q.get().strip().lower()
            for cc, item in catalog_by_code.items():
                if not q or q in cc.lower() or q in str(item["course_name"]).lower():
                    check_vars[cc].set(True)
            _update_summary()

        def _clear_all():
            for v in check_vars.values():
                v.set(False)
            _update_summary()

        ctk.CTkButton(
            flt,
            text="☑️ เลือกทั้งหมด",
            width=112,
            height=34,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=_select_all,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            flt,
            text="⬜ ล้างทั้งหมด",
            width=105,
            height=34,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=_clear_all,
        ).pack(side="left")

        ent_q.bind("<KeyRelease>", _render_checklist)

        # Inline "➕ เพิ่มวิชาใหม่เข้าคลัง (กำหนด ท./ป./นก.)" card
        add_card = ctk.CTkFrame(
            body,
            fg_color="#EFF6FF",
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color="#BFDBFE",
        )
        add_card.pack(fill="x")

        ac_in = ctk.CTkFrame(add_card, fg_color="transparent")
        ac_in.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(
            ac_in,
            text="➕ เพิ่มวิชาใหม่เข้าคลัง (กำหนดหน่วยกิต):",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color="#1E3A8A",
        ).pack(anchor="w", pady=(0, 6))

        ac_row = ctk.CTkFrame(ac_in, fg_color="transparent")
        ac_row.pack(fill="x")

        ent_new_code = make_entry(ac_row, width=110, height=32, font_size=12, placeholder_text="รหัสวิชา")
        ent_new_code.pack(side="left", padx=(0, 6))
        ent_new_name = make_entry(ac_row, height=32, font_size=12, placeholder_text="ชื่อรายวิชาใหม่...")
        ent_new_name.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkLabel(ac_row, text="ท.:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#1E3A8A").pack(side="left", padx=(0, 2))
        ent_new_t = make_entry(ac_row, width=42, height=32, font_size=12)
        ent_new_t.insert(0, "1")
        ent_new_t.pack(side="left", padx=(0, 6))
        ctk.CTkLabel(ac_row, text="ป.:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#1E3A8A").pack(side="left", padx=(0, 2))
        ent_new_p = make_entry(ac_row, width=42, height=32, font_size=12)
        ent_new_p.insert(0, "2")
        ent_new_p.pack(side="left", padx=(0, 6))
        ctk.CTkLabel(ac_row, text="นก.:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#1E3A8A").pack(side="left", padx=(0, 2))
        ent_new_cr = make_entry(ac_row, width=42, height=32, font_size=12)
        ent_new_cr.insert(0, "2")
        ent_new_cr.pack(side="left", padx=(0, 8))

        def _add_new_catalog_course():
            cc = ent_new_code.get().strip()
            cn = ent_new_name.get().strip()
            if not cc or not cn:
                messagebox.showwarning("ระบุข้อมูลวิชา", "กรุณากรอกรหัสวิชาและชื่อวิชา", parent=modal)
                return
            try:
                th = int(float(ent_new_t.get().strip() or "0"))
                pr = int(float(ent_new_p.get().strip() or "0"))
                cr = int(float(ent_new_cr.get().strip() or "0"))
            except ValueError:
                messagebox.showwarning("ตัวเลขไม่ถูกต้อง", "กรุณากรอก ท., ป., นก. เป็นตัวเลข", parent=modal)
                return
            try:
                self.db.upsert_course_catalog(
                    cc,
                    cn,
                    th,
                    pr,
                    cr,
                    major=self.ent_major.get().strip() or "ทั่วไป",
                    class_level=self.ent_cls.get().strip() or "ปวช.1",
                    actor=self.session.username,
                    role=self.session.role,
                )
            except Exception as exc:
                messagebox.showerror("เพิ่มวิชาไม่สำเร็จ", str(exc), parent=modal)
                return
            check_vars[cc] = ctk.BooleanVar(value=True)
            ent_new_code.delete(0, "end")
            ent_new_name.delete(0, "end")
            self._refresh_course_catalog_dropdown()
            _render_checklist()

        ctk.CTkButton(
            ac_row,
            text="➕ เพิ่มและติ๊กทันที",
            width=125,
            height=32,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=_add_new_catalog_course,
        ).pack(side="left")

        def _apply_checked():
            selected = [
                {
                    "course_code": catalog_by_code[cc]["course_code"],
                    "course_name": catalog_by_code[cc]["course_name"],
                    "theory_hours": int(catalog_by_code[cc].get("theory_hours", 0) or 0),
                    "practice_hours": int(catalog_by_code[cc].get("practice_hours", 0) or 0),
                    "credits": int(catalog_by_code[cc].get("credits", 0) or 0),
                }
                for cc, v in check_vars.items()
                if v.get() and cc in catalog_by_code
            ]
            self.registered_courses = selected
            self.refresh_table_ui()
            close_modal()
            try:
                show_toast(
                    self.winfo_toplevel(),
                    "อัปเดตรายวิชาแล้ว",
                    f"เลือกทั้งหมด {len(selected)} วิชาเรียบร้อย",
                    kind="success",
                )
            except Exception:
                pass

        ctk.CTkButton(
            footer,
            text="✔ ยืนยันรายวิชาที่ติ๊ก",
            width=185,
            height=38,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=_apply_checked,
        ).pack(side="right", padx=(8, 20), pady=10)

        ctk.CTkButton(
            footer,
            text="ยกเลิก",
            width=90,
            height=38,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#FFFFFF",
            hover_color="#F1F5F9",
            border_width=1,
            border_color="#CBD5E1",
            text_color="#475569",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=close_modal,
        ).pack(side="right", pady=10)

        _render_checklist()
        modal.check_vars = check_vars
        modal.apply_checked = _apply_checked
        return modal

    # ------------------------------------------------------------------
    # COURSE SETS (ชุดรายวิชาใช้ซ้ำทั้งห้อง)
    # ------------------------------------------------------------------
    def _get_selected_course_set(self) -> Optional[Dict[str, Any]]:
        lbl = self.course_set_var.get() if hasattr(self, "course_set_var") else ""
        return self.course_set_map.get(lbl)

    def load_selected_course_set(self) -> bool:
        """Loads all courses from the currently chosen Course Set into the student's table."""
        cs = self._get_selected_course_set()
        if not cs:
            messagebox.showwarning("ยังไม่ได้เลือกชุดรายวิชา", "กรุณาเลือกชุดรายวิชา หรือกด 'จัดการชุดรายวิชา' เพื่อสร้างชุดใหม่", parent=self.winfo_toplevel())
            return False
        self.registered_courses = [
            {
                "course_code": it["course_code"],
                "course_name": it["course_name"],
                "theory_hours": int(it.get("theory_hours", 0) or 0),
                "practice_hours": int(it.get("practice_hours", 0) or 0),
                "credits": int(it.get("credits", 0) or 0),
            }
            for it in cs.get("items", [])
        ]
        self.refresh_table_ui()
        try:
            show_toast(
                self.winfo_toplevel(),
                "โหลดชุดรายวิชาสำเร็จ",
                f"โหลด '{cs['set_name']}' ({len(self.registered_courses)} วิชา • {cs['total_credits']} นก.)",
                kind="success",
            )
        except Exception:
            pass
        return True

    def open_save_current_as_set_modal(self):
        """Quickly saves the currently displayed registered_courses table as a reusable Course Set."""
        if not self._can_manage:
            messagebox.showwarning("ไม่มีสิทธิ์จัดการชุดรายวิชา", "สิทธิ์ผู้ใช้งานปัจจุบันไม่สามารถสร้างชุดรายวิชาได้", parent=self.winfo_toplevel())
            return
        if not self.registered_courses:
            messagebox.showwarning("ยังไม่มีรายวิชา", "กรุณาเลือกรายวิชาในตารางอย่างน้อย 1 วิชาก่อนบันทึกเป็นชุด", parent=self.winfo_toplevel())
            return
        self.open_course_set_manager_modal(prefill_courses=list(self.registered_courses))

    def open_course_set_manager_modal(self, prefill_courses: Optional[List[Dict[str, Any]]] = None):
        """
        Full Course Set Manager Modal:
        - Left: List of existing Course Sets (click to edit or delete)
        - Right: Set Name (e.g., 'ปวช.1 คอมพิวเตอร์โปรแกรมเมอร์ ปี 2569'), Class Level, Major, Year
                 + Multi-select Checkbox list of all catalog courses + Save / Apply to Room!
        """
        if not self._can_manage:
            messagebox.showwarning("ไม่มีสิทธิ์จัดการชุดรายวิชา", "สิทธิ์ผู้ใช้งานปัจจุบันไม่สามารถจัดการชุดรายวิชาได้", parent=self.winfo_toplevel())
            return

        modal, close_modal = create_centered_modal(
            self,
            "📦 จัดการชุดรายวิชา (กลุ่มรายวิชาใช้ซ้ำทั้งห้อง)",
            940,
            660,
        )

        ctk.CTkFrame(modal, height=4, fg_color="#0F766E", corner_radius=0).pack(fill="x", side="top")

        footer = ctk.CTkFrame(modal, fg_color="#F8FAFC", height=58, corner_radius=0)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)
        ctk.CTkFrame(modal, height=1, fg_color="#E2E8F0", corner_radius=0).pack(fill="x", side="bottom")

        split = ctk.CTkFrame(modal, fg_color="transparent")
        split.pack(fill="both", expand=True, padx=18, pady=(14, 10))
        split.grid_columnconfigure(0, weight=4, uniform="set_mgr")
        split.grid_columnconfigure(1, weight=7, uniform="set_mgr")
        split.grid_rowconfigure(0, weight=1)

        # LEFT PANEL: Existing Sets List
        left_card = ctk.CTkFrame(
            split,
            fg_color="#F8FAFC",
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        l_top = ctk.CTkFrame(left_card, fg_color="transparent")
        l_top.pack(fill="x", padx=12, pady=(10, 6))
        ctk.CTkLabel(l_top, text="ชุดรายวิชาที่บันทึกไว้", font=(AppTheme.FONT_FAMILY, 14, "bold"), text_color=AppTheme.COLOR_TEXT).pack(side="left")

        state: Dict[str, Any] = {"editing_id": None}
        check_vars: Dict[str, ctk.BooleanVar] = {}
        catalog_by_code: Dict[str, Dict[str, Any]] = {}

        sets_scroll = ctk.CTkScrollableFrame(left_card, fg_color="transparent")
        sets_scroll.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # RIGHT PANEL: Set Editor + Course Checklist
        right_card = ctk.CTkFrame(
            split,
            fg_color="#FFFFFF",
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        right_card.grid(row=0, column=1, sticky="nsew")

        r_in = ctk.CTkFrame(right_card, fg_color="transparent")
        r_in.pack(fill="both", expand=True, padx=14, pady=12)

        ctk.CTkLabel(
            r_in,
            text="สร้าง / แก้ไขชุดรายวิชา (เช่น ปวช.1 คอมพิวเตอร์โปรแกรมเมอร์ ปี 2569)",
            font=(AppTheme.FONT_FAMILY, 14, "bold"),
            text_color="#0F766E",
        ).pack(anchor="w", pady=(0, 8))

        form_g = ctk.CTkFrame(r_in, fg_color="transparent")
        form_g.pack(fill="x", pady=(0, 8))
        form_g.grid_columnconfigure(1, weight=1)
        form_g.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(form_g, text="ชื่อชุดรายวิชา:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT).grid(row=0, column=0, sticky="w", padx=(0, 6), pady=3)
        ent_set_name = make_entry(form_g, height=34, font_size=13, placeholder_text="เช่น ปวช.1 คอมพิวเตอร์โปรแกรมเมอร์ ปี 2569")
        ent_set_name.grid(row=0, column=1, columnspan=3, sticky="ew", pady=3)

        ctk.CTkLabel(form_g, text="ระดับชั้น:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT).grid(row=1, column=0, sticky="w", padx=(0, 6), pady=3)
        ent_set_cls = make_entry(form_g, height=32, font_size=12, placeholder_text="เช่น ปวช.1")
        ent_set_cls.grid(row=1, column=1, sticky="ew", padx=(0, 10), pady=3)
        ent_set_cls.insert(0, self.ent_cls.get().strip() or "ปวช.1")

        ctk.CTkLabel(form_g, text="ปีการศึกษา:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT).grid(row=1, column=2, sticky="w", padx=(0, 6), pady=3)
        ent_set_yr = make_entry(form_g, height=32, font_size=12, placeholder_text="เช่น 2569")
        ent_set_yr.grid(row=1, column=3, sticky="ew", pady=3)
        ent_set_yr.insert(0, self.ent_year.get().strip() or str(self.config.get("fiscal_year", get_current_buddhist_year())))

        ctk.CTkLabel(form_g, text="สาขาวิชา:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT).grid(row=2, column=0, sticky="w", padx=(0, 6), pady=3)
        ent_set_major = make_entry(form_g, height=32, font_size=12, placeholder_text="เช่น คอมพิวเตอร์โปรแกรมเมอร์ / เทคโนโลยีธุรกิจดิจิทัล")
        ent_set_major.grid(row=2, column=1, columnspan=3, sticky="ew", pady=3)
        ent_set_major.insert(0, self.ent_major.get().strip() or "")

        # Search + Checklist inside Right Panel
        chk_hdr = ctk.CTkFrame(r_in, fg_color="transparent")
        chk_hdr.pack(fill="x", pady=(4, 4))
        ent_chk_search = make_entry(chk_hdr, height=30, font_size=12, bold=False, placeholder_text="🔍 ค้นหารายวิชาเพื่อติ๊กเข้าชุด...")
        ent_chk_search.pack(side="left", fill="x", expand=True, padx=(0, 6))

        lbl_set_totals = ctk.CTkLabel(
            chk_hdr,
            text="เลือก 0 วิชา • 0 นก.",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_PRIMARY_BLUE,
        )
        lbl_set_totals.pack(side="right")

        courses_scroll = ctk.CTkScrollableFrame(
            r_in,
            fg_color="#F8FAFC",
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        courses_scroll.pack(fill="both", expand=True, pady=(0, 6))

        def _update_set_totals():
            sel = [catalog_by_code[k] for k, v in check_vars.items() if v.get() and k in catalog_by_code]
            cr = sum(int(float(x.get("credits", 0) or 0)) for x in sel)
            lbl_set_totals.configure(text=f"เลือก {len(sel)} วิชา • {cr} นก.")

        def _render_course_checks(checked_codes: Optional[set] = None):
            for w in courses_scroll.winfo_children():
                w.destroy()
            q = ent_chk_search.get().strip().lower()
            catalog = self.db.get_course_catalog()
            catalog_by_code.clear()
            for idx, item in enumerate(catalog):
                cc = str(item["course_code"]).strip()
                catalog_by_code[cc] = item
                if checked_codes is not None:
                    check_vars[cc] = ctk.BooleanVar(value=(cc in checked_codes))
                elif cc not in check_vars:
                    check_vars[cc] = ctk.BooleanVar(value=False)
                if q and q not in cc.lower() and q not in str(item["course_name"]).lower():
                    continue
                bg = "#FFFFFF" if idx % 2 == 0 else "#F1F5F9"
                row = ctk.CTkFrame(courses_scroll, fg_color=bg, corner_radius=0, height=34)
                row.pack(fill="x", pady=1, padx=2)
                row.pack_propagate(False)
                ctk.CTkCheckBox(
                    row,
                    text=f" {cc} — {item['course_name']}",
                    variable=check_vars[cc],
                    font=(AppTheme.FONT_FAMILY, 12, "bold"),
                    text_color=AppTheme.COLOR_TEXT,
                    fg_color="#0F766E",
                    hover_color="#115E59",
                    command=_update_set_totals,
                ).pack(side="left", fill="x", expand=True, padx=8)
                ctk.CTkLabel(
                    row,
                    text=f"ท.{item['theory_hours']} ป.{item['practice_hours']} นก.{item['credits']}",
                    width=110,
                    font=(AppTheme.FONT_FAMILY, 11, "bold"),
                    text_color=AppTheme.COLOR_TEXT_SECONDARY,
                    anchor="e",
                ).pack(side="right", padx=8)
            _update_set_totals()

        ent_chk_search.bind("<KeyRelease>", lambda _e: _render_course_checks(None))

        def _reset_new_set():
            state["editing_id"] = None
            ent_set_name.delete(0, "end")
            ent_set_cls.delete(0, "end")
            ent_set_cls.insert(0, self.ent_cls.get().strip() or "ปวช.1")
            ent_set_major.delete(0, "end")
            ent_set_major.insert(0, self.ent_major.get().strip() or "")
            ent_set_yr.delete(0, "end")
            ent_set_yr.insert(0, self.ent_year.get().strip() or str(self.config.get("fiscal_year", get_current_buddhist_year())))
            _render_course_checks(set())

        ctk.CTkButton(
            l_top,
            text="➕ สร้างใหม่",
            width=85,
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#0F766E",
            hover_color="#115E59",
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=_reset_new_set,
        ).pack(side="right")

        def _load_set_for_edit(cs: Dict[str, Any]):
            state["editing_id"] = cs["id"]
            ent_set_name.delete(0, "end")
            ent_set_name.insert(0, cs.get("set_name", ""))
            ent_set_cls.delete(0, "end")
            ent_set_cls.insert(0, cs.get("class_level", ""))
            ent_set_major.delete(0, "end")
            ent_set_major.insert(0, cs.get("major", ""))
            ent_set_yr.delete(0, "end")
            ent_set_yr.insert(0, cs.get("academic_year", ""))
            codes = {str(it.get("course_code", "")).strip() for it in cs.get("items", [])}
            _render_course_checks(codes)

        def _delete_set(cs: Dict[str, Any]):
            if not messagebox.askyesno("ยืนยันลบชุดรายวิชา", f"ต้องการลบชุดรายวิชา '{cs['set_name']}' ใช่หรือไม่?", parent=modal):
                return
            self.db.delete_course_set(cs["id"], actor=self.session.username, role=self.session.role)
            if state["editing_id"] == cs["id"]:
                _reset_new_set()
            _render_sets_list()
            self.refresh_course_sets_dropdown()

        def _render_sets_list():
            for w in sets_scroll.winfo_children():
                w.destroy()
            all_sets = self.db.get_course_sets()
            if not all_sets:
                ctk.CTkLabel(sets_scroll, text="ยังไม่มีชุดรายวิชา", font=(AppTheme.FONT_FAMILY, 12), text_color=AppTheme.COLOR_TEXT_MUTED).pack(pady=24)
                return
            for cs in all_sets:
                card = ctk.CTkFrame(
                    sets_scroll,
                    fg_color="#FFFFFF",
                    corner_radius=AppTheme.RADIUS,
                    border_width=1,
                    border_color=AppTheme.COLOR_BORDER,
                )
                card.pack(fill="x", pady=4, padx=2)
                top_r = ctk.CTkFrame(card, fg_color="transparent")
                top_r.pack(fill="x", padx=10, pady=(8, 2))
                ctk.CTkLabel(
                    top_r,
                    text=cs["set_name"],
                    font=(AppTheme.FONT_FAMILY, 12, "bold"),
                    text_color=AppTheme.COLOR_TEXT,
                    anchor="w",
                    wraplength=220,
                    justify="left",
                ).pack(side="left", fill="x", expand=True)

                ctk.CTkLabel(
                    card,
                    text=f"{cs['course_count']} วิชา • {cs['total_credits']} นก. • {cs.get('class_level') or '-'} {cs.get('major') or ''}".strip(),
                    font=(AppTheme.FONT_FAMILY, 11),
                    text_color=AppTheme.COLOR_TEXT_MUTED,
                    anchor="w",
                ).pack(fill="x", padx=10, pady=(0, 6))

                btn_r = ctk.CTkFrame(card, fg_color="transparent")
                btn_r.pack(fill="x", padx=10, pady=(0, 8))
                ctk.CTkButton(
                    btn_r,
                    text="✏️ แก้ไข",
                    width=72,
                    height=26,
                    corner_radius=AppTheme.RADIUS_BTN,
                    fg_color=AppTheme.COLOR_SECONDARY_BG,
                    hover_color=AppTheme.COLOR_SECONDARY_HOVER,
                    text_color=AppTheme.COLOR_SECONDARY_TEXT,
                    font=(AppTheme.FONT_FAMILY, 11, "bold"),
                    command=lambda s=cs: _load_set_for_edit(s),
                ).pack(side="left", padx=(0, 6))
                ctk.CTkButton(
                    btn_r,
                    text="🗑️ ลบ",
                    width=60,
                    height=26,
                    corner_radius=AppTheme.RADIUS_BTN,
                    fg_color=AppTheme.COLOR_DANGER_BG,
                    hover_color="#FEE2E2",
                    text_color=AppTheme.COLOR_DANGER,
                    font=(AppTheme.FONT_FAMILY, 11, "bold"),
                    command=lambda s=cs: _delete_set(s),
                ).pack(side="right")

        def _save_set():
            sname = ent_set_name.get().strip()
            if not sname:
                highlight_missing_field(ent_set_name, "กรุณาระบุชื่อชุดรายวิชา", show_toast_msg=True)
                return
            selected = [
                catalog_by_code[cc]
                for cc, v in check_vars.items()
                if v.get() and cc in catalog_by_code
            ]
            if not selected:
                messagebox.showwarning("เลือกรายวิชา", "กรุณาติ๊กเลือกรายวิชาอย่างน้อย 1 วิชาสำหรับชุดนี้", parent=modal)
                return
            try:
                saved_id = self.db.save_course_set(
                    set_name=sname,
                    items=selected,
                    class_level=ent_set_cls.get().strip(),
                    major=ent_set_major.get().strip(),
                    academic_year=ent_set_yr.get().strip(),
                    set_id=state["editing_id"],
                    actor=self.session.username,
                    role=self.session.role,
                )
                state["editing_id"] = saved_id
                _render_sets_list()
                self.refresh_course_sets_dropdown(prefer_set_name=sname)
                messagebox.showinfo(
                    "บันทึกชุดรายวิชาสำเร็จ",
                    f"บันทึกชุดรายวิชา '{sname}' ({len(selected)} วิชา) เรียบร้อยแล้ว!\n"
                    "สามารถกด '🏫 ใช้ชุดนี้กับทั้งห้อง' หรือ '⚡ โหลดชุดนี้' ได้ทันที",
                    parent=modal,
                )
            except Exception as exc:
                messagebox.showerror("บันทึกไม่สำเร็จ", str(exc), parent=modal)

        ctk.CTkButton(
            footer,
            text="💾 บันทึกชุดรายวิชานี้",
            width=190,
            height=38,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#0F766E",
            hover_color="#115E59",
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=_save_set,
        ).pack(side="right", padx=(8, 20), pady=10)

        ctk.CTkButton(
            footer,
            text="ปิด",
            width=90,
            height=38,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#FFFFFF",
            hover_color="#F1F5F9",
            border_width=1,
            border_color="#CBD5E1",
            text_color="#475569",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=close_modal,
        ).pack(side="right", pady=10)

        _render_sets_list()
        if prefill_courses:
            suggested = f"{self.ent_cls.get().strip() or 'ปวช.1'} {self.ent_major.get().strip() or ''} ปี {self.ent_year.get().strip() or get_current_buddhist_year()}".strip()
            ent_set_name.insert(0, re.sub(r"\s+", " ", suggested))
            _render_course_checks({str(c.get("course_code", "")).strip() for c in prefill_courses})
        else:
            _render_course_checks(set())

        modal.ent_set_name = ent_set_name
        modal.check_vars = check_vars
        modal.save_set = _save_set
        return modal

    def open_apply_set_to_room_modal(self):
        """Applies the selected Course Set to ALL students in a selected classroom in 1 click."""
        if not self._can_manage:
            messagebox.showwarning("ไม่มีสิทธิ์ดำเนินการ", "สิทธิ์ผู้ใช้งานปัจจุบันไม่สามารถกำหนดชุดรายวิชาให้ห้องเรียนได้", parent=self.winfo_toplevel())
            return
        cs = self._get_selected_course_set()
        if not cs:
            messagebox.showwarning("เลือกชุดรายวิชา", "กรุณาเลือกชุดรายวิชาที่ต้องการใช้กับทั้งห้องก่อน", parent=self.winfo_toplevel())
            return

        modal, close_modal = create_centered_modal(
            self,
            "🏫 ใช้ชุดรายวิชากับนักศึกษาทั้งห้อง",
            560,
            390,
        )
        ctk.CTkFrame(modal, height=4, fg_color=AppTheme.COLOR_PRIMARY_BLUE, corner_radius=0).pack(fill="x", side="top")

        footer = ctk.CTkFrame(modal, fg_color="#F8FAFC", height=56, corner_radius=0)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)
        ctk.CTkFrame(modal, height=1, fg_color="#E2E8F0", corner_radius=0).pack(fill="x", side="bottom")

        body = ctk.CTkFrame(modal, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=22, pady=(16, 10))

        ctk.CTkLabel(
            body,
            text="🏫 ใช้ชุดรายวิชานี้กับนักศึกษาทั้งห้อง",
            font=(AppTheme.FONT_FAMILY, 16, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        ).pack(anchor="w")

        ctk.CTkLabel(
            body,
            text=f"ชุดรายวิชา: {cs['set_name']}  ({cs['course_count']} วิชา • รวม {cs['total_credits']} หน่วยกิต)",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color="#0F766E",
        ).pack(anchor="w", pady=(4, 12))

        class_levels = self.db.get_options("CLASS_LEVEL") or ["ปวช.1/1"]
        depts = ["ทั้งหมด"] + (self.db.get_options("DEPARTMENT") or [])

        r1 = ctk.CTkFrame(body, fg_color="transparent")
        r1.pack(fill="x", pady=4)
        ctk.CTkLabel(r1, text="เลือกห้องเรียน:", width=120, anchor="w", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color=AppTheme.COLOR_TEXT).pack(side="left")
        room_var = ctk.StringVar(value=class_levels[0])
        lbl_preview = ctk.CTkLabel(body, text="", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color=AppTheme.COLOR_PRIMARY_BLUE, anchor="w")

        r2 = ctk.CTkFrame(body, fg_color="transparent")
        r2.pack(fill="x", pady=4)
        ctk.CTkLabel(r2, text="กรองสาขา (ถ้ามี):", width=120, anchor="w", font=(AppTheme.FONT_FAMILY, 13, "bold"), text_color=AppTheme.COLOR_TEXT).pack(side="left")
        major_var = ctk.StringVar(value="ทั้งหมด")

        def _update_preview(_v=None):
            rm = room_var.get().strip()
            mj = major_var.get().strip()
            stus = self.db.get_students(
                level_filter=rm,
                major_filter="ALL" if mj in ("", "ทั้งหมด") else mj,
                limit=1000,
            )
            lbl_preview.configure(
                text=f"👥 พบนักศึกษาในห้อง '{rm}' จำนวน {len(stus)} คน — ทุกคนจะได้รับ {cs['course_count']} วิชา ({cs['total_credits']} หน่วยกิต)"
            )

        make_dropdown(r1, values=class_levels, variable=room_var, height=36, command=_update_preview).pack(side="left", fill="x", expand=True)
        make_dropdown(r2, values=depts, variable=major_var, height=36, command=_update_preview).pack(side="left", fill="x", expand=True)

        info_box = ctk.CTkFrame(body, fg_color="#EFF6FF", corner_radius=AppTheme.RADIUS, border_width=1, border_color="#BFDBFE")
        info_box.pack(fill="x", pady=(12, 0))
        lbl_preview.pack_forget()
        lbl_preview = ctk.CTkLabel(
            info_box,
            text="",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color="#1E3A8A",
            anchor="w",
            wraplength=480,
            justify="left",
        )
        lbl_preview.pack(fill="x", padx=12, pady=10)
        _update_preview()

        def _confirm_apply():
            rm = room_var.get().strip()
            mj = major_var.get().strip()
            try:
                res = self.db.apply_course_set_to_classroom(
                    set_id=cs["id"],
                    class_group=rm,
                    term_code=self.config.get("current_semester", get_default_term(1)),
                    major_filter="ALL" if mj in ("", "ทั้งหมด") else mj,
                    actor=self.session.username,
                    role=self.session.role,
                )
            except Exception as exc:
                messagebox.showerror("กำหนดชุดรายวิชาไม่สำเร็จ", str(exc), parent=modal)
                return
            close_modal()
            # Refresh current student if they are in that room
            curr_code = self.ent_code.get().strip()
            if curr_code:
                self.registered_courses = self.db.get_student_registered_courses(curr_code)
                self.refresh_table_ui()
            messagebox.showinfo(
                "กำหนดชุดรายวิชาทั้งห้องสำเร็จ",
                f"นำชุดรายวิชา '{res['set_name']}' ไปใช้กับห้อง '{res['class_group']}' เรียบร้อยแล้ว!\n\n"
                f"• นักศึกษาที่อัปเดต: {res['student_count']} คน\n"
                f"• จำนวนรายวิชา: {res['course_count']} วิชา\n"
                f"• หน่วยกิตรวมที่บันทึก: {res['total_credits']} หน่วยกิต",
                parent=self.winfo_toplevel(),
            )

        ctk.CTkButton(
            footer,
            text="✔ ยืนยันใช้ชุดนี้กับทั้งห้อง",
            width=205,
            height=38,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=_confirm_apply,
        ).pack(side="right", padx=(8, 20), pady=9)

        ctk.CTkButton(
            footer,
            text="ยกเลิก",
            width=90,
            height=38,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#FFFFFF",
            hover_color="#F1F5F9",
            border_width=1,
            border_color="#CBD5E1",
            text_color="#475569",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=close_modal,
        ).pack(side="right", pady=9)

        modal.room_var = room_var
        modal.confirm_apply = _confirm_apply
        return modal

    # ------------------------------------------------------------------
    # MANUAL COURSE OPERATIONS & EXPORT
    # ------------------------------------------------------------------
    def load_default_ex_courses(self):
        self.registered_courses = [dict(c) for c in self.db.get_course_catalog()]
        self.refresh_table_ui()

    def add_course_to_table(self):
        ccode = self.ent_c_code.get().strip()
        cname = self.ent_c_name.get().strip()
        if not ccode or not cname:
            messagebox.showwarning("ระบุข้อมูลวิชา", "กรุณากรอกรหัสวิชาและชื่อวิชา")
            return
        try:
            th = int(float(self.ent_c_t.get().strip() or "0"))
            pr = int(float(self.ent_c_p.get().strip() or "0"))
            cr = int(float(self.ent_c_cr.get().strip() or "0"))
        except ValueError:
            messagebox.showwarning("ตัวเลขไม่ถูกต้อง", "กรุณากรอก ท., ป., นก. เป็นตัวเลข")
            return

        self.registered_courses.append(
            {
                "course_code": ccode,
                "course_name": cname,
                "theory_hours": th,
                "practice_hours": pr,
                "credits": cr,
            }
        )
        self.db.upsert_course_catalog(
            ccode,
            cname,
            th,
            pr,
            cr,
            self.ent_major.get().strip(),
            self.ent_cls.get().strip(),
            actor=self.session.username,
            role=self.session.role,
        )
        self._refresh_course_catalog_dropdown()
        self.refresh_table_ui()

    def remove_selected_course(self):
        vals = self.table.get_selected_values()
        if not vals:
            if self.registered_courses:
                self.registered_courses.pop()
                self.refresh_table_ui()
            return
        try:
            idx = int(vals[0]) - 1
            if 0 <= idx < len(self.registered_courses):
                self.registered_courses.pop(idx)
                self.refresh_table_ui()
        except Exception:
            pass

    def refresh_table_ui(self):
        rows = []
        tot_t, tot_p, tot_c = 0, 0, 0
        for idx, c in enumerate(self.registered_courses, start=1):
            t_v = int(float(c.get("theory_hours", 0)))
            p_v = int(float(c.get("practice_hours", 0)))
            c_v = int(float(c.get("credits", 0)))
            tot_t += t_v
            tot_p += p_v
            tot_c += c_v
            rows.append(
                (
                    [
                        str(idx),
                        str(c.get("course_code", "")),
                        str(c.get("course_name", "")),
                        str(t_v),
                        str(p_v),
                        str(c_v),
                    ],
                    "PAID",
                )
            )
        self.table.set_rows(rows)
        self.lbl_totals.configure(
            text=f"รวม ({len(self.registered_courses)} วิชา): ท. {tot_t} | ป. {tot_p} | นก. {tot_c}  •  ค่าธรรมเนียม ฿1,130.00"
        )

    def _on_change_reg_style(self, selected_label: str):
        self.config["bill_template_style"] = normalize_template_style(selected_label)
        save_config(self.config)

    def save_registered_courses_only(self) -> bool:
        """Saves the student's registered courses & total credits to DB without forcing PDF export."""
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if not SecurityManager.has_permission(role, "students.manage"):
            messagebox.showwarning(
                "ไม่มีสิทธิ์บันทึกทะเบียนวิชา",
                "สิทธิ์ผู้ใช้งานปัจจุบันของคุณไม่สามารถบันทึกการลงทะเบียนรายวิชาได้ (โหมดตรวจสอบอ่านอย่างเดียว)",
                parent=self.winfo_toplevel(),
            )
            return False
        stu_code = self.ent_code.get().strip()
        stu_name = self.ent_name.get().strip()
        if not stu_code or not stu_name:
            highlight_missing_field(self.ent_code, "กรุณาเลือกหรือกรอกรหัสนักศึกษา", show_toast_msg=True)
            return False
        self.db.save_student_registered_courses(
            student_code=stu_code,
            term_code=self.config.get("current_semester", get_default_term(1)),
            courses_list=self.registered_courses,
            actor=self.session.username,
            role=self.session.role,
        )
        tot_cr = sum(int(float(c.get("credits", 0) or 0)) for c in self.registered_courses)
        try:
            show_toast(
                self.winfo_toplevel(),
                "บันทึกรายวิชาสำเร็จ",
                f"{stu_name} ({len(self.registered_courses)} วิชา • {tot_cr} หน่วยกิต)",
                kind="success",
            )
        except Exception:
            pass
        return True

    def save_and_export_registration_card(self):
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if not SecurityManager.has_permission(role, "students.manage"):
            messagebox.showwarning(
                "ไม่มีสิทธิ์บันทึกทะเบียนวิชา",
                "สิทธิ์ผู้ใช้งานปัจจุบันของคุณไม่สามารถบันทึกการลงทะเบียนรายวิชาได้ (โหมดตรวจสอบอ่านอย่างเดียว)",
                parent=self.winfo_toplevel(),
            )
            return
        stu_code = self.ent_code.get().strip()
        stu_name = self.ent_name.get().strip()
        if not stu_code or not stu_name:
            highlight_missing_field(self.ent_code, "กรุณาเลือกหรือกรอกรหัสนักศึกษา", show_toast_msg=True)
            return

        self.db.save_student_registered_courses(
            student_code=stu_code,
            term_code=self.config.get("current_semester", get_default_term(1)),
            courses_list=self.registered_courses,
            actor=self.session.username,
            role=self.session.role,
        )

        out_dir = self.config.get("default_export_folder", os.getcwd())
        os.makedirs(out_dir, exist_ok=True)
        default_fn = f"CourseReg_OST28_{stu_code}.pdf"

        save_path = filedialog.asksaveasfilename(
            title="เลือกตำแหน่งบันทึกบัตรลงทะเบียนรายวิชา อศท.28 (.pdf / .docx)",
            initialdir=out_dir,
            initialfile=default_fn,
            defaultextension=".pdf",
            filetypes=[
                ("PDF Document (*.pdf)", "*.pdf"),
                ("Word Document (*.docx)", "*.docx"),
            ],
        )
        if not save_path:
            messagebox.showinfo("ยกเลิกการออกบัตรลงทะเบียน", "คุณได้ยกเลิกการเลือกตำแหน่งบันทึกไฟล์", parent=self.winfo_toplevel())
            return

        chosen_style = normalize_template_style(self.reg_style_var.get())
        self.config["bill_template_style"] = chosen_style
        save_config(self.config)

        payload = {
            "report_type": "COURSE_REGISTRATION",
            "template_style": chosen_style,
            "student_code": stu_code,
            "full_name": stu_name,
            "class_group": self.ent_cls.get().strip() or "ปวช. 1/2",
            "fiscal_year": self.ent_year.get().strip() or get_current_buddhist_year(),
            "major": self.ent_major.get().strip() or "เทคโนโลยีธุรกิจดิจิทัล",
            "subject_type": self.ent_subj_type.get().strip() or "อุตสาหกรรมดิจิทัลและเทคโนโลยีสารสนเทศ",
            "career_group": self.ent_career.get().strip() or "ธุรกิจดิจิทัลและพาณิชย์อิเล็กทรอนิกส์",
            "courses": self.registered_courses,
            "fee_items": [
                {"item_name": "ค่าใช้บริการอินเตอร์เน็ต", "line_total": 300.0},
                {"item_name": "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", "line_total": 500.0},
                {"item_name": "ค่ารักษาสภาพแวดล้อม", "line_total": 330.0},
            ],
        }

        try:
            export_document_auto(
                save_path,
                payload,
                college_name=self.config.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
                metadata=self.config,
                is_batch=False,
            )
            open_ok = open_document_file(save_path, parent=self.winfo_toplevel())
            messagebox.showinfo(
                "พิมพ์บัตรลงทะเบียนรายวิชาสำเร็จ",
                f"บันทึกไฟล์บัตรลงทะเบียนรายวิชา (อศท.28) ของ {stu_name} เรียบร้อยที่:\n{save_path}\n\n"
                + ("(ระบบได้เปิดไฟล์เอกสารขึ้นมาให้พร้อมพิมพ์เรียบร้อยแล้ว)" if open_ok else ""),
                parent=self.winfo_toplevel(),
            )
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการออกบัตรลงทะเบียน", f"ไม่สามารถสร้างหรือพิมพ์บัตรลงทะเบียนได้:\n{e}", parent=self.winfo_toplevel())
