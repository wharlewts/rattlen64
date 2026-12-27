import unittest
from sc64_stage import configuration, layout, NONCE, SLOTS

INFO = "Firmware version: v2.20.2\nBoot mode: ROM (direct)\nROM write: Enabled"


class Stage(unittest.TestCase):
    def test_permission_mask(self):
        configuration(INFO, 4)
        for value in (0, 1, 2, 5):
            with self.assertRaises(ValueError):
                configuration(INFO, value)

    def test_mismatched_info(self):
        for text in (INFO.replace(" (direct)", ""), INFO + "\nROM write: Disabled",
                     INFO.replace("Enabled", "Disabled")):
            with self.assertRaises(ValueError):
                configuration(text, 4)

    def test_shadow_and_overlap(self):
        layout(SLOTS, NONCE, 0x6000)
        for address in (0x03FE0000, SLOTS[2], NONCE + 8):
            with self.assertRaises(ValueError):
                layout(SLOTS, address, 0x6000)
