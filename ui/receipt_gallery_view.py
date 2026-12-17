"""
In-App Receipt Image Gallery & Manager View for SPVC Smart Receipt System.
Allows viewing, filtering, zooming, and managing exported/printed receipt images
directly inside the application without opening external programs.
"""

import os
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Callable, Dict, List, Optional, Tuple

import customtkinter as ctk
from PIL import Image, ImageOps, ImageTk

from core.config import save_config
from core.database import DatabaseManager
from core.models import UserSession
from core.security import SecurityManager
from core.receipt_gallery import (
    ReceiptImageRecord,
    compute_gallery_folder_signature,
    copy_receipt_image,
    delete_receipt_image,
    ensure_receipt_image,
    filter_receipt_images,
    find_best_receipt_image,
    find_matching_records,
    get_gallery_filter_options,
    migrate_receipt_folder,
    move_receipt_image,
    rename_receipt_image,
    resolve_gallery_folder,
    scan_receipt_images,
    sync_missing_receipt_images_from_db,
)
from ui.components import SearchableDropdown, SectionHeader
from ui.notifications import show_toast
from ui.theme import AppTheme


def _open_folder_in_explorer(folder_path: str, parent: Any = None) -> bool:
    """Opens a folder in the OS file manager safely across platforms."""
    target = os.path.abspath(folder_path)
    if not os.path.isdir(target):
        messagebox.showwarning("ไม่พบโฟลเดอร์", f"ไม่พบโฟลเดอร์ที่ระบุ:\n{target}", parent=parent)
        return False
    try:
        if sys.platform.startswith("win"):
            os.startfile(target)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", target])
        else:
            subprocess.Popen(["xdg-open", target])
        return True
    except Exception as exc:
        messagebox.showerror("เปิดโฟลเดอร์ไม่สำเร็จ", f"ไม่สามารถเปิดโฟลเดอร์ได้:\n{exc}", parent=parent)
        return False


def _format_file_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


