"""Cross-check hit metadata, exact runtime evidence, and mask fault separation."""
from collections import Counter
from hashlib import sha256
import json
from subprocess import CompletedProcess
import unittest

import mask_projection as m
import repeat_hit_mask as hits


class HitMaskTests(unittest.TestCase):
    def test_exact_reports(self):
        lines = list(hits.expected())
        self.assertEqual(len(set(lines)),288)
        report = hits.validate(CompletedProcess([],0,"\n".join(lines)+"\n"))
        for suffix,tree in [("before",m.BEFORE),("after",m.AFTER)]:
            saved = json.loads((m.HERE/f"repeat_hit_mask-{suffix}.json").read_text())
            witness = sha256((m.HERE/"repeat_hit_mask.rt").read_bytes()).hexdigest()
            self.assertEqual(saved,dict(tree=tree,witness_sha256=witness,**report))

    def test_false_rows(self):
        lines = list(hits.expected())
        for bad in [lines[1:],lines+[lines[0]],lines[::-1]]:
            with self.assertRaises(ValueError):
                hits.validate(CompletedProcess([],0,"\n".join(bad)))
        for metric in "pre cpu bytes line count provenance matched flipped original changed".split():
            with self.assertRaises(ValueError):
                hits.validate(CompletedProcess([],0,"\n".join(lines).replace(metric+" true",metric+" false",1)))
        with self.assertRaises(RuntimeError):
            hits.validate(CompletedProcess([],1,"\n".join(lines),"failure"))

    def test_all_prior_masks(self):
        # Independent byte-set interpretation of the proposed hit_mask expression.
        for lane,expected in enumerate((0x000F,0x00F0,0x0F00,0xF000)):
            off = lane*4
            for before in range(65536):
                mask = before
                for i in range(off,off+4):
                    mask |= (2**i)%65536
                self.assertEqual(mask,before | expected)
            self.assertEqual((0x1111 | expected).bit_count(),7)

    def test_faults(self):
        self.assertEqual(sha256((m.HERE/"mask_projection_plan.md").read_bytes()).hexdigest(),m.PLAN)
        counts = {"baseline":{},"counters":{"hit":160,"evict":96},
                  "prior":{"hit":32},"masks":{"hit":96}}
        for variant in m.TARGETS:
            rows = list(zip(hits.expected(),m.expected(variant),strict=True))
            self.assertEqual(Counter(x.split()[0] for x,y in rows if x!=y),counts[variant])
            for x,y in rows:
                if x!=y:
                    self.assertEqual(y.replace("count false","count true").replace("original false","original true")
                                     .replace("line false","line true").replace("provenance false","provenance true"),x)

    def test_classifier(self):
        for variant in ("counters","prior","masks"):
            errors = [f"error: `{n}` has goals that its tactic doesn't prove\n   goal returns, line 59\n"
                      for n in m.TARGETS[variant]]
            end = "error: the theorem of `rattlen64_n64` failed, so nothing is proved\n"
            text = "".join(errors)+end
            self.assertEqual(m.classify(variant,101,text)[0],"all-refused")
            for bad in [errors[0]+text,text.replace("goal returns","missing"),text.replace(errors[0],""),
                        text.replace("goal returns","stopped at its own limit")]:
                self.assertNotEqual(m.classify(variant,101,bad)[0],"all-refused")
