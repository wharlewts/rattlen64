import unittest

import cop1_capture as c


class BoundaryCapture(unittest.TestCase):
    def test_result_width(self):
        row = [(0, 0), (0x80000000, 0), (0x01001004, 0), (0, c.SITE)]
        cvt = list(c.extract('cvtwd', row * 32))
        self.assertEqual(cvt[0], ['80000000', '0', '01001004', '00000000', '00000000'])
        row[3] = (0, 0)
        mul = list(c.extract('mulraw', row * 32))
        self.assertEqual(mul[0][0], '8000000000000000')

    def test_recovery(self):
        row = [(0, 0), (0xdeadbeef, 1), (0x01020003, 60), (c.SITE, c.SITE)]
        self.assertEqual(list(c.extract('cvtwd', row * 32))[0][1], '1')
        for index, changed in [(0, (0, 1)), (1, (0, 2)), (3, (c.SITE+4, c.SITE)),
                               (3, (c.SITE, c.SITE+4))]:
            bad = row.copy()
            bad[index] = changed
            with self.assertRaises(ValueError):
                list(c.extract('cvtwd', bad * 32))
        with self.assertRaises(ValueError):
            list(c.extract('cvtwd', row * 31))


class PublishedBoundary(unittest.TestCase):
    def test_inventory(self):
        table = c.Path(__file__).resolve().parents[2] / 'docs/validation/cop1-boundary.csv'
        with table.open() as stream:
            rows = list(c.csv.DictReader(stream))
        self.assertEqual(len(rows), 160)
        for n, name in enumerate(c.PROFILES):
            for i, packet in enumerate(c.packets(name)):
                row = rows[n*32+i]
                a, lo, b, low, initial = packet
                self.assertEqual((row['profile'], row['rom_sha256'], int(row['id'])),
                                 (name, c.PROFILES[name][2], 3200+i))
                self.assertEqual((int(row['a'], 16), int(row['b_or_guard'], 16),
                                  int(row['initial'], 16)), (a << 32 | lo, b << 32 | low, initial))
                for field in c.FIELDS:
                    self.assertEqual(len({row[f'{k}_{field}'] for k in
                                          ('default', 'pipeline', '1', '2', '3')}), 1)
                if name == 'mulraw' and i in (0, 4):
                    self.assertEqual((row['1_result'], row['1_fcsr']),
                                     ('8000000000000000', '0100300c'))
                if name != 'mulraw' and i in (4, 5, 6, 7):
                    if name == 'cvtwd' and i == 7:
                        self.assertEqual((row['1_result'], row['1_fcsr'], row['1_cause'],
                                          row['1_epc'], row['1_exceptions']),
                                         ('deadbeef', '01020003', '0000003c', '800006ac', '1'))
                    else:
                        self.assertEqual((row['1_result'], row['1_fcsr'], row['1_exceptions']),
                                         ('80000000', f'{initial | 0x1004:08x}', '0'))
