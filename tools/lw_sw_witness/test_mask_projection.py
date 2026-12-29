"""Audit the metadata changes, wrapper specialization and paired proof evidence."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

import mask_projection as p
import check_mask_forwarding as forwarding
from prove_repeat_lw import materialize, PRESERVED, MASKED, tree_digest
from test_repeat_preserve_scope import body, definitions


class MetadataProjection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.trees = [materialize(Path(tmp.name)/version,version) for version in (PRESERVED,MASKED)]

    def test_exact_contract_delta(self):
        self.assertEqual((p.BEFORE,p.AFTER),(PRESERVED,MASKED))
        for filename in ("lib.rt","mem.rt"):
            self.assertEqual(len({body(c/"n64/src"/filename) for c in self.trees}),1)
        before,after = map(definitions,self.trees)
        self.assertEqual(len(before),82)
        self.assertEqual(set(after),set(before)|{"hit_mask","hit_account"})
        targets = {"step_"+fn.removeprefix("count_").replace("_","_fetch_")+"_data_hit"
                   for fn in p.COUNTS[1:]} | {"execute_sw_hit"}
        self.assertEqual({name for name in before if before[name]!=after[name]},targets)
        self.assertIn("post.cache ≡ pre.cache",before["step_lw_fetch_uncached_data_hit"])
        for name in targets:
            with self.subTest(name=name):
                current = after[name]
                count = " × hit_account pre.cache post.cache "+str(int("_miss_" in name))
                mask = " × after.written_mask ≡ hit_mask line.written_mask pa"
                self.assertEqual(current.count(count),1)
                self.assertEqual(current.count(mask),int("_sw_" in name))
                self.assertEqual(current.replace(mask,"").replace(count,""),before[name])

    def test_specialization(self):
        for c in self.trees:
            specs = (c/"n64/specs/Lib.antt").read_text()
            for f in p.FETCH:
                name = f"step_sw_fetch_{f}_data_hit"
                block = p.specialize(specs,name)
                self.assertEqual(block.count("line_index va ≡ 127 → "),1)
                self.assertIn(block.replace("slot_"+name,name).replace("line_index va ≡ 127 → ",""),specs)

    def test_wrapper_deltas(self):
        changes = {"count":"    n.cache.fill_count = n.cache.fill_count ^ 1;\n",
                   "mask":"    if 127 < n.cache.dcache.len() { n.cache.dcache[127].written_mask = 0; }\n"}
        for tree in self.trees:
            original = (tree/"n64/src/lib.rt").read_text()
            for variant,names in p.TARGETS.items():
                with TemporaryDirectory() as tmp:
                    copy = Path(tmp)/"crates"
                    shutil.copytree(tree,copy)
                    p.install(copy,variant)
                    source = (copy/"n64/src/lib.rt").read_text()
                    if variant=="baseline":
                        control = source
                        self.assertEqual(control.count("    n.step();"),original.count("    n.step();")+9)
                    for name in names:
                        fault = changes[name.split("_")[0]]
                        offset = source.index("pub fn "+name+"(")
                        body_end = source.index("\n}",offset)
                        self.assertTrue(source[offset:body_end+1].endswith("    n.step();\n"+fault))
                        source = source[:offset]+source[offset:].replace(fault,"",1)
                    self.assertEqual(source,control)

    def test_explicit_forwarding(self):
        digests = ("7d8f8c4fa39ca25e9163fcb9020de6c4360c961989ecc51d7379d243dbd6c7f1",
                   "38fdf168630581d9e3cf9bb0a42a499c2ea0983b3cf573a71b6f683cf8de5b2e")
        for tree,digest in zip(self.trees,digests,strict=True):
            with TemporaryDirectory() as tmp:
                control = Path(tmp)/"control"
                direct = Path(tmp)/"direct"
                shutil.copytree(tree,control)
                shutil.copytree(tree,direct)
                p.install(control,"baseline")
                forwarding.install(direct)
                self.assertEqual(tree_digest(direct),digest)
                for name in ("src/lib.rt","specs/Lib.antt"):
                    self.assertEqual((direct/"n64"/name).read_bytes(),(control/"n64"/name).read_bytes())
                text = (direct/"n64/proofs/Lib.antt").read_text()
                base = (control/"n64/proofs/Lib.antt").read_text()
                self.assertTrue(text.startswith(base))
                appended = text[len(base):]
                for i in (5,9,13):
                    self.assertEqual(appended.count(f"known.step.ensures.unnamed-{i} "),1)
                self.assertEqual(appended.count(" fixed "),3)

    def test_reports(self):
        self.assertEqual(sha256((p.HERE/"mask_projection_plan.md").read_bytes()).hexdigest(),p.PLAN)
        for tree,label in zip(self.trees,("before","after"),strict=True):
            report = json.loads((p.HERE/f"mask_projection-{label}.json").read_text())
            self.assertEqual(report["tree"],tree_digest(tree))
            self.assertEqual(report["plan"],p.PLAN)
            for row,variant,changed in zip(report["cases"],p.TARGETS,(0,160,32,96),strict=True):
                self.assertEqual(row["case"],variant)
                with TemporaryDirectory() as tmp:
                    copy = Path(tmp)/"crates"
                    shutil.copytree(tree,copy)
                    p.install(copy,variant)
                    self.assertEqual(row["tree"],tree_digest(copy))
                self.assertEqual(row["witness"],sha256(p.witness_source(variant).encode()).hexdigest())
                lines = list(p.expected(variant))
                self.assertEqual((len(lines),row["hits"],row["changed_hits"]),(288,192,changed))
                self.assertEqual(row["output"],sha256(("\n".join(lines)+"\n").encode()).hexdigest())
                # Every original build failed to forward the three slot promises.
                failed = p.MASKS.copy()
                if variant=="prior" or (variant=="counters" and label=="after"):
                    failed += p.TARGETS[variant]
                self.assertEqual(row["verdict"],"all-refused" if variant=="masks" else "partial")
                self.assertEqual(row["failed"],sorted(failed))


if __name__ == "__main__":
    unittest.main()
