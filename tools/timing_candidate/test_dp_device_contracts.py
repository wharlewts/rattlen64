"""Classifier and annotation hygiene tests for the optional DP overlay."""
from pathlib import Path
import unittest
import json

import dp_device_contracts as proof


class ContractTests(unittest.TestCase):
    def test_named_failures(self):
        for name,(fn,old,new) in proof.FAULTS.items():
            with self.subTest(name=name):
                text = (f"error: `rdp_ops-{fn}` has goals that its tactic doesn't prove\n"
                        "  goal 1, line 31\n"
                        "error: the theorem of `rattlen64_n64` failed, so nothing is proved\n")
                self.assertEqual(proof.verify(name,101,text),f"rdp_ops-{fn}")
                for code, bad in [(0,text),(101,text.replace(fn,"another")), (101,text.replace("goal 1","x")),
                                  (101,"error: compiler error\n"+text), (101,text+"stopped at its own limit")]:
                    with self.assertRaises(ValueError):
                        proof.verify(name,code,bad)
                self.assertEqual(proof.mutate(old,name),new)
                with self.assertRaises(ValueError):
                    proof.mutate(old+old,name)

    def test_positive_requires_marker(self):
        marker = "   Proved theorem of `rattlen64_n64` (4s)\n"
        self.assertEqual(proof.verify("baseline",0,marker),"rattlen64_n64")
        for code, bad in [(0,""),(101,marker),(0,"error: unrelated\n"+marker)]:
            with self.assertRaises(ValueError):
                proof.verify("baseline",code,bad)

    def test_report(self):
        report = json.loads(Path(__file__).with_name("dp_device_contracts.json").read_text())
        self.assertEqual(report["tree"],proof.TREE)
        rows = report["cases"]
        self.assertEqual(len({r["source_sha256"] for r in rows}),7)
        for row,n in zip(rows,["baseline",*proof.FAULTS],strict=True):
            self.assertEqual(row["case"],n)
            self.assertEqual(row["verdict"],"proved" if n == "baseline" else "killed")
            target = "rattlen64_n64" if n == "baseline" else "rdp_ops-"+proof.FAULTS[n][0]
            self.assertEqual(row["target"],target)
            self.assertRegex(row["source_sha256"],"^[0-9a-f]{64}$")

    def test_annotation_only(self):
        patch = Path(__file__).with_name("dp_device_contracts.patch").read_text()
        removed = [s[1:] for s in patch.splitlines() if s.startswith("-") and not s.startswith("---")]
        added = [s[1:] for s in patch.splitlines() if s.startswith("+") and not s.startswith("+++")]
        self.assertEqual(sum(s.startswith("    ensures {") for s in added),len(proof.FAULTS))
        self.assertEqual([s+" {" for s in added if "fn " in s],removed)
        self.assertEqual(added.count("{"),len(removed))
        self.assertFalse(any(";" in s or "=" in s for s in added))


if __name__ == "__main__":
    unittest.main()
