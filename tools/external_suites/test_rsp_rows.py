"""Window 30 guest tables, negative controls and RTL transcript integrity."""

import unittest

from rsp_rows import check, expected_events, rows, words
from rsp_tail import expected, programs


class Tail(unittest.TestCase):
    def test_first_differences(self):
        for base in range(56, 60):
            tasks = list(rows(base))
            self.assertEqual(len(tasks), 8)
            for i, (_, op, _, _, _, lo, guest) in enumerate(tasks):
                self.assertEqual(len(words(op)), 68)
                self.assertEqual(
                    sum(x != y for x, y in zip(lo, guest)), 0 if i < 4 else 8
                )
            expected_lo = [0xFFDC] * 4 if base == 59 else [0x11, 0x22, 0xFFFF, 0xFFDC]
            expected_guest = [0] * 4 if base == 59 else [0xFFCA, 0xFFDB, 0xFFEC, 0xFFDA]
            self.assertEqual([r[5][0] for r in tasks[4:]], expected_lo)
            self.assertEqual([r[6][0] for r in tasks[4:]], expected_guest)

    def test_vnull_encoding(self):
        self.assertEqual(words(63)[8:12].hex(), "4a00003f")
        self.assertEqual(words(60)[8:12].hex(), "4a01003c")
        controls = dict(programs())
        self.assertEqual(controls["guest_3f"]["imem"][56:60], words(63)[8:12])
        self.assertEqual(controls["vnull_fields"]["imem"][56:60].hex(), "4a01003f")

    def test_spacing(self):
        for name, t in programs():
            self.assertEqual(len(t["imem"]), 160)
            self.assertEqual(len(t["dmem"]), 192)
            current = expected(t, "immediate")
            self.assertEqual(
                current == expected(t, "delayed"),
                t["op"] == 63 or name.startswith("gap_"),
            )
            self.assertEqual(current == expected(t, "clear"), t["op"] != 63)

    def test_transcript(self):
        events = list(expected_events())
        log = "\n".join(f"(report note): {event}" for event in events)
        self.assertEqual(check(log), events)
        for mutation in (
            log.replace("ROW 32", "ROW 31"),
            log.replace("04 000C", "04 0003", 1),
            log.replace("00112233", "00102233", 1),
            log + "\n(assertion warning): unrecognized",
        ):
            with self.assertRaises(ValueError):
                check(mutation)
