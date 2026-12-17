import datetime
import inspect
import os
import sys
import traceback
from tkinter import messagebox
from typing import Any, Callable, Dict, List, Optional
import customtkinter as ctk

from core.config import (
    append_error_log,
    backup_database,
    get_default_term,
    get_error_log_path,
    save_config,
)
from core.database import DatabaseManager
from core.models import UserSession
from core.security import SecurityManager
from exporters.webhook_exporter import FinanceWebhookDispatcher
from ui.components import SearchableDropdown
from ui.icon_manager import IconManager
from ui.theme import AppTheme
from ui.tutorial_overlay import (
    InteractiveTutorialManager,
    TutorialStep,
    TutorialWelcomeDialog,
)
from ui.batch_class_view import BatchClassReceiptView
from ui.dashboard_view import DashboardView
from ui.receipt_gallery_view import ReceiptGalleryView
from ui.views import (
    CourseRegistrationView,
    ReceiptRegisterView,
    SettingsAndBackupView,
    SmartReceiptPOSView,
    StudentAndFeeCatalogView,
)


class MainWindow:
    """
    Minimal, Ultra-Clean Single-Root-Window for Suphanburi Vocational College (SPVC).
    Unified Corporate Navy & Slate palette with zero clashing colors.
    Modern vector PNG icons for navigation items (No cheap emojis).
    """

    def __init__(
        self,
        db: DatabaseManager,
        session: UserSession,
        config: Dict[str, Any],
        on_logout: Optional[Callable[[], None]] = None,
        root: Optional[ctk.CTk] = None,
    ):
        self.db = db
        self.session = session
        self.config = config
        self.on_logout = on_logout
        self._provided_root = root
        self._owns_root = root is None
        self._shell_frame: Optional[ctk.CTkFrame] = None
        self._closed = False
        self.webhook = FinanceWebhookDispatcher(
            webhook_url=config.get("webhook_url", ""),
            enabled=config.get("webhook_enabled", False),
            alert_threshold=config.get("webhook_alert_threshold", 50000.0),
        )
        self.nav_buttons: Dict[str, ctk.CTkButton] = {}
        self._view_cache: Dict[str, ctk.CTkFrame] = {}
        self.current_view = None
        self.current_tab_key = "dashboard"
        self.top_header = None
        self.lbl_header_title = None
        self.lbl_profile_avatar = None
        self.lbl_user_name = None
        self.lbl_user_role = None
        self.btn_logout = None
        self.lbl_bottom_meta: Optional[ctk.CTkLabel] = None
        self._propagating_config_update: bool = False
        self.btn_tutorial: Optional[ctk.CTkButton] = None
        self.tutorial_manager: Optional[InteractiveTutorialManager] = None
        self._welcome_dialog: Optional[TutorialWelcomeDialog] = None
        self._transition_curtain: Optional[Any] = None
        self._suppress_page_repaint: bool = False
        self.sidebar_is_collapsed = False
        self.SIDEBAR_EXPANDED_WIDTH = 250
        self.SIDEBAR_COLLAPSED_WIDTH = 72

        self.nav_items_config = [
            ("dashboard", "ภาพรวมการเงิน"),
            ("pos", "ออกใบเสร็จรับเงิน (POS)"),
            ("batch_pos", "จัดใบเสร็จทั้งห้อง"),
            ("registration", "ทะเบียนวิชา (อศท.28)"),
            ("students", "ฐานข้อมูลนักศึกษา"),
            ("receipts", "ประวัติใบเสร็จ"),
            ("gallery", "คลังภาพใบเสร็จ"),
            ("settings", "ตั้งค่าระบบ"),
        ]
        self.TAB_PERMISSIONS: Dict[str, str] = {
            "dashboard": "dashboard.view",
            "pos": "students.pay",
            "batch_pos": "students.pay",
            "registration": "students.manage",
            "students": "students.view",
            "receipts": "ledger.view",
            "gallery": "gallery.view",
            "settings": "settings.manage",
        }

    def _has_tab_permission(self, tab_key: str) -> bool:
        """Checks RBAC permission for accessing the given sidebar tab."""
        req_perm = self.TAB_PERMISSIONS.get(tab_key)
        if not req_perm:
            return True
        role = getattr(self.session, "role", "") if self.session is not None else ""
        return SecurityManager.has_permission(role, req_perm)

    def show(self):
        ctk.set_appearance_mode("Light")
        ctk.set_default_color_theme("blue")

        if self._provided_root is not None:
            self.root = self._provided_root
            self._owns_root = False
        else:
            self.root = ctk.CTk()
            self._owns_root = True

        # Global Error Guard: Never fail silently anywhere in the application
        self.root.report_callback_exception = self._on_tkinter_callback_exception
        sys.excepthook = self._on_tkinter_callback_exception
        IconManager.set_window_icon(self.root)
        self.root.title(
            f"ระบบออกใบเสร็จรับเงินค่าเทอม - {self.config.get('college_name', 'วิทยาลัยอาชีวศึกษาสุพรรณบุรี')}"
        )
        self.root.resizable(True, True)
        self.root.minsize(1024, 620)
        self.root.geometry("1200x680+20+20")
        self.root.configure(fg_color=AppTheme.COLOR_BG)

        # Build the entire shell inside an unpacked container so nothing paints progressively
        self._shell_frame = ctk.CTkFrame(self.root, corner_radius=0, fg_color=AppTheme.COLOR_BG)

        # Left Navigation Sidebar (Executive Deep Navy)
        self.sidebar = ctk.CTkFrame(
            self._shell_frame,
            width=self.SIDEBAR_EXPANDED_WIDTH,
            corner_radius=0,
            fg_color=AppTheme.COLOR_SIDEBAR,
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # 1. Top Section (Brand Header & Cashier Selector)
        self.sidebar_top = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.sidebar_top.pack(side="top", fill="x", padx=12, pady=(18, 10))

        brand_row = ctk.CTkFrame(self.sidebar_top, fg_color="transparent")
        brand_row.pack(fill="x")

        self.brand_text_box = ctk.CTkFrame(brand_row, fg_color="transparent")
        self.brand_text_box.pack(side="left", fill="x", expand=True)

        brand_icon = IconManager.get_icon("brand", state="accent", size=(28, 28))
        self.lbl_brand_title = ctk.CTkLabel(
            self.brand_text_box,
            text="  อศ.สุพรรณบุรี",
            image=brand_icon,
            compound="left",
            font=(AppTheme.FONT_FAMILY, 18, "bold"),
            text_color="#F8FAFC",
            anchor="w",
        )
        self.lbl_brand_title.pack(fill="x")

        self.lbl_brand_sub = ctk.CTkLabel(
            self.brand_text_box,
            text="ระบบการเงิน & ออกใบเสร็จ",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color="#94A3B8",
            anchor="w",
        )
        self.lbl_brand_sub.pack(fill="x", pady=(1, 0))

        chevron_left = IconManager.get_icon("chevron_left", state="normal", size=(14, 14))
        self.btn_toggle_sidebar = ctk.CTkButton(
            brand_row,
            text="",
            image=chevron_left,
            width=32,
            height=32,
            corner_radius=0,
            fg_color="#1E293B",
            hover_color="#334155",
            command=self.toggle_sidebar,
        )
        self.btn_toggle_sidebar.pack(side="right")

        # Cashier Selector (Cohesive dark slate card inside sidebar_top)
        self.user_box = ctk.CTkFrame(self.sidebar_top, fg_color="transparent")
        self.user_box.pack(fill="x", pady=(12, 0))

        ctk.CTkLabel(
            self.user_box,
            text="ผู้รับเงิน:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color="#94A3B8",
            anchor="w",
        ).pack(fill="x", padx=2, pady=(0, 4))

        self.cashier_var = ctk.StringVar(master=self.root, value=self.session.full_name)
        staff_options = [
            "นางสาวสุพรรณี ศรีอาชีวะ",
            "คุณกนกวรรณ รับชำระค่าเทอม",
            "เจ้าหน้าที่การเงิน อศ.สุพรรณบุรี",
        ]
        self.opt_cashier = SearchableDropdown(
            self.user_box,
            values=staff_options,
            variable=self.cashier_var,
            height=36,
            corner_radius=AppTheme.RADIUS_INPUT,
            fg_color="#1E293B",
            button_color="#334155",
            button_hover_color="#475569",
            text_color="#F8FAFC",
            dropdown_fg_color="#FFFFFF",
            dropdown_hover_color="#EFF6FF",
            dropdown_text_color="#0F172A",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            dropdown_font=(AppTheme.FONT_FAMILY, 13),
            command=self.on_change_cashier,
        )
        self.opt_cashier.pack(fill="x")
        if not SecurityManager.has_permission(getattr(self.session, "role", ""), "students.pay"):
            try:
                self.opt_cashier.configure(state="disabled")
            except Exception:
                pass

        # Subtle divider between brand/cashier header and navigation
        ctk.CTkFrame(self.sidebar, height=1, fg_color="#1E293B").pack(fill="x", padx=12, pady=(4, 4))

        # 2. Middle Navigation Section (Buttons with Vector CTkImage Icons)
        self.sidebar_nav = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.sidebar_nav.pack(side="top", fill="both", expand=True, pady=(6, 4))

        for key, full_label in self.nav_items_config:
            icon_img = IconManager.get_icon(key, state="normal", size=(20, 20))
            btn = ctk.CTkButton(
                self.sidebar_nav,
                text=f"  {full_label}",
                image=icon_img,
                compound="left",
                anchor="w",
                height=42,
                corner_radius=AppTheme.RADIUS_BTN,
                fg_color="transparent",
                hover_color=AppTheme.COLOR_SIDEBAR_HOVER,
                text_color="#CBD5E1",
                font=(AppTheme.FONT_FAMILY, 13, "bold"),
                command=lambda k=key: self.switch_tab(k),
            )
            self.nav_buttons[key] = btn
            if key == "registration" and not bool(self.config.get("show_course_registration", False)):
                continue
            if not self._has_tab_permission(key):
                continue
            btn.pack(fill="x", padx=12, pady=3)

        self.refresh_nav_visibility()

        # 3. Bottom Section (Exit & System Semester Info)
        self.sidebar_bottom = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.sidebar_bottom.pack(side="bottom", fill="x", padx=12, pady=(0, 16))

        ctk.CTkFrame(self.sidebar_bottom, height=1, fg_color="#1E293B").pack(fill="x", pady=(0, 12))

        self.lbl_bottom_meta = ctk.CTkLabel(
            self.sidebar_bottom,
            text=self._format_bottom_meta_text(),
            font=(AppTheme.FONT_FAMILY, 12),
            text_color="#64748B",
        )
        self.lbl_bottom_meta.pack(side="top", pady=(0, 8))

        self.btn_tutorial = ctk.CTkButton(
            self.sidebar_bottom,
            text="❓ สอนใช้งาน",
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#1E3A8A",
            hover_color="#1D4ED8",
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.start_tutorial,
        )
        self.btn_tutorial.pack(side="top", fill="x", pady=(0, 8))

        exit_icon = IconManager.get_icon("exit", state="normal", size=(18, 18))
        self.btn_exit = ctk.CTkButton(
            self.sidebar_bottom,
            text="  ออกจากโปรแกรม",
            image=exit_icon,
            compound="left",
            height=AppTheme.CTRL_H_MD,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#1E293B",
            hover_color="#334155",
            text_color="#CBD5E1",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            command=self.on_close,
        )
        self.btn_exit.pack(side="top", fill="x")

        # Right Workspace Shell (Global Top Header + Content Area)
        self.right_shell = ctk.CTkFrame(self._shell_frame, corner_radius=0, fg_color=AppTheme.COLOR_BG)
        self.right_shell.pack(side="right", fill="both", expand=True)

        self._build_top_header(self.right_shell)

        # Main Workspace Area (generous breathing room)
        self.content_area = ctk.CTkFrame(self.right_shell, corner_radius=0, fg_color=AppTheme.COLOR_BG)
        self.content_area.pack(side="top", fill="both", expand=True, padx=24, pady=20)
        self.content_area.grid_rowconfigure(0, weight=1)
        self.content_area.grid_columnconfigure(0, weight=1)
        self.content_area._grid_configured = True

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.switch_tab("dashboard")
        self._shell_frame.pack(fill="both", expand=True)
        try:
            self.root.attributes("-alpha", 1.0)
        except Exception:
            pass
        try:
            self.root.state("zoomed")
        except Exception:
            pass
        self.ensure_page_ready()
        self.root.lift()
        self.root.focus_force()
        if not self.config.get("tutorial_completed", False):
            self.root.after(450, self._maybe_show_tutorial_welcome)
        self.root.mainloop()

    def is_button_packed(self, btn: Optional[ctk.CTkButton]) -> bool:
        """Safely checks if a widget is currently packed into the layout."""
        if not btn:
            return False
        try:
            return bool(btn.pack_info())
        except Exception:
            return False

    def _format_bottom_meta_text(self) -> str:
        """Formats the bottom-left sidebar badge text from current config."""
        book_no = self.config.get("receipt_book_no") or "7006"
        semester = self.config.get("current_semester") or get_default_term()
        return f"เล่มที่ {book_no} • ภาคเรียน {semester}"

    def _refresh_bottom_meta(self) -> None:
        """Updates the sidebar book/term badge and window title from current config."""
        lbl = getattr(self, "lbl_bottom_meta", None)
        if lbl is not None:
            exists = True
            if hasattr(lbl, "winfo_exists"):
                try:
                    exists = bool(lbl.winfo_exists())
                except Exception:
                    exists = False
            if exists:
                try:
                    lbl.configure(text=self._format_bottom_meta_text())
                except Exception:
                    pass

        root = getattr(self, "root", None)
        if root is not None:
            exists = True
            if hasattr(root, "winfo_exists"):
                try:
                    exists = bool(root.winfo_exists())
                except Exception:
                    exists = False
            if exists:
                try:
                    root.title(
                        f"ระบบออกใบเสร็จรับเงินค่าเทอม - {self.config.get('college_name', 'วิทยาลัยอาชีวศึกษาสุพรรณบุรี')}"
                    )
                except Exception:
                    pass

    @staticmethod
    def _accepts_kwarg(target_cls: Any, kwarg_name: str) -> bool:
        """Returns True if target_cls.__init__ accepts kwarg_name or **kwargs."""
        try:
            sig = inspect.signature(target_cls.__init__)
        except (TypeError, ValueError):
            return False
        for param in sig.parameters.values():
            if param.kind == inspect.Parameter.VAR_KEYWORD or param.name == kwarg_name:
                return True
        return False

    def on_config_updated(self):
        """Propagates config/term updates live to navigation, sidebar badge, and all cached/open views."""
        if getattr(self, "_propagating_config_update", False):
            return
        self._propagating_config_update = True
        try:
            self.refresh_nav_visibility()
            self._refresh_bottom_meta()

            seen_ids = set()
            views_to_notify: List[Any] = []
            for view in list(self._view_cache.values()):
                if view is not None and id(view) not in seen_ids:
                    seen_ids.add(id(view))
                    views_to_notify.append(view)
            if self.current_view is not None and id(self.current_view) not in seen_ids:
                views_to_notify.append(self.current_view)

            for view in views_to_notify:
                if hasattr(view, "winfo_exists"):
                    try:
                        if not view.winfo_exists():
                            continue
                    except Exception:
                        continue
                hook = getattr(view, "on_config_updated", None)
                if callable(hook):
                    try:
                        hook()
                    except Exception:
                        pass
        finally:
            self._propagating_config_update = False

    def refresh_nav_visibility(self):
        """Shows or hides navigation items based on RBAC permissions and config."""
        show_reg = bool(self.config.get("show_course_registration", False))
        pad = 8 if self.sidebar_is_collapsed else 12

        for key, _label in self.nav_items_config:
            btn = self.nav_buttons.get(key)
            if not btn:
                continue
            allowed = self._has_tab_permission(key) and (key != "registration" or show_reg)
            is_packed = self.is_button_packed(btn)
            if allowed:
                if not is_packed:
                    if key == "registration":
                        btn_stu = self.nav_buttons.get("students")
                        if btn_stu and self.is_button_packed(btn_stu):
                            btn.pack(fill="x", padx=pad, pady=3, before=btn_stu)
                        else:
                            btn.pack(fill="x", padx=pad, pady=3)
                    else:
                        btn.pack(fill="x", padx=pad, pady=3)
            else:
                if is_packed:
                    btn.pack_forget()
                if self.current_tab_key == key and key != "dashboard":
                    self.switch_tab("dashboard")
                self._discard_cached_view(key)

    def toggle_sidebar(self):
        """Toggles the navigation sidebar between Expanded (275px) and Collapsed (72px) modes."""
        self.sidebar_is_collapsed = not self.sidebar_is_collapsed
        if self.sidebar_is_collapsed:
            # Collapse Sidebar
            self.sidebar.configure(width=self.SIDEBAR_COLLAPSED_WIDTH)
            chevron_right = IconManager.get_icon("chevron_right", state="normal", size=(14, 14))
            self.btn_toggle_sidebar.configure(image=chevron_right, text="")
            self.brand_text_box.pack_forget()
            self.user_box.pack_forget()
            self.lbl_bottom_meta.pack_forget()
            if self.btn_tutorial is not None:
                self.btn_tutorial.configure(text="❓")
            exit_icon = IconManager.get_icon("exit", state="normal", size=(20, 20))
            self.btn_exit.configure(image=exit_icon, text="")

            for key, _full_label in self.nav_items_config:
                btn = self.nav_buttons.get(key)
                if btn:
                    state = "active" if key == self.current_tab_key else "normal"
                    icon = IconManager.get_icon(key, state=state, size=(22, 22))
                    btn.configure(
                        text="",
                        image=icon,
                        anchor="center",
                    )
                    if self.is_button_packed(btn):
                        btn.pack_configure(padx=8)
        else:
            # Expand Sidebar
            self.sidebar.configure(width=self.SIDEBAR_EXPANDED_WIDTH)
            chevron_left = IconManager.get_icon("chevron_left", state="normal", size=(14, 14))
            self.btn_toggle_sidebar.configure(image=chevron_left, text="")
            self.brand_text_box.pack(side="left", fill="x", expand=True)
            self.user_box.pack(fill="x", pady=(12, 0))
            self.lbl_bottom_meta.pack(
                side="top",
                pady=(0, 8),
                before=self.btn_tutorial if self.btn_tutorial is not None else self.btn_exit,
            )
            if self.btn_tutorial is not None:
                self.btn_tutorial.configure(text="❓ สอนใช้งาน")
            exit_icon = IconManager.get_icon("exit", state="normal", size=(18, 18))
            self.btn_exit.configure(image=exit_icon, text="  ออกจากโปรแกรม", compound="left")

            for key, full_label in self.nav_items_config:
                btn = self.nav_buttons.get(key)
                if btn:
                    state = "active" if key == self.current_tab_key else "normal"
                    icon = IconManager.get_icon(key, state=state, size=(20, 20))
                    btn.configure(
                        text=f"  {full_label}",
                        image=icon,
                        compound="left",
                        anchor="w",
                        font=(AppTheme.FONT_FAMILY, 13, "bold"),
                    )
                    if self.is_button_packed(btn):
                        btn.pack_configure(padx=12)

        self.refresh_nav_visibility()

    def _get_tab_title(self, tab_key: str) -> str:
        """Returns the Thai display title for a navigation tab key."""
        for key, label in self.nav_items_config:
            if key == tab_key:
                return label
        return "ระบบการเงินและออกใบเสร็จ"

    def _build_top_header(self, parent) -> ctk.CTkFrame:
        """Builds the global top app header with current view title, user profile, and logout button."""
        self.top_header = ctk.CTkFrame(
            parent,
            height=56,
            corner_radius=0,
            fg_color=AppTheme.COLOR_SURFACE,
        )
        self.top_header.pack(side="top", fill="x")
        self.top_header.pack_propagate(False)

        ctk.CTkFrame(parent, height=1, fg_color=AppTheme.COLOR_BORDER).pack(side="top", fill="x")

        # Left side: active tab title
        left_box = ctk.CTkFrame(self.top_header, fg_color="transparent")
        left_box.pack(side="left", fill="y", padx=24)

        self.lbl_header_title = ctk.CTkLabel(
            left_box,
            text=self._get_tab_title(self.current_tab_key),
            font=(AppTheme.FONT_FAMILY, 16, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
        )
        self.lbl_header_title.pack(side="left", pady=12)

        # Right side: profile avatar, user name, role badge, logout button
        right_box = ctk.CTkFrame(self.top_header, fg_color="transparent")
        right_box.pack(side="right", fill="y", padx=24)

        display_name = (getattr(self.session, "full_name", "") or getattr(self.session, "username", "") or "ผู้ใช้งาน").strip()
        role_text = (getattr(self.session, "role", "") or "STAFF").strip().upper()
        initial_char = display_name[0].upper() if display_name else "U"

        self.lbl_profile_avatar = ctk.CTkLabel(
            right_box,
            text=initial_char,
            width=32,
            height=32,
            corner_radius=16,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
        )
        self.lbl_profile_avatar.pack(side="left", padx=(0, 8), pady=12)

        self.lbl_user_name = ctk.CTkLabel(
            right_box,
            text=display_name,
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        )
        self.lbl_user_name.pack(side="left", padx=(0, 8), pady=12)

        role_colors = {
            "ADMIN": ("#EFF6FF", AppTheme.COLOR_PRIMARY_BLUE),
            "FINANCE": ("#ECFDF5", "#047857"),
            "AUDITOR": ("#FEF3C7", "#B45309"),
        }
        badge_bg, badge_fg = role_colors.get(role_text, ("#EFF6FF", AppTheme.COLOR_PRIMARY_BLUE))
        self.lbl_user_role = ctk.CTkLabel(
            right_box,
            text=role_text,
            height=24,
            corner_radius=6,
            fg_color=badge_bg,
            text_color=badge_fg,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            padx=10,
        )
        self.lbl_user_role.pack(side="left", padx=(0, 14), pady=12)

        self.btn_logout = ctk.CTkButton(
            right_box,
            text="ออกจากระบบ",
            width=104,
            height=32,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color="#FEF2F2",
            hover_color="#FEE2E2",
            text_color=AppTheme.COLOR_DANGER,
            border_width=1,
            border_color="#FECACA",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.logout,
        )
        self.btn_logout.pack(side="left", pady=12)
        return self.top_header

    def on_change_cashier(self, new_name: str):
        self.session.full_name = new_name
        if self.lbl_user_name is not None:
            try:
                if self.lbl_user_name.winfo_exists():
                    self.lbl_user_name.configure(text=new_name)
            except Exception:
                pass
        if self.lbl_profile_avatar is not None and new_name:
            try:
                if self.lbl_profile_avatar.winfo_exists():
                    self.lbl_profile_avatar.configure(text=new_name.strip()[0].upper())
            except Exception:
                pass

    def _discard_cached_view(self, tab_key: str):
        """Destroys and removes a cached view if it is not currently displayed."""
        cached = self._view_cache.get(tab_key)
        if cached is not None and cached is not self.current_view:
            self._view_cache.pop(tab_key, None)
            try:
                if cached.winfo_exists():
                    cached.destroy()
            except Exception:
                pass

    def _create_view(self, tab_key: str) -> Optional[ctk.CTkFrame]:
        """Instantiates the view widget for the given tab key."""
        if tab_key == "dashboard":
            return DashboardView(
                self.content_area, self.db, self.session, self.config, on_navigate=self.switch_tab
            )
        if tab_key == "pos":
            pos_kwargs: Dict[str, Any] = {
                "on_navigate": self.navigate_to,
                "on_open_in_gallery": self.open_receipt_in_gallery,
            }
            if self._accepts_kwarg(SmartReceiptPOSView, "on_config_updated"):
                pos_kwargs["on_config_updated"] = self.on_config_updated
            return SmartReceiptPOSView(
                self.content_area,
                self.db,
                self.session,
                self.config,
                self.webhook,
                **pos_kwargs,
            )
        if tab_key == "batch_pos":
            return BatchClassReceiptView(
                self.content_area,
                self.db,
                self.session,
                self.config,
                on_navigate=self.switch_tab,
                on_open_in_gallery=self.open_receipt_in_gallery,
            )
        if tab_key == "registration":
            reg_kwargs: Dict[str, Any] = {}
            if self._accepts_kwarg(CourseRegistrationView, "on_navigate"):
                reg_kwargs["on_navigate"] = self.navigate_to
            return CourseRegistrationView(self.content_area, self.db, self.session, self.config, **reg_kwargs)
        if tab_key == "students":
            stu_kwargs: Dict[str, Any] = {}
            if self._accepts_kwarg(StudentAndFeeCatalogView, "on_config_updated"):
                stu_kwargs["on_config_updated"] = self.on_config_updated
            if self._accepts_kwarg(StudentAndFeeCatalogView, "on_navigate"):
                stu_kwargs["on_navigate"] = self.navigate_to
            return StudentAndFeeCatalogView(self.content_area, self.db, self.session, self.config, **stu_kwargs)
        if tab_key == "receipts":
            return ReceiptRegisterView(
                self.content_area,
                self.db,
                self.session,
                self.config,
                on_navigate=self.switch_tab,
                on_open_in_gallery=self.open_receipt_in_gallery,
            )
        if tab_key == "gallery":
            return ReceiptGalleryView(
                self.content_area,
                self.db,
                self.session,
                self.config,
                on_navigate=self.switch_tab,
                on_open_in_history=self.open_receipt_in_history,
            )
        if tab_key == "settings":
            return SettingsAndBackupView(
                self.content_area,
                self.db,
                self.session,
                self.config,
                webhook=self.webhook,
                on_config_updated=self.on_config_updated,
            )
        return None

    def _set_nav_button_active(self, tab_key: str, active: bool):
        btn = self.nav_buttons.get(tab_key)
        if not btn:
            return
        icon_size = (22, 22) if self.sidebar_is_collapsed else (20, 20)
        if active:
            btn.configure(
                fg_color=AppTheme.COLOR_SIDEBAR_ACTIVE,
                text_color="#FFFFFF",
                image=IconManager.get_icon(tab_key, state="active", size=icon_size),
            )
        else:
            btn.configure(
                fg_color="transparent",
                text_color="#CBD5E1",
                image=IconManager.get_icon(tab_key, state="normal", size=icon_size),
            )

    def ensure_page_ready(self, view: Optional[Any] = None) -> bool:
        """
        Ensures the given (or current) view has finished computing its layout, geometry,
        and painting before being revealed to the user. Safe to call from both normal
        navigation and the interactive tutorial overlay.
        """
        from ui.tutorial_overlay import flush_ui_rendering

        target = view if view is not None else self.current_view
        widgets = [
            w
            for w in (target, getattr(self, "content_area", None), getattr(self, "root", None))
            if w is not None
        ]
        for _pass in range(2):
            for widget in widgets:
                try:
                    if widget.winfo_exists():
                        widget.update_idletasks()
                except Exception:
                    pass
        if widgets:
            flush_ui_rendering(*widgets, repaint=not getattr(self, "_suppress_page_repaint", False))
        if target is None:
            return False
        try:
            return bool(target.winfo_exists())
        except Exception:
            return False

    def switch_tab(self, tab_key: str):
        if tab_key == "registration" and not self.config.get("show_course_registration", False):
            self._discard_cached_view("registration")
            if self.current_tab_key != "dashboard" or self.current_view is None:
                self.switch_tab("dashboard")
            return

        if not self._has_tab_permission(tab_key):
            role_label = (getattr(self.session, "role", "") or "STAFF").strip().upper()
            tab_title = self._get_tab_title(tab_key)
            try:
                messagebox.showwarning(
                    "ไม่มีสิทธิ์เข้าถึงเมนูนี้",
                    f"สิทธิ์ผู้ใช้งานปัจจุบัน ({role_label}) ไม่มีสิทธิ์เข้าถึงหน้า '{tab_title}'",
                    parent=getattr(self, "root", None),
                )
            except Exception:
                pass
            if tab_key != "dashboard" and (self.current_tab_key != "dashboard" or self.current_view is None):
                if self._has_tab_permission("dashboard"):
                    self.switch_tab("dashboard")
            return

        if tab_key == self.current_tab_key and self.current_view is not None:
            return

        # Dismiss any open SearchableDropdown popup before switching views
        active_dd = SearchableDropdown._active_dropdown
        if active_dd is not None:
            try:
                active_dd._commit_or_restore_and_close()
            except Exception:
                try:
                    active_dd._close_popup()
                except Exception:
                    pass

        from ui.tutorial_overlay import WindowTransitionCurtain, freeze_window_redraw

        prev_key = self.current_tab_key
        old_view = self.current_view
        freeze_target = self._shell_frame if self._shell_frame is not None else getattr(self, "right_shell", None)

        if self._transition_curtain is None and getattr(self, "root", None) is not None:
            try:
                self._transition_curtain = WindowTransitionCurtain(self.root)
            except Exception:
                self._transition_curtain = None

        curtain = self._transition_curtain
        curtain_cm = curtain.atomic_transition() if curtain is not None else None

        if curtain_cm is not None:
            curtain_cm.__enter__()
        try:
            with freeze_window_redraw(freeze_target) as is_frozen:
                self.current_tab_key = tab_key
                if prev_key != tab_key:
                    self._set_nav_button_active(prev_key, active=False)
                self._set_nav_button_active(tab_key, active=True)

                view = self._view_cache.get(tab_key)
                is_cached = False
                if view is not None:
                    try:
                        is_cached = bool(view.winfo_exists())
                    except Exception:
                        is_cached = False

                if not is_cached or view is None:
                    view = self._create_view(tab_key)
                    if view is not None:
                        self._view_cache[tab_key] = view

                if self.content_area is not None and not getattr(self.content_area, "_grid_configured", False):
                    self.content_area.grid_rowconfigure(0, weight=1)
                    self.content_area.grid_columnconfigure(0, weight=1)
                    self.content_area._grid_configured = True

                if old_view is not None and old_view is not view:
                    if hasattr(old_view, "on_hide"):
                        try:
                            old_view.on_hide()
                        except Exception:
                            pass

                self.current_view = view
                if self.lbl_header_title is not None:
                    try:
                        if self.lbl_header_title.winfo_exists():
                            self.lbl_header_title.configure(text=self._get_tab_title(tab_key))
                    except Exception:
                        pass

                if self.current_view is not None:
                    if self.current_view.winfo_manager() != "grid":
                        self.current_view.grid(row=0, column=0, sticky="nsew")
                    if old_view is not None and old_view is not self.current_view:
                        try:
                            self.current_view.lower(old_view)
                        except Exception:
                            try:
                                self.current_view.lower()
                            except Exception:
                                pass

                    if is_cached and hasattr(self.current_view, "on_show"):
                        self.current_view.on_show()

                    # Settle layout, scrollable canvases, and deferred card/thumbnail batches
                    # BEFORE raising and BEFORE unfreezing redraw so widgets never paint live.
                    prev_suppress = getattr(self, "_suppress_page_repaint", False)
                    self._suppress_page_repaint = is_frozen
                    try:
                        self.ensure_page_ready(self.current_view)
                    finally:
                        self._suppress_page_repaint = prev_suppress

                    self.current_view.tkraise()
                    if old_view is not None and old_view is not self.current_view:
                        try:
                            if old_view.winfo_exists() and old_view.winfo_manager() == "grid":
                                old_view.grid_remove()
                        except Exception:
                            pass

            # Finish painting the entire new page into root's DWM surface WHILE the snapshot
            # curtain is still covering root, so withdrawing the curtain reveals it atomically.
            if self.current_view is not None:
                self.ensure_page_ready(self.current_view)
        finally:
            if curtain_cm is not None:
                curtain_cm.__exit__(None, None, None)

    def navigate_to(self, target: str) -> None:
        """
        Rich navigation helper supporting deep-link targets such as:
        - 'settings:fees' (switches to Settings -> Fee Catalog / Credits tab)
        - 'registration:<student_code>' (enables registration tab if hidden and focuses student)
        - any standard tab key ('students', 'pos', 'batch_pos', 'registration', etc.)
        """
        raw = str(target or "").strip()
        if not raw:
            return
        if ":" in raw:
            tab_key, sub_arg = raw.split(":", 1)
            tab_key = tab_key.strip()
            sub_arg = sub_arg.strip()
        else:
            tab_key, sub_arg = raw, ""

        if tab_key == "registration" and not self.config.get("show_course_registration", False):
            self.config["show_course_registration"] = True
            try:
                save_config(self.config)
            except Exception:
                pass
            self.refresh_nav_visibility()

        self.switch_tab(tab_key)
        view = self._view_cache.get(tab_key) or self.current_view
        if tab_key == "settings" and sub_arg and view is not None and hasattr(view, "switch_settings_tab"):
            try:
                view.switch_settings_tab(sub_arg)
            except Exception:
                pass
        elif tab_key == "registration" and sub_arg and view is not None and hasattr(view, "focus_student"):
            try:
                view.focus_student(sub_arg)
            except Exception:
                pass
        elif tab_key == "pos" and sub_arg in ("normal", "batch") and view is not None and hasattr(view, "set_mode"):
            try:
                view.set_mode(sub_arg)
            except Exception:
                pass

    def open_receipt_in_gallery(
        self,
        receipt_no: str,
        file_path: Optional[str] = None,
        auto_generate: bool = True,
    ) -> bool:
        """Switches to the Receipt Gallery tab and focuses/previews the requested receipt."""
        self.switch_tab("gallery")
        gallery_view = self._view_cache.get("gallery")
        if gallery_view is None and self.current_tab_key == "gallery":
            gallery_view = self.current_view
        if gallery_view is None or not hasattr(gallery_view, "focus_receipt"):
            return False
        focused = bool(
            gallery_view.focus_receipt(
                receipt_no,
                file_path=file_path,
                auto_generate=auto_generate,
            )
        )
        self.ensure_page_ready(gallery_view)
        return focused

    def open_receipt_in_history(self, receipt_no: str) -> bool:
        """Switches to the Receipt History tab and focuses/selects the requested receipt."""
        self.switch_tab("receipts")
        history_view = self._view_cache.get("receipts")
        if history_view is None and self.current_tab_key == "receipts":
            history_view = self.current_view
        if history_view is None or not hasattr(history_view, "focus_receipt"):
            return False
        focused = bool(history_view.focus_receipt(receipt_no))
        self.ensure_page_ready(history_view)
        return focused

    def _on_tkinter_callback_exception(self, exc_type, exc_val, exc_tb):
        """Global error catcher: Logs full stacktrace and displays informative popup to ensure no silent crashes."""
        tb_text = "".join(traceback.format_exception(exc_type, exc_val, exc_tb))
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Write to persistent error log in <app data dir>/data/error_log.txt (writable when installed)
        log_file = "error_log.txt"
        try:
            log_file = get_error_log_path()
            append_error_log(f"\n{'='*75}\n[{now_str}] UNHANDLED APPLICATION ERROR:\n{tb_text}\n{'='*75}\n")
        except Exception:
            pass

        # Print to stderr if available
        try:
            sys.stderr.write(f"[{now_str}] {tb_text}\n")
        except Exception:
            pass

        err_type_name = getattr(exc_type, "__name__", "Error")
        err_msg = str(exc_val) or err_type_name
        if "Permission denied" in err_msg or exc_type is PermissionError:
            friendly = "ไฟล์หรือข้อมูลกำลังถูกเปิดใช้งานอยู่ในโปรแกรมอื่น กรุณาปิดโปรแกรมดังกล่าวก่อนแล้วลองใหม่อีกครั้ง"
        elif "database is locked" in err_msg.lower():
            friendly = "ฐานข้อมูลกำลังถูกใช้งานจากอีกกระบวนการหนึ่ง กรุณารอสักครู่แล้วลองใหม่อีกครั้ง"
        elif "no application is associated" in err_msg.lower():
            friendly = "ไม่พบโปรแกรมที่ถูกตั้งค่าให้เปิดไฟล์ประเภทนี้ กรุณาติดตั้งหรือกำหนด Default App"
        else:
            friendly = "ระบบพบข้อผิดพลาดที่ไม่คาดคิดในการทำงาน"

        user_message = (
            f"❌ เกิดข้อผิดพลาดในการทำงานของระบบ (System Error)\n\n"
            f"• ข้อความแจ้งเตือน: {err_msg}\n"
            f"• ประเภท: {err_type_name}\n"
            f"• คำแนะนำ: {friendly}\n\n"
            f"ระบบได้บันทึกรายละเอียดข้อผิดพลาดไว้ที่:\n{log_file}\n"
            f"หากต้องการความช่วยเหลือ กรุณาติดต่อผู้ดูแลระบบ"
        )
        try:
            messagebox.showerror("เกิดข้อผิดพลาดของระบบ", user_message, parent=getattr(self, "root", None))
        except Exception:
            try:
                messagebox.showerror("เกิดข้อผิดพลาดของระบบ", user_message)
            except Exception:
                pass

    def get_visible_tutorial_pages(self) -> List[str]:
        """Returns page keys currently visible in the sidebar based on config/role."""
        show_reg = bool(self.config.get("show_course_registration", False))
        return [
            key
            for key, _label in self.nav_items_config
            if (key != "registration" or show_reg) and self._has_tab_permission(key)
        ]

    def _save_tutorial_completed(self) -> None:
        """Marks the interactive tutorial as completed and persists config.json."""
        self.config["tutorial_completed"] = True
        try:
            save_config(self.config)
        except Exception:
            pass

    def _on_welcome_skip(self, dont_ask_again: bool = True) -> None:
        """Handles skipping the first-launch tutorial welcome dialog."""
        if dont_ask_again:
            self._save_tutorial_completed()

    def _maybe_show_tutorial_welcome(self) -> None:
        """Shows the first-launch welcome modal if tutorial has not been completed."""
        if getattr(self, "_closed", False):
            return
        if not self.config.get("tutorial_completed", False):
            self.show_tutorial_welcome()

    def show_tutorial_welcome(self) -> Optional[TutorialWelcomeDialog]:
        """Opens the Thai tutorial welcome dialog."""
        root = getattr(self, "root", None)
        if root is None:
            return None
        try:
            if not root.winfo_exists():
                return None
        except Exception:
            return None

        if self._welcome_dialog is not None:
            try:
                if self._welcome_dialog.winfo_exists():
                    self._welcome_dialog.lift()
                    return self._welcome_dialog
            except Exception:
                pass

        self._welcome_dialog = TutorialWelcomeDialog(
            parent=root,
            on_start=self.start_tutorial,
            on_skip=self._on_welcome_skip,
            config=self.config,
        )
        return self._welcome_dialog

    def _resolve_tutorial_widget(self, step: TutorialStep) -> Optional[Any]:
        """Resolves a target widget on the active view or sidebar for tutorial highlighting."""
        if step.target_attr and self.current_view is not None:
            target = getattr(self.current_view, step.target_attr, None)
            if target is not None:
                return target
        nav_btn = self.nav_buttons.get(step.page_key)
        if nav_btn is not None and self.is_button_packed(nav_btn):
            return nav_btn
        return getattr(self, "content_area", None)

    def start_tutorial(self) -> bool:
        """Launches the interactive Thai walkthrough across all visible pages."""
        root = getattr(self, "root", None)
        if root is None:
            return False

        if self.tutorial_manager is not None and self.tutorial_manager.is_active:
            self.tutorial_manager.stop()

        self.tutorial_manager = InteractiveTutorialManager(
            root=root,
            navigate_callback=self.switch_tab,
            visible_pages=self.get_visible_tutorial_pages(),
            user_role=getattr(self.session, "role", "STAFF"),
            config=self.config,
            on_complete=self._save_tutorial_completed,
            on_skip=self._save_tutorial_completed,
            widget_resolver=self._resolve_tutorial_widget,
            page_ready_callback=self.ensure_page_ready,
        )
        return self.tutorial_manager.start()

    def logout(self):
        """Logs out the current user and triggers the re-login callback if configured."""
        if self.on_logout is not None:
            try:
                self.on_logout()
            except Exception:
                pass
        self.on_close()

    def on_close(self):
        self._closed = True
        if self._welcome_dialog is not None:
            try:
                if self._welcome_dialog.winfo_exists():
                    self._welcome_dialog.destroy()
            except Exception:
                pass
            self._welcome_dialog = None
        if self.tutorial_manager is not None:
            try:
                self.tutorial_manager.stop()
            except Exception:
                pass
        if self._transition_curtain is not None:
            try:
                self._transition_curtain.destroy()
            except Exception:
                pass
            self._transition_curtain = None
        if self.config.get("auto_backup_on_exit", True):
            try:
                backup_database(self.db.db_path)
            except Exception:
                pass
        if self._owns_root:
            self.root.destroy()
        else:
            if self._shell_frame is not None:
                try:
                    if self._shell_frame.winfo_exists():
                        self._shell_frame.destroy()
                except Exception:
                    pass
                self._shell_frame = None
            self._view_cache.clear()
            self.current_view = None
            try:
                self.root.quit()
            except Exception:
                pass
