"""Pin and compare the 18 non-eviction paths against all three prior trees."""
from itertools import product
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from prove_repeat_lw import EXTENDED, materialize, preserve_tree, sources, tree_digest


DIGESTS = (
    "bf20ceca6ba64ddfcae62a6e7902a94bec0dbf6de4fd700cf2c3dd3cf9da74c9",
    "252d6fb6be72bcb399c0e72b5d85d6d4b941984d17a5dccf7d5ecb152a429b5a",
    "25fd80471c5fb3737207138e5ea00e7d436622f2b95467716226fe4ca8668840",
    "d143059bae1f1d5b26a96e8a6a40d25b8271feb71178ef0575be5f901a7e4b86",
)
OPS = ("lw","sw")
FETCH = ("uncached","hit","miss")
GUARD = " bit_and pre.bus.mi.mode 128 ≡ 0 →"
MODE = " × post.bus.mi.mode ≡ pre.bus.mi.mode"
HITS = {f"step_{op}_fetch_{f}_data_hit" for op,f in product(OPS,FETCH)}
REFILLS = {f"step_{op}_fetch_uncached_data_{k}" for op,k in product(OPS,("clean_miss","invalid"))}
SHARED = {f"cached_{op}_no_writeback" for op in OPS}
BUS = {"aligned_lw_hit","aligned_lw_no_writeback","execute_lw_hit","execute_lw_no_writeback"}
STORE = {"execute_sw_hit","execute_sw_no_writeback"}


def definitions(crates):
    text = (crates/"n64/specs/Lib.antt").read_text()
    text = re.sub(r"--[^\n]*","",text)
    chunks = re.split(r"(?m)(?=^(?:abbrev|unfoldable) pub )",text)[1:]
    defs = {chunk.split()[2]:" ".join(chunk.split()) for chunk in chunks}
    if len(defs) != len(chunks):
        raise ValueError("duplicate spec name")
    return defs


def body(path):
    # These pinned sources contain flat ghost imports and ensures blocks.
    # Compare normalized text only, without inferring general equivalence.
    text = re.sub(r"ghost\s*\{[^{}]*\}\s*;","",path.read_text())
    text = re.sub(r"ensures\s*\{[^{}]*\}","",text)
    return " ".join(text.split())


def step_clauses(crates):
    text = (crates/"n64/src/lib.rt").read_text().split("pub fn step(&mut self)",1)[1]
    head = text.split("\n    {",1)[0]
    return {i:" ".join(term.split()) for i,term in enumerate(re.findall(r"ensures\s*\{([^{}]*)\}",head),1)}


class PreserveScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory(prefix="preserve-scope-")
        cls.addClassCleanup(scratch.cleanup)
        root = Path(scratch.name)
        release,one = sources(root/"earlier")
        cls.trees = (release,one,materialize(root/"extended", EXTENDED),preserve_tree(root/"overlay"))
        cls.specs = [definitions(c) for c in cls.trees]

    def test_pinned_trees_and_executable_text(self):
        self.assertEqual(tuple(map(tree_digest,self.trees)),DIGESTS)
        for name in ("lib.rt","mem.rt"):
            self.assertEqual(len({body(c/"n64/src"/name) for c in self.trees}),1)

    def test_exact_statement_delta(self):
        release,one,six,new = self.specs
        self.assertEqual(tuple(map(len,self.specs)),(67,73,82,82))
        self.assertLessEqual(release.items(),one.items())
        self.assertLessEqual(one.items(),six.items())
        self.assertEqual(six.keys(),new.keys())
        self.assertEqual({name for name in six if six[name]!=new[name]},
                         HITS | REFILLS | SHARED | BUS | STORE)
        for name,statement in six.items():
            if statement == new[name]:
                continue
            with self.subTest(name=name):
                self.assertEqual(statement.count(GUARD),1)
                want = statement.replace(GUARD,"")
                if name in BUS:
                    self.assertIn("post.bus ≡ pre.bus",want)
                else:
                    memory = " × post.bus.rdram ≡ pre.bus.rdram"
                    self.assertEqual(want.count(memory),1)
                    want = want.replace(memory,memory+MODE)
                self.assertEqual(new[name],want)

    def test_direct_intervention_targets(self):
        for tree in self.trees:
            clauses = step_clauses(tree)
            self.assertIn("self.new.cpu.gpr 0 ≡ Some 0",clauses[1])
            for i,f in zip((4,8,12),FETCH,strict=True):
                for j,op in enumerate(OPS):
                    self.assertEqual(clauses[i+j],f"step_{op}_fetch_{f}_data_hit self.old self.new")
            for i,op in enumerate(OPS,14):
                self.assertEqual(clauses[i],f"step_{op}_fetch_uncached_data_no_writeback self.old self.new")
            for i,f in enumerate(FETCH[1:],17):
                self.assertEqual(clauses[i],f"step_fetch_{f}_data_replacements self.old self.new")

    def test_no_writeback_partition(self):
        spec = self.specs[-1]
        clean = "line.valid ≡ true → line.dirty ≡ false → line.tag ≢ pa / 4096 →"
        guard = "¬ (line.valid ≡ true × line.dirty ≡ true) → ¬ (line.valid ≡ true × line.tag ≡ pa / 4096) →"
        for op in OPS:
            prefix = f"step_{op}_fetch_uncached_data_"
            for k,premise in (("clean_miss",clean),("invalid","line.valid ≡ false →")):
                self.assertIn(premise,spec[prefix+k])
                self.assertIn(prefix+k+" pre post",spec[prefix+"no_writeback"])
            self.assertIn(guard,spec[f"cached_{op}_no_writeback"])
            self.assertIn(f"cached_{op}_no_writeback pre post word fetched code_frame",spec["cached_replacements"])
        for f in FETCH[1:]:
            self.assertIn("cached_replacements pre post word",spec[f"step_fetch_{f}_data_replacements"])
        for valid,dirty,match in product((False,True),repeat=3):
            direct = (valid and not dirty and not match) or not valid
            shared = not (valid and dirty) and not (valid and match)
            self.assertEqual(direct,shared)
            self.assertEqual(sum([shared,valid and match,valid and dirty and not match]),1)
