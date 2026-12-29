"""Independent checks for matched-span pairs and the frozen ±256 decision rule."""
from copy import deepcopy
import struct
import unittest

import check_viiso as check
from check_viwidth import INTERVAL
from test_viwidth import block, lines, sample
from viiso import BAND, SPAN160, SPAN240, STUDIES, contrast, decode_words, summarize
from viiso_study import cases
from viwidth_transport import decode_log, packet


class MatchedTests(unittest.TestCase):
    def test_matched_geometry(self):
        self.assertTrue(set(SPAN160.keys).isdisjoint(SPAN240.keys))
        for key, study in STUDIES.items():
            for word in (study.full, study.reduced):
                width = (word & 1023) - 108
                increment = word >> 10
                self.assertEqual(width * increment, int(key) * 1024)
            self.assertEqual(study.full & 1023, 748)
            self.assertEqual(study.reduced >> 10, 512)
            words = sample(study)
            for i in range(10, 122, 14):
                self.assertEqual(words[i], words[i+7])
                self.assertEqual({words[i+2], words[i+9]}, {study.full, study.reduced})
            self.assertFalse(decode_words(study, words, "hardware")["failures"])
            for i in range(10, 122, 7):
                for offset, mask in ((0, 1 << 20), (1, 2), (1, 1<<10), (1, 2<<20),
                                     (2, 1), (2, 1<<10), (3, 1<<24), (4, 4096), (5, 1), (6, 1)):
                    bad = words.copy()
                    bad[i+offset] ^= mask
                    self.assertTrue(decode_words(study, bad, "hardware")["failures"])
            for pos in (*range(10), *range(122,128)):
                bad = words.copy()
                bad[pos] ^= 1
                self.assertTrue(decode_words(study, bad, "hardware")["failures"])

    def test_threshold_and_universal_prediction(self):
        self.assertEqual(BAND, 256)
        for study in STUDIES.values():
            for diff, verdict in ((257, "positive"), (256, "inside band"), (0, "inside band"),
                                  (-256, "inside band"), (-257, "negative")):
                row = decode_words(study, sample(study, delta=diff), "hardware")
                self.assertEqual(contrast(study, [row])[0]["interaction"]["verdict"], verdict)
            rows = [decode_words(study, sample(study, delta=480, extra=x), "hardware")
                    for x in (-10,0,10)*2]
            report = summarize(study, rows)
            self.assertEqual(report["outcome"], "prediction supported")
            for item in report["normal"] + report["silent"]:
                self.assertEqual(item["interaction"]["paired"], [480]*3)
                self.assertEqual(item["interaction"]["bounds"], [440,520])
            rows[4] = decode_words(study, sample(study, delta=480, extra=300), "hardware")
            self.assertEqual(summarize(study, rows)["outcome"], "unresolved")
            rows[3:] = [decode_words(study, sample(study, delta=100), "hardware")]*3
            self.assertEqual(summarize(study, rows)["outcome"], "prediction contradicted")
            rows[0] = decode_words(study, sample(study, default=True), "hardware")
            self.assertEqual(summarize(study, rows)["outcome"], "invalid controls")
            changed = deepcopy(rows)
            changed[0]["failures"] = []
            with self.assertRaises(ValueError):
                summarize(study, changed)

    def test_image_boundaries(self):
        labels = "800006a0 <probe_viiso>:\n80000a80 <viiso_loop>:\n80000d94 <probe_viiso_end>:\n"
        for name, other in (("160", "240"), ("240", "160")):
            kernel = check.kernel(name)
            self.assertEqual(len(kernel), 445*4)
            self.assertEqual(kernel[0x3e0:0x490], INTERVAL)
            writes = [w & 0xffff for (w,) in struct.iter_unpack(">I", kernel)
                      if w >> 26 == 43 and w >> 21 & 31 == 16]
            self.assertEqual(writes, [4,36,48,36,48,4])
            rom = bytearray(0x12a0) + kernel
            self.assertEqual(check.check_image(name, labels, rom), check.BASE)
            with self.assertRaises(ValueError):
                check.check_image(other, labels, rom)
            for i in range(0x12a0, len(rom), 4):
                rom[i+3] ^= 1
                with self.subTest(pos=i, name=name), self.assertRaises(ValueError):
                    check.check_image(name, labels, rom)
                rom[i+3] ^= 1

    def test_study_separation(self):
        for study, other in ((SPAN160, SPAN240), (SPAN240, SPAN160)):
            schema = cases(study)
            self.assertEqual([(r["id"], r["index"]) for r in schema], study.keys)
            self.assertTrue(all(f"viiso_study.py {study.name} model" in r["replay_cmd"] for r in schema))
            words = sample(study)
            blob = block(study, words)
            self.assertEqual(packet(study, 7, 1, blob), words)
            with self.assertRaises(ValueError):
                packet(other, 7, 1, blob)
            header = b"RATTLEN64_PIPELINE enabled\nRATTLEN64_WARM_PRIMER steps=500\n"
            footer = b"NEMU64_DONE reason=emux_exit steps=3000 end\n"
            final = lines(b"N64P ", blob)
            normal = lines(b"N64C ", block(study, words, ck=True))
            self.assertFalse(decode_log(study, header+normal+final+footer, 7, True, False, "pipeline")["failures"])
            with self.assertRaises(ValueError):
                decode_log(study, header+normal+final+footer, 7, True, True, "pipeline")


if __name__ == "__main__":
    unittest.main()
