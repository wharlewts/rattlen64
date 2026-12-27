"""Synthetic checks for the reducer. No ROM assets required."""

import unittest

from decode import H, W, decode, differences
from report import fields, trace


def synthetic_after():
    rows = []
    for address, offset in [(0xA07FFF00, -3446), (0xA0800000, 0)]:
        for pc, step in [
            (0x1350, 56754905),
            (0x1354, 56754906),
            (0x1358, 56754907),
            (0x143C, 56758347),
            (0x1440, 56758348),
        ]:
            value = int(pc >= 0x143C and offset == 0)
            successor = 0x1448 if value else 0x1340
            rows.append(
                f"OBS step={step + offset} pc=8000{pc:04X} address={address:08X} "
                f"s0=00000000 t0={value:08X} next=8000{successor:04X}"
            )
    rows.append("END comparisons=16385 bad=0 advance=A0800100")
    return "\n".join(rows)


class Controls(unittest.TestCase):
    def test_address_and_delay_slot(self):
        self.assertEqual(fields(16385), ["A0800000", "04", "08"])
        self.assertEqual(fields(241664), ["A3EFFF00", "3B", "3F"])
        self.assertEqual(fields(16384), ["A07FFF00", "04", "08"])

    def test_trace(self):
        clean = synthetic_after()
        self.assertEqual(trace(clean, "after"), 16385)
        for old, new in (
            ("bad=0", "bad=1"),
            ("A0800100", "A0800000"),
            ("56758347", "56758346"),
            ("next=80001448", "next=80001340"),
            ("t0=00000001", "t0=00000000"),
        ):
            with self.assertRaises(ValueError):
                trace(clean.replace(old, new), "after")

    def test_complete_tiles(self):
        original = bytes(W * H * 3)
        changed = bytearray(original)
        changed[3 * (24 * W + 149)] = 1
        self.assertEqual(differences(original, changed), {"144,24": 1})
        glyphs = {136: {bytes(192): "0"}, 216: {bytes(192): "0"}}
        self.assertEqual(len(decode(original, glyphs)), 23)
        with self.assertRaises(ValueError):
            decode(changed, glyphs)
        with self.assertRaises(ValueError):
            differences(original, changed[:-1])
