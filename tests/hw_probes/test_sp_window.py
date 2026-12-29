"""Recheck reduced state projections against the frozen full-log comparison."""
import json
import unittest

import sp_window as window


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(window.RECEIPT.read_bytes())

    def test_crossings(self):
        self.assertEqual(window.digest(window.RECEIPT.read_bytes()),
                         "3cd89938378d650c771b6529af29dd58ef030e3afd2064f178fa5d11b04219df")
        result = window.score(self.data)
        for mode, common, changes in (("cold",8,4), ("warm",800,141)):
            scores = result[mode]
            self.assertEqual(common,sum(s["common"] for s in scores.values()))
            self.assertEqual(changes,sum(s["fixes"]+s["losses"] for s in scores.values()))
            self.assertEqual(800,sum(s["snapshots"] for s in scores.values()))
        for name,fixes,losses,wrong in (("repeat",13,40,43),("swap",12,42,42),
                                        ("phase",18,8,14),("offsets",0,8,4)):
            row = result["warm"][name]
            self.assertEqual((fixes,losses,wrong),(row["fixes"],row["losses"],row["cf_errors"]))
            if name in ("repeat","swap"):
                self.assertEqual(fixes,row["gap18_0to3"])
                self.assertEqual(losses,row["gap18_3to0"])
            else:
                self.assertEqual(fixes,row["gap11_6to0"]+row["gap11_6to3"])
                self.assertEqual(losses,row["gap11_0to6"]+row["gap11_3to6"])

    def test_mutations(self):
        row = self.data["states"][0]
        for i in range(len(row)):
            row[i] ^= 1
            with self.assertRaises(ValueError):
                window.score(self.data)
            row[i] ^= 1
        self.data["jobs"].popitem()
        with self.assertRaises(ValueError):
            window.score(self.data)

    def test_raw_pair(self):
        a = window.sp_queue.Snapshot(*([0]*21))
        b = a._replace(tick=6,cycles=1,after=1)
        def frame(x):
            return b"SPQ "+" ".join(map(str,x)).encode()+b"\n"
        self.assertEqual(list(window.frames(frame(a)+frame(b),1)),[(a,b)])
        for bad in (frame(a),frame(b)+frame(a),frame(a)+frame(b._replace(tick=7)),
                    frame(a)+frame(b._replace(pc=4)),b"SPQ junk\nSPQ junk\n"):
            with self.assertRaises(ValueError):
                list(window.frames(bad,1))
