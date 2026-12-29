"""Inventory, MIPS encoding, and negative controls for the MI Repeat hit matrix."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import CompletedProcess
import unittest

import repeat_hits as hits

HERE = Path(__file__).resolve().parent


class RepeatHitsTests(unittest.TestCase):
    def test_opcodes(self):
        self.assertEqual((0x1200>>5)&511,144)
        self.assertEqual((0x3688>>4)&511,360)
        self.assertEqual(0xF00F | (15 << (0x3688&15)),0xFF0F)
        for _,_,_,store,zero in hits.ROWS:
            insn = ((0x2B if store else 0x23)<<26) | (9<<21) | ((0 if zero else 8)<<16) | 0x3688
            self.assertEqual(insn.to_bytes(4,"big"),bytes([0xAD if store else 0x8D,
                                                           0x20 if zero else 0x28,0x36,0x88]))
        self.assertEqual((0x23<<26) | (10<<21) | (12<<16),0x8D4C0000)

    def test_faults(self):
        report = json.loads((HERE/"repeat_hits-results.json").read_text())
        for row,n,count in zip(report["cases"][1:],hits.FAULTS,[24,12,12,12,24,24],strict=True):
            expected = hits.FAULTS[n][-1]
            self.assertEqual(row["case"],n)
            self.assertEqual(sum(bool(error) for error in expected),count)
            output = CompletedProcess([],0,"\n".join(row["output"]))
            self.assertEqual(hits.validate(output,expected),row["output"])
            with self.assertRaises(ValueError):
                hits.validate(output,[])
            with self.assertRaises(ValueError):
                hits.validate(CompletedProcess([],0,"\n".join(report["cases"][0]["output"])),expected)

    def test_report(self):
        report = json.loads((HERE/"repeat_hits-results.json").read_text())
        self.assertEqual(report["witness_sha256"],sha256((HERE/"repeat_hits.rt").read_bytes()).hexdigest())
        self.assertEqual([c["case"] for c in report["cases"]],["baseline",*hits.FAULTS])
        rows = report["cases"][0]["output"]
        self.assertEqual(len(set(rows)),144)
        text = "\n".join(rows)
        self.assertEqual(hits.validate(CompletedProcess([],0,text),[]),rows)
        with self.assertRaises(RuntimeError):
            hits.validate(CompletedProcess([],1,text,"failed"),[])
        for bad in [text+"\n"+rows[-1],"\n".join(rows[1:]),"\n".join(reversed(rows)),
                    text.replace(" 415 pre"," 287 pre"),text.replace("hits 2","hits 1"),
                    *(text.replace(f"{key} true",f"{key} false",1) for key in hits.FIELDS)]:
            with self.assertRaises(ValueError):
                hits.validate(CompletedProcess([],0,bad),[])


if __name__ == "__main__":
    unittest.main()
