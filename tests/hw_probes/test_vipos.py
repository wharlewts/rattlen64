"""Validate position controls, all signed terms, linked kernels and packets."""
from copy import deepcopy
from itertools import product
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

import check_vipos as check
from check_viwidth import INTERVAL
from run import GROUPS
from test_viwidth import block, lines, sample
from viiso import STUDIES as ISO
from vipos import STUDIES, contrast, decode_words, summarize
from viwidth import STUDIES as WIDTH
from viwidth_transport import decode_log, packet


def panel(study, delta, extras=(0, 0, 0)):
    raw = {}
    for suffix in ("", "-silent"):
        rows = [decode_words(study, sample(study, delta, n), "pipeline") for n in extras]
        raw[study.group+suffix] = dict(samples=rows, contrasts=contrast(study, rows))
    return dict(pipeline=raw)


class PositionTests(unittest.TestCase):
    def test_ranges_and_width(self):
        reserved = set()
        for first, base, counts in GROUPS.values():
            reserved.update((first, *range(base, base+len(counts)-1)))
        for other in [*WIDTH.values(), *ISO.values()]:
            reserved.update(cid for cid, _ in other.keys)
        for key, study in STUDIES.items():
            self.assertNotIn(study.group, GROUPS)
            cases = {cid for cid, _ in study.keys}
            self.assertEqual(len(cases), 18)
            self.assertEqual(len(set(study.keys)), 128)
            self.assertTrue(cases.isdisjoint(reserved))
            reserved.update(cases)
            a, b = study.full, study.reduced
            self.assertEqual((a >> 16, b & 1023), (108, 748))
            self.assertEqual(study.header[-1], 0x200)
            for value in (a, b):
                width = (value & 1023) - (value >> 16)
                self.assertEqual(width*study.header[-1], int(key)*1024)
            self.assertGreater(b >> 16, a >> 16)

    @unittest.skipUnless(shutil.which("mips-linux-gnu-gcc"), "needs MIPS cross tools")
    def test_cross_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["make", "-s", "-f", "Makefile", "-f", "Makefile.vipos",
                            "BUILD_DIR="+tmp, "vipos-images", "viwidth-images", "viscale-images"],
                           cwd=Path(__file__).resolve().parent, check=True, timeout=120)
            for key, study in STUDIES.items():
                roms = [check.load(key, Path(tmp)/(study.group+suffix)) for suffix in ("", "-silent")]
                self.assertNotEqual(*roms)

    def test_code_mutations(self):
        labels = "800006a0 <probe_viwidth>:\n80000a80 <viwidth_loop>:\n80000d64 <probe_viwidth_end>:\n"
        for key, study in STUDIES.items():
            kernel = check.kernel(key)
            self.assertEqual(len(kernel), 433*4)
            self.assertEqual(kernel[0x3e0:0x490], INTERVAL)
            words = struct.unpack(">433I", kernel)
            writes = [w & 65535 for w in words if w >> 26 == 43 and w >> 21 & 31 == 16]
            self.assertEqual(writes, [4, 36, 36, 4])
            for i, pos in enumerate(range(114, 226, 7)):
                h = ((words[pos] & 65535) << 16) | (words[pos+1] & 65535)
                self.assertEqual(h, sample(study)[12+7*i])
            rom = bytearray(0x12a0)+kernel
            self.assertEqual(check.check_image(key, labels, rom), check.BASE)
            with self.assertRaises(ValueError):
                check.check_image("240" if key == "160" else "160", labels, rom)
            for i in range(0x12a0, len(rom), 4):
                rom[i+3] ^= 1
                with self.assertRaises(ValueError):
                    check.check_image(key, labels, rom)
                rom[i+3] ^= 1
            with self.assertRaises(ValueError):
                check.check_image(key, labels.replace("a80", "a84"), rom)

    def test_signed_extrema(self):
        for study in STUDIES.values():
            rows = panel(study, -200, (-5, 0, 5))["pipeline"][study.group]["samples"]
            for bank in contrast(study, rows):
                indices = (2, 5, 3, 4) if bank["cpu_bank"] == 2 else (13, 10, 12, 11)
                cells = [[s["visits"][i][3] for s in rows] for i in indices]
                values = [(a-b, c-d, a-c, b-d, (a-b)-(c-d)) for a, b, c, d in product(*cells)]
                for i, key in enumerate(("left", "right", "same_left_minus_right",
                                         "other_left_minus_right", "interaction")):
                    series = [v[i] for v in values]
                    self.assertEqual(bank[key]["bounds"], [min(series), max(series)])
                self.assertEqual(bank["interaction"]["bounds"], [-220, -180])
                self.assertEqual(bank["interaction"]["paired"], [-200]*3)
                self.assertTrue(bank["interaction"]["excludes_zero"])
                self.assertFalse(bank["other_left_minus_right"]["excludes_zero"])

    def test_band_and_control_gates(self):
        for study in STUDIES.values():
            for d in (-257, -256, 0, 256, 257):
                expected = "prediction supported" if abs(d) <= 256 else "prediction contradicted"
                self.assertEqual(summarize(study, panel(study, d)), expected)
            self.assertEqual(summarize(study, panel(study, 250, (-5, 0, 5))), "unresolved")
            self.assertEqual(summarize(study, panel(study, 0, (0,))), "diagnostic only")
            data = panel(study, 0)
            profile = data["pipeline"][study.group+"-silent"]
            bad = sample(study)
            bad[-1] = 1
            profile["samples"][0] = decode_words(study, bad, "pipeline")
            profile["contrasts"] = contrast(study, profile["samples"])
            self.assertIsNone(profile["contrasts"][0]["interaction"]["excludes_zero"])
            self.assertEqual(summarize(study, data), "invalid controls")
            edited = deepcopy(data)
            edited["pipeline"][study.group]["contrasts"][0]["interaction"]["paired"][0] += 1
            with self.assertRaises(ValueError):
                summarize(study, edited)
            profile["samples"][0]["failures"] = []
            with self.assertRaises(ValueError):
                summarize(study, data)

    def test_controls_and_transport(self):
        for name, study in STUDIES.items():
            raw = sample(study)
            self.assertFalse(decode_words(study, raw, "pipeline")["failures"])
            self.assertFalse(decode_words(study, sample(study, default=True), "default")["failures"])
            for i in (*range(10), *range(122, 128)):
                bad = raw.copy()
                bad[i] ^= 1
                self.assertTrue(decode_words(study, bad, "pipeline")["failures"])
            for i in range(10, 122, 7):
                for idx, mask in ((0, 1<<20), (1, 2), (1, 1<<10), (1, 1<<20), (2, 1<<16),
                                  (2, 1), (3, 1<<25), (4, 4096), (5, 1), (6, 1)):
                    bad = raw.copy()
                    bad[i+idx] ^= mask
                    self.assertTrue(decode_words(study, bad, "pipeline")["failures"])
            blob = block(study, raw)
            with self.assertRaises(ValueError):
                packet(STUDIES["240" if name == "160" else "160"], 7, 1, blob)
            pre = b"RATTLEN64_PIPELINE enabled\nRATTLEN64_WARM_PRIMER steps=100\n"
            trailer = lines(b"N64P ", blob)+b"NEMU64_DONE reason=emux_exit steps=3000 end\n"
            for silent in (True, False):
                ck = b"" if silent else lines(b"N64C ", block(study, raw, ck=True))
                decoded = decode_log(study, pre+ck+trailer, 7, True, silent, "pipeline")
                self.assertFalse(decoded["failures"])
                with self.assertRaises(ValueError):
                    decode_log(study, pre+ck+trailer, 7, True, not silent, "pipeline")


if __name__ == "__main__":
    unittest.main()
