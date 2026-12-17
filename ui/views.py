"""
Compatibility facade re-exporting all modular SPVC views and shared helpers.

Individual views now live in focused modules for readability and maintainability:
- ui/view_helpers.py            : shared widgets, modals, export/gallery helpers
- ui/pos_view.py                : SmartReceiptPOSView
- ui/students_view.py           : StudentAndFeeCatalogView
- ui/receipt_register_view.py   : ReceiptRegisterView
- ui/settings_view.py           : SettingsAndBackupView
- ui/course_registration_view.py: CourseRegistrationView
"""

from tkinter import filedialog, messagebox  # noqa: F401 (re-exported for callers & test patches)

from core.config import save_config  # noqa: F401
from ui.components import (  # noqa: F401
    ask_receipt_number_resolution,
    open_document_file,
)
from ui.course_registration_view import CourseRegistrationView  # noqa: F401
from ui.notifications import show_toast  # noqa: F401
from ui.pos_view import SmartReceiptPOSView  # noqa: F401
from ui.receipt_register_view import ReceiptRegisterView  # noqa: F401
from ui.settings_view import SettingsAndBackupView  # noqa: F401
from ui.students_view import StudentAndFeeCatalogView  # noqa: F401
from ui.view_helpers import (  # noqa: F401
    ConfigNotifyMixin,
    TEMPLATE_STYLE_OPTIONS,
    _center_modal_over_parent,
    _extract_first_synced_path,
    _format_payment_status_th,
    _get_term_options_with_active,
    _invoke_open_in_gallery,
    _open_new_academic_term_dialog,
    _open_promote_students_dialog,
    _safe_sync_batch_receipt_images,
    _safe_sync_single_receipt_image,
    _style_label_from_code,
    _suggest_next_academic_term,
    create_centered_modal,
    export_document_auto,
    get_default_vc_fee_preset,
    make_dropdown,
    make_entry,
)

__all__ = [
    "TEMPLATE_STYLE_OPTIONS",
    "ConfigNotifyMixin",
    "CourseRegistrationView",
    "ReceiptRegisterView",
    "SettingsAndBackupView",
    "SmartReceiptPOSView",
    "StudentAndFeeCatalogView",
    "ask_receipt_number_resolution",
    "create_centered_modal",
    "export_document_auto",
    "filedialog",
    "get_default_vc_fee_preset",
    "make_dropdown",
    "make_entry",
    "messagebox",
    "open_document_file",
    "save_config",
    "show_toast",
]
