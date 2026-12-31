"""Run with python3 -B -m unittest discover -s tools/commercial_inputs."""

import contextlib
import csv
import hashlib
import inspect
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib

from tools import commercial_inputs as c1
from tools.commercial_inputs.__main__ import main


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fake_classifier():
    # A structurally matching source with a trap for accidental execution.
    lines = ['raise RuntimeError("never run")', 'def classify_game(r):']
    for line in inspect.getsource(c1.classify).splitlines()[2:]:
        lines.append(line + ', "note"' if line.lstrip().startswith("return ") else line)
    return "\n".join(lines).encode()


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name)
        self.script = root / "run_fleet.py"
        self.script.write_bytes(fake_classifier())
        self.manifest = root / "results_317.json"
        self.rom = root / "cart"
        self.pad = root / "test.pad"
        self.pad.write_bytes(b"ABCD")
        data = bytes.fromhex("80371240") + bytes(4092)
        self.rom.write_bytes(data)
        cic = f"CIC-UNKNOWN(0x{zlib.crc32(data[64:]):08X})"
        self.row = dict(slug="test", source="tas", movie_frames=1, filename="cart",
                        crc1="0x0", cic=cic, vi=101, sp_tasks_run=1, rdp_cmds=1,
                        unique_fb_crcs=1, stall_detected=False, exc_counts={"0": 1_000_000},
                        pc="0x0", status=c1.CLEAN, host="private-host")
        self.manifest.write_text(json.dumps(dict(games=[self.row])))
        identity = dict(rom=sha(data), pad=sha(b"ABCD"), format="80371240", header="00000000",
                        size=4096, frames=1.0, prior=1, slug="test", source="tas")
        self.identities = root / "identities.json"
        self.identities.write_text(json.dumps([identity], indent=2, sort_keys=True))
        self.args = ["--fleet", str(root), "--roms", str(root), "--pads", str(root),
                     "--identities", str(self.identities)]

    def invoke(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            result = main(self.args)
        self.assertNotIn(str(self.root), out.getvalue() + err.getvalue())
        self.assertNotIn("private-host", out.getvalue() + err.getvalue())
        if result:
            self.assertEqual(out.getvalue(), "")
            self.assertIn("subset", err.getvalue())
        return result, out.getvalue()

    def test_inventory_and_tampering(self):
        with patch.multiple(c1, STREAMS={"tas": 1}, CLASSIFIER=sha(self.script.read_bytes()),
                            MANIFEST=sha(self.manifest.read_bytes()),
                            IDENTITIES=sha(self.identities.read_bytes())), \
                patch.object(c1, "_history", return_value=({}, {})):
            result, output = self.invoke()
            self.assertEqual(result, 0)
            self.assertEqual(json.loads(output)["cases"]["test"]["pad_sha256"], sha(b"ABCD"))
            for path in (self.script, self.manifest, self.identities, self.rom, self.pad):
                with self.subTest(path=path.name):
                    data = path.read_bytes()
                    path.unlink()
                    self.assertEqual(self.invoke()[0], 1)
                    path.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
                    self.assertEqual(self.invoke()[0], 1)
                    path.write_bytes(data)

    def test_classifier_branch_drift(self):
        with self.assertRaisesRegex(ValueError, "logic differs"):
            c1._check_classifier(fake_classifier().replace(b"vi > 100", b"vi >= 100"))

    def test_thresholds(self):
        self.assertEqual(c1.classify(self.row), c1.CLEAN)
        for fields, expected in [
            (dict(vi=100), "Boot/CIC Blocker"),
            (dict(sp_tasks_run=0), "Boot/CIC Blocker"),
            (dict(rdp_cmds=0), "Active w/ Late Stall"),
            (dict(stall_detected=True), "Active w/ Late Stall"),
            (dict(exc_counts={"0": 1_000_001}), "IRQ Storm"),
            (dict(cic="CIC-6105", vi=0, sp_tasks_run=0, exc_counts={"0": 1_000_001}),
             "Boot/CIC Blocker"),
        ]:
            self.assertEqual(c1.classify(self.row | fields), expected)

    def test_duplicates_and_subsets(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            c1._inventory([self.row])
        for key in ("filename", "slug", "rom"):
            with self.assertRaisesRegex(ValueError, "duplicate " + key):
                c1._unique([{key: "a"}, {key: "a"}], key)

    def test_historical_join(self):
        with (c1.DOCS / "wave4-commercial.csv").open() as stream:
            rows = {r["slug"]: dict(r, original={"status": "rerun"}) for r in csv.DictReader(stream)}
        wave4, wave5 = c1._history(rows)
        self.assertEqual((len(wave4), len(wave5)), (40, 35))
        self.assertEqual(c1.Counter(r["status"] for r in wave5.values()),
                         {"IRQ Storm": 17, "Active w/ Late Stall": 10,
                          "Boot/CIC Blocker": 4, c1.CLEAN: 4})
        rows[next(iter(rows))]["pad_sha256"] = ""
        with self.assertRaisesRegex(ValueError, "historical input mismatch"):
            c1._history(rows)
