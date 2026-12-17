"""
Comprehensive Automated Verification Suite for New Academic Year / Term Transition Features.

Covers all 4 core requirements:
1. Live config/term propagation from MainWindow to sidebar badge and all cached/open views,
   plus immediate Settings Tab 1 term dropdown refresh when TERM options are added/edited/deleted in Tab 3.
2. Per-term student payment tracking via academic_terms & student_enrollments (issue/void/batch/switch/
   open_new_academic_term/dashboard/student queries & legacy backfill).
3. Automatic Student Year Promotion (preview_promote_students & promote_students, room suffix preservation,
   safe graduation of ปวช.3 / ปวส.2 / ทล.บ.2 without losing receipts or enrollments, audit chain integrity).
4. Dynamic Buddhist Era year/term defaults across core/config.py, exporters/, and Settings reset defaults
   (verified with mocked future dates and static audit confirming no hardcoded runtime '2569' defaults).
"""

import ast
import atexit
import datetime
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

# Ensure proper TCL/TK path on Windows
tcl_dir = os.path.join(os.path.dirname(sys.executable), "tcl")
if os.path.exists(tcl_dir):
    tcl_lib = os.path.join(tcl_dir, "tcl8.6").replace("\\", "/")
    tk_lib = os.path.join(tcl_dir, "tk8.6").replace("\\", "/")
    if os.path.exists(tcl_lib):
        os.environ["TCL_LIBRARY"] = tcl_lib
    if os.path.exists(tk_lib):
        os.environ["TK_LIBRARY"] = tk_lib

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import customtkinter as ctk
import docx
import openpyxl

import core.config as cfg_mod
from core.config import (
    extract_academic_year_from_term,
    get_current_buddhist_year,
    get_default_config,
    get_default_term,
)
from core.database import DatabaseManager, compute_student_promotion
from core.models import UserSession
from exporters.docx_exporter import DocxReceiptExporter
from exporters.excel_exporter import ExcelFinanceExporter
from exporters.image_exporter import ReceiptImageExporter
from exporters.pdf_exporter import PdfReceiptExporter
from ui.main_window import MainWindow
from ui.views import SettingsAndBackupView, StudentAndFeeCatalogView


try:
    from test_ui_suite import get_module_root as _get_module_root
except ImportError:
    from tests.test_ui_suite import get_module_root as _get_module_root


class _FixedDateTime(datetime.datetime):
    """Subclass of datetime.datetime allowing deterministic now() mocking."""

    _fixed_now = datetime.datetime(2030, 5, 15, 10, 30, 0)

    @classmethod
    def now(cls, tz=None):
        return cls._fixed_now


