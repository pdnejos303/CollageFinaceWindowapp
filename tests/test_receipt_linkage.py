"""
End-to-end automated tests verifying full linkage between Receipt History (ประวัติใบเสร็จ),
Receipt Gallery (คลังภาพใบเสร็จ), POS / Batch issuance, Reprint, and Void flows.
"""

import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

tcl_dir = os.path.join(os.path.dirname(sys.executable), "tcl")
if os.path.exists(tcl_dir):
    tcl_lib = os.path.join(tcl_dir, "tcl8.6").replace("\\", "/")
    tk_lib = os.path.join(tcl_dir, "tk8.6").replace("\\", "/")
    if os.path.exists(tcl_lib):
        os.environ["TCL_LIBRARY"] = tcl_lib
    if os.path.exists(tk_lib):
        os.environ["TK_LIBRARY"] = tk_lib

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import customtkinter as ctk
from PIL import Image

from core.database import DatabaseManager
from core.models import UserSession
from core.receipt_gallery import (
    ensure_receipt_image,
    find_best_receipt_image,
    scan_receipt_images,
)

try:
    from test_ui_suite import BaseUITestCase
except ImportError:
    from tests.test_ui_suite import BaseUITestCase

from ui.batch_class_view import BatchClassReceiptView
from ui.main_window import MainWindow
from ui.receipt_gallery_view import ReceiptGalleryView
from ui.views import ReceiptRegisterView, SmartReceiptPOSView


def _make_wired_main_window(root, db, session, config) -> MainWindow:
    main = MainWindow(db, session, config)
    main.root = root
    main.nav_buttons = {
        k: ctk.CTkButton(root, text=full) for k, full in main.nav_items_config
    }
    main.content_area = ctk.CTkFrame(root)
    main.content_area.pack(fill="both", expand=True)
    return main


