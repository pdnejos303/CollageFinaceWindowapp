"""
Interactive Thai Onboarding & Guided Tutorial System for SPVC Smart Receipt System.

Provides:
- TutorialWelcomeDialog: First-launch friendly Thai modal asking whether to start the guided tour.
- TutorialStep / TUTORIAL_STEPS: Structured step definitions covering every page in the app.
- TutorialOverlay: Floating AppTheme-styled guide card with target highlight ring, progress
  indicator, clickable step dots, section jump menu, and navigation controls.
- InteractiveTutorialManager: Orchestrates role/config filtering, page navigation callbacks,
  widget highlighting, and completion/skip state.
"""

from contextlib import contextmanager
import _tkinter
import ctypes
from ctypes import wintypes as _wt
from dataclasses import dataclass
import inspect
import sys
import tkinter as tk
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional, Tuple
import customtkinter as ctk

from ui.icon_manager import IconManager
from ui.notifications import SafeToplevelMixin
from ui.theme import AppTheme


_TCL_WINDOW_AND_IDLE_FLAGS: int = (
    _tkinter.DONT_WAIT | _tkinter.WINDOW_EVENTS | _tkinter.IDLE_EVENTS
)

_WM_SETREDRAW: int = 0x000B
_GWL_EXSTYLE: int = -20
_WS_EX_NOACTIVATE: int = 0x08000000
_PW_RENDERFULLCONTENT: int = 0x00000002
_SRCCOPY: int = 0x00CC0020
_RDW_INVALIDATE: int = 0x0001
_RDW_ERASE: int = 0x0004
_RDW_ALLCHILDREN: int = 0x0080
_RDW_UPDATENOW: int = 0x0100
_RDW_ERASENOW: int = 0x0200
_RDW_FRAME: int = 0x0400
_RDW_FULL_PAINT: int = _RDW_INVALIDATE | _RDW_ERASE | _RDW_ALLCHILDREN | _RDW_UPDATENOW | _RDW_ERASENOW
_RDW_REVEAL_PAINT: int = _RDW_INVALIDATE | _RDW_ERASE | _RDW_FRAME | _RDW_ALLCHILDREN | _RDW_UPDATENOW


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", _wt.DWORD),
        ("biWidth", _wt.LONG),
        ("biHeight", _wt.LONG),
        ("biPlanes", _wt.WORD),
        ("biBitCount", _wt.WORD),
        ("biCompression", _wt.DWORD),
        ("biSizeImage", _wt.DWORD),
        ("biXPelsPerMeter", _wt.LONG),
        ("biYPelsPerMeter", _wt.LONG),
        ("biClrUsed", _wt.DWORD),
        ("biClrImportant", _wt.DWORD),
    ]


def _capture_widget_client_image(widget: tk.Misc) -> Optional[Any]:
    """
    Captures the exact currently-rendered client area of a Win32 Tk window into a PIL RGB
    Image using PrintWindow(PW_RENDERFULLCONTENT) with BitBlt fallback (~2-5 ms).
    """
    if sys.platform != "win32" or not isinstance(widget, tk.Misc):
        return None
    try:
        from PIL import Image
    except Exception:
        return None

    try:
        if not widget.winfo_exists() or not widget.winfo_viewable():
            return None
        hwnd = int(widget.winfo_id())
        if not hwnd:
            return None
    except Exception:
        return None

    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    rect = _wt.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    w = int(rect.right - rect.left)
    h = int(rect.bottom - rect.top)
    if w <= 1 or h <= 1:
        return None

    hdc_win = user32.GetDC(hwnd)
    if not hdc_win:
        return None
    hdc_mem = 0
    hbmp = 0
    old_bmp = 0
    try:
        hdc_mem = gdi32.CreateCompatibleDC(hdc_win)
        if not hdc_mem:
            return None
        hbmp = gdi32.CreateCompatibleBitmap(hdc_win, w, h)
        if not hbmp:
            return None
        old_bmp = gdi32.SelectObject(hdc_mem, hbmp)

        ok = bool(user32.PrintWindow(hwnd, hdc_mem, _PW_RENDERFULLCONTENT))
        if not ok:
            ok = bool(gdi32.BitBlt(hdc_mem, 0, 0, w, h, hdc_win, 0, 0, _SRCCOPY))
        if not ok:
            return None

        bmi = _BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.biWidth = w
        bmi.biHeight = -h  # top-down DIB
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0  # BI_RGB
        buf = ctypes.create_string_buffer(w * h * 4)
        lines = gdi32.GetDIBits(hdc_mem, hbmp, 0, h, buf, ctypes.byref(bmi), 0)
        if not lines:
            return None
        return Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1).copy()
    except Exception:
        return None
    finally:
        try:
            if old_bmp and hdc_mem:
                gdi32.SelectObject(hdc_mem, old_bmp)
            if hbmp:
                gdi32.DeleteObject(hbmp)
            if hdc_mem:
                gdi32.DeleteDC(hdc_mem)
            if hdc_win:
                user32.ReleaseDC(hwnd, hdc_win)
        except Exception:
            pass


class WindowTransitionCurtain:
    """
    Double-buffered Win32 DWM snapshot curtain for atomic page switching.

    Before a heavy view switch begins, captures a pixel-perfect snapshot of the current
    window client area and displays it in a borderless, non-activating transient Toplevel
    covering the root window. While the curtain is up, the underlying root window creates,
    lays out, and completely paints the new view into its own DWM off-screen surface.
    Only after painting + GdiFlush + DwmFlush finish does the curtain withdraw, revealing
    the completed new page in a single atomic VSync frame with zero live widget popping.
    """

    def __init__(self, root: tk.Misc):
        self._root = root
        self._cover: Optional[tk.Toplevel] = None
        self._label: Optional[tk.Label] = None
        self._photo: Optional[Any] = None
        self._depth: int = 0
        self._active: bool = False

    def _ensure_cover(self) -> Optional[tk.Toplevel]:
        if self._cover is not None:
            try:
                if self._cover.winfo_exists():
                    return self._cover
            except Exception:
                pass
            self._cover = None
            self._label = None

        try:
            cover = tk.Toplevel(self._root)
            cover.withdraw()
            cover.overrideredirect(True)
            try:
                cover.transient(self._root)
            except Exception:
                pass
            lbl = tk.Label(cover, bd=0, highlightthickness=0, bg=AppTheme.COLOR_BG)
            lbl.pack(fill="both", expand=True)
            cover.update_idletasks()
            if sys.platform == "win32":
                try:
                    user32 = ctypes.windll.user32
                    cid = int(cover.winfo_id())
                    top_cid = user32.GetParent(cid) or cid
                    ex = user32.GetWindowLongW(top_cid, _GWL_EXSTYLE)
                    user32.SetWindowLongW(top_cid, _GWL_EXSTYLE, ex | _WS_EX_NOACTIVATE)
                except Exception:
                    pass
            self._cover = cover
            self._label = lbl
            return cover
        except Exception:
            return None

    def show(self) -> bool:
        """Captures the current window frame and covers it atomically."""
        if sys.platform != "win32" or not isinstance(self._root, tk.Misc):
            return False
        try:
            if not self._root.winfo_exists() or not self._root.winfo_viewable():
                return False
            rw = int(self._root.winfo_width())
            rh = int(self._root.winfo_height())
            rx = int(self._root.winfo_rootx())
            ry = int(self._root.winfo_rooty())
            if rw <= 20 or rh <= 20:
                return False
        except Exception:
            return False

        try:
            from PIL import Image, ImageTk
        except Exception:
            return False

        img = _capture_widget_client_image(self._root)
        if img is None:
            return False

        cover = self._ensure_cover()
        if cover is None or self._label is None:
            return False

        try:
            if img.size != (rw, rh):
                img = img.resize((rw, rh), Image.NEAREST)
            self._photo = ImageTk.PhotoImage(img, master=cover)
            self._label.configure(image=self._photo)
            cover.geometry(f"{rw}x{rh}+{rx}+{ry}")
            cover.deiconify()
            cover.lift(self._root)
            cover.update_idletasks()
            _win32_redraw_hwnd(cover, _RDW_FULL_PAINT)
            _pump_tcl_window_and_idle_events(cover, max_events=120)
            ctypes.windll.gdi32.GdiFlush()
            ctypes.windll.dwmapi.DwmFlush()
            self._active = True
            return True
        except Exception:
            try:
                cover.withdraw()
            except Exception:
                pass
            self._active = False
            return False

    def hide(self) -> None:
        """Withdraws the snapshot curtain after the underlying root has finished painting."""
        if not self._active:
            return
        self._active = False
        if self._cover is not None:
            try:
                if self._cover.winfo_exists():
                    self._cover.withdraw()
                    if sys.platform == "win32":
                        ctypes.windll.gdi32.GdiFlush()
                        ctypes.windll.dwmapi.DwmFlush()
            except Exception:
                pass

    @contextmanager
    def atomic_transition(self) -> Iterator[bool]:
        """Context manager wrapping a UI transition behind the frozen snapshot curtain."""
        self._depth += 1
        shown = False
        if self._depth == 1:
            shown = self.show()
        try:
            yield shown or self._active
        finally:
            self._depth = max(0, self._depth - 1)
            if self._depth == 0:
                self.hide()

    def destroy(self) -> None:
        self._depth = 0
        self._active = False
        self._photo = None
        if self._cover is not None:
            try:
                if self._cover.winfo_exists():
                    self._cover.destroy()
            except Exception:
                pass
            self._cover = None
            self._label = None


