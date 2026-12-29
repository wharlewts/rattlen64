"""Refuse resource limits, wrong goals and malformed proof diagnostics."""
import json
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from prove_repeat_lw import EXTENDED, PRESERVED, materialize
import unittest

import prove_repeat_hits as p
import review_repeat_hits as review


END = "error: the theorem of `rattlen64_n64` failed, so nothing is proved\n"
FAIL = "error: a lemma was not used — `grind` found no proof.\n   --> proofs/Lib.antt:2:3\n"
LIMIT = ("error: prove a part of the goal as a lemma of its own\n   --> proofs/Lib.antt:2:3\n"
         "  `grind` stopped at its own limit of depth for a case split\n")
HIT = "pub impl-N64-step-returns-clause-unnamed-4 {𝓁}\n proof here"


class RepeatProofTests(unittest.TestCase):
    def test_positive(self):
        text = "      Proved `rattlen64_n64` (56 steps)\n"
        for name in p.NAMES:
            want = "proved" if name == "baseline" else "survived"
            self.assertEqual(p.classify(name,0,text,HIT)["verdict"],want)
        for code,bad in [(0,""),(1,text),(0,"error: failed\n"+text),(0,text.replace("n64_n64","n64_bus"))]:
            self.assertEqual(p.classify("step-hit",code,bad,HIT)["verdict"],"unclassified")

    def test_tactic_locations(self):
        self.assertEqual(p.classify("step-hit",101,FAIL+END,HIT)["verdict"],"target-refusal")
        self.assertEqual(p.classify("step-clean",101,FAIL+END,HIT)["verdict"],"outside-target")
        for output in (LIMIT+END,FAIL+LIMIT+END):
            self.assertEqual(p.classify("step-hit",101,output,HIT)["verdict"],"inconclusive")
        for code,bad in [(101,FAIL),(101,END),(101,"error: invalid syntax\n"+FAIL+END),
                         (101,FAIL.replace(":2:",":90:")+END),(1,FAIL+END),(-9,FAIL+END)]:
            self.assertEqual(p.classify("step-hit",code,bad,HIT)["verdict"],"unclassified")

    def test_function_errors(self):
        text = ("error: `mem-prepare_dcache_access` has goals that its tactic doesn't prove\n"
                "    goal returns, line 99\n")
        for name,verdict in [("consume-hit","target-refusal"),("step-hit","outside-target")]:
            self.assertEqual(p.classify(name,101,text+END,HIT)["verdict"],verdict)
        self.assertEqual(p.classify("consume-hit",101,text+FAIL+END,HIT)["verdict"],"mixed")

    def test_paired_evidence(self):
        before,after = [json.loads(p.HERE.joinpath(f"repeat_hits-{label}.json").read_text())
                        for label in ("before","after")]
        for version,report in ((EXTENDED,before),(PRESERVED,after)):
            self.assertEqual(report["tree"],version)
            with TemporaryDirectory() as folder:
                review.sources(report,materialize(Path(folder),version))
        self.assertEqual(review.compare(before,after),{
            name: "review" if name in p.STATES else "existing refusal" for name in p.NAMES[1:]})
        for report in (before,after):
            cases = {row["case"]:row for row in report["cases"]}
            for name in p.STATES:
                self.assertEqual(cases[name]["verdict"],"inconclusive")
                limits = (19,21,22) if report is before else (5,9,13,14,17,18,19,21,22)
                failures = (20,) if report is before else (4,8,12,15,20)
                for key,indices in (("limits",limits),("failed",failures)):
                    self.assertEqual(cases[name][key],
                                     sorted(f"impl-N64-step-returns-clause-unnamed-{n}" for n in indices))
            for name in ("consume-hit","skip-clean","accept-invalid"):
                expected = ["mem-prepare_dcache_access-returns-clause-unnamed-2"]
                if report is after:
                    expected += ["mem-prepare_dcache_access",
                                 "mem-prepare_dcache_access-returns-clause-unnamed-4"]
                self.assertEqual(cases[name]["failed"],sorted(expected))
            for name in p.h.FAULTS:
                self.assertTrue(all(x==p.TARGETS[name] or x.startswith(p.TARGETS[name]+"-returns-")
                                    for x in cases[name]["failed"]))

    def test_expected_outputs(self):
        report = json.loads(Path(__file__).with_name("repeat_hits-results.json").read_text())
        for name,count in zip(p.NAMES[1:],[6,3,9,24,12,12,12,24,24],strict=True):
            file,old,new,expected = p.edit(name)
            self.assertNotEqual(old,new)
            self.assertEqual(sum(map(bool,expected)),count)
            rows = review.expected_lines(report,name)
            p.h.validate(CompletedProcess([],0,"\n".join(rows)),expected)
            if name in p.STATES:
                self.assertEqual(file,"n64/src/lib.rt")
                self.assertEqual(set(expected),{"","mode readback"})
            else:
                output = next(r["output"] for r in report["cases"] if r["case"] == name)
                p.h.validate(CompletedProcess([],0,"\n".join(output)),expected)
                if "dcache[idx]" in new:
                    self.assertIn("if idx < n64.cache.dcache.len()",new)


if __name__ == "__main__":
    unittest.main()
