"""Controls for the spent panel, independent of any local proof toolchain."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import wave9_inventory as w


class Inventory(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((w.BUNDLE / 'ff4a16e.json').read_text())
        self.lines = (w.BUNDLE / 'ff4a16e.jsonl').read_text().splitlines()
        self.witnesses = (w.BUNDLE / 'witness.jsonl').read_text().splitlines()

    def test_reconstruction(self):
        panel = w.check()['ff4a16e']
        expected = {
            'bits': (9, 0, 0), 'bus': (6, 3, 0), 'cop0_tlb': (8, 1, 0),
            'cache': (6, 2, 1), 'rdp': (8, 1, 0), 'pif': (6, 3, 0),
            'vi_ai': (8, 1, 0), 'history': (9, 0, 0), 'vr4300': (4, 3, 2),
            'rcp_dma': (9, 0, 0), 'rsp': (4, 5, 0), 'n64': (3, 4, 2),
        }
        self.assertEqual(set(panel), set(expected))
        for crate, (k, s, i) in expected.items():
            self.assertEqual([len(panel[crate][v]) for v in w.OUTCOMES], [k, s, 0, i, 0])
        self.assertEqual(panel['n64']['survived'], ['n64-E1', 'n64-E2', 'n64-E3', 'n64-E8'])
        self.assertEqual(panel['rsp']['survived'], ['rsp-E2', 'rsp-E3', 'rsp-E7', 'rsp-E8', 'rsp-E9'])
        self.assertEqual({key for c in panel.values() for key in c['invalid']},
                         {'cache-E9', 'vr4300-E4', 'vr4300-E7', 'n64-E5', 'n64-E6'})
        self.assertEqual([k for k, (a, b) in w.witness.EXPECTED.items() if a == b], ['rsp-E7'])
        for lane in range(8):
            self.assertEqual(((lane - 8) % (1 << 32)) & 15, lane + 8)

    def test_same_seed_different_plans(self):
        a, b = [json.loads((w.BUNDLE / f'{rev}.json').read_text()) for rev in ('36c3806', '2a0406f')]
        self.assertEqual((a['seed'], b['seed']), (20261235, 20261235))
        self.assertEqual([len(x['mutants']) for x in (a, b)], [108, 109])
        self.assertEqual([m for m in a['mutants'] if m['crate'] != 'n64'],
                         [m for m in b['mutants'] if m['crate'] != 'n64'])
        self.assertEqual(b['mutants'][-1]['id'], 'n64-N1')
        self.assertEqual(b['mutants'][-1]['function'], 'default_rect_rgb')
        self.assertFalse(b['mutants'][-1]['annotated'])
        self.assertNotEqual(a['crates_sha256'], b['crates_sha256'])

    def test_same_seed_worker_streams(self):
        panels = w.check()
        a, b = panels['36c3806'], panels['2a0406f']
        for panel, expected in ((a, [78, 29, 0, 1, 0]), (b, [77, 31, 0, 1, 0])):
            self.assertEqual([sum(len(c[v]) for c in panel.values()) for v in w.OUTCOMES], expected)
            self.assertEqual(panel['cop0_tlb']['invalid'], ['cop0_tlb-E4'])
        for crate in a.keys() - {'n64'}:
            self.assertEqual(a[crate], b[crate])
        self.assertEqual(a['n64']['killed'], ['n64-E2', 'n64-E8'])
        self.assertEqual(b['n64']['killed'], ['n64-E8'])
        self.assertIn('n64-N1', b['n64']['survived'])

    def test_repeat_and_separate_equivalence_score(self):
        first, second = [{r['id']: r for r in map(json.loads, (w.BUNDLE / f).read_text().splitlines())}
                         for f in ('witness.jsonl', 'repeat.jsonl')]
        self.assertEqual(len(first), 24)
        self.assertEqual(first.keys(), second.keys())
        for key in first:
            self.assertNotEqual(first[key]['binary_sha256'], second[key]['binary_sha256'])
            self.assertEqual(first[key]['stdout_sha256'], second[key]['stdout_sha256'])
        command = [sys.executable, '-B', str(w.HERE / 'mutate.py'), 'score',
                   '--mutants', str(w.BUNDLE / 'ff4a16e.json'),
                   '--results', str(w.BUNDLE / 'ff4a16e.jsonl')]
        raw = subprocess.check_output(command, text=True)
        reviewed = subprocess.check_output(command + ['--equivalent', str(w.BUNDLE / 'reviewed-eq.json')],
                                           text=True)
        self.assertIn('| total | 80 | 23 | 0 | 5 | 0 | 80/103 |', raw)
        self.assertIn('| total | 80 | 22 | 1 | 5 | 0 | 80/102 |', reviewed)

    def test_missing_duplicate_and_bad_base(self):
        for lines in (self.lines[1:], self.lines + self.lines[:1]):
            with self.assertRaises(ValueError):
                w.inventory(self.plan, lines)
        rows = list(map(json.loads, self.lines))
        base = next(r for r in rows if r['id'] == 'base-n64')
        base.update(own=dict(rc=None, errors=['timeout']), verdict='timeout')
        with self.assertRaisesRegex(ValueError, 'failed control'):
            w.inventory(self.plan, map(json.dumps, rows))

    def test_relabelled_results(self):
        rows = list(map(json.loads, self.lines))
        survivor = next(r for r in rows if r['id'] == 'n64-E1')
        survivor['verdict'] = 'killed'
        with self.assertRaisesRegex(ValueError, 'inconsistent verdict'):
            w.inventory(self.plan, map(json.dumps, rows))
        survivor['verdict'] = 'survived'
        kill = next(r for r in rows if r['id'] == 'n64-E4')
        survivor['id'], kill['id'] = kill['id'], survivor['id']
        ledger = w.inventory(self.plan, map(json.dumps, rows))
        with self.assertRaisesRegex(ValueError, 'witnessed set'):
            w.check_witnesses(ledger, self.witnesses)

    def test_witness_receipts(self):
        panel = w.inventory(self.plan, self.lines)
        for lines in (self.witnesses[1:], self.witnesses + self.witnesses[:1]):
            with self.assertRaises(ValueError):
                w.check_witnesses(panel, lines)
        rows = list(map(json.loads, self.witnesses))
        rows[1]['id'], rows[2]['id'] = rows[2]['id'], rows[1]['id']
        with self.assertRaisesRegex(ValueError, 'unexpected observations'):
            w.check_witnesses(panel, map(json.dumps, rows))
        rows[0]['values']['bus-E1'] = 1
        with self.assertRaisesRegex(ValueError, 'stdout digest'):
            w.check_witnesses(panel, map(json.dumps, rows))

    def test_cli_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / 'bundle'
            shutil.copytree(w.BUNDLE, bundle)
            command = [sys.executable, '-B', str(w.HERE / 'wave9_inventory.py'), '--bundle', str(bundle)]
            for name in ('ff4a16e.json', 'ff4a16e.jsonl', 'witness.jsonl', 'repeat.jsonl',
                         '36c3806.jsonl', '2a0406f.jsonl', 'reviewed-eq.json'):
                path = bundle / name
                path.unlink()
                run = subprocess.run(command, text=True, capture_output=True)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn('Release gate open', run.stdout)
                shutil.copyfile(w.BUNDLE / name, path)
            self.plan['crates_sha256'] = '0' * 64
            (bundle / 'ff4a16e.json').write_text(json.dumps(self.plan, indent=1) + '\n')
            run = subprocess.run(command, text=True, capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn('digest mismatch', run.stderr)
            shutil.copyfile(w.BUNDLE / 'ff4a16e.json', bundle / 'ff4a16e.json')
            run = subprocess.run(command, text=True, capture_output=True, check=True)
            self.assertIn('Original manifests unverified', run.stdout)
            self.assertIn('total 80 23 0 5 0', run.stdout)
            run = subprocess.run(command + ['--sources', tmp], text=True, capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn('source digest mismatch', run.stderr)


if __name__ == '__main__':
    unittest.main()
