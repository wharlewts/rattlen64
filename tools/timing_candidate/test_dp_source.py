"""Source-switch boundary oracles and archive integrity."""
import json
import unittest

import dp_source as dp


class Source(unittest.TestCase):
    def test_wrap(self):
        for case, ops in ((0,"PFPFP"),(1,"FPFPF")):
            self.assertEqual("".join(c for _,_,c,_ in dp.schedule(case)),ops)
            self.assertEqual(dp.expected(case,27)[2],0x2008)
            self.assertEqual(dp.expected(case,33)[2],0x2020)
        self.assertEqual(dp.expected(1,69)[8],40)
        self.assertEqual(dp.expected(1,70)[8],8)
        self.assertEqual(dp.expected(0,69)[8],8)
        self.assertEqual(dp.expected(0,111)[8],40)

    def test_sampling(self):
        for edge, ops in ((25,"FPFPF"),(26,"FPFPF"),(27,"PFFPF"),(33,"PFPFP")):
            case = dp.CHANGES.index((edge,))*2
            self.assertEqual("".join(c for _,_,c,_ in dp.schedule(case)),ops)
        self.assertEqual(dp.schedule(34),dp.schedule(0))
        self.assertEqual(dp.schedule(34,"word"),dp.schedule(0))
        self.assertNotEqual(dp.schedule(8,"word"),dp.schedule(8))
        self.assertEqual(dp.expected(36,33)[2],dp.BASE)
        self.assertEqual(dp.expected(36,34)[2],dp.BASE+16)
        self.assertEqual(dp.expected(36,76)[8],40)
        self.assertEqual(dp.expected(36,77)[8],8)

    def test_blocking(self):
        for t,n in ((75,26),(111,26),(114,26),(115,28),(154,28),(155,29)):
            self.assertEqual(dp.expected(38,t)[2],dp.BASE+8*n)
        self.assertEqual(dp.expected(38,75)[13],25)
        self.assertEqual(dp.expected(38,115)[13],26)
        self.assertEqual(dp.expected(38,155)[13],26)

    def test_corrupt(self):
        lines = list(dp.prediction())
        for t,field in enumerate(("current","mi","bits","status","mirrors"),30):
            row = lines[t].split()
            pos = dp.FIELDS.index(field)+3
            row[pos] = str(int(row[pos])^1)
            lines[t] = " ".join(row)
        report = dp.evaluate(lines)[0]
        self.assertEqual((report["bad"],report["mmio"]),(5,3))
        self.assertEqual(report["first"]["bits"][0],32)
        with self.assertRaises(ValueError):
            dp.evaluate(lines[:40])
        with self.assertRaises(ValueError):
            dp.evaluate(lines[::-1])
        bad = json.loads(dp.ARCHIVE.read_bytes())
        bad["cases"][1]["retirements"][0][1] ^= 1
        with self.assertRaises(ValueError):
            dp.score(bad)

    def test_archive(self):
        result = dp.score(json.loads(dp.ARCHIVE.read_bytes()))
        self.assertEqual((result["cases"],result["samples"],result["commands"]),(58,41098,770))
        self.assertEqual(result["bad_commands"],dict(admit=0,submit=118,begin=40,word=12,retire=530))
