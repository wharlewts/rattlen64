"""Audit the six register-8 projections, concrete rows and proof diagnostics."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import imm6_projection as panel
import imm6_verify as review
from prove_repeat_lw import tree_digest


class Imm6Panel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        cls.clean = panel.generate(cls.work/"baseline",False)
        cls.fault = panel.generate(cls.work/"fault",True)

    def test_exact_deltas(self):
        lib = "n64/src/lib.rt"
        control = (self.clean/lib).read_text()
        fault = (self.fault/lib).read_text()
        self.assertEqual(fault.count(panel.FAULT),6)
        self.assertEqual(fault.replace(panel.FAULT,""),control)
        for name in ("specs","proofs"):
            rel = f"n64/{name}/Lib.antt"
            self.assertEqual((self.clean/rel).read_bytes(),(self.fault/rel).read_bytes())
        text = (self.clean/"n64/specs/Lib.antt").read_text()
        for name,op in panel.OPS.items():
            predicate = panel.project(text,"result_"+name,op)
            self.assertIn(predicate,text)
            self.assertIn(f"word / 67108864 ≡ {op} → rt_field word ≡ 8 →",predicate)
            self.assertIn("get_elem? post.cpu.gpr 8 ≡ Some",predicate)
            self.assertEqual(panel.dispatch().count(f"{op} => rattlen64_n64::check_{name}("),1)

    def test_concrete_rows(self):
        changes = Counter()
        for a,b in zip(panel.expected(False),panel.expected(True),strict=True):
            left,right = a.split(),b.split()
            word = int(left[0])
            target = (word>>16)&31
            self.assertEqual(left[:3]+left[4:],right[:3]+right[4:])
            self.assertEqual(int(left[3])^int(right[3]),int(target==8))
            if target==8:
                changes[word>>26] += 1
        self.assertEqual(changes,{13:24,12:24,14:24,15:12,9:16,25:24})

    def test_diagnostics(self):
        source = (self.fault/"n64/proofs/Lib.antt").read_text()
        targets = [n for n,line in enumerate(source.splitlines(),1)
                   if line.strip()=="grind (default_tactic, opcode, target, got)"]
        self.assertEqual(len(targets),6)
        self.assertEqual(review.classification(0,"  Proved `rattlen64_n64` (55 steps)\n",source),("proved",[]))
        blocks = [f"error: test — `grind` found no proof.\n  --> proofs/Lib.antt:{k}:5\n" for k in targets]
        end = "error: the theorem of `rattlen64_n64` failed, so nothing is proved\n"
        valid = "".join(blocks)+end
        self.assertEqual(review.classification(101,valid,source),("all-refused",sorted(panel.OPS)))
        for text in [valid+blocks[0],blocks[0]+valid,valid.replace(blocks[0],""),
                     valid.replace(str(targets[0]),"7"),valid.replace(end,""),
                     valid.replace("test","stopped at its own limit"),valid.replace("test","bad syntax\n")]:
            with self.assertRaises(ValueError):
                review.classification(101,text,source)

    def test_record(self):
        report = json.loads((panel.HERE/"imm6_projection.json").read_text())
        for name,tree in (("baseline",self.clean),("fault",self.fault)):
            fault = name=="fault"
            source = (tree.parent/"tools/lw_sw_witness/src/main.rt").read_bytes()
            data = ("\n".join(panel.expected(fault))+"\n").encode()
            self.assertEqual(report[name],dict(tree=tree_digest(tree),witness=sha256(source).hexdigest(),
                             output=sha256(data).hexdigest(),rows=248,changed=124 if fault else 0,
                             verdict="all-refused" if fault else "proved",failed=sorted(panel.OPS) if fault else []))


if __name__=="__main__":
    unittest.main()
