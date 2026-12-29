"""Candidate replay retains transport checks and leaves regression defaults strict."""
import struct
import unittest
import zlib

import ai
from candidate import decode_candidate
import run

BANNER = b"RATTLEN64_PIPELINE enabled\n"
PRIMER = b"RATTLEN64_WARM_PRIMER steps=400\n"
DONE = b"NEMU64_DONE reason=emux_exit steps=500 final_pc=0\n"


def packet(count, checkpoint, field=None, reset=1):
    rows = [[seq, cid, i, 0, 0, 0, word, word, 42]
            for seq, ((cid, i), word) in enumerate(ai.EXPECTED.items(), 1)]
    if field is not None:
        rows[1][field] ^= 1
    raw = struct.pack(">3IQ7I", 0x4e363450, 1, 56+count*40, 42, reset,
                      8 << 20, count, 0, count+1, int(checkpoint), 0)
    raw += b"".join(struct.pack(">8IQ", *r) for r in rows[:count]) + b"END!"
    raw += struct.pack(">I", zlib.crc32(raw))
    label = b"N64C " if checkpoint else b"N64P "
    return b"".join(label + raw[i:i+32].hex().encode() + b"\n" for i in range(0, len(raw), 32))


class CandidateTest(unittest.TestCase):
    def test_aux_is_unscored_only_for_candidate(self):
        for silent in (True, False):
            for field in (None, 6):
                prefix = b"" if silent else packet(7, True, field)
                log = BANNER + PRIMER + prefix + packet(11, False, field) + DONE
                steps, rows = decode_candidate("next_ai", 42, log, silent)
                self.assertEqual((steps, len(rows)), (500, 11))
                self.assertEqual(rows[1][6] ^ rows[1][7], int(field == 6))
                with self.assertRaises(ValueError):
                    run.decode("next_ai", 42, log, warm=True, silent=silent)
                if field is not None:
                    with self.assertRaisesRegex(ValueError, "disagrees with prediction"):
                        run.decode("next_ai", 42, log, warm=True, silent=silent, discovery=True)
                else:
                    self.assertEqual(run.decode("next_ai", 42, log, True, silent, True), (steps, rows))

    def test_discovery_schema(self):
        for field in (0, 1, 2, 3, 4, 5, 7, 8):
            log = BANNER + PRIMER + packet(11, False, field) + DONE
            with self.assertRaises(ValueError):
                decode_candidate("next_ai", 42, log, True)
            with self.assertRaises(ValueError):
                run.decode("next_ai", 42, log, True, True, True)

    def test_session(self):
        prefix = packet(7, True)
        final = packet(11, False)
        head = BANNER + PRIMER
        valid = head + final + DONE
        for silent in (None, 0, 1, "silent"):
            with self.assertRaises(ValueError):
                decode_candidate("next_ai", 42, valid, silent)
        for group, nonce in (("next_tc", 42), ("next_ai", 41)):
            with self.assertRaises(ValueError):
                decode_candidate(group, nonce, valid, True)
        for invalid in (PRIMER + final + DONE, BANNER + valid, PRIMER + BANNER + final + DONE,
                        BANNER + final + DONE, head + prefix + final + DONE, head + final,
                        head + packet(11, False, reset=0) + DONE, head + packet(10, False) + DONE,
                        head + final.replace(b"454e4421", b"454e4420") + DONE, valid + DONE,
                        valid.replace(b"steps=500", b"steps=50000001")):
            with self.assertRaises(ValueError):
                decode_candidate("next_ai", 42, invalid, True)
        for bad in (b"", prefix*2, packet(7, True, 6)):
            with self.assertRaises(ValueError):
                decode_candidate("next_ai", 42, head + bad + final + DONE, False)
