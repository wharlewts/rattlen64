import unittest
from unittest.mock import patch

import n64_replay as replay


class ReplayTests(unittest.TestCase):
    def test_function_disambiguates_same_text(self):
        rows = list(replay.relocate())
        self.assertCountEqual([r['id'] for r in rows], replay.EXPECTED)
        by_id = {r['id']: r for r in rows}
        self.assertEqual(by_id['n64-E2']['function'], 'sync_after_sp_dma')
        self.assertEqual(by_id['n64-N2']['function'], 'vi_read_u16')

    def test_missing_or_ambiguous_site(self):
        sites = list(replay.mutate.candidates(replay.ROOT, 'n64'))
        for variant in ([], sites + sites):
            with patch.object(replay.mutate, 'candidates', return_value=variant):
                with self.assertRaises(ValueError):
                    list(replay.relocate())

    def test_wrong_and_missing_witnesses(self):
        for key in ('n64-E1', None):
            changed = replay.EXPECTED.copy()
            if key:
                changed[key] += 1
            with patch.object(replay, 'observe', side_effect=[replay.EXPECTED, changed]):
                with self.assertRaises(ValueError):
                    replay.witnesses([dict(id='n64-N3')], 1)

    def test_proof_failures_are_not_kills(self):
        keys = [*replay.EXPECTED, 'base-n64', 'base-history']
        rows = [dict(id=key, own=dict(rc=0, errors=[], goals=[]), verdict='survived')
                for key in keys]
        self.assertEqual(set(replay.classify(rows)), set(keys))
        for bad in (rows[1:], rows + rows):
            with self.assertRaises(ValueError):
                replay.classify(bad)
        for rc in (101, None):
            rows[0].update(own=dict(rc=rc, errors=['tool failure'], goals=[]), verdict='killed')
            with self.assertRaises(ValueError):
                replay.classify(rows)


if __name__ == '__main__':
    unittest.main()
