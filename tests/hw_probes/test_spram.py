"""Check layout search, image pairing, masked-origin votes and published outcomes."""
from copy import deepcopy
import unittest

from audit_pair import digest
from check_spram import BASE, Checker, LOADS, matched
import spram as study


class SPRead(unittest.TestCase):
    def test_layout(self):
        self.assertEqual(study.design(), (0, -5, -15, 4, study.STAGES))
        counts, both = study.maps(study.STAGES)
        self.assertEqual(len(both), 15)
        self.assertTrue(all(len(v) == 1 for v in both.values()))
        self.assertEqual(sum(len(v) > 1 for v in counts.values()), 5)
        self.assertEqual(study.signature(0, 0), ((28,29,29), (61,15)))
        self.assertEqual(study.signature(0, 6), ((28,29,29), (60,16)))

    def test_pair(self):
        for i in range(0, 8, 2):
            prefix = bytes(BASE-0x80000400)
            a = prefix + Checker(i).KERNEL
            b = prefix + Checker(i+1).KERNEL
            matched(a, b)
            for pc in LOADS:
                offset = pc-0x80000400
                self.assertEqual(a[offset+2:offset+4], b"\x00\x10")
                self.assertEqual(b[offset+2:offset+4], b"\x00\x0c")
            with self.assertRaises(ValueError):
                matched(a, b[:-1]+bytes([b[-1]^1]))
        with self.assertRaises(ValueError):
            Checker(24)

    def test_no_label_fallback(self):
        self.assertEqual(study.vote(1, set()), "abstain")
        self.assertEqual(study.vote(1, {0, 1}), "abstain")
        self.assertEqual(study.vote(1, {0}), "wrong")
        self.assertEqual(study.vote(1, {1}), "correct")
        with study.ref.registered(study.GROUPS, Checker, study.COMMAND):
            for g in study.GROUPS:
                rows = study.ref.physical.cases(g, True)
                self.assertEqual(len(rows), 128)
                self.assertTrue(all(row["replay_cmd"] == study.COMMAND for row in rows))
            with self.assertRaises(ValueError):
                with study.ref.registered():
                    self.fail()

    def test_held(self):
        self.assertEqual(digest(study.PANEL.read_bytes()),
                         "2a4cf79ef1d002ab231de247ab49a3680bc618b7415dedd845d89e5f19cccd98")
        doc = study.old.read(study.PANEL)
        result = study.score(doc)
        self.assertEqual(result["pairs"], 96)
        self.assertFalse(any(result["gates"].values()))
        self.assertEqual(result["split_count_keys"], 3)
        self.assertEqual(result["phases"]["joint"], dict(correct=96))
        self.assertEqual(result["phases"]["count"], dict(correct=12, abstain=84))
        self.assertEqual(result["count"]["total"], dict(correct=7940, abstain=1276))
        self.assertEqual(result["joint"]["total"], dict(correct=9208, wrong=8))
        self.assertEqual(result["joint"]["swap"], dict(correct=2304))
        self.assertEqual(result["transfer"]["words"], {"repeat-phase0-trial0-3to0": 8})
        self.assertEqual(result["transfer"]["unresolved"], 0)
        self.assertFalse(result["advance"])

    def test_drift_stops_scoring(self):
        doc = study.old.read(study.PANEL)
        changed = deepcopy(doc)
        changed["runs"][1]["trace"] = "0"*64
        result = study.score(changed)
        self.assertEqual(result["gates"]["trace"], 1)
        self.assertNotIn("joint", result)
        changed = deepcopy(doc)
        changed["runs"][1]["raw"][2] ^= 1
        with self.assertRaises(ValueError):
            study.score(changed)
        changed = deepcopy(doc)
        changed["plan"] = ""
        with self.assertRaises(ValueError):
            study.score(changed)

    def test_padded_observer(self):
        from check_spram import padding
        for i in range(8):
            a = bytes(BASE-0x80000400) + Checker(i).KERNEL
            for n in (1,2):
                b = bytes(BASE-0x80000400) + Checker(8*n+i).KERNEL
                padding(a, b, n)
                with self.assertRaises(ValueError):
                    padding(a, b, 3-n)

    def test_fresh_panel(self):
        import spram_carry as carry
        self.assertEqual(digest(carry.PANEL.read_bytes()),
                         "370e42afcf7facdf3b478a69c19730b821761c28f35bad3d9408b38b50c4a5ce")
        result = carry.score(study.old.read(carry.PANEL))
        self.assertTrue(result["eligible"])
        self.assertFalse(result["all_joint"])
        self.assertTrue(result["all_conservative"])
        self.assertEqual(result["first_later"], dict(key=(6,0,False,15,False),
                                                    pad=1,trial=1,old="0",new="6"))
        self.assertEqual({int(k.split("-")[0]) for k in result["changes"]}, {0,1,2,3})
        for i, r in enumerate(result["scores"]):
            self.assertEqual(r["phases"]["joint"], dict(correct=96))
            self.assertEqual(r["count"]["total"]["correct"], (8056,8056,7998)[i])
            self.assertEqual(r["joint"]["total"]["wrong"], (8,0,8)[i])
            self.assertEqual(r["conservative"]["total"],
                             dict(correct=9174, abstain=42) if i == 2 else dict(correct=9176, abstain=40))
            self.assertEqual(r["conservative"]["swap"], dict(correct=2282, abstain=22))
            self.assertEqual(r["transfer"]["unresolved"], 0)
