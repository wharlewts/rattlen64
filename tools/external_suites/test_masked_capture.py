import io
import json
import unittest
from unittest.mock import patch

import masked_capture as mc
from test_timer_prefix import block, NONCE


def fixture(**kwargs):
    raw = b''.join(bytes.fromhex(line[5:].decode()) for line in block(**kwargs).splitlines())
    data = raw.ljust(24576, b'\0')
    records = [dict(id=case, index=index, nonce=NONCE.hex(), seq=i, aux=1, detail=2)
               for i, (case, index) in enumerate(mc.KEYS, 1)]
    return {'window-a.bin': data, 'window-b.bin': data,
            'records.jsonl': '\n'.join(map(json.dumps, records))}


class TestMasked(unittest.TestCase):
    def test_warm(self):
        self.assertEqual(mc.wire(fixture(warm=True), NONCE.hex()), [(1, 2)] * 92)

    def test_bad_capture(self):
        for bad in (fixture(), fixture(warm=True, duplicate=True),
                    fixture(warm=True, count=89)):
            with self.assertRaises(ValueError):
                mc.wire(bad, NONCE.hex())
        data = fixture(warm=True)
        with self.assertRaises(ValueError):
            mc.wire(data, '01' * 8)
        for key in data:
            with self.assertRaises(ValueError):
                mc.wire(dict(data, **{key: data[key][:-2]}), NONCE.hex())

    def test_duplicate(self):
        with patch.object(mc, 'sealed', return_value=({}, fixture(warm=True))), \
                patch.object(mc, 'verify', return_value=NONCE.hex()):
            with self.assertRaisesRegex(ValueError, 'replayed'):
                list(mc.reduce_runs(mc.Path('.'), {'gap': '1'*64}))

    def test_inventory(self):
        header = 'layout,rom_sha256\n'
        item = 'gap9,' + 'a'*64 + '\n'
        self.assertEqual(mc.inventory(io.StringIO(header + item)), {'gap9': 'a'*64})
        for text in ('', item*2, '../'+item, item[:-5]):
            with self.assertRaises(ValueError):
                mc.inventory(io.StringIO(header + text))
