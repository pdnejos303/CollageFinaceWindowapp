#!/usr/bin/env python3
"""
capture_ui_and_receipt.py — Regenerates fig6_sample_receipt_output.png (using real
PdfReceiptExporter + ReceiptImageExporter with 2/2569 & clean receipt no 700605433)
and captures 6 crisp real UI screenshots (fig7–fig12) of the live running
CollegeFinanceGodApp using an isolated temporary SQLite database.

Uses Win32 PrintWindow (PW_RENDERFULLCONTENT) with DWM extended frame bounds so
captured windows are crisp, unoccluded, and free of stray desktop clutter.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageOps

# Ensure project root is importable
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Enable Per-Monitor V2 DPI awareness before Tk/CTk initializes
try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import customtkinter as ctk
from tkinter import messagebox as _mb

# Prevent any informational modal dialogs from blocking automated headless-style capture
_mb.showinfo = lambda *a, **kw: "ok"
_mb.showwarning = lambda *a, **kw: "ok"
_mb.askyesno = lambda *a, **kw: True

from core.config import load_config
from core.database import DatabaseManager
from core.models import UserSession
from core.receipt_gallery import ensure_receipt_image
from exporters.image_exporter import ReceiptImageExporter
from exporters.pdf_exporter import PdfReceiptExporter
from ui.login_window import LoginWindow
from ui.main_window import MainWindow

OUT_DIR = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# Win32 Pixel-Perfect Window Capture (PrintWindow + DWM Frame Bounds)
# ---------------------------------------------------------------------------
class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [
        ("bmiHeader", BITMAPINFOHEADER),
        ("bmiColors", wintypes.DWORD * 3),
    ]


def _get_top_level_hwnd(tk_win) -> int:
    user32 = ctypes.windll.user32
    hwnd = int(tk_win.winfo_id())
    # GA_ROOT = 2 ensures we capture the full decorated top-level window frame
    root_hwnd = user32.GetAncestor(hwnd, 2)
    return int(root_hwnd or hwnd)


def capture_tk_window(tk_win, out_path: Path, wait_s: float = 0.6) -> Image.Image:
    """Capture a live Tk/CTk top-level window cleanly via Win32 PrintWindow."""
    for _ in range(8):
        tk_win.update_idletasks()
        tk_win.update()
        time.sleep(wait_s / 8.0)

    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    dwmapi = ctypes.windll.dwmapi

    hwnd = _get_top_level_hwnd(tk_win)

    wr = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(wr))
    w = wr.right - wr.left
    h = wr.bottom - wr.top
    if w <= 0 or h <= 0:
        raise RuntimeError(f"Invalid window rect for hwnd={hwnd}: {w}x{h}")

    # Query DWM extended frame bounds to trim invisible Windows 11 drop-shadow margins
    er = wintypes.RECT()
    DWMWA_EXTENDED_FRAME_BOUNDS = 9
    has_dwm = (
        dwmapi.DwmGetWindowAttribute(
            hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(er), ctypes.sizeof(er)
        )
        == 0
    )

    hdc_win = user32.GetWindowDC(hwnd)
    hdc_mem = gdi32.CreateCompatibleDC(hdc_win)
    hbmp = gdi32.CreateCompatibleBitmap(hdc_win, w, h)
    old_obj = gdi32.SelectObject(hdc_mem, hbmp)

    PW_RENDERFULLCONTENT = 0x00000002
    ok = user32.PrintWindow(hwnd, hdc_mem, PW_RENDERFULLCONTENT)
    if not ok:
        user32.PrintWindow(hwnd, hdc_mem, 0)

    bmi = BITMAPINFO()
    bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.bmiHeader.biWidth = w
    bmi.bmiHeader.biHeight = -h  # top-down DIB
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = 0  # BI_RGB

    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(hdc_mem, hbmp, 0, h, buf, ctypes.byref(bmi), 0)

    gdi32.SelectObject(hdc_mem, old_obj)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(hdc_mem)
    user32.ReleaseDC(hwnd, hdc_win)

    img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")

    if has_dwm:
        crop_l = max(0, er.left - wr.left)
        crop_t = max(0, er.top - wr.top)
        crop_r = min(w, er.right - wr.left)
        crop_b = min(h, er.bottom - wr.top)
        if (crop_r - crop_l) > 200 and (crop_b - crop_t) > 200:
            img = img.crop((crop_l, crop_t, crop_r, crop_b))

    img.save(out_path, format="PNG", dpi=(150, 150), optimize=True)
    return img


# ---------------------------------------------------------------------------
# Demo Database Seeding (Term 2/2569, Realistic Thai Students + Receipts)
# ---------------------------------------------------------------------------
def seed_demo_data(db: DatabaseManager, cfg: Dict[str, Any], gallery_dir: Path) -> List[Dict[str, Any]]:
    term = "2/2569"
    # Clean any default seeded sample rows in our isolated temporary DB for crisp deterministic screenshots
    with db._connect() as conn:
        conn.execute("DELETE FROM receipt_items")
        conn.execute("DELETE FROM receipts")
        conn.execute("DELETE FROM student_enrollments")
        conn.execute("DELETE FROM students")
        conn.commit()
    db.switch_active_term(term, create_if_missing=True, actor="admin", role="ADMIN")

    demo_students = [
        ("692020101", "นายธนภัทร ศรีสุพรรณ", "1729900481205", "ปวช.1", "ปวช.1/1", "บริหารธุรกิจ / พาณิชยกรรม", "การบัญชี", 1, "ปกติ (Regular)", 20, 1130.0, "081-234-5601"),
        ("692020102", "นางสาวพิชญาภา วงศ์สุวรรณ", "1729900523918", "ปวช.1", "ปวช.1/1", "บริหารธุรกิจ / พาณิชยกรรม", "การบัญชี", 1, "ปกติ (Regular)", 20, 1130.0, "081-234-5602"),
        ("692020103", "นายกิตติภพ เจริญสุข", "1729900614822", "ปวช.2", "ปวช.2/1", "บริหารธุรกิจ / พาณิชยกรรม", "เทคโนโลยีธุรกิจดิจิทัล", 2, "ปกติ (Regular)", 21, 1480.0, "082-345-6703"),
        ("692020104", "นางสาวณัฐณิชา รัตนโชติ", "1729900739104", "ปวช.2", "ปวช.2/1", "บริหารธุรกิจ / พาณิชยกรรม", "เทคโนโลยีธุรกิจดิจิทัล", 2, "เรียนฟรี 15 ปี", 21, 1480.0, "082-345-6704"),
        ("693020401", "นายปณิธาน พงษ์พิพัฒน์", "1720100845219", "ปวส.1", "ปวส.1/1", "บริหารธุรกิจ / พาณิชยกรรม", "เทคโนโลยีธุรกิจดิจิทัล", 1, "ปกติ (Regular)", 22, 3450.0, "083-456-7805"),
        ("693020402", "นางสาวกัญญารัตน์ อินทรักษ์", "1720100956327", "ปวส.1", "ปวส.1/1", "บริหารธุรกิจ / พาณิชยกรรม", "การบัญชี", 1, "ปกติ (Regular)", 22, 3450.0, "083-456-7806"),
        ("693020403", "นายวรเมธ สุขสวัสดิ์", "1720101067435", "ปวส.2", "ปวส.2/1", "บริหารธุรกิจ / พาณิชยกรรม", "การตลาด", 2, "ปกติ (Regular)", 20, 3250.0, "084-567-8907"),
        ("693020404", "นางสาวชนัญชิดา ทองคำ", "1720101178543", "ปวส.2", "ปวส.2/1", "คหกรรม", "การโรงแรม", 2, "ปกติ (Regular)", 20, 3650.0, "084-567-8908"),
        ("693020405", "นายภควัต มณีรัตน์", "1720101289651", "ปวส.1", "ปวส.1/2", "บริหารธุรกิจ / พาณิชยกรรม", "เทคโนโลยีธุรกิจดิจิทัล", 1, "กยศ. (SLF)", 22, 3450.0, "085-678-9009"),
        ("693020406", "นางสาวสุพัตรา บุญมา", "1720101390769", "ปวช.3", "ปวช.3/1", "ศิลปกรรม", "ดิจิทัลกราฟิก", 3, "ปกติ (Regular)", 20, 1650.0, "086-789-0110"),
    ]

    for (code, name, cid, edu, cg, fac, maj, yr, sch, cr, fee, phone) in demo_students:
        db.add_student(
            student_code=code,
            full_name=name,
            citizen_id=cid,
            faculty=fac,
            major=maj,
            year_level=yr,
            scholarship_type=sch,
            total_fee=fee,
            phone=phone,
            actor="admin",
            role="ADMIN",
            education_level=edu,
            class_group=cg,
            registered_credits=cr,
        )

    # Issue 8 realistic receipts (700605433 .. 700605440) dated 25/11/2569 (2026-11-25)
    receipt_specs = [
        (0, "700605433", "2026-11-25", "เงินสด (Cash)", [
            {"fee_code": "ENV-01", "item_name": "ค่ารักษาสภาพแวดล้อม", "quantity": 1, "unit_price": 330.0, "discount": 0.0},
            {"fee_code": "NET-01", "item_name": "ค่าใช้บริการอินเทอร์เน็ต", "quantity": 1, "unit_price": 300.0, "discount": 0.0},
            {"fee_code": "TCH-01", "item_name": "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", "quantity": 1, "unit_price": 500.0, "discount": 0.0},
        ]),
        (1, "700605434", "2026-11-25", "โอนผ่านธนาคาร (Bank Transfer)", [
            {"fee_code": "ENV-01", "item_name": "ค่ารักษาสภาพแวดล้อม", "quantity": 1, "unit_price": 330.0, "discount": 0.0},
            {"fee_code": "NET-01", "item_name": "ค่าใช้บริการอินเทอร์เน็ต", "quantity": 1, "unit_price": 300.0, "discount": 0.0},
            {"fee_code": "TCH-01", "item_name": "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", "quantity": 1, "unit_price": 500.0, "discount": 0.0},
        ]),
        (2, "700605435", "2026-11-25", "โอนผ่านธนาคาร (Bank Transfer)", [
            {"fee_code": "ENV-01", "item_name": "ค่ารักษาสภาพแวดล้อม", "quantity": 1, "unit_price": 330.0, "discount": 0.0},
            {"fee_code": "NET-01", "item_name": "ค่าใช้บริการอินเทอร์เน็ต", "quantity": 1, "unit_price": 300.0, "discount": 0.0},
            {"fee_code": "COM-01", "item_name": "ค่าบริการห้องปฏิบัติการคอมพิวเตอร์", "quantity": 1, "unit_price": 350.0, "discount": 0.0},
            {"fee_code": "TCH-01", "item_name": "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", "quantity": 1, "unit_price": 500.0, "discount": 0.0},
        ]),
        (4, "700605436", "2026-11-25", "โอนผ่านธนาคาร (Bank Transfer)", [
            {"fee_code": "PVS-01", "item_name": "ค่าบำรุงการศึกษา (ระดับ ปวส.)", "quantity": 1, "unit_price": 1200.0, "discount": 0.0},
            {"fee_code": "PVS-02", "item_name": "ค่าหน่วยกิตการลงทะเบียนเรียน", "quantity": 22, "unit_price": 50.0, "discount": 0.0},
            {"fee_code": "ENV-01", "item_name": "ค่ารักษาสภาพแวดล้อมและอินเทอร์เน็ต", "quantity": 1, "unit_price": 650.0, "discount": 0.0},
            {"fee_code": "TCH-01", "item_name": "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", "quantity": 1, "unit_price": 500.0, "discount": 0.0},
        ]),
        (5, "700605437", "2026-11-25", "เงินสด (Cash)", [
            {"fee_code": "PVS-01", "item_name": "ค่าบำรุงการศึกษา (ระดับ ปวส.)", "quantity": 1, "unit_price": 1200.0, "discount": 0.0},
            {"fee_code": "PVS-02", "item_name": "ค่าหน่วยกิตการลงทะเบียนเรียน", "quantity": 22, "unit_price": 50.0, "discount": 0.0},
            {"fee_code": "ENV-01", "item_name": "ค่ารักษาสภาพแวดล้อมและอินเทอร์เน็ต", "quantity": 1, "unit_price": 650.0, "discount": 0.0},
            {"fee_code": "TCH-01", "item_name": "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", "quantity": 1, "unit_price": 500.0, "discount": 0.0},
        ]),
        (6, "700605438", "2026-11-25", "เงินสด (Cash)", [
            {"fee_code": "PVS-01", "item_name": "ค่าบำรุงการศึกษา (ระดับ ปวส.)", "quantity": 1, "unit_price": 1200.0, "discount": 0.0},
            {"fee_code": "PVS-02", "item_name": "ค่าหน่วยกิตการลงทะเบียนเรียน", "quantity": 20, "unit_price": 50.0, "discount": 0.0},
            {"fee_code": "ENV-01", "item_name": "ค่ารักษาสภาพแวดล้อมและอินเทอร์เน็ต", "quantity": 1, "unit_price": 550.0, "discount": 0.0},
            {"fee_code": "TCH-01", "item_name": "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", "quantity": 1, "unit_price": 500.0, "discount": 0.0},
        ]),
        (7, "700605439", "2026-11-25", "โอนผ่านธนาคาร (Bank Transfer)", [
            {"fee_code": "PVS-01", "item_name": "ค่าบำรุงการศึกษา (ระดับ ปวส.)", "quantity": 1, "unit_price": 1200.0, "discount": 0.0},
            {"fee_code": "PVS-02", "item_name": "ค่าหน่วยกิตการลงทะเบียนเรียน", "quantity": 20, "unit_price": 50.0, "discount": 0.0},
            {"fee_code": "LAB-02", "item_name": "ค่าวัสดุฝึกปฏิบัติการโรงแรม", "quantity": 1, "unit_price": 950.0, "discount": 0.0},
            {"fee_code": "TCH-01", "item_name": "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", "quantity": 1, "unit_price": 500.0, "discount": 0.0},
        ]),
        (9, "700605440", "2026-11-25", "เงินสด (Cash)", [
            {"fee_code": "ENV-01", "item_name": "ค่ารักษาสภาพแวดล้อม", "quantity": 1, "unit_price": 330.0, "discount": 0.0},
            {"fee_code": "NET-01", "item_name": "ค่าใช้บริการอินเทอร์เน็ต", "quantity": 1, "unit_price": 300.0, "discount": 0.0},
            {"fee_code": "LAB-03", "item_name": "ค่าวัสดุฝึกดิจิทัลกราฟิก", "quantity": 1, "unit_price": 520.0, "discount": 0.0},
            {"fee_code": "TCH-01", "item_name": "ค่าจ้างครูหรือผู้ที่มีความเชี่ยวชาญในสาขาเฉพาะ", "quantity": 1, "unit_price": 500.0, "discount": 0.0},
        ]),
    ]

    issued_receipts: List[Dict[str, Any]] = []
    for stu_idx, rno, rdate, pay_method, items in receipt_specs:
        s = demo_students[stu_idx]
        db.issue_flexible_receipt(
            student_code=s[0],
            line_items=items,
            payment_method=pay_method,
            actor="admin",
            cashier_name="นางสาวสุภาวดี การเงินดี",
            role="ADMIN",
            term_code=term,
            book_no="7006",
            receipt_no_override=rno,
            receipt_date_override=rdate,
            cashier_position="ครู",
        )
        full_rec = db.get_receipt_by_no(rno)
        if full_rec:
            issued_receipts.append(full_rec)

    # Soft-void 1 receipt (700605438) to demonstrate Soft-Void + balance reversal + audit trail
    db.void_receipt(
        receipt_no="700605438",
        reason="พิมพ์รายการค่าธรรมเนียมผิดหมวดหมู่ — ออกใบเสร็จใหม่แทน",
        actor="admin",
        role="ADMIN",
    )

    # Generate real PNG receipt images into temp gallery_dir for all 8 receipts
    for rno in [spec[1] for spec in receipt_specs]:
        rec = db.get_receipt_by_no(rno)
        if rec:
            out_png = gallery_dir / f"Receipt_{rno}_{rec.get('student_code', '')}.png"
            ReceiptImageExporter(
                save_path=str(out_png),
                college_name=cfg.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี"),
            ).export(rec, metadata=cfg)

    return issued_receipts


# ---------------------------------------------------------------------------
# Main Capture Flow
# ---------------------------------------------------------------------------
def main() -> None:
    with tempfile.TemporaryDirectory(prefix="spvc_capture_", ignore_cleanup_errors=True) as td:
        tdp = Path(td)
        db_path = tdp / "demo_finance.db"
        gallery_dir = tdp / "gallery_receipts"
        gallery_dir.mkdir(parents=True, exist_ok=True)

        cfg = load_config()
        cfg["fiscal_year"] = "2569"
        cfg["current_semester"] = "2/2569"
        cfg["receipt_book_no"] = "7006"
        cfg["receipt_prefix"] = ""
        cfg["receipt_no_start"] = "700605433"
        cfg["receipt_no_end"] = "700999999"
        cfg["bill_template_style"] = "CLASSIC"
        cfg["default_export_folder"] = str(gallery_dir)
        cfg["tutorial_completed"] = True
        cfg["show_course_registration"] = True

        db = DatabaseManager(db_path=str(db_path))
        issued = seed_demo_data(db, cfg, gallery_dir)

        # -------------------------------------------------------------------
        # FIG 6: Real Official Receipt Output (700605433, Term 2/2569, 25/11/2569)
        # Verify BOTH real PdfReceiptExporter AND ReceiptImageExporter!
        # -------------------------------------------------------------------
        rec_sample = db.get_receipt_by_no("700605433")
        assert rec_sample is not None, "Sample receipt 700605433 not found"

        pdf_out = tdp / "Receipt_700605433_2569.pdf"
        PdfReceiptExporter(
            save_path=str(pdf_out),
            college_name=cfg["college_name"],
        ).export(rec_sample, metadata=cfg)
        assert pdf_out.exists() and pdf_out.stat().st_size > 10_000, "PDF exporter failed"

        raw_png = tdp / "fig6_raw.png"
        ReceiptImageExporter(
            save_path=str(raw_png),
            college_name=cfg["college_name"],
        ).export(rec_sample, metadata=cfg)
        # Add clean crisp 3px corporate navy border around A4 white paper so edges are distinct in Word
        with Image.open(raw_png) as im6:
            framed6 = ImageOps.expand(im6.convert("RGB"), border=3, fill="#1E3A5F")
            fig6_path = OUT_DIR / "fig6_sample_receipt_output.png"
            framed6.save(fig6_path, format="PNG", dpi=(150, 150), optimize=True)
            print(f"[OK] fig6: {fig6_path.name} ({framed6.size[0]}x{framed6.size[1]} px, PDF={pdf_out.stat().st_size:,} B)")

        # -------------------------------------------------------------------
        # FIG 7: Real Live Login Window (3-role quick switch incl. auditor)
        # -------------------------------------------------------------------
        ctk.set_appearance_mode("Light")
        ctk.set_default_color_theme("blue")

        login_root = ctk.CTk()
        login_win = LoginWindow(db, cfg["college_name"], root=login_root)

        def _capture_login():
            try:
                im7 = capture_tk_window(login_root, OUT_DIR / "fig7_ui_login.png", wait_s=0.6)
                print(f"[OK] fig7: fig7_ui_login.png ({im7.size[0]}x{im7.size[1]} px)")
            finally:
                login_root.quit()

        login_root.after(450, _capture_login)
        login_win.show()
        try:
            login_root.destroy()
        except Exception:
            pass

        # -------------------------------------------------------------------
        # FIGS 8–12: Real Live MainWindow across 5 core views
        # -------------------------------------------------------------------
        admin_row = db.authenticate("admin", "admin123")
        assert admin_row is not None
        session = UserSession(
            user_id=admin_row["id"],
            username=admin_row["username"],
            full_name=admin_row["full_name"],
            role=admin_row["role"],
            department=admin_row["department"],
        )

        # Verify auditor login actually works too (sanity check!)
        assert db.authenticate("auditor", "audit123") is not None, "auditor account login failed!"

        main_root = ctk.CTk()
        mw = MainWindow(db=db, session=session, config=cfg, root=main_root)

        def _run_captures():
            try:
                # Set generous crisp HD desktop size so every button & column fits unclipped
                main_root.geometry("1460x860+20+20")
                main_root.update_idletasks()
                main_root.update()

                # FIG 8: Executive Dashboard KPI
                mw.switch_tab("dashboard")
                if hasattr(mw.current_view, "refresh_data"):
                    mw.current_view.refresh_data()
                im8 = capture_tk_window(main_root, OUT_DIR / "fig8_ui_dashboard.png", wait_s=0.7)
                print(f"[OK] fig8: fig8_ui_dashboard.png ({im8.size[0]}x{im8.size[1]} px)", flush=True)

                # FIG 9: Three-Mode Smart Receipt POS (with realistic selected student & ฿1,130 preset!)
                mw.switch_tab("pos")
                pos = mw.current_view
                try:
                    if hasattr(pos, "refresh_data"):
                        pos.refresh_data()
                    if hasattr(pos, "on_select_student"):
                        pos.on_select_student("692020101 — นายธนภัทร ศรีสุพรรณ (ปวช.1/1)")
                    elif hasattr(pos, "_lookup_student_by_code_entry"):
                        pos.ent_stu_code.delete(0, "end")
                        pos.ent_stu_code.insert(0, "692020101")
                        pos._lookup_student_by_code_entry()
                    from ui.view_helpers import get_default_vc_fee_preset
                    if hasattr(pos, "cart_items") and hasattr(pos, "refresh_cart_ui"):
                        pos.cart_items = get_default_vc_fee_preset()
                        pos.refresh_cart_ui()
                except Exception as exc:
                    print(f"[WARN] POS pre-fill helper skipped: {exc}", flush=True)
                im9 = capture_tk_window(main_root, OUT_DIR / "fig9_ui_pos.png", wait_s=0.7)
                print(f"[OK] fig9: fig9_ui_pos.png ({im9.size[0]}x{im9.size[1]} px)", flush=True)

                # FIG 10: Students View with live PDPA Citizen-ID Masking!
                mw.switch_tab("students")
                if hasattr(mw.current_view, "refresh_data"):
                    mw.current_view.refresh_data()
                im10 = capture_tk_window(main_root, OUT_DIR / "fig10_ui_students_pdpa.png", wait_s=0.7)
                print(f"[OK] fig10: fig10_ui_students_pdpa.png ({im10.size[0]}x{im10.size[1]} px)", flush=True)

                # FIG 11: Receipt Register + RBAC Soft-Void + SHA-256 Hash Chain Audit Status
                mw.switch_tab("receipts")
                reg = mw.current_view
                try:
                    if hasattr(reg, "date_filter_var"):
                        reg.date_filter_var.set("ทั้งหมด")
                    if hasattr(reg, "refresh_data"):
                        reg.refresh_data()
                    ok_chain, cnt_chain, msg_chain = db.verify_audit_integrity()
                    print(f"[INFO] Audit Hash Chain Check: ok={ok_chain}, count={cnt_chain} ({msg_chain})", flush=True)
                except Exception as exc:
                    print(f"[WARN] Register setup skipped: {exc}", flush=True)
                im11 = capture_tk_window(main_root, OUT_DIR / "fig11_ui_register_audit.png", wait_s=0.7)
                print(f"[OK] fig11: fig11_ui_register_audit.png ({im11.size[0]}x{im11.size[1]} px)", flush=True)

                # FIG 12: In-App Receipt Gallery with loaded thumbnails & live preview of 700605433
                mw.switch_tab("gallery")
                gal = mw.current_view
                try:
                    if hasattr(gal, "refresh_gallery"):
                        gal.refresh_gallery()
                    elif hasattr(gal, "refresh_data"):
                        gal.refresh_data()
                    for _ in range(10):
                        main_root.update_idletasks()
                        main_root.update()
                        time.sleep(0.06)
                    if hasattr(gal, "filtered_records") and gal.filtered_records:
                        target_rec = next(
                            (r for r in gal.filtered_records if r.receipt_no == "700605433"),
                            gal.filtered_records[0],
                        )
                        if hasattr(gal, "select_record"):
                            gal.select_record(target_rec)
                            for _ in range(8):
                                main_root.update_idletasks()
                                main_root.update()
                                time.sleep(0.06)
                    # Mask temp capture folder path in screenshot with clean institutional path
                    if hasattr(gal, "lbl_folder_path"):
                        gal.lbl_folder_path.configure(text=r"C:\SPVC_SmartReceipt\Receipts_2569")
                except Exception as exc:
                    print(f"[WARN] Gallery preview setup skipped: {exc}", flush=True)
                im12 = capture_tk_window(main_root, OUT_DIR / "fig12_ui_gallery.png", wait_s=0.7)
                print(f"[OK] fig12: fig12_ui_gallery.png ({im12.size[0]}x{im12.size[1]} px)", flush=True)
            finally:
                mw._closed = True
                os._exit(0)

        main_root.after(600, _run_captures)
        mw.show()
        try:
            main_root.destroy()
        except Exception:
            pass
    os._exit(0)


if __name__ == "__main__":
    main()
