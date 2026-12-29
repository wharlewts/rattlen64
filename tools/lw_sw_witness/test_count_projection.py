"""Check the isolated six counter wrappers against the failed combined trial."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from prove_repeat_lw import materialize, PRESERVED, MASKED, tree_digest
import count_projection as p
import mask_projection as trial


class CountProjection(unittest.TestCase):
    def test_plan_and_shapes(self):
        plan = (trial.HERE/"count_projection_plan.md").read_bytes()
        self.assertEqual(sha256(plan).hexdigest(),p.PLAN)
        self.assertEqual(list(p.CASES),["baseline","counters","prior"])
        for name in p.CASES:
            self.assertEqual(p.CASES[name],trial.TARGETS[name])
            self.assertEqual(trial.witness_source(name),trial.witness_source("baseline"))

    def test_reports(self):
        for version,label in ((PRESERVED,"before"),(MASKED,"after")):
            report = json.loads((trial.HERE/f"count_projection-{label}.json").read_text())
            old = json.loads((trial.HERE/f"mask_projection-{label}.json").read_text())
            self.assertEqual(report["tree"],version)
            self.assertEqual(report["plan"],p.PLAN)
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                tree = materialize(root/"base",version)
                for row,name,prior in zip(report["cases"],p.CASES,old["cases"][:3],strict=True):
                    self.assertEqual(row["case"],name)
                    for key in ("case","witness","hits","changed_hits","output"):
                        self.assertEqual(row[key],prior[key])
                    self.assertEqual(row["witness"],sha256(trial.witness_source(name).encode()).hexdigest())
                    expected = "\n".join(trial.expected(name))+"\n"
                    self.assertEqual(row["output"],sha256(expected.encode()).hexdigest())
                    copy = root/name
                    shutil.copytree(tree,copy)
                    p.install(copy,name)
                    self.assertEqual(row["tree"],tree_digest(copy))
                    self.assertEqual((tree/"n64/specs/Lib.antt").read_bytes(),
                                     (copy/"n64/specs/Lib.antt").read_bytes())
                    wrapper = (copy/"n64/src/lib.rt").read_text()
                    self.assertNotIn("mask_sw_",wrapper)
                    original = root/("combined-"+name)
                    shutil.copytree(tree,original)
                    trial.install(original,name)
                    combined = (original/"n64/src/lib.rt").read_text()
                    start = "pub fn count_lw_uncached("
                    self.assertEqual(combined.split(start)[1].split("pub fn mask_sw_")[0].strip(),
                                     wrapper.split(start)[1].strip())
                    self.assertEqual(combined.count("pub fn mask_sw_"),3)
                    refused = name=="prior" or (version==MASKED and name=="counters")
                    self.assertEqual(row["verdict"],"all-refused" if refused else "proved")
                    self.assertEqual(row["failed"],sorted(p.CASES[name]) if refused else [])


if __name__ == "__main__":
    unittest.main()
