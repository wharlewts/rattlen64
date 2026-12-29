"""Separate boundary panel checks. Original 26 device cases remain frozen."""
from hashlib import sha256
import json
import unittest

import dp_device_boundaries as b


class BoundaryTests(unittest.TestCase):
    def test_matrix(self):
        self.assertEqual(len(set(b.NAMES)),45)
        self.assertEqual(len(list(b.ticks())),23427)
        for i,p in enumerate(b.PHASE):
            state = b.expected(i,p)
            self.assertEqual(state["depth"],[0,0,2,4,25][i])
            self.assertEqual(state["divider"],[11,2,1,0,0][i])
            self.assertEqual(state["clock"],(p-16) & 0xFFFFFF)

    def test_clear_keeps_progress(self):
        for stage,phase in enumerate(b.PHASE):
            for edge in (phase+3,phase+7,phase+8,phase+74):
                ref = b.expected(stage,edge)
                for row in (2,3,4,7):
                    got = b.expected(row*5+stage,edge)
                    for metric in b.FIELDS:
                        if metric not in ("pipebusy","bufbusy"):
                            self.assertEqual(got[metric],ref[metric])
            for row in (4,7):
                sample = b.expected(row*5+stage,phase+7)
                self.assertEqual((sample["bufbusy"],sample["pipebusy"]),(0,0))

    def test_redirect(self):
        for s,p in enumerate(b.PHASE):
            for delay in (0,1,2,25,70,200):
                frozen = b.expected(5+s,p+7+delay)
                live = b.expected(40+s,p+delay)
                live["clock"] = (live["clock"]+7) & 0xFFFFFF
                self.assertEqual(frozen,live)
        self.assertEqual(b.expected(7,36)["depth"],2)
        self.assertEqual(b.expected(7,37)["depth"],3)
        self.assertEqual(b.expected(8,244)["full"],2)

    def test_flush(self):
        for s,p in enumerate(b.PHASE):
            for tick in range(p,p+9):
                with_flag = b.expected(30+s,tick)
                control = b.expected(s,tick)
                self.assertEqual(with_flag["status"] & 4,4 if tick < p+7 else 0)
                with_flag["status"] &= ~4
                self.assertEqual(with_flag,control)

    def test_incomplete(self):
        for rows in ([], ["dp 0 0"],["dp 0 1 "+"0 "*21], ["dp 0 0 "+"0 "*22]):
            with self.assertRaises(ValueError):
                b.evaluate(rows)

    def test_reports(self):
        digest = sha256((b.HERE/"dp_device_boundaries/src/main.rt").read_bytes()).hexdigest()
        for variant in ("v1","v2"):
            report = json.loads((b.HERE/f"dp_device_boundaries-{variant}.json").read_text())
            self.assertEqual(report["witness_sha256"],digest)
            rows = report["cases"]
            self.assertEqual([r["case"] for r in rows],b.NAMES)
            self.assertEqual([r["samples"] for r in rows],[n*42+151 for n in b.LENGTH])
            bad = {i for i,row in enumerate(rows) if row["bad_ticks"]}
            if variant == "v1":
                self.assertEqual(bad,{5,6,7,10,11,15,16,17,19,20,21,35,36,37,38,39,42})
                self.assertEqual(sum(r["bad_ticks"] for r in rows),2791)
                self.assertEqual(sum(r["mmio_ticks"] for r in rows),2390)
            else:
                self.assertFalse(bad)
                text = "".join(" ".join(map(str,("dp",k,t,*b.expected(k,t).values())))+"\n"
                               for k,t in b.ticks())
                self.assertEqual(sha256(text.encode()).hexdigest(),report["trace_sha256"])


if __name__ == "__main__":
    unittest.main()