class ReceiptGalleryView(ctk.CTkFrame):
    """
    In-App Receipt Image Gallery & Manager:
    - Scans the configured export/gallery folder for receipt images.
    - Enriches metadata from SQLite/Postgres receipts table via core.receipt_gallery.
    - Provides Grid/List toggle, lazy thumbnail loading, and a zoomable/pannable in-app preview.
    - Supports changing default export folder (with optional migration) and file management.
    """

    THUMB_SIZE: Tuple[int, int] = (120, 150)
    LIST_THUMB_SIZE: Tuple[int, int] = (48, 60)
    THUMB_BATCH_SIZE: int = 8
    PAGE_SIZE: int = 40
    CARD_BATCH_SIZE: int = 12

    def __init__(
        self,
        parent,
        db: DatabaseManager,
        session: UserSession,
        config: Dict[str, Any],
        on_navigate: Optional[Callable[[str], None]] = None,
        on_open_in_history: Optional[Callable[[str], Any]] = None,
    ):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.session = session
        self.config = config
        self.on_navigate = on_navigate
        self.on_open_in_history = on_open_in_history

        self.all_records: List[ReceiptImageRecord] = []
        self.filtered_records: List[ReceiptImageRecord] = []
        self.selected_record: Optional[ReceiptImageRecord] = None

        # Image / UI state
        self.view_mode: str = "grid"  # "grid" | "list"
        self.zoom_mode: str = "fit"  # "fit" | "manual"
        self.zoom_scale: float = 1.0
        self._preview_pil: Optional[Image.Image] = None
        self._preview_photo: Optional[ImageTk.PhotoImage] = None
        self._preview_image_id: Optional[int] = None
        self._preview_file_sig: Optional[Tuple[str, float, int]] = None
        self._thumb_refs: Dict[str, ctk.CTkImage] = {}
        self._thumb_labels: List[Tuple[ctk.CTkLabel, str, Tuple[int, int]]] = []
        self._thumb_after_id: Optional[str] = None
        self._card_after_id: Optional[str] = None
        self._pending_cards: List[Tuple[int, ReceiptImageRecord]] = []
        self._resize_after_id: Optional[str] = None
        self._search_after_id: Optional[str] = None
        self._last_preview_render_key: Optional[Tuple[int, int, int, str, float]] = None
        self._last_gallery_sig: Optional[Tuple[Any, ...]] = None
        self._last_synced_db_version: Optional[int] = None
        self._user_deleted_receipt_nos: set = set()
        self._current_page: int = 1
        self._total_pages: int = 1
        self._card_frames: Dict[str, ctk.CTkFrame] = {}
        self._pan_start: Tuple[int, int] = (0, 0)

        # Filter variables
        self.search_var = ctk.StringVar(value="")
        self.class_var = ctk.StringVar(value="ทั้งหมด")
        self.year_var = ctk.StringVar(value="ทั้งหมด")
        self.date_var = ctk.StringVar(value="")
        self.recursive_var = ctk.BooleanVar(value=True)

        self._build_ui()
        self._sync_missing_db_receipts()
        self.refresh_gallery()

    def _sync_missing_db_receipts(self, force: bool = False) -> Dict[str, Any]:
        """Generates missing PNGs in the gallery folder for receipts already issued/exported in DB."""
        empty = {"generated": 0, "existing": 0, "failed": 0, "paths": {}, "errors": []}
        if self.db is None:
            return empty
        curr_ver = getattr(self.db, "data_version", None)
        if not force and self._last_synced_db_version is not None and curr_ver == self._last_synced_db_version:
            return empty
        try:
            res = sync_missing_receipt_images_from_db(
                db=self.db,
                config=self.config,
                folder=self.get_gallery_folder(),
                exclude_nos=None if force else self._user_deleted_receipt_nos,
                recursive=bool(self.recursive_var.get()),
            )
            self._last_synced_db_version = curr_ver
            return res
        except Exception:
            return empty

    def sync_exported_receipts_now(self) -> Dict[str, Any]:
        """Explicit user-triggered sync of all issued/exported receipts from DB into the gallery folder."""
        self._user_deleted_receipt_nos.clear()
        res = self._sync_missing_db_receipts(force=True)
        self._last_gallery_sig = None
        self.refresh_gallery()
        gen = int(res.get("generated", 0))
        ex = int(res.get("existing", 0))
        if gen > 0:
            self._safe_toast(
                "ซิงค์ภาพใบเสร็จสำเร็จ",
                f"สร้างภาพใบเสร็จที่ส่งออกแล้วเพิ่ม {gen} ภาพ (รวมที่มีอยู่ {ex + gen} ภาพ)",
                kind="success",
            )
        else:
            self._safe_toast(
                "คลังภาพเป็นปัจจุบันแล้ว",
                f"มีภาพใบเสร็จครบแล้วทั้งหมด {len(self.all_records)} ภาพ",
                kind="info",
            )
        return res

    def _compute_gallery_signature(self) -> Tuple[Any, ...]:
        """Returns a lightweight cache key for folder contents, recursive mode, and DB version."""
        folder = self.get_gallery_folder()
        recursive = bool(self.recursive_var.get())
        data_ver = getattr(self.db, "data_version", None)
        folder_sig = compute_gallery_folder_signature(folder, recursive=recursive)
        return (folder_sig, data_ver)

    def on_show(self):
        """Called by MainWindow when the user switches back to this tab."""
        self._sync_missing_db_receipts(force=False)
        sig = self._compute_gallery_signature()
        if self._last_gallery_sig is not None and sig == self._last_gallery_sig:
            if self._pending_cards and self._card_after_id is None:
                self._card_after_id = self.after(10, self._render_card_batch)
            elif self._thumb_labels and self._thumb_after_id is None:
                self._schedule_next_thumb_batch()
            return
        self.refresh_gallery()

    def on_config_updated(self):
        """Immediately refreshes gallery folder path, metadata facets, and records after config/term changes."""
        self._last_gallery_sig = None
        self._last_synced_db_version = None
        self._sync_missing_db_receipts(force=False)
        self.refresh_gallery()

    def on_hide(self):
        """Called by MainWindow when leaving this tab; cancels pending background UI jobs."""
        self._cancel_thumb_loader(clear_queue=False)
        self._cancel_card_loader(clear_queue=False)
        if self._resize_after_id is not None:
            try:
                self.after_cancel(self._resize_after_id)
            except Exception:
                pass
            self._resize_after_id = None
        if self._search_after_id is not None:
            try:
                self.after_cancel(self._search_after_id)
            except Exception:
                pass
            self._search_after_id = None

    # ------------------------------------------------------------------
    # UI CONSTRUCTION
    # ------------------------------------------------------------------
    def _build_ui(self):
        # 1. Header
        header = SectionHeader(
            self,
            "คลังภาพใบเสร็จรับเงิน",
            "ดูภาพใบเสร็จในแอป ค้นหาตามห้อง/ชั้นปี/วันที่ และจัดการโฟลเดอร์จัดเก็บ",
        )
        header.pack(fill="x", pady=(0, 8))
        header.add_action_button(
            "🔄 รีเฟรช",
            self.refresh_gallery,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
        )
        self.btn_sync_exported = header.add_action_button(
            "🖼️ ซิงค์ภาพใบเสร็จที่ส่งออกแล้ว",
            self.sync_exported_receipts_now,
            fg_color="#0F766E",
            hover_color="#115E59",
            text_color="#FFFFFF",
        )
        header.add_action_button(
            "📂 เปิดโฟลเดอร์",
            self.open_current_folder,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
        )
        self.btn_change_folder = header.add_action_button(
            "📁 เปลี่ยนโฟลเดอร์จัดเก็บ",
            self.change_gallery_folder,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
        )
        if not SecurityManager.has_permission(
            getattr(self.session, "role", "") if self.session is not None else "",
            "gallery.manage",
        ):
            try:
                self.btn_change_folder.configure(state="disabled")
            except Exception:
                pass

        # 2. Folder Status Strip
        folder_strip = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        folder_strip.pack(fill="x", pady=(0, 8))

        fs_inner = ctk.CTkFrame(folder_strip, fg_color="transparent")
        fs_inner.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(
            fs_inner,
            text="โฟลเดอร์จัดเก็บปัจจุบัน:",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 8))

        self.lbl_folder_path = ctk.CTkLabel(
            fs_inner,
            text=self.get_gallery_folder(),
            font=(AppTheme.FONT_MONO, 12),
            text_color=AppTheme.COLOR_PRIMARY_BLUE,
            anchor="w",
        )
        self.lbl_folder_path.pack(side="left", fill="x", expand=True)

        self.lbl_count_badge = ctk.CTkLabel(
            fs_inner,
            text="0 ภาพ",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_MUTED,
        )
        self.lbl_count_badge.pack(side="right", padx=(8, 0))

        # 3. Filter & View Bar
        filter_card = ctk.CTkFrame(
            self,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        filter_card.pack(fill="x", pady=(0, 10))

        flt_row = ctk.CTkFrame(filter_card, fg_color="transparent")
        flt_row.pack(fill="x", padx=12, pady=8)

        self.ent_search = ctk.CTkEntry(
            flt_row,
            textvariable=self.search_var,
            placeholder_text="ค้นหา ชื่อนักศึกษา / เลขที่ใบเสร็จ / ห้อง / ชื่อไฟล์...",
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS_INPUT,
            border_width=1,
            border_color=AppTheme.COLOR_INPUT_BORDER,
            fg_color=AppTheme.COLOR_INPUT_BG,
            font=(AppTheme.FONT_FAMILY, 12),
        )
        self.ent_search.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.ent_search.bind("<KeyRelease>", self._schedule_filter)

        ctk.CTkLabel(
            flt_row, text="ห้อง:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(side="left", padx=(0, 4))
        self.opt_class = SearchableDropdown(
            flt_row,
            values=["ทั้งหมด"],
            variable=self.class_var,
            width=130,
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS_INPUT,
            font=(AppTheme.FONT_FAMILY, 12),
            command=lambda _v: self.apply_filters(),
        )
        self.opt_class.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(
            flt_row, text="ชั้นปี:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(side="left", padx=(0, 4))
        self.opt_year = SearchableDropdown(
            flt_row,
            values=["ทั้งหมด", "1", "2", "3", "4"],
            variable=self.year_var,
            width=95,
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS_INPUT,
            font=(AppTheme.FONT_FAMILY, 12),
            command=lambda _v: self.apply_filters(),
        )
        self.opt_year.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(
            flt_row, text="วันที่:", font=(AppTheme.FONT_FAMILY, 12, "bold"), text_color=AppTheme.COLOR_TEXT_SECONDARY
        ).pack(side="left", padx=(0, 4))
        self.ent_date = ctk.CTkEntry(
            flt_row,
            textvariable=self.date_var,
            placeholder_text="YYYY-MM-DD",
            width=110,
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS_INPUT,
            border_width=1,
            border_color=AppTheme.COLOR_INPUT_BORDER,
            fg_color=AppTheme.COLOR_INPUT_BG,
            font=(AppTheme.FONT_FAMILY, 12),
        )
        self.ent_date.pack(side="left", padx=(0, 8))
        self.ent_date.bind("<KeyRelease>", self._schedule_filter)

        self.chk_recursive = ctk.CTkCheckBox(
            flt_row,
            text="รวมโฟลเดอร์ย่อย",
            variable=self.recursive_var,
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            command=self.refresh_gallery,
        )
        self.chk_recursive.pack(side="left", padx=(0, 8))

        self.btn_view_mode = ctk.CTkButton(
            flt_row,
            text="☰ รายการ",
            width=86,
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.toggle_view_mode,
        )
        self.btn_view_mode.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            flt_row,
            text="ล้าง",
            width=56,
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.reset_filters,
        ).pack(side="left")

        # 4. Split Workspace: Left Gallery List/Grid + Right In-App Preview
        workspace = ctk.CTkFrame(self, fg_color="transparent")
        workspace.pack(fill="both", expand=True)
        workspace.grid_columnconfigure(0, weight=5, uniform="gallery_split")
        workspace.grid_columnconfigure(1, weight=6, uniform="gallery_split")
        workspace.grid_rowconfigure(0, weight=1)
        self.gallery_split = workspace

        # Left Panel: Scrollable Gallery Grid/List
        left_card = ctk.CTkFrame(
            workspace,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self.gallery_scroll = ctk.CTkScrollableFrame(
            left_card,
            fg_color="transparent",
            corner_radius=0,
        )
        self.gallery_scroll.pack(fill="both", expand=True, padx=8, pady=(8, 4))

        # Pagination bar for large folders
        self.page_bar = ctk.CTkFrame(left_card, fg_color=AppTheme.COLOR_SURFACE_ALT, corner_radius=0)
        self.page_bar.pack(fill="x", padx=8, pady=(0, 8))

        self.btn_prev_page = ctk.CTkButton(
            self.page_bar,
            text="◀ ก่อนหน้า",
            width=82,
            height=26,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SURFACE,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER_STRONG,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self._prev_page,
        )
        self.btn_prev_page.pack(side="left", padx=6, pady=4)

        self.lbl_page_info = ctk.CTkLabel(
            self.page_bar,
            text="หน้า 1 / 1",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
        )
        self.lbl_page_info.pack(side="left", fill="x", expand=True)

        self.btn_next_page = ctk.CTkButton(
            self.page_bar,
            text="ถัดไป ▶",
            width=82,
            height=26,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SURFACE,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER_STRONG,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self._next_page,
        )
        self.btn_next_page.pack(side="right", padx=6, pady=4)

        # Right Panel: Large Zoomable/Pannable In-App Preview + Actions
        right_card = ctk.CTkFrame(
            workspace,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SURFACE,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
        )
        right_card.grid(row=0, column=1, sticky="nsew")
        right_card.grid_rowconfigure(1, weight=1)
        right_card.grid_columnconfigure(0, weight=1)

        # Preview Toolbar
        pv_bar = ctk.CTkFrame(right_card, fg_color=AppTheme.COLOR_SURFACE_ALT, corner_radius=0)
        pv_bar.grid(row=0, column=0, sticky="ew")

        pv_bar_in = ctk.CTkFrame(pv_bar, fg_color="transparent")
        pv_bar_in.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(
            pv_bar_in,
            text="ตัวอย่างใบเสร็จในแอป",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
        ).pack(side="left")

        self.lbl_zoom = ctk.CTkLabel(
            pv_bar_in,
            text="Fit",
            width=52,
            font=(AppTheme.FONT_MONO, 12, "bold"),
            text_color=AppTheme.COLOR_PRIMARY_BLUE,
        )
        self.lbl_zoom.pack(side="right", padx=(6, 0))

        for label, cmd in [
            ("100%", self.zoom_actual),
            ("พอดีจอ", self.zoom_fit),
            ("🔍+", self.zoom_in),
            ("🔍-", self.zoom_out),
        ]:
            ctk.CTkButton(
                pv_bar_in,
                text=label,
                width=58,
                height=28,
                corner_radius=AppTheme.RADIUS_BTN,
                fg_color=AppTheme.COLOR_SURFACE,
                hover_color=AppTheme.COLOR_SECONDARY_HOVER,
                text_color=AppTheme.COLOR_TEXT_SECONDARY,
                border_width=1,
                border_color=AppTheme.COLOR_BORDER_STRONG,
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                command=cmd,
            ).pack(side="right", padx=2)

        # Scrollable / Pannable Preview Canvas
        canvas_wrap = ctk.CTkFrame(right_card, fg_color="#E2E8F0", corner_radius=0)
        canvas_wrap.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)
        canvas_wrap.grid_rowconfigure(0, weight=1)
        canvas_wrap.grid_columnconfigure(0, weight=1)

        self.preview_canvas = tk.Canvas(
            canvas_wrap,
            bg="#E2E8F0",
            highlightthickness=0,
        )
        self.preview_canvas.grid(row=0, column=0, sticky="nsew")

        self.v_scroll = ctk.CTkScrollbar(canvas_wrap, orientation="vertical", command=self.preview_canvas.yview)
        self.v_scroll.grid(row=0, column=1, sticky="ns")
        self.h_scroll = ctk.CTkScrollbar(canvas_wrap, orientation="horizontal", command=self.preview_canvas.xview)
        self.h_scroll.grid(row=1, column=0, sticky="ew")
        self.preview_canvas.configure(yscrollcommand=self.v_scroll.set, xscrollcommand=self.h_scroll.set)

        self.preview_canvas.bind("<Configure>", self._on_canvas_configure)
        self.preview_canvas.bind("<ButtonPress-1>", self._on_pan_start)
        self.preview_canvas.bind("<B1-Motion>", self._on_pan_move)
        self.preview_canvas.bind("<MouseWheel>", self._on_mousewheel_zoom)

        # Metadata & Actions Card
        meta_card = ctk.CTkFrame(right_card, fg_color=AppTheme.COLOR_SURFACE_ALT, corner_radius=0)
        meta_card.grid(row=2, column=0, sticky="ew")

        meta_header = ctk.CTkFrame(meta_card, fg_color="transparent")
        meta_header.pack(fill="x", padx=12, pady=(8, 2))

        self.btn_open_in_history = ctk.CTkButton(
            meta_header,
            text="📜 ดูในประวัติใบเสร็จ",
            width=158,
            height=28,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.open_selected_in_history,
            state="disabled",
        )
        self.btn_open_in_history.pack(side="right", padx=(8, 0))

        self.lbl_meta_title = ctk.CTkLabel(
            meta_header,
            text="ยังไม่ได้เลือกภาพใบเสร็จ",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=AppTheme.COLOR_TEXT,
            anchor="w",
            justify="left",
            wraplength=320,
        )
        self.lbl_meta_title.pack(side="left", fill="x", expand=True)

        self.lbl_meta_detail = ctk.CTkLabel(
            meta_card,
            text="คลิกเลือกภาพใบเสร็จจากรายการด้านซ้ายเพื่อดูตัวอย่างและจัดการไฟล์",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_MUTED,
            anchor="w",
            justify="left",
            wraplength=490,
        )
        self.lbl_meta_detail.pack(fill="x", padx=12, pady=(0, 8))

        act_row = ctk.CTkFrame(meta_card, fg_color="transparent")
        act_row.pack(fill="x", padx=12, pady=(0, 10))

        self.btn_delete = ctk.CTkButton(
            act_row,
            text="🗑️ ลบ",
            width=64,
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_DANGER,
            hover_color=AppTheme.COLOR_DANGER_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.delete_selected,
            state="disabled",
        )
        self.btn_delete.pack(side="right", padx=(4, 0))

        self.btn_save_as = ctk.CTkButton(
            act_row,
            text="💾 บันทึกเป็น",
            width=102,
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.save_as_selected,
            state="disabled",
        )
        self.btn_save_as.pack(side="left", padx=(0, 4))

        self.btn_move = ctk.CTkButton(
            act_row,
            text="📦 ย้าย",
            width=76,
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.move_selected,
            state="disabled",
        )
        self.btn_move.pack(side="left", padx=(0, 4))

        self.btn_rename = ctk.CTkButton(
            act_row,
            text="✏️ เปลี่ยนชื่อ",
            width=94,
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            hover_color=AppTheme.COLOR_SECONDARY_HOVER,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.rename_selected,
            state="disabled",
        )
        self.btn_rename.pack(side="left", padx=(0, 4))

        self.btn_open_item_folder = ctk.CTkButton(
            act_row,
            text="📂 โฟลเดอร์",
            width=92,
            height=AppTheme.CTRL_H_SM,
            corner_radius=AppTheme.RADIUS_BTN,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            command=self.open_selected_folder,
            state="disabled",
        )
        self.btn_open_item_folder.pack(side="left", padx=(0, 4))

    # ------------------------------------------------------------------
    # FOLDER & SCANNING
    # ------------------------------------------------------------------
    def get_gallery_folder(self) -> str:
        return resolve_gallery_folder(self.config)

    def _safe_toast(self, title: str, message: str, kind: str = "info") -> None:
        try:
            show_toast(self.winfo_toplevel(), title, message, kind=kind)
        except Exception:
            pass

    def _is_path_in_subfolder(self, file_path: str, gallery_folder: str) -> bool:
        try:
            real_root = os.path.realpath(gallery_folder)
            real_parent = os.path.realpath(os.path.dirname(file_path))
            if os.path.commonpath([real_root, real_parent]) != real_root:
                return False
            return os.path.normcase(real_parent) != os.path.normcase(real_root)
        except Exception:
            return False

    def _is_record_linked_to_db(self, rec: Optional[ReceiptImageRecord]) -> bool:
        if rec is None or not (rec.receipt_no or "").strip():
            return False
        if getattr(rec, "is_linked", False):
            return True
        if self.db is not None and hasattr(self.db, "get_receipt_by_no"):
            try:
                return self.db.get_receipt_by_no(rec.receipt_no) is not None
            except Exception:
                return False
        return False

    def _scan_and_update_facets(self) -> None:
        folder = self.get_gallery_folder()
        self.lbl_folder_path.configure(text=folder)
        self.all_records = scan_receipt_images(
            folder,
            db=self.db,
            recursive=bool(self.recursive_var.get()),
        )

        facets = get_gallery_filter_options(self.all_records)
        class_opts = ["ทั้งหมด"] + facets.get("class_groups", [])
        year_opts = ["ทั้งหมด"] + facets.get("year_levels", [])
        self.opt_class.configure(values=class_opts)
        if self.class_var.get() not in class_opts:
            self.class_var.set("ทั้งหมด")
        self.opt_year.configure(values=year_opts)
        if self.year_var.get() not in year_opts:
            self.year_var.set("ทั้งหมด")

        self._last_gallery_sig = self._compute_gallery_signature()

    def refresh_gallery(self):
        self._scan_and_update_facets()
        self.apply_filters(reset_page=True)

    def _schedule_filter(self, _event=None):
        if self._search_after_id is not None:
            try:
                self.after_cancel(self._search_after_id)
            except Exception:
                pass
        self._search_after_id = self.after(180, self.apply_filters)

    def _compute_filtered_records(self) -> List[ReceiptImageRecord]:
        cls_val = self.class_var.get().strip()
        yr_val = self.year_var.get().strip()
        return filter_receipt_images(
            self.all_records,
            query=self.search_var.get().strip(),
            class_group="" if cls_val in ("", "ทั้งหมด") else cls_val,
            year_level="" if yr_val in ("", "ทั้งหมด") else yr_val,
            date_str=self.date_var.get().strip(),
        )

    def apply_filters(self, reset_page: bool = True):
        if reset_page:
            self._current_page = 1
        self.filtered_records = self._compute_filtered_records()
        self.lbl_count_badge.configure(
            text=f"แสดง {len(self.filtered_records)} / {len(self.all_records)} ภาพ"
        )
        self._render_gallery_items()

        # Keep selection if still present; reload preview if the file changed on disk (e.g. void/reprint)
        if self.selected_record is not None:
            still_here = next(
                (r for r in self.filtered_records if r.file_path == self.selected_record.file_path),
                None,
            )
            if still_here is None:
                self.clear_preview()
            else:
                new_sig = (still_here.file_path, still_here.modified_ts, still_here.size_bytes)
                self.select_record(still_here, reload_image=(new_sig != self._preview_file_sig))

    def focus_receipt(
        self,
        receipt_no: str,
        file_path: Optional[str] = None,
        auto_generate: bool = True,
    ) -> bool:
        """
        Locate (and optionally auto-generate) a receipt image, clear blocking filters if needed,
        jump straight to its page, highlight its card, and load it into the zoomable preview pane.
        """
        clean_no = str(receipt_no or "").strip()
        explicit_path = str(file_path or "").strip() or None
        if not clean_no and not explicit_path:
            self._safe_toast("ไม่พบข้อมูลใบเสร็จ", "ไม่ได้ระบุเลขที่ใบเสร็จที่ต้องการเปิดดู", kind="warning")
            return False

        if self._search_after_id is not None:
            try:
                self.after_cancel(self._search_after_id)
            except Exception:
                pass
            self._search_after_id = None

        gallery_folder = self.get_gallery_folder()
        was_generated = False
        ensured_path: Optional[str] = None

        if explicit_path and os.path.isfile(explicit_path):
            if not self.recursive_var.get() and self._is_path_in_subfolder(explicit_path, gallery_folder):
                self.recursive_var.set(True)

        if clean_no:
            if auto_generate:
                try:
                    ensured_path, was_generated = ensure_receipt_image(
                        self.db,
                        self.config,
                        clean_no,
                        folder=gallery_folder,
                        force_regenerate=False,
                        recursive=True,
                    )
                except Exception:
                    ensured_path, was_generated = None, False
            else:
                ensured_path = find_best_receipt_image(
                    clean_no,
                    folder=gallery_folder,
                    config=self.config,
                    recursive=True,
                )

            if ensured_path and not self.recursive_var.get() and self._is_path_in_subfolder(ensured_path, gallery_folder):
                self.recursive_var.set(True)

        preferred_path = (
            explicit_path
            if (explicit_path and os.path.isfile(explicit_path))
            else ensured_path
        )

        # Invalidate signature and reload fresh records from disk & DB
        self._last_gallery_sig = None
        self._scan_and_update_facets()

        matches = find_matching_records(self.all_records, clean_no, file_path=preferred_path)
        if not matches and ensured_path and ensured_path != preferred_path:
            matches = find_matching_records(self.all_records, clean_no, file_path=ensured_path)

        if not matches:
            self.apply_filters(reset_page=True)
            label = clean_no or (os.path.basename(explicit_path) if explicit_path else "-")
            self._safe_toast(
                "ไม่พบภาพใบเสร็จ",
                f"ไม่พบภาพใบเสร็จสำหรับเลขที่ {label} ในคลังภาพ",
                kind="warning",
            )
            return False

        target_rec = matches[0]

        # Clear blocking filters only if target_rec would otherwise be filtered out
        filtered = self._compute_filtered_records()
        if not any(r.file_path == target_rec.file_path for r in filtered):
            self.search_var.set("")
            self.class_var.set("ทั้งหมด")
            self.year_var.set("ทั้งหมด")
            self.date_var.set("")
            filtered = self._compute_filtered_records()

        self.filtered_records = filtered
        self.lbl_count_badge.configure(
            text=f"แสดง {len(self.filtered_records)} / {len(self.all_records)} ภาพ"
        )

        target_idx = next(
            (i for i, r in enumerate(self.filtered_records) if r.file_path == target_rec.file_path),
            0,
        )
        self._current_page = (target_idx // self.PAGE_SIZE) + 1
        self._render_gallery_items()
        self._flush_pending_cards(target_file_path=target_rec.file_path)
        self.select_record(target_rec, reload_image=True)

        page_start = (self._current_page - 1) * self.PAGE_SIZE
        page_len = min(self.PAGE_SIZE, max(0, len(self.filtered_records) - page_start))
        self._scroll_card_into_view(target_idx - page_start, page_len)

        display_no = target_rec.receipt_no or clean_no or target_rec.filename
        if was_generated:
            self._safe_toast(
                "สร้างและเปิดภาพใบเสร็จแล้ว",
                f"เลขที่ใบเสร็จ {display_no}",
                kind="success",
            )
        else:
            self._safe_toast(
                "เปิดใบเสร็จในคลังภาพแล้ว",
                f"เลขที่ใบเสร็จ {display_no}",
                kind="info",
            )
        return True

    def open_selected_in_history(self) -> bool:
        """Jumps back to Receipt History (ประวัติใบเสร็จ) and highlights the selected receipt."""
        rec = self.selected_record
        if rec is None or not (rec.receipt_no or "").strip():
            return False
        if not self._is_record_linked_to_db(rec):
            self._safe_toast(
                "ไม่พบข้อมูลในประวัติใบเสร็จ",
                f"ภาพ {rec.filename} ยังไม่เชื่อมกับรายการในประวัติใบเสร็จ",
                kind="warning",
            )
            return False
        if self.on_open_in_history is not None:
            result = self.on_open_in_history(rec.receipt_no)
            return True if result is None else bool(result)
        if self.on_navigate is not None:
            self.on_navigate("receipts")
            return True
        return False

    def reset_filters(self):
        self.search_var.set("")
        self.class_var.set("ทั้งหมด")
        self.year_var.set("ทั้งหมด")
        self.date_var.set("")
        self.apply_filters()

    def toggle_view_mode(self):
        self.view_mode = "list" if self.view_mode == "grid" else "grid"
        self.btn_view_mode.configure(text="⊞ การ์ด" if self.view_mode == "list" else "☰ รายการ")
        self._render_gallery_items()

    def _prev_page(self):
        if self._current_page > 1:
            self._current_page -= 1
            self._render_gallery_items()

    def _next_page(self):
        if self._current_page < self._total_pages:
            self._current_page += 1
            self._render_gallery_items()

    # ------------------------------------------------------------------
    # GALLERY ITEMS & LAZY THUMBNAIL LOADING
    # ------------------------------------------------------------------
    def _cancel_thumb_loader(self, clear_queue: bool = True):
        if self._thumb_after_id is not None:
            try:
                self.after_cancel(self._thumb_after_id)
            except Exception:
                pass
            self._thumb_after_id = None
        if clear_queue:
            self._thumb_labels.clear()

    def _cancel_card_loader(self, clear_queue: bool = True):
        if self._card_after_id is not None:
            try:
                self.after_cancel(self._card_after_id)
            except Exception:
                pass
            self._card_after_id = None
        if clear_queue:
            self._pending_cards.clear()

    def _update_pagination_controls(self):
        total_items = len(self.filtered_records)
        self._total_pages = max(1, (total_items + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        if self._current_page > self._total_pages:
            self._current_page = self._total_pages
        if self._current_page < 1:
            self._current_page = 1

        self.lbl_page_info.configure(text=f"หน้า {self._current_page} / {self._total_pages}")
        self.btn_prev_page.configure(state="normal" if self._current_page > 1 else "disabled")
        self.btn_next_page.configure(state="normal" if self._current_page < self._total_pages else "disabled")

    def _render_gallery_items(self):
        self._cancel_thumb_loader(clear_queue=True)
        self._cancel_card_loader(clear_queue=True)
        self._card_frames.clear()
        self._thumb_refs.clear()

        for child in list(self.gallery_scroll.winfo_children()):
            child.destroy()

        self._update_pagination_controls()
        try:
            self.gallery_scroll._parent_canvas.yview_moveto(0.0)
        except Exception:
            pass

        if not self.filtered_records:
            empty_box = ctk.CTkFrame(self.gallery_scroll, fg_color="transparent")
            empty_box.pack(fill="both", expand=True, pady=48, padx=16)
            ctk.CTkLabel(
                empty_box,
                text="ไม่พบภาพใบเสร็จในโฟลเดอร์นี้",
                font=(AppTheme.FONT_FAMILY, 15, "bold"),
                text_color=AppTheme.COLOR_TEXT_SECONDARY,
            ).pack(pady=(0, 6))
            ctk.CTkLabel(
                empty_box,
                text="ลองเปลี่ยนคำค้นหา ตัวกรอง หรือกด 'เปลี่ยนโฟลเดอร์จัดเก็บ' เพื่อเลือกโฟลเดอร์ที่มีไฟล์ภาพ (.png, .jpg)",
                font=(AppTheme.FONT_FAMILY, 12),
                text_color=AppTheme.COLOR_TEXT_MUTED,
                wraplength=360,
            ).pack()
            return

        if self.view_mode == "grid":
            self.gallery_scroll.grid_columnconfigure(0, weight=1, uniform="gal_col")
            self.gallery_scroll.grid_columnconfigure(1, weight=1, uniform="gal_col")
        else:
            self.gallery_scroll.grid_columnconfigure(0, weight=1)
            self.gallery_scroll.grid_columnconfigure(1, weight=0)

        start = (self._current_page - 1) * self.PAGE_SIZE
        end = start + self.PAGE_SIZE
        page_records = self.filtered_records[start:end]
        self._pending_cards = list(enumerate(page_records))
        self._render_card_batch()

    def _render_card_batch(self):
        self._card_after_id = None
        if not self._pending_cards:
            return
        try:
            if not self.gallery_scroll.winfo_exists():
                self._pending_cards.clear()
                return
        except Exception:
            self._pending_cards.clear()
            return

        batch = self._pending_cards[: self.CARD_BATCH_SIZE]
        del self._pending_cards[: self.CARD_BATCH_SIZE]

        if self.view_mode == "grid":
            for idx, rec in batch:
                row_i, col_i = divmod(idx, 2)
                card = self._create_grid_card(self.gallery_scroll, rec)
                card.grid(row=row_i, column=col_i, sticky="nsew", padx=5, pady=5)
                self._card_frames[rec.file_path] = card
        else:
            for idx, rec in batch:
                row_card = self._create_list_row(self.gallery_scroll, rec)
                row_card.grid(row=idx, column=0, columnspan=2, sticky="ew", padx=4, pady=3)
                self._card_frames[rec.file_path] = row_card

        if self._thumb_labels and self._thumb_after_id is None:
            self._schedule_next_thumb_batch()

        if self._pending_cards:
            self._card_after_id = self.after(10, self._render_card_batch)

    def _flush_pending_cards(self, target_file_path: Optional[str] = None) -> None:
        """Synchronously renders queued cards on the current page until target_file_path exists."""
        while self._pending_cards:
            if target_file_path and target_file_path in self._card_frames:
                break
            if self._card_after_id is not None:
                try:
                    self.after_cancel(self._card_after_id)
                except Exception:
                    pass
                self._card_after_id = None
            self._render_card_batch()

    def _scroll_card_into_view(self, target_idx_on_page: int, page_len: int) -> None:
        """Scrolls the left gallery pane so the target card on the current page is visible."""
        if page_len <= 1 or target_idx_on_page <= 0:
            return
        try:
            self.gallery_scroll.update_idletasks()
            if self.view_mode == "grid":
                row_idx = target_idx_on_page // 2
                total_rows = max(1, (page_len + 1) // 2)
            else:
                row_idx = target_idx_on_page
                total_rows = max(1, page_len)
            frac = max(0.0, min(1.0, row_idx / total_rows))
            self.gallery_scroll._parent_canvas.yview_moveto(frac)
        except Exception:
            pass

    def _create_grid_card(self, parent, rec: ReceiptImageRecord) -> ctk.CTkFrame:
        is_sel = self.selected_record is not None and self.selected_record.file_path == rec.file_path
        is_void = "VOID" in (rec.status or "").upper()
        card = ctk.CTkFrame(
            parent,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG if is_sel else AppTheme.COLOR_SURFACE_ALT,
            border_width=2 if is_sel else 1,
            border_color=AppTheme.COLOR_PRIMARY_BLUE if is_sel else AppTheme.COLOR_BORDER,
        )

        lbl_img = ctk.CTkLabel(
            card,
            text="กำลังโหลด...",
            width=self.THUMB_SIZE[0],
            height=self.THUMB_SIZE[1],
            fg_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_MUTED,
        )
        lbl_img.pack(padx=8, pady=(8, 4))
        self._thumb_labels.append((lbl_img, rec.file_path, self.THUMB_SIZE))

        title_text = f"เลขที่ {rec.receipt_no}" if rec.receipt_no else rec.filename
        if is_void:
            title_text += " [ยกเลิก]"
        lbl_title = ctk.CTkLabel(
            card,
            text=title_text,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_DANGER if is_void else AppTheme.COLOR_TEXT,
            anchor="w",
        )
        lbl_title.pack(fill="x", padx=8)

        sub_parts = [p for p in [rec.student_name, rec.class_group, rec.receipt_date or rec.modified_date_str] if p]
        sub_text = " • ".join(sub_parts) if sub_parts else rec.filename
        lbl_sub = ctk.CTkLabel(
            card,
            text=sub_text,
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_MUTED,
            anchor="w",
            wraplength=170,
            justify="left",
        )
        lbl_sub.pack(fill="x", padx=8, pady=(0, 8))

        for w in (card, lbl_img, lbl_title, lbl_sub):
            w.bind("<Button-1>", lambda _e, r=rec: self.select_record(r))
        return card

    def _create_list_row(self, parent, rec: ReceiptImageRecord) -> ctk.CTkFrame:
        is_sel = self.selected_record is not None and self.selected_record.file_path == rec.file_path
        is_void = "VOID" in (rec.status or "").upper()
        row = ctk.CTkFrame(
            parent,
            corner_radius=AppTheme.RADIUS,
            fg_color=AppTheme.COLOR_SECONDARY_BG if is_sel else AppTheme.COLOR_SURFACE_ALT,
            border_width=2 if is_sel else 1,
            border_color=AppTheme.COLOR_PRIMARY_BLUE if is_sel else AppTheme.COLOR_BORDER,
        )

        lbl_img = ctk.CTkLabel(
            row,
            text="...",
            width=self.LIST_THUMB_SIZE[0],
            height=self.LIST_THUMB_SIZE[1],
            fg_color="#FFFFFF",
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_MUTED,
        )
        lbl_img.pack(side="left", padx=8, pady=6)
        self._thumb_labels.append((lbl_img, rec.file_path, self.LIST_THUMB_SIZE))

        info = ctk.CTkFrame(row, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True, padx=(0, 8), pady=6)

        title_text = f"เลขที่ {rec.receipt_no} — {rec.filename}" if rec.receipt_no else rec.filename
        if is_void:
            title_text += " [ยกเลิก]"
        lbl_title = ctk.CTkLabel(
            info,
            text=title_text,
            font=(AppTheme.FONT_FAMILY, 12, "bold"),
            text_color=AppTheme.COLOR_DANGER if is_void else AppTheme.COLOR_TEXT,
            anchor="w",
        )
        lbl_title.pack(fill="x")

        sub_parts = [p for p in [rec.student_name, rec.class_group, rec.receipt_date or rec.modified_date_str, _format_file_size(rec.size_bytes)] if p]
        lbl_sub = ctk.CTkLabel(
            info,
            text=" | ".join(sub_parts),
            font=(AppTheme.FONT_FAMILY, 12),
            text_color=AppTheme.COLOR_TEXT_MUTED,
            anchor="w",
        )
        lbl_sub.pack(fill="x")

        for w in (row, lbl_img, info, lbl_title, lbl_sub):
            w.bind("<Button-1>", lambda _e, r=rec: self.select_record(r))
        return row

    def _schedule_next_thumb_batch(self):
        if not self._thumb_labels:
            self._thumb_after_id = None
            return
        self._thumb_after_id = self.after(15, self._load_thumb_batch)

    def _load_thumb_batch(self):
        self._thumb_after_id = None
        batch = self._thumb_labels[: self.THUMB_BATCH_SIZE]
        del self._thumb_labels[: self.THUMB_BATCH_SIZE]

        for lbl, path, size in batch:
            try:
                if not lbl.winfo_exists():
                    continue
            except Exception:
                continue

            ctk_img = self._load_thumbnail_ctk_image(path, size)
            if ctk_img is not None:
                key = f"{path}::{size[0]}x{size[1]}"
                self._thumb_refs[key] = ctk_img
                lbl.configure(image=ctk_img, text="")
            else:
                lbl.configure(text="⚠️ ภาพเสียหาย")

        if self._thumb_labels:
            self._schedule_next_thumb_batch()

    @staticmethod
    def _load_thumbnail_ctk_image(file_path: str, size: Tuple[int, int]) -> Optional[ctk.CTkImage]:
        """Opens, thumbnails, and immediately closes the PIL file handle to avoid Windows locks."""
        try:
            with Image.open(file_path) as raw:
                img = ImageOps.exif_transpose(raw).convert("RGBA")
            img.thumbnail(size, Image.Resampling.LANCZOS)
            return ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
        except Exception:
            return None

    # ------------------------------------------------------------------
    # IN-APP PREVIEW & ZOOM/PAN
    # ------------------------------------------------------------------
    def select_record(self, rec: ReceiptImageRecord, reload_image: bool = True):
        prev_path = self.selected_record.file_path if self.selected_record else None
        self.selected_record = rec

        if prev_path and prev_path in self._card_frames:
            try:
                self._card_frames[prev_path].configure(
                    fg_color=AppTheme.COLOR_SURFACE_ALT,
                    border_width=1,
                    border_color=AppTheme.COLOR_BORDER,
                )
            except Exception:
                pass
        if rec.file_path in self._card_frames:
            try:
                self._card_frames[rec.file_path].configure(
                    fg_color=AppTheme.COLOR_SECONDARY_BG,
                    border_width=2,
                    border_color=AppTheme.COLOR_PRIMARY_BLUE,
                )
            except Exception:
                pass

        can_manage_gallery = SecurityManager.has_permission(
            getattr(self.session, "role", "") if self.session is not None else "",
            "gallery.manage",
        )
        for btn in (self.btn_save_as, self.btn_open_item_folder):
            btn.configure(state="normal")
        for btn in (self.btn_move, self.btn_rename, self.btn_delete):
            btn.configure(state="normal" if can_manage_gallery else "disabled")

        can_open_history = self._is_record_linked_to_db(rec) and (
            self.on_open_in_history is not None or self.on_navigate is not None
        )
        self.btn_open_in_history.configure(state="normal" if can_open_history else "disabled")

        file_sig = (rec.file_path, rec.modified_ts, rec.size_bytes)
        if not reload_image and file_sig != self._preview_file_sig:
            reload_image = True

        if reload_image:
            self._release_preview_image()
            try:
                with Image.open(rec.file_path) as raw:
                    self._preview_pil = ImageOps.exif_transpose(raw).convert("RGBA")
                self._preview_file_sig = file_sig
                self.zoom_mode = "fit"
                self._render_preview_canvas(force=True)
            except Exception as exc:
                self._preview_pil = None
                self._preview_file_sig = None
                self.preview_canvas.delete("all")
                self.preview_canvas.create_text(
                    max(160, self.preview_canvas.winfo_width() // 2),
                    max(120, self.preview_canvas.winfo_height() // 2),
                    text=f"ไม่สามารถเปิดภาพได้:\n{exc}",
                    fill=AppTheme.COLOR_DANGER,
                    font=(AppTheme.FONT_FAMILY, 13, "bold"),
                )

        is_void = "VOID" in (rec.status or "").upper()
        dims = f"{self._preview_pil.width}×{self._preview_pil.height} px" if self._preview_pil else "-"
        disp_name = rec.filename if len(rec.filename) <= 36 else f"{rec.filename[:33]}..."
        title = f"เลขที่ {rec.receipt_no} — {disp_name}" if rec.receipt_no else disp_name
        if is_void:
            title += "  [ยกเลิกแล้ว]"
        self.lbl_meta_title.configure(
            text=title,
            text_color=AppTheme.COLOR_DANGER if is_void else AppTheme.COLOR_TEXT,
        )

        details = [
            f"ผู้ชำระ: {rec.student_name or '-'}",
            f"ห้อง/ชั้น: {rec.class_group or '-'}",
            f"วันที่: {rec.receipt_date or rec.modified_date_str}",
            f"ขนาด: {_format_file_size(rec.size_bytes)} ({dims})",
        ]
        if rec.net_total_amount is not None:
            details.append(f"ยอดสุทธิ: ฿{rec.net_total_amount:,.2f}")
        if is_void:
            details.append("สถานะ: ยกเลิกแล้ว")
        self.lbl_meta_detail.configure(text="   |   ".join(details))

    def _release_preview_image(self):
        self._preview_pil = None
        self._preview_photo = None
        self._preview_image_id = None
        self._preview_file_sig = None
        self._last_preview_render_key = None

    def clear_preview(self):
        self.selected_record = None
        self._release_preview_image()
        self.preview_canvas.delete("all")
        self.lbl_meta_title.configure(text="ยังไม่ได้เลือกภาพใบเสร็จ", text_color=AppTheme.COLOR_TEXT)
        self.lbl_meta_detail.configure(text="คลิกเลือกภาพใบเสร็จจากรายการด้านซ้ายเพื่อดูตัวอย่างและจัดการไฟล์")
        self.lbl_zoom.configure(text="Fit")
        for btn in (
            self.btn_open_in_history,
            self.btn_save_as,
            self.btn_move,
            self.btn_rename,
            self.btn_open_item_folder,
            self.btn_delete,
        ):
            btn.configure(state="disabled")

    def _render_preview_canvas(self, force: bool = False):
        if self._preview_pil is None:
            return
        cw = max(100, self.preview_canvas.winfo_width())
        ch = max(100, self.preview_canvas.winfo_height())

        render_key = (
            id(self._preview_pil),
            cw,
            ch,
            self.zoom_mode,
            0.0 if self.zoom_mode == "fit" else round(self.zoom_scale, 4),
        )
        if not force and render_key == self._last_preview_render_key and self._preview_photo is not None:
            return

        if self.zoom_mode == "fit":
            scale_w = (cw - 24) / max(1, self._preview_pil.width)
            scale_h = (ch - 24) / max(1, self._preview_pil.height)
            scale = max(0.05, min(scale_w, scale_h, 2.0))
            self.zoom_scale = scale
            self.lbl_zoom.configure(text=f"Fit ({int(scale * 100)}%)")
        else:
            scale = max(0.1, min(self.zoom_scale, 4.0))
            self.zoom_scale = scale
            self.lbl_zoom.configure(text=f"{int(scale * 100)}%")

        new_w = max(1, int(self._preview_pil.width * scale))
        new_h = max(1, int(self._preview_pil.height * scale))
        resized = self._preview_pil.resize((new_w, new_h), Image.Resampling.LANCZOS)
        self._preview_photo = ImageTk.PhotoImage(resized)
        self._last_preview_render_key = render_key

        self.preview_canvas.delete("all")
        x_pos = max(0, (cw - new_w) // 2)
        y_pos = max(0, (ch - new_h) // 2)
        self._preview_image_id = self.preview_canvas.create_image(x_pos, y_pos, anchor="nw", image=self._preview_photo)
        self.preview_canvas.configure(scrollregion=(0, 0, max(cw, new_w + x_pos), max(ch, new_h + y_pos)))

    def _on_canvas_configure(self, _event=None):
        if self.zoom_mode == "fit" and self._preview_pil is not None:
            if self._resize_after_id is not None:
                try:
                    self.after_cancel(self._resize_after_id)
                except Exception:
                    pass
            self._resize_after_id = self.after(60, self._debounced_render_preview)

    def _debounced_render_preview(self):
        self._resize_after_id = None
        if self.zoom_mode == "fit" and self._preview_pil is not None:
            self._render_preview_canvas()

    def _on_pan_start(self, event):
        self.preview_canvas.scan_mark(event.x, event.y)

    def _on_pan_move(self, event):
        self.preview_canvas.scan_dragto(event.x, event.y, gain=1)

    def _on_mousewheel_zoom(self, event):
        if self._preview_pil is None:
            return
        if event.delta > 0:
            self.zoom_in()
        elif event.delta < 0:
            self.zoom_out()

    def zoom_in(self):
        if self._preview_pil is None:
            return
        self.zoom_mode = "manual"
        self.zoom_scale = min(4.0, self.zoom_scale * 1.25)
        self._render_preview_canvas()

    def zoom_out(self):
        if self._preview_pil is None:
            return
        self.zoom_mode = "manual"
        self.zoom_scale = max(0.1, self.zoom_scale / 1.25)
        self._render_preview_canvas()

    def zoom_fit(self):
        self.zoom_mode = "fit"
        self._render_preview_canvas()

    def zoom_actual(self):
        if self._preview_pil is None:
            return
        self.zoom_mode = "manual"
        self.zoom_scale = 1.0
        self._render_preview_canvas()

    # ------------------------------------------------------------------
    # FOLDER & FILE MANAGEMENT ACTIONS
    # ------------------------------------------------------------------
    def open_current_folder(self):
        folder = self.get_gallery_folder()
        os.makedirs(folder, exist_ok=True)
        _open_folder_in_explorer(folder, parent=self.winfo_toplevel())

    def open_selected_folder(self):
        if not self.selected_record:
            return
        _open_folder_in_explorer(self.selected_record.folder, parent=self.winfo_toplevel())

    def _require_gallery_manage(self, action_label: str) -> bool:
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if SecurityManager.has_permission(role, "gallery.manage"):
            return True
        messagebox.showwarning(
            "ไม่มีสิทธิ์จัดการคลังภาพใบเสร็จ",
            f"สิทธิ์ผู้ใช้งานปัจจุบัน ({role or 'READ-ONLY'}) ไม่สามารถ{action_label}ได้",
            parent=self.winfo_toplevel(),
        )
        return False

    def change_gallery_folder(self):
        if not self._require_gallery_manage("เปลี่ยนโฟลเดอร์จัดเก็บภาพใบเสร็จ"):
            return
        old_folder = self.get_gallery_folder()
        init_dir = old_folder if os.path.isdir(old_folder) else os.getcwd()
        new_folder = filedialog.askdirectory(
            parent=self.winfo_toplevel(),
            title="เลือกโฟลเดอร์สำหรับจัดเก็บภาพ/ไฟล์ใบเสร็จ",
            initialdir=init_dir,
        )
        if not new_folder:
            return

        new_abs = os.path.abspath(new_folder)
        if os.path.normcase(new_abs) == os.path.normcase(old_folder):
            return

        self.config["default_export_folder"] = new_abs
        save_config(self.config)

        if self.all_records and os.path.isdir(old_folder):
            ans = messagebox.askyesnocancel(
                "ย้ายหรือคัดลอกภาพใบเสร็จเดิม?",
                f"พบภาพใบเสร็จในโฟลเดอร์เดิม ({len(self.all_records)} ภาพ)\n"
                f"ต้องการ 'ย้าย' ภาพทั้งหมดไปยังโฟลเดอร์ใหม่หรือไม่?\n\n"
                f"• กด Yes = ย้ายไฟล์ทั้งหมดไปยังโฟลเดอร์ใหม่\n"
                f"• กด No = คัดลอกสำเนาไปยังโฟลเดอร์ใหม่ (เก็บไฟล์เดิมไว้)\n"
                f"• กด Cancel = เปลี่ยนเฉพาะโฟลเดอร์จัดเก็บ ไม่ย้ายไฟล์เดิม",
                parent=self.winfo_toplevel(),
            )
            if ans is not None:
                self.clear_preview()
                res = migrate_receipt_folder(old_folder, new_abs, move_files=bool(ans))
                action_th = "ย้าย" if ans else "คัดลอก"
                msg = f"{action_th}สำเร็จ {res['processed']} ไฟล์"
                if res["skipped"]:
                    msg += f" (ข้าม {res['skipped']})"
                if res["errors"]:
                    messagebox.showwarning(
                        "ย้าย/คัดลอกบางไฟล์ไม่สำเร็จ",
                        msg + "\n\nข้อผิดพลาด:\n" + "\n".join(res["errors"][:5]),
                        parent=self.winfo_toplevel(),
                    )
                else:
                    show_toast(self.winfo_toplevel(), "อัปเดตโฟลเดอร์สำเร็จ", msg, kind="success")

        self.refresh_gallery()

    def save_as_selected(self):
        if not self.selected_record:
            return
        src = self.selected_record.file_path
        ext = self.selected_record.ext or ".png"
        dest = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            title="บันทึกสำเนาภาพใบเสร็จเป็น...",
            initialdir=self.selected_record.folder,
            initialfile=self.selected_record.filename,
            defaultextension=ext,
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.webp *.bmp *.gif"), ("All Files", "*.*")],
        )
        if not dest:
            return
        try:
            saved_path = copy_receipt_image(src, dest, overwrite=True)
            show_toast(self.winfo_toplevel(), "บันทึกสำเนาสำเร็จ", f"บันทึกไว้ที่: {saved_path}", kind="success")
        except Exception as exc:
            messagebox.showerror("บันทึกไม่สำเร็จ", f"ไม่สามารถบันทึกไฟล์ได้:\n{exc}", parent=self.winfo_toplevel())

    def move_selected(self):
        if not self._require_gallery_manage("ย้ายไฟล์ภาพใบเสร็จ"):
            return
        if not self.selected_record:
            return
        src = self.selected_record.file_path
        dest_dir = filedialog.askdirectory(
            parent=self.winfo_toplevel(),
            title="เลือกโฟลเดอร์ปลายทางสำหรับย้ายภาพ",
            initialdir=self.selected_record.folder,
        )
        if not dest_dir:
            return
        try:
            self.clear_preview()
            new_path = move_receipt_image(src, dest_dir)
            show_toast(self.winfo_toplevel(), "ย้ายไฟล์สำเร็จ", f"ย้ายไปที่: {new_path}", kind="success")
            self.refresh_gallery()
        except Exception as exc:
            messagebox.showerror("ย้ายไฟล์ไม่สำเร็จ", f"ไม่สามารถย้ายไฟล์ได้:\n{exc}", parent=self.winfo_toplevel())

    def rename_selected(self):
        if not self._require_gallery_manage("เปลี่ยนชื่อไฟล์ภาพใบเสร็จ"):
            return
        if not self.selected_record:
            return
        rec = self.selected_record
        stem, _ext = os.path.splitext(rec.filename)
        dlg = ctk.CTkInputDialog(
            text=f"กรอกชื่อไฟล์ใหม่ (ไม่ต้องใส่นามสกุล {rec.ext}):",
            title="เปลี่ยนชื่อไฟล์ใบเสร็จ",
        )
        new_stem = dlg.get_input()
        if not new_stem or not new_stem.strip() or new_stem.strip() == stem:
            return
        try:
            src = rec.file_path
            self.clear_preview()
            new_path = rename_receipt_image(src, new_stem.strip(), allowed_root=self.get_gallery_folder())
            self.refresh_gallery()
            matched = next((r for r in self.filtered_records if r.file_path == new_path), None)
            if matched:
                self.select_record(matched)
            show_toast(self.winfo_toplevel(), "เปลี่ยนชื่อสำเร็จ", os.path.basename(new_path), kind="success")
        except Exception as exc:
            messagebox.showerror("เปลี่ยนชื่อไม่สำเร็จ", f"ไม่สามารถเปลี่ยนชื่อไฟล์ได้:\n{exc}", parent=self.winfo_toplevel())

    def delete_selected(self):
        role = getattr(self.session, "role", "") if self.session is not None else ""
        if not SecurityManager.has_permission(role, "gallery.manage"):
            messagebox.showwarning(
                "ไม่มีสิทธิ์ลบภาพใบเสร็จ",
                "สิทธิ์ผู้ใช้งานปัจจุบัน (อ่านอย่างเดียว) ไม่สามารถลบไฟล์ภาพใบเสร็จได้",
                parent=self.winfo_toplevel(),
            )
            return
        if not self.selected_record:
            return
        rec = self.selected_record
        confirmed = messagebox.askyesno(
            "ยืนยันการลบภาพใบเสร็จ",
            f"คุณต้องการลบไฟล์ภาพนี้ถาวรหรือไม่?\n\n{rec.filename}",
            parent=self.winfo_toplevel(),
        )
        if not confirmed:
            return
        try:
            target = rec.file_path
            deleted_rno = (rec.receipt_no or "").strip()
            self.clear_preview()
            ok = delete_receipt_image(target, allowed_root=self.get_gallery_folder())
            if ok:
                if deleted_rno:
                    self._user_deleted_receipt_nos.add(deleted_rno)
                show_toast(self.winfo_toplevel(), "ลบไฟล์แล้ว", rec.filename, kind="info")
            self.refresh_gallery()
        except Exception as exc:
            messagebox.showerror("ลบไฟล์ไม่สำเร็จ", f"ไม่สามารถลบไฟล์ได้:\n{exc}", parent=self.winfo_toplevel())
