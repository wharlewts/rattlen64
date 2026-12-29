"""Validate D-cache controls without relying on a local Rattle installation."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import cache_mutations as cm

SOURCE = (cm.ROOT / 'cache/src/dcache.rt').read_text()
RUSTC = os.environ.get('RUSTC') or shutil.which('rustc') or str(Path.home() / '.cargo/bin/rustc')


def executable(src):
    src = re.sub(r'^ *(?:ensures|requires) \{[^}]*\}\n', '', src, flags=re.M)
    return '\n'.join(line for line in src.splitlines() if not line.startswith(
        ('ghost { from ', '#![dialect(', '#![targets(', '#![total]', '#[derive(Drop)]'))) + '\n'


class CacheMutationTests(unittest.TestCase):
    def test_equality_display(self):
        pairs = {
            'write-index': ('true ≡ x3.element-value.value.dirty', 'Path Bool true x3.element-value.value.dirty'),
            'dirty-write-word': ('x16 ≡ known.args.val % 2 ^ 8', 'Path ℕ x16 (known.args.val % 2 ^ 8)'),
            'write-offset': ('known.args.val ≡ get_or known.args.rdram.new (known.args.paddr / 16 * 16 + j) 0',
                             'Path ℕ known.args.val (get_or known.args.rdram.new (known.args.paddr / 16 * 16 + j) 0)'),
        }
        for name, terms in pairs.items():
            for term in terms:
                self.assertTrue(cm.field_matches(name, cm.MISS, term))
                self.assertFalse(cm.field_matches(name, cm.MISS, term + ' + 1'))
            self.assertFalse(cm.field_matches(name, cm.MISS, ' ≡ '.join(reversed(terms[0].split(' ≡ ')))))
        fill = ('get_or known.after-if-valid-2.rdram known.wrapping_add.result 0 ≡ '
                'get_or known.after-if-valid-2.rdram ((known.line_base.result + j) % 4294967296) 0')
        self.assertTrue(cm.field_matches('fill-byte', 'loop-off-preserved', fill))
        self.assertFalse(cm.field_matches('fill-byte', 'loop-off-preserved', fill.replace('+ j', '+ i')))

    def test_unique_sites(self):
        mutants = {cm.mutate(SOURCE, name) for name in cm.ALL}
        self.assertEqual(len(mutants), len(cm.ALL))
        self.assertNotIn(SOURCE, mutants)
        for name in cm.ALL:
            with self.assertRaises(ValueError):
                cm.mutate(SOURCE + SOURCE, name)

    def test_refusals(self):
        proof = (cm.ROOT / 'cache/proofs/Lib.antt').read_text().splitlines()
        n = proof.index('dcache-dcache_write_u8_vi-returns known =') + 2
        verdict = 'error: the theorem of `rattlen64_cache` failed, so nothing is proved\n'
        explicit = (f'error: list a lemma — `grind` found no proof.\n   --> proofs/Lib.antt:{n}:5\n'
                    f'{n} | {proof[n-1]}\nthe goal fails, where it asks for\n'
                    '`(get_or known.args.cache.new.dcache (known.args.vaddr % 4294967296 / 16 % 512) '
                    'line).dirty ≡ true`\n' + verdict)
        miss_line = proof.index('dcache-dcache_write_u8_vi-returns-clause-unnamed-2 known =') + 2
        miss = (f'error: list a lemma — `grind` found no proof.\n   --> proofs/Lib.antt:{miss_line}:5\n'
                f'{miss_line} | {proof[miss_line-1]}\nthe goal fails, where it asks for\n'
                '`(get_or known.args.cache.new.dcache (known.args.vaddr % 4294967296 / 16 % 512) '
                'victim).dirty ≡ true`\n')
        self.assertFalse(cm.rejected(cm.ROOT, 'write-dirty', 101, explicit))
        explicit = explicit.replace(verdict, miss + verdict)
        src = SOURCE.splitlines()
        m, = (i for i, s in enumerate(src, 1) if s.startswith('pub fn dcache_read_u16_vi('))
        auto = ("error: `dcache-dcache_read_u16_vi` has goals that its tactic doesn't prove\n"
                f'   --> src/dcache.rt:{m}:1\n{m} | {src[m-1]}\n'
                '    goal returns, line 200 : ...\n    goal returns-clause-unnamed-2, line 200 : ...\n'
                'pub dcache-dcache_read_u16_vi-returns ...\n' + verdict)
        self.assertFalse(cm.rejected(cm.ROOT, 'dirty-read-half', 101, auto))
        dirty_only = auto.replace('    goal returns, line 200 : ...\n', '').replace(
            'vi-returns ...', 'vi-returns-clause-unnamed-2 ...')
        self.assertTrue(cm.rejected(cm.ROOT, 'dirty-read-half', 101, dirty_only))
        self.assertFalse(cm.rejected(cm.ROOT, 'read-half', 101, dirty_only))
        self.assertFalse(cm.rejected(cm.ROOT, 'read-half', 101, auto))
        auto = auto.replace('pub dcache-', '    goal returns-clause-unnamed-3, line 200 : ...\npub dcache-')
        self.assertFalse(cm.rejected(cm.ROOT, 'cross-read-u16', 101, auto))
        for name, text in [('write-dirty', explicit), ('read-half', auto)]:
            self.assertTrue(cm.rejected(cm.ROOT, name, 101, text))
            for code in (None, 0, 1, 124):
                self.assertFalse(cm.rejected(cm.ROOT, name, code, text))
            for bad in (text.replace('-->', '---'), text.replace('cache', 'other'),
                        text + 'error: syntax error', text.replace(verdict, '')):
                self.assertFalse(cm.rejected(cm.ROOT, name, 101, bad))
        self.assertFalse(cm.rejected(cm.ROOT, 'write-mask', 101, explicit))
        self.assertFalse(cm.rejected(cm.ROOT, 'read-word', 101, auto))

    def test_dirty_write_word_refusal(self):
        proof = (cm.ROOT / 'cache/proofs/Lib.antt').read_text().splitlines()
        n = proof.index('dcache-dcache_write_u32_vi-returns-clause-unnamed-2 known =') + 2
        log = ('error: list the hypothesis that the call needs, or take `only` out\n'
               f'   --> proofs/Lib.antt:{n}:5\n{n} | {proof[n-1]}\n'
               'under `only` the hypotheses are just those that the goal binds: `grind` found no proof.\n'
               'the goal fails, where it asks for `Path ℕ x16 (known.args.val % 2 ^ 8)`\n'
               'error: the theorem of `rattlen64_cache` failed, so nothing is proved\n')
        self.assertTrue(cm.rejected(cm.ROOT, 'dirty-write-word', 101, log))
        for bad in (log.replace('found no proof', 'stopped at its own limit'),
                    log.replace('val %', 'val /'), log.replace('Lib.antt', 'other.antt')):
            self.assertFalse(cm.rejected(cm.ROOT, 'dirty-write-word', 101, bad))

    def test_miss_obligations(self):
        proof = (cm.ROOT / 'cache/proofs/Lib.antt').read_text().splitlines()
        n = proof.index('dcache-dcache_writeback_keep_dirty_mi-returns-clause-unnamed-7 known =') + 2
        failure = (f'error: list a lemma — `grind` found no proof.\n   --> proofs/Lib.antt:{n}:5\n'
                   f'{n} | {proof[n-1]}\nthe goal fails, where it asks for\n'
                   '`known.args.mode.new ≡ bit_and known.args.mode.old 4294967167`\n'
                   'error: the theorem of `rattlen64_cache` failed, so nothing is proved\n')
        self.assertTrue(cm.rejected(cm.ROOT, 'repeat-consume', 101, failure))
        self.assertFalse(cm.rejected(cm.ROOT, 'repeat-length', 101, failure))
        self.assertFalse(cm.rejected(cm.ROOT, 'repeat-consume', 101, failure.replace('mode.new', 'mode.old')))

    def test_resident_read_refusal(self):
        proof = (cm.ROOT / 'cache/proofs/Lib.antt').read_text().splitlines()
        start = proof.index('dcache-dcache_read_u64_vi-returns-clause-unnamed-3 known =')
        n = next(i + 1 for i in range(start, len(proof)) if proof[i].startswith('    grind '))
        failure = (f'error: list a lemma — `grind` found no proof.\n   --> proofs/Lib.antt:{n}:5\n'
                   f'{n} | {proof[n-1]}\nthe goal fails, where it asks for\n'
                   '`known.if-dcache_offset-eq15.value ≡ bit_or (bit_or (bit_or (bit_or (get_or (get_or ...`\n'
                   'error: the theorem of `rattlen64_cache` failed, so nothing is proved\n')
        self.assertTrue(cm.rejected(cm.ROOT, 'cross-read-u64', 101, failure))
        self.assertFalse(cm.rejected(cm.ROOT, 'read-double', 101, failure))
        for bad in (failure.replace('eq15', 'eq14'), failure.replace('get_or', 'set'),
                    failure.replace('Lib.antt', 'other.antt'), failure + 'error: unrelated'):
            self.assertFalse(cm.rejected(cm.ROOT, 'cross-read-u64', 101, bad))

    def test_baseline_required(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(cm, 'run_job', return_value={'status': 'failed'}) as proof:
                self.assertFalse(cm.check(Path(temp) / 'out', 1, 1))
                proof.assert_called_once()

    @unittest.skipUnless(shutil.which(RUSTC), 'rustc unavailable')
    def test_executable_witnesses(self):
        # Synthetic Rust-subset runs only. No game data, ROM, controller or CPU steps.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for path in (cm.ROOT / 'cache/src').glob('*.rt'):
                (out / path.with_suffix('.rs').name).write_text(executable(path.read_text()))
            src = (out / 'lib.rs').read_text()
            # A dirty-only fault must leave every hit witness unchanged.
            hits = {None: 'ok 1462', **{k: v[0] for k, v in cm.HITS.items()},
                    **{k: 'ok 1462' for k in cm.DIRTY}}
            misses = {None: 'ok 13158',
                      **{k: v[0] + ' dirty=false' for k, v in cm.HITS.items()},
                      **{k: v[0] + ' dirty=true' for k, v in cm.DIRTY.items()}}
            physical = {None: 'ok 512', **{k: v[0] + ' offset=0 misses=0' for k, v in cm.PHYSICAL.items()}}
            physical.update({k: v[0] + ' offset=15 misses=0' for k, v in cm.CROSS.items()})
            resident = {None: 'ok 576', **{k: v[0] + ' offset=15' for k, v in cm.CROSS.items()}}
            helpers = {None: 'ok 2048', **{k: None for k in cm.MISSES}}
            for fixture, cases in [('cache_witness.rs', hits), ('cache_access_witness.rs', misses),
                                   ('cache_miss_witness.rs', helpers), ('cache_physical_witness.rs', physical),
                                   ('cache_resident_witness.rs', resident)]:
                (out / 'lib.rs').write_text(src + Path(__file__).with_name(fixture).read_text())
                for name, expected in cases.items():
                    with self.subTest(fixture=fixture, name=name):
                        body = cm.mutate(SOURCE, name) if name else SOURCE
                        (out / 'dcache.rs').write_text(executable(body))
                        subprocess.run([RUSTC, '--edition=2021', '-C', 'opt-level=1',
                                        '-C', 'overflow-checks=yes', 'lib.rs', '-o', 'witness'],
                                       cwd=out, check=True)
                        result = subprocess.check_output([out / 'witness'], text=True).strip()
                        if expected is None:
                            self.assertRegex(result, r'^miss mode=\d+ tag=\d+ size=\d+$')
                        else:
                            self.assertEqual(result, expected)
