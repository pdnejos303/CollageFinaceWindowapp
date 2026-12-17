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
# VIEW 2: STUDENT MANAGEMENT VIEW (หน้า 2: รายชื่อนักศึกษา - โทนสีสุภาพ สะอาดตา)
# ==============================================================================
class StudentAndFeeCatalogView(ConfigNotifyMixin, ctk.CTkFrame):
    """
    Minimal Student View with Unified Corporate Palette:
    - Top bar: เลือกห้องเรียน + ช่องค้นหา + ปุ่มนำเข้า Excel
    - Center: ตารางรายชื่อนักศึกษา (คลิกแถวเพื่อแก้ไข)
    - Bottom bar: ช่องกรอกข้อมูล + ปุ่มหลัก '💾 บันทึกข้อมูลนักศึกษา' + ปุ่มลบ
    """

    def __init__(
        self,
        parent,
        db: DatabaseManager,
        session: UserSession,
        config: Dict[str, Any],
        on_config_updated: Optional[Callable[[], None]] = None,
        on_navigate: Optional[Callable[[str], None]] = None,
    ):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.session = session
        self.config = config
        self._on_config_updated_callback = on_config_updated
        self.on_navigate = on_navigate

        self.faculties = self.db.get_options("FACULTY") or ["บริหารธุรกิจ / พาณิชยกรรม"]
        self.departments = self.db.get_options("DEPARTMENT") or ["การบัญชี"]
        self.class_levels = self.db.get_options("CLASS_LEVEL") or ["ปวช.1/1"]
        self.terms, active_term = _get_term_options_with_active(self.db, self.config)
        _role = getattr(self.session, "role", "") if self.session is not None else ""
        self._can_manage_students: bool = SecurityManager.has_permission(_role, "students.manage")
        self._can_reveal_pdpa: bool = SecurityManager.has_permission(_role, "pdpa.reveal")
        self._selected_raw_citizen_id: str = ""

        header = SectionHeader(
            self,
            "รายชื่อนักศึกษา",
            "คลิกเลือกแถวในตารางเพื่อแก้ไข • เลื่อนชั้นปีอัตโนมัติ เปิดภาคเรียนใหม่ หรือนำเข้าจากไฟล์ Excel",
        )
        header.pack(fill="x", pady=(0, 10))
        self.btn_promote_header = header.add_action_button(
            "🎓 เลื่อนชั้นปีอัตโนมัติ",
            self.open_promote_students_modal,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
        )
        self.btn_new_term_header = header.add_action_button(
            "🚀 เปิดภาคเรียนใหม่",
            self.open_new_term_modal,
            fg_color="#0F766E",
            hover_color="#115E59",
            text_color="#FFFFFF",
        )
        self.btn_import_header = header.add_action_button(
            "📥 นำเข้า Excel / CSV",
            self.import_students_dialog,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
        )
        self.btn_excel_sample_header = header.add_action_button(
            "📋 ตัวอย่างไฟล์ Excel",
            self.open_excel_import_sample_modal,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        )
        self.btn_goto_courses_header = header.add_action_button(
            "📚 ขั้นถัดไป: จัดรายวิชา ➔",
            self.go_to_course_registration,
            fg_color="#1D4ED8",
            hover_color="#1E40AF",
            text_color="#FFFFFF",
        )
        if not self._can_manage_students:
            for _btn in (self.btn_promote_header, self.btn_new_term_header, self.btn_import_header, self.btn_goto_courses_header):
                try:
                    _btn.configure(state="disabled")
                except Exception:
                    pass

        # ------------------------------------------------------------------
        # BOTTOM EDITOR BAR (จัดฟอร์มอย่างเป็นระเบียบ 2 แถว อ่านง่าย ชัดเจน)
        # ------------------------------------------------------------------
        form_card = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        form_card.pack(side="bottom", fill="x", pady=(12, 0))

        # แถวที่ 1: รหัส (120px) | ชื่อ-สกุล (ขยายกว้าง) | ชั้นปี (80px) | ห้อง (130px)
        f_row1 = ctk.CTkFrame(form_card, fg_color="transparent")
        f_row1.pack(fill="x", padx=20, pady=(14, 6))
        f_row1.grid_columnconfigure(1, weight=0)
        f_row1.grid_columnconfigure(3, weight=1)
        f_row1.grid_columnconfigure(5, weight=0)
        f_row1.grid_columnconfigure(7, weight=0)

        ctk.CTkLabel(
            f_row1,
            text="รหัสนักศึกษา:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        self.ent_code = make_entry(f_row1, width=120, height=38, font_size=14, bold=True)
        self.ent_code.grid(row=0, column=1, sticky="w", padx=(0, 16), pady=2)

        ctk.CTkLabel(
            f_row1,
            text="ชื่อ-นามสกุล:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        ).grid(row=0, column=2, sticky="w", padx=(0, 6), pady=2)
        self.ent_name = make_entry(f_row1, height=38, font_size=14, bold=True)
        self.ent_name.grid(row=0, column=3, sticky="ew", padx=(0, 16), pady=2)

        ctk.CTkLabel(
            f_row1,
            text="ชั้นปี:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        ).grid(row=0, column=4, sticky="w", padx=(0, 6), pady=2)
        self.form_yr_var = ctk.StringVar(value="1")
        self.opt_form_yr = make_dropdown(
            f_row1,
            values=["1", "2", "3", "4"],
            variable=self.form_yr_var,
            width=75,
            height=38,
        )
        self.opt_form_yr.grid(row=0, column=5, sticky="w", padx=(0, 16), pady=2)

        ctk.CTkLabel(
            f_row1,
            text="ระดับชั้น / ห้อง:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        ).grid(row=0, column=6, sticky="w", padx=(0, 6), pady=2)
        self.form_cls_var = ctk.StringVar(value=self.class_levels[0])
        self.opt_form_cls = make_dropdown(
            f_row1,
            values=self.class_levels,
            variable=self.form_cls_var,
            width=130,
            height=38,
            command=self._on_form_cls_change,
        )
        self.opt_form_cls.grid(row=0, column=7, sticky="e", pady=2)

        # แถวที่ 2: เลขบัตรประชาชน (PDPA) | แผนกวิชา/สาขา | คณะวิชา
        f_row2 = ctk.CTkFrame(form_card, fg_color="transparent")
        f_row2.pack(fill="x", padx=20, pady=(4, 8))
        f_row2.grid_columnconfigure(1, weight=0)
        f_row2.grid_columnconfigure(3, weight=1)
        f_row2.grid_columnconfigure(5, weight=1)

        ctk.CTkLabel(
            f_row2,
            text="เลขบัตร ปชช. (PDPA):",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        self.ent_citizen_id = make_entry(
            f_row2,
            width=165,
            height=38,
            font_size=13,
            bold=False,
            placeholder_text="13 หลัก (ปิดบังอัตโนมัติ)",
        )
        self.ent_citizen_id.grid(row=0, column=1, sticky="w", padx=(0, 16), pady=2)

        ctk.CTkLabel(
            f_row2,
            text="แผนกวิชา / สาขา:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        ).grid(row=0, column=2, sticky="w", padx=(0, 6), pady=2)
        self.form_dept_var = ctk.StringVar(value=self.departments[0])
        self.opt_form_dept = make_dropdown(
            f_row2,
            values=self.departments,
            variable=self.form_dept_var,
            height=38,
        )
        self.opt_form_dept.grid(row=0, column=3, sticky="ew", padx=(0, 16), pady=2)

        ctk.CTkLabel(
            f_row2,
            text="คณะวิชา:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        ).grid(row=0, column=4, sticky="w", padx=(0, 6), pady=2)
        self.form_fac_var = ctk.StringVar(value=self.faculties[0])
        self.opt_form_fac = make_dropdown(
            f_row2,
            values=self.faculties,
            variable=self.form_fac_var,
            height=38,
        )
        self.opt_form_fac.grid(row=0, column=5, sticky="ew", pady=2)

        # แถวที่ 3: ปุ่มดำเนินการ
        f_row3 = ctk.CTkFrame(form_card, fg_color="transparent")
        f_row3.pack(fill="x", padx=20, pady=(4, 14))

        self.btn_save_student = ctk.CTkButton(
            f_row3,
            text="บันทึกข้อมูลนักศึกษา",
            width=200,
            height=40,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 14, "bold"),
            command=self.save_or_update_student,
        )
        self.btn_save_student.pack(side="left", padx=(0, 10))

        self.btn_clear_form = ctk.CTkButton(
            f_row3,
            text="ล้างช่องกรอก",
            width=115,
            height=40,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.clear_form,
        )
        self.btn_clear_form.pack(side="left")

        if not self._can_manage_students:
            ctk.CTkLabel(
                f_row3,
                text="🔒 โหมดตรวจสอบข้อมูล (อ่านอย่างเดียว — ไม่สามารถเพิ่ม/แก้ไข/ลบข้อมูลนักศึกษาได้)",
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                text_color="#B45309",
            ).pack(side="left", padx=(14, 0))

        self.btn_delete_student = ctk.CTkButton(
            f_row3,
            text="ลบรายชื่อนี้",
            width=120,
            height=40,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_DANGER_BG,
            hover_color="#FEE2E2",
            border_width=1,
            border_color=AppTheme.COLOR_DANGER_BORDER,
            text_color=AppTheme.COLOR_DANGER,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.delete_selected_student,
        )
        self.btn_delete_student.pack(side="right")

        if not self._can_manage_students:
            for _w in (self.btn_save_student, self.btn_delete_student, self.ent_code, self.ent_name, self.ent_citizen_id):
                try:
                    _w.configure(state="disabled")
                except Exception:
                    pass

        # ------------------------------------------------------------------
        # TOP FILTER BAR
        # ------------------------------------------------------------------
        filter_bar = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        filter_bar.pack(side="top", fill="x", pady=(0, 10))

        fb_in = ctk.CTkFrame(filter_bar, fg_color="transparent")
        fb_in.pack(fill="x", padx=16, pady=(10, 6))

        self.page_size = 100
        self.current_page = 1
        self._search_job: Optional[str] = None

        # 1. กรองปีที่เข้า / รุ่น
        ctk.CTkLabel(
            fb_in,
            text="กรองปี (รุ่น):",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))
        self.flt_year_cohort_var = ctk.StringVar(value="ทั้งหมด")
        self.opt_flt_cohort = make_dropdown(
            fb_in,
            values=["ทั้งหมด"] + self.db.get_distinct_student_years(),
            variable=self.flt_year_cohort_var,
            width=140,
            height=38,
            command=lambda _v: self._reset_and_refresh(),
        )
        self.opt_flt_cohort.pack(side="left", padx=(0, 12))

        # 2. กรองชั้นปี
        ctk.CTkLabel(
            fb_in,
            text="กรองชั้นปี:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))
        self.flt_year_level_var = ctk.StringVar(value="ทั้งหมด")
        make_dropdown(
            fb_in,
            values=["ทั้งหมด", "ปี 1", "ปี 2", "ปี 3", "ปี 4"],
            variable=self.flt_year_level_var,
            width=100,
            height=38,
            command=lambda _v: self._reset_and_refresh(),
        ).pack(side="left", padx=(0, 12))

        # 3. กรองสาขา
        ctk.CTkLabel(
            fb_in,
            text="กรองสาขา:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))
        self.flt_dept_var = ctk.StringVar(value="ทั้งหมด")
        self.opt_flt_dept = make_dropdown(
            fb_in,
            values=["ทั้งหมด"] + self.departments,
            variable=self.flt_dept_var,
            width=150,
            height=38,
            command=lambda _v: self._reset_and_refresh(),
        )
        self.opt_flt_dept.pack(side="left", padx=(0, 12))

        # 4. กรองห้องเรียน
        ctk.CTkLabel(
            fb_in,
            text="กรองห้อง:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))
        self.flt_cls_var = ctk.StringVar(value="ทั้งหมด")
        self.opt_flt_cls = make_dropdown(
            fb_in,
            values=["ทั้งหมด"] + self.class_levels,
            variable=self.flt_cls_var,
            width=115,
            height=38,
            command=lambda _v: self._reset_and_refresh(),
        )
        self.opt_flt_cls.pack(side="left", padx=(0, 12))

        # 5. ค้นหา
        self.ent_search = make_entry(
            fb_in,
            height=38,
            bold=False,
            placeholder_text="🔍 ค้นหารหัสนักศึกษา หรือ ชื่อ-นามสกุล...",
        )
        self.ent_search.pack(side="left", fill="x", expand=True)
        self.ent_search.bind("<KeyRelease>", self._schedule_search)

        # 6. ปุ่มรีเซ็ตตัวกรอง
        ctk.CTkButton(
            fb_in,
            text="🔄 รีเซ็ต",
            width=75,
            height=38,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.reset_filters,
        ).pack(side="left", padx=(8, 0))

        # แถวที่ 2 ของตัวกรอง: เลือกภาคเรียน (ดูสถานะชำระเงินรายเทอม) + แสดงผู้จบการศึกษา
        fb_term_row = ctk.CTkFrame(filter_bar, fg_color="transparent")
        fb_term_row.pack(fill="x", padx=16, pady=(0, 8))

        ctk.CTkLabel(
            fb_term_row,
            text="ภาคเรียนที่แสดงสถานะชำระเงิน:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_ACCENT,
        ).pack(side="left", padx=(0, 6))
        self.term_var = ctk.StringVar(value=active_term)
        self.opt_flt_term = make_dropdown(
            fb_term_row,
            values=self.terms,
            variable=self.term_var,
            width=130,
            height=32,
            font_size=12,
            command=lambda _v: self._reset_and_refresh(),
        )
        self.opt_flt_term.pack(side="left", padx=(0, 14))

        self.show_graduated_var = ctk.BooleanVar(value=False)
        self.chk_show_graduated = ctk.CTkCheckBox(
            fb_term_row,
            text="แสดงผู้จบการศึกษาด้วย (Graduated)",
            variable=self.show_graduated_var,
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            command=self._reset_and_refresh,
        )
        self.chk_show_graduated.pack(side="left", padx=(0, 14))

        self.reveal_citizen_id_var = ctk.BooleanVar(value=False)
        if self._can_reveal_pdpa:
            self.chk_reveal_pdpa = ctk.CTkCheckBox(
                fb_term_row,
                text="แสดงเลขบัตรประชาชนเต็ม (PDPA Admin)",
                variable=self.reveal_citizen_id_var,
                font=(AppTheme.FONT_FAMILY, 12),
                text_color=AppTheme.COLOR_TEXT_SECONDARY,
                fg_color=AppTheme.COLOR_PRIMARY_BLUE,
                hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
                command=self._on_toggle_reveal_pdpa,
            )
            self.chk_reveal_pdpa.pack(side="left")
        else:
            self.lbl_pdpa_badge = ctk.CTkLabel(
                fb_term_row,
                text="🔒 PDPA Masking เปิดใช้งาน",
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                text_color="#0F766E",
            )
            self.lbl_pdpa_badge.pack(side="left")

        self.lbl_term_summary = ctk.CTkLabel(
            fb_term_row,
            text="",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_PRIMARY_BLUE,
        )
        self.lbl_term_summary.pack(side="right")

        cols = [
            ("student_code", "รหัสนักศึกษา", 112, "center"),
            ("full_name", "ชื่อ-นามสกุล", 185, "w"),
            ("citizen_id", "เลขบัตร ปชช. (PDPA)", 142, "center"),
            ("year_level", "ชั้นปี", 60, "center"),
            ("class_group", "ระดับชั้น / ห้อง", 110, "center"),
            ("major", "แผนกวิชา / สาขา", 155, "w"),
            ("faculty", "คณะ", 130, "w"),
            ("paid_amount", "ยอดชำระในภาคเรียน", 125, "e"),
            ("payment_status", "สถานะภาคเรียน", 110, "center"),
        ]
        self.table = DataTable(
            self,
            columns=cols,
            height=12,
            on_select=self.on_select_row,
            show_inspector=False,
            page_size=self.page_size,
            on_page_change=self.on_page_change,
            show_pagination=True,
        )
        self.table.pack(side="top", fill="both", expand=True)
        self.students_table = self.table

        self.refresh_table()

    def on_config_updated(self):
        """Immediately reloads term selector, master dropdowns, and per-term student table."""
        self.faculties = self.db.get_options("FACULTY") or ["บริหารธุรกิจ / พาณิชยกรรม"]
        self.departments = self.db.get_options("DEPARTMENT") or ["การบัญชี"]
        self.class_levels = self.db.get_options("CLASS_LEVEL") or ["ปวช.1/1"]
        self.terms, active_term = _get_term_options_with_active(self.db, self.config)

        if hasattr(self, "opt_flt_term"):
            self.opt_flt_term.configure(values=self.terms)
            self.term_var.set(active_term)
        if hasattr(self, "opt_flt_cohort"):
            cohorts = ["ทั้งหมด"] + self.db.get_distinct_student_years()
            self.opt_flt_cohort.configure(values=cohorts)
            if self.flt_year_cohort_var.get() not in cohorts:
                self.flt_year_cohort_var.set("ทั้งหมด")
        if hasattr(self, "opt_flt_dept"):
            depts = ["ทั้งหมด"] + self.departments
            self.opt_flt_dept.configure(values=depts)
            if self.flt_dept_var.get() not in depts:
                self.flt_dept_var.set("ทั้งหมด")
        if hasattr(self, "opt_flt_cls"):
            clss = ["ทั้งหมด"] + self.class_levels
            self.opt_flt_cls.configure(values=clss)
            if self.flt_cls_var.get() not in clss:
                self.flt_cls_var.set("ทั้งหมด")
        if hasattr(self, "opt_form_cls"):
            self.opt_form_cls.configure(values=self.class_levels)
            if self.form_cls_var.get() not in self.class_levels:
                self.form_cls_var.set(self.class_levels[0])
        if hasattr(self, "opt_form_dept"):
            self.opt_form_dept.configure(values=self.departments)
            if self.form_dept_var.get() not in self.departments:
                self.form_dept_var.set(self.departments[0])
        if hasattr(self, "opt_form_fac"):
            self.opt_form_fac.configure(values=self.faculties)
            if self.form_fac_var.get() not in self.faculties:
                self.form_fac_var.set(self.faculties[0])

        self.refresh_table()

    def _require_manage_students(self, action_label: str) -> bool:
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if SecurityManager.has_permission(role, "students.manage"):
            return True
        messagebox.showwarning(
            "ไม่มีสิทธิ์แก้ไขข้อมูลนักศึกษา",
            f"สิทธิ์ผู้ใช้งานปัจจุบัน ({role or 'READ-ONLY'}) ไม่สามารถ{action_label}ได้\n"
            "เฉพาะเจ้าหน้าที่การเงิน (FINANCE) หรือผู้ดูแลระบบ (ADMIN) เท่านั้น",
            parent=self.winfo_toplevel(),
        )
        return False

    def format_citizen_id_for_display(self, citizen_id: str) -> str:
        """Formats a citizen ID for table/form display using SecurityManager PDPA masking."""
        role = getattr(self.session, "role", "") if self.session is not None else ""
        reveal = bool(self.reveal_citizen_id_var.get()) if hasattr(self, "reveal_citizen_id_var") else False
        formatted = SecurityManager.format_citizen_id_pdpa(citizen_id, role=role, reveal=reveal)
        return formatted if formatted else "-"

    def _on_toggle_reveal_pdpa(self):
        self.refresh_table()
        if self._selected_raw_citizen_id and hasattr(self, "ent_citizen_id"):
            was_disabled = str(self.ent_citizen_id.cget("state")) == "disabled"
            if was_disabled:
                self.ent_citizen_id.configure(state="normal")
            self.ent_citizen_id.delete(0, "end")
            disp = self.format_citizen_id_for_display(self._selected_raw_citizen_id)
            if disp != "-":
                self.ent_citizen_id.insert(0, disp)
            if was_disabled:
                self.ent_citizen_id.configure(state="disabled")

    def open_new_term_modal(self):
        """Opens the 'เปิดภาคเรียนใหม่' modal and refreshes all views on success."""
        if not self._require_manage_students("เปิดภาคเรียนใหม่"):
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
        if not self._require_manage_students("เลื่อนชั้นปีนักศึกษา"):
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
        """Reloads student catalog only if database data has changed."""
        if getattr(self.db, "data_version", None) == getattr(self, "_last_data_version", -1):
            return
        self.refresh_table()

    def _on_form_cls_change(self, val: str):
        m = re.search(r"(\d+)", str(val))
        if m:
            y = m.group(1)
            if y in ("1", "2", "3", "4"):
                self.form_yr_var.set(y)

    def reset_filters(self):
        self.flt_year_cohort_var.set("ทั้งหมด")
        self.flt_year_level_var.set("ทั้งหมด")
        self.flt_dept_var.set("ทั้งหมด")
        self.flt_cls_var.set("ทั้งหมด")
        self.show_graduated_var.set(False)
        _, active_term = _get_term_options_with_active(self.db, self.config)
        self.term_var.set(active_term)
        self.ent_search.delete(0, "end")
        self._reset_and_refresh()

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
        self.refresh_table()

    def on_page_change(self, new_page: int):
        self.current_page = max(1, int(new_page))
        self.refresh_table()

    def refresh_table(self):
        s_txt = self.ent_search.get().strip()
        f_cohort = self.flt_year_cohort_var.get()
        f_yr_lvl = self.flt_year_level_var.get()
        f_dept = self.flt_dept_var.get()
        f_cls = self.flt_cls_var.get()
        selected_term = (
            self.term_var.get().strip()
            if hasattr(self, "term_var")
            else str(self.config.get("current_semester") or "")
        ) or None
        include_grad = bool(self.show_graduated_var.get()) if hasattr(self, "show_graduated_var") else False

        cohort_flt = f_cohort if f_cohort != "ทั้งหมด" else "ALL"
        yr_lvl_flt = f_yr_lvl if f_yr_lvl != "ทั้งหมด" else "ALL"
        maj_flt = f_dept if f_dept != "ทั้งหมด" else "ALL"
        lvl_flt = f_cls if f_cls != "ทั้งหมด" else "ALL"

        try:
            total_count = self.db.count_students(
                search=s_txt,
                major_filter=maj_flt,
                level_filter=lvl_flt,
                year_level_filter=yr_lvl_flt,
                admission_year_filter=cohort_flt,
                term_code=selected_term,
                include_graduated=include_grad,
            )
        except TypeError:
            total_count = self.db.count_students(
                search=s_txt,
                major_filter=maj_flt,
                level_filter=lvl_flt,
                year_level_filter=yr_lvl_flt,
                admission_year_filter=cohort_flt,
            )
        max_pages = max(1, (total_count + self.page_size - 1) // self.page_size)
        if self.current_page > max_pages:
            self.current_page = max_pages

        offset = (self.current_page - 1) * self.page_size
        try:
            students = self.db.get_students(
                search=s_txt,
                major_filter=maj_flt,
                level_filter=lvl_flt,
                year_level_filter=yr_lvl_flt,
                admission_year_filter=cohort_flt,
                term_code=selected_term,
                include_graduated=include_grad,
                limit=self.page_size,
                offset=offset,
            )
        except TypeError:
            students = self.db.get_students(
                search=s_txt,
                major_filter=maj_flt,
                level_filter=lvl_flt,
                year_level_filter=yr_lvl_flt,
                admission_year_filter=cohort_flt,
                limit=self.page_size,
                offset=offset,
            )
        rows = []
        for s in students:
            yr_val = s.get("year_level") or 1
            p_stat = s.get("payment_status") or s.get("status") or "UNPAID"
            acad_stat = s.get("academic_status") or "ACTIVE"
            st_label, st_tag = _format_payment_status_th(p_stat, acad_stat)
            rows.append(
                (
                    [
                        s["student_code"],
                        s["full_name"],
                        self.format_citizen_id_for_display(s.get("citizen_id") or ""),
                        f"ปี {yr_val}",
                        s.get("class_group") or "-",
                        s.get("major") or "-",
                        s.get("faculty") or "บริหารธุรกิจ / พาณิชยกรรม",
                        f"฿{float(s.get('paid_amount', 0)):,.2f}",
                        st_label,
                    ],
                    st_tag,
                )
            )
        self.table.set_rows(rows, total_count=total_count, page=self.current_page)
        if hasattr(self, "lbl_term_summary"):
            t_disp = selected_term or "-"
            self.lbl_term_summary.configure(text=f"ภาคเรียน {t_disp} • พบนักศึกษา {total_count:,} คน")
        self._last_data_version = getattr(self.db, "data_version", -1)

    def on_select_row(self, vals: List[str]):
        if not vals:
            return
        code = vals[0]
        stu = self.db.get_student_by_code(code)
        restore_disabled = not self._can_manage_students
        if restore_disabled:
            for _w in (self.ent_code, self.ent_name, self.ent_citizen_id):
                try:
                    _w.configure(state="normal")
                except Exception:
                    pass
        if stu:
            self.ent_code.delete(0, "end")
            self.ent_code.insert(0, stu.get("student_code", ""))
            self.ent_name.delete(0, "end")
            self.ent_name.insert(0, stu.get("full_name", ""))
            self._selected_raw_citizen_id = str(stu.get("citizen_id") or "").strip()
            self.ent_citizen_id.delete(0, "end")
            disp_cid = self.format_citizen_id_for_display(self._selected_raw_citizen_id)
            if disp_cid != "-":
                self.ent_citizen_id.insert(0, disp_cid)
            self.form_yr_var.set(str(stu.get("year_level", 1)))
            if stu.get("faculty"):
                self.form_fac_var.set(stu["faculty"])
            if stu.get("major"):
                self.form_dept_var.set(stu["major"])
            if stu.get("class_group"):
                self.form_cls_var.set(stu["class_group"])
        else:
            self._selected_raw_citizen_id = ""
            self.ent_code.delete(0, "end")
            self.ent_code.insert(0, vals[0])
            self.ent_name.delete(0, "end")
            self.ent_name.insert(0, vals[1])
            self.ent_citizen_id.delete(0, "end")
        if restore_disabled:
            for _w in (self.ent_code, self.ent_name, self.ent_citizen_id):
                try:
                    _w.configure(state="disabled")
                except Exception:
                    pass

    def clear_form(self):
        self._selected_raw_citizen_id = ""
        restore_disabled = not self._can_manage_students
        if restore_disabled:
            for _w in (self.ent_code, self.ent_name, self.ent_citizen_id):
                try:
                    _w.configure(state="normal")
                except Exception:
                    pass
        self.ent_code.delete(0, "end")
        self.ent_name.delete(0, "end")
        self.ent_citizen_id.delete(0, "end")
        self.form_yr_var.set("1")
        if restore_disabled:
            for _w in (self.ent_code, self.ent_name, self.ent_citizen_id):
                try:
                    _w.configure(state="disabled")
                except Exception:
                    pass

    def save_or_update_student(self):
        if not self._require_manage_students("เพิ่มหรือแก้ไขข้อมูลนักศึกษา"):
            return
        code = self.ent_code.get().strip()
        name = self.ent_name.get().strip()
        if not code or not name:
            if not code:
                highlight_missing_field(self.ent_code, "กรุณากรอกรหัสนักศึกษา", show_toast_msg=True)
            elif not name:
                highlight_missing_field(self.ent_name, "กรุณากรอกชื่อ-นามสกุล", show_toast_msg=True)
            return
        existing = self.db.get_student_by_code(code)
        is_exact = existing is not None
        yr_val = int(self.form_yr_var.get()) if self.form_yr_var.get().isdigit() else 1
        cid_input = self.ent_citizen_id.get().strip() if hasattr(self, "ent_citizen_id") else ""
        # Never overwrite stored raw citizen_id with a masked string containing 'X'
        if is_exact:
            if not cid_input or cid_input == "-" or "X" in cid_input.upper():
                cid_for_update: Optional[str] = None
            else:
                cid_for_update = re.sub(r"\D", "", cid_input) or cid_input
        else:
            cid_for_create = "" if (not cid_input or cid_input == "-" or "X" in cid_input.upper()) else (re.sub(r"\D", "", cid_input) or cid_input)
        try:
            if is_exact:
                self.db.update_student(
                    student_code=code,
                    full_name=name,
                    faculty=self.form_fac_var.get(),
                    major=self.form_dept_var.get(),
                    class_group=self.form_cls_var.get(),
                    year_level=yr_val,
                    actor=self.session.username,
                    role=self.session.role,
                    citizen_id=cid_for_update,
                )
                msg = f"อัปเดตข้อมูลนักศึกษา {code} ({name}) เรียบร้อยแล้ว"
            else:
                self.db.add_student(
                    student_code=code,
                    full_name=name,
                    citizen_id=cid_for_create,
                    faculty=self.form_fac_var.get(),
                    major=self.form_dept_var.get(),
                    class_group=self.form_cls_var.get(),
                    education_level=self.form_cls_var.get(),
                    year_level=yr_val,
                    actor=self.session.username,
                    role=self.session.role,
                )
                msg = f"เพิ่มข้อมูลนักศึกษาใหม่ {code} ({name}) เรียบร้อยแล้ว"
            if hasattr(self, "opt_flt_cohort"):
                self.opt_flt_cohort.configure(values=["ทั้งหมด"] + self.db.get_distinct_student_years())
            self.refresh_table()
            self.clear_form()
            messagebox.showinfo("บันทึกสำเร็จ", msg)
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def delete_selected_student(self):
        if not self._require_manage_students("ลบข้อมูลนักศึกษา"):
            return
        code = self.ent_code.get().strip()
        if not code:
            messagebox.showwarning("เลือกรายชื่อ", "กรุณาคลิกเลือกนักศึกษาในตารางก่อนลบ", parent=self.winfo_toplevel())
            return
        if not messagebox.askyesno("ยืนยันการลบ", f"ต้องการลบข้อมูลนักศึกษารหัส {code} ใช่หรือไม่?", parent=self.winfo_toplevel()):
            return
        try:
            self.db.delete_student(code, actor=self.session.username, role=self.session.role)
            if hasattr(self, "opt_flt_cohort"):
                self.opt_flt_cohort.configure(values=["ทั้งหมด"] + self.db.get_distinct_student_years())
            self.refresh_table()
            self.clear_form()
            messagebox.showinfo("ลบสำเร็จ", f"ลบข้อมูลนักศึกษารหัส {code} เรียบร้อยแล้ว", parent=self.winfo_toplevel())
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการลบ", f"ไม่สามารถลบข้อมูลนักศึกษาได้:\n{e}", parent=self.winfo_toplevel())

    def import_students_dialog(self):
        if not self._require_manage_students("นำเข้ารายชื่อนักศึกษา"):
            return
        file_path = filedialog.askopenfilename(
            parent=self.winfo_toplevel(),
            title="เลือกไฟล์รายชื่อนักศึกษา (Excel .xlsx หรือ .csv)",
            filetypes=[("Excel / CSV Files", "*.xlsx *.csv")],
        )
        if not file_path:
            messagebox.showinfo("ยกเลิกการนำเข้า", "คุณได้ยกเลิกการเลือกไฟล์นำเข้า", parent=self.winfo_toplevel())
            return
        try:
            res = self.db.bulk_import_students(
                file_path=file_path,
                actor=self.session.username,
                role=self.session.role,
                default_faculty=self.form_fac_var.get(),
                default_major=self.form_dept_var.get(),
                default_class_group=self.form_cls_var.get(),
            )
            if hasattr(self, "opt_flt_cohort"):
                self.opt_flt_cohort.configure(values=["ทั้งหมด"] + self.db.get_distinct_student_years())
            self.refresh_table()
            messagebox.showinfo(
                "นำเข้ารายชื่อสำเร็จ",
                f"นำเข้าข้อมูลนักศึกษาสำเร็จทั้งหมด {res['total']} คน\n"
                f"• เพิ่มใหม่: {res['inserted']} คน\n"
                f"• อัปเดตข้อมูลเดิม: {res['updated']} คน",
                parent=self.winfo_toplevel(),
            )
        except Exception as e:
            messagebox.showerror("เกิดข้อผิดพลาดในการนำเข้า", f"ไม่สามารถนำเข้าไฟล์ได้:\n{e}", parent=self.winfo_toplevel())

    # ------------------------------------------------------------------
    # WORKFLOW LINK: STEP 1 (STUDENTS) -> STEP 2 (COURSE REGISTRATION)
    # ------------------------------------------------------------------
    def go_to_course_registration(self):
        """Navigates directly to Course Registration (step 2 of workflow), focusing the selected student if any."""
        if callable(self.on_navigate):
            code = self.ent_code.get().strip() if hasattr(self, "ent_code") else ""
            target = f"registration:{code}" if code else "registration"
            self.on_navigate(target)
        else:
            messagebox.showinfo(
                "ขั้นตอนถัดไป: จัดรายวิชา (อศท.28)",
                "ไปที่เมนู 'ทะเบียนวิชา (อศท.28)' เพื่อติ๊กเลือกรายวิชาหรือสร้างชุดรายวิชาใช้ทั้งห้อง",
                parent=self.winfo_toplevel(),
            )

    # ------------------------------------------------------------------
    # EXCEL / CSV IMPORT SAMPLE GUIDE & TEMPLATE DOWNLOAD MODAL
    # ------------------------------------------------------------------
    EXCEL_SAMPLE_COLUMNS: List[Tuple[str, str, bool, str, str]] = [
        ("A", "รหัสนักศึกษา", True, "692020101", "รหัสประจำตัวไม่ซ้ำกัน (หากซ้ำจะอัปเดตข้อมูลเดิม)"),
        ("B", "ชื่อ-นามสกุล", True, "นายธนภัทร ศรีสุพรรณ", "คำนำหน้า ชื่อ และนามสกุล"),
        ("C", "เลขบัตรประชาชน", False, "1729900123456", "13 หลัก (ระบบปิดบัง PDPA อัตโนมัติ)"),
        ("D", "คณะ/หมวดวิชา", False, "บริหารธุรกิจ / พาณิชยกรรม", "ถ้าเว้นว่าง ใช้ค่าจากช่อง 'คณะวิชา' ด้านล่าง"),
        ("E", "สาขาวิชา/แผนก", False, "การบัญชี", "ถ้าเว้นว่าง ใช้ค่าจากช่อง 'แผนกวิชา/สาขา' ด้านล่าง"),
        ("F", "ชั้นปี", False, "1", "ตัวเลข 1, 2, 3 หรือ 4 (ค่าเริ่มต้น 1)"),
        ("G", "ประเภททุน", False, "ปกติ (Regular)", "เช่น ปกติ (Regular), เรียนฟรี 15 ปี"),
        ("H", "ค่าเทอมประเมิน", False, "1130", "ตัวเลขจำนวนเงิน (ค่าเริ่มต้น 950)"),
        ("I", "เบอร์โทรศัพท์", False, "081-234-5678", "เบอร์ติดต่อนักศึกษา (เว้นว่างได้)"),
        ("J", "ระดับชั้น", False, "ปวช.1", "เช่น ปวช.1, ปวช.2, ปวส.1"),
        ("K", "กลุ่มเรียน/ห้อง", False, "ปวช.1/1", "ถ้าเว้นว่าง ใช้ค่าจากช่อง 'ระดับชั้น/ห้อง' ด้านล่าง"),
    ]

    EXCEL_SAMPLE_ROWS: List[List[Any]] = [
        ["692020101", "นายธนภัทร ศรีสุพรรณ", "1729900123456", "บริหารธุรกิจ / พาณิชยกรรม", "การบัญชี", 1, "ปกติ (Regular)", 1130.0, "081-234-5678", "ปวช.1", "ปวช.1/1"],
        ["692020102", "นางสาวพิมชนก วงศ์สุวรรณ", "1729900234567", "บริหารธุรกิจ / พาณิชยกรรม", "เทคโนโลยีธุรกิจดิจิทัล", 1, "เรียนฟรี 15 ปี", 1130.0, "082-345-6789", "ปวช.1", "ปวช.1/2"],
        ["692020103", "นายกิตติพงศ์ เจริญยิ่ง", "1729900345678", "เทคโนโลยีสารสนเทศและการสื่อสาร", "เทคโนโลยีสารสนเทศ", 1, "ปกติ (Regular)", 1550.0, "083-456-7890", "ปวส.1", "ปวส.1/1"],
    ]

    def open_excel_import_sample_modal(self):
        """
        Opens a comprehensive, visual Excel/CSV Import Sample Guide modal showing:
        - Supported file formats (.xlsx, .csv) & rules
        - Full Column A -> K specification table (Required vs Optional + fallbacks)
        - Visual Excel-style sample rows preview
        - One-click Download .xlsx template, Download .csv template, and Import Now buttons
        """
        modal, close_modal = create_centered_modal(
            self,
            "📋 ตัวอย่างและคู่มือไฟล์นำเข้าข้อมูลนักศึกษา (Excel / CSV)",
            920,
            670,
        )

        # Top Accent Bar
        ctk.CTkFrame(modal, height=4, fg_color=AppTheme.COLOR_PRIMARY_BLUE, corner_radius=0).pack(fill="x", side="top")

        # Footer Bar
        footer = ctk.CTkFrame(modal, fg_color="#F8FAFC", height=60, corner_radius=0)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)
        ctk.CTkFrame(modal, height=1, fg_color="#E2E8F0", corner_radius=0).pack(fill="x", side="bottom")

        # Scrollable Main Body
        body = ctk.CTkScrollableFrame(modal, fg_color="#FFFFFF", corner_radius=0)
        body.pack(fill="both", expand=True, padx=18, pady=(12, 8))

        ctk.CTkLabel(
            body,
            text="📋 ตัวอย่างรูปแบบไฟล์นำเข้ารายชื่อนักศึกษา (Excel / CSV)",
            font=(AppTheme.FONT_FAMILY, 18, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        ctk.CTkLabel(
            body,
            text="ดูประเภทไฟล์ที่รองรับ วิธีจัดเรียงคอลัมน์ A–K ตัวอย่างตารางจริง และดาวน์โหลดไฟล์ต้นแบบไปกรอกได้ทันที",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_MUTED,
            anchor="w",
        ).pack(fill="x", pady=(0, 10))

        # 1. Supported Formats & Rules Card
        fmt_card = ctk.CTkFrame(
            body,
            fg_color="#EFF6FF",
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color="#BFDBFE",
        )
        fmt_card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            fmt_card,
            text="1. ไฟล์ที่ระบบรองรับและข้อควรรู้ก่อนนำเข้า",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color="#1E3A8A",
            anchor="w",
        ).pack(fill="x", padx=14, pady=(10, 4))

        rules_txt = (
            "✅ ไฟล์ Excel (.xlsx) — แนะนำที่สุด รองรับภาษาไทยสมบูรณ์ ระบบอ่านข้อมูลจาก Sheet แรก\n"
            "✅ ไฟล์ CSV (.csv) — รองรับ UTF-8, UTF-8 with BOM และ TIS-620 / Windows-874\n"
            "📌 แถวที่ 1 (Row 1) เป็นชื่อหัวคอลัมน์ ระบบจะข้ามให้อัตโนมัติ • ข้อมูลนักศึกษาเริ่มตั้งแต่แถวที่ 2 เป็นต้นไป\n"
            "📌 จำเป็นต้องกรอกอย่างน้อย 2 คอลัมน์แรก (A: รหัสนักศึกษา, B: ชื่อ-นามสกุล) คอลัมน์อื่นเว้นว่างได้\n"
            "📌 หากนำเข้ารหัสนักศึกษาที่มีอยู่แล้วในระบบ ระบบจะ 'อัปเดตข้อมูล' ให้โดยไม่ลบประวัติการชำระเงินเดิม"
        )
        ctk.CTkLabel(
            fmt_card,
            text=rules_txt,
            font=(AppTheme.FONT_FAMILY, 12),
            text_color="#1E3A8A",
            anchor="w",
            justify="left",
            wraplength=820,
        ).pack(fill="x", padx=14, pady=(0, 10))

        # 2. Column Specification Table (A -> K)
        ctk.CTkLabel(
            body,
            text="2. การจัดเรียงคอลัมน์ในไฟล์ (คอลัมน์ A ถึง K)",
            font=(AppTheme.FONT_FAMILY, 14, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        spec_frame = ctk.CTkFrame(
            body,
            fg_color="#FFFFFF",
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        spec_frame.pack(fill="x", pady=(0, 14))

        # Table header
        sh = ctk.CTkFrame(spec_frame, fg_color="#1E293B", corner_radius=0, height=30)
        sh.pack(fill="x")
        sh.pack_propagate(False)
        for txt, w, anc in [
            ("คอลัมน์", 64, "center"),
            ("ชื่อหัวคอลัมน์", 155, "w"),
            ("สถานะ", 88, "center"),
            ("ตัวอย่างข้อมูล", 185, "w"),
            ("คำอธิบาย / ค่าเริ่มต้นหากเว้นว่าง", 320, "w"),
        ]:
            ctk.CTkLabel(sh, text=txt, width=w, font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color="#FFFFFF", anchor=anc).pack(side="left", padx=4)

        for idx, (col_let, col_name, is_req, ex_val, desc) in enumerate(self.EXCEL_SAMPLE_COLUMNS):
            bg = "#FFFFFF" if idx % 2 == 0 else "#F8FAFC"
            r = ctk.CTkFrame(spec_frame, fg_color=bg, corner_radius=0, height=30)
            r.pack(fill="x")
            r.pack_propagate(False)

            ctk.CTkLabel(r, text=col_let, width=64, font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_PRIMARY_BLUE, anchor="center").pack(side="left", padx=4)
            ctk.CTkLabel(r, text=col_name, width=155, font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT, anchor="w").pack(side="left", padx=4)
            badge_bg = "#FEE2E2" if is_req else "#E2E8F0"
            badge_fg = "#B91C1C" if is_req else "#475569"
            ctk.CTkLabel(
                r,
                text="จำเป็น *" if is_req else "ไม่บังคับ",
                width=88,
                height=22,
                fg_color=badge_bg,
                text_color=badge_fg,
                font=(AppTheme.FONT_FAMILY, 11, "bold"),
                anchor="center",
            ).pack(side="left", padx=4)
            ctk.CTkLabel(r, text=ex_val, width=185, font=(AppTheme.FONT_FAMILY, 12), text_color="#0F766E", anchor="w").pack(side="left", padx=4)
            ctk.CTkLabel(r, text=desc, font=(AppTheme.FONT_FAMILY, 11), text_color=AppTheme.COLOR_TEXT_SECONDARY, anchor="w").pack(side="left", fill="x", expand=True, padx=4)

        # 3. Live Visual Excel Spreadsheet Preview
        ctk.CTkLabel(
            body,
            text="3. ตัวอย่างหน้าตาตาราง Excel ที่ถูกต้อง (แถวที่ 1 = หัวตาราง, แถวที่ 2+ = รายชื่อนักศึกษา)",
            font=(AppTheme.FONT_FAMILY, 14, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        preview_cols = [
            ("col_a", "A: รหัสนักศึกษา", 100, "center"),
            ("col_b", "B: ชื่อ-นามสกุล", 160, "w"),
            ("col_c", "C: เลขบัตร ปชช.", 115, "center"),
            ("col_d", "D: คณะ/หมวด", 155, "w"),
            ("col_e", "E: สาขา/แผนก", 130, "w"),
            ("col_f", "F: ชั้นปี", 55, "center"),
            ("col_g", "G: ทุน", 100, "center"),
            ("col_h", "H: ค่าเทอม", 75, "e"),
            ("col_i", "I: เบอร์โทร", 95, "center"),
            ("col_j", "J: ระดับชั้น", 70, "center"),
            ("col_k", "K: ห้องเรียน", 75, "center"),
        ]
        preview_table = DataTable(body, columns=preview_cols, height=4, show_inspector=False, show_pagination=False)
        preview_table.pack(fill="x", pady=(0, 8))
        preview_table.set_rows([([str(v) for v in row], "PAID") for row in self.EXCEL_SAMPLE_ROWS])

        # Footer Buttons
        ctk.CTkButton(
            footer,
            text="💾 ดาวน์โหลดตัวอย่าง (.xlsx)",
            width=195,
            height=38,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#0F766E",
            hover_color="#115E59",
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=lambda: self.download_student_excel_template(parent_window=modal),
        ).pack(side="left", padx=(18, 8), pady=11)

        ctk.CTkButton(
            footer,
            text="📄 ดาวน์โหลดตัวอย่าง (.csv)",
            width=185,
            height=38,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=lambda: self.download_student_csv_template(parent_window=modal),
        ).pack(side="left", padx=(0, 8), pady=11)

        ctk.CTkButton(
            footer,
            text="ปิด",
            width=82,
            height=38,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#FFFFFF",
            hover_color="#F1F5F9",
            border_width=1,
            border_color="#CBD5E1",
            text_color="#475569",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=close_modal,
        ).pack(side="right", padx=(8, 18), pady=11)

        if self._can_manage_students:
            ctk.CTkButton(
                footer,
                text="📥 เลือกไฟล์นำเข้าทันที",
                width=175,
                height=38,
                corner_radius=AppTheme.RADIUS_BTN,
                fg_color=AppTheme.COLOR_PRIMARY_BLUE,
                hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
                text_color="#FFFFFF",
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                command=lambda: (close_modal(), self.import_students_dialog()),
            ).pack(side="right", pady=11)

        modal.preview_table = preview_table
        return modal

    def download_student_excel_template(self, parent_window=None) -> Optional[str]:
        """Generates a styled Excel (.xlsx) sample template with sample data + instruction sheet."""
        try:
            import openpyxl
            from openpyxl.styles import Alignment, Font, PatternFill
        except ImportError:
            messagebox.showwarning("แจ้งเตือน", "ต้องการไลบรารี openpyxl สำหรับสร้างไฟล์ Excel", parent=parent_window or self.winfo_toplevel())
            return None

        save_path = filedialog.asksaveasfilename(
            parent=parent_window or self.winfo_toplevel(),
            title="บันทึกไฟล์ตัวอย่างนำเข้านักศึกษา (.xlsx)",
            initialfile="ตัวอย่างไฟล์นำเข้ารายชื่อนักศึกษา_SPVC.xlsx",
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook (*.xlsx)", "*.xlsx")],
        )
        if not save_path:
            return None

        try:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "รายชื่อนักศึกษา"

            headers = [col[1] for col in self.EXCEL_SAMPLE_COLUMNS]
            ws.append(headers)
            for row in self.EXCEL_SAMPLE_ROWS:
                ws.append(row)

            fill_hdr = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
            font_hdr = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
            for col_i in range(1, len(headers) + 1):
                c = ws.cell(row=1, column=col_i)
                c.fill = fill_hdr
                c.font = font_hdr
                c.alignment = Alignment(horizontal="center", vertical="center")

            col_widths = [16, 26, 18, 28, 24, 10, 18, 15, 16, 12, 14]
            for col_i, w in enumerate(col_widths, 1):
                ws.column_dimensions[openpyxl.utils.get_column_letter(col_i)].width = w

            # Second sheet: Instructions
            ws_help = wb.create_sheet("คำแนะนำการจัดเรียง")
            ws_help.append(["คอลัมน์", "ชื่อหัวตาราง", "สถานะ", "ตัวอย่าง", "คำอธิบาย"])
            for col_i in range(1, 6):
                c = ws_help.cell(row=1, column=col_i)
                c.fill = fill_hdr
                c.font = font_hdr
                c.alignment = Alignment(horizontal="center", vertical="center")
            for col_let, col_name, is_req, ex_val, desc in self.EXCEL_SAMPLE_COLUMNS:
                ws_help.append([col_let, col_name, "จำเป็น *" if is_req else "ไม่บังคับ", ex_val, desc])
            for col_i, w in enumerate([10, 22, 12, 26, 46], 1):
                ws_help.column_dimensions[openpyxl.utils.get_column_letter(col_i)].width = w

            wb.save(save_path)
            open_ok = open_document_file(save_path, parent=parent_window or self.winfo_toplevel())
            messagebox.showinfo(
                "ดาวน์โหลดตัวอย่างสำเร็จ",
                f"บันทึกไฟล์ตัวอย่าง Excel เรียบร้อยแล้ว:\n{save_path}\n\n"
                + ("(ระบบได้เปิดไฟล์ตัวอย่างขึ้นมาให้ดูเรียบร้อยแล้ว)" if open_ok else ""),
                parent=parent_window or self.winfo_toplevel(),
            )
            return save_path
        except Exception as exc:
            messagebox.showerror("สร้างไฟล์ตัวอย่างไม่สำเร็จ", f"ไม่สามารถสร้างไฟล์ Excel ได้:\n{exc}", parent=parent_window or self.winfo_toplevel())
            return None

    def download_student_csv_template(self, parent_window=None) -> Optional[str]:
        """Generates a UTF-8-BOM CSV sample template ready to open with Thai characters in Excel."""
        import csv

        save_path = filedialog.asksaveasfilename(
            parent=parent_window or self.winfo_toplevel(),
            title="บันทึกไฟล์ตัวอย่างนำเข้านักศึกษา (.csv)",
            initialfile="ตัวอย่างไฟล์นำเข้ารายชื่อนักศึกษา_SPVC.csv",
            defaultextension=".csv",
            filetypes=[("CSV File (*.csv)", "*.csv")],
        )
        if not save_path:
            return None

        try:
            headers = [col[1] for col in self.EXCEL_SAMPLE_COLUMNS]
            with open(save_path, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                for row in self.EXCEL_SAMPLE_ROWS:
                    writer.writerow(row)
            open_ok = open_document_file(save_path, parent=parent_window or self.winfo_toplevel())
            messagebox.showinfo(
                "ดาวน์โหลดตัวอย่างสำเร็จ",
                f"บันทึกไฟล์ตัวอย่าง CSV เรียบร้อยแล้ว:\n{save_path}\n\n"
                + ("(ระบบได้เปิดไฟล์ตัวอย่างขึ้นมาให้ดูเรียบร้อยแล้ว)" if open_ok else ""),
                parent=parent_window or self.winfo_toplevel(),
            )
            return save_path
        except Exception as exc:
            messagebox.showerror("สร้างไฟล์ตัวอย่างไม่สำเร็จ", f"ไม่สามารถสร้างไฟล์ CSV ได้:\n{exc}", parent=parent_window or self.winfo_toplevel())
            return None

