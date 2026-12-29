"""Same-input clock replay controls with synthetic transport logs."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import restore_pairs as pairs


class TestPairs(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(list(pairs.images(Path('base'), None))), 17)
        self.assertEqual(len(list(pairs.images(Path('base'), Path('fill')))), 27)

    def test_inputs(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)/'next_order-silent.z64'
            p.write_bytes(b'fixture')
            sha = sha256(p.read_bytes()).hexdigest()
            args = (p, sha, 'reference', 'candidate', True, True)
            with patch.object(pairs, 'run', return_value=b'log') as run, \
                    patch.object(pairs.timer_prefix, 'parse', return_value=[(1, 2)]) as parse:
                with self.assertRaises(ValueError):
                    pairs.compare(p, '0'*64, *args[2:])
                run.assert_not_called()
                result = pairs.compare(*args)
                nonce = bytes.fromhex(result['nonce'])
                self.assertEqual(len(nonce), 8)
                self.assertEqual([call.args for call in run.call_args_list],
                                 [(name, b'fixture', nonce, True) for name in args[2:4]])
                self.assertEqual(parse.call_count, 2)
                parse.assert_called_with(b'log', nonce, True, True, warm=True)
                run.side_effect = [b'log', b'altered transport']
                with self.assertRaises(ValueError):
                    pairs.compare(*args)


if __name__ == '__main__':
    unittest.main()
