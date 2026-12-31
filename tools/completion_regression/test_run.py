"""Exercise discovery and exit status with disposable tools, never a real runner."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

RUN = Path(__file__).with_name("run.py").resolve()
GOOD = """
import unittest
class Receipt(unittest.TestCase):
    def test_case(self):
        pass
"""


class Discovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.tool = self.root / "tools/commercial_inputs"
        self.tool.mkdir(parents=True)
        self.module = self.tool / "test_inputs.py"
        self.module.write_text(GOOD)

    def invoke(self, tool="commercial_inputs", *, success=False):
        result = subprocess.run([sys.executable, "-IBS", RUN, tool], cwd=self.root,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.assertEqual(result.returncode == 0, success, result.stdout)
        return result.stdout

    def test_inventory(self):
        self.invoke(success=True)
        other = self.tool / "test_extra.py"
        other.write_text("raise RuntimeError('should never import')")
        self.assertIn("test_extra.py", self.invoke())
        other.unlink()
        self.module.unlink()
        self.assertIn("test_inputs.py", self.invoke())

    def test_ignore_unlisted_package(self):
        package = self.tool / "unreviewed"
        package.mkdir()
        (package / "__init__.py").write_text("raise RuntimeError('unexpected import')")
        self.invoke(success=True)

    def test_package_cannot_replace_reviewed_file(self):
        package = self.tool / "test_inputs"
        package.mkdir()
        (package / "__init__.py").write_text(GOOD)
        self.module.write_text(GOOD.replace("pass", "self.fail('reviewed file ran')"))
        self.assertIn("reviewed file ran", self.invoke())

    def test_load_hook_cannot_exit_successfully(self):
        self.module.write_text(GOOD + "\ndef load_tests(*args): raise SystemExit(0)\n")
        self.assertIn("exited before completing", self.invoke())

    def test_parent_filters_runner_and_data_variables(self):
        keys = ("ROM_RUNNER", "BOOT_TRACE", "SAVE_TRACE_RUNNER", "LATE_RUNNER",
                "FOCUS_RUNNER", "LATE_LOGS", "LATE_EXTRA", "PANEL")
        self.module.write_text("import os\n" + GOOD.replace(
            "pass", f"self.assertFalse(set({keys!r}).intersection(os.environ))"))
        # Use the real parent process with a one-tool inventory.
        script = f"""
import sys
sys.path.insert(0, {str(RUN.parent)!r})
import run
run.OFFLINE = {{"commercial_inputs": "inputs"}}
run.main()
"""
        result = subprocess.run([sys.executable, "-IBS", "-c", script], cwd=self.root,
                                env={**os.environ, **dict.fromkeys(keys, "synthetic")},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Ran 1 test", result.stdout)

    def test_empty_error_failure_and_skip(self):
        for content, signal in (("", "no tests"), ("import no_such_dependency", "ModuleNotFoundError"),
                                ("raise SystemExit(0)", "exited before completing"),
                                ("self.fail()", "FAIL"), ("self.skipTest('why')", "skipped")):
            with self.subTest(content=content):
                if content.startswith("self."):
                    content = GOOD.replace("pass", content)
                self.module.write_text(content)
                self.assertIn(signal, self.invoke())

    def test_excluded_class_and_stale_selector(self):
        folder = self.tool.with_name("boot_trace")
        folder.mkdir()
        path = folder / "test_boot_trace.py"
        path.write_text(GOOD + GOOD.replace("Receipt", "BootTrace").replace("pass", "self.fail()"))
        self.invoke("boot_trace", success=True)
        path.write_text(GOOD)
        self.assertIn("BootTrace", self.invoke("boot_trace"))
