"""Check paired input identities, timing arithmetic and sensitivity to scheduler changes."""
from copy import deepcopy
from hashlib import sha256
import unittest

import position_control_results as controls
import position_effects as primary
import position_loads as loads
import position_paired as paired
import slot_replay


class MatchedPosition(unittest.TestCase):
    def test_paired_scores(self):
        self.assertEqual(sha256(paired.ARCHIVE.read_bytes()).hexdigest(),
                         "5984527ab1af3040954e7b9e2ddaa412894de7f616fcdafe4c2a79c9b9504f02")
        panel = paired.read(paired.ARCHIVE)
        result = primary.score(paired.cells(panel))
        first = primary.score(primary.cells(primary.read(primary.ARCHIVE)))
        self.assertEqual(result["corners"], first["corners"])
        self.assertEqual(result["focus"], first["focus"])
        self.assertEqual(result["effects"]["interaction"]["touches_zero"], 16)
        for field in ("source", "images", "digest", "trials"):
            with self.assertRaises(ValueError):
                paired.cells(dict(panel, **{field: {}}))

    def test_all_historical_pairs(self):
        summary = controls.historical()
        self.assertEqual(summary["0"], dict(closer=9, farther=9,
            on_distance=689921, off_distance=638670, on_overlap=1, off_overlap=0,
            on_disagreement=198, off_disagreement=272, on_undecided=0, off_undecided=0))
        self.assertEqual(summary["1"], dict(closer=12, farther=6,
            on_distance=712721, off_distance=598054, on_overlap=9, off_overlap=11,
            on_disagreement=198, off_disagreement=230, on_undecided=2, off_undecided=18))

    def test_terms(self):
        self.assertEqual(sha256(loads.ARCHIVE.read_bytes()).hexdigest(),
                         "3b3e9f9898690c916c6a04531bf97d5d10a757ae3c84ca96813577a8dc694aa4")
        doc = loads.read(loads.ARCHIVE)
        result = loads.score(doc)
        self.assertEqual(result["contributions"]["silent"], [[24, 140, 518, 141]]*3)
        self.assertEqual([sum(row) for row in result["contributions"]["normal"]], [485, 729, 485])
        for kind, expected in (("elf-plain", [649, 0, 15]), ("elf-observer", [1099, 43, 40])):
            for visit in doc["records"][kind+"-silent"]:
                buckets = [0, 0, 0]
                for _, cost, start, end in visit[2][1]:
                    if cost > 42:
                        self.assertIn((start, end), [(0, 1), (1, 2)])
                    buckets[start if cost > 42 else 2] += cost - 41
                self.assertEqual(buckets, expected)
        doc["records"]["elf-observer-silent"][0][2][1][0][1] += 1
        with self.assertRaisesRegex(ValueError, "accumulator"):
            loads.score(doc)

    def test_instruction_gates(self):
        rows = []
        for pc in loads.PCS:
            row = [0]*22
            row[:8] = [152, 0x80000000+pc, 2048, (pc-loads.PCS[0])//4,
                       0x010c02ec, 0x80280000, 0x80282c40, 0x300000]
            row[17] = 0x800008e8
            row[16] = row[3] + 40*(pc > 0xab0)
            row[10] = row[16]*6
            rows.append(row)
        rows[4][18:] = [0xffffffff, 0xffffffff, 23, 24]
        rows[5][8] = 49
        self.assertEqual(loads.step(list(map(tuple, rows)), 2925, 0, 0), 41)
        for i,j in [(0,0),(0,1),(1,3),(1,4),(2,5),(3,10),(4,20),(5,8)]:
            bad = deepcopy(rows)
            bad[i][j] += 1
            with self.assertRaises(ValueError):
                loads.step(list(map(tuple, bad)), 2925, 0, 0)
        with self.assertRaisesRegex(ValueError, "short trace"):
            loads.reduce_run(b"")

    def test_control_and_historical_outcomes(self):
        self.assertEqual(sha256(controls.ARCHIVE.read_bytes()).hexdigest(),
                         "7f06415fbb38b18d2b6ffcb7c548ae7a7d8fc5e7aa70706db19128fd8eb88e12")
        report = controls.read(controls.ARCHIVE)
        scored = controls.score(report)
        history, _ = slot_replay.evaluate(controls.baseline())
        for key, term, hits, touches in [("MB116", 518, 15, 0), ("MB106", -32, 16, 3),
                                        ("MB006", -33, 0, 0), ("MB016", -52, 0, 0)]:
            self.assertEqual(scored[key]["silent2925"], [term]*3)
            fields = ("silent2", "normal2", "silent3", "normal3")
            self.assertEqual(sum(c[f]["held"] for c in scored[key]["corners"].values() for f in fields), hits)
            self.assertEqual(slot_replay.metrics(history[key])["overlap"], touches)
        report["data"]["MB006"].pop("elf-plain")
        with self.assertRaises(ValueError):
            controls.score(report)
