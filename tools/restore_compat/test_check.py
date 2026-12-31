"""Fast failure controls. The end-to-end probe requires the external archive."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.restore_compat import check


class RestoreChecks(unittest.TestCase):
    def test_drifted_template(self):
        for content in (b"", check.ANCHOR * 2, check.INSERT + check.ANCHOR):
            with self.subTest(content=content), self.assertRaises(ValueError):
                check.insert_copy(content)

    def test_precise_delta(self):
        before = {check.GENERATOR: check.ANCHOR, check.LIB: check.ANCHOR,
                  "core/PIN.json": b"pin", "other": b"unchanged"}
        copied = b"        self.bus.rdram_hidden.copy_from_slice(&base.bus.rdram_hidden);\n"
        after = {**before, check.GENERATOR: copied + check.ANCHOR,
                 check.LIB: copied + check.ANCHOR}
        check.verify_delta(before, after)
        for name in after:
            with self.subTest(name=name), self.assertRaises(ValueError):
                check.verify_delta(before, {**after, name: after[name] + b" "})
        with self.assertRaises(ValueError):
            check.verify_delta(before, {**after, "extra": b""})
        with self.assertRaises(ValueError):
            check.verify_delta(before, {k: v for k, v in after.items() if k != "other"})

    def test_no_worktrees_or_links(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".git").mkdir()
            with self.assertRaises(ValueError):
                check.read_files(root)
            (root / ".git").rmdir()
            (root / "scripts").symlink_to(root)
            with self.assertRaises(ValueError):
                check.read_files(root)

    def test_reject_revision_expressions(self):
        for rev in ["HEAD", "7ca736c", "--help", check.CANDIDATE + "^", "g" * 40]:
            with self.subTest(rev=rev), self.assertRaises(ValueError):
                check.sources(None, None, rev, "candidate")

    def test_reject_added_quoted_source(self):
        with TemporaryDirectory() as temp:
            env = check.git_env()

            def git(*args, data=b""):
                return subprocess.check_output(
                    ["git", *args], input=data, cwd=temp, env=env).decode().strip()

            git("init", "--quiet", "--template=")
            blob = git("hash-object", "-w", "--stdin", data=b"source")
            entries = "".join(f"100644 blob {blob}\t{name}\0" for name in ("lib.rt", "café.rt"))
            tree = git("mktree", "-z", data=entries.encode())
            for name in ("src", "n64", "crates"):
                tree = git("mktree", "-z", data=f"040000 tree {tree}\t{name}\0".encode())

            expected = check.manifest({"crates/n64/src/lib.rt": b"source"})
            with patch.dict(check.REFERENCE, {"candidate": (expected, None)}):
                with self.assertRaisesRegex(ValueError, "unexpected candidate Rattle sources"):
                    check.sources(temp, env, tree, "candidate")
