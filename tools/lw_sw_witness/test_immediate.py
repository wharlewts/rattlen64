"""Check all 248 immediate encodings, destination oracles and six behavioral controls."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import unittest

import immediate as guest
from prove_repeat_lw import MASKED, materialize, tree_digest


class Immediate(unittest.TestCase):
    def test_shape_and_boundaries(self):
        rows = list(guest.rows("baseline"))
        self.assertEqual(len(set(rows)),248)
        counts = Counter()
        for line in rows:
            word,k,flag,result,*frame = line.split()
            word = int(word)
            op,rs,rt = word>>26,word>>21&31,word>>16&31
            counts[op] += 1
            self.assertEqual(frame,["true"]*5)
            self.assertIn(flag,["true","false"])
            if op==15:
                self.assertEqual(rs,0)
            if rt==0:
                self.assertEqual(result,"0")
            if op==9:
                self.assertNotIn(k,["3","4"])
        self.assertEqual(counts,{13:48,12:48,14:48,15:24,9:32,25:48})
        for word,k,result in [(0x35288000,3,0x12345678000080FF),(0x25280001,0,0xFFFFFFFF80000000),
                             (0x65280001,0,0x80000000),(0x2528FFFF,1,0x7FFFFFFF),
                             (0x6528FFFF,1,0xFFFFFFFF7FFFFFFF)]:
            for flag in ("true","false"):
                self.assertIn(f"{word} {k} {flag} {result} true true true true true",rows)

    def test_direct_errors(self):
        baseline = list(guest.rows("baseline"))
        for case,opcode in zip(guest.EDITS,(13,12,14,15,9,25),strict=True):
            damaged = list(guest.rows(case))
            changed = [(a.split(),b.split()) for a,b in zip(baseline,damaged,strict=True) if a!=b]
            self.assertTrue(changed)
            for good,bad in changed:
                self.assertEqual(good[:3]+good[4:],bad[:3]+bad[4:])
                self.assertEqual(int(good[0])>>26,opcode)
                self.assertNotEqual((int(good[0])>>16)&31,0)
            with self.assertRaises(ValueError):
                guest.response("\n".join(damaged)+"\n","baseline")
        text = "\n".join(baseline)+"\n"
        for corrupt in [text[:-1],text*2,text.partition("\n")[2:],text.replace("true","false",1)]:
            with self.assertRaises(ValueError):
                guest.response(corrupt,"baseline")

    def test_reports(self):
        self.assertEqual(guest.BASE,MASKED)
        plan = (guest.HERE/"immediate-plan.md").read_bytes()
        self.assertEqual(sha256(plan).hexdigest(),"f334917f79867765a2d34b5a77f623d45ee2c9d0823c666cc89c582e9e7c749f")
        expectations = re.findall(r"\| (\d+) \| ([0-9a-f]{64}) \|",plan.decode())
        report = json.loads((guest.HERE/"immediate.json").read_text())
        self.assertEqual(report["tree"],MASKED)
        self.assertEqual(report["witness"],sha256((guest.HERE/"immediate.rt").read_bytes()).hexdigest())
        with TemporaryDirectory() as folder:
            root = Path(folder)
            base = materialize(root/"source",MASKED)
            for name,row,(n,digest) in zip(("baseline",*guest.EDITS),report["cases"],expectations,strict=True):
                tree = root/name
                shutil.copytree(base,tree)
                guest.alter(tree,name)
                text = "\n".join(guest.rows(name))+"\n"
                self.assertEqual(row,dict(tree=tree_digest(tree),**guest.response(text,name)))
                self.assertEqual((row["rows"],row["changed"],row["output"]),(248,int(n),digest))


if __name__ == "__main__":
    unittest.main()
