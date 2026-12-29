"""Readiness, retirement and delayed-recovery negatives for the partial panel."""
import json
import unittest

import dp_partial as dp


class Partial(unittest.TestCase):
    def test_windows(self):
        doc = json.loads(dp.ARCHIVE.read_bytes())
        runs = dp.score(doc)
        self.assertEqual(doc["traces"]["wait"]["samples"],10624)
        for k,windows in enumerate(runs):
            self.assertEqual(windows["original"],[[113 if k else 69,128]])
            self.assertEqual(windows["resumed_complete"],[[69,128]])
            self.assertEqual(windows["ack_idle"],[[63,128]])
            if k:
                for f in ("ready","idle","freeze"):
                    self.assertEqual(windows[f],[[69,128]])
                self.assertEqual(windows["once"],[[113,128]])

    def test_before_after(self):
        def state(k,stage,t):
            return dict(zip(dp.FIELDS,dp.expected(k,128,stage,t)))
        self.assertEqual(state(0,7,64)["age"],37)
        self.assertEqual(state(1,1,64)["age"],39)
        self.assertEqual(state(1,1,67)["pipe"],1)
        self.assertEqual(state(1,1,68)["ready"],0)
        self.assertEqual(state(1,1,69)["ready"],1)
        for k in range(5):
            done = 113 if k else 69
            self.assertEqual(state(k,0,done-1)["age"],41)
            self.assertEqual(state(k,0,done)["mi"],32)
            self.assertEqual(state(k,7,68)["age"],41)
            self.assertEqual(state(k,7,69),state(k,0,done))
            self.assertEqual(state(k,9,128),dict(state(k,0,done),mi=0))

    def test_projection(self):
        p = {s:dict(zip(dp.FIELDS,dp.expected(1,128,s,t))) for s,t in dp.schedule(1,128)}
        self.assertTrue(all(dp.project(1,p).values()))
        p[8]["triangles"] = 2
        self.assertFalse(dp.project(1,p)["once"])
        p[8]["triangles"] = 1
        p[9]["mi"] = 32
        self.assertFalse(dp.project(1,p)["ack_idle"])

    def test_dense_mutations(self):
        lines = list(dp.prediction())
        for t,field in ((68,"age"),(69,"pipe"),(91,"triangles"),(127,"depth")):
            i = next(i for i,line in enumerate(lines) if line.startswith(f"partial 2 128 7 {t} "))
            words = lines[i].split()
            pos = dp.FIELDS.index(field)+5
            words[pos] = str(int(words[pos])+1)
            lines[i] = " ".join(words)
        result = dp.inspect(lines)
        self.assertEqual(result["bad"],4)
        self.assertEqual(result["windows"][2]["original"],[[113,128]])
        with self.assertRaises(ValueError):
            dp.inspect(lines[:-1])
        with self.assertRaises(ValueError):
            dp.inspect(lines[::-1])
