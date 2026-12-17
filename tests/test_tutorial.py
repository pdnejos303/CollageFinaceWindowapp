"""
Automated tests for the Thai interactive onboarding & tutorial system:
- core/config.py (tutorial_completed default & persistence)
- ui/tutorial_overlay.py (TutorialWelcomeDialog, TutorialOverlay, InteractiveTutorialManager)
- ui/main_window.py (first-launch trigger, sidebar button, navigation wiring)
"""

import os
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

from core.config import DEFAULT_CONFIG, load_config, save_config
from core.database import DatabaseManager
from core.models import UserSession

try:
    from test_ui_suite import get_module_root
except ImportError:
    from tests.test_ui_suite import get_module_root
from ui.main_window import MainWindow
from ui.tutorial_overlay import (
    TUTORIAL_STEPS,
    InteractiveTutorialManager,
    TutorialOverlay,
    TutorialStep,
    TutorialWelcomeDialog,
)


class BaseTutorialTestCase(unittest.TestCase):
    @property
    def root(self):
        return get_module_root()

    def tearDown(self):
        r = get_module_root()
        for child in list(r.winfo_children()):
            try:
                child.destroy()
            except Exception:
                pass


class TestTutorialConfig(unittest.TestCase):
    def test_default_config_contains_tutorial_completed_false(self):
        self.assertIn("tutorial_completed", DEFAULT_CONFIG)
        self.assertIs(DEFAULT_CONFIG["tutorial_completed"], False)

    def test_save_and_load_tutorial_completed(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg = load_config(tmpdir)
            self.assertFalse(cfg["tutorial_completed"])

            cfg["tutorial_completed"] = True
            self.assertTrue(save_config(cfg, tmpdir))

            reloaded = load_config(tmpdir)
            self.assertTrue(reloaded["tutorial_completed"])


class TestTutorialStepsAndFiltering(unittest.TestCase):
    def test_all_tutorial_steps_match_main_window_nav_keys(self):
        db = MagicMock()
        session = UserSession(1, "staff", "เจ้าหน้าที่", "STAFF", "การเงิน")
        mw = MainWindow(db, session, dict(DEFAULT_CONFIG))
        valid_keys = {k for k, _ in mw.nav_items_config}

        self.assertGreaterEqual(len(TUTORIAL_STEPS), 8)
        for step in TUTORIAL_STEPS:
            self.assertIn(step.page_key, valid_keys)
            self.assertTrue(step.title.strip())
            self.assertTrue(step.description.strip())

    def test_filter_steps_excludes_registration_when_disabled(self):
        steps = InteractiveTutorialManager.filter_steps(
            TUTORIAL_STEPS,
            visible_pages=None,
            user_role="STAFF",
            config={"show_course_registration": False},
        )
        page_keys = {s.page_key for s in steps}
        self.assertNotIn("registration", page_keys)
        self.assertIn("dashboard", page_keys)

    def test_filter_steps_includes_registration_when_enabled(self):
        steps = InteractiveTutorialManager.filter_steps(
            TUTORIAL_STEPS,
            visible_pages=None,
            user_role="STAFF",
            config={"show_course_registration": True},
        )
        page_keys = {s.page_key for s in steps}
        self.assertIn("registration", page_keys)

    def test_filter_steps_respects_visible_pages_and_roles(self):
        custom_steps = [
            TutorialStep("s1", "dashboard", "หน้าหลัก", "1", "desc"),
            TutorialStep("s2", "pos", "POS", "2", "desc", allowed_roles=("ADMIN",)),
            TutorialStep("s3", "settings", "ตั้งค่า", "3", "desc"),
        ]
        staff_steps = InteractiveTutorialManager.filter_steps(
            custom_steps,
            visible_pages=["dashboard", "pos"],
            user_role="STAFF",
        )
        self.assertEqual([s.step_id for s in staff_steps], ["s1"])

        admin_steps = InteractiveTutorialManager.filter_steps(
            custom_steps,
            visible_pages=["dashboard", "pos"],
            user_role="ADMIN",
        )
        self.assertEqual([s.step_id for s in admin_steps], ["s1", "s2"])


class TestTutorialWelcomeDialog(BaseTutorialTestCase):
    def test_welcome_dialog_start_callback(self):
        started = []
        cfg = {"tutorial_completed": False}
        dlg = TutorialWelcomeDialog(
            parent=self.root,
            on_start=lambda: started.append(True),
            config=cfg,
        )
        dlg._handle_start()
        self.assertEqual(dlg.result, "start")
        self.assertEqual(started, [True])
        self.assertFalse(cfg["tutorial_completed"])

    def test_welcome_dialog_skip_persists_when_dont_ask_checked(self):
        skipped = []
        cfg = {"tutorial_completed": False}
        dlg = TutorialWelcomeDialog(
            parent=self.root,
            on_skip=lambda dont_ask: skipped.append(dont_ask),
            config=cfg,
        )
        dlg.dont_ask_var.set(True)
        dlg._handle_skip()
        self.assertEqual(dlg.result, "skip")
        self.assertEqual(skipped, [True])
        self.assertTrue(cfg["tutorial_completed"])

    def test_welcome_dialog_skip_does_not_persist_when_unchecked(self):
        skipped = []
        cfg = {"tutorial_completed": False}
        dlg = TutorialWelcomeDialog(
            parent=self.root,
            on_skip=lambda dont_ask: skipped.append(dont_ask),
            config=cfg,
        )
        dlg.dont_ask_var.set(False)
        dlg._handle_skip()
        self.assertEqual(dlg.result, "skip")
        self.assertEqual(skipped, [False])
        self.assertFalse(cfg["tutorial_completed"])

    def test_welcome_dialog_destroy_does_not_raise_on_pending_after_callbacks(self):
        errors = []
        orig_handler = self.root.report_callback_exception
        self.root.report_callback_exception = lambda exc, val, tb: errors.append((exc, val))
        try:
            dlg = TutorialWelcomeDialog(
                parent=self.root,
                on_start=lambda: None,
                config={"tutorial_completed": False},
            )
            dlg._handle_start()
            # Trigger any pending after callbacks / idle tasks
            self.root.update()
            # Also verify guarded methods on destroyed dialog do not raise
            dlg._revert_withdraw_after_windows_set_titlebar_color()
            dlg.focus_set()
            dlg.destroy()
        finally:
            self.root.report_callback_exception = orig_handler

        self.assertEqual(errors, [], f"Unexpected Tk callback errors: {errors}")

    def test_welcome_dialog_does_not_grab_when_parent_unviewable_and_releases_on_destroy(self):
        hidden_parent = ctk.CTkToplevel(self.root)
        hidden_parent.withdraw()
        hidden_parent.update_idletasks()
        try:
            dlg = TutorialWelcomeDialog(
                parent=hidden_parent,
                on_start=lambda: None,
                config={"tutorial_completed": False},
            )
            self.assertIsNone(self.root.grab_current())
            dlg.destroy()
            self.assertIsNone(self.root.grab_current())
        finally:
            try:
                hidden_parent.destroy()
            except Exception:
                pass


class TestInteractiveTutorialManager(BaseTutorialTestCase):
    def _sample_steps(self):
        return [
            TutorialStep("step1", "dashboard", "ภาพรวม", "หัวข้อ 1", "คำอธิบาย 1", target_attr="box1"),
            TutorialStep("step2", "dashboard", "ภาพรวม", "หัวข้อ 2", "คำอธิบาย 2"),
            TutorialStep("step3", "pos", "POS", "หัวข้อ 3", "คำอธิบาย 3"),
        ]

    def test_navigation_prev_next_jump_and_complete_persistence(self):
        navigated = []
        completed = []
        cfg = {"tutorial_completed": False}

        box1 = ctk.CTkFrame(self.root, width=120, height=40)
        box1.pack()
        self.root.update_idletasks()

        mgr = InteractiveTutorialManager(
            root=self.root,
            navigate_callback=navigated.append,
            config=cfg,
            on_complete=lambda: completed.append(True),
            widget_resolver=lambda step: box1 if step.target_attr == "box1" else None,
            steps=self._sample_steps(),
        )

        self.assertTrue(mgr.start())
        self.assertTrue(mgr.is_active)
        self.assertIsInstance(mgr.overlay, TutorialOverlay)
        self.assertEqual(mgr.current_index, 0)
        self.assertEqual(navigated, ["dashboard"])

        # Step 2 is also on dashboard -> should not re-trigger navigate_callback
        mgr.next_step()
        self.assertEqual(mgr.current_index, 1)
        self.assertEqual(navigated, ["dashboard"])

        # Step 3 switches to pos
        mgr.next_step()
        self.assertEqual(mgr.current_index, 2)
        self.assertEqual(navigated, ["dashboard", "pos"])

        # Back to step 2 switches back to dashboard
        mgr.prev_step()
        self.assertEqual(mgr.current_index, 1)
        self.assertEqual(navigated, ["dashboard", "pos", "dashboard"])

        # Jump to last step and complete via next_step()
        mgr.go_to_step(2)
        self.assertEqual(mgr.current_index, 2)
        mgr.next_step()

        self.assertFalse(mgr.is_active)
        self.assertIsNone(mgr.overlay)
        self.assertTrue(cfg["tutorial_completed"])
        self.assertEqual(completed, [True])

    def test_skip_persists_completion_and_tears_down_overlay(self):
        skipped = []
        cfg = {"tutorial_completed": False}
        mgr = InteractiveTutorialManager(
            root=self.root,
            config=cfg,
            on_skip=lambda: skipped.append(True),
            steps=self._sample_steps(),
        )
        mgr.start()
        mgr.skip()

        self.assertFalse(mgr.is_active)
        self.assertIsNone(mgr.overlay)
        self.assertTrue(cfg["tutorial_completed"])
        self.assertEqual(skipped, [True])

    def test_overlay_root_method_not_shadowed_and_buttons_work(self):
        cfg = {"tutorial_completed": False}
        mgr = InteractiveTutorialManager(
            root=self.root,
            config=cfg,
            steps=self._sample_steps(),
        )
        self.assertTrue(mgr.start())
        overlay = mgr.overlay
        self.assertIsNotNone(overlay)

        # tkinter.Misc._root() must remain callable and return the Tk root
        self.assertTrue(callable(overlay._root))
        self.assertIs(overlay._root(), self.root._root())

        # Dispatching Tk events and invoking overlay buttons must not raise TypeError
        errors = []
        orig_handler = self.root.report_callback_exception
        self.root.report_callback_exception = lambda exc, val, tb: errors.append((exc, val))
        try:
            overlay.btn_next.event_generate("<Enter>")
            overlay.btn_next.invoke()
            self.assertEqual(mgr.current_index, 1)

            overlay.btn_prev.invoke()
            self.assertEqual(mgr.current_index, 0)

            overlay._step_dots[2].invoke()
            self.assertEqual(mgr.current_index, 2)

            overlay.btn_skip.invoke()
            self.assertFalse(mgr.is_active)
            self.root.update_idletasks()
        finally:
            self.root.report_callback_exception = orig_handler

        self.assertEqual(errors, [], f"Unexpected Tk callback errors: {errors}")

    def test_overlay_escape_key_dismisses_tutorial_and_scrim(self):
        host = ctk.CTkToplevel(self.root)
        host.attributes("-alpha", 0.0)
        host.deiconify()
        host.geometry("900x600+40+40")
        host.update()
        host.focus_force()

        cfg = {"tutorial_completed": False}
        mgr = InteractiveTutorialManager(
            root=host,
            config=cfg,
            steps=self._sample_steps(),
        )
        try:
            self.assertTrue(mgr.start())
            scrim_ref = mgr.overlay._scrim
            host.focus_force()
            host.update()
            host.event_generate("<Escape>")
            host.update_idletasks()
            self.assertFalse(mgr.is_active)
            self.assertIsNone(mgr.overlay)
            if scrim_ref is not None:
                self.assertFalse(scrim_ref.winfo_exists())
        finally:
            if mgr.is_active:
                mgr.stop()
            try:
                host.destroy()
            except Exception:
                pass

    def test_spotlight_dim_panels_ring_fonts_anchoring_and_click_anywhere(self):
        host = ctk.CTkToplevel(self.root)
        host.deiconify()
        host.geometry("1200x800+40+40")
        host.update()
        host.update_idletasks()

        target = ctk.CTkFrame(host, width=260, height=70)
        target.place(x=80, y=60)
        host.update_idletasks()

        cfg = {"tutorial_completed": False}
        mgr = InteractiveTutorialManager(
            root=host,
            config=cfg,
            widget_resolver=lambda step: target if step.target_attr == "box1" else None,
            steps=self._sample_steps(),
        )
        try:
            self.assertTrue(mgr.start())
            overlay = mgr.overlay
            self.assertIsNotNone(overlay)

            # 1. Semi-transparent scrim + rounded spotlight ring (or fallback panels)
            if overlay._scrim_supported:
                self.assertIsNotNone(overlay._scrim)
                self.assertIsNotNone(overlay._scrim_canvas)
                self.assertTrue(overlay._scrim.winfo_exists())
                self.assertAlmostEqual(float(overlay._scrim.attributes("-alpha")), overlay.SCRIM_ALPHA, places=2)
                self.assertTrue(overlay._scrim_canvas.find_withtag("backdrop"))
                self.assertTrue(overlay._scrim_canvas.find_withtag("spotlight"))
                self.assertTrue(overlay._scrim_canvas.find_withtag("card_cutout"))
            else:
                self.assertEqual(len(overlay._dim_panels), 4)
                self.assertEqual(len(overlay._highlight_bars), 4)
                self.assertTrue(any(p.winfo_manager() == "place" for p in overlay._dim_panels))
                self.assertTrue(all(b.winfo_manager() == "place" for b in overlay._highlight_bars))

            # 2. Dark fog backdrop & large high-contrast white text, spread-out layout
            self.assertGreaterEqual(overlay.SCRIM_ALPHA, 0.80)
            self.assertEqual(overlay.cget("fg_color"), overlay.FOG_BG)
            self.assertEqual(overlay.lbl_title.cget("text_color"), overlay.TEXT_WHITE)
            self.assertEqual(overlay.lbl_description.cget("text_color"), overlay.TEXT_SOFT_WHITE)
            self.assertGreaterEqual(overlay.lbl_title.cget("font")[1], 22)
            self.assertGreaterEqual(overlay.lbl_description.cget("font")[1], 16)
            self.assertGreaterEqual(overlay.lbl_tips.cget("font")[1], 15)
            self.assertGreaterEqual(overlay.CARD_WIDTH, 720)
            self.assertGreaterEqual(overlay.lbl_title.cget("wraplength"), 600)
            self.assertIn("คลิกที่ใดก็ได้เพื่อไปต่อ", overlay.lbl_click_hint.cget("text"))

            # 3. Overlay sits in consistent bottom-right home when target does not overlap it
            host.update_idletasks()
            card_x = overlay.winfo_x()
            card_y = overlay.winfo_y()
            expected_w = (
                round(overlay._apply_widget_scaling(overlay.CARD_WIDTH))
                if hasattr(overlay, "_apply_widget_scaling")
                else overlay.CARD_WIDTH
            )
            self.assertGreaterEqual(card_x, 276, f"Expected overlay clear of sidebar, got x={card_x}")
            self.assertGreaterEqual(card_y, 200, f"Expected overlay in bottom-right home, got y={card_y}")
            self.assertAlmostEqual(overlay.winfo_width(), expected_w, delta=2)

            # Small target in bottom-right -> overlay moves cleanly to top-right (never sidebar)
            br_x, br_y = overlay._compute_card_position(
                1200, 800, overlay.CARD_WIDTH, 380, (700, 450, 350, 220)
            )
            self.assertGreaterEqual(br_x, 276)
            self.assertLessEqual(br_y, 100)

            # Large workspace target -> overlay stays in bottom-right home (never (16, 16))
            lg_x, lg_y = overlay._compute_card_position(
                1280, 800, overlay.CARD_WIDTH, 400, (264, 165, 985, 635)
            )
            self.assertEqual((lg_x, lg_y), (1280 - overlay.CARD_WIDTH - 28, 800 - 400 - 28))

            # 4. Clicking dimmed scrim advances to next step; prev button does not double-fire
            host.update()
            scrim_ref = overlay._scrim
            dim_refs = list(overlay._dim_panels)
            bar_refs = list(overlay._highlight_bars)
            if overlay._scrim_supported and overlay._scrim_canvas is not None:
                overlay._scrim_canvas.event_generate("<Button-1>", x=10, y=10)
            else:
                overlay._dim_panels[1]._canvas.event_generate("<Button-1>")
            host.update()
            self.assertEqual(mgr.current_index, 1)

            overlay.lbl_description._label.event_generate("<Button-1>")
            host.update()
            self.assertEqual(mgr.current_index, 2)

            overlay.btn_prev.invoke()
            self.assertEqual(mgr.current_index, 1)

            # 5. Completing / skipping cleans up scrim, dim panels & highlight bars
            mgr.skip()
            self.assertFalse(mgr.is_active)
            if scrim_ref is not None:
                self.assertFalse(scrim_ref.winfo_exists())
            self.assertFalse(any(p.winfo_exists() for p in dim_refs))
            self.assertFalse(any(b.winfo_exists() for b in bar_refs))
        finally:
            if mgr.is_active:
                mgr.stop()
            try:
                host.destroy()
            except Exception:
                pass


    def test_preload_sequence_hides_before_navigation_and_waits_for_ready(self):
        events = []
        cfg = {"tutorial_completed": False}
        mgr = InteractiveTutorialManager(
            root=self.root,
            navigate_callback=lambda key: events.append(("navigate", key)),
            page_ready_callback=lambda: events.append(("ready",)),
            config=cfg,
            steps=self._sample_steps(),
        )
        orig_overlay_cls = TutorialOverlay
        with patch("ui.tutorial_overlay.TutorialOverlay", wraps=orig_overlay_cls) as mock_cls:
            self.assertTrue(mgr.start())
            self.assertTrue(mock_cls.called)

        # Verify step 0 called navigate then ready before finishing start
        self.assertEqual(events[:2], [("navigate", "dashboard"), ("ready",)])

        # Instrument overlay methods for step transition to pos
        overlay = mgr.overlay
        orig_begin = overlay.begin_transition
        orig_show = overlay.show_step

        def wrapped_begin():
            events.append(("begin_transition",))
            return orig_begin()

        def wrapped_show(*args, **kwargs):
            events.append(("show_step", kwargs.get("step").step_id))
            return orig_show(*args, **kwargs)

        overlay.begin_transition = wrapped_begin
        overlay.show_step = wrapped_show

        events.clear()
        mgr.go_to_step(2)  # switches from dashboard -> pos
        self.assertEqual(
            events,
            [
                ("begin_transition",),
                ("navigate", "pos"),
                ("ready",),
                ("show_step", "step3"),
            ],
        )
        mgr.stop()

    def test_rapid_and_reentrant_stepping_cancels_stale_jobs_and_lands_on_latest_step(self):
        events = []
        cfg = {"tutorial_completed": False}
        mgr = InteractiveTutorialManager(
            root=self.root,
            navigate_callback=lambda key: events.append(("navigate", key)),
            page_ready_callback=lambda: events.append(("ready",)),
            config=cfg,
            steps=self._sample_steps(),
        )
        self.assertTrue(mgr.start())
        overlay = mgr.overlay
        self.assertIsNotNone(overlay)

        # Schedule synthetic pending timers on both manager and overlay to verify cancellation
        stale_fired = []
        mgr_job = self.root.after(50, lambda: stale_fired.append("mgr"))
        ov_job = overlay.after(50, lambda: stale_fired.append("overlay"))
        mgr._pending_after_ids.append(mgr_job)
        overlay._pending_after_ids.append(ov_job)

        # Simulate a re-entrant step jump triggered mid-navigation (e.g. rapid click during switch)
        orig_nav = mgr.navigate_callback

        def reentrant_nav(key):
            orig_nav(key)
            if key == "dashboard":
                # Rapidly jump to step 2 (pos) while step 0/1 navigation is in flight
                mgr.go_to_step(2)

        mgr.navigate_callback = reentrant_nav
        events.clear()
        mgr._last_page_key = "pos"
        mgr.go_to_step(0)

        # Must settle on step 2 (pos), not stale step 0 (dashboard)
        self.assertEqual(mgr.current_index, 2)
        self.assertEqual(mgr.current_step.step_id, "step3")
        self.assertEqual(overlay.lbl_title.cget("text"), "หัวข้อ 3")
        self.assertEqual(mgr._pending_after_ids, [])
        self.assertEqual(overlay._pending_after_ids, [])

        self.root.update()
        self.assertEqual(stale_fired, [])
        mgr.stop()

    def test_flush_ui_rendering_flushes_deferred_card_batches(self):
        from ui.tutorial_overlay import flush_ui_rendering

        frame = ctk.CTkFrame(self.root, width=200, height=120)
        frame.pack()
        rendered = []
        frame._pending_cards = ["a", "b"]
        frame._card_after_id = frame.after(500, lambda: rendered.append("late"))
        frame._render_card_batch = lambda: rendered.append(frame._pending_cards.pop(0))

        flush_ui_rendering(frame)
        self.assertEqual(rendered, ["a", "b"])
        self.assertEqual(frame._pending_cards, [])
        self.assertIsNone(frame._card_after_id)
        frame.destroy()


class TestMainWindowTutorialIntegration(BaseTutorialTestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_tutorial_main.db")
        self.db = DatabaseManager(self.db_path)
        self.session = UserSession(1, "admin", "ผู้ดูแลระบบ", "ADMIN", "การเงิน")
        self.config = dict(DEFAULT_CONFIG)
        self.config["auto_backup_on_exit"] = False
        self.config["tutorial_completed"] = False

    def _build_minimal_main_window(self):
        main = MainWindow(self.db, self.session, self.config)
        main.root = self.root
        main.nav_buttons = {}
        for k, full in main.nav_items_config:
            btn = ctk.CTkButton(self.root, text=full)
            main.nav_buttons[k] = btn
        main.content_area = ctk.CTkFrame(self.root)
        main.content_area.pack(fill="both", expand=True)
        return main

    def test_visible_tutorial_pages_respects_show_course_registration(self):
        main = self._build_minimal_main_window()
        self.config["show_course_registration"] = False
        self.assertNotIn("registration", main.get_visible_tutorial_pages())

        self.config["show_course_registration"] = True
        self.assertIn("registration", main.get_visible_tutorial_pages())

    def test_start_tutorial_navigates_main_window_and_saves_config(self):
        main = self._build_minimal_main_window()
        main.switch_tab("dashboard")

        with patch("ui.main_window.save_config", return_value=True) as mock_save:
            started = main.start_tutorial()
            self.assertTrue(started)
            self.assertIsNotNone(main.tutorial_manager)
            self.assertTrue(main.tutorial_manager.is_active)
            self.assertEqual(main.tutorial_manager.page_ready_callback, main.ensure_page_ready)
            self.assertEqual(main.current_tab_key, "dashboard")

            # Advance until we reach POS page
            while main.tutorial_manager.current_step.page_key == "dashboard":
                main.tutorial_manager.next_step()

            self.assertEqual(main.current_tab_key, "pos")

            # Skip tutorial -> persists tutorial_completed=True
            main.tutorial_manager.skip()
            self.assertTrue(self.config["tutorial_completed"])
            mock_save.assert_called_once_with(self.config)

    def test_maybe_show_tutorial_welcome_only_when_not_completed(self):
        main = self._build_minimal_main_window()

        self.config["tutorial_completed"] = True
        main._maybe_show_tutorial_welcome()
        self.assertIsNone(main._welcome_dialog)

        self.config["tutorial_completed"] = False
        dlg = main.show_tutorial_welcome()
        self.assertIsInstance(dlg, TutorialWelcomeDialog)
        dlg._handle_start()
        self.assertIsNotNone(main.tutorial_manager)
        self.assertTrue(main.tutorial_manager.is_active)
        main.tutorial_manager.stop()

    def test_first_launch_schedules_after_450_and_sidebar_button_toggles(self):
        main = MainWindow(self.db, self.session, self.config)
        scheduled = []

        fake_root = MagicMock()
        fake_root.after.side_effect = lambda ms, fn: scheduled.append((ms, fn))

        with (
            patch("ui.main_window.ctk.set_appearance_mode"),
            patch("ui.main_window.ctk.set_default_color_theme"),
            patch("ui.main_window.ctk.StringVar", return_value=MagicMock()),
            patch("ui.main_window.SearchableDropdown", return_value=MagicMock()),
            patch("ui.main_window.ctk.CTk", return_value=fake_root),
            patch("ui.main_window.ctk.CTkFrame", return_value=MagicMock()),
            patch("ui.main_window.ctk.CTkScrollableFrame", return_value=MagicMock()),
            patch("ui.main_window.ctk.CTkLabel", side_effect=lambda *a, **kw: MagicMock()),
            patch("ui.main_window.ctk.CTkButton", side_effect=lambda *a, **kw: MagicMock()),
            patch("ui.main_window.IconManager.set_window_icon"),
            patch("ui.main_window.IconManager.get_icon", return_value=None),
            patch.object(main, "_build_top_header"),
            patch.object(main, "switch_tab"),
            patch.object(main, "refresh_nav_visibility"),
        ):
            main.show()
            main.toggle_sidebar()
            main.btn_tutorial.configure.assert_called_with(text="❓")
            main.toggle_sidebar()
            main.btn_tutorial.configure.assert_called_with(text="❓ สอนใช้งาน")

        self.assertTrue(
            any(ms == 450 and fn == main._maybe_show_tutorial_welcome for ms, fn in scheduled),
            f"Expected after(450, _maybe_show_tutorial_welcome), got {scheduled}",
        )
        self.assertIsNotNone(main.btn_tutorial)

    def test_all_tutorial_steps_resolve_actual_view_target_widgets(self):
        self.config["show_course_registration"] = True
        main = self._build_minimal_main_window()

        with patch("ui.main_window.save_config", return_value=True):
            started = main.start_tutorial()
            self.assertTrue(started)
            mgr = main.tutorial_manager
            self.assertEqual(len(mgr.steps), len(TUTORIAL_STEPS))

            for idx, step in enumerate(mgr.steps):
                mgr.go_to_step(idx)
                resolved = main._resolve_tutorial_widget(step)
                self.assertIsNotNone(
                    resolved,
                    f"Step {step.step_id} ({step.page_key}.{step.target_attr}) resolved to None",
                )
                self.assertNotIn(
                    resolved,
                    main.nav_buttons.values(),
                    f"Step {step.step_id} fell back to sidebar nav_button instead of {step.target_attr}",
                )
                self.assertIsNot(
                    resolved,
                    main.content_area,
                    f"Step {step.step_id} fell back to content_area instead of {step.target_attr}",
                )
                expected_widget = getattr(main.current_view, step.target_attr, None)
                self.assertIs(
                    resolved,
                    expected_widget,
                    f"Step {step.step_id} expected {step.target_attr} on {type(main.current_view).__name__}",
                )

            mgr.stop()

    def test_all_10_steps_stable_card_position_and_step2_visible(self):
        self.config["show_course_registration"] = True
        host = ctk.CTkToplevel(self.root)
        host.attributes("-alpha", 0.0)
        host.deiconify()
        host.geometry("1280x800+20+20")
        host.update()

        main = MainWindow(self.db, self.session, self.config)
        main.root = host
        sidebar = ctk.CTkFrame(host, width=240)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        main.nav_buttons = {}
        for k, full in main.nav_items_config:
            btn = ctk.CTkButton(sidebar, text=full)
            main.nav_buttons[k] = btn
        main.content_area = ctk.CTkFrame(host)
        main.content_area.pack(side="left", fill="both", expand=True)
        host.update_idletasks()

        try:
            with patch("ui.main_window.save_config", return_value=True):
                self.assertTrue(main.start_tutorial())
                mgr = main.tutorial_manager
                overlay = mgr.overlay
                self.assertEqual(len(mgr.steps), len(TUTORIAL_STEPS))

                expected_w = (
                    round(overlay._apply_widget_scaling(overlay.CARD_WIDTH))
                    if hasattr(overlay, "_apply_widget_scaling")
                    else overlay.CARD_WIDTH
                )
                xs = []
                widths = []
                for idx, step in enumerate(mgr.steps):
                    mgr.go_to_step(idx)
                    host.update_idletasks()
                    x = overlay.winfo_x()
                    w = overlay.winfo_width()
                    xs.append(x)
                    widths.append(w)
                    self.assertGreaterEqual(
                        x, 276, f"Step {step.step_id} placed card over sidebar at x={x}"
                    )
                    self.assertAlmostEqual(w, expected_w, delta=2)
                    if step.step_id == "dashboard_analytics":
                        target = main._resolve_tutorial_widget(step)
                        box = overlay._get_spotlight_box(target)
                        self.assertIsNotNone(box)
                        self.assertGreaterEqual(
                            box[3], 100, f"Step 2 spotlight height too small: {box}"
                        )

                self.assertTrue(all(x == xs[0] for x in xs), f"Card x jumped across steps: {xs}")
                self.assertTrue(all(abs(w - expected_w) <= 2 for w in widths), f"Unexpected widths: {widths} vs {expected_w}")
                mgr.stop()
        finally:
            try:
                host.destroy()
            except Exception:
                pass


if __name__ == "__main__":
    unittest.main()
