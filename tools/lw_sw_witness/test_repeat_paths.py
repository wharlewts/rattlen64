"""Check exact sources, assembly words, setup states and directed proof results."""
from hashlib import sha256
import json
from pathlib import Path
import re
from struct import unpack_from
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest

from prove_repeat_lw import BASE, EXTENDED, FULL_100PCT_CONTRACTS, HERE, M1_STRICT_WAVE2, MASKED, PATCHED, ROOT, SILICON_FIXES, WAVE3_SILICON_TIER1_MUT, apply_paths, sources, tree_digest
from prove_repeat_paths import LEGACY, report, verdict
from repeat_program import manifest, program
from run_repeat_paths import FAULTS, ROWS, validate


def read(name):
    return json.loads((HERE / name).read_bytes())


def check_additions(old, new):
    for path in ('n64/src/lib.rt', 'n64/src/mem.rt'):
        expected = (old / path).read_text().splitlines()
        actual = (new / path).read_text().splitlines()
        while expected:
            before, after = expected.pop(0), actual.pop(0)
            if before == after:
                continue
            if after.startswith(before + ' ensures ') and before.lstrip().startswith('ensures '):
                after = after[len(before):]
            else:
                expected.insert(0, before)
            if not re.fullmatch(r'ghost \{ from Rattle\.rattlen64_n64\.specs use [a-z_, ]+ \};'
                                r'|(?: +ensures \{ [^{};]+ \})+', after):
                raise ValueError(after)
        if actual:
            raise ValueError('extra code')


class Paths(unittest.TestCase):
    def test_sources(self):
        with TemporaryDirectory() as d:
            base, single = sources(Path(d))
            self.assertEqual((tree_digest(base), tree_digest(single)), (BASE, PATCHED))
            apply_paths(single)
            self.assertEqual(tree_digest(single), EXTENDED)
            self.assertEqual(tree_digest(ROOT / 'crates'), WAVE3_SILICON_TIER1_MUT)
            check_additions(base, single)
        patch = (HERE / 'repeat-paths.patch').read_text()
        self.assertNotRegex(patch, r'\b(axiom|sorry|admit|unsafe|postulate)\b')

    def test_assembled_words(self):
        self.assertEqual(manifest(), read('repeat-programs.json'))
        src = (HERE / 'repeat_paths.rt').read_text()
        block = src.split('let program = [')[1].split('];')[0]
        for fetch, lane, store in ROWS:
            words = re.sub(r'//.*', '', block)
            for key, result in [('hit', fetch == 1), ('store', store), ('fetch == 0', fetch == 0)]:
                words = re.sub('if ' + key + r' \{ (\w+) \} else \{ (\w+) \}',
                               lambda m: m[1] if result else m[2], words)
            lo = 0x27f0 | lane << 2
            setup = [int(w.split('|')[0].strip().removesuffix('u32'), 0) | (lo if '|' in w else 0)
                     for w in words.split(',') if w.strip()]
            guest = program(fetch, lane, store)
            self.assertEqual(tuple(setup), unpack_from('>22I', guest, 0x1000))
            self.assertEqual(unpack_from('>III', guest, 0x47f8),
                             (0x420198fa, (0xad280000 if store else 0x8d280000) | lo, 0x8d8e0000))

    def test_witnesses(self):
        doc = read('repeat-paths-results.json')
        self.assertEqual(doc['tree'], EXTENDED)
        self.assertEqual(doc['witness_sha256'], sha256((HERE/'repeat_paths.rt').read_bytes()).hexdigest())
        expected = {'baseline': [], **{k: v[-1] for k, v in FAULTS.items()}}
        for row in doc['cases']:
            validate(CompletedProcess([], 0, '\n'.join(row['output'])), expected.pop(row['case']))
        self.assertFalse(expected)

    def test_panel(self):
        doc = read('repeat-paths-proofs.json')
        rows = doc['results']
        self.assertEqual(doc, report(rows))
        for key in FAULTS:
            if key.startswith('store-'):
                self.assertEqual(rows['prior-' + key], 'proved')
                self.assertEqual(rows['new-' + key], dict(owner='n64', failed=[1699], limits=[]))
            else:
                for side in ('prior-', 'new-'):
                    self.assertEqual(rows[side + key], 'unclassified')
        for name, fault in LEGACY.items():
            row = rows['new-' + name]
            self.assertEqual(row['owner'], fault[0].split('/')[0])
            self.assertTrue(row['failed'])
            self.assertFalse(row['limits'])
        with self.assertRaises(ValueError):
            verdict('n64', 101, 'error: syntax error')
