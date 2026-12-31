"""Corrupt one artifact at a time in disposable copies of real receipts."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from tools.late_progress.report import HERE, SUBJECTS, verify


@unittest.skipUnless(os.getenv("LATE_LOGS") and os.getenv("PANEL"), "set LATE_LOGS and PANEL")
class Receipt(unittest.TestCase):
    def test_integrity(self):
        ordinary = Path(os.environ["LATE_LOGS"])
        panel = Path(os.environ["PANEL"])
        hashes = json.loads((HERE / "reference.json").read_text())
        target = SUBJECTS[0] + ".20000000"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copyfile(panel / "subset.json", root / "subset.json")
            shutil.copyfile(panel / target, root / target)
            altered = (ordinary / target).read_bytes().replace(b"LAST ", b"FAIL ", 1)
            self.assertNotEqual(altered, (ordinary / target).read_bytes())
            with self.assertRaisesRegex(ValueError, "wrong panel"):
                verify(root, ordinary, {target: hashes[target]})
            (root / target).write_bytes(altered)
            with self.assertRaisesRegex(ValueError, "different diagnostic"):
                verify(panel, root, hashes)
            with self.assertRaisesRegex(ValueError, "different C1 projection"):
                verify(root, ordinary, hashes)
            (root / "subset.json").write_bytes((root / "subset.json").read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "wrong C1 subset"):
                verify(root, ordinary, hashes)

    @unittest.skipUnless(os.getenv("LATE_EXTRA"), "set LATE_EXTRA to the sensitivity logs")
    def test_capacity(self):
        from tools.late_progress.supplement import CHAMELEON, YOSHI, intervention
        root = Path(os.environ["LATE_EXTRA"])
        logs = Path(os.environ["LATE_LOGS"])
        games = json.loads((Path(os.environ["PANEL"]) / "subset.json").read_bytes())["rows"]
        for slug in (CHAMELEON, YOSHI):
            name = slug + ".1000000000"
            source = root / (name + ".ee16")
            game = dict(games[slug], cic_seed=games[slug]["full"]["cic_seed"])
            ordinary = (logs / name).read_bytes()
            if slug == CHAMELEON:
                for old, new in ((b"EDGE 6556487", b"EDGE 6556488"),
                                 (b"DMA 23439009", b"DMA 23439008"),
                                 (b"PACKET 23439437 0", b"PACKET 23439437 1"),
                                 (b"TRAP 23440431", b"TRAP 23440430")):
                    changed = ordinary.replace(old, new, 1)
                    self.assertNotEqual(changed, ordinary)
                    with self.subTest(tag=old), self.assertRaisesRegex(ValueError, "early event"):
                        intervention(source, changed, "ee16", 10**9, game)
            _, result, _, _ = intervention(source, ordinary, "ee16", 10**9, game)
            if slug == CHAMELEON:
                self.assertEqual(result["first_changed_event"],
                                 dict(cycle=25004904, ordinary=[["DMA", 7, 3]], ee16=[]))
                self.assertEqual(result["first_changed_cycle"], 25004904)
                self.assertEqual(result["first_changed_vi_cycle"], 25312071)
                self.assertEqual([v[1] for v in result["vectors"]], [11, 11])
                self.assertEqual(result["tlb_refills"], 0)
            else:
                self.assertEqual(result["first_changed_event"]["cycle"], 100664631)
                self.assertEqual(result["unique_fb_crcs"], 36)
                self.assertEqual(result["frame_changes"], 37)
                self.assertEqual(result["ordinary"]["unique_fb_crcs"], 3)
                self.assertEqual(result["ordinary"]["frame_changes"], 3)
