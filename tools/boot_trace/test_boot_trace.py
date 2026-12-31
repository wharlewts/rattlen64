"""Independent synthetic IPL3 programs. No commercial data required."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from boot_records import scan, summarize, divergence


def fixture(transfer):
    # r8 = SP memory, r9 = SP registers, r10 = uncached RDRAM.
    code = [0x3C08A400, 0x3C09A404, 0x3C0AA000]

    def write(base, offset, word):
        code.extend((0x3C0B0000 | word >> 16, 0x356B0000 | (word & 65535),
                     0xAC0B0000 | base << 21 | offset))

    write(9, 0, 0x1000)
    write(9, 8, 0)  # DMA eight zero bytes from RDRAM to IMEM
    write(9, 0, 0)
    write(9, 4, 0x002FE1C0)
    write(8, 0, 0xAD170014)
    # LUI, ORI, MTC0 r1,SP_WR_LEN (or NOP), BREAK
    for i, word in enumerate((0x3C01FE81, 0x34217000, 0x40811800 if transfer else 0, 13)):
        write(8, 0x1000 + 4*i, word)
    # One SetFillColor, then SyncFull. Commands and syncs must differ.
    code.append(0x3C0DA410)
    write(10, 0x800, 0x37000000)
    write(10, 0x808, 0x29000000)
    write(13, 0, 0x800)
    write(13, 4, 0x810)
    write(10, 0x400, 0x1000FFFF)
    write(9, 16, 1)
    code.extend((0x3C0C8000, 0x358C0400, 0x01800008, 0))
    return (bytes(64) + struct.pack(f">{len(code)}I", *code)).ljust(4096, b"\0")


class BootTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        base = Path(cls.tmp.name)
        cls.data = []
        cls.logs = []
        for transfer in (False, True):
            image, raw = base / "input", base / f"trace-{transfer}"
            image.write_bytes(fixture(transfer))
            output = subprocess.check_output([os.environ["BOOT_TRACE"], image, raw], timeout=120)
            if not output.endswith(b"DONE\n"):
                raise RuntimeError("trace did not complete")
            cls.logs.append(output.decode().splitlines())
            cls.data.append(raw.read_bytes())

    def test_command_count(self):
        for log in self.logs:
            state, = [line.split() for line in log if line.startswith("STATE ")]
            self.assertEqual(state[5:7], ["1", "2"])

    def test_lost_break_and_unfinished_issue(self):
        raw = self.data[1]
        step, pc, word = summarize(raw)["first"][-1]
        end = raw.index(struct.pack(">4I", 1, step, pc, word))
        with self.assertRaises(ValueError):
            scan(raw[:end] + raw[end+16:])
        stop = raw.index(struct.pack(">2I", 10, 20_000_000))
        with self.assertRaises(ValueError):
            scan(raw[:end] + raw[stop:])

    def test_ongoing_and_cpu_halt(self):
        def event(tag, step, a=0, b=0, halted=0):
            return struct.pack(">12I", tag, step, a, b, 0, 0, halted, 0, 0, 0, 0, 4096) + bytes(8192)

        limit = 20_000_000
        prefix = (event(6, 0, halted=1) + event(3, limit-1, 0x04040010, 1)
                  + event(4, limit-1) + struct.pack(">4I", 1, limit-1, 0, 0))
        end = event(10, limit)
        scan(prefix + struct.pack(">4I", 1, limit, 4, 0) + end)
        with self.assertRaisesRegex(ValueError, "unfinished"):
            scan(prefix + end)
        stopped = event(7, limit, halted=1) + event(10, limit, halted=1)
        scan(prefix + event(3, limit, 0x04040010, 2, 1) + stopped)
        for request in (0, 1, 3):
            with self.assertRaisesRegex(ValueError, "missing final"):
                scan(prefix + event(3, limit, 0x04040010, request, 1) + stopped)

    def test_actual_write_not_dma_readback(self):
        rows, stats = scan(self.data[1])
        self.assertEqual(stats["retired"], 4)
        self.assertEqual(stats["counts"]["write"], 4)
        dma, = [r for r in rows if r["event"] == "mmio" and r["a"] == 0x04040008]
        self.assertEqual(dma["mem"], 0x1000)
        transfer, = [r for r in rows if r["event"] == "mtc0"]
        self.assertEqual((transfer["a"], transfer["b"]), (3, 0xFE817000))
        self.assertEqual(transfer["wr_readback"], 0xFE800FF8)
        self.assertEqual(transfer["cookie"], 0xAD170014)
        self.assertEqual(summarize(self.data[1])["wr_len_steps"], [transfer["step"]])

    def test_missed_command(self):
        missing = summarize(self.data[0])
        self.assertFalse(missing["cookie_seen"])
        self.assertEqual(missing["wr_len_steps"], [])
        self.assertEqual(missing["first"][0][1:], [0, 0x3C01FE81])
        self.assertEqual(divergence(*self.data)["dk"][2], 0x04001008)

    def test_reject_incomplete(self):
        for bad in (self.data[0][:-1], self.data[0][:4000], b""):
            with self.assertRaises(ValueError):
                scan(bad)

    def test_missing_retirement_and_bad_word(self):
        raw = self.data[1]
        first, second = summarize(raw)["first"][:2]
        offset = raw.index(struct.pack(">4I", 1, *second))
        with self.assertRaisesRegex(ValueError, "missing or duplicate"):
            scan(raw[:offset] + raw[offset+16:])
        offset = raw.index(struct.pack(">4I", 1, *first))
        with self.assertRaisesRegex(ValueError, "first fetch changed"):
            scan(raw[:offset+12] + bytes(4) + raw[offset+16:])


class Receipts(unittest.TestCase):
    def test_reject_stale_and_missing(self):
        from receipt import check, unique
        valid = dict(crates_sha256="1"*64, rows={"dk": True, "bt": False})
        check(valid, valid)
        for altered in (dict(valid, crates_sha256="0"*64), dict(valid, rows={"dk": True}),
                        dict(valid, rows={"dk": 1, "bt": False})):
            with self.assertRaises(ValueError):
                check(valid, altered)
        with self.assertRaises(ValueError):
            unique([("dk", 1), ("dk", 2)])

    def test_reject_noncanonical_telemetry(self):
        from receipt import validate_log
        good = ["BOOT 8388608 1 145 1"]
        good.extend(f"TAIL {i} 80000004" for i in range(19_999_992, 20_000_001))
        good.extend(["STATE 20000000 80000004 0 1 0 0 0 00000000", "COUNTS 0 0 0 false", "DONE"])
        validate_log(good, False)
        for invalid in ("+1", "01", "1_0", "١", "-1", "1.0"):
            with self.assertRaises(ValueError):
                validate_log(good[:-2] + [f"COUNTS 0 0 {invalid} false", "DONE"], False)

    def test_reject_bogus_frames_and_nonneutral_counts(self):
        from receipt import outcome
        prefix = ["BOOT 8388608 1 145 1"]
        prefix.extend(f"TAIL {i} 80000004" for i in range(19_999_992, 20_000_001))
        prefix.append("STATE 20000000 80000004 0 1 0 0 0 00000000")
        short = prefix + ["COUNTS 0 0 0 false", "DONE"]
        frames = ["FRAME 30000000 60 00000001", "FRAME 40000000 120 00000002"]
        suffix = ["LAST 1000000000 120 00000002", "STATE 1000000000 80000004 120 1 1 5 0 00000000",
                  "COUNTS 0 0 0 false", "DONE"]
        result = outcome(short, prefix + frames + suffix, 0)
        self.assertTrue(result["strict"])
        self.assertEqual((result["rdp_cmds"], result["commands_executed"]), (1, 5))
        no_sync = [line.replace("120 1 1 5", "120 1 0 5") for line in suffix]
        self.assertFalse(outcome(short, prefix + frames + no_sync, 0)["clean"])
        with self.assertRaises(ValueError):
            outcome(prefix + ["COUNTS 1 1 0 false", "DONE"], prefix + frames + suffix, 0)
        for bad in ("FRAME 30000000 60 00000002", "FRAME 90000000 9999 00000002",
                    "FRAME 30000000 120 00000002", "FRAME 1000000001 120 00000002",
                    "FRAME 1000000000 120 00000003", "LAST 40000000 120 00000002"):
            with self.subTest(frame=bad), self.assertRaises(ValueError):
                outcome(short, prefix + [frames[0], bad] + suffix, 0)
