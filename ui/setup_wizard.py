import os
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Dict, List, Optional
import customtkinter as ctk

from core.config import get_current_buddhist_year, get_default_term, save_config
from core.database import DatabaseManager
from core.security import SecurityManager
from ui.icon_manager import IconManager
from ui.theme import AppTheme


def _default_documents_export_dir() -> str:
    """Return sensible default export folder in user's Documents directory."""
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    if os.path.isdir(docs):
        return os.path.join(docs, "CollegeFinanceGodApp_Exports")
    return os.path.join(os.path.expanduser("~"), "CollegeFinanceGodApp_Exports")


class SetupWizard:
    """
    Polished 3-step First-Run Setup Wizard for SPVC Smart Receipt System.
    Matches AppTheme (Navy/Slate/Ice-Blue, Leelawadee UI, sharp rectangular geometry).
    """

    WINDOW_W = 740
    WINDOW_H = 680

    STEP_TITLES = [
        "1. ข้อมูลสถานศึกษา & ใบเสร็จ",
        "2. โฟลเดอร์เก็บข้อมูล & ส่งออก",
        "3. บัญชีผู้ดูแลระบบ & ยืนยัน",
    ]

    def __init__(
        self,
        db: DatabaseManager,
        config: Dict[str, Any],
        base_dir: Optional[str] = None,
    ):
        self.db = db
        self.config = config
        self.base_dir = base_dir
        self.completed: bool = False
        self.current_step: int = 0

        self.app: Optional[ctk.CTk] = None
        self.step_frames: List[ctk.CTkFrame] = []
        self.step_indicators: List[Dict[str, Any]] = []

        # Step 1 state
        self.var_college_name: Optional[ctk.StringVar] = None
        self.var_book_no: Optional[ctk.StringVar] = None
        self.var_prefix: Optional[ctk.StringVar] = None
        self.var_start_no: Optional[ctk.StringVar] = None

        # Step 2 state
        self.var_export_dir: Optional[ctk.StringVar] = None

        # Step 3 state
        self.var_admin_mode: Optional[ctk.StringVar] = None  # "default" | "custom"
        self.var_admin_user: Optional[ctk.StringVar] = None
        self.var_admin_fullname: Optional[ctk.StringVar] = None
        self.var_admin_pass: Optional[ctk.StringVar] = None
        self.var_admin_pass_confirm: Optional[ctk.StringVar] = None

        self._custom_admin_frame: Optional[ctk.CTkFrame] = None
        self._custom_entries: List[ctk.CTkEntry] = []
        self._summary_labels: Dict[str, ctk.CTkLabel] = {}
        self._content_card: Optional[ctk.CTkFrame] = None
        self._error_banner: Optional[ctk.CTkFrame] = None
        self._error_label: Optional[ctk.CTkLabel] = None
        self._btn_back: Optional[ctk.CTkButton] = None
        self._btn_next: Optional[ctk.CTkButton] = None

    def show(self) -> bool:
        ctk.set_appearance_mode("Light")
        ctk.set_default_color_theme("blue")

        app = ctk.CTk()
        self.app = app
        IconManager.set_window_icon(app)
        app.title("ตั้งค่าเริ่มต้นระบบ - SPVC Smart Receipt")
        app.update_idletasks()
        screen_w = app.winfo_screenwidth()
        screen_h = app.winfo_screenheight()
        win_w = min(self.WINDOW_W, max(640, screen_w - 40))
        win_h = min(self.WINDOW_H, max(560, screen_h - 80))
        x = max(0, (screen_w - win_w) // 2)
        y = max(16, (screen_h - win_h) // 2)
        app.geometry(f"{win_w}x{win_h}+{x}+{y}")
        app.minsize(640, 560)
        app.resizable(True, True)
        app.configure(fg_color=AppTheme.COLOR_BG)

        self._init_vars()
        self._build_layout(app)
        self._show_step(0)

        app.protocol("WM_DELETE_WINDOW", self._on_cancel)
        app.mainloop()
        return self.completed

    def _init_vars(self) -> None:
        self.var_college_name = ctk.StringVar(
            value=str(self.config.get("college_name") or "วิทยาลัยอาชีวศึกษาสุพรรณบุรี")
        )
        self.var_book_no = ctk.StringVar(
            value=str(self.config.get("receipt_book_no") or "7006")
        )
        self.var_prefix = ctk.StringVar(
            value=str(self.config.get("receipt_prefix") or "")
        )
        self.var_start_no = ctk.StringVar(
            value=str(self.config.get("receipt_no_start") or "700605433")
        )

        existing_export = str(self.config.get("default_export_folder") or "").strip()
        default_export = _default_documents_export_dir()
        # Use Documents default if config has no custom folder or points to internal default
        if not existing_export or existing_export.endswith("exports_output"):
            export_val = default_export
        else:
            export_val = existing_export
        self.var_export_dir = ctk.StringVar(value=export_val)

        self.var_admin_mode = ctk.StringVar(value="default")
        self.var_admin_user = ctk.StringVar(value="admin")
        self.var_admin_fullname = ctk.StringVar(value="ผู้ดูแลระบบการเงิน")
        self.var_admin_pass = ctk.StringVar(value="")
        self.var_admin_pass_confirm = ctk.StringVar(value="")

    def _build_layout(self, app: ctk.CTk) -> None:
        # 1. Top Executive Navy Header
        banner = ctk.CTkFrame(
            app, fg_color=AppTheme.COLOR_SIDEBAR, corner_radius=AppTheme.RADIUS, height=92
        )
        banner.pack(fill="x", side="top")
        banner.pack_propagate(False)

        banner_inner = ctk.CTkFrame(banner, fg_color="transparent")
        banner_inner.pack(fill="both", expand=True, padx=28, pady=16)

        brand_icon = IconManager.get_icon("brand", state="accent", size=(34, 34))
        title_row = ctk.CTkFrame(banner_inner, fg_color="transparent")
        title_row.pack(anchor="w")

        ctk.CTkLabel(
            title_row,
            text="  ยินดีต้อนรับสู่ SPVC Smart Receipt",
            image=brand_icon,
            compound="left",
            font=AppTheme.FONT_TITLE,
            text_color="#F8FAFC",
        ).pack(side="left")

        ctk.CTkLabel(
            banner_inner,
            text="วิซาร์ดตั้งค่าเริ่มต้นสำหรับการใช้งานครั้งแรก (First-Run Setup Wizard)",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color="#93C5FD",
        ).pack(anchor="w", pady=(4, 0))

        # 2. Stepper Progress Bar (Step 1 -> 2 -> 3)
        stepper_bar = ctk.CTkFrame(
            app,
            fg_color=AppTheme.COLOR_SURFACE,
            corner_radius=AppTheme.RADIUS,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
            height=54,
        )
        stepper_bar.pack(fill="x", padx=24, pady=(16, 10))
        stepper_bar.pack_propagate(False)

        stepper_inner = ctk.CTkFrame(stepper_bar, fg_color="transparent")
        stepper_inner.pack(fill="both", expand=True, padx=16, pady=8)

        self.step_indicators.clear()
        for idx, title in enumerate(self.STEP_TITLES):
            step_box = ctk.CTkFrame(stepper_inner, fg_color="transparent")
            step_box.pack(side="left", expand=True, fill="x")

            badge = ctk.CTkLabel(
                step_box,
                text=str(idx + 1),
                width=26,
                height=26,
                corner_radius=AppTheme.RADIUS,
                fg_color=AppTheme.COLOR_SURFACE_ALT,
                text_color=AppTheme.COLOR_TEXT_MUTED,
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
            )
            badge.pack(side="left", padx=(0, 8))

            lbl = ctk.CTkLabel(
                step_box,
                text=title.split(". ", 1)[1],
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                text_color=AppTheme.COLOR_TEXT_MUTED,
            )
            lbl.pack(side="left")

            self.step_indicators.append({"badge": badge, "label": lbl})

            if idx < len(self.STEP_TITLES) - 1:
                sep = ctk.CTkFrame(
                    stepper_inner, width=24, height=2, fg_color=AppTheme.COLOR_BORDER_STRONG
                )
                sep.pack(side="left", padx=8)

        # 3. Inline Error Banner (hidden by default)
        self._error_banner = ctk.CTkFrame(
            app,
            fg_color=AppTheme.COLOR_DANGER_BG,
            border_width=1,
            border_color=AppTheme.COLOR_DANGER_BORDER,
            corner_radius=AppTheme.RADIUS,
            height=36,
        )
        self._error_label = ctk.CTkLabel(
            self._error_banner,
            text="",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_DANGER,
            anchor="w",
        )
        self._error_label.pack(fill="x", padx=14, pady=6)

        # 4. Footer Navigation Bar (MUST be packed side="bottom" BEFORE expand=True content_card
        # so the buttons are never pushed off-screen by taller step contents)
        footer = ctk.CTkFrame(app, fg_color="transparent", height=48)
        footer.pack(fill="x", side="bottom", padx=24, pady=(0, 18))
        footer.pack_propagate(False)

        self._btn_back = ctk.CTkButton(
            footer,
            text="← ย้อนกลับ",
            width=120,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER_STRONG,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self._go_back,
        )
        self._btn_back.pack(side="left")

        ctk.CTkLabel(
            footer,
            text="สามารถเปลี่ยนแปลงการตั้งค่าทั้งหมดได้ภายหลังในเมนู ตั้งค่าระบบ",
            font=AppTheme.FONT_CAPTION,
            text_color=AppTheme.COLOR_TEXT_MUTED,
        ).pack(side="left", padx=16)

        self._btn_next = ctk.CTkButton(
            footer,
            text="ถัดไป →",
            width=185,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self._go_next,
        )
        self._btn_next.pack(side="right")

        # 5. Main Content Card (scrollable inner body so nothing clips on small/high-DPI screens)
        content_card = ctk.CTkFrame(
            app,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
            corner_radius=AppTheme.RADIUS,
        )
        content_card.pack(fill="both", expand=True, padx=24, pady=(0, 12))
        self._content_card = content_card

        scroll_body = ctk.CTkScrollableFrame(
            content_card,
            fg_color="transparent",
            corner_radius=0,
        )
        scroll_body.pack(fill="both", expand=True, padx=4, pady=4)

        self.step_frames = [
            self._build_step1(scroll_body),
            self._build_step2(scroll_body),
            self._build_step3(scroll_body),
        ]

    def _build_step1(self, parent: ctk.CTkFrame) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color="transparent")

        ctk.CTkLabel(
            frame,
            text="ขั้นตอนที่ 1: ข้อมูลสถานศึกษาและเลขที่ใบเสร็จ",
            font=(AppTheme.FONT_FAMILY, 15, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        ).pack(anchor="w", padx=24, pady=(20, 4))

        ctk.CTkLabel(
            frame,
            text="กำหนดชื่อสถานศึกษา/หน่วยงานที่จะแสดงบนหัวใบเสร็จรับเงิน และค่าเริ่มต้นของเล่มใบเสร็จ",
            font=AppTheme.FONT_BODY,
            text_color=AppTheme.COLOR_TEXT_MUTED,
        ).pack(anchor="w", padx=24, pady=(0, 18))

        # College Name
        self._add_field_label(frame, "ชื่อสถานศึกษา / หน่วยงาน *")
        ent_college = self._create_entry(frame, self.var_college_name)
        ent_college.pack(fill="x", padx=24, pady=(4, 14))

        # Receipt Settings Row
        row = ctk.CTkFrame(frame, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(0, 14))
        row.grid_columnconfigure(0, weight=1)
        row.grid_columnconfigure(1, weight=1)
        row.grid_columnconfigure(2, weight=2)

        col1 = ctk.CTkFrame(row, fg_color="transparent")
        col1.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkLabel(
            col1, text="เล่มที่ใบเสร็จ *", font=AppTheme.FONT_LABEL, text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(anchor="w")
        self._create_entry(col1, self.var_book_no).pack(fill="x", pady=(4, 0))

        col2 = ctk.CTkFrame(row, fg_color="transparent")
        col2.grid(row=0, column=1, sticky="ew", padx=8)
        ctk.CTkLabel(
            col2, text="คำนำหน้า (Prefix)", font=AppTheme.FONT_LABEL, text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(anchor="w")
        self._create_entry(col2, self.var_prefix, placeholder="เช่น RC- หรือเว้นว่าง").pack(
            fill="x", pady=(4, 0)
        )

        col3 = ctk.CTkFrame(row, fg_color="transparent")
        col3.grid(row=0, column=2, sticky="ew", padx=(8, 0))
        ctk.CTkLabel(
            col3, text="เลขที่ใบเสร็จเริ่มต้น *", font=AppTheme.FONT_LABEL, text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(anchor="w")
        self._create_entry(col3, self.var_start_no).pack(fill="x", pady=(4, 0))

        # Info Box
        info_box = ctk.CTkFrame(
            frame,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            corner_radius=AppTheme.RADIUS,
        )
        info_box.pack(fill="x", padx=24, pady=(12, 0))

        ctk.CTkLabel(
            info_box,
            text="💡 ระบบจะรันเลขที่ใบเสร็จต่อเนื่องอัตโนมัติจากเลขที่เริ่มต้นที่กำหนดไว้ และสามารถปรับแก้ช่วงเลขที่หรือรูปแบบใบเสร็จเพิ่มเติมได้ในหน้าตั้งค่าระบบ",
            font=AppTheme.FONT_CAPTION,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            wraplength=560,
            justify="left",
        ).pack(anchor="w", padx=14, pady=12)

        return frame

    def _build_step2(self, parent: ctk.CTkFrame) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color="transparent")

        ctk.CTkLabel(
            frame,
            text="ขั้นตอนที่ 2: โฟลเดอร์จัดเก็บข้อมูลและส่งออกเอกสาร",
            font=(AppTheme.FONT_FAMILY, 15, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        ).pack(anchor="w", padx=24, pady=(20, 4))

        ctk.CTkLabel(
            frame,
            text="เลือกโฟลเดอร์ปลายทางสำหรับบันทึกใบเสร็จ PDF, Excel และรายงานที่ส่งออกจากโปรแกรม",
            font=AppTheme.FONT_BODY,
            text_color=AppTheme.COLOR_TEXT_MUTED,
        ).pack(anchor="w", padx=24, pady=(0, 18))

        self._add_field_label(frame, "โฟลเดอร์ส่งออกเอกสารเริ่มต้น (Default Export Folder) *")

        browse_row = ctk.CTkFrame(frame, fg_color="transparent")
        browse_row.pack(fill="x", padx=24, pady=(4, 14))

        ent_export = self._create_entry(browse_row, self.var_export_dir)
        ent_export.pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            browse_row,
            text="เลือกโฟลเดอร์...",
            width=130,
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self._browse_export_dir,
        ).pack(side="right")

        ctk.CTkButton(
            frame,
            text="ใช้ค่าเริ่มต้นใน Documents (CollegeFinanceGodApp_Exports)",
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE_ALT,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=AppTheme.FONT_CAPTION,
            command=lambda: self.var_export_dir.set(_default_documents_export_dir()),
        ).pack(anchor="w", padx=24, pady=(0, 18))

        # App Data Location Info Card
        data_card = ctk.CTkFrame(
            frame,
            fg_color=AppTheme.COLOR_SURFACE_ALT,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
            corner_radius=AppTheme.RADIUS,
        )
        data_card.pack(fill="x", padx=24, pady=(4, 0))

        ctk.CTkLabel(
            data_card,
            text="ตำแหน่งฐานข้อมูลและการตั้งค่าระบบ (App Data)",
            font=AppTheme.FONT_LABEL,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(anchor="w", padx=14, pady=(12, 4))

        db_loc = os.path.dirname(os.path.abspath(self.db.db_path)) if getattr(self.db, "db_path", None) else "-"
        ctk.CTkLabel(
            data_card,
            text=f"ฐานข้อมูล SQLite: {db_loc}",
            font=(AppTheme.FONT_MONO, 12),
            text_color=AppTheme.COLOR_TEXT_MUTED,
            wraplength=560,
            justify="left",
        ).pack(anchor="w", padx=14, pady=(0, 4))

        ctk.CTkLabel(
            data_card,
            text="ระบบแยกไฟล์ฐานข้อมูลและไฟล์ตั้งค่าไว้ในพื้นที่ข้อมูลผู้ใช้ เพื่อความปลอดภัยและรองรับการอัปเดตโปรแกรมโดยข้อมูลไม่สูญหาย",
            font=AppTheme.FONT_CAPTION,
            text_color=AppTheme.COLOR_TEXT_MUTED,
            wraplength=560,
            justify="left",
        ).pack(anchor="w", padx=14, pady=(0, 12))

        return frame

    def _build_step3(self, parent: ctk.CTkFrame) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color="transparent")

        ctk.CTkLabel(
            frame,
            text="ขั้นตอนที่ 3: ตั้งค่าบัญชีผู้ดูแลระบบ & สรุปข้อมูล",
            font=(AppTheme.FONT_FAMILY, 15, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        ).pack(anchor="w", padx=24, pady=(16, 4))

        ctk.CTkLabel(
            frame,
            text="เลือกใช้บัญชีเริ่มต้นหรือกำหนดรหัสผ่านผู้ดูแลระบบใหม่ จากนั้นกด 'เสร็จสิ้นและเริ่มใช้งาน'",
            font=AppTheme.FONT_BODY,
            text_color=AppTheme.COLOR_TEXT_MUTED,
        ).pack(anchor="w", padx=24, pady=(0, 10))

        # Radio Mode Selection
        mode_row = ctk.CTkFrame(frame, fg_color="transparent")
        mode_row.pack(fill="x", padx=24, pady=(0, 8))

        ctk.CTkRadioButton(
            mode_row,
            text="ใช้บัญชีเริ่มต้น (admin / admin123)",
            variable=self.var_admin_mode,
            value="default",
            font=AppTheme.FONT_LABEL,
            text_color=AppTheme.COLOR_TEXT,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            command=self._toggle_admin_mode,
        ).pack(side="left", padx=(0, 20))

        ctk.CTkRadioButton(
            mode_row,
            text="กำหนดบัญชีผู้ดูแลระบบใหม่",
            variable=self.var_admin_mode,
            value="custom",
            font=AppTheme.FONT_LABEL,
            text_color=AppTheme.COLOR_TEXT,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            command=self._toggle_admin_mode,
        ).pack(side="left")

        # Custom Admin Form
        self._custom_admin_frame = ctk.CTkFrame(
            frame,
            fg_color=AppTheme.COLOR_SURFACE_ALT,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
            corner_radius=AppTheme.RADIUS,
        )
        self._custom_admin_frame.pack(fill="x", padx=24, pady=(0, 12))
        self._custom_admin_frame.grid_columnconfigure(0, weight=1)
        self._custom_admin_frame.grid_columnconfigure(1, weight=1)

        # Row 0: Username & Full Name
        f_u = ctk.CTkFrame(self._custom_admin_frame, fg_color="transparent")
        f_u.grid(row=0, column=0, sticky="ew", padx=(12, 6), pady=(10, 6))
        ctk.CTkLabel(f_u, text="ชื่อผู้ใช้ (Username) *", font=AppTheme.FONT_CAPTION, text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(anchor="w")
        ent_u = self._create_entry(f_u, self.var_admin_user, height=32)
        ent_u.pack(fill="x", pady=(2, 0))

        f_n = ctk.CTkFrame(self._custom_admin_frame, fg_color="transparent")
        f_n.grid(row=0, column=1, sticky="ew", padx=(6, 12), pady=(10, 6))
        ctk.CTkLabel(f_n, text="ชื่อ-นามสกุลที่แสดง *", font=AppTheme.FONT_CAPTION, text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(anchor="w")
        ent_n = self._create_entry(f_n, self.var_admin_fullname, height=32)
        ent_n.pack(fill="x", pady=(2, 0))

        # Row 1: Password & Confirm
        f_p = ctk.CTkFrame(self._custom_admin_frame, fg_color="transparent")
        f_p.grid(row=1, column=0, sticky="ew", padx=(12, 6), pady=(0, 10))
        ctk.CTkLabel(f_p, text="รหัสผ่านใหม่ (อย่างน้อย 4 ตัว) *", font=AppTheme.FONT_CAPTION, text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(anchor="w")
        ent_p = self._create_entry(f_p, self.var_admin_pass, show="•", height=32)
        ent_p.pack(fill="x", pady=(2, 0))

        f_pc = ctk.CTkFrame(self._custom_admin_frame, fg_color="transparent")
        f_pc.grid(row=1, column=1, sticky="ew", padx=(6, 12), pady=(0, 10))
        ctk.CTkLabel(f_pc, text="ยืนยันรหัสผ่าน *", font=AppTheme.FONT_CAPTION, text_color=AppTheme.COLOR_TEXT_SECONDARY).pack(anchor="w")
        ent_pc = self._create_entry(f_pc, self.var_admin_pass_confirm, show="•", height=32)
        ent_pc.pack(fill="x", pady=(2, 0))

        self._custom_entries = [ent_u, ent_n, ent_p, ent_pc]
        self._toggle_admin_mode()

        # Summary Card
        summary_card = ctk.CTkFrame(
            frame,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            border_width=1,
            border_color=AppTheme.COLOR_SECONDARY_BORDER,
            corner_radius=AppTheme.RADIUS,
        )
        summary_card.pack(fill="x", padx=24, pady=(0, 8))

        ctk.CTkLabel(
            summary_card,
            text="สรุปการตั้งค่าก่อนเริ่มใช้งาน",
            font=AppTheme.FONT_LABEL,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
        ).pack(anchor="w", padx=14, pady=(10, 4))

        for key in ("college", "receipt", "export", "admin"):
            lbl = ctk.CTkLabel(
                summary_card,
                text="",
                font=AppTheme.FONT_CAPTION,
                text_color=AppTheme.COLOR_TEXT_SECONDARY,
                anchor="w",
            )
            lbl.pack(fill="x", padx=14, pady=1)
            self._summary_labels[key] = lbl

        ctk.CTkFrame(summary_card, height=8, fg_color="transparent").pack()

        return frame

    def _add_field_label(self, parent: ctk.CTkFrame, text: str) -> None:
        ctk.CTkLabel(
            parent,
            text=text,
            font=AppTheme.FONT_LABEL,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(anchor="w", padx=24)

    def _create_entry(
        self,
        parent: ctk.CTkFrame,
        variable: ctk.StringVar,
        placeholder: str = "",
        show: str = "",
        height: int = AppTheme.CTRL_H_MD,
    ) -> ctk.CTkEntry:
        kwargs: Dict[str, Any] = {
            "textvariable": variable,
            "height": height,
            "corner_radius": AppTheme.RADIUS,
            "border_width": 1,
            "fg_color": AppTheme.COLOR_INPUT_BG,
            "border_color": AppTheme.COLOR_INPUT_BORDER,
            "text_color": AppTheme.COLOR_TEXT,
            "font": (AppTheme.FONT_FAMILY, 13),
        }
        if placeholder:
            kwargs["placeholder_text"] = placeholder
        if show:
            kwargs["show"] = show
        return ctk.CTkEntry(parent, **kwargs)

    def _browse_export_dir(self) -> None:
        initial = self.var_export_dir.get().strip()
        if not initial or not os.path.isdir(initial):
            initial = os.path.expanduser("~")
        chosen = filedialog.askdirectory(
            title="เลือกโฟลเดอร์สำหรับบันทึกและส่งออกไฟล์",
            initialdir=initial,
        )
        if chosen:
            self.var_export_dir.set(os.path.normpath(chosen))

    def _toggle_admin_mode(self) -> None:
        is_custom = self.var_admin_mode.get() == "custom"
        state = "normal" if is_custom else "disabled"
        for ent in self._custom_entries:
            ent.configure(
                state=state,
                fg_color=AppTheme.COLOR_SURFACE if is_custom else AppTheme.COLOR_SURFACE_MUTED,
            )
        self._refresh_summary()

    def _refresh_summary(self) -> None:
        if not self._summary_labels:
            return
        college = self.var_college_name.get().strip() or "-"
        book = self.var_book_no.get().strip() or "-"
        pfx = self.var_prefix.get().strip()
        start_no = self.var_start_no.get().strip() or "-"
        export_dir = self.var_export_dir.get().strip() or "-"

        if self.var_admin_mode.get() == "custom":
            u = self.var_admin_user.get().strip() or "admin"
            fn = self.var_admin_fullname.get().strip() or "-"
            admin_txt = f"บัญชีใหม่: {u} ({fn})"
        else:
            admin_txt = "บัญชีเริ่มต้น: admin (รหัสผ่าน: admin123)"

        self._summary_labels["college"].configure(text=f"• สถานศึกษา: {college}")
        self._summary_labels["receipt"].configure(
            text=f"• เล่มที่ใบเสร็จ: {book}  |  เลขเริ่มต้น: {pfx}{start_no}"
        )
        self._summary_labels["export"].configure(text=f"• โฟลเดอร์ส่งออก: {export_dir}")
        self._summary_labels["admin"].configure(text=f"• ผู้ดูแลระบบ: {admin_txt}")

    def _show_error(self, msg: str) -> None:
        if self._error_banner and self._error_label:
            self._error_label.configure(text=f"⚠ {msg}")
            if not self._error_banner.winfo_ismapped():
                self._error_banner.pack(
                    fill="x", padx=24, pady=(0, 8), before=self._content_card
                )

    def _clear_error(self) -> None:
        if self._error_banner and self._error_banner.winfo_ismapped():
            self._error_banner.pack_forget()

    def _show_step(self, index: int) -> None:
        self._clear_error()
        self.current_step = index

        for i, frame in enumerate(self.step_frames):
            if i == index:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

        for i, ind in enumerate(self.step_indicators):
            badge: ctk.CTkLabel = ind["badge"]
            lbl: ctk.CTkLabel = ind["label"]
            if i < index:
                badge.configure(fg_color=AppTheme.COLOR_SUCCESS, text_color="#FFFFFF", text="✓")
                lbl.configure(text_color=AppTheme.COLOR_SUCCESS)
            elif i == index:
                badge.configure(
                    fg_color=AppTheme.COLOR_PRIMARY_BLUE, text_color="#FFFFFF", text=str(i + 1)
                )
                lbl.configure(text_color=AppTheme.COLOR_TEXT)
            else:
                badge.configure(
                    fg_color=AppTheme.COLOR_SURFACE_ALT,
                    text_color=AppTheme.COLOR_TEXT_MUTED,
                    text=str(i + 1),
                )
                lbl.configure(text_color=AppTheme.COLOR_TEXT_MUTED)

        if self._btn_back:
            self._btn_back.configure(state="normal" if index > 0 else "disabled")

        if self._btn_next:
            if index == len(self.step_frames) - 1:
                self._btn_next.configure(
                    text="✓ เสร็จสิ้นและเริ่มใช้งาน",
                    fg_color=AppTheme.COLOR_SUCCESS,
                    hover_color=AppTheme.COLOR_SUCCESS_HOVER,
                )
                self._refresh_summary()
            else:
                self._btn_next.configure(
                    text="ถัดไป →",
                    fg_color=AppTheme.COLOR_PRIMARY_BLUE,
                    hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
                )

    def _validate_step(self, index: int) -> bool:
        self._clear_error()
        if index == 0:
            if not self.var_college_name.get().strip():
                self._show_error("กรุณากรอกชื่อสถานศึกษา / หน่วยงาน")
                return False
            if not self.var_book_no.get().strip():
                self._show_error("กรุณากรอกเลขเล่มที่ใบเสร็จ")
                return False
            start_no = self.var_start_no.get().strip()
            if not start_no or not start_no.isdigit():
                self._show_error("เลขที่ใบเสร็จเริ่มต้นต้องเป็นตัวเลขเท่านั้น (เช่น 700605433)")
                return False
        elif index == 1:
            export_dir = self.var_export_dir.get().strip()
            if not export_dir:
                self._show_error("กรุณาเลือกโฟลเดอร์สำหรับส่งออกเอกสาร")
                return False
        elif index == 2:
            if self.var_admin_mode.get() == "custom":
                u = self.var_admin_user.get().strip()
                fn = self.var_admin_fullname.get().strip()
                p = self.var_admin_pass.get()
                pc = self.var_admin_pass_confirm.get()
                if len(u) < 3 or " " in u:
                    self._show_error("ชื่อผู้ใช้ต้องมีอย่างน้อย 3 ตัวอักษร และห้ามมีช่องว่าง")
                    return False
                if not fn:
                    self._show_error("กรุณากรอกชื่อ-นามสกุลผู้ดูแลระบบ")
                    return False
                if len(p) < 4:
                    self._show_error("รหัสผ่านต้องมีอย่างน้อย 4 ตัวอักษร")
                    return False
                if p != pc:
                    self._show_error("รหัสผ่านและยืนยันรหัสผ่านไม่ตรงกัน")
                    return False
        return True

    def _go_back(self) -> None:
        if self.current_step > 0:
            self._show_step(self.current_step - 1)

    def _go_next(self) -> None:
        if not self._validate_step(self.current_step):
            return
        if self.current_step < len(self.step_frames) - 1:
            self._show_step(self.current_step + 1)
        else:
            self._finish_setup()

    def _finish_setup(self) -> None:
        export_dir = os.path.normpath(self.var_export_dir.get().strip())
        try:
            os.makedirs(export_dir, exist_ok=True)
        except Exception as e:
            self._show_error(f"ไม่สามารถสร้างโฟลเดอร์ส่งออกได้: {e}")
            return

        # Persist admin account changes if custom mode selected
        if self.var_admin_mode.get() == "custom":
            try:
                self._apply_custom_admin(
                    username=self.var_admin_user.get().strip(),
                    full_name=self.var_admin_fullname.get().strip(),
                    password=self.var_admin_pass.get(),
                    college_name=self.var_college_name.get().strip(),
                )
            except Exception as e:
                self._show_error(f"ไม่สามารถบันทึกบัญชีผู้ดูแลระบบได้: {e}")
                return

        # Update config and persist setup_completed = True
        self.config["college_name"] = self.var_college_name.get().strip()
        self.config["receipt_book_no"] = self.var_book_no.get().strip()
        self.config["receipt_prefix"] = self.var_prefix.get().strip()
        self.config["receipt_no_start"] = self.var_start_no.get().strip()
        self.config["default_export_folder"] = export_dir
        if not str(self.config.get("fiscal_year") or "").strip():
            self.config["fiscal_year"] = get_current_buddhist_year()
        if not str(self.config.get("current_semester") or "").strip():
            self.config["current_semester"] = get_default_term()
        self.config["setup_completed"] = True

        try:
            if self.base_dir is not None:
                save_config(self.config, self.base_dir)
            else:
                save_config(self.config)
        except Exception as e:
            self._show_error(f"ไม่สามารถบันทึกไฟล์ตั้งค่าได้: {e}")
            return

        self.completed = True
        if self.app is not None:
            self.app.destroy()

    def _apply_custom_admin(
        self,
        username: str,
        full_name: str,
        password: str,
        college_name: str,
    ) -> None:
        pwd_hash = SecurityManager.hash_password(password)
        dept = f"งานการเงิน {college_name}"
        with self.db._connect() as conn:
            existing_target = conn.execute(
                "SELECT id FROM users WHERE username = ?", (username,)
            ).fetchone()
            if existing_target:
                conn.execute(
                    "UPDATE users SET password_hash = ?, full_name = ?, role = 'ADMIN', "
                    "department = ?, active = 1 WHERE username = ?",
                    (pwd_hash, full_name, dept, username),
                )
                return

            existing_default = conn.execute(
                "SELECT id FROM users WHERE username = 'admin'"
            ).fetchone()
            if existing_default:
                conn.execute(
                    "UPDATE users SET username = ?, password_hash = ?, full_name = ?, "
                    "role = 'ADMIN', department = ?, active = 1 WHERE username = 'admin'",
                    (username, pwd_hash, full_name, dept),
                )
            else:
                conn.execute(
                    "INSERT INTO users (username, password_hash, full_name, position, role, department) "
                    "VALUES (?, ?, ?, 'ผู้ดูแลระบบ', 'ADMIN', ?)",
                    (username, pwd_hash, full_name, dept),
                )

    def _on_cancel(self) -> None:
        if messagebox.askyesno(
            "ยกเลิกการตั้งค่าเริ่มต้น",
            "ยังไม่ได้บันทึกการตั้งค่าเริ่มต้น ต้องการปิดโปรแกรมใช่หรือไม่?",
        ):
            self.completed = False
            if self.app is not None:
                self.app.destroy()


def run_setup_wizard_if_needed(
    db: DatabaseManager,
    config: Dict[str, Any],
    base_dir: Optional[str] = None,
) -> bool:
    """
    Runs the First-Run Setup Wizard if `config.get('setup_completed')` is False.
    Returns True if setup is completed (either already or just now), False if cancelled.
    """
    if config.get("setup_completed", False):
        return True
    wizard = SetupWizard(db=db, config=config, base_dir=base_dir)
    return wizard.show()
