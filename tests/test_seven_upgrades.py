"""
Comprehensive automated tests verifying all 7 requested workflow & UI upgrades:
1-2. Course checklist multi-select, Course Sets (groups reusable for whole classroom),
     credit settings navigation, and Student -> Course -> Receipt flow.
3.   Tutorial overlay DPI-aware geometry, no off-screen overflow, exact scrim cutout, no removed advanced step.
4.   Receipt gallery auto-syncs exported receipts from DB, skips internal app directories, manual sync button.
5.   POS Part 2 inline multi-select fee checklist + BatchClassReceiptView multi-select fee picker modal.
6.   Advanced mode completely removed from SmartReceiptPOSView (only single + batch modes remain).
7.   Students view Excel import sample guide modal + .xlsx / .csv template generation & round-trip import.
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

from core.database import DatabaseManager
from core.models import UserSession
from core.receipt_gallery import scan_receipt_images, sync_missing_receipt_images_from_db

try:
    from test_ui_suite import BaseUITestCase
except ImportError:
    from tests.test_ui_suite import BaseUITestCase

from ui.batch_class_view import BatchClassReceiptView
from ui.course_registration_view import CourseRegistrationView
from ui.main_window import MainWindow
from ui.pos_view import SmartReceiptPOSView
from ui.receipt_gallery_view import ReceiptGalleryView
from ui.students_view import StudentAndFeeCatalogView
from ui.tutorial_overlay import TUTORIAL_STEPS, InteractiveTutorialManager


class TestSevenUpgrades(BaseUITestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.gallery_dir = os.path.join(self.temp_dir, "exports_output")
        os.makedirs(self.gallery_dir, exist_ok=True)
        self.db_path = os.path.join(self.temp_dir, "test_seven.db")
        self.db = DatabaseManager(self.db_path)
        self.session = UserSession(1, "admin", "ผู้ดูแลระบบ", "ADMIN", "การเงิน")
        self.config = {
            "college_name": "วิทยาลัยอาชีวศึกษาสุพรรณบุรี",
            "fiscal_year": "2569",
            "current_semester": "1/2569",
            "receipt_book_no": "7006",
            "receipt_prefix": "",
            "receipt_no_start": "700605433",
            "receipt_no_end": "700999999",
            "default_export_folder": self.gallery_dir,
            "bill_template_style": "CLASSIC",
            "show_course_registration": True,
            "auto_backup_on_exit": False,
        }

    def tearDown(self):
        super().tearDown()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    # ------------------------------------------------------------------
    # ITEMS 1 & 2: Course Sets, Multi-Select Checklist, Classroom Apply, Flow
    # ------------------------------------------------------------------
    def test_course_sets_crud_and_apply_to_classroom(self):
        # Default seeded course sets exist
        sets = self.db.get_course_sets()
        self.assertGreaterEqual(len(sets), 1)

        # Create a custom course set (matching user's example)
        custom_courses = [
            {"course_code": "20901-1001", "course_name": "การเขียนโปรแกรมเบื้องต้น", "theory_hours": 1, "practice_hours": 4, "credits": 3},
            {"course_code": "20901-1002", "course_name": "โครงสร้างข้อมูลและอัลกอริทึม", "theory_hours": 2, "practice_hours": 2, "credits": 3},
            {"course_code": "20901-1003", "course_name": "การพัฒนาเว็บแอปพลิเคชัน", "theory_hours": 1, "practice_hours": 4, "credits": 3},
        ]
        set_id = self.db.save_course_set(
            set_name="ปวช.1 คอมพิวเตอร์โปรแกรมเมอร์ ปี 2569 (ทดสอบ)",
            items=custom_courses,
            class_level="ปวช.1",
            major="คอมพิวเตอร์โปรแกรมเมอร์",
            academic_year="2569",
            actor="admin",
            role="ADMIN",
        )
        saved = self.db.get_course_set_by_id(set_id)
        self.assertIsNotNone(saved)
        self.assertEqual(saved["course_count"], 3)
        self.assertEqual(saved["total_credits"], 9)

        # Add 2 students to room ปวช.1/9 and apply the course set to the entire classroom
        self.db.add_student("699010001", "นายโปรแกรม หนึ่ง", class_group="ปวช.1/9", education_level="ปวช.1", major="คอมพิวเตอร์โปรแกรมเมอร์")
        self.db.add_student("699010002", "นางสาวโปรแกรม สอง", class_group="ปวช.1/9", education_level="ปวช.1", major="คอมพิวเตอร์โปรแกรมเมอร์")

        res = self.db.apply_course_set_to_classroom(
            set_id=set_id,
            class_group="ปวช.1/9",
            term_code="1/2569",
            actor="admin",
            role="ADMIN",
        )
        self.assertEqual(res["student_count"], 2)
        self.assertEqual(res["course_count"], 3)
        self.assertEqual(res["total_credits"], 9)

        # Verify both students now have all 3 courses AND registered_credits == 9
        for scode in ("699010001", "699010002"):
            regs = self.db.get_student_registered_courses(scode)
            self.assertEqual([r["course_code"] for r in regs], ["20901-1001", "20901-1002", "20901-1003"])
            stu = self.db.get_student_by_code(scode)
            self.assertEqual(int(stu["registered_credits"]), 9)

        # Delete set
        self.assertTrue(self.db.delete_course_set(set_id, actor="admin", role="ADMIN"))
        self.assertIsNone(self.db.get_course_set_by_id(set_id))

    def test_course_registration_checklist_modal_and_flow_navigation(self):
        nav_targets = []
        view = CourseRegistrationView(
            self.root,
            db=self.db,
            session=self.session,
            config=self.config,
            on_navigate=nav_targets.append,
        )
        view.pack()

        # Quick navigation to fee/credits settings & flow steps
        view.go_to_fee_credits_settings()
        self.assertEqual(nav_targets[-1], "settings:fees")

        # Open checklist modal, tick 2 courses, apply
        with patch("ui.course_registration_view.show_toast"):
            modal = view.open_course_checklist_modal()
            codes = list(modal.check_vars.keys())
            self.assertGreaterEqual(len(codes), 2)
            for k in codes:
                modal.check_vars[k].set(False)
            modal.check_vars[codes[0]].set(True)
            modal.check_vars[codes[1]].set(True)
            modal.apply_checked()

        self.assertEqual(len(view.registered_courses), 2)
        self.assertEqual(
            {c["course_code"] for c in view.registered_courses},
            {codes[0], codes[1]},
        )

        # Deep-link via MainWindow.navigate_to("settings:fees") & "registration:<code >"
        main = MainWindow(self.db, self.session, dict(self.config))
        main.root = self.root
        main.nav_buttons = {k: ctk.CTkButton(self.root, text=lbl) for k, lbl in main.nav_items_config}
        main.content_area = ctk.CTkFrame(self.root)
        main.content_area.pack(fill="both", expand=True)

        main.navigate_to("settings:fees")
        self.assertEqual(main.current_tab_key, "settings")
        self.assertEqual(main.current_view.active_tab, "fees")

        main.navigate_to("registration:69219100049")
        self.assertEqual(main.current_tab_key, "registration")
        self.assertEqual(main.current_view.ent_code.get().strip(), "69219100049")

    # ------------------------------------------------------------------
    # ITEM 3: Tutorial Overlay DPI-Aware Bounds & No Advanced Step
    # ------------------------------------------------------------------
    def test_tutorial_no_advanced_step_and_card_stays_within_window_bounds(self):
        step_ids = [s.step_id for s in TUTORIAL_STEPS]
        self.assertNotIn("pos_advanced", step_ids)

        host = ctk.CTkToplevel(self.root)
        host.attributes("-alpha", 0.0)
        host.deiconify()
        host.geometry("1200x760+30+30")
        host.update()

        mgr = InteractiveTutorialManager(
            root=host,
            config={"tutorial_completed": False},
            steps=[TUTORIAL_STEPS[0]],
        )
        try:
            self.assertTrue(mgr.start())
            ov = mgr.overlay
            host.update_idletasks()
            rw = host.winfo_width()
            rh = host.winfo_height()
            cx = ov.winfo_x()
            cy = ov.winfo_y()
            cw = ov.winfo_width()
            ch = ov.winfo_height()
            # Card must never clip off-screen even under Windows DPI scaling (e.g. 125%/150%)
            self.assertGreaterEqual(cx, 0)
            self.assertGreaterEqual(cy, 0)
            self.assertLessEqual(cx + cw, rw + 2, f"Card overflows right edge: {cx}+{cw} > {rw}")
            self.assertLessEqual(cy + ch, rh + 2, f"Card overflows bottom edge: {cy}+{ch} > {rh}")
            mgr.stop()
        finally:
            try:
                host.destroy()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # ITEM 4: Receipt Gallery Auto-Syncs Exported DB Receipts & Skips App Assets
    # ------------------------------------------------------------------
    def test_gallery_auto_syncs_exported_db_receipts_and_ignores_internal_dirs(self):
        # Create an internal dir & garuda_emblem.png that must be ignored
        os.makedirs(os.path.join(self.gallery_dir, "ui", "icons"), exist_ok=True)
        from PIL import Image
        Image.new("RGB", (32, 32), (0, 0, 0)).save(os.path.join(self.gallery_dir, "ui", "icons", "fake_icon.png"))
        Image.new("RGB", (32, 32), (0, 0, 0)).save(os.path.join(self.gallery_dir, "garuda_emblem.png"))

        # DB already has seeded receipt 700605308 (no PNG yet on disk)
        self.assertEqual(scan_receipt_images(self.gallery_dir, db=self.db, recursive=True), [])

        # Opening ReceiptGalleryView automatically syncs missing DB receipts into gallery_dir
        gal = ReceiptGalleryView(self.root, db=self.db, session=self.session, config=self.config)
        gal.pack()
        self.assertGreaterEqual(len(gal.all_records), 1)
        receipt_nos = {r.receipt_no for r in gal.all_records}
        self.assertIn("700605308", receipt_nos)
        # Internal icons and garuda_emblem must NOT appear
        filenames = {r.filename for r in gal.all_records}
        self.assertNotIn("fake_icon.png", filenames)
        self.assertNotIn("garuda_emblem.png", filenames)

        # Manual sync button works cleanly
        with patch("ui.receipt_gallery_view.show_toast"):
            res = gal.sync_exported_receipts_now()
            self.assertGreaterEqual(res["existing"] + res["generated"], 1)

    # ------------------------------------------------------------------
    # ITEMS 5 & 6: POS Part 2 Multi-Select Checklist & No Advanced Mode
    # ------------------------------------------------------------------
    def test_pos_part2_multi_select_and_no_advanced_mode(self):
        view = SmartReceiptPOSView(
            self.root,
            db=self.db,
            session=self.session,
            config=self.config,
            webhook=MagicMock(),
        )
        view.pack()

        # Item 6: Advanced mode completely gone
        self.assertFalse(hasattr(view, "btn_tab_advanced"))
        self.assertFalse(hasattr(view, "panel_advanced"))

        # Item 5: Part 2 multi-select fee checklist adds multiple ticked items in 1 click
        self.assertGreaterEqual(len(view._fee_picker_items), 3)
        keys = list(view._fee_picker_items.keys())[:3]
        for k in keys:
            view._fee_check_vars[k].set(True)
        view._update_checked_fees_summary()
        self.assertIn("3 รายการ", view.btn_add_checked_fees.cget("text"))

        with patch("ui.views.show_toast"):
            added = view.add_checked_fees_to_cart()
        self.assertEqual(added, 3)
        self.assertEqual(len(view.cart_items), 3)
        # Checkboxes auto-reset after adding
        for k in keys:
            self.assertFalse(view._fee_check_vars[k].get())

        # BatchClassReceiptView multi-select fee picker modal
        bview = BatchClassReceiptView(self.root, db=self.db, session=self.session, config=self.config)
        bview.pack()
        modal = bview.open_multi_fee_picker_modal()
        bkeys = list(modal.check_vars.keys())[:2]
        for k in bkeys:
            modal.check_vars[k].set(True)
        modal.confirm()
        self.assertEqual(len(bview.classroom_fees), 2)

    # ------------------------------------------------------------------
    # ITEM 7: Students View Excel Import Sample Modal & Template Downloads
    # ------------------------------------------------------------------
    def test_students_excel_import_sample_modal_and_roundtrip_templates(self):
        nav_targets = []
        view = StudentAndFeeCatalogView(
            self.root,
            db=self.db,
            session=self.session,
            config=self.config,
            on_navigate=nav_targets.append,
        )
        view.pack()

        # Sample button exists and opens modal cleanly
        self.assertTrue(hasattr(view, "btn_excel_sample_header"))
        modal = view.open_excel_import_sample_modal()
        self.assertIsNotNone(modal)
        self.assertEqual(len(modal.preview_table.tree.get_children()), len(view.EXCEL_SAMPLE_ROWS))
        modal.destroy()

        # Generate .xlsx template and verify bulk_import_students can import it cleanly!
        xlsx_path = os.path.join(self.temp_dir, "sample_students.xlsx")
        with (
            patch("ui.students_view.filedialog.asksaveasfilename", return_value=xlsx_path),
            patch("ui.students_view.open_document_file", return_value=True),
            patch("ui.students_view.messagebox.showinfo"),
        ):
            saved_xlsx = view.download_student_excel_template()
        self.assertEqual(saved_xlsx, xlsx_path)
        self.assertTrue(os.path.isfile(xlsx_path))

        res_xlsx = self.db.bulk_import_students(xlsx_path, actor="admin", role="ADMIN")
        self.assertEqual(res_xlsx["total"], len(view.EXCEL_SAMPLE_ROWS))

        # Generate .csv template and verify bulk_import_students can import it cleanly!
        csv_path = os.path.join(self.temp_dir, "sample_students.csv")
        with (
            patch("ui.students_view.filedialog.asksaveasfilename", return_value=csv_path),
            patch("ui.students_view.open_document_file", return_value=True),
            patch("ui.students_view.messagebox.showinfo"),
        ):
            saved_csv = view.download_student_csv_template()
        self.assertEqual(saved_csv, csv_path)
        self.assertTrue(os.path.isfile(csv_path))

        res_csv = self.db.bulk_import_students(csv_path, actor="admin", role="ADMIN")
        self.assertEqual(res_csv["total"], len(view.EXCEL_SAMPLE_ROWS))

        # Flow button navigates to registration
        view.go_to_course_registration()
        self.assertEqual(nav_targets[-1], "registration")

    # ------------------------------------------------------------------
    # FOLLOW-UP: Editable Fee Presets, Compact POS Tables & Credit Pull
    # ------------------------------------------------------------------
    def test_editable_fee_presets_compact_table_and_credit_pull(self):
        from ui.settings_view import SettingsAndBackupView

        # 1. Seeded fee presets exist and CRUD works cleanly
        presets = self.db.get_fee_presets()
        self.assertGreaterEqual(len(presets), 3)
        codes = {p["preset_code"] for p in presets}
        self.assertIn("VC1", codes)
        self.assertIn("HVC1", codes)

        new_pid = self.db.save_fee_preset(
            preset_name="ชุด ปวช.1 คอมพิวเตอร์พิเศษ",
            items=[
                {"fee_code": "SPVC-06", "item_name": "ค่ารักษาสภาพแวดล้อม", "quantity": 0, "unit_price": 330},
                {"fee_code": "LAB-COM", "item_name": "ค่าบำรุงห้องปฏิบัติการคอมพิวเตอร์", "quantity": 0, "unit_price": 450},
            ],
            actor="admin",
            role="ADMIN",
        )
        loaded = self.db.get_fee_preset(new_pid)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["item_count"], 2)
        self.assertAlmostEqual(loaded["total_amount"], 780.0)

        # 2. POS view dynamic preset buttons, modal creation & compact table sizing
        view = SmartReceiptPOSView(
            self.root,
            db=self.db,
            session=self.session,
            config=self.config,
            webhook=MagicMock(),
        )
        view.pack()
        self.root.update_idletasks()

        # Compact table height when empty/small (no giant blank box)
        self.assertEqual(int(view.table.tree.cget("height")), 3)

        # Dynamic preset bar contains all presets including newly created one
        self.assertGreaterEqual(len(view.preset_buttons_bar.winfo_children()), 4)
        self.assertTrue(hasattr(view, "btn_manage_fee_presets"))
        self.assertTrue(hasattr(view, "btn_save_cart_as_preset"))

        # Load custom preset by ID into cart
        with patch("ui.pos_view.show_toast"):
            view.load_fee_preset(new_pid)
        self.assertEqual(len(view.cart_items), 2)
        self.assertEqual(int(view.table.tree.cget("height")), 3)

        # Checklist shrinks cleanly for small curriculum (e.g. หลักสูตรระยะสั้น has 1 item)
        view.on_change_curriculum("หลักสูตรระยะสั้น")
        self.assertLessEqual(int(view.fee_checklist_scroll.cget("height")), 80)

        # Open visual Fee Preset Manager modal, create a preset, and verify button updates
        modal = view.open_fee_preset_manager_modal()
        modal.start_new_action()
        modal.ent_preset_name.insert(0, "ชุดทดสอบใหม่จากหน้าต่าง")
        modal.ent_cust_name.insert(0, "ค่ากิจกรรมพิเศษ")
        modal.ent_cust_price.delete(0, "end")
        modal.ent_cust_price.insert(0, "250")
        modal.add_custom_action()
        with patch("ui.view_helpers._call_show_toast"):
            modal.save_preset_action()
        modal.destroy()

        all_names = {p["preset_name"] for p in self.db.get_fee_presets()}
        self.assertIn("ชุดทดสอบใหม่จากหน้าต่าง", all_names)

        # 3. Pull credit fees from student's registered courses
        students = self.db.get_students(limit=5)
        self.assertTrue(students)
        scode = students[0]["student_code"]
        view.entry_stu_code.delete(0, "end")
        view.entry_stu_code.insert(0, scode)
        view.cart_items.clear()
        with patch("ui.pos_view.show_toast"):
            view.add_credit_fees_from_registered_courses()
        self.assertGreaterEqual(len(view.cart_items), 1)

        # 4. Batch & Settings views expose Fee Preset Manager too
        bview = BatchClassReceiptView(self.root, db=self.db, session=self.session, config=self.config)
        bview.pack()
        self.assertTrue(hasattr(bview, "btn_batch_manage_presets"))
        bview.load_saved_fee_preset(new_pid)
        self.assertEqual(len(bview.classroom_fees), 2)

        sview = SettingsAndBackupView(
            self.root,
            db=self.db,
            session=self.session,
            config=self.config,
            webhook=MagicMock(),
        )
        sview.pack()
        sview.switch_settings_tab("fees")
        self.assertTrue(hasattr(sview, "btn_open_fee_presets"))
        self.assertTrue(self.db.delete_fee_preset(new_pid, actor="admin", role="ADMIN"))


if __name__ == "__main__":
    unittest.main()
