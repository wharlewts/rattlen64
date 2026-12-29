"""Check the independent MI Repeat table and the complete directed experiment."""
from hashlib import sha256
import json
import re
import struct
from subprocess import CompletedProcess
import unittest

from run_clean_miss import HERE, ROOT, mutate
import run_repeat_lw as study

SOURCE = (HERE / 'repeat_lw.rt').read_text()
TARGET = bytes.fromhex('0123456781abcdfe1032547698badcfe')
VICTIM = bytes.fromhex('deadbeef18293a4bccddeeff16273849')
DIRTY = bytes.fromhex('0000000018293a4b420198fa16273849')
COUNTS = (0, 4, 15, 16, 127, None, 16, 16, 15)


def numbers(label):
    raw = re.search(rf'\b{label}\b[^=;]*(?:; [0-9]+\])? = \[([^\]]+)\]', SOURCE)
    return [int(x.strip().removesuffix('usize'), 0) for x in raw[1].split(',') if x.strip()]


def program(k):
    """Translate only the witness's literal word choices, failing on other forms."""
    def word(expr):
        selector = re.fullmatch(r'if k == (\d+) \{ (\w+) \} else (.*)', expr)
        if selector:
            return word(selector[2] if k == int(selector[1]) else selector[3])
        if expr == '0x340D_0000 | COMMAND[k]':
            return 0x340d0000 | numbers('COMMAND')[k]
        return int(expr.strip('{} ').removesuffix('u32'), 0)

    raw = SOURCE.split('let program = [', 1)[1].split('];', 1)[0]
    return [word(x.strip()) for x in re.sub(r'//[^\n]*', '', raw).split(',') if x.strip()]


def image(k):
    """Independent field encoding for the in-memory PowerOn cartridge."""
    value = 0x16273849 if k == 8 else 0x420198fa
    command = 0x80 if k == 5 else (0x500 if k == 1 else 0x100) + COUNTS[k]
    ops = [
        (15, 0, 9, 0x8000), (15, 0, 10, value >> 16), (13, 10, 10, value & 65535),
        (35 if k == 6 else 43, 9, 0, 0x47f0),
        (0, 0, 0, 0) if k == 6 else (43, 9, 10, 0x47fc if k == 8 else 0x47f8),
        (15, 0, 12, 0xa430), (13, 0, 13, command), (43, 12, 13, 0),
        (35, 9, 8, 0x47f8 if k == 7 else 0x27f4), (35, 12, 14, 0),
    ]
    words = [op << 26 | rs << 21 | rt << 16 | imm for op, rs, rt, imm in ops]
    if words != program(k):
        raise ValueError('unexpected guest instructions')
    buf = bytearray(0x4800)
    struct.pack_into('>10I', buf, 0x1000, *words)
    buf[0x27f0:0x2800] = TARGET
    buf[0x47f0:] = VICTIM
    if k == 8:
        buf[0x47f8:0x47fc] = DIRTY[8:12]
        buf[0x47ff] = 0xe7
    return buf


def repeated(k, short):
    buf = image(k)
    for off in range(COUNTS[k] + int(not short)):
        buf[0x4000 + (2032 + off) % 2048] = DIRTY[8 + off % 8]
    return buf


class RepeatLW(unittest.TestCase):
    def test_mode_and_writeback(self):
        self.assertEqual(bytes(numbers('OLD')), VICTIM)
        self.assertEqual(bytes(numbers('FILL')), TARGET)
        self.assertEqual(bytes(numbers('DIRTY')), DIRTY)
        for k, count in enumerate(COUNTS):
            before = 0 if count is None else count + 128 + 256*int(k == 1)
            after = before-128 if k < 5 or k == 8 else before
            self.assertEqual((numbers('BEFORE')[k], numbers('AFTER')[k]), (before, after))
            n = count+1 if k < 5 or k == 8 else 0
            self.assertEqual(numbers('first')[k], min(n, 16))
            self.assertEqual(numbers('wrapped')[k], max(n-16, 0))
            if n:
                observed = repeated(k, False)
                expected = image(k)
                sequence = (DIRTY[8:] * 16)[:n]
                expected[0x47f0:0x47f0+min(n, 16)] = sequence[:16]
                expected[0x4000:0x4000+max(n-16, 0)] = sequence[16:]
                self.assertEqual(observed, expected)
                self.assertEqual(observed != repeated(k, True),
                                 study.FAULTS['count-as-length'][-1][k] == 'memory')

    def test_last_byte_sentinel(self):
        self.assertEqual(repeated(2, True), repeated(2, False))
        a, b = repeated(8, True), repeated(8, False)
        self.assertEqual(a[0x4000:-1], b[0x4000:-1])
        self.assertEqual((a[-1], b[-1]), (0xe7, 0x49))
        self.assertEqual(repeated(2, False)[0x4000:], b[0x4000:])

    def test_guest_programs(self):
        text = (HERE / 'repeat-lw.md').read_text()
        for k in range(9):
            self.assertEqual(text.count(sha256(image(k)).hexdigest()), 1)

    def test_unique_edits(self):
        edits = set()
        for path, old, new, expected in study.FAULTS.values():
            source = (ROOT / 'crates' / path).read_text()
            edits.add((path, mutate(source, old, new)))
            self.assertEqual(len(expected), 9)
            self.assertTrue(any(expected))
            self.assertTrue(all(set(row.split()) <= set(study.FIELDS[1:]) for row in expected))
            with self.assertRaises(ValueError):
                mutate(source + source, old, new)
        self.assertEqual(len(edits), len(study.FAULTS))

    def test_linear_mutant(self):
        # A direct assignment to addr would rename the generated proof field.
        file, old, new, expected = study.FAULTS['no-row-wrap']
        self.assertEqual(new, '(base & !0xFFFF_FFFFu32) | (base.wrapping_add(off) & 0xFFFF_FFFF)')
        for k, count in enumerate(COUNTS):
            if count is None or k in (6, 7):
                continue
            linear = image(k) + bytes(128)
            cyclic = repeated(k, False) + bytes(128)
            for j in range(count+1):
                linear[0x47f0+j] = DIRTY[8 + j%8]
            self.assertEqual(linear != cyclic, expected[k] == 'memory')

    def test_archive(self):
        record = json.loads((HERE / 'repeat-lw-results.json').read_bytes())
        self.assertEqual(record['witness_sha256'], sha256(SOURCE.encode()).hexdigest())
        self.assertEqual(record['tree'], 'bf20ceca6ba64ddfcae62a6e7902a94bec0dbf6de4fd700cf2c3dd3cf9da74c9')
        self.assertEqual([r['case'] for r in record['cases']], ['baseline', *study.FAULTS])
        for row in record['cases']:
            name, rows = row['case'], row['output']
            expected = [] if name == 'baseline' else study.FAULTS[name][-1]
            text = '\n'.join(rows) + '\n'
            self.assertEqual(study.validate(CompletedProcess([], 0, text), expected), rows)
            with self.assertRaises(RuntimeError):
                study.validate(CompletedProcess([], 1, text, 'failed'), expected)
            for bad in (text + text, text.replace('pre true', 'pre false'), '\n'.join(rows[:-1]),
                        text.replace('lw 8', 'lw 2'), text.replace('mode', 'memory')):
                with self.assertRaises(ValueError):
                    study.validate(CompletedProcess([], 0, bad), expected)
            if expected:
                with self.assertRaises(ValueError):
                    study.validate(CompletedProcess([], 0, text), [])


if __name__ == '__main__':
    unittest.main()
