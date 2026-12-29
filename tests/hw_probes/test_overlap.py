"""Offline fail-closed tests for the standalone SI fixture."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check_overlap as pin
import overlap as probe
import run


class Overlap(unittest.TestCase):
    def test_synthetic_domains(self):
        for warm in (False, True):
            for pipeline in (False, True):
                rows = probe.expected(pipeline, warm)
                result = probe.diagnose(rows, pipeline, warm)
                self.assertEqual(result["unresolved"], 0)
                self.assertTrue(result["cleanup"])
                if pipeline and warm:
                    self.assertEqual(result["outcome"], "entry-refused")
                    self.assertEqual(rows[:3], [1, 8, 0])
                    self.assertEqual(rows[3:29], [0xDEADBEEF]*26)
                elif pipeline:
                    self.assertEqual(result["outcome"], "busy-reissue")
                    self.assertEqual(rows[6:11], [1, 0, 1, 4096, 2])
                    self.assertEqual(rows[18:23], [1, 1, 9, 4104, 2])
                    self.assertEqual(rows[27:], [8, 0, 0, 8, 0])
                else:
                    self.assertEqual(result["outcome"], "completed-before-reissue")
                    self.assertEqual(rows[18:23], [4096, 0, 4096, 4096, 2])
                for i in range(32):
                    bad = rows.copy()
                    bad[i] ^= 1
                    self.assertEqual(probe.diagnose(bad, pipeline, warm)["outcome"], "invalid")

    def test_transport_and_cleanup(self):
        values = probe.expected(True, False)
        rows = [(seq, cid, i, 0, 0, 0, v, 0)
                for seq, ((cid, i), v) in enumerate(zip(probe.KEYS, values), 1)]
        self.assertEqual(probe.observations(rows), values)
        for bad in (rows[:-1], rows[::-1], [rows[0][:-1] + (1,), *rows[1:]]):
            with self.assertRaises(ValueError):
                probe.observations(bad)
        for i in (29, 30, 31):
            bad = values.copy()
            bad[i] |= 3
            self.assertFalse(probe.diagnose(bad, True, False)["cleanup"])
        for wrong in (values[:-1], [True]*32, [-1]*32):
            with self.assertRaises(ValueError):
                probe.diagnose(wrong, True, False)

    def test_no_registration_after_failed_leg(self):
        self.assertNotIn(probe.PROFILE, run.PLATFORM)
        with tempfile.TemporaryDirectory() as d, patch.object(run, "run", side_effect=ValueError):
            with self.assertRaises(ValueError):
                probe.leg(Path("absent"), Path(d), Path(d) / "out", False, False)
        self.assertNotIn(probe.PROFILE, run.GROUPS)

    def test_command_sites_and_abort_paths(self):
        words = pin.WORDS
        stores = [(pin.BASE + 4*i, w & 65535, w >> 16 & 31) for i, w in enumerate(words)
                  if w >> 21 == 0b10101101000]  # SW through t0, the SI base
        self.assertEqual([off for _, off, _ in stores], [24, 0, 4, 24, 0, 4, 4, 24, 24])
        self.assertEqual([(pc, reg) for pc, off, reg in stores if off == 4],
                         [(0x800007C0, 12), (0x80000974, 12), (0x80000990, 12)])
        self.assertEqual(words.count(0x3C0C1FC0), 1)
        self.assertEqual(words.count(0x340E4000), 4)
        self.assertEqual(words[:6], [0x4025, 0x42800060, 0x15000003, 0, 0x03E00008, 0])
        stages = [words[i+1] & 65535 for i, w in enumerate(words)
                  if w >> 26 in (4, 5) and pin.BASE + 4*(i+1+(w & 65535)) == pin.CLEANUP]
        self.assertEqual(stages, [1, 2, 3, *range(10, 23), *range(24, 30)])

    def test_kernel_and_emulator_envelope(self):
        lines = ["80000690 <probe_overlap>:"]
        lines.extend(f"{pin.BASE + 4*i:08x}: {word:08x}" for i, word in enumerate(pin.WORDS))
        dis = "\n".join([*lines, "80000af4 <probe_overlap_end>:"])
        image = bytearray(0x1290) + pin.KERNEL
        with self.assertRaisesRegex(ValueError, "EMUX image"):
            pin.check_image(dis, image)
        for i in range(0x1290, len(image), 4):
            image[i] ^= 1
            with self.assertRaisesRegex(ValueError, "machine words"):
                pin.check_image(dis, image)
            image[i] ^= 1
        for bad in (dis + "\n" + dis, dis.replace("ad0c0004", "ad0c0010"),
                    dis.replace("80000990:", "80000994:"), dis.replace("80000690 <", "80000694 <")):
            with self.assertRaisesRegex(ValueError, "symbols|disassembly"):
                pin.check_image(bad, image)
