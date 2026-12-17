import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.config import append_error_log, get_error_log_path


class ErrorLogPathTests(unittest.TestCase):
    def test_path_is_under_data_dir_of_base_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = get_error_log_path(tmp)
            self.assertEqual(path, os.path.join(tmp, "data", "error_log.txt"))
            self.assertTrue(os.path.isdir(os.path.join(tmp, "data")))

    def test_append_writes_and_appends(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(append_error_log("one\n", tmp))
            self.assertTrue(append_error_log("two\n", tmp))
            with open(get_error_log_path(tmp), encoding="utf-8") as f:
                self.assertEqual(f.read(), "one\ntwo\n")

    def test_append_never_raises_on_unwritable_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocker = os.path.join(tmp, "data")
            with open(blocker, "w") as f:  # a file where the data dir should be
                f.write("x")
            self.assertFalse(append_error_log("boom", tmp))


class SingleInstanceMutexTests(unittest.TestCase):
    def test_mutex_helper_does_not_crash_and_is_idempotent(self):
        import main
        h1 = main.acquire_single_instance_mutex("SPVC_SmartReceipt_Mutex_Test")
        h2 = main.acquire_single_instance_mutex("SPVC_SmartReceipt_Mutex_Test")
        if sys.platform == "win32":
            self.assertTrue(h1)
            self.assertEqual(h1, h2)
        else:
            self.assertIsNone(h1)


if __name__ == "__main__":
    unittest.main()