@contextmanager
def freeze_window_redraw(widget: Optional[Any]) -> Iterator[bool]:
    """
    Temporarily suspends Win32 painting (WM_SETREDRAW=0) on a viewable child container
    while its child views are created, swapped, and laid out, then reveals the finished
    result in a single paint pass on exit.

    No-op (yields False) on non-Windows platforms or when the widget is not viewable.
    """
    if sys.platform != "win32" or not isinstance(widget, tk.Misc):
        yield False
        return

    hwnd = 0
    try:
        if widget.winfo_exists() and widget.winfo_viewable():
            hwnd = int(widget.winfo_id())
    except Exception:
        hwnd = 0

    if not hwnd:
        yield False
        return

    user32 = ctypes.windll.user32
    frozen = False
    try:
        user32.SendMessageW(hwnd, _WM_SETREDRAW, 0, 0)
        frozen = True
    except Exception:
        frozen = False

    try:
        yield frozen
    finally:
        if frozen:
            try:
                user32.SendMessageW(hwnd, _WM_SETREDRAW, 1, 0)
                user32.RedrawWindow(hwnd, None, None, _RDW_REVEAL_PAINT)
            except Exception:
                pass
            try:
                if widget.winfo_exists():
                    top = widget.winfo_toplevel()
                    _pump_tcl_window_and_idle_events(top)
                    widget.update_idletasks()
            except Exception:
                pass
            try:
                ctypes.windll.gdi32.GdiFlush()
            except Exception:
                pass
            try:
                top = widget.winfo_toplevel()
                if top.winfo_exists() and top.winfo_viewable():
                    ctypes.windll.dwmapi.DwmFlush()
            except Exception:
                pass


def _pump_tcl_window_and_idle_events(widget: Optional[Any] = None, max_events: int = 600) -> None:
    """
    Pumps pending Tcl window events (<Configure>, <Map>, <Expose>, WM_PAINT) and idle
    callbacks (DisplayCanvas, geometry managers) via _tkinter.dooneevent without firing
    unrelated after() timers. When the toplevel is unviewable (e.g. withdrawn in tests),
    only idle events are pumped so OS focus-loss messages are not triggered needlessly.
    """
    if widget is not None:
        tk_app = getattr(widget, "tk", None)
        if tk_app is not None and hasattr(tk_app, "dooneevent"):
            flags = _TCL_WINDOW_AND_IDLE_FLAGS
            try:
                top = widget.winfo_toplevel()
                if not top.winfo_viewable():
                    flags = _tkinter.DONT_WAIT | _tkinter.IDLE_EVENTS
            except Exception:
                pass
            try:
                count = 0
                while count < max_events and tk_app.dooneevent(flags):
                    count += 1
                return
            except Exception:
                pass
        try:
            if hasattr(widget, "update_idletasks"):
                widget.update_idletasks()
        except Exception:
            pass


def _win32_redraw_hwnd(widget: Any, flags: int = _RDW_FULL_PAINT) -> None:
    if sys.platform != "win32" or not isinstance(widget, tk.Misc):
        return
    try:
        if not widget.winfo_exists() or not widget.winfo_viewable():
            return
        hwnd = int(widget.winfo_id())
        if hwnd:
            ctypes.windll.user32.RedrawWindow(hwnd, None, None, flags)
    except Exception:
        pass


def _sync_scrollable_and_deferred_views(root_widget: Any) -> None:
    """
    Ensures CTkScrollableFrame inner windows match their canvas widths and flushes
    any immediate deferred view batches (such as ReceiptGalleryView cards/previews)
    so layout and visuals settle completely before measurement or capture.
    """
    if not isinstance(root_widget, tk.Misc):
        return
    queue: List[Any] = [root_widget]
    visited = set()
    while queue:
        w = queue.pop(0)
        w_id = id(w)
        if w_id in visited:
            continue
        visited.add(w_id)
        try:
            if not isinstance(w, tk.Misc) or not w.winfo_exists():
                continue
        except Exception:
            continue

        # Flush ReceiptGalleryView pending initial card/thumb/preview jobs
        try:
            if getattr(w, "_pending_cards", None) and hasattr(w, "_render_card_batch"):
                card_job = getattr(w, "_card_after_id", None)
                if card_job is not None:
                    try:
                        w.after_cancel(card_job)
                    except Exception:
                        pass
                    w._card_after_id = None
                while getattr(w, "_pending_cards", None):
                    w._render_card_batch()
            if getattr(w, "_thumb_labels", None) and hasattr(w, "_load_thumb_batch"):
                thumb_job = getattr(w, "_thumb_after_id", None)
                if thumb_job is not None:
                    try:
                        w.after_cancel(thumb_job)
                    except Exception:
                        pass
                    w._thumb_after_id = None
                batches_run = 0
                while getattr(w, "_thumb_labels", None) and batches_run < 4:
                    w._load_thumb_batch()
                    batches_run += 1
                    thumb_job = getattr(w, "_thumb_after_id", None)
                    if thumb_job is not None and getattr(w, "_thumb_labels", None) and batches_run < 4:
                        try:
                            w.after_cancel(thumb_job)
                        except Exception:
                            pass
                        w._thumb_after_id = None
            resize_job = getattr(w, "_resize_after_id", None)
            if resize_job is not None and hasattr(w, "_debounced_render_preview"):
                try:
                    w.after_cancel(resize_job)
                except Exception:
                    pass
                w._resize_after_id = None
                w._debounced_render_preview()
        except Exception:
            pass

        # Sync CTkScrollableFrame inner canvas window width
        try:
            p_canvas = getattr(w, "_parent_canvas", None)
            win_id = getattr(w, "_create_window_id", None)
            if p_canvas is not None and win_id is not None and p_canvas.winfo_exists():
                p_canvas.update_idletasks()
                cw = p_canvas.winfo_width()
                if cw > 1:
                    p_canvas.itemconfigure(win_id, width=cw)
                bbox = p_canvas.bbox("all")
                if bbox is not None:
                    p_canvas.configure(scrollregion=bbox)
        except Exception:
            pass

        try:
            children = w.winfo_children()
            if children:
                queue.extend(children)
        except Exception:
            pass


def flush_ui_rendering(*widgets: Any, repaint: bool = True) -> None:
    """
    Synchronously settles geometry, <Configure>/<Map>/<Expose> events, CustomTkinter
    canvas drawing, and (when repaint=True) Win32 GDI/DWM painting across all given widgets.
    """
    tk_widgets: List[tk.Misc] = []
    for w in widgets:
        if w is None:
            continue
        if isinstance(w, tk.Misc):
            try:
                if w.winfo_exists():
                    tk_widgets.append(w)
            except Exception:
                pass
        else:
            try:
                if hasattr(w, "update_idletasks"):
                    w.update_idletasks()
            except Exception:
                pass

    if not tk_widgets:
        return

    top: Optional[tk.Misc] = None
    try:
        top = tk_widgets[0].winfo_toplevel()
    except Exception:
        top = tk_widgets[0]

    for _pass in range(2):
        for w in tk_widgets:
            try:
                if w.winfo_exists():
                    w.update_idletasks()
            except Exception:
                pass
            _sync_scrollable_and_deferred_views(w)
        _pump_tcl_window_and_idle_events(top)
        if repaint:
            for w in tk_widgets:
                _win32_redraw_hwnd(w, _RDW_FULL_PAINT)
            if top is not None and top not in tk_widgets:
                _win32_redraw_hwnd(top, _RDW_ALLCHILDREN | _RDW_UPDATENOW)
            _pump_tcl_window_and_idle_events(top)
        for w in tk_widgets:
            try:
                if w.winfo_exists():
                    w.update_idletasks()
            except Exception:
                pass

    if repaint and sys.platform == "win32":
        try:
            ctypes.windll.gdi32.GdiFlush()
        except Exception:
            pass
        try:
            if top is not None and top.winfo_exists() and top.winfo_viewable():
                ctypes.windll.dwmapi.DwmFlush()
        except Exception:
            pass


@dataclass(frozen=True)
class TutorialStep:
    """Represents a single guided step in the interactive Thai tutorial."""

    step_id: str
    page_key: str
    page_title: str
    title: str
    description: str
    tips: Tuple[str, ...] = ()
    target_attr: Optional[str] = None
    allowed_roles: Optional[Tuple[str, ...]] = None


