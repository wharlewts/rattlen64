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
        src = SOURCE.splitlines()
        m, = (i for i, s in enumerate(src, 1) if s.startswith('pub fn dcache_read_u16_vi('))
        auto = ("error: `dcache-dcache_read_u16_vi` has goals that its tactic doesn't prove\n"
                f'   --> src/dcache.rt:{m}:1\n{m} | {src[m-1]}\n'
                'goal returns, line 200 : ...\npub dcache-dcache_read_u16_vi-returns ...\n' + verdict)
        for name, text in [('write-dirty', explicit), ('read-half', auto)]:
            self.assertTrue(cm.rejected(cm.ROOT, name, 101, text))
            for code in (None, 0, 1, 124):
                self.assertFalse(cm.rejected(cm.ROOT, name, code, text))
            for bad in (text.replace('-->', '---'), text.replace('cache', 'other'),
                        text + 'error: syntax error', text.replace(verdict, '')):
                self.assertFalse(cm.rejected(cm.ROOT, name, 101, bad))
        self.assertFalse(cm.rejected(cm.ROOT, 'write-mask', 101, explicit))
        self.assertFalse(cm.rejected(cm.ROOT, 'read-word', 101, auto))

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
            for name in [None, *cm.HITS, 'miss', *cm.MISSES]:
                with self.subTest(name=name):
                    miss = name == 'miss' or name in cm.MISSES
                    fixture = 'cache_miss_witness.rs' if miss else 'cache_witness.rs'
                    (out / 'lib.rs').write_text(src + Path(__file__).with_name(fixture).read_text())
                    body = cm.mutate(SOURCE, name) if name in cm.ALL else SOURCE
                    (out / 'dcache.rs').write_text(executable(body))
                    subprocess.run([RUSTC, '--edition=2021', '-C', 'overflow-checks=yes',
                                    'lib.rs', '-o', 'witness'], cwd=out, check=True)
                    result = subprocess.check_output([out / 'witness'], text=True).strip()
                    if name in cm.MISSES:
                        self.assertRegex(result, r'^miss mode=\d+ tag=\d+ size=\d+$')
                    elif name == 'miss':
                        self.assertEqual(result, 'ok 2048')
                    else:
                        self.assertEqual(result, cm.HITS[name][0] if name else 'ok 1462')
