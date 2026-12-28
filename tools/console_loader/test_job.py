"""Wire conformance and corruption tests. No USB, reset or ROM required."""
from dataclasses import replace
from struct import pack
import unittest

from . import job as w


def reseal(raw, index, word):
    """Recompute the trailer bit by bit, independently of the production CRC."""
    offset = 4 * index
    data = raw[:offset] + pack(">I", word) + raw[offset + 4:-4]
    crc = 0xffffffff
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xedb88320 if crc & 1 else 0)
    return data + pack(">I", crc ^ 0xffffffff)


class WireTest(unittest.TestCase):
    def setUp(self):
        self.job = w.Job(0x11223344, 0x01020304, b"123456789", b"abc",
                         0x0123456789abcdef, "X", w.OWNS_VECTORS, w.ENTRY + 4,
                         16, 5, 3, 100, 4)
        self.desc = self.job.descriptor()
        self.result = w.Result(b"ok", w.FAULT, 4)
        self.raw = self.result.encode(self.job)

    def test_fixed_vectors(self):
        self.assertEqual(self.desc, bytes.fromhex("""
            4a4f4231 00000001 11223344 01020304 01234567 89abcdef 00000058 00000003
            00000009 cbf43926 80000404 00000003 352441c2 00000010 00000005 00000003
            00000064 00000004 00000001 db946f16"""))
        self.assertEqual(self.raw, bytes.fromhex("""
            52455331 00000001 11223344 01020304 01234567 89abcdef 00000024 00000004
            00000002 6f6b ba67d931"""))
        self.assertEqual(self.desc, reseal(self.desc, 1, 1))
        self.assertEqual(self.raw, reseal(self.raw, 1, 1))
        self.assertEqual(w.Job.sizes(self.desc), (9, 3))
        self.assertEqual(self.job, w.Job.decode(self.desc, b"123456789", b"abc"))
        self.assertEqual(w.Result.size(self.job, self.raw[:36]), len(self.raw))
        self.assertEqual(self.result, w.Result.decode(self.job, self.raw))

    def test_aux_collision_does_not_equate_jobs(self):
        self.assertEqual(w.aux(w.RUN, self.job.seq), 0x10020304)
        for changes in (dict(seq=0x20304), dict(session=2),
                        dict(nonce=self.job.nonce ^ (1 << 45)), dict(nonce=1)):
            stale = replace(self.job, **changes)
            self.assertEqual(w.aux(w.FAULT, stale.seq), w.aux(w.FAULT, self.job.seq))
            with self.assertRaises(w.ProtocolError):
                w.Result.decode(stale, self.raw)
        with self.assertRaises(w.ProtocolError):
            w.aux(0xff, 0)

    def test_each_bit_and_all_truncations(self):
        records = [self.desc, self.job.payload, self.job.inputs, self.raw]
        for index, data in enumerate(records):
            for bit in range(8 * len(data)):
                n = bit // 8
                records[index] = data[:n] + bytes([data[n] ^ (1 << (bit % 8))]) + data[n+1:]
                with self.assertRaises(w.ProtocolError, msg=(index, bit)):
                    w.Result.decode(w.Job.decode(*records[:3]), records[3])
            for altered in [data[:n] for n in range(len(data))] + [data + b"\0"]:
                records[index] = altered
                with self.assertRaises(w.ProtocolError, msg=(index, len(altered))):
                    w.Result.decode(w.Job.decode(*records[:3]), records[3])
            records[index] = data

    def test_invalid_descriptor_with_valid_crc(self):
        for index, value in [(0, 0), (1, 2), (3, 0), (6, 256), (6, 0), (7, 8),
                             (7, 1), (8, 3), (8, 65537), (10, w.ENTRY - 4),
                             (10, w.ENTRY + 2), (10, w.ENTRY + 8), (11, w.STAGING),
                             (13, w.STAGING - 3), (14, w.U32), (15, 0),
                             (16, 0), (17, 32), (18, 2)]:
            with self.assertRaises(w.ProtocolError, msg=(index, value)):
                w.Job.sizes(reseal(self.desc, index, value))

    def test_invalid_result_with_valid_crc(self):
        for index, value in [(0, 0), (1, 2), (6, w.ACCEPT), (6, w.DONE),
                             (7, 32), (8, 0xffffffff), (8, 1)]:
            with self.assertRaises(w.ProtocolError, msg=(index, value)):
                w.Result.decode(self.job, reseal(self.raw, index, value))
        with self.assertRaises(w.ProtocolError):
            w.Result(bytes(17)).encode(self.job)

    def test_boundary_values(self):
        job = w.Job(w.U32, w.U32, bytes(65536), nonce=(1 << 64) - 1,
                    entry=w.ENTRY + 65532, job_class="T", case_first=w.U32,
                    expect_cause=0, result_max=w.STAGING)
        self.assertEqual(job, w.Job.decode(job.descriptor(), job.payload, b""))
        for result in (w.Result(b""), w.Result(b"", w.FAULT, 0)):
            self.assertEqual(result, w.Result.decode(job, result.encode(job)))
        for changes in (dict(nonce=-1), dict(nonce=1 << 64), dict(seq=True),
                        dict(seq=1 << 32), dict(payload=bytearray(4)), dict(flags=-1)):
            with self.assertRaises(w.ProtocolError):
                replace(job, **changes)


if __name__ == "__main__":
    unittest.main()
