"""Check specialized SW fault sources and reject unrelated proof diagnostics."""
from pathlib import Path
import json
import shutil
from tempfile import TemporaryDirectory
import unittest

from prove_repeat_lw import materialize, PRESERVED, MASKED, tree_digest
import check_mask_fault as fault


class SpecializedMask(unittest.TestCase):
    def test_fault_sources(self):
        first = ("075d393752c4c307d4b65e1195dd5424f0919aea9cca119d863761f48400fa2b",
                 "af0ca56663986c2b6adcf75e77e2feb00cf7be71754f273f834d561f595883d9")
        final = ("463848ef7795c369306d2a49eb904ea971aab91333128d51a3bd65f4d453576b",
                 "6e90480761d93382f468f4fed00ede02baae88ab86a54a9a7abc7165f988b9c1")
        for version,label,prior,now in zip((PRESERVED,MASKED),("before","after"),first,final,strict=True):
            with TemporaryDirectory() as tmp:
                base = materialize(Path(tmp)/"trial",version)
                before = Path(tmp)/"first"
                after = Path(tmp)/"final"
                shutil.copytree(base,before)
                shutil.copytree(base,after)
                fault.trial.install(base,"masks")
                report = json.loads((fault.trial.HERE/f"mask_projection-{label}.json").read_text())
                self.assertEqual(tree_digest(base),report["cases"][-1]["tree"])
                fault.install(before,False)
                fault.install(after)
                self.assertEqual(tree_digest(before),prior)
                self.assertEqual(tree_digest(after),now)
                for file in ("n64/src/lib.rt","n64/specs/Lib.antt"):
                    self.assertEqual(len({(tree/file).read_bytes() for tree in (base,before,after)}),1)
                proof = "n64/proofs/Lib.antt"
                text = (after/proof).read_text()
                self.assertEqual(text.replace(fault.ONLY,"grind (default_tactic, done, fixed)"),
                                 (before/proof).read_text())
                if label=="after":
                    self.check_diagnostics(text)

    def check_diagnostics(self,text):
        end = "error: the theorem of `rattlen64_n64` failed, so nothing is proved\n"
        numbers = [2025,2031,2037]
        blocks = [f"error: missing\n    --> proofs/Lib.antt:{n}:5\n {fault.ONLY}\n"
                  " `grind` found no proof. written_mask\n" for n in numbers]
        diagnostic = "".join(blocks)+end
        self.assertEqual(fault.check_refusal(101,diagnostic,text),numbers)
        for bad in (diagnostic.replace("2025","2031"),diagnostic.replace("2025","2024"),
                    diagnostic.replace("written_mask","gpr"),diagnostic.replace("written_mask","stopped at its own limit written_mask"),
                    diagnostic.replace(end,""),diagnostic.replace(blocks[0],"")):
            with self.assertRaises(ValueError):
                fault.check_refusal(101,bad,text)


if __name__=="__main__":
    unittest.main()
