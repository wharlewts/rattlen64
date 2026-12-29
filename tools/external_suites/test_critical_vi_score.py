"""Synthetic VI contrasts with an adversarial repeat and a failed readback."""
import unittest
import critical_vi_score as vi


def synthetic(effect):
    data = {}
    for name, layout in vi.LAYOUTS.items():
        for i in range(3):
            total = 18432
            if layout.conflict:
                total = 102700 if layout.state == 'x13' else 86700
                if layout.mode == 'active':
                    total += effect
            data[name, str(i+1)] = dict(sum_2011=total, ones_2011=1024, marker_2011=0, data_2011=0)
    return data


class ViControls(unittest.TestCase):
    def test_signed_limits(self):
        for x, expected in ((1025, 'active_slower'), (-1025, 'active_faster'),
                            (1024, 'inside_band'), (-1024, 'inside_band')):
            result = vi.visit(synthetic(x), 2011)['comparisons']
            self.assertEqual(result['hot']['differences'], [0, 0, 0])
            for name in ('x13', 'x20'):
                self.assertEqual(result[name]['result'], expected)
                self.assertEqual(result[name]['bounds'], [x, x])

    def test_cross_repeat(self):
        data = synthetic(1200)
        for mode in ('active', 'blank'):
            data['cv-a0-x13-' + mode, '1']['sum_2011'] += 500
        check = vi.visit(data, 2011)['comparisons']['x13']
        self.assertEqual(check['differences'], [1200]*3)
        self.assertEqual(check['bounds'], [700, 1700])
        self.assertEqual(check['result'], 'unresolved')

    def test_controls(self):
        for key, value in [('data', 1 << 31), ('ones', 2049), ('marker', 1), ('sum', 18433)]:
            data = synthetic(1500)
            data['cv-a0-hot-active', '1'][key+'_2011'] = value
            visit = vi.visit(data, 2011)
            self.assertTrue(visit['errors'])
            self.assertEqual(visit['comparisons']['x20']['result'], 'unresolved')
