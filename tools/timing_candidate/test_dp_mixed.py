"""Mixed issue controls and trace mutations."""
from itertools import islice
import json
import unittest

import dp_mixed as dp


class Mixed(unittest.TestCase):
    def test_startup(self):
        self.assertEqual(dp.events(3,False),[(25,25,"C"),(27,69,"F")])
        self.assertEqual(dp.events(3,True),[(26,26,"C"),(28,70,"F")])
        self.assertEqual(dp.expected(6,25,False)[16],0x55667788)
        self.assertEqual(dp.expected(7,25,False)[16],0x11223344)
        self.assertEqual(dp.expected(6,25,True)[16],0)
        self.assertEqual(dp.expected(6,69,False)[8],40)
        self.assertEqual(dp.expected(6,69,True)[8],8)

    def test_prefix(self):
        self.assertEqual(dp.events(15,False),[(27,69,"P"),(27,111,"P"),
                                               (112,112,"C"),(114,156,"F")])
        self.assertEqual(dp.events(15,True)[-2:],[(113,113,"C"),(115,157,"F")])
        self.assertEqual(dp.divider(15,111,False),1)
        self.assertEqual(dp.divider(15,111,True),0)
        self.assertEqual(dp.divider(16,111,False),2)
        self.assertEqual(dp.events(16,False),dp.events(16,True))

    def test_same_selector(self):
        for base,repeat in ((0,20),(1,21),(2,22),(3,23)):
            for t in range(301):
                self.assertEqual(dp.expected(base,t,False),dp.expected(repeat,t,False))

    def test_fields(self):
        lines = list(dp.prediction(False))
        for i,field in enumerate(("bits","divider","color","current","mi"),50):
            row = lines[i].split()
            offset = dp.FIELDS.index(field)+3
            row[offset] = str(int(row[offset])^1)
            lines[i] = " ".join(row)
        result = dp.compare(lines,False)
        self.assertEqual((result[0]["bad"],result[0]["mmio"]),(5,2))
        with self.assertRaises(ValueError):
            dp.compare(lines[::-1],False)
        with self.assertRaises(ValueError):
            dp.compare(islice(lines,300),False)

    def test_receipt(self):
        doc = json.loads(dp.ARCHIVE.read_bytes())
        result = dp.score(doc)
        self.assertEqual(result["shared"]["bad"],0)
        self.assertEqual(result["fresh"],dict(cases=48,samples=14448,
                         disagreements=16,mmio_cases=12,bad=1220,mmio=32))
        doc["fresh"][6]["first"]["current"][0] += 1
        with self.assertRaises(ValueError):
            dp.score(doc)