class TestReceiptHistoryGalleryLinkage(BaseUITestCase):
    """End-to-end tests for bidirectional History <-> Gallery linking, filters, pagination, and sync."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.gallery_dir = os.path.join(self.temp_dir, "gallery")
        os.makedirs(self.gallery_dir, exist_ok=True)
        self.db_path = os.path.join(self.temp_dir, "test_linkage.db")
        self.db = DatabaseManager(self.db_path)
        self.session = UserSession(1, "admin", "ผู้ดูแลระบบ", "ADMIN", "การเงิน")
        self.config = {
            "college_name": "วิทยาลัยอาชีวศึกษาสุพรรณบุรี",
            "receipt_book_no": "7006",
            "current_semester": "1/2569",
            "receipt_prefix": "",
            "receipt_no_start": "700605400",
            "receipt_no_end": "700699999",
            "default_export_folder": self.gallery_dir,
            "bill_template_style": "CLASSIC",
            "auto_backup_on_exit": False,
        }

    def tearDown(self):
        super().tearDown()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _insert_receipt(
        self,
        receipt_no: str,
        student_name: str = "นาย สมชาย ใจดี",
        student_code: str = "692090101",
        class_group: str = "ปวช.1/1",
        education_level: str = "ปวช.1",
        receipt_date: str = "2026-11-20",
        net_total: float = 1500.0,
        status: str = "ISSUED",
        void_reason: str = "",
    ) -> int:
        with self.db._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO receipts (
                    receipt_no, receipt_date, student_code, snapshot_student_name,
                    snapshot_education_level, snapshot_class_group,
                    net_total_amount, status, void_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    receipt_no,
                    receipt_date,
                    student_code,
                    student_name,
                    education_level,
                    class_group,
                    net_total,
                    status,
                    void_reason,
                ),
            )
            rcp_id = int(cur.lastrowid)
            conn.execute(
                """
                INSERT INTO receipt_items (receipt_id, line_no, item_name, quantity, unit_price, discount, line_total)
                VALUES (?, 1, 'ค่าลงทะเบียนเรียน', 1, ?, 0.0, ?)
                """,
                (rcp_id, net_total, net_total),
            )
            conn.commit()
        if hasattr(self.db, "_data_version"):
            self.db._data_version += 1
        return rcp_id

    def test_backwards_compatible_view_constructors(self):
        """Views must remain instantiable without the new optional linkage callbacks."""
        v_reg = ReceiptRegisterView(self.root, db=self.db, session=self.session, config=self.config)
        v_gal = ReceiptGalleryView(self.root, db=self.db, session=self.session, config=self.config)
        v_pos = SmartReceiptPOSView(self.root, db=self.db, session=self.session, config=self.config, webhook=None)
        v_bat = BatchClassReceiptView(self.root, db=self.db, session=self.session, config=self.config)
        for v in (v_reg, v_gal, v_pos, v_bat):
            self.assertIsNotNone(v)
            v.destroy()

    def test_history_to_gallery_auto_generates_missing_image_and_roundtrips_back(self):
        """Clicking a receipt without a PNG auto-generates it, focuses preview, and jumps back to History."""
        self._insert_receipt(
            "69/0001",
            student_name="นางสาว กนกวรรณ ทดสอบ",
            class_group="ปวช.2/1",
            education_level="ปวช.2",
            receipt_date="2026-10-15",
            net_total=2300.0,
        )
        self._insert_receipt(
            "69/0002",
            student_name="นาย สมศักดิ์ ทดสอบ",
            class_group="ปวส.1/1",
            education_level="ปวส.1",
            receipt_date="2026-11-22",
            net_total=1800.0,
        )

        main = _make_wired_main_window(self.root, self.db, self.session, self.config)

        with patch("ui.receipt_gallery_view.show_toast"), patch("ui.views.show_toast"):
            main.switch_tab("receipts")
            reg_view: ReceiptRegisterView = main.current_view
            self.assertIsInstance(reg_view, ReceiptRegisterView)

            # Initially 69/0001 has no image -> gallery status cell shows 📄 เปิดดูภาพ
            self.assertNotIn("69/0001", reg_view._linked_image_map)
            items = reg_view.table.tree.get_children("")
            row_69_0001 = next(
                iid for iid in items if str(reg_view.table.tree.item(iid)["values"][0]) == "69/0001"
            )
            self.assertIn("เปิดดูภาพ", str(reg_view.table.tree.item(row_69_0001)["values"][8]))

            # Select 69/0001 and open in gallery -> switches to gallery, auto-generates PNG, loads preview
            reg_view.table.tree.selection_set(row_69_0001)
            reg_view.on_select_row()
            ok = reg_view.open_selected_in_gallery()
            self.assertTrue(ok)
            self.assertEqual(main.current_tab_key, "gallery")

            gal_view: ReceiptGalleryView = main.current_view
            self.assertIsInstance(gal_view, ReceiptGalleryView)
            self.assertIsNotNone(gal_view.selected_record)
            self.assertEqual(gal_view.selected_record.receipt_no, "69/0001")
            self.assertTrue(gal_view.selected_record.is_linked)
            self.assertTrue(os.path.isfile(gal_view.selected_record.file_path))
            self.assertIsNotNone(gal_view._preview_pil)
            self.assertIsNotNone(gal_view._preview_photo)
            self.assertEqual(gal_view.btn_open_in_history.cget("state"), "normal")

            # Jump back from Gallery -> History; also verify status cell updated to 🖼️ มีภาพ • ดู
            reg_view.switch_subtab("audit")
            reg_view.ent_search.insert(0, "NON_MATCHING_FILTER_XYZ")
            reg_view.status_var.set("สถานะ: ยกเลิกแล้ว")
            reg_view._on_preset_click("TODAY")

            jumped = gal_view.open_selected_in_history()
            self.assertTrue(jumped)
            self.assertEqual(main.current_tab_key, "receipts")
            self.assertEqual(reg_view.active_subtab, "receipts")

            selected = reg_view.table.get_all_selected_values()
            self.assertEqual(len(selected), 1)
            self.assertEqual(selected[0][0], "69/0001")
            self.assertEqual(reg_view.ent_void_no.get().strip(), "69/0001")
            self.assertIn("มีภาพ", selected[0][8])

    def test_gallery_focus_receipt_filter_reset_subfolder_and_pagination_jump(self):
        """focus_receipt resets blocking filters, enables recursive for subfolders, jumps to page 2 & flushes cards."""
        self._insert_receipt(
            "7006-0001",
            student_name="เป้าหมาย หน้าสอง",
            class_group="ปวส.2/9",
            education_level="ปวส.2",
            receipt_date="2026-10-01",
            net_total=999.0,
        )

        # Create 45 dummy images with newer mtimes + 1 target image in a subfolder with oldest mtime
        # so the target lands on Page 2 (index 45 >= PAGE_SIZE 40) and past CARD_BATCH_SIZE if tested.
        target_path = os.path.join(self.gallery_dir, "archive_sub", "Receipt_7006-0001_Target.png")
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        Image.new("RGB", (120, 160), color=(255, 250, 240)).save(target_path)
        os.utime(target_path, (1000.0, 1000.0))

        for i in range(45):
            p = os.path.join(self.gallery_dir, f"Receipt_8800{i:04d}_Filler.png")
            Image.new("RGB", (80, 100), color=(240, 240, 255)).save(p)
            ts = 2000.0 + i
            os.utime(p, (ts, ts))

        # Also add an unlinked image to verify btn_open_in_history stays disabled for unlinked files
        unlinked_path = os.path.join(self.gallery_dir, "random_scan.png")
        Image.new("RGB", (80, 100), color=(230, 230, 230)).save(unlinked_path)
        os.utime(unlinked_path, (3000.0, 3000.0))

        main = _make_wired_main_window(self.root, self.db, self.session, self.config)
        with patch("ui.receipt_gallery_view.show_toast"):
            main.switch_tab("gallery")
            gal: ReceiptGalleryView = main.current_view

            # Check unlinked image disables history jump
            unlinked_rec = next(r for r in gal.all_records if r.filename == "random_scan.png")
            gal.select_record(unlinked_rec)
            self.assertFalse(unlinked_rec.is_linked)
            self.assertEqual(gal.btn_open_in_history.cget("state"), "disabled")
            self.assertFalse(gal.open_selected_in_history())

            # Apply blocking filters AND turn OFF recursive_var
            gal.recursive_var.set(False)
            gal.search_var.set("NOTHING_MATCHES_THIS")
            gal.date_var.set("1999-01-01")
            gal.apply_filters()
            self.assertEqual(len(gal.filtered_records), 0)

            # Deep-link to 7006/0001 (normalized variant of 7006-0001)
            ok = main.open_receipt_in_gallery("7006/0001", auto_generate=False)
            self.assertTrue(ok)
            self.assertTrue(gal.recursive_var.get())
            self.assertEqual(gal.search_var.get(), "")
            self.assertEqual(gal.date_var.get(), "")
            self.assertEqual(gal._current_page, 2)
            self.assertIsNotNone(gal.selected_record)
            self.assertEqual(os.path.realpath(gal.selected_record.file_path), os.path.realpath(target_path))
            self.assertIn(gal.selected_record.file_path, gal._card_frames)
            self.assertIsNotNone(gal._preview_pil)
            self.assertEqual(gal.btn_open_in_history.cget("state"), "normal")

            # Missing receipt returns False cleanly
            self.assertFalse(main.open_receipt_in_gallery("NON_EXISTENT_999999", auto_generate=True))

    def test_gallery_focus_flushes_cards_past_card_batch_size(self):
        """Target at index 25 on Page 1 (past CARD_BATCH_SIZE=12) must exist in _card_frames immediately."""
        self._insert_receipt("7006-0026", student_name="เป้าหมาย การ์ดที่26")
        target_path = os.path.join(self.gallery_dir, "Receipt_7006-0026_Card26.png")
        Image.new("RGB", (100, 120), color=(255, 255, 255)).save(target_path)
        os.utime(target_path, (1000.0, 1000.0))

        for i in range(25):
            p = os.path.join(self.gallery_dir, f"Receipt_9100{i:04d}.png")
            Image.new("RGB", (60, 80), color=(245, 245, 245)).save(p)
            os.utime(p, (2000.0 + i, 2000.0 + i))

        gal = ReceiptGalleryView(self.root, db=self.db, session=self.session, config=self.config)
        gal.pack()
        with patch("ui.receipt_gallery_view.show_toast"):
            ok = gal.focus_receipt("7006-0026", auto_generate=False)
        self.assertTrue(ok)
        self.assertEqual(gal._current_page, 1)
        self.assertIn(os.path.realpath(target_path), {os.path.realpath(k) for k in gal._card_frames})

    def test_history_focus_receipt_pagination_and_normalized_match(self):
        """ReceiptRegisterView.focus_receipt jumps to exact page (>page_size) and matches normalized receipt_no."""
        # Insert 105 receipts (default page_size is 100 -> oldest lands on page 2)
        self._insert_receipt(
            "69/0001",
            student_name="คนแรก อยู่หน้าสอง",
            receipt_date="2026-09-01",
            status="VOIDED",
            void_reason="ทดสอบยกเลิก",
        )
        with self.db._connect() as conn:
            conn.executemany(
                """
                INSERT INTO receipts (
                    receipt_no, receipt_date, student_code, snapshot_student_name,
                    snapshot_education_level, snapshot_class_group,
                    net_total_amount, status, void_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (f"69/{i:04d}", "2026-11-22", "692090101", f"นักศึกษา {i}", "ปวช.1", "ปวช.1/1", 1500.0, "ISSUED", "")
                    for i in range(2, 106)
                ],
            )
            conn.commit()
        if hasattr(self.db, "_data_version"):
            self.db._data_version += 1

        reg = ReceiptRegisterView(self.root, db=self.db, session=self.session, config=self.config)
        reg.pack()
        # Ensure we have more receipts than 1 page
        self.assertGreater(105, reg.page_size)

        # Apply blocking filters (status=ปกติ blocks VOIDED, search blocks)
        reg.status_var.set("สถานะ: ปกติ")
        reg.ent_search.insert(0, "NO_MATCH_999")
        reg.refresh_receipts()

        with patch("ui.views.show_toast"):
            # Jump using normalized form "69-1" -> matches DB "69/0001" on page 2
            ok = reg.focus_receipt("69-1")
            self.assertTrue(ok)
            self.assertGreaterEqual(reg.current_page, 2)
            sel = reg.table.get_all_selected_values()
            self.assertEqual(len(sel), 1)
            self.assertEqual(sel[0][0], "69/0001")

            # Missing receipt returns False cleanly
            self.assertFalse(reg.focus_receipt("DOES-NOT-EXIST-9999"))

    def test_void_and_reprint_sync_gallery_and_reload_preview(self):
        """Voiding or reprinting a receipt updates the PNG in-place and ReceiptGalleryView reloads it."""
        self._insert_receipt("700605501", student_name="นาย ทดสอบ ยกเลิก", net_total=2100.0)
        img_path, generated = ensure_receipt_image(self.db, self.config, "700605501")
        self.assertTrue(generated)
        self.assertTrue(os.path.isfile(img_path))
        with open(img_path, "rb") as f:
            before_bytes = f.read()
        before_mtime = os.stat(img_path).st_mtime

        main = _make_wired_main_window(self.root, self.db, self.session, self.config)
        with patch("ui.receipt_gallery_view.show_toast"), patch("ui.views.show_toast"):
            # Open in gallery first so preview & signature are cached
            self.assertTrue(main.open_receipt_in_gallery("700605501"))
            gal: ReceiptGalleryView = main.current_view
            sig_before = gal._preview_file_sig
            self.assertNotIn("ยกเลิกแล้ว", gal.lbl_meta_title.cget("text"))

            # Switch to history and VOID the receipt
            self.assertTrue(main.open_receipt_in_history("700605501"))
            reg: ReceiptRegisterView = main.current_view
            reg.ent_void_reason.delete(0, "end")
            reg.ent_void_reason.insert(0, "บันทึกยอดผิด")
            with patch("ui.views.messagebox.askyesno", return_value=True), \
                 patch("ui.views.messagebox.showinfo"), \
                 patch("ui.views.messagebox.showwarning"), \
                 patch("ui.views.messagebox.showerror") as mock_void_err:
                reg.void_by_number()
            mock_void_err.assert_not_called()

            # Disk PNG must be overwritten with strictly newer mtime and different bytes (VOIDED stamp)
            self.assertGreater(os.stat(img_path).st_mtime, before_mtime)
            with open(img_path, "rb") as f:
                after_bytes = f.read()
            self.assertNotEqual(before_bytes, after_bytes)

            # Switch back to gallery -> on_show() detects signature change and reloads voided preview & badge
            main.switch_tab("gallery")
            self.assertNotEqual(gal._preview_file_sig, sig_before)
            self.assertEqual(gal.selected_record.status, "VOIDED")
            self.assertIn("ยกเลิกแล้ว", gal.lbl_meta_title.cget("text"))

            # Reprint from history also refreshes PNG cleanly
            self.assertTrue(main.open_receipt_in_history("700605501"))
            reprint_pdf = os.path.join(self.gallery_dir, "Reprint_Receipt_700605501.pdf")
            mtime_before_reprint = os.stat(img_path).st_mtime
            with patch("ui.views.filedialog.asksaveasfilename", return_value=reprint_pdf), \
                 patch("ui.views.save_config"), \
                 patch("ui.views.open_document_file", return_value=True), \
                 patch("ui.views.messagebox.showinfo"), \
                 patch("ui.views.messagebox.showwarning") as mock_rep_warn, \
                 patch("ui.views.messagebox.showerror") as mock_rep_err:
                reg.reprint_selected_receipt()
            mock_rep_warn.assert_not_called()
            mock_rep_err.assert_not_called()
            self.assertTrue(os.path.isfile(reprint_pdf))
            self.assertGreater(os.stat(img_path).st_mtime, mtime_before_reprint)

    def test_pos_and_batch_issuance_auto_sync_gallery_and_open_callback(self):
        """POS and Batch issuance auto-generate gallery PNGs and wire quick jump into gallery."""
        opened_calls = []

        def _capture_open(receipt_no, file_path=None, auto_generate=True):
            opened_calls.append((receipt_no, file_path, auto_generate))
            return True

        # 1. SmartReceiptPOSView save_receipt_only -> generates PNG & enables quick banner button
        pos = SmartReceiptPOSView(
            self.root,
            db=self.db,
            session=self.session,
            config=self.config,
            webhook=MagicMock(),
            on_open_in_gallery=_capture_open,
        )
        pos.pack()
        pos.entry_rcp_no.delete(0, "end")
        pos.entry_rcp_no.insert(0, "700605601")
        pos.entry_stu_name.insert(0, "นาย พีโอเอส ทดสอบ")
        pos.curriculum_var.set("หลักสูตรในระบบ-ปวช")
        pos.on_change_curriculum("หลักสูตรในระบบ-ปวช")
        cat_items = self.db.get_fee_catalog("หลักสูตรในระบบ-ปวช")
        self.assertTrue(len(cat_items) > 0)
        pos.fee_item_var.set(cat_items[0]["fee_name"])
        pos.on_select_fee_item(cat_items[0]["fee_name"])
        pos.add_selected_fee_to_cart()

        with patch("ui.views.messagebox.askyesno", return_value=False), \
             patch("ui.views.save_config"), \
             patch("ui.views.messagebox.showinfo"), \
             patch("ui.views.messagebox.showerror") as mock_err:
            pos.save_receipt_only()
        mock_err.assert_not_called()

        pos_img = find_best_receipt_image("700605601", folder=self.gallery_dir)
        self.assertIsNotNone(pos_img)
        self.assertTrue(os.path.isfile(pos_img))
        self.assertTrue(pos.open_last_receipt_in_gallery())
        self.assertEqual(len(opened_calls), 1)
        self.assertEqual(opened_calls[0][0], "700605601")

        # 2. BatchClassReceiptView -> generates PNG for every student in batch & quick banner jumps
        batch_view = BatchClassReceiptView(
            self.root,
            db=self.db,
            session=self.session,
            config=self.config,
            on_open_in_gallery=_capture_open,
        )
        batch_view.pack()
        batch_view.classroom_students = [
            {
                "student_code": "692099001",
                "full_name": "นาย แบทช์ หนึ่ง",
                "education_level": "ปวช.1",
                "class_group": "ปวช.1/1",
                "department": "พาณิชยกรรม",
                "major": "เทคโนโลยีธุรกิจดิจิทัล",
            },
            {
                "student_code": "692099002",
                "full_name": "นางสาว แบทช์ สอง",
                "education_level": "ปวช.1",
                "class_group": "ปวช.1/1",
                "department": "พาณิชยกรรม",
                "major": "เทคโนโลยีธุรกิจดิจิทัล",
            },
        ]
        batch_view.classroom_fees = [
            {
                "item_name": "ค่าบำรุงการศึกษา",
                "quantity": 1,
                "unit_price": 1200.0,
                "discount": 0.0,
                "line_total": 1200.0,
            }
        ]
        batch_pdf = os.path.join(self.gallery_dir, "Batch_Class_Test.pdf")
        with patch("ui.batch_class_view.messagebox.askyesno", return_value=True), \
             patch("ui.batch_class_view.filedialog.asksaveasfilename", return_value=batch_pdf), \
             patch("ui.batch_class_view.save_config"), \
             patch("ui.batch_class_view.open_document_file", return_value=True), \
             patch("ui.batch_class_view.messagebox.showinfo"), \
             patch("ui.batch_class_view.messagebox.showerror") as mock_batch_err:
            batch_view.issue_batch_classroom_receipts()
        mock_batch_err.assert_not_called()

        recs = scan_receipt_images(self.gallery_dir, db=self.db, recursive=True)
        linked_names = {r.student_name for r in recs if r.is_linked}
        self.assertIn("นาย แบทช์ หนึ่ง", linked_names)
        self.assertIn("นางสาว แบทช์ สอง", linked_names)
        self.assertTrue(batch_view.open_last_batch_in_gallery())
        self.assertEqual(len(opened_calls), 2)

    def test_standalone_register_fallback_without_callback(self):
        """ReceiptRegisterView without on_open_in_gallery still ensures PNG cleanly without crashing."""
        self._insert_receipt("700605777", student_name="นาย สแตนด์อโลน")
        reg = ReceiptRegisterView(self.root, db=self.db, session=self.session, config=self.config)
        reg.pack()
        with patch("ui.views.show_toast"):
            ok = reg.open_receipt_in_gallery("700605777")
        self.assertTrue(ok)
        img = find_best_receipt_image("700605777", folder=self.gallery_dir)
        self.assertIsNotNone(img)
        self.assertTrue(os.path.isfile(img))


if __name__ == "__main__":
    unittest.main()
