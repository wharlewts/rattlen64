"""Replay the recorded stdout digest and challenge the comparison logic."""
import hashlib
import json
import unittest

import check_paths as dp


def trace():
    rows = []
    for variant, cases in enumerate(dp.PAIRS):
        for source, (ram, sp) in enumerate(cases):
            rows.extend([dp.commands(ram), dp.commands(sp), dp.observation(variant, source)])
    return rows


def encode(rows):
    return ''.join(' '.join(map(str, row)) + '\n' for row in rows).encode('ascii')


class TestDPPaths(unittest.TestCase):
    def test_observation_digest(self):
        report = json.loads((dp.HERE / 'results.json').read_text())
        fixture = (dp.HERE / 'src/main.rt').read_bytes()
        self.assertEqual(report.pop('fixture_sha256'), hashlib.sha256(fixture).hexdigest())
        report.pop('tree')
        self.assertEqual(dp.check(encode(trace())), report)

    def test_wrong_source_with_correct_selector_and_pointers(self):
        for variant in (2, 3):
            for source in (0, 1):
                rows = trace()
                row = rows[variant * 6 + source * 3 + 2]
                # Keep the requested source ID, XBUS bit, and all pointers.
                row[7:] = dp.observation(variant, 1 - source)[7:]
                with self.assertRaisesRegex(ValueError, f'variant={variant} source={source} row=2'):
                    dp.check(encode(rows))

    def test_single_field_corruption(self):
        for source in (0, 1):
            for column in range(17):
                rows = trace()
                row = rows[8 + source * 3]
                row[column] = 'false' if column == 16 else row[column] ^ 1
                with self.assertRaisesRegex(ValueError, 'variant=1'):
                    dp.check(encode(rows))

    def test_list_corruption_and_incomplete_trace(self):
        rows = trace()
        for bad in [rows[:-1], rows + rows[:1], rows[3:] + rows[:3]]:
            with self.assertRaises(ValueError):
                dp.check(encode(bad))
        rows[7][4] = 0
        with self.assertRaisesRegex(ValueError, 'variant=1 source=0 row=1'):
            dp.check(encode(rows))

    def test_idle_and_empty_are_distinct(self):
        for source in (0, 1):
            idle = dp.observation(0, source)
            empty = dp.observation(7, source)
            self.assertNotEqual(idle[3:7], empty[3:7])
            self.assertEqual(idle[7:], empty[7:])
