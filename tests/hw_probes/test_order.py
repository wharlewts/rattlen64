"""Check resident placement, matched loads and preregistered hypotheses."""
import struct
import unittest

import check_order
import order
from run import decode
from test_ip2_predictions import fixture


class OrderTests(unittest.TestCase):
    def test_every_word(self):
        dis = "80000690 <probe_order>:\n80001c90 <probe_order_end>:\n"
        image = bytearray(0x1290) + check_order.KERNEL
        self.assertEqual(check_order.check_image(dis, image), 0x80000690)
        for bad in ("", dis * 2, dis.replace("0690", "06a0")):
            with self.assertRaises(ValueError):
                check_order.check_image(bad, image)
        for offset in range(0x1290, len(image), 4):
            image[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                check_order.check_image(dis, image)
            image[offset] ^= 1

    def test_every_record(self):
        _, rows = decode("next_order", 42, fixture(order))
        self.assertEqual([r[5] for r in rows], list(order.EXPECTED.values()))
        for seq in range(121):
            with self.subTest(seq=seq), self.assertRaises(ValueError):
                decode("next_order", 42, fixture(order, seq))

    def test_dispatch_and_executed_lengths(self):
        raw = check_order.KERNEL
        words = struct.unpack(f">{len(raw)//4}I", raw)
        targets = [w & 0xFFFF for w in words if w >> 16 == 0x3610]
        invalidated = [w & 0xFFFF for w in words if w >> 16 == 0x2645]
        self.assertEqual(invalidated, ([16] * 3 + [0] + [16] * 6) * 3)
        self.assertEqual([w & 0xFFFF for w in words if w >> 16 == 0xBEB4], list(range(0, 256, 32)))
        self.assertEqual(words.count(0xBE140000), 1)
        self.assertEqual(len(targets), 30)
        for n, target in enumerate(targets):
            cid = 2150 + n
            for i in range(4):
                self.assertEqual(order.pcs(cid, i), (0x80001448, 0x8000148C))
            store = (0x1448 - 0x690) // 4
            self.assertEqual(words[store:store+3], (0xAC6E0000, 0x02000008, 0x00001825))
            arm = (target - 0x690) // 4
            if 2 <= n % 10 <= 7:
                self.assertEqual(target, 0x1840 + (n // 10) * 512)
                self.assertEqual(words[arm:arm+2], (0x8E230000, 0))
            self.assertEqual(words[arm+2] >> 26, 2)
            self.assertEqual(words[arm+3], 0)
            tail = (words[arm+2] & 0x03ffffff) - 0x690 // 4
            sample = (0x148C - 0x690) // 4
            self.assertEqual(words[tail:sample], (0,) * (sample - tail))
            self.assertEqual(words[sample], 0x40186800)
            self.assertEqual(6 + sample - tail, (6, 13, 20)[n // 10])

    def test_predictions(self):
        for n in range(30):
            baseline = ("1010", "0110", "0101")[n // 10]
            for rule in ("time", "read"):
                expected = baseline if n % 10 < 3 else "0101"
                if n % 10 in (8, 9) and rule == "read":
                    expected = baseline
                if n == 8 and rule == "time":
                    expected = "0110"
                words = [order.predict_word(2150+n, i, rule) for i in range(4)]
                self.assertEqual("".join(str((w >> 10) & 1) for w in words), expected)
        with self.assertRaises(ValueError):
            order.predict_word(2150, 0, "unregistered")

    def test_both_hypotheses(self):
        words = order.EXPECTED.copy()
        for row in order.rows(words):
            words[row["case"], row["index"]] = row["time"]
        self.assertEqual(order.score(words, held=False),
                         dict(trials=36, h0_errors=18, time_errors=0, read_errors=0, context_errors=0))
        self.assertEqual(order.score(words, held=True),
                         dict(trials=84, h0_errors=2, time_errors=0, read_errors=10, context_errors=0))
        words[2155, 1] ^= 1 << 18
        self.assertEqual(order.score(words)["context_errors"], 1)
        words[2180, 0] ^= 1
        with self.assertRaises(ValueError):
            order.score(words)
        del words[2155, 1]
        with self.assertRaises(ValueError):
            order.score(words)

    def test_readback_controls(self):
        for panel in (2150, 2160, 2170):
            for arm, expected in enumerate(([0] * 4, [0] * 4, [0x1234] * 4, [0x1234] * 4,
                                             [0x1234] * 4, [0, 1, 1, 1], [1, 1, 0, 1],
                                             [1] * 4, [1152] * 4, [128] * 4)):
                words = [order.EXPECTED[panel + arm, i] for i in range(4)]
                self.assertEqual([w >> 18 for w in words], expected)
                self.assertEqual([w & 0x3ffff for w in words], [0x1281, 0x0c83, 0x1282, 0x1c03])