# ==============================================================================
# Requirement #4: Dynamic Buddhist Year & Term Defaults
# ==============================================================================
class TestDynamicBuddhistYearDefaults(unittest.TestCase):
    """Verifies dynamic Buddhist Era year/term computation across config and exporters."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="spvc_dyn_year_")

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_config_helpers_with_explicit_dates(self):
        self.assertEqual(get_current_buddhist_year(datetime.date(2026, 5, 1)), "2569")
        self.assertEqual(get_current_buddhist_year(datetime.date(2027, 5, 1)), "2570")
        self.assertEqual(get_current_buddhist_year(datetime.date(2030, 1, 1)), "2573")

        self.assertEqual(get_default_term(1, datetime.date(2030, 5, 1)), "1/2573")
        self.assertEqual(get_default_term(2, datetime.date(2030, 11, 1)), "2/2573")

        cfg_2030 = get_default_config(datetime.date(2030, 6, 1))
        self.assertEqual(cfg_2030["fiscal_year"], "2573")
        self.assertEqual(cfg_2030["current_semester"], "1/2573")

        self.assertEqual(extract_academic_year_from_term("2/2574"), "2574")
        self.assertEqual(extract_academic_year_from_term("1/2031"), "2574")
        self.assertEqual(extract_academic_year_from_term("", datetime.date(2030, 1, 1)), "2573")

    def test_config_helpers_follow_mocked_system_clock(self):
        _FixedDateTime._fixed_now = datetime.datetime(2030, 5, 15, 10, 0, 0)
        with patch.object(cfg_mod.datetime, "datetime", _FixedDateTime):
            self.assertEqual(get_current_buddhist_year(), "2573")
            self.assertEqual(get_default_term(), "1/2573")
            self.assertEqual(get_default_term(2), "2/2573")
            fresh_cfg = get_default_config()
            self.assertEqual(fresh_cfg["fiscal_year"], "2573")
            self.assertEqual(fresh_cfg["current_semester"], "1/2573")

    def test_exporters_use_dynamic_buddhist_year_fallbacks_when_date_mocked(self):
        _FixedDateTime._fixed_now = datetime.datetime(2030, 8, 20, 9, 0, 0)
        receipt_without_term = {
            "receipt_no": "700699001",
            "book_no": "7006",
            "receipt_date": "2030-08-20",
            "payer_name": "นายทดสอบ ปีอนาคต",
            "student_code": "732020101",
            "faculty": "พาณิชยกรรม/บริหารธุรกิจ",
            "major": "การบัญชี",
            "class_group": "ปวช.1/1",
            "payment_method": "เงินสด",
            "net_total_amount": 950.0,
            "baht_text": "เก้าร้อยห้าสิบบาทถ้วน",
            "cashier_name": "ผู้รับเงิน",
            "items": [
                {"item_name": "ค่าบำรุงการศึกษา", "quantity": 1, "unit_price": 950.0, "line_total": 950.0}
            ],
        }

        with patch.object(cfg_mod.datetime, "datetime", _FixedDateTime):
            # 1. DOCX receipt fallback term -> 1/2573
            docx_path = os.path.join(self.tmp_dir, "receipt_2573.docx")
            DocxReceiptExporter(docx_path).export(receipt_without_term, metadata={"template_style": "CLASSIC"})
            doc = docx.Document(docx_path)
            all_docx_text = "\n".join(
                [p.text for p in doc.paragraphs]
                + [cell.text for tbl in doc.tables for row in tbl.rows for cell in row.cells]
            )
            self.assertIn("1/2573", all_docx_text)
            self.assertNotIn("2569", all_docx_text)

            # 2. Image exporter common fields fallback -> 1/2573
            img_path = os.path.join(self.tmp_dir, "receipt_2573.png")
            img_exp = ReceiptImageExporter(img_path)
            fields = img_exp._extract_common_fields(receipt_without_term, meta={})
            self.assertEqual(fields["term_code"], "1/2573")
            img_exp.export(receipt_without_term, metadata={"template_style": "CLASSIC"})
            self.assertTrue(os.path.exists(img_path))

            # 3. PDF exporter succeeds cleanly with dynamic fallback
            pdf_path = os.path.join(self.tmp_dir, "receipt_2573.pdf")
            PdfReceiptExporter(pdf_path).export(receipt_without_term, metadata={"template_style": "CLASSIC"})
            self.assertTrue(os.path.exists(pdf_path))
            self.assertGreater(os.path.getsize(pdf_path), 500)

            # 4. Excel exporter budget fiscal_year fallback -> 2573
            xlsx_path = os.path.join(self.tmp_dir, "finance_2573.xlsx")
            ExcelFinanceExporter(xlsx_path).export(
                {
                    "budgets": [
                        {
                            "department": "การบัญชี",
                            "category": "ค่าวัสดุ",
                            "allocated_amount": 10000.0,
                            "spent_amount": 2500.0,
                        }
                    ],
                    "students": [
                        {
                            "student_code": "732020101",
                            "full_name": "นายทดสอบ",
                            "faculty": "บริหารธุรกิจ",
                            "major": "การบัญชี",
                            "year_level": 1,
                            "total_fee": 950.0,
                            "paid_amount": 0.0,
                            "status": "UNPAID",
                        }
                    ],
                    "transactions": [],
                },
                metadata={},
            )
            wb = openpyxl.load_workbook(xlsx_path)
            budget_sheet = wb["Department Budgets"]
            budget_values = [
                str(cell.value)
                for row in budget_sheet.iter_rows()
                for cell in row
                if cell.value is not None
            ]
            wb.close()
            self.assertIn("2573", budget_values)
            self.assertNotIn("2569", budget_values)

    def test_no_hardcoded_runtime_2569_defaults_in_source_trees(self):
        """AST audit: ensures no non-docstring hardcoded '1/2569'/'2569' runtime string constants remain."""
        pattern = re.compile(r"^(?:[12]/)?2569$")
        offenders = []
        for root_dir in ("core", "ui", "exporters"):
            abs_root = os.path.join(BASE_DIR, root_dir)
            for dirpath, _, filenames in os.walk(abs_root):
                for fn in sorted(filenames):
                    if not fn.endswith(".py"):
                        continue
                    fpath = os.path.join(dirpath, fn)
                    with open(fpath, "r", encoding="utf-8") as fh:
                        tree = ast.parse(fh.read(), filename=fpath)
                    docstring_node_ids = set()
                    for node in ast.walk(tree):
                        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                            if (
                                node.body
                                and isinstance(node.body[0], ast.Expr)
                                and isinstance(node.body[0].value, ast.Constant)
                                and isinstance(node.body[0].value.value, str)
                            ):
                                docstring_node_ids.add(id(node.body[0].value))
                    for node in ast.walk(tree):
                        if (
                            isinstance(node, ast.Constant)
                            and isinstance(node.value, str)
                            and id(node) not in docstring_node_ids
                            and pattern.match(node.value.strip())
                        ):
                            offenders.append(f"{os.path.relpath(fpath, BASE_DIR)}:{node.lineno}: {node.value!r}")
        self.assertEqual(offenders, [], f"Found hardcoded runtime 2569 defaults: {offenders}")


# ==============================================================================
# Requirement #2: Per-Term academic_terms & student_enrollments
# ==============================================================================
class TestPerTermEnrollmentsBackend(unittest.TestCase):
    """Tests per-term payment isolation, open_new_academic_term, voiding, and queries."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="spvc_per_term_")
        self.db_path = os.path.join(self.tmp_dir, "test_terms.db")
        self.db = DatabaseManager(self.db_path)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _add_test_student(self, code, name, edu="ปวช.1", cls="ปวช.1/1", fee=950.0):
        self.db.add_student(
            student_code=code,
            full_name=name,
            faculty="บริหารธุรกิจ / พาณิชยกรรม",
            major="การบัญชี",
            education_level=edu,
            class_group=cls,
            total_fee=fee,
            actor="admin",
            role="ADMIN",
        )

    def test_issue_open_new_term_preserve_history_and_void_isolation(self):
        # Start on term 1/2569 explicitly
        self.db.open_new_academic_term("1/2569", academic_year="2569", actor="admin", role="ADMIN")
        self._add_test_student("S001", "สมชาย ทดสอบ", fee=950.0)
        self._add_test_student("S002", "สมหญิง ทดสอบ", fee=950.0)

        # Capture baseline Term 1 income (DB seeds a sample receipt)
        base_t1_income = self.db.get_dashboard_analytics(term_filter="1/2569")["total_income"]
        base_t2_income = self.db.get_dashboard_analytics(term_filter="2/2569")["total_income"]

        # Issue full payment for S001 in 1/2569
        r1 = self.db.issue_flexible_receipt(
            student_code="S001",
            line_items=[{"item_name": "ค่าเทอม", "quantity": 1, "unit_price": 950.0}],
            payment_method="เงินสด",
            actor="admin",
            cashier_name="ครูการเงิน",
            term_code="1/2569",
            receipt_no_override="T1-0001",
        )
        self.assertEqual(r1["term_code"], "1/2569")

        enr_t1 = self.db.get_student_enrollment("S001", "1/2569")
        self.assertIsNotNone(enr_t1)
        self.assertEqual(enr_t1["payment_status"], "PAID")
        self.assertAlmostEqual(enr_t1["paid_amount"], 950.0)

        # Legacy mirror on students table matches active term 1/2569
        stu_active = self.db.get_student_by_code("S001")
        self.assertEqual(stu_active["status"], "PAID")
        self.assertAlmostEqual(stu_active["paid_amount"], 950.0)

        # Open new academic term 2/2569 -> active students reset to UNPAID / 0.0 for 2/2569
        open_res = self.db.open_new_academic_term("2/2569", academic_year="2569", actor="admin", role="ADMIN")
        self.assertEqual(open_res["term_code"], "2/2569")
        self.assertEqual(open_res["previous_term"], "1/2569")
        self.assertGreaterEqual(open_res["created_enrollments"], 2)
        self.assertEqual(self.db.get_active_term_code(), "2/2569")
        self.assertIn("2/2569", self.db.get_options("TERM"))

        # In new term 2/2569, S001 is UNPAID / 0.0
        enr_t2 = self.db.get_student_enrollment("S001", "2/2569")
        self.assertEqual(enr_t2["payment_status"], "UNPAID")
        self.assertAlmostEqual(enr_t2["paid_amount"], 0.0)
        stu_now = self.db.get_student_by_code("S001")
        self.assertEqual(stu_now["status"], "UNPAID")
        self.assertAlmostEqual(stu_now["paid_amount"], 0.0)

        # Previous term 1/2569 PAID history is 100% preserved!
        enr_t1_after = self.db.get_student_enrollment("S001", "1/2569")
        self.assertEqual(enr_t1_after["payment_status"], "PAID")
        self.assertAlmostEqual(enr_t1_after["paid_amount"], 950.0)
        stu_in_t1 = self.db.get_student_by_code("S001", term_code="1/2569")
        self.assertEqual(stu_in_t1["status"], "PAID")
        self.assertAlmostEqual(stu_in_t1["paid_amount"], 950.0)

        # Issue partial payment (400) for S001 in 2/2569
        self.db.issue_flexible_receipt(
            student_code="S001",
            line_items=[{"item_name": "ค่าเทอมบางส่วน", "quantity": 1, "unit_price": 400.0}],
            payment_method="เงินสด",
            actor="admin",
            cashier_name="ครูการเงิน",
            term_code="2/2569",
            receipt_no_override="T2-0001",
        )
        self.assertEqual(self.db.get_student_enrollment("S001", "2/2569")["payment_status"], "PARTIAL")
        self.assertAlmostEqual(self.db.get_student_enrollment("S001", "2/2569")["paid_amount"], 400.0)
        # Term 1 still PAID / 950.0
        self.assertEqual(self.db.get_student_enrollment("S001", "1/2569")["payment_status"], "PAID")
        self.assertAlmostEqual(self.db.get_student_enrollment("S001", "1/2569")["paid_amount"], 950.0)

        # Student listing & dashboard queries respect term_code!
        paid_t1_codes = {s["student_code"] for s in self.db.get_students(status_filter="PAID", term_code="1/2569")}
        paid_t2_codes = {s["student_code"] for s in self.db.get_students(status_filter="PAID", term_code="2/2569")}
        partial_t2_codes = {s["student_code"] for s in self.db.get_students(status_filter="PARTIAL", term_code="2/2569")}
        self.assertIn("S001", paid_t1_codes)
        self.assertNotIn("S001", paid_t2_codes)
        self.assertIn("S001", partial_t2_codes)

        dash_t1 = self.db.get_dashboard_analytics(term_filter="1/2569")
        dash_t2 = self.db.get_dashboard_analytics(term_filter="2/2569")
        self.assertAlmostEqual(dash_t1["total_income"], base_t1_income + 950.0)
        self.assertGreaterEqual(dash_t1["paid_student_count"], 1)
        self.assertAlmostEqual(dash_t2["total_income"], base_t2_income + 400.0)
        self.assertGreaterEqual(dash_t2["partial_student_count"], 1)
        sum_t1 = self.db.get_dashboard_summary(term_code="1/2569")
        sum_t2 = self.db.get_dashboard_summary(term_code="2/2569")
        self.assertAlmostEqual(sum_t1["total_income"], base_t1_income + 950.0)
        self.assertAlmostEqual(sum_t2["total_income"], base_t2_income + 400.0)

        # Voiding a Term 1 receipt while Term 2 is active updates ONLY Term 1!
        self.db.void_receipt("T1-0001", "ทดสอบยกเลิกเทอมเก่า", "admin", "ADMIN")
        self.assertEqual(self.db.get_student_enrollment("S001", "1/2569")["payment_status"], "UNPAID")
        self.assertAlmostEqual(self.db.get_student_enrollment("S001", "1/2569")["paid_amount"], 0.0)
        # Active term 2/2569 and students mirror remain PARTIAL / 400.0!
        self.assertEqual(self.db.get_student_enrollment("S001", "2/2569")["payment_status"], "PARTIAL")
        self.assertAlmostEqual(self.db.get_student_by_code("S001")["paid_amount"], 400.0)

        # Voiding active term 2/2569 receipt updates Term 2 AND students mirror
        self.db.void_receipt("T2-0001", "ทดสอบยกเลิกเทอมปัจจุบัน", "admin", "ADMIN")
        self.assertEqual(self.db.get_student_enrollment("S001", "2/2569")["payment_status"], "UNPAID")
        self.assertAlmostEqual(self.db.get_student_by_code("S001")["paid_amount"], 0.0)
        self.assertEqual(self.db.get_student_by_code("S001")["status"], "UNPAID")

    def test_legacy_database_backfill_preserves_existing_paid_status(self):
        # Simulate a legacy database that has paid student in `students` but zero rows in `student_enrollments`
        self._add_test_student("LEG001", "นักศึกษารุ่นเดิม", fee=950.0)
        active_term = self.db.get_active_term_code()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM student_enrollments")
            conn.execute("UPDATE students SET paid_amount = 950.0, status = 'PAID' WHERE student_code = 'LEG001'")
            conn.commit()

        # Re-open DatabaseManager -> startup migration backfills enrollment without data loss
        reopened = DatabaseManager(self.db_path)
        enr = reopened.get_student_enrollment("LEG001", active_term)
        self.assertIsNotNone(enr)
        self.assertEqual(enr["payment_status"], "PAID")
        self.assertAlmostEqual(enr["paid_amount"], 950.0)

    def test_switch_active_term_syncs_students_mirror(self):
        self.db.open_new_academic_term("1/2569", academic_year="2569")
        self._add_test_student("SW001", "ทดสอบสลับเทอม", fee=950.0)
        self.db.issue_flexible_receipt(
            student_code="SW001",
            line_items=[{"item_name": "ค่าเทอม", "quantity": 1, "unit_price": 950.0}],
            payment_method="เงินสด",
            actor="admin",
            cashier_name="ครู",
            term_code="1/2569",
            receipt_no_override="SW-0001",
        )
        self.db.open_new_academic_term("2/2569", academic_year="2569")
        self.assertEqual(self.db.get_student_by_code("SW001")["status"], "UNPAID")

        # Switch back to 1/2569 -> mirror restores PAID / 950.0
        self.db.switch_active_term("1/2569", create_if_missing=False)
        self.assertEqual(self.db.get_active_term_code(), "1/2569")
        self.assertEqual(self.db.get_student_by_code("SW001")["status"], "PAID")
        self.assertAlmostEqual(self.db.get_student_by_code("SW001")["paid_amount"], 950.0)


