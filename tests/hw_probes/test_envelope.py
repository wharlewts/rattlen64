"""Physical image checks with a synthetic flat segment, no boot code."""
import unittest

from physical import boot


class Envelope(unittest.TestCase):
    def setUp(self):
        payload = bytes(range(64))
        self.digest = boot.sha256_bytes(payload)
        prefix = bytearray(boot.STAGE2_ROM_END)
        prefix[:4] = boot.N64_Z64_MAGIC
        prefix[8:12] = boot.ENTRY_POINT.to_bytes(4, "big")
        self.rom = bytes(prefix) + boot.build_minimal_elf32(payload)

    def test_header_and_payload(self):
        boot.check_payload_envelope(self.rom, 64, self.digest)
        for offset in [0, 8, *range(boot.STAGE2_ROM_END, len(self.rom))]:
            altered = bytearray(self.rom)
            altered[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                boot.check_payload_envelope(bytes(altered), 64, self.digest)

    def test_bounds(self):
        for size in (0, -1, 63, 65, True, boot.SENTINEL_OFFSET):
            with self.assertRaises(ValueError):
                boot.check_payload_envelope(self.rom, size, self.digest)