TUTORIAL_STEPS: Tuple[TutorialStep, ...] = (
    TutorialStep(
        step_id="dashboard_overview",
        page_key="dashboard",
        page_title="ภาพรวมการเงิน",
        title="1. แดชบอร์ดภาพรวมการเงิน (Dashboard)",
        description=(
            "หน้าแรกสำหรับผู้บริหารและเจ้าหน้าที่การเงิน เพื่อติดตามยอดรับชำระวันนี้ "
            "ยอดรวมประจำเดือน ยอดจัดเก็บสะสม และยอดค้างชำระค่าเทอมแบบเรียลไทม์"
        ),
        tips=(
            "ใช้แถบตัวกรองด้านบนเพื่อดูข้อมูลแยกตามภาค/ปีการศึกษา ระดับชั้น แผนกวิชา หรือช่วงเวลา",
            "กดปุ่ม 'รีเฟรชข้อมูล' เพื่ออัปเดตตัวเลขล่าสุด หรือ 'ส่งออก Excel' เพื่อทำรายงาน",
        ),
        target_attr="filter_bar",
    ),
    TutorialStep(
        step_id="dashboard_analytics",
        page_key="dashboard",
        page_title="ภาพรวมการเงิน",
        title="2. ช่องทางชำระเงิน & ใบเสร็จล่าสุด",
        description=(
            "ส่วนล่างของแดชบอร์ดแสดงสัดส่วนช่องทางการชำระเงิน ความคืบหน้าการเก็บค่าเทอม "
            "5 อันดับค่าธรรมเนียมยอดนิยม และรายการใบเสร็จล่าสุด"
        ),
        tips=(
            "สามารถกดปุ่ม 'ดูทั้งหมด' ในตารางใบเสร็จล่าสุดเพื่อกระโดดไปยังหน้าประวัติใบเสร็จได้ทันที",
        ),
        target_attr="recent_table",
    ),
    TutorialStep(
        step_id="pos_normal",
        page_key="pos",
        page_title="ออกใบเสร็จรับเงิน (POS)",
        title="3. ออกใบเสร็จรับเงิน (เดี่ยว & ทั้งห้อง)",
        description=(
            "หน้าหลักสำหรับรับชำระเงินและออกใบเสร็จ สามารถสลับได้ 2 โหมดคือ 'ออกใบเสร็จเดี่ยว (รายคน)' "
            "และ 'ออกใบเสร็จทั้งห้อง' พร้อมแผงติ๊กเลือกรายการค่าธรรมเนียมหลายรายการพร้อมกันในส่วนที่ 2"
        ),
        tips=(
            "ในส่วนที่ 2 สามารถติ๊กเลือกรายการค่าธรรมเนียมหลายรายการ แก้ไขจำนวน/ราคา แล้วกดเพิ่มทั้งหมดในคลิกเดียว",
            "เลือกวิธีชำระเงินและตรวจสอบโฟลเดอร์ปลายทาง จากนั้นกด 'บันทึก & พิมพ์ใบเสร็จ (.pdf)'",
        ),
        target_attr="pos_form",
    ),
    TutorialStep(
        step_id="batch_pos",
        page_key="batch_pos",
        page_title="จัดใบเสร็จทั้งห้อง",
        title="4. จัดใบเสร็จทั้งห้อง (Batch Classroom)",
        description=(
            "ออกใบเสร็จพร้อมกันทั้งห้องเรียนอย่างรวดเร็ว ด้านซ้ายเลือกนำเข้าไฟล์ Excel/CSV "
            "หรือดึงรายชื่อห้องที่มีในระบบ ด้านขวากำหนดรายการค่าใช้จ่ายเดียวกันทั้งห้อง"
        ),
        tips=(
            "สามารถกด '☑️ ติ๊กเลือกหลายรายการ' หรือ 'ดึงค่าเทอมมาตรฐาน' เพื่อเพิ่มค่าธรรมเนียมทั้งห้องได้ไว",
            "กด 'ออกใบเสร็จทั้งห้อง (.pdf / .docx)' เพื่อบันทึกใบเสร็จรวมพร้อมภาพเข้าคลังภาพอัตโนมัติ",
        ),
        target_attr="batch_workspace",
    ),
    TutorialStep(
        step_id="gallery",
        page_key="gallery",
        page_title="คลังภาพใบเสร็จ",
        title="5. คลังภาพใบเสร็จ (Receipt Gallery)",
        description=(
            "ศูนย์รวมภาพใบเสร็จที่บันทึกและส่งออกแล้วทั้งหมด ค้นหาตามเลขที่ใบเสร็จ ชื่อ ห้อง ชั้นปี หรือวันที่ "
            "พร้อมหน้าต่างแสดงตัวอย่างภาพที่ซูมเข้า-ออกและเลื่อนดูรายละเอียดได้"
        ),
        tips=(
            "ภาพใบเสร็จที่ส่งออกจะซิงค์แสดงอัตโนมัติ หรือกดปุ่ม '🖼️ ซิงค์ภาพใบเสร็จที่ส่งออกแล้ว' ได้ทุกเมื่อ",
            "ด้านขวาสามารถกด 'บันทึกเป็น', 'ย้าย', 'เปลี่ยนชื่อ' หรือเปิดโฟลเดอร์ไฟล์ต้นฉบับได้",
        ),
        target_attr="gallery_split",
    ),
    TutorialStep(
        step_id="receipts",
        page_key="receipts",
        page_title="ประวัติใบเสร็จ",
        title="6. ประวัติใบเสร็จ & การยกเลิก (Void)",
        description=(
            "ตรวจสอบประวัติใบเสร็จทั้งหมด กรองตามวันที่หรือคำค้นหา พิมพ์ใบเสร็จซ้ำ (.pdf) "
            "ส่งออกรายงานประจำวัน และยกเลิกใบเสร็จที่ออกผิดพลาดพร้อมระบุเหตุผล"
        ),
        tips=(
            "ระบบบันทึก Audit Log สำหรับทุกการแก้ไข/ยกเลิก เพื่อความโปร่งใสในการตรวจสอบบัญชี",
            "สามารถกด 'ส่งออกรายงาน Excel' หรือ 'พิมพ์รายงานประจำวัน (.pdf)' จากแถบด้านบน",
        ),
        target_attr="receipts_table",
    ),
    TutorialStep(
        step_id="students",
        page_key="students",
        page_title="ฐานข้อมูลนักศึกษา",
        title="7. ฐานข้อมูลนักศึกษา & นำเข้า Excel",
        description=(
            "ขั้นตอนที่ 1 ของการทำงาน: เพิ่มและจัดการรายชื่อนักศึกษาทั้งหมด รองรับการนำเข้าจากไฟล์ Excel / CSV "
            "พร้อมปุ่มดูตัวอย่างโครงสร้างไฟล์และดาวน์โหลดเทมเพลต"
        ),
        tips=(
            "กด '📋 ตัวอย่างไฟล์ Excel' เพื่อดูรูปแบบไฟล์ การจัดเรียงคอลัมน์ และดาวน์โหลดไฟล์ตัวอย่าง",
            "เพิ่มนักศึกษาเสร็จแล้ว กด '📚 จัดรายวิชา (อศท.28) →' เพื่อไปกำหนดรายวิชาและชุดวิชาต่อได้ทันที",
        ),
        target_attr="students_table",
    ),
    TutorialStep(
        step_id="registration",
        page_key="registration",
        page_title="ทะเบียนวิชา (อศท.28)",
        title="8. ลงทะเบียนเรียน & ชุดรายวิชาทั้งห้อง (อศท.28)",
        description=(
            "ขั้นตอนที่ 2 ของการทำงาน: ติ๊กเลือกรายวิชาหลายวิชาพร้อมกัน สร้างกลุ่มชุดรายวิชา (เช่น ปวช.1 คอมฯ ปี 2569) "
            "เพื่อนำไปใช้ซ้ำกับนักศึกษาทั้งห้องได้ในคลิกเดียว และพิมพ์บัตร อศท.28"
        ),
        tips=(
            "กด '☑️ ติ๊กเลือกรายวิชาหลายวิชา' เพื่อเลือกหลายวิชาไวๆ หรือกด '📦 จัดการชุดรายวิชา' เพื่อจัดเซ็ทใช้ทั้งห้อง",
            "สามารถกด '⚙️ ตั้งค่าหน่วยกิต/ค่าธรรมเนียม' เพื่อไปยังหน้ากำหนดราคาต่อหน่วยกิตได้ทันที",
        ),
        target_attr="registration_form",
    ),
    TutorialStep(
        step_id="settings",
        page_key="settings",
        page_title="ตั้งค่าระบบ",
        title="9. ตั้งค่าระบบ & สำรองข้อมูล",
        description=(
            "กำหนดข้อมูลสถานศึกษา เลขเล่ม/คำนำหน้าใบเสร็จ จัดการรายการค่าธรรมเนียมและหน่วยกิต "
            "ตัวเลือก Dropdown และสำรองข้อมูลฐานข้อมูลเป็นไฟล์ .zip เพื่อความปลอดภัย"
        ),
        tips=(
            "อย่าลืมกด 'บันทึกการตั้งค่าทั้งหมด' หลังแก้ไขข้อมูล และกด 'สำรองข้อมูลด่วน (.zip)' เป็นประจำ",
            "หากต้องการเปิดดูคู่มือสอนใช้งานอีกครั้ง กดปุ่ม '❓ สอนใช้งาน' ที่แถบเมนูด้านซ้ายได้ทุกเมื่อ",
        ),
        target_attr="settings_tabs",
    ),
)