# ==============================================================================
# Requirement #3: Automatic Student Year Promotion
# ==============================================================================
class TestStudentYearPromotion(unittest.TestCase):
    """Tests compute_student_promotion, preview_promote_students, and promote_students."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="spvc_promote_")
        self.db_path = os.path.join(self.tmp_dir, "test_promote.db")
        self.db = DatabaseManager(self.db_path)
        # Clear seeded students so counts are 100% deterministic
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM student_enrollments")
            conn.execute("DELETE FROM receipt_items")
            conn.execute("DELETE FROM receipts")
            conn.execute("DELETE FROM students")
            conn.commit()
        self.db.open_new_academic_term("1/2569", academic_year="2569")

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _seed_cohort(self):
        cohort = [
            ("P01", "เด็กปวชหนึ่ง", "ปวช.1", "ปวช.1/1", 1),
            ("P02", "เด็กปวชสอง", "ปวช.2", "ปวช.2/3", 2),
            ("P03", "เด็กปวชสาม", "ปวช.3", "ปวช.3/1", 3),
            ("S01", "เด็กปวสหนึ่งทวิ", "ปวส.1", "ปวส.1/2 (ทวิภาคี)", 1),
            ("S02", "เด็กปวสสอง", "ปวส.2", "ปวส.2/1", 2),
            ("B01", "เด็กทลบหนึ่ง", "ทล.บ.1", "ทล.บ.1/1", 1),
            ("B02", "เด็กทลบสอง", "ทล.บ.2", "ทล.บ.2/1", 2),
        ]
        for code, name, edu, cls, yr in cohort:
            self.db.add_student(
                student_code=code,
                full_name=name,
                education_level=edu,
                class_group=cls,
                year_level=yr,
                total_fee=950.0,
            )

    def test_compute_student_promotion_rules(self):
        r1 = compute_student_promotion("ปวช.1", "ปวช.1/1", 1)
        self.assertEqual((r1["action"], r1["to_education_level"], r1["to_class_group"], r1["to_year_level"]), ("PROMOTE", "ปวช.2", "ปวช.2/1", 2))

        r2 = compute_student_promotion("ปวช.2", "ปวช.2/3", 2)
        self.assertEqual((r2["action"], r2["to_education_level"], r2["to_class_group"], r2["to_year_level"]), ("PROMOTE", "ปวช.3", "ปวช.3/3", 3))

        r3 = compute_student_promotion("ปวส.1", "ปวส.1/2 (ทวิภาคี)", 1)
        self.assertEqual((r3["action"], r3["to_education_level"], r3["to_class_group"], r3["to_year_level"]), ("PROMOTE", "ปวส.2", "ปวส.2/2 (ทวิภาคี)", 2))

        g1 = compute_student_promotion("ปวช.3", "ปวช.3/1", 3, graduate_top_levels=True)
        self.assertEqual(g1["action"], "GRADUATE")

        g2 = compute_student_promotion("ปวส.2", "ปวส.2/1", 2, graduate_top_levels=True)
        self.assertEqual(g2["action"], "GRADUATE")

        s1 = compute_student_promotion("ปวช.3", "ปวช.3/1", 3, graduate_top_levels=False)
        self.assertEqual(s1["action"], "SKIP")

    def test_preview_and_execute_promotion_preserves_financial_history(self):
        self._seed_cohort()
        # Issue receipts for graduating students P03 and S02 before promoting
        self.db.issue_flexible_receipt(
            student_code="P03",
            line_items=[{"item_name": "ค่าเทอม ปวช.3", "quantity": 1, "unit_price": 950.0}],
            payment_method="เงินสด",
            actor="admin",
            cashier_name="ครู",
            term_code="1/2569",
            receipt_no_override="GRAD-001",
        )
        self.db.issue_flexible_receipt(
            student_code="S02",
            line_items=[{"item_name": "ค่าเทอม ปวส.2", "quantity": 1, "unit_price": 950.0}],
            payment_method="เงินสด",
            actor="admin",
            cashier_name="ครู",
            term_code="1/2569",
            receipt_no_override="GRAD-002",
        )

        # Preview does NOT mutate DB
        preview = self.db.preview_promote_students(academic_year="2570", graduate_top_levels=True)
        self.assertFalse(preview["executed"])
        self.assertEqual(preview["total_active"], 7)
        self.assertEqual(preview["promoted_count"], 4)
        self.assertEqual(preview["graduated_count"], 3)
        self.assertEqual(preview["skipped_count"], 0)
        self.assertEqual(preview["promotion_summary"]["ปวช.1 -> ปวช.2"], 1)
        self.assertEqual(preview["promotion_summary"]["ปวช.2 -> ปวช.3"], 1)
        self.assertEqual(preview["promotion_summary"]["ปวส.1 -> ปวส.2"], 1)
        self.assertEqual(preview["graduation_summary"]["ปวช.3"], 1)
        self.assertEqual(preview["graduation_summary"]["ปวส.2"], 1)
        self.assertEqual(self.db.get_student_by_code("P01")["education_level"], "ปวช.1")

        # dry_run=True also makes no mutations
        dry = self.db.promote_students(academic_year="2570", dry_run=True)
        self.assertFalse(dry["executed"])
        self.assertEqual(self.db.get_student_by_code("P01")["education_level"], "ปวช.1")

        # Execute promotion atomically
        result = self.db.promote_students(actor="admin", role="ADMIN", academic_year="2570", graduate_top_levels=True)
        self.assertTrue(result["executed"])
        self.assertEqual(result["promoted_count"], 4)
        self.assertEqual(result["graduated_count"], 3)

        # Verify promoted levels & room suffixes
        p01 = self.db.get_student_by_code("P01")
        self.assertEqual((p01["education_level"], p01["class_group"], p01["year_level"]), ("ปวช.2", "ปวช.2/1", 2))
        p02 = self.db.get_student_by_code("P02")
        self.assertEqual((p02["education_level"], p02["class_group"], p02["year_level"]), ("ปวช.3", "ปวช.3/3", 3))
        s01 = self.db.get_student_by_code("S01")
        self.assertEqual((s01["education_level"], s01["class_group"], s01["year_level"]), ("ปวส.2", "ปวส.2/2 (ทวิภาคี)", 2))
        b01 = self.db.get_student_by_code("B01")
        self.assertEqual((b01["education_level"], b01["class_group"], b01["year_level"]), ("ทล.บ.2", "ทล.บ.2/1", 2))

        # Verify graduated students marked GRADUATED & excluded from default active list
        p03 = self.db.get_student_by_code("P03")
        self.assertEqual(p03["academic_status"], "GRADUATED")
        self.assertEqual(p03["graduated_year"], "2570")
        s02 = self.db.get_student_by_code("S02")
        self.assertEqual(s02["academic_status"], "GRADUATED")

        active_codes = {s["student_code"] for s in self.db.get_students()}
        all_codes = {s["student_code"] for s in self.db.get_students(include_graduated=True)}
        self.assertEqual(active_codes, {"P01", "P02", "S01", "B01"})
        self.assertEqual(all_codes, {"P01", "P02", "P03", "S01", "S02", "B01", "B02"})

        # Verify financial history (receipts + enrollments) of graduated students is 100% preserved!
        self.assertIsNotNone(self.db.get_receipt_by_no("GRAD-001"))
        self.assertIsNotNone(self.db.get_receipt_by_no("GRAD-002"))
        self.assertEqual(self.db.get_student_enrollment("P03", "1/2569")["payment_status"], "PAID")
        self.assertEqual(self.db.get_student_enrollment("S02", "1/2569")["payment_status"], "PAID")

        # Opening a new term after graduation skips graduated students cleanly!
        next_term = self.db.open_new_academic_term("1/2570", academic_year="2570")
        self.assertEqual(next_term["active_students"], 4)
        self.assertEqual(next_term["skipped_graduated"], 3)
        self.assertIsNone(self.db.get_student_enrollment("P03", "1/2570"))
        self.assertEqual(self.db.get_student_enrollment("P01", "1/2570")["payment_status"], "UNPAID")

        # Audit chain remains intact and recorded STUDENT_PROMOTE
        audit_res = self.db.verify_audit_integrity()
        self.assertTrue(audit_res[0])
        logs = self.db.get_audit_logs(limit=20)
        self.assertTrue(any(l["action"] == "STUDENT_PROMOTE" for l in logs))


# ==============================================================================
# Requirement #1 + UI Integration: Live Config Propagation, Settings Dropdown & Modals
# ==============================================================================
class TestUILiveSyncAndAcademicYearModals(unittest.TestCase):
    """Tests MainWindow live propagation, Settings TERM dropdown live sync, modals, and dynamic reset."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="spvc_ui_sync_")
        self.db_path = os.path.join(self.tmp_dir, "test_ui.db")
        self.db = DatabaseManager(self.db_path)
        self.session = UserSession(
            user_id=1,
            username="admin",
            full_name="ผู้ดูแลระบบ",
            role="ADMIN",
            department="งานการเงิน",
        )
        self.config = get_default_config(datetime.date(2026, 5, 1))
        self.config["setup_completed"] = True
        self.config["tutorial_completed"] = True
        self.config["auto_backup_on_exit"] = False
        self.config["default_export_folder"] = self.tmp_dir
        self.root = _get_module_root()

    def tearDown(self):
        for child in list(self.root.winfo_children()):
            try:
                child.destroy()
            except Exception:
                pass
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    @staticmethod
    def _get_dropdown_values(widget):
        if hasattr(widget, "_values"):
            return list(widget._values)
        return list(widget.cget("values"))

    @patch("ui.views.save_config")
    @patch("ui.views.messagebox.showinfo")
    @patch("ui.views.messagebox.askyesno", return_value=True)
    def test_main_window_on_config_updated_updates_sidebar_and_all_open_views(
        self, _mock_yesno, _mock_info, _mock_save_cfg
    ):
        # Build a live MainWindow shell without entering mainloop()
        host = ctk.CTkToplevel(self.root)
        host.withdraw()
        mw = MainWindow(self.db, self.session, self.config, root=host)
        with patch.object(host, "mainloop", return_value=None):
            mw.show()

        # Open multiple views so they are cached in MainWindow._view_cache
        for tab_key in ("dashboard", "pos", "batch_pos", "students", "receipts", "gallery", "settings"):
            mw.switch_tab(tab_key)

        settings_view = mw._view_cache["settings"]
        pos_view = mw._view_cache["pos"]
        batch_view = mw._view_cache["batch_pos"]
        dash_view = mw._view_cache["dashboard"]
        students_view = mw._view_cache["students"]
        receipts_view = mw._view_cache["receipts"]

        # Ensure DB has new term 2/2570 and update config via Settings Tab 1
        self.db.add_option("TERM", "2/2570")
        settings_view.on_config_updated()
        settings_view.ent_book.delete(0, "end")
        settings_view.ent_book.insert(0, "8888")
        settings_view.ent_fiscal_year.delete(0, "end")
        settings_view.ent_fiscal_year.insert(0, "2570")
        settings_view.term_var.set("2/2570")

        settings_view.save_general_config()

        # 1. Sidebar bottom badge updated immediately
        badge_text = mw.lbl_bottom_meta.cget("text")
        self.assertIn("เล่มที่ 8888", badge_text)
        self.assertIn("ภาคเรียน 2/2570", badge_text)

        # 2. All open views updated their term_var and dropdown options immediately without restart
        self.assertEqual(pos_view.term_var.get(), "2/2570")
        self.assertIn("2/2570", self._get_dropdown_values(pos_view.opt_term))

        self.assertEqual(batch_view.term_var.get(), "2/2570")
        self.assertIn("2/2570", self._get_dropdown_values(batch_view.opt_term))

        self.assertEqual(dash_view.selected_term_var.get(), "2/2570")
        self.assertIn("2/2570", self._get_dropdown_values(dash_view.opt_term))

        self.assertEqual(students_view.term_var.get(), "2/2570")
        self.assertIn("2/2570", self._get_dropdown_values(students_view.opt_flt_term))

        self.assertIn("2/2570", self._get_dropdown_values(receipts_view.opt_term))

        # 3. Re-entrancy guard prevents recursive loops when on_config_updated fires
        mw._propagating_config_update = True
        mw.on_config_updated()  # Should return safely without raising or recursing
        mw._propagating_config_update = False

        mw.on_close()
        host.destroy()

    @patch("ui.views.save_config")
    @patch("ui.views.messagebox.showinfo")
    @patch("ui.views.messagebox.askyesno", return_value=True)
    def test_settings_dropdown_term_crud_refreshes_tab1_immediately(
        self, _mock_yesno, _mock_info, _mock_save_cfg
    ):
        parent_notified = []
        view = SettingsAndBackupView(
            self.root,
            self.db,
            self.session,
            self.config,
            on_config_updated=lambda: parent_notified.append(True),
        )
        view.pack()

        # Open Tab 3 (Dropdowns) and select TERM category
        view.switch_settings_tab("dropdowns")
        term_cat_label = [lbl for lbl, code in view.category_labels.items() if code == "TERM"][0]
        view.opt_cat_var.set(term_cat_label)
        view.refresh_dropdown_table()

        # ADD a new TERM -> Tab 1's opt_term immediately contains it!
        view.ent_new_opt.delete(0, "end")
        view.ent_new_opt.insert(0, "3/2579")
        view.add_dropdown_option()
        self.assertIn("3/2579", self._get_dropdown_values(view.opt_term))
        self.assertGreaterEqual(len(parent_notified), 1)

        # EDIT that TERM -> Tab 1's opt_term immediately reflects the renamed value!
        view._selected_dropdown_val = "3/2579"
        view.ent_new_opt.delete(0, "end")
        view.ent_new_opt.insert(0, "พิเศษ/2579")
        view.update_dropdown_option()
        tab1_vals = self._get_dropdown_values(view.opt_term)
        self.assertIn("พิเศษ/2579", tab1_vals)
        self.assertNotIn("3/2579", tab1_vals)

        # DELETE that TERM -> Tab 1's opt_term immediately removes it!
        view._selected_dropdown_val = "พิเศษ/2579"
        view.ent_new_opt.delete(0, "end")
        view.ent_new_opt.insert(0, "พิเศษ/2579")
        view.delete_dropdown_option()
        self.assertNotIn("พิเศษ/2579", self._get_dropdown_values(view.opt_term))

    @patch("ui.views.save_config")
    @patch("ui.views.messagebox.showinfo")
    @patch("ui.views.messagebox.askyesno", return_value=True)
    def test_settings_reset_defaults_uses_dynamic_buddhist_year(
        self, _mock_yesno, _mock_info, _mock_save_cfg
    ):
        view = SettingsAndBackupView(self.root, self.db, self.session, self.config)
        view.pack()

        _FixedDateTime._fixed_now = datetime.datetime(2030, 5, 10, 8, 0, 0)
        with patch.object(cfg_mod.datetime, "datetime", _FixedDateTime):
            view.reset_general_config_defaults()

        self.assertEqual(view.ent_fiscal_year.get().strip(), "2573")
        self.assertEqual(view.term_var.get().strip(), "1/2573")
        self.assertEqual(self.config["fiscal_year"], "2573")
        self.assertEqual(self.config["current_semester"], "1/2573")

    @patch("ui.views.save_config")
    @patch("ui.views.messagebox.showinfo")
    @patch("ui.views.messagebox.askyesno", return_value=True)
    def test_open_new_term_and_promote_modals_end_to_end(
        self, _mock_yesno, _mock_info, _mock_save_cfg
    ):
        # Seed known student cohort and mark one student PAID in 1/2569
        self.db.open_new_academic_term("1/2569", academic_year="2569")
        self.db.add_student("M001", "เด็กหนึ่ง", education_level="ปวช.1", class_group="ปวช.1/1", year_level=1, total_fee=950.0)
        self.db.add_student("M003", "เด็กสาม", education_level="ปวช.3", class_group="ปวช.3/1", year_level=3, total_fee=950.0)
        self.db.issue_flexible_receipt(
            student_code="M001",
            line_items=[{"item_name": "ค่าเทอม", "quantity": 1, "unit_price": 950.0}],
            payment_method="เงินสด",
            actor="admin",
            cashier_name="ครู",
            term_code="1/2569",
            receipt_no_override="MOD-0001",
        )

        notified = []
        stu_view = StudentAndFeeCatalogView(
            self.root,
            self.db,
            self.session,
            self.config,
            on_config_updated=lambda: notified.append(True),
        )
        stu_view.pack()

        # 1. Open New Term Modal -> confirm opening 2/2569
        term_modal = stu_view.open_new_term_modal()
        term_modal.ent_new_term.delete(0, "end")
        term_modal.ent_new_term.insert(0, "2/2569")
        term_modal.ent_new_year.delete(0, "end")
        term_modal.ent_new_year.insert(0, "2569")
        term_modal.confirm_action()

        self.assertEqual(self.config["current_semester"], "2/2569")
        self.assertEqual(self.db.get_active_term_code(), "2/2569")
        self.assertEqual(self.db.get_student_enrollment("M001", "2/2569")["payment_status"], "UNPAID")
        self.assertEqual(self.db.get_student_enrollment("M001", "1/2569")["payment_status"], "PAID")
        self.assertEqual(stu_view.term_var.get(), "2/2569")
        self.assertGreaterEqual(len(notified), 1)

        # 2. Promote Students Modal -> preview then confirm
        promo_modal = stu_view.open_promote_students_modal()
        self.assertTrue(hasattr(promo_modal, "preview_data"))
        self.assertGreaterEqual(promo_modal.preview_data["promoted_count"], 1)
        self.assertGreaterEqual(promo_modal.preview_data["graduated_count"], 1)
        promo_modal.confirm_action()

        self.assertEqual(self.db.get_student_by_code("M001")["education_level"], "ปวช.2")
        self.assertEqual(self.db.get_student_by_code("M003")["academic_status"], "GRADUATED")


if __name__ == "__main__":
    unittest.main()
