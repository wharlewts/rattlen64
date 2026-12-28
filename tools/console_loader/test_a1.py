import unittest
from struct import pack
from zlib import crc32

from . import a1


class BootTest(unittest.TestCase):
    def test_warm_only(self):
        nonce = 0xdeadbeef12345678
        self.assertEqual(a1.challenge(3, nonce), pack('>III', 3, 0xdeadbeef, 0x12345678))
        for reset in (0, 1, 2):
            body = pack('>4s8I', b'HEL1', 1, 3, 0, 0xdeadbeef, 0x12345678,
                        45, 0x34000000, reset)
            raw = body + pack('>I', crc32(body))
            if reset == 1:
                self.assertEqual(a1.verify_hello(raw, 3, nonce, 45), 0x34000000)
            else:
                with self.assertRaises(a1.ProtocolError):
                    a1.verify_hello(raw, 3, nonce, 45)
            for args in ((3, nonce, 46), (4, nonce, 45), (3, nonce + 1, 45)):
                with self.assertRaises(a1.ProtocolError):
                    a1.verify_hello(raw, *args)
            with self.assertRaises(a1.ProtocolError):
                a1.verify_hello(raw[:-1], 3, nonce, 45)

    def test_campaign(self):
        for seq in (1, 1000):
            job = a1.empty_job(3, seq, 7)
            self.assertEqual(job.payload, pack('>II', 0x03e00008, 0))
            self.assertEqual((job.clean_profile, job.result_max), (0, 0))
        for seq in (0, 1001):
            with self.assertRaises(a1.ProtocolError):
                a1.empty_job(3, seq, 7)