class TutorialWelcomeDialog(SafeToplevelMixin, ctk.CTkToplevel):
    """
    Friendly Thai modal shown on first launch asking if the user wants
    an interactive step-by-step walkthrough.
    """

    def __init__(
        self,
        parent: Optional[Any] = None,
        on_start: Optional[Callable[[], None]] = None,
        on_skip: Optional[Callable[..., None]] = None,
        config: Optional[Dict[str, Any]] = None,
        title: str = "ยินดีต้อนรับสู่ระบบออกใบเสร็จรับเงิน",
    ):
        super().__init__(parent)
        self._parent = parent
        self._on_start = on_start
        self._on_skip = on_skip
        self._config = config
        self.result: Optional[str] = None
        self.dont_ask_var = ctk.BooleanVar(value=True)
        self.dont_ask_again: bool = True

        self.withdraw()
        self.title(title)
        self.resizable(False, False)
        self.configure(fg_color=AppTheme.COLOR_SURFACE)
        IconManager.set_window_icon(self)

        parent_viewable = False
        if parent is not None:
            try:
                parent_viewable = bool(parent.winfo_exists() and parent.winfo_viewable())
                if parent_viewable:
                    self.transient(parent)
            except Exception:
                parent_viewable = False

        self._build_ui()
        self._center_over_parent()

        self.protocol("WM_DELETE_WINDOW", self._handle_skip)
        self.bind("<Return>", lambda _e: self._handle_start())
        self.bind("<Escape>", lambda _e: self._handle_skip())

        try:
            self.deiconify()
            self.update_idletasks()
            self.lift()
            if parent is None or parent_viewable:
                self.focus_force()
            if self.winfo_exists() and self.winfo_viewable() and (parent is None or parent_viewable):
                self.grab_set()
        except Exception:
            try:
                self.grab_release()
            except Exception:
                pass

    def _build_ui(self) -> None:
        # Top executive navy accent bar
        accent_bar = ctk.CTkFrame(
            self,
            fg_color=AppTheme.COLOR_ACCENT,
            height=6,
            corner_radius=AppTheme.RADIUS,
        )
        accent_bar.pack(fill="x", side="top")

        body = ctk.CTkFrame(
            self,
            fg_color=AppTheme.COLOR_SURFACE,
            corner_radius=AppTheme.RADIUS,
        )
        body.pack(fill="both", expand=True, padx=AppTheme.SPACE_LG, pady=AppTheme.SPACE_LG)

        badge = ctk.CTkLabel(
            body,
            text="  คู่มือเริ่มต้นใช้งาน (Interactive Guide)  ",
            font=AppTheme.FONT_CAPTION,
            text_color=AppTheme.COLOR_SECONDARY_TEXT,
            fg_color=AppTheme.COLOR_SECONDARY_BG,
            height=26,
            corner_radius=AppTheme.RADIUS,
        )
        badge.pack(anchor="w", pady=(0, AppTheme.SPACE_SM))

        self.lbl_question = ctk.CTkLabel(
            body,
            text="ต้องการให้ระบบสอนการใช้งานแบบทีละขั้นตอนไหมครับ?",
            font=AppTheme.FONT_TITLE,
            text_color=AppTheme.COLOR_TEXT,
            wraplength=500,
            justify="left",
        )
        self.lbl_question.pack(anchor="w", pady=(0, AppTheme.SPACE_SM))

        self.lbl_subtitle = ctk.CTkLabel(
            body,
            text=(
                "ระบบจะพาคุณแนะนำทุกหน้าจอสำคัญทีละขั้นตอน ตั้งแต่ภาพรวมการเงิน (Dashboard), "
                "การออกใบเสร็จรายคนและยกห้อง, คลังภาพใบเสร็จ, ประวัติ/ยกเลิกใบเสร็จ, "
                "ฐานข้อมูลนักศึกษา ไปจนถึงการตั้งค่าระบบและสำรองข้อมูล"
            ),
            font=AppTheme.FONT_BODY,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            wraplength=500,
            justify="left",
        )
        self.lbl_subtitle.pack(anchor="w", pady=(0, AppTheme.SPACE_MD))

        hint_box = ctk.CTkFrame(
            body,
            fg_color=AppTheme.COLOR_SURFACE_ALT,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER,
            corner_radius=AppTheme.RADIUS,
        )
        hint_box.pack(fill="x", pady=(0, AppTheme.SPACE_MD))

        self.lbl_reopen_hint = ctk.CTkLabel(
            hint_box,
            text='สามารถเปิดคู่มือสอนใช้งานได้ทุกเมื่อที่ปุ่ม "❓ สอนใช้งาน" ในแถบเมนูด้านซ้าย',
            font=AppTheme.FONT_CAPTION,
            text_color=AppTheme.COLOR_TEXT_MUTED,
            wraplength=480,
            justify="left",
        )
        self.lbl_reopen_hint.pack(anchor="w", padx=AppTheme.SPACE_SM, pady=AppTheme.SPACE_SM)

        self.chk_dont_ask = ctk.CTkCheckBox(
            body,
            text="ไม่ต้องถามอีกตอนเปิดโปรแกรม",
            variable=self.dont_ask_var,
            font=AppTheme.FONT_BODY,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            border_color=AppTheme.COLOR_BORDER_STRONG,
            corner_radius=AppTheme.RADIUS,
        )
        self.chk_dont_ask.pack(anchor="w", pady=(0, AppTheme.SPACE_MD))

        btn_row = ctk.CTkFrame(body, fg_color="transparent")
        btn_row.pack(fill="x", pady=(AppTheme.SPACE_XS, 0))

        self.btn_skip = ctk.CTkButton(
            btn_row,
            text="ข้ามไปก่อน",
            font=AppTheme.FONT_LABEL,
            height=AppTheme.CTRL_H_MD,
            fg_color=AppTheme.COLOR_NEUTRAL_BTN,
            hover_color=AppTheme.COLOR_NEUTRAL_BTN_HOVER,
            text_color=AppTheme.COLOR_TEXT_SECONDARY,
            border_width=1,
            border_color=AppTheme.COLOR_BORDER_STRONG,
            corner_radius=AppTheme.RADIUS_BTN,
            command=self._handle_skip,
        )
        self.btn_skip.pack(side="left")

        self.btn_start = ctk.CTkButton(
            btn_row,
            text="เริ่มสอนใช้งานเลย (แนะนำ)",
            font=AppTheme.FONT_LABEL,
            height=AppTheme.CTRL_H_MD,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color=AppTheme.COLOR_TEXT_LIGHT,
            corner_radius=AppTheme.RADIUS_BTN,
            command=self._handle_start,
        )
        self.btn_start.pack(side="right")

    def _center_over_parent(self) -> None:
        try:
            self.update_idletasks()
            w = max(560, self.winfo_reqwidth())
            h = max(310, self.winfo_reqheight())
            if self._parent is not None and self._parent.winfo_exists():
                px = self._parent.winfo_rootx()
                py = self._parent.winfo_rooty()
                pw = self._parent.winfo_width()
                ph = self._parent.winfo_height()
                if pw > 1 and ph > 1:
                    x = px + (pw - w) // 2
                    y = py + (ph - h) // 2
                    self.geometry(f"{w}x{h}+{max(0, x)}+{max(0, y)}")
                    return
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            x = max(0, (sw - w) // 2)
            y = max(0, (sh - h) // 2)
            self.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            pass

    def destroy(self) -> None:
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            if hasattr(self, "winfo_exists") and self.winfo_exists():
                super().destroy()
        except Exception:
            pass

    def _safe_destroy(self) -> None:
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            if self.winfo_exists():
                self.withdraw()
                self.destroy()
        except Exception:
            pass

    def _handle_start(self) -> None:
        self.result = "start"
        self.dont_ask_again = bool(self.dont_ask_var.get())
        self._safe_destroy()
        if self._on_start is not None:
            self._on_start()

    def _handle_skip(self) -> None:
        self.result = "skip"
        self.dont_ask_again = bool(self.dont_ask_var.get())
        if isinstance(self._config, dict) and self.dont_ask_again:
            self._config["tutorial_completed"] = True
        self._safe_destroy()
        if self._on_skip is not None:
            self._invoke_skip_callback(self._on_skip, self.dont_ask_again)

    @staticmethod
    def _invoke_skip_callback(cb: Callable[..., None], dont_ask_again: bool) -> None:
        try:
            sig = inspect.signature(cb)
            params = [
                p
                for p in sig.parameters.values()
                if p.kind
                in (
                    inspect.Parameter.POSITIONAL_ONLY,
                    inspect.Parameter.POSITIONAL_OR_KEYWORD,
                )
            ]
            has_varargs = any(
                p.kind == inspect.Parameter.VAR_POSITIONAL
                for p in sig.parameters.values()
            )
            if has_varargs or len(params) >= 1:
                cb(dont_ask_again)
            else:
                cb()
        except (TypeError, ValueError):
            cb()


class TutorialOverlay(ctk.CTkFrame):
    """
    Dark-fog interactive guided tour overlay with a spotlight cutout + highlight ring
    around the target widget, large high-contrast white typography directly on the
    dark fog, generous spread-out spacing, click-anywhere-to-continue, clickable step
    dots, section jump menu, and navigation controls.
    """

    HIGHLIGHT_THICKNESS = 4
    SPOTLIGHT_PADDING = 10
    SPOTLIGHT_RADIUS = 18
    DIM_COLOR = "#050914"
    SCRIM_ALPHA = 0.84
    TRANSPARENT_KEY = "#FF00FE"
    SPOTLIGHT_RING_COLOR = "#38BDF8"
    CARD_WIDTH = 760

    FOG_BG = "#0B1224"
    FOG_HEADER_BG = "#111B33"
    FOG_BORDER = "#38BDF8"
    FOG_TIPS_BG = "#132140"
    FOG_TIPS_BORDER = "#2563EB"
    TEXT_WHITE = "#FFFFFF"
    TEXT_SOFT_WHITE = "#F1F5F9"
    TEXT_ACCENT = "#7DD3FC"
    TEXT_MUTED_LIGHT = "#CBD5E1"

    FONT_CARD_BADGE = (AppTheme.FONT_FAMILY, 13, "bold")
    FONT_CARD_PROGRESS = (AppTheme.FONT_FAMILY, 13, "bold")
    FONT_CARD_TITLE = (AppTheme.FONT_FAMILY, 22, "bold")
    FONT_CARD_BODY = (AppTheme.FONT_FAMILY, 16)
    FONT_CARD_TIPS = (AppTheme.FONT_FAMILY, 15)
    FONT_CARD_HINT = (AppTheme.FONT_FAMILY, 13, "bold")

    def __init__(
        self,
        root: Any,
        on_prev: Optional[Callable[[], None]] = None,
        on_next: Optional[Callable[[], None]] = None,
        on_skip: Optional[Callable[[], None]] = None,
        on_complete: Optional[Callable[[], None]] = None,
        on_jump: Optional[Callable[[int], None]] = None,
    ):
        super().__init__(
            root,
            fg_color=self.FOG_BG,
            border_width=2,
            border_color=self.FOG_BORDER,
            corner_radius=0,
        )
        self._host_root = root
        self._on_prev = on_prev
        self._on_next = on_next
        self._on_skip = on_skip
        self._on_complete = on_complete
        self._on_jump = on_jump
        self._is_last_step = False
        self._step_dots: List[ctk.CTkButton] = []
        self._jump_labels: List[str] = []
        self._dim_panels: List[ctk.CTkFrame] = []
        self._highlight_bars: List[ctk.CTkFrame] = []
        self._scrim: Optional[tk.Toplevel] = None
        self._scrim_canvas: Optional[tk.Canvas] = None
        self._scrim_supported: bool = False
        self._last_target_widget: Optional[Any] = None
        self._last_root_size: Tuple[int, int] = (0, 0)
        self._last_root_pos: Tuple[int, int] = (0, 0)
        self._in_layout: bool = False
        self._pending_after_ids: List[str] = []
        self._header: Optional[ctk.CTkFrame] = None
        self._content: Optional[ctk.CTkFrame] = None
        self._configure_bind_id: Optional[str] = None
        self._map_bind_id: Optional[str] = None
        self._unmap_bind_id: Optional[str] = None
        self._escape_bind_id: Optional[str] = None

        self._build_scrim()
        if not self._scrim_supported:
            self._build_dim_panels()
            self._build_highlight_bars()
        self._build_card_ui()
        self._bind_root_events()

    def _build_scrim(self) -> None:
        try:
            scrim = tk.Toplevel(self._host_root)
            scrim.withdraw()
            scrim.overrideredirect(True)
            scrim.transient(self._host_root)
            scrim.configure(bg=self.TRANSPARENT_KEY)
            scrim.attributes("-alpha", self.SCRIM_ALPHA)
            scrim.attributes("-transparentcolor", self.TRANSPARENT_KEY)

            canvas = tk.Canvas(
                scrim,
                bg=self.TRANSPARENT_KEY,
                highlightthickness=0,
                bd=0,
                cursor="hand2",
            )
            canvas.pack(fill="both", expand=True)
            canvas.bind("<Button-1>", self._handle_backdrop_click)
            scrim.bind("<Escape>", lambda _e: self._handle_skip())

            self._scrim = scrim
            self._scrim_canvas = canvas
            self._scrim_supported = True
        except Exception:
            if self._scrim is not None:
                try:
                    self._scrim.destroy()
                except Exception:
                    pass
            self._scrim = None
            self._scrim_canvas = None
            self._scrim_supported = False

    def _bind_root_events(self) -> None:
        try:
            self._configure_bind_id = self._host_root.bind(
                "<Configure>", self._on_root_configure, add="+"
            )
            self._map_bind_id = self._host_root.bind(
                "<Map>", self._on_root_map, add="+"
            )
            self._unmap_bind_id = self._host_root.bind(
                "<Unmap>", self._on_root_unmap, add="+"
            )
            self._escape_bind_id = self._host_root.bind(
                "<Escape>", self._on_escape_key, add="+"
            )
        except Exception:
            pass

    def _on_escape_key(self, _event: Any = None) -> str:
        self._handle_skip()
        return "break"

    def _on_root_map(self, _event: Any = None) -> None:
        if self._in_layout:
            return
        try:
            if _event is not None and getattr(_event, "widget", None) not in (None, self._host_root):
                return
            if self.winfo_exists() and self.winfo_ismapped():
                self._layout_spotlight_and_card(self._last_target_widget)
        except Exception:
            pass

    def _on_root_unmap(self, _event: Any = None) -> None:
        try:
            if _event is not None and getattr(_event, "widget", None) not in (None, self._host_root):
                return
            if self._scrim is not None and self._scrim.winfo_exists():
                self._scrim.withdraw()
        except Exception:
            pass

    def _on_root_configure(self, _event: Any = None) -> None:
        if self._in_layout:
            return
        try:
            if _event is not None and getattr(_event, "widget", None) not in (None, self._host_root):
                return
            if not self.winfo_exists() or not self.winfo_ismapped():
                return
            rw = self._host_root.winfo_width()
            rh = self._host_root.winfo_height()
            rx = self._host_root.winfo_rootx()
            ry = self._host_root.winfo_rooty()
            if (rw, rh) != self._last_root_size and rw > 1 and rh > 1:
                self._last_root_size = (rw, rh)
                self._last_root_pos = (rx, ry)
                self._layout_spotlight_and_card(self._last_target_widget)
            elif (
                (rx, ry) != self._last_root_pos
                and self._scrim is not None
                and self._scrim.winfo_exists()
                and self._host_root.winfo_viewable()
            ):
                self._last_root_pos = (rx, ry)
                self._scrim.geometry(f"{rw}x{rh}+{rx}+{ry}")
        except Exception:
            pass

    def _cancel_pending_jobs(self) -> None:
        for job_id in list(self._pending_after_ids):
            try:
                self.after_cancel(job_id)
            except Exception:
                pass
        self._pending_after_ids.clear()

    def _build_dim_panels(self) -> None:
        for _ in range(4):
            panel = ctk.CTkFrame(
                self._host_root,
                fg_color=self.DIM_COLOR,
                corner_radius=0,
                border_width=0,
            )
            try:
                panel.configure(cursor="hand2")
            except Exception:
                pass
            panel.bind("<Button-1>", self._handle_backdrop_click)
            self._dim_panels.append(panel)

    def _build_highlight_bars(self) -> None:
        for _ in range(4):
            bar = ctk.CTkFrame(
                self._host_root,
                fg_color=self.SPOTLIGHT_RING_COLOR,
                corner_radius=0,
                border_width=0,
            )
            self._highlight_bars.append(bar)

    def _bind_click_to_advance(self, widget: Any) -> None:
        try:
            widget.bind("<Button-1>", self._handle_backdrop_click)
        except Exception:
            pass

    def _build_card_ui(self) -> None:
        self._bind_click_to_advance(self)

        # Crisp top sky-blue accent bar
        accent = ctk.CTkFrame(self, fg_color=self.SPOTLIGHT_RING_COLOR, height=4, corner_radius=0)
        accent.pack(fill="x", side="top", padx=2, pady=(2, 0))
        self._bind_click_to_advance(accent)

        # Top header strip with page badge & progress
        header = ctk.CTkFrame(
            self,
            fg_color=self.FOG_HEADER_BG,
            corner_radius=0,
            height=44,
        )
        header.pack(fill="x", side="top", padx=2)
        self._header = header
        self._bind_click_to_advance(header)

        self.lbl_page_badge = ctk.CTkLabel(
            header,
            text="หน้า: -",
            font=self.FONT_CARD_BADGE,
            text_color=self.TEXT_ACCENT,
        )
        self.lbl_page_badge.pack(side="left", padx=(22, 12), pady=10)
        self._bind_click_to_advance(self.lbl_page_badge)

        self.lbl_progress = ctk.CTkLabel(
            header,
            text="ขั้นตอนที่ 1 / 1",
            font=self.FONT_CARD_PROGRESS,
            text_color=self.TEXT_MUTED_LIGHT,
        )
        self.lbl_progress.pack(side="right", padx=(12, 22), pady=10)
        self._bind_click_to_advance(self.lbl_progress)

        content = ctk.CTkFrame(self, fg_color=self.FOG_BG, corner_radius=0)
        content.pack(fill="both", expand=True, padx=24, pady=(14, 18))
        self._content = content
        self._bind_click_to_advance(content)

        # Jump menu row (cleanly aligned across top of content)
        jump_row = ctk.CTkFrame(content, fg_color="transparent")
        jump_row.pack(fill="x", pady=(0, 12))

        lbl_jump = ctk.CTkLabel(
            jump_row,
            text="ข้ามไปยังหัวข้อ:",
            font=(AppTheme.FONT_FAMILY, 13, "bold"),
            text_color=self.TEXT_MUTED_LIGHT,
        )
        lbl_jump.pack(side="left", padx=(0, 10))

        self.jump_var = ctk.StringVar(value="")
        self.jump_menu = ctk.CTkOptionMenu(
            jump_row,
            variable=self.jump_var,
            values=["-"],
            height=34,
            font=(AppTheme.FONT_FAMILY, 13),
            fg_color="#16223B",
            button_color="#1E3A8A",
            button_hover_color="#2563EB",
            dropdown_fg_color="#0F172A",
            dropdown_hover_color="#1D4ED8",
            dropdown_text_color=self.TEXT_WHITE,
            text_color=self.TEXT_WHITE,
            corner_radius=0,
            command=self._handle_jump_menu,
        )
        self.jump_menu.pack(side="left", fill="x", expand=True)

        self.lbl_title = ctk.CTkLabel(
            content,
            text="",
            font=self.FONT_CARD_TITLE,
            text_color=self.TEXT_WHITE,
            wraplength=696,
            justify="left",
        )
        self.lbl_title.pack(anchor="w", pady=(2, 10))
        self._bind_click_to_advance(self.lbl_title)

        self.lbl_description = ctk.CTkLabel(
            content,
            text="",
            font=self.FONT_CARD_BODY,
            text_color=self.TEXT_SOFT_WHITE,
            wraplength=696,
            justify="left",
        )
        self.lbl_description.pack(anchor="w", pady=(0, 14))
        self._bind_click_to_advance(self.lbl_description)

        self.tips_frame = ctk.CTkFrame(
            content,
            fg_color=self.FOG_TIPS_BG,
            border_width=1,
            border_color=self.FOG_TIPS_BORDER,
            corner_radius=AppTheme.RADIUS,
        )
        self._bind_click_to_advance(self.tips_frame)
        self.lbl_tips = ctk.CTkLabel(
            self.tips_frame,
            text="",
            font=self.FONT_CARD_TIPS,
            text_color="#E0F2FE",
            wraplength=660,
            justify="left",
        )
        self.lbl_tips.pack(anchor="w", padx=18, pady=12)
        self._bind_click_to_advance(self.lbl_tips)

        # Clickable step dots row
        self.dots_frame = ctk.CTkFrame(content, fg_color="transparent")
        self.dots_frame.pack(fill="x", pady=(6, 12))
        self._bind_click_to_advance(self.dots_frame)

        # Action controls row (Skip on left, click hint in center, Prev/Next on right)
        controls = ctk.CTkFrame(content, fg_color="transparent")
        controls.pack(fill="x", pady=(4, 0))
        self._bind_click_to_advance(controls)

        self.btn_skip = ctk.CTkButton(
            controls,
            text="ข้าม",
            font=AppTheme.FONT_LABEL,
            height=38,
            width=84,
            fg_color="#0F172A",
            hover_color="#1E293B",
            text_color=self.TEXT_MUTED_LIGHT,
            border_width=1,
            border_color="#334155",
            corner_radius=AppTheme.RADIUS_BTN,
            command=self._handle_skip,
        )
        self.btn_skip.pack(side="left")

        self.lbl_click_hint = ctk.CTkLabel(
            controls,
            text="คลิกที่ใดก็ได้เพื่อไปต่อ",
            font=self.FONT_CARD_HINT,
            text_color=self.TEXT_ACCENT,
        )
        self.lbl_click_hint.pack(side="left", padx=(20, 12))
        self._bind_click_to_advance(self.lbl_click_hint)

        nav_right = ctk.CTkFrame(controls, fg_color="transparent")
        nav_right.pack(side="right")

        self.btn_prev = ctk.CTkButton(
            nav_right,
            text="← ย้อนกลับ",
            font=AppTheme.FONT_LABEL,
            height=38,
            width=118,
            fg_color="#0F172A",
            hover_color="#1E293B",
            text_color=self.TEXT_WHITE,
            border_width=1,
            border_color="#334155",
            corner_radius=AppTheme.RADIUS_BTN,
            command=self._handle_prev,
        )
        self.btn_prev.pack(side="left", padx=(0, 10))

        self.btn_next = ctk.CTkButton(
            nav_right,
            text="ถัดไป →",
            font=AppTheme.FONT_LABEL,
            height=38,
            width=126,
            fg_color=AppTheme.COLOR_PRIMARY_BLUE,
            hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            text_color=self.TEXT_WHITE,
            corner_radius=AppTheme.RADIUS_BTN,
            command=self._handle_next,
        )
        self.btn_next.pack(side="left")

    def show_step(
        self,
        step: TutorialStep,
        index: int,
        total: int,
        all_steps: List[TutorialStep],
        target_widget: Optional[Any] = None,
    ) -> None:
        """Prepares step content, settles page/scroll geometry, then reveals atomically."""
        self._cancel_pending_jobs()
        was_mapped = False
        try:
            was_mapped = bool(self.winfo_ismapped())
            self.place_forget()
        except Exception:
            pass
        try:
            self.pack_propagate(True)
        except Exception:
            pass
        # If the card was previously mapped, flush the host root immediately while the card
        # is unplaced so any underlying scrollable canvas repaints its dirty region BEFORE
        # yview_moveto (ScrollWindowEx) runs on the next step.
        if was_mapped:
            flush_ui_rendering(self._host_root)

        self._is_last_step = index >= total - 1
        self.lbl_page_badge.configure(text=f"หน้า: {step.page_title}")
        self.lbl_progress.configure(text=f"ขั้นตอนที่ {index + 1} / {total}")
        self.lbl_title.configure(text=step.title)
        self.lbl_description.configure(text=step.description)

        if step.tips:
            tips_text = "\n".join(f"• {tip}" for tip in step.tips)
            self.lbl_tips.configure(text=tips_text)
            if not self.tips_frame.winfo_manager():
                self.tips_frame.pack(
                    fill="x",
                    before=self.dots_frame,
                    pady=(0, 16),
                )
        else:
            if self.tips_frame.winfo_manager():
                self.tips_frame.pack_forget()

        # Update jump menu
        self._jump_labels = [
            f"{i + 1}. {s.page_title} — {s.title.split('. ', 1)[-1]}"
            for i, s in enumerate(all_steps)
        ]
        try:
            self.jump_menu.configure(values=self._jump_labels or ["-"])
            if 0 <= index < len(self._jump_labels):
                self.jump_var.set(self._jump_labels[index])
        except Exception:
            pass

        # Rebuild clickable step dots
        self._render_step_dots(index, total)

        # Prev / Next / Finish button states
        self.btn_prev.configure(state="disabled" if index <= 0 else "normal")
        if self._is_last_step:
            self.btn_next.configure(
                text="เสร็จสิ้น ✔",
                fg_color=AppTheme.COLOR_SUCCESS,
                hover_color=AppTheme.COLOR_SUCCESS_HOVER,
            )
            self.lbl_click_hint.configure(text="คลิกที่ใดก็ได้เพื่อเสร็จสิ้น")
        else:
            self.btn_next.configure(
                text="ถัดไป →",
                fg_color=AppTheme.COLOR_PRIMARY_BLUE,
                hover_color=AppTheme.COLOR_PRIMARY_BLUE_HOVER,
            )
            self.lbl_click_hint.configure(text="คลิกที่ใดก็ได้เพื่อไปต่อ")

        self._last_target_widget = target_widget
        self._layout_spotlight_and_card(target_widget)

    def _render_step_dots(self, current_index: int, total: int) -> None:
        if len(self._step_dots) == total:
            for i, dot in enumerate(self._step_dots):
                if i == current_index:
                    color = AppTheme.COLOR_PRIMARY_BLUE
                    hover = AppTheme.COLOR_PRIMARY_BLUE_HOVER
                    text_color = self.TEXT_WHITE
                elif i < current_index:
                    color = AppTheme.COLOR_SUCCESS
                    hover = AppTheme.COLOR_SUCCESS_HOVER
                    text_color = self.TEXT_WHITE
                else:
                    color = "#1E293B"
                    hover = "#334155"
                    text_color = self.TEXT_MUTED_LIGHT
                dot.configure(fg_color=color, hover_color=hover, text_color=text_color)
            return

        for dot in self._step_dots:
            try:
                dot.destroy()
            except Exception:
                pass
        self._step_dots.clear()

        for i in range(total):
            if i == current_index:
                color = AppTheme.COLOR_PRIMARY_BLUE
                hover = AppTheme.COLOR_PRIMARY_BLUE_HOVER
                text_color = self.TEXT_WHITE
            elif i < current_index:
                color = AppTheme.COLOR_SUCCESS
                hover = AppTheme.COLOR_SUCCESS_HOVER
                text_color = self.TEXT_WHITE
            else:
                color = "#1E293B"
                hover = "#334155"
                text_color = self.TEXT_MUTED_LIGHT

            dot = ctk.CTkButton(
                self.dots_frame,
                text=str(i + 1),
                width=30,
                height=26,
                font=(AppTheme.FONT_FAMILY, 12, "bold"),
                fg_color=color,
                hover_color=hover,
                text_color=text_color,
                corner_radius=AppTheme.RADIUS,
                command=lambda idx=i: self._handle_dot_click(idx),
            )
            dot.pack(side="left", padx=(0, 6))
            self._step_dots.append(dot)

    def begin_transition(self) -> None:
        """Hides the card and switches scrim to a clean uniform backdrop while switching pages."""
        self._cancel_pending_jobs()
        try:
            self.place_forget()
        except Exception:
            pass
        if self._scrim_supported and self._scrim is not None and self._scrim_canvas is not None:
            try:
                rw = self._host_root.winfo_width()
                rh = self._host_root.winfo_height()
                rx = self._host_root.winfo_rootx()
                ry = self._host_root.winfo_rooty()
                if rw > 1 and rh > 1:
                    self._scrim_canvas.delete("all")
                    self._scrim_canvas.create_rectangle(
                        0, 0, rw, rh, fill=self.DIM_COLOR, outline="", tags="backdrop"
                    )
                    self._scrim.geometry(f"{rw}x{rh}+{rx}+{ry}")
                    if self._host_root.winfo_viewable():
                        self._scrim.deiconify()
                        self._scrim.lift()
                        self._scrim.update_idletasks()
            except Exception:
                pass
        flush_ui_rendering(self._host_root)

    def _ensure_target_scrolled_into_view(self, target_widget: Optional[Any]) -> None:
        """Scrolls an ancestor CTkScrollableFrame if needed so target_widget is visible."""
        if target_widget is None:
            return
        try:
            if not target_widget.winfo_exists():
                return
            parent = getattr(target_widget, "master", None)
            scrollable = None
            while parent is not None:
                if hasattr(parent, "_parent_canvas"):
                    scrollable = parent
                    break
                parent = getattr(parent, "master", None)
            if scrollable is None:
                return

            canvas = scrollable._parent_canvas
            _sync_scrollable_and_deferred_views(scrollable)
            self._host_root.update_idletasks()
            scroll_h = scrollable.winfo_height()
            canvas_h = canvas.winfo_height()
            if scroll_h <= canvas_h or canvas_h <= 1:
                return

            target_top = target_widget.winfo_rooty() - scrollable.winfo_rooty()
            target_h = target_widget.winfo_height()
            target_bottom = target_top + target_h
            yview = canvas.yview()
            visible_top = yview[0] * scroll_h
            visible_bottom = visible_top + canvas_h

            if target_top < visible_top:
                frac = max(0.0, (target_top - 16) / scroll_h)
                canvas.yview_moveto(frac)
                flush_ui_rendering(self._host_root, scrollable, target_widget)
            elif target_bottom > visible_bottom:
                frac = max(0.0, min(1.0, (target_bottom - canvas_h + 24) / scroll_h))
                canvas.yview_moveto(frac)
                flush_ui_rendering(self._host_root, scrollable, target_widget)
        except Exception:
            pass

    def _repaint_card_hierarchy(self) -> None:
        """
        Ensures the card's background canvas draws first and all packed child containers
        (header, content, jump menu, labels, tips, step dots, buttons) paint on top of it.
        """
        try:
            if hasattr(self, "_canvas") and self._canvas is not None:
                try:
                    tk.Misc.lower(self._canvas)
                except Exception:
                    pass
                self._canvas.update_idletasks()
            _win32_redraw_hwnd(self, _RDW_FULL_PAINT)
            _pump_tcl_window_and_idle_events(self)
            for child in (self._header, self._content):
                if child is not None:
                    _win32_redraw_hwnd(child, _RDW_FULL_PAINT)
            _pump_tcl_window_and_idle_events(self)
            self.update_idletasks()
        except Exception:
            pass

    def _get_scaling_factor(self) -> float:
        """Returns the active CustomTkinter widget scaling factor (e.g. 1.0, 1.25, 1.5)."""
        try:
            if hasattr(self, "_get_widget_scaling"):
                s = float(self._get_widget_scaling())
                if s > 0.1:
                    return s
        except Exception:
            pass
        return 1.0

    def _layout_spotlight_and_card(self, target_widget: Optional[Any] = None) -> None:
        """Settles page & scroll geometry completely and places card using accurate DPI-aware pixels."""
        if self._in_layout:
            return
        self._in_layout = True
        try:
            try:
                flush_ui_rendering(self._host_root, target_widget)
                self._ensure_target_scrolled_into_view(target_widget)
                flush_ui_rendering(self._host_root, target_widget)
                self.update_idletasks()
            except Exception:
                pass

            try:
                rw = self._host_root.winfo_width()
                rh = self._host_root.winfo_height()
                rx = self._host_root.winfo_rootx()
                ry = self._host_root.winfo_rooty()
            except Exception:
                return

            scale = self._get_scaling_factor()
            self._last_root_size = (rw, rh)
            self._last_root_pos = (rx, ry)

            # Compute physical card width first so it fits inside the content area at ANY Windows DPI
            desired_w_px = int(round(self.CARD_WIDTH * scale))
            if rw > 40:
                max_avail_w_px = max(320, rw - 304) if rw >= 960 else max(320, rw - 32)
                card_w_px = min(desired_w_px, max_avail_w_px)
            else:
                card_w_px = desired_w_px
            card_w_logical = max(320, int(round(card_w_px / scale)))
            # Keep physical pixel width synced with logical width
            card_w_px = int(round(card_w_logical * scale))

            # Wraplength in logical units (CTkLabel scales internally if applicable, stays >= 600 at full width)
            wrap_w = max(260, card_w_logical - 56)
            for lbl, extra in ((self.lbl_title, 0), (self.lbl_description, 0), (self.lbl_tips, 36)):
                try:
                    lbl.configure(wraplength=max(220, wrap_w - extra))
                except Exception:
                    pass
            try:
                self.pack_propagate(True)
                self.configure(width=card_w_logical)
                self.update_idletasks()
            except Exception:
                pass

            # Measure required height in PHYSICAL pixels, then convert back to logical units ONCE (no double scaling!)
            natural_h_px = 0
            try:
                if self._header is not None and self._content is not None:
                    self._header.update_idletasks()
                    self._content.update_idletasks()
                    natural_h_px = (
                        self._header.winfo_reqheight()
                        + self._content.winfo_reqheight()
                        + int(round(44 * scale))
                    )
            except Exception:
                natural_h_px = 0

            req_h_px = self.winfo_reqheight()
            min_h_px = int(round(290 * scale))
            card_h_px = max(req_h_px, natural_h_px, min_h_px)
            if rh > 280:
                card_h_px = min(card_h_px, max(240, rh - 48))
            card_h_logical = max(220, int(round(card_h_px / scale)))
            card_h_px = int(round(card_h_logical * scale))

            spotlight = self._get_spotlight_box(target_widget) if (rw > 1 and rh > 1) else None

            if rw > 320 and rh > 280:
                card_x, card_y = self._compute_card_position(rw, rh, card_w_px, card_h_px, spotlight)
                self.configure(width=card_w_logical, height=card_h_logical)
                try:
                    self.pack_propagate(False)
                except Exception:
                    pass
                # CTk.place() multiplies x/y by widget_scaling, so convert physical px -> logical px
                self.place(
                    x=int(round(card_x / scale)),
                    y=int(round(card_y / scale)),
                )
            else:
                card_x = max(0, (rw - card_w_px) // 2)
                card_y = max(0, (rh - card_h_px) // 2)
                self.configure(width=card_w_logical, height=card_h_logical)
                self.place(relx=0.5, rely=0.5, anchor="center")

            try:
                self.lift()
                self.update_idletasks()
                self._repaint_card_hierarchy()
            except Exception:
                pass

            # Read the ACTUAL placed physical rectangle so the scrim cutout matches pixel-for-pixel!
            try:
                actual_x = self.winfo_x()
                actual_y = self.winfo_y()
                actual_w = self.winfo_width() if self.winfo_width() > 1 else card_w_px
                actual_h = self.winfo_height() if self.winfo_height() > 1 else card_h_px
                card_rect = (actual_x, actual_y, actual_w, actual_h)
            except Exception:
                card_rect = (card_x, card_y, card_w_px, card_h_px)

            # Render dark fog scrim & spotlight after card is placed and painted
            if self._scrim_supported and self._scrim is not None and self._scrim_canvas is not None:
                self._render_scrim(rw, rh, rx, ry, spotlight, card_rect)
                flush_ui_rendering(self._scrim, self, self._host_root)
                self._repaint_card_hierarchy()
            else:
                self._render_fallback_panels(rw, rh, spotlight)
                try:
                    self.lift()
                except Exception:
                    pass
                flush_ui_rendering(self, self._host_root)
                self._repaint_card_hierarchy()
        finally:
            self._in_layout = False

    @staticmethod
    def _rounded_rect_points(x1: int, y1: int, x2: int, y2: int, r: int) -> List[int]:
        r = max(4, min(r, max(4, (x2 - x1) // 2), max(4, (y2 - y1) // 2)))
        return [
            x1 + r, y1,
            x2 - r, y1,
            x2, y1,
            x2, y1 + r,
            x2, y2 - r,
            x2, y2,
            x2 - r, y2,
            x1 + r, y2,
            x1, y2,
            x1, y2 - r,
            x1, y1 + r,
            x1, y1,
        ]

    def _render_scrim(
        self,
        rw: int,
        rh: int,
        rx: int,
        ry: int,
        spotlight: Optional[Tuple[int, int, int, int]],
        card_rect: Tuple[int, int, int, int],
    ) -> None:
        if self._scrim is None or self._scrim_canvas is None or rw <= 1 or rh <= 1:
            return
        try:
            canvas = self._scrim_canvas
            canvas.delete("all")
            canvas.create_rectangle(0, 0, rw, rh, fill=self.DIM_COLOR, outline="", tags="backdrop")

            if spotlight is not None:
                sx, sy, sw, sh = spotlight
                # Use crisp sharp rectangle (zero smooth-polygon magenta anti-aliasing fringe on Windows!)
                canvas.create_rectangle(
                    sx, sy, sx + sw, sy + sh,
                    fill=self.TRANSPARENT_KEY,
                    outline=self.SPOTLIGHT_RING_COLOR,
                    width=self.HIGHLIGHT_THICKNESS,
                    tags="spotlight",
                )

            cx, cy, cw, ch = card_rect
            # Exact pixel cutout + 1px padding so the tutorial card is 100% crisp and unobscured
            canvas.create_rectangle(
                max(0, cx - 1),
                max(0, cy - 1),
                min(rw, cx + cw + 1),
                min(rh, cy + ch + 1),
                fill=self.TRANSPARENT_KEY,
                outline="",
                tags="card_cutout",
            )

            self._scrim.geometry(f"{rw}x{rh}+{rx}+{ry}")
            if self._host_root.winfo_viewable():
                self._scrim.deiconify()
                self._scrim.lift()
            else:
                self._scrim.withdraw()
        except Exception:
            pass

    def _render_fallback_panels(
        self,
        rw: int,
        rh: int,
        spotlight: Optional[Tuple[int, int, int, int]],
    ) -> None:
        if rw <= 1 or rh <= 1 or not self._dim_panels:
            return
        try:
            top_dim, bottom_dim, left_dim, right_dim = self._dim_panels
            if spotlight is None:
                self._place_rect(top_dim, 0, 0, rw, rh)
                for p in (bottom_dim, left_dim, right_dim):
                    p.place_forget()
                for b in self._highlight_bars:
                    b.place_forget()
                top_dim.lift()
                return

            sx, sy, sw, sh = spotlight
            if sy > 0:
                self._place_rect(top_dim, 0, 0, rw, sy)
                top_dim.lift()
            else:
                top_dim.place_forget()

            if sy + sh < rh:
                self._place_rect(bottom_dim, 0, sy + sh, rw, rh - (sy + sh))
                bottom_dim.lift()
            else:
                bottom_dim.place_forget()

            if sx > 0:
                self._place_rect(left_dim, 0, sy, sx, sh)
                left_dim.lift()
            else:
                left_dim.place_forget()

            if sx + sw < rw:
                self._place_rect(right_dim, sx + sw, sy, rw - (sx + sw), sh)
                right_dim.lift()
            else:
                right_dim.place_forget()

            t = self.HIGHLIGHT_THICKNESS
            top_bar, bottom_bar, left_bar, right_bar = self._highlight_bars
            self._place_rect(top_bar, sx - t, sy - t, sw + 2 * t, t)
            self._place_rect(bottom_bar, sx - t, sy + sh, sw + 2 * t, t)
            self._place_rect(left_bar, sx - t, sy, t, sh)
            self._place_rect(right_bar, sx + sw, sy, t, sh)
            for bar in self._highlight_bars:
                bar.lift()
        except Exception:
            self._clear_highlight()

    @staticmethod
    def _rect_intersection_area(
        ax: int, ay: int, aw: int, ah: int,
        bx: int, by: int, bw: int, bh: int,
    ) -> int:
        ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
        iy = max(0, min(ay + ah, by + bh) - max(ay, by))
        return ix * iy

    def _get_spotlight_box(self, target_widget: Optional[Any]) -> Optional[Tuple[int, int, int, int]]:
        if target_widget is None:
            return None
        try:
            if not target_widget.winfo_exists():
                return None
            rx = self._host_root.winfo_rootx()
            ry = self._host_root.winfo_rooty()
            rw = self._host_root.winfo_width()
            rh = self._host_root.winfo_height()
            tx = target_widget.winfo_rootx() - rx
            ty = target_widget.winfo_rooty() - ry
            tw = target_widget.winfo_width()
            th = target_widget.winfo_height()
            if tw <= 1 or th <= 1:
                return None
            pad = self.SPOTLIGHT_PADDING
            sx = max(0, tx - pad)
            sy = max(0, ty - pad)
            sx2 = min(rw, tx + tw + pad)
            sy2 = min(rh, ty + th + pad)
            if sx2 <= sx or sy2 <= sy:
                return None
            return (sx, sy, sx2 - sx, sy2 - sy)
        except Exception:
            return None

    def _compute_card_position(
        self,
        rw: int,
        rh: int,
        card_w: int,
        card_h: int,
        spotlight: Optional[Tuple[int, int, int, int]],
    ) -> Tuple[int, int]:
        margin = 28
        max_x = max(0, rw - card_w - margin)
        max_y = max(0, rh - card_h - margin)
        home = (max_x, max_y)

        if spotlight is None:
            return home

        sx, sy, sw, sh = spotlight
        is_large_target = (sw > rw * 0.55 and sh > rh * 0.45)
        if is_large_target:
            return home

        if self._rect_intersection_area(home[0], home[1], card_w, card_h, sx, sy, sw, sh) == 0:
            return home

        top_right = (max_x, max(margin, min(76, max_y)))
        content_left_x = min(max_x, max(276, margin))
        bottom_left_content = (content_left_x, max_y)
        top_left_content = (content_left_x, max(margin, min(76, max_y)))

        for pt in (top_right, bottom_left_content, top_left_content):
            if self._rect_intersection_area(pt[0], pt[1], card_w, card_h, sx, sy, sw, sh) == 0:
                return pt

        return min(
            (home, top_right, bottom_left_content),
            key=lambda pt: self._rect_intersection_area(pt[0], pt[1], card_w, card_h, sx, sy, sw, sh),
        )

    def _place_card(self, target_widget: Optional[Any] = None) -> None:
        """Positions the floating tutorial card anchored next to the target widget."""
        self._layout_spotlight_and_card(target_widget)

    @staticmethod
    def _place_rect(widget: Any, x: int, y: int, w: int, h: int) -> None:
        scale = 1.0
        try:
            if hasattr(widget, "_get_widget_scaling"):
                s = float(widget._get_widget_scaling())
                if s > 0.1:
                    scale = s
        except Exception:
            scale = 1.0
        widget.configure(
            width=max(1, int(round(w / scale))),
            height=max(1, int(round(h / scale))),
        )
        widget.place(
            x=int(round(x / scale)),
            y=int(round(y / scale)),
        )

    def _highlight_widget(self, target_widget: Optional[Any]) -> None:
        """Updates spotlight backdrop and ring around target_widget without clearing first."""
        try:
            rw = self._host_root.winfo_width()
            rh = self._host_root.winfo_height()
            rx = self._host_root.winfo_rootx()
            ry = self._host_root.winfo_rooty()
            spotlight = self._get_spotlight_box(target_widget)
            if self._scrim_supported and self._scrim is not None and self._scrim_canvas is not None:
                card_w = self.winfo_width() if self.winfo_width() > 1 else self.CARD_WIDTH
                card_h = self.winfo_height() if self.winfo_height() > 1 else max(self.winfo_reqheight(), 280)
                self._render_scrim(rw, rh, rx, ry, spotlight, (self.winfo_x(), self.winfo_y(), card_w, card_h))
            else:
                self._render_fallback_panels(rw, rh, spotlight)
        except Exception:
            self._clear_highlight()

    def _clear_highlight(self) -> None:
        if self._scrim is not None:
            try:
                if self._scrim.winfo_exists():
                    self._scrim.withdraw()
            except Exception:
                pass
        for panel in self._dim_panels:
            try:
                panel.place_forget()
            except Exception:
                pass
        for bar in self._highlight_bars:
            try:
                bar.place_forget()
            except Exception:
                pass

    def hide(self) -> None:
        """Hides the overlay card, dimmed backdrop, and spotlight ring without destroying."""
        self._clear_highlight()
        try:
            self.place_forget()
        except Exception:
            pass

    def destroy_overlay(self) -> None:
        """Destroys dimmed backdrop, spotlight ring, and the overlay card."""
        for seq, bind_id in (
            ("<Configure>", self._configure_bind_id),
            ("<Map>", self._map_bind_id),
            ("<Unmap>", self._unmap_bind_id),
            ("<Escape>", self._escape_bind_id),
        ):
            if bind_id is not None:
                try:
                    self._host_root.unbind(seq, bind_id)
                except Exception:
                    pass
        self._configure_bind_id = None
        self._map_bind_id = None
        self._unmap_bind_id = None
        self._escape_bind_id = None

        if self._scrim is not None:
            try:
                if self._scrim.winfo_exists():
                    self._scrim.destroy()
            except Exception:
                pass
        self._scrim = None
        self._scrim_canvas = None

        for panel in self._dim_panels:
            try:
                panel.destroy()
            except Exception:
                pass
        self._dim_panels.clear()
        for bar in self._highlight_bars:
            try:
                bar.destroy()
            except Exception:
                pass
        self._highlight_bars.clear()
        try:
            if self.winfo_exists():
                self.destroy()
        except Exception:
            pass

    def _handle_backdrop_click(self, _event: Any = None) -> str:
        self._handle_next()
        return "break"

    def _handle_prev(self) -> None:
        if self._on_prev is not None:
            self._on_prev()

    def _handle_next(self) -> None:
        if self._is_last_step:
            if self._on_complete is not None:
                self._on_complete()
        elif self._on_next is not None:
            self._on_next()

    def _handle_skip(self) -> None:
        if self._on_skip is not None:
            self._on_skip()

    def _handle_dot_click(self, index: int) -> None:
        if self._on_jump is not None:
            self._on_jump(index)

    def _handle_jump_menu(self, selected: str) -> None:
        if self._on_jump is not None and selected in self._jump_labels:
            self._on_jump(self._jump_labels.index(selected))


class InteractiveTutorialManager:
    """
    Coordinates the multi-page Thai interactive tutorial:
    - Filters steps by visible pages, user role, and config flags.
    - Invokes navigate_callback(page_key) when switching pages.
    - Resolves target widgets for highlighting.
    - Persists completion/skip state into config when provided.
    """

    def __init__(
        self,
        root: Any,
        navigate_callback: Optional[Callable[[str], None]] = None,
        visible_pages: Optional[Iterable[str]] = None,
        user_role: str = "STAFF",
        config: Optional[Dict[str, Any]] = None,
        on_complete: Optional[Callable[[], None]] = None,
        on_skip: Optional[Callable[[], None]] = None,
        widget_resolver: Optional[Callable[[TutorialStep], Optional[Any]]] = None,
        steps: Optional[Iterable[TutorialStep]] = None,
        page_ready_callback: Optional[Callable[[], None]] = None,
    ):
        self.root = root
        self.navigate_callback = navigate_callback
        self.page_ready_callback = page_ready_callback
        self.visible_pages = list(visible_pages) if visible_pages is not None else None
        self.user_role = user_role or "STAFF"
        self.config = config
        self.on_complete = on_complete
        self.on_skip = on_skip
        self.widget_resolver = widget_resolver

        base_steps = list(steps) if steps is not None else list(TUTORIAL_STEPS)
        self.steps: List[TutorialStep] = self.filter_steps(
            steps=base_steps,
            visible_pages=self.visible_pages,
            user_role=self.user_role,
            config=self.config,
        )
        self.current_index: int = 0
        self.is_active: bool = False
        self.overlay: Optional[TutorialOverlay] = None
        self._last_page_key: Optional[str] = None
        self._step_generation: int = 0
        self._in_transition: bool = False
        self._queued_step_index: Optional[int] = None
        self._pending_after_ids: List[str] = []

    @staticmethod
    def filter_steps(
        steps: Iterable[TutorialStep],
        visible_pages: Optional[Iterable[str]] = None,
        user_role: str = "STAFF",
        config: Optional[Dict[str, Any]] = None,
    ) -> List[TutorialStep]:
        """Filters tutorial steps based on visible page keys, config, and user role."""
        visible_set = set(visible_pages) if visible_pages is not None else None
        role_upper = (user_role or "STAFF").upper()
        filtered: List[TutorialStep] = []

        for step in steps:
            if visible_set is not None and step.page_key not in visible_set:
                continue
            if (
                visible_set is None
                and isinstance(config, dict)
                and step.page_key == "registration"
                and not config.get("show_course_registration", False)
            ):
                continue
            if step.allowed_roles is not None:
                allowed = {r.upper() for r in step.allowed_roles}
                if role_upper not in allowed:
                    continue
            filtered.append(step)

        return filtered

    @property
    def total_steps(self) -> int:
        return len(self.steps)

    @property
    def current_step(self) -> Optional[TutorialStep]:
        if 0 <= self.current_index < len(self.steps):
            return self.steps[self.current_index]
        return None

    def start(self, start_index: int = 0) -> bool:
        """Starts the interactive tutorial at the given step index."""
        if not self.steps:
            return False

        if self.overlay is None:
            self.overlay = TutorialOverlay(
                root=self.root,
                on_prev=self.prev_step,
                on_next=self.next_step,
                on_skip=self.skip,
                on_complete=self.complete,
                on_jump=self.go_to_step,
            )

        self.is_active = True
        self._last_page_key = None
        clamped = max(0, min(start_index, len(self.steps) - 1))
        self.go_to_step(clamped)
        return True

    def _cancel_pending_timers(self) -> None:
        for job_id in list(self._pending_after_ids):
            try:
                if hasattr(self.root, "after_cancel"):
                    self.root.after_cancel(job_id)
            except Exception:
                pass
        self._pending_after_ids.clear()
        if self.overlay is not None:
            self.overlay._cancel_pending_jobs()

    def go_to_step(self, index: int) -> None:
        """Pre-loads the target page and layout completely before revealing the step."""
        if not self.steps:
            return
        if index < 0 or index >= len(self.steps):
            return

        self._cancel_pending_timers()
        self._step_generation += 1

        if self._in_transition:
            self._queued_step_index = index
            return

        self._in_transition = True
        try:
            next_idx: Optional[int] = index
            while next_idx is not None and self.is_active:
                self._queued_step_index = None
                self.current_index = next_idx
                step = self.steps[next_idx]
                gen = self._step_generation

                if self.navigate_callback is not None and step.page_key != self._last_page_key:
                    if self.overlay is not None:
                        self.overlay.begin_transition()
                    self.navigate_callback(step.page_key)
                    self._last_page_key = step.page_key
                    if self.page_ready_callback is not None:
                        try:
                            self.page_ready_callback()
                        except Exception:
                            pass
                    flush_ui_rendering(self.root)

                if not self.is_active or gen != self._step_generation:
                    if self._queued_step_index is not None:
                        next_idx = self._queued_step_index
                        continue
                    break

                target_widget = self._resolve_target_widget(step)
                flush_ui_rendering(self.root, target_widget)
                if self.overlay is not None and self.is_active:
                    self.overlay.show_step(
                        step=step,
                        index=self.current_index,
                        total=len(self.steps),
                        all_steps=self.steps,
                        target_widget=target_widget,
                    )

                next_idx = self._queued_step_index
        finally:
            self._in_transition = False
            self._queued_step_index = None

    def next_step(self) -> None:
        """Advances to the next step, or completes the tutorial on the last step."""
        if not self.steps:
            return
        if self.current_index >= len(self.steps) - 1:
            self.complete()
        else:
            self.go_to_step(self.current_index + 1)

    def prev_step(self) -> None:
        """Moves back to the previous step."""
        if self.current_index > 0:
            self.go_to_step(self.current_index - 1)

    def skip(self) -> None:
        """Closes the tutorial early, marks completion in config, and invokes on_skip."""
        self.stop()
        if isinstance(self.config, dict):
            self.config["tutorial_completed"] = True
        if self.on_skip is not None:
            self.on_skip()

    def complete(self) -> None:
        """Finishes the tutorial, marks completion in config, and invokes on_complete."""
        self.stop()
        if isinstance(self.config, dict):
            self.config["tutorial_completed"] = True
        if self.on_complete is not None:
            self.on_complete()

    def stop(self) -> None:
        """Tears down the overlay cleanly without triggering completion callbacks."""
        self.is_active = False
        self._step_generation += 1
        self._queued_step_index = None
        self._cancel_pending_timers()
        self._last_page_key = None
        if self.overlay is not None:
            self.overlay.destroy_overlay()
            self.overlay = None

    def _resolve_target_widget(self, step: TutorialStep) -> Optional[Any]:
        if self.widget_resolver is not None:
            try:
                return self.widget_resolver(step)
            except Exception:
                return None
        return None
