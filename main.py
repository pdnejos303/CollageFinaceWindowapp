import os
import sys

if sys.platform == "win32":
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-Monitor DPI Aware
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("spvc.collegefinance.godapp.2")
    except Exception:
        pass

from core.config import get_app_data_dir, get_db_path, load_config
from core.database import DatabaseManager
from ui.notifications import patch_tkinter_messagebox
from ui.login_window import LoginWindow
from ui.main_window import MainWindow

# Apply modern dialog theme to all popups
patch_tkinter_messagebox()


SINGLE_INSTANCE_MUTEX_NAME = "SPVC_SmartReceipt_Mutex"
_single_instance_handle = None  # kept alive for the whole process lifetime


def acquire_single_instance_mutex(name: str = SINGLE_INSTANCE_MUTEX_NAME):
    """
    Creates a named Windows mutex so installers (Inno Setup AppMutex) can detect a running app.
    Does NOT block additional launches. Returns the handle (also stored in a module global),
    or None on non-Windows / on any failure.
    """
    global _single_instance_handle
    if sys.platform != "win32":
        return None
    if _single_instance_handle:
        return _single_instance_handle
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        handle = kernel32.CreateMutexW(None, False, name)
        if handle:
            _single_instance_handle = handle
        return _single_instance_handle
    except Exception:
        return None


class DummyStream:
    def write(self, *args, **kwargs): pass
    def flush(self, *args, **kwargs): pass
    def reconfigure(self, *args, **kwargs): pass


if sys.stdout is None:
    sys.stdout = DummyStream()
    sys.stderr = DummyStream()
else:
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass


class CollegeFinanceGodApp:
    """Single-Window Application Controller for SPVC Smart Tuition & Receipt System."""

    def __init__(self):
        self.app_data_dir = get_app_data_dir()
        self.config = load_config(self.app_data_dir)
        self.db_path = get_db_path(self.app_data_dir)
        self.db = DatabaseManager(self.db_path, self.config.get("database_url", ""))
        cfg_term = str(self.config.get("current_semester") or "").strip()
        if cfg_term and hasattr(self.db, "get_active_term_code") and hasattr(self.db, "switch_active_term"):
            try:
                if self.db.get_active_term_code() != cfg_term:
                    self.db.switch_active_term(cfg_term, create_if_missing=True, actor="SYSTEM", role="SYSTEM")
            except Exception:
                pass

    def run(self):
        if not self.config.get("setup_completed", False):
            from ui.setup_wizard import run_setup_wizard_if_needed
            if not run_setup_wizard_if_needed(self.db, self.config, self.app_data_dir):
                return

        import customtkinter as ctk

        ctk.set_appearance_mode("Light")
        ctk.set_default_color_theme("blue")
        root = ctk.CTk()
        college_name = self.config.get("college_name", "วิทยาลัยอาชีวศึกษาสุพรรณบุรี")
        try:
            while True:
                login_win = LoginWindow(self.db, college_name, root=root)
                session = login_win.show()
                if session is None:
                    break

                should_relogin = False

                def _on_logout():
                    nonlocal should_relogin
                    should_relogin = True

                main_win = MainWindow(
                    self.db, session, self.config, on_logout=_on_logout, root=root
                )
                main_win.show()
                if not should_relogin:
                    break
        finally:
            try:
                if root.winfo_exists():
                    root.destroy()
            except Exception:
                pass


def main():
    acquire_single_instance_mutex()
    try:
        app = CollegeFinanceGodApp()
        app.run()
    except Exception as e:
        import traceback
        import tkinter.messagebox as mb
        tb = traceback.format_exc()
        try:
            log_dir = os.path.join(get_app_data_dir(), "data")
            os.makedirs(log_dir, exist_ok=True)
            with open(os.path.join(log_dir, "startup_error.log"), "a", encoding="utf-8") as f:
                f.write(f"\nSTARTUP ERROR:\n{tb}\n")
        except Exception:
            pass
        mb.showerror("เกิดข้อผิดพลาดในการเริ่มต้นโปรแกรม", f"ไม่สามารถเปิดโปรแกรมได้:\n{e}\n\n{tb}")


if __name__ == "__main__":
    main()
