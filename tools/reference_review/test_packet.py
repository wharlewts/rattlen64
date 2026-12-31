"""Negative controls for source inventory and synthetic observations."""
from collections import Counter
from copy import deepcopy
from itertools import product
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import packet


class Inventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current = packet.packet()

    def test_exact_ids(self):
        cases = self.current['cases']
        base = list(product(('lw', 'sw'), ('uncached', 'hit', 'miss'),
                            ('uncached', 'hit', 'clean', 'invalid', 'dirty')))
        self.assertCountEqual((r['id'] for r in cases['base']), ('.'.join(('base', *x)) for x in base))
        self.assertCountEqual((r['id'] for r in cases['repeat']),
                              (f'repeat.{op}.{f}.dirty' for op, f, d in base if d == 'dirty'))
        self.assertCountEqual((r['opcode'] for r in cases['imm6']), [9, 12, 13, 14, 15, 25])
        for group, count in [('base', 17), ('repeat', 4), ('imm6', 1)]:
            self.assertEqual(len({r['clause_path'][0] for r in cases[group]}), count)
        self.assertEqual(len(set(self.current['cache_controls_required'])), 44)

    def test_mode_and_field_limits(self):
        cases = self.current['cases']
        self.assertEqual(Counter(r['claims']['mi.mode'] for r in cases['base']),
                         {'preserved': 18, 'unstated': 12})
        for row in cases['repeat']:
            for field in ('mi.mode', 'rdram'):
                self.assertEqual(row['claims'][field], packet.Claim.GUARDED)
        for row in sum(cases.values(), []):
            self.assertEqual(row['claims']['cop0.other'], 'unstated')
            self.assertEqual(row['runtime'], 'unrun_by_inventory')

    def test_leaf_conditions_match_map(self):
        spec = (packet.ROOT / 'crates/n64/specs/Lib.antt').read_text().splitlines()
        for row in sum(self.current['cases'].values(), []):
            start = self.current['spec_lines'][row['clause_path'][-1]] - 1
            leaf = '\n'.join(spec[start:spec.index('', start)])
            mode = row['claims']['mi.mode']
            self.assertEqual('post.bus.mi.mode ≡ pre.bus.mi.mode' in leaf, mode == 'preserved')
            self.assertEqual('post.bus.mi.mode' in leaf, mode != 'unstated')
            self.assertEqual('bit_and pre.bus.mi.mode 128 ≢ 0' in leaf, row['entry_repeat'] == 'armed')
            self.assertEqual('bit_and pre.bus.mi.mode 128 ≡ 0' in leaf, row['entry_repeat'] == 'clear')
            self.assertEqual('post.cpu.exc_raised ≡ 0' in leaf, row['id'].startswith('imm6.'))

    def test_mutated_packets_rejected(self):
        packet.verify(packet.encode(self.current), self.current)
        for change in [
            lambda r: r.update(crates_sha256='0' * 64),
            lambda r: r['inputs_sha256'].pop('tools/lw_sw_witness/cached.rt'),
            lambda r: r['cache_controls_required'].pop(),
            lambda r: r['cases']['base'].pop(),
            lambda r: r['cases']['base'].append(r['cases']['base'][0]),
            lambda r: r['cases']['repeat'][0].update(id='base.lw.uncached.dirty'),
            lambda r: r['cases']['imm6'][0].update(runtime='passed'),
            lambda r: r['cases']['base'][0]['claims'].update({'mi.mode': 'preserved'}),
            lambda r: r.update(disposition='approved'),
        ]:
            changed = deepcopy(self.current)
            change(changed)
            with self.assertRaises(ValueError):
                packet.verify(packet.encode(changed), self.current)

    def test_citations_hashed(self):
        doc = packet.ROOT / 'docs/spec/reference-review.md'
        for link in re.findall(r'\]\(([^)]+)\)', doc.read_text()):
            path = (doc.parent / link.split('#')[0]).resolve()
            if path.is_dir():
                path = path / 'Rattle.json'
            self.assertIn(path.relative_to(packet.ROOT).as_posix(), self.current['inputs_sha256'])

    def test_source_drift_rejects_unchanged_packet(self):
        raw = packet.encode(self.current)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'crates').symlink_to(packet.ROOT / 'crates', target_is_directory=True)
            for name in self.current['inputs_sha256']:
                if not name.startswith('crates/'):
                    (root / name).parent.mkdir(parents=True, exist_ok=True)
                    (root / name).write_bytes((packet.ROOT / name).read_bytes())
            with patch.object(packet, 'ROOT', root):
                packet.verify(raw, packet.packet())
                for name in ('tools/lw_sw_witness/repeat_boundaries.md',
                             'tools/verify_cleanroom/check_recorded.py',
                             'tools/verify_cleanroom/proof_jobs.py'):
                    path = root / name
                    original = path.read_bytes()
                    path.write_bytes(original + b'\n')
                    with self.assertRaisesRegex(ValueError, 'inventory differs'):
                        packet.verify(raw, packet.packet())
                    path.write_bytes(original)
                packet.verify(raw, packet.packet())

    def test_remapping_required_on_source_change(self):
        with patch.dict(packet.PINS, {'crates/n64/specs/Lib.antt': '0' * 64}):
            with self.assertRaisesRegex(ValueError, 'remap coverage'):
                packet.packet()


class LLAddr(unittest.TestCase):
    raw = (packet.HERE / 'twins.txt').read_bytes()

    def test_observed_divergence_and_control(self):
        result = packet.twins(self.raw)
        self.assertEqual(result['cycle_erasure'], 'failed')
        self.assertEqual([r['equal'] for r in result['pairs']], [True, False, True, False])
        self.assertEqual(result['stdout_sha256'],
                         'b04c0daad8025356c117e49a34714f69c1d9f7f3c9c2896706af78a842258870')

    def test_bad_observations(self):
        rows = self.raw.splitlines(keepends=True)
        for bad in (self.raw[:-1], self.raw + rows[0], self.raw[len(rows[0]):],
                    rows[0] + rows[0] + b''.join(rows[2:]), self.raw.replace(b' 17', b' 34'),
                    self.raw.replace(b'true true true', b'true false true')):
            with self.assertRaises(ValueError):
                packet.twins(bad)
