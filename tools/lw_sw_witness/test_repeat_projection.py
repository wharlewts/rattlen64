"""Guard the projection experiment against missing or unrelated refusals."""
from hashlib import sha256
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from prove_repeat_lw import EXTENDED, PRESERVED, materialize, tree_digest

import repeat_projection as exp


class ProjectionTests(unittest.TestCase):
    def test_frozen_plan(self):
        self.assertEqual(sha256((exp.HERE/"repeat_projection_plan.md").read_bytes()).hexdigest(),exp.PLAN)
        self.assertEqual((exp.HERE/"repeat_hits.rt").read_text().count(exp.TARGET),1)

    def test_identical_wrappers(self):
        lib = "#![total]\n"
        baseline = exp.wrappers(lib,False)
        mutant = exp.wrappers(lib,True)
        mask = "    n.bus.mi.mode &= !0x80u32;\n"
        self.assertEqual(mutant.count(mask),6)
        self.assertEqual(mutant.replace(mask,""),baseline)
        self.assertEqual(baseline.count("n.step();"),6)
        for (op,kind),fn in zip(exp.PATHS,exp.NAMES,strict=True):
            self.assertEqual(baseline.count(f"pub fn {fn}("),1)
            self.assertEqual(exp.CHOOSE.count(f"::{fn}("),1)
            self.assertIn(f"ensures {{ step_{op}_fetch_uncached_data_{kind} n.old n.new }}",baseline)

    def test_reports(self):
        saved = json.loads((exp.HERE/"repeat_hits-results.json").read_text())
        self.assertEqual(saved["tree"],EXTENDED)
        rows = saved["cases"][0]["output"]
        damaged = [line.replace("mode true readback true","mode false readback false")
                   if line.split()[2]=="0" and line.split()[5]=="415" else line for line in rows]
        self.assertEqual(sum(x!=y for x,y in zip(rows,damaged,strict=True)),24)
        witness = (exp.HERE/"repeat_hits.rt").read_text().replace(exp.TARGET,exp.CHOOSE)
        for name,version in (("before",EXTENDED),("after",PRESERVED)):
            doc = json.loads((exp.HERE/f"repeat_projection-{name}.json").read_text())
            self.assertEqual(doc["tree"],version)
            self.assertEqual(doc["plan"],exp.PLAN)
            self.assertEqual([r["case"] for r in doc["cases"]],["baseline","cleared"])
            with TemporaryDirectory() as tmp:
                crates = materialize(Path(tmp),version)
                lib = crates/"n64/src/lib.rt"
                original = lib.read_text()
                specs = (crates/"n64/specs/Lib.antt").read_text()
                for op,k in exp.PATHS:
                    key = f"step_{op}_fetch_uncached_data_{k} pre post ="
                    clause = specs.split(key)[1].split("\n\n")[0]
                    self.assertEqual("bit_and pre.bus.mi.mode 128 ≡ 0" in clause,name=="before")
                    self.assertEqual("post.bus.mi.mode ≡ pre.bus.mi.mode" in clause,name=="after")
                for row,lines in zip(doc["cases"],(rows,damaged),strict=True):
                    fault = row["case"]=="cleared"
                    refused = version == PRESERVED and fault
                    lib.write_text(exp.wrappers(original,fault))
                    self.assertEqual(row["tree"],tree_digest(crates))
                    self.assertEqual(row["verdict"],"all-refused" if refused else "proved")
                    self.assertEqual(row["failed"],sorted(exp.NAMES) if refused else [])
                    self.assertEqual(row["changed"],24 if fault else 0)
                    self.assertEqual(row["rows"],144)
                    self.assertEqual(row["output"],sha256(("\n".join(lines)+"\n").encode()).hexdigest())
                    self.assertEqual(row["witness"],sha256(witness.encode()).hexdigest())

    def test_classification(self):
        errors = [f"error: `{f}` has goals that its tactic doesn't prove\n   goal returns, line 7\n"
                  for f in exp.NAMES]
        end = "error: the theorem of `rattlen64_n64` failed, so nothing is proved\n"
        valid = "".join(errors)+end
        self.assertEqual(exp.classify(101,valid),("all-refused",sorted(exp.NAMES)))
        for bad in [valid.replace("goal returns","error"),valid.replace(exp.NAMES[0],"other"),
                    valid.replace(end,""),errors[0]+valid,valid.replace(errors[0],""),
                    "error: invalid\n"+valid,valid.replace("goal returns","stopped at its own limit")]:
            self.assertNotEqual(exp.classify(101,bad)[0],"all-refused")
        self.assertEqual(exp.classify(0,"   Proved `rattlen64_n64` (56 steps)\n"),("proved",[]))
        self.assertEqual(exp.classify(1,valid)[0],"unclassified")


if __name__ == "__main__":
    unittest.main()
