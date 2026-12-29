"""Pin the paired prefill study, clocks and recurrence against guest observations."""
from copy import deepcopy
import struct
import unittest

import check_dpprime
import dpprime_score as study


class Prime(unittest.TestCase):
    def test_archive(self):
        self.assertEqual(study.digest(study.ARCHIVE.read_bytes()),
                         "3b80d15fffa1f6af235a8932c35d7b9e18836da61a968c07108f7e5dd6308fcd")
        doc = study.read(study.ARCHIVE)
        results = study.score(doc)
        self.assertEqual(results["drift"], [])
        self.assertEqual(results["errors"], [])
        self.assertEqual(results["gaps"], [[183,123,1], [185,124,23]])
        self.assertEqual(results["samples"]["original/47/0"], [(2307,74), (2308,74)])
        self.assertEqual(results["samples"]["prefill/47/0"], [(2183,70), (2184,70)])
        self.assertEqual(results["samples"]["original/47/1"], [(2184,70)])
        self.assertEqual(len(study.PCS), 3099)

    def test_alignment(self):
        for service, expected in ((42, (1963, 2047, 2131)), (47, (2193, 2287, 2381))):
            arrivals, _ = study.dp_fit.timeline(2,26,23,service,76)
            self.assertEqual(tuple(arrivals[i-1] for i in (72,74,76)), expected)

    def test_invalid_controls(self):
        src = study.read(study.ARCHIVE)
        for mutation in ("clock", "fills", "guest", "origin", "runner"):
            d = deepcopy(src)
            row = d["runs"][0]
            trial = row["trials"][0]
            if mutation == "clock":
                trial["ticks"][8] += 3
            elif mutation == "fills":
                trial["fills"].pop()
            elif mutation == "guest":
                row["words"][10] -= 8
            elif mutation == "origin":
                trial["origin"] = 10
            else:
                d["runners"][4] = d["runners"][0]
            with self.assertRaises(ValueError):
                study.score(d)

    def test_prefill_words(self):
        parent = check_dpprime.edge.Checker(76).KERNEL
        for arm, address in enumerate((0x1440, 0x840)):
            kernel = check_dpprime.Checker(arm).KERNEL
            self.assertEqual(kernel[8:-28], parent[8:])
            self.assertEqual(struct.unpack(">4I", kernel[-24:-8]),
                             tuple(0xbdd40000 + address + i*32 for i in range(4)))
