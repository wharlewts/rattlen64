"""Cross-check synthetic constants independently and reject partial evidence."""
import hashlib
import json
from pathlib import Path
import re
from subprocess import CompletedProcess
import unittest

import repeat_boundaries as study


HERE = Path(__file__).resolve().parent
SRC = (HERE / 'repeat_boundaries.rt').read_bytes()


def vector(name):
    items = re.search(rf'const {name}: \[\w+; \d+\] = \[([^]]+)\];', SRC.decode()).group(1)
    return [int(value.strip(), 0) for value in items.split(',') if value.strip()]


class BoundaryTests(unittest.TestCase):
    def test_reconstruct(self):
        victim = vector('VICTIM')
        self.assertEqual(victim[8:], vector('PATTERN'))
        for k, (tag, size) in enumerate(zip(vector('TAG'), vector('SIZE'), strict=True)):
            base = ((tag << 12) | 0x7F0) & 0xFFFFFFFF
            self.assertNotEqual(tag, 2)
            self.assertEqual(base, vector('BASE')[k])
            ram = dict(enumerate(vector('ORIGINAL'), 0x27F0))
            touched = []
            if base < 0x03F00000:
                for offset in range(32):
                    address = base // 2048 * 2048 + (base + offset) % 2048
                    if address < size:
                        ram[address] = victim[8 + offset % 8]
                        touched.append(address)
            self.assertEqual(sum(a >= base for a in touched), vector('HEAD')[k])
            self.assertEqual(sum(a < base for a in touched), vector('WRAP')[k])
            raw = bytes(ram[a] if a < size else 0 for a in range(0x27F4, 0x27F8))
            self.assertEqual(int.from_bytes(raw, 'big', signed=True) % 2**64, vector('LOAD')[k])

    def test_fail_closed(self):
        self.assertEqual(len(set(study.ROWS)), 84)
        rows = [f'boundary {k} {f} {str(s).lower()} {str(z).lower()}'
                ' pre true regs true pc true code true data true memory true counters true wb true mode true'
                for k, f, s, z in study.ROWS]
        text = '\n'.join(rows)
        self.assertEqual(study.validate(CompletedProcess([], 0, text), []), rows)
        with self.assertRaises(RuntimeError):
            study.validate(CompletedProcess([], 1, text, 'error'), [])
        for bad in [text + '\n' + rows[-1], '\n'.join(rows[1:]), '\n'.join(reversed(rows)),
                    text.replace('boundary 6', 'boundary 5'),
                    *(text.replace(f'{field} true', f'{field} false', 1) for field in study.FIELDS)]:
            with self.assertRaises(ValueError):
                study.validate(CompletedProcess([], 0, bad), [])

    def test_report(self):
        path = HERE / 'repeat_boundaries-results.json'
        report = json.loads(path.read_text())
        self.assertEqual(report['witness_sha256'], hashlib.sha256(SRC).hexdigest())
        self.assertEqual([case['case'] for case in report['cases']], ['baseline'])
        rows = report['cases'][0]['output']
        self.assertEqual(study.validate(CompletedProcess([], 0, '\n'.join(rows)), []), rows)


if __name__ == '__main__':
    unittest.main()
