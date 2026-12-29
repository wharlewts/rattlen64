"""Pin the rejected refresh experiment and the four independent gates."""
from hashlib import sha256
import unittest

import refresh_compare as experiment


class Refresh(unittest.TestCase):
    def test_archive(self):
        self.assertEqual(sha256(experiment.ARCHIVE.read_bytes()).hexdigest(),
                         "68b063b19dca66bd7fa056023b5bcdc8a24fffac3a5e9c3cde5be73046e100bc")
        doc = experiment.read(experiment.ARCHIVE)
        result = experiment.score(doc)
        self.assertFalse(result["passed"])
        for visit, old, overlap, new, worse in (
                ("hourly-iso", 353551, 5, 331378, 93),
                ("hourly-geometry", 359170, 4, 333238, 89)):
            row = result["visits"][visit]
            self.assertEqual(row["before"], dict(distance=old, overlap=overlap, wrong=99, undecided=1))
            self.assertEqual(row["after"], dict(distance=new, overlap=0, wrong=87, undecided=0))
            self.assertFalse(row["passed"])
            self.assertEqual(len(row["pairs"]), 144)
            self.assertEqual(sum(abs(b[0]) > abs(a[0]) for a, b in row["pairs"].values()), worse)
        pos = result["position"]
        self.assertEqual(pos["term_before"], [518]*3)
        self.assertEqual(pos["term_after"], [158]*3)
        self.assertTrue(pos["smaller"])
        self.assertFalse(pos["threshold"])
        self.assertEqual(pos["after"]["focus"]["corners"]["elf_observer"], [163, 163])
        self.assertEqual(len(pos["changes"]["lost"]), 124)
        self.assertEqual(pos["changes"]["gained"], [])
        self.assertEqual(pos["unresolved_silicon"], 576)
        for key in ("meta", "groups", "runners"):
            with self.assertRaises(ValueError):
                experiment.score(dict(doc, **{key: {}}))

    def test_each_gate(self):
        before = dict(distance=4, overlap=1, wrong=1, undecided=0)
        after = dict(before, distance=3)
        self.assertTrue(experiment.passes(before, after))
        for key, value in dict(distance=4, overlap=0, wrong=2, undecided=1).items():
            self.assertFalse(experiment.passes(before, dict(after, **{key: value})))

    def test_boot_and_wait(self):
        import refresh_trace as trace
        self.assertEqual(sha256(trace.ARCHIVE.read_bytes()).hexdigest(),
                         "e045f7125b41abb995a5b835ef93a87400bb34fedc8879f4f47e2c80d2bfdd48")
        doc = experiment.read(trace.ARCHIVE)
        result = trace.score(doc)
        self.assertEqual(result["old"]["silent"], [[24, 140, 518, 141]]*3)
        self.assertEqual(result["new"]["silent"], [[-82, 13, 158, 149]]*3)
        for key, expected in zip(trace.loads.CORNERS, ((-1911,129,99,42), (-2037,63,63,42),
                (-2247,33,3,60), (-2253,57,57,3)), strict=True):
            a, b = [doc["records"][k][key+"-silent"] for k in ("old", "new")]
            for old, new in zip(a, b, strict=True):
                self.assertEqual((old["waits"][2][4], new["waits"][2][4]), (170, 169))
                self.assertEqual(tuple(y[3]-x[3] for x, y in
                    zip(old["waits"][2:], new["waits"][2:], strict=True)), expected)
        doc["records"]["new"]["elf-observer-silent"][0]["first"][8] += 1
        with self.assertRaises(ValueError):
            trace.score(doc)

    def test_late_switch(self):
        import refresh_crossover as cross
        self.assertEqual(sha256(cross.ARCHIVE.read_bytes()).hexdigest(),
                         "d9638e4f7f71f70484807bd990a1ab9bb1c4a1291886bdb3bb74ff6cd39cc72d")
        report = experiment.read(cross.ARCHIVE)
        outcome = cross.score(report)
        for order, silent, normal in (("00",518,13), ("01",158,-2), ("10",432,-188), ("11",158,2)):
            self.assertEqual(outcome[order], dict(silent=[silent]*3, normal=[normal]*3))
        report["records"]["10"]["elf-plain-silent"][0][0][1] += 1
        with self.assertRaises(ValueError):
            cross.score(report)
