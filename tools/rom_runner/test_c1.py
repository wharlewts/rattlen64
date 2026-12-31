"""Independent synthetic IPL3 tests, with no dependency on private inputs."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from c1 import parse

RUNNER = Path(os.environ.get("ROM_RUNNER", Path(__file__).parent / "target/release/rom_runner"))


@unittest.skipUnless(RUNNER.is_file(), "Build rom_runner --release or set ROM_RUNNER")
class Monitor(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.rom, self.pad, self.log = (base / f for f in ("rom", "pad", "log"))
        self.pad.write_bytes(b"")

    def run_case(self, code, limit="16", tv="1", save="4"):
        data = bytearray(4096)
        data[:4] = bytes.fromhex("80371240")
        struct.pack_into(f">{len(code)}I", data, 64, *code)
        self.rom.write_bytes(data)
        self.log.write_bytes(subprocess.check_output(
            [RUNNER, "--c1", self.rom, self.pad, limit, tv, save], timeout=180))
        return self.log.read_text()

    def test_stale_exl(self):
        # Set EXL via MTC0 Status. No interrupt request, no vector.
        self.run_case([0x34080002, 0x40886000])
        row = parse(self.log, 16, 1, 4, 0)
        self.assertEqual((row["exc0"], row["confirmed"]), (1, 0))
        self.assertEqual(row["edges"][0]["dest"], 0xFFFFFFFFA4000048)
        self.assertEqual(row["samples"], 0)
        self.assertEqual(row["ip_counts"], [0] * 8)

    def test_software_irq(self):
        # Enable IP0, write Cause.SW0. The next step takes the general vector.
        original = self.run_case([0x34080101, 0x40886000, 0x34080100, 0x40886800])
        row = parse(self.log, 16, 1, 4, 0)
        self.assertEqual(row["ip_counts"], [1] + [0] * 7)
        self.assertEqual(row["edges"][0]["cycle"], 5)
        self.assertEqual((row["exc0"], row["confirmed"]), (1, 1))
        for changed in (original.replace(" 256 1\n", " 256 0\n"),
                        original.replace("IP 0 1\n", ""),
                        original.replace("END 16 ", "END 15 ")):
            with self.subTest(log=changed), self.assertRaises(ValueError):
                self.log.write_text(changed)
                parse(self.log, 16, 1, 4, 0)

    def test_cycle_and_input_format(self):
        for limit, tv, save in (("016", "1", "4"), ("+16", "1", "4"),
                                ("0", "1", "4"), ("16", "2", "4"), ("16", "0", "8")):
            self.assertTrue(self.run_case([0], limit, tv, save).startswith("ROM_ERROR"))
        self.pad.write_bytes(b"123")
        self.assertTrue(self.run_case([0]).startswith("ROM_ERROR"))
        self.pad.write_bytes(b"1234")
        self.run_case([0], tv="0", save="16")
        self.assertEqual(parse(self.log, 16, 0, 16, 4)["samples"], 0)
        with self.assertRaises(ValueError):
            parse(self.log, 16, 1, 16, 4)

    def test_domain_two_discriminator(self):
        # PI 0x08000000 -> 0x1000, eight bytes. Set EXL iff the first word is nonzero.
        code = [0x3C08A460, 0x34091000, 0xAD090000, 0x3C090800, 0xAD090004,
                0x34090007, 0xAD09000C, 0x3C08A000, 0x8D091000, 0,
                0x11200003, 0, 0x34090002, 0x40896000, 0x1000FFFF, 0]
        self.run_case(code)
        row = parse(self.log, 16, 1, 4, 0)
        self.assertEqual((row["pi_dmas"], row["exc0"], row["confirmed"]), (1, 1, 0))
        for mode, word, exc in (("default", 4294967295, 1), ("zeros", 0, 0), ("absent", 0, 0)):
            runner = os.getenv("C1_" + mode.upper())
            if runner:
                text = subprocess.check_output(
                    [runner, "--c1", self.rom, self.pad, "16", "1", "4"], text=True, timeout=10)
                dma, = [s for s in text.splitlines() if s.startswith("SRAM ")]
                self.assertEqual(int(dma.split()[-2]), word)
                self.log.write_text(text.replace(dma + "\n", ""))
                self.assertEqual(parse(self.log, 16, 1, 4, 0)["exc0"], exc)

    def test_sync_and_command_are_distinct(self):
        # Two commands in uncached RAM. A lone SetFillColor cannot score a SyncFull.
        for end in (0x808, 0x810):
            code = [0x3C08A000, 0x3C093700, 0xAD090800, 0x3C092900, 0xAD090808,
                    0x3C08A410, 0x34090800, 0xAD090000, 0x34090000 | end, 0xAD090004,
                    0x1000FFFF, 0]
            self.run_case(code, "128")
            row = parse(self.log, 128, 1, 4, 0)
            self.assertEqual((row["commands"], row["rdp_cmds"]),
                             (1, 0) if end == 0x808 else (2, 1))

    def test_repeat_threshold(self):
        # V_SYNC 525, target 0, permanent two-instruction loop. VI period 312480 steps.
        code = [0x3C08A440, 0x3409020D, 0xAD090018, 0x1000FFFF, 0]
        raw = self.run_case(code, "94056480")
        row = parse(self.log, 94_056_480, 1, 4, 0)
        self.assertEqual((row["vi"], row["stall"]), (301, 94_056_480))
        self.assertEqual(row["windows"][-2]["stall"], 0)
        self.log.write_text("\n".join(line for line in raw.splitlines()
                                       if " 60 " not in line) + "\n")
        with self.assertRaises(ValueError):
            parse(self.log, 94_056_480, 1, 4, 0)

    def test_pi_pending_and_clear(self):
        # Enable CPU IP2. Compare masked PI with explicitly enabled PI.
        for mask in (0, 512):
            code = [0x34080401, 0x40886000, 0x3C08A430, 0x34090000 | mask,
                    0xAD09000C, 0x3C08A460, 0x3C091000, 0xAD090004,
                    0x34090007, 0xAD09000C, 0x34090002, 0xAD090010]
            self.run_case(code)
            row = parse(self.log, 16, 1, 4, 0)
            taken = int(mask != 0)
            self.assertEqual(row["confirmed"], taken)
            self.assertEqual(row["ip_counts"][2], taken)
            self.assertEqual(row["mi_counts"][4], dict(rises=1, falls=1-taken, entries=taken))

    def test_channel_zero_replies(self):
        # Arm via direct PIF stores. Issue two SI reads at VI zero.
        self.pad.write_bytes(bytes.fromhex("12ab34cd"))
        for packet in (0xFF010401, 0xFF010300, 0xFE000000, 0x00010401, 0xFF010301, 0xFF810401):
            code = [0x3C08BFC0, 0x350807C0, 0x3C090000 | packet >> 16, 0x35290000 | (packet & 65535),
                    0xAD090000, 0x3C09FE00, 0xAD090008, 0x34090001, 0xAD09003C,
                    0x3C08A480, 0x3C091FC0, 0x352907C0, 0xAD090004, 0xAD090004]
            self.run_case(code)
            row = parse(self.log, 16, 1, 4, 4)
            with self.subTest(packet=hex(packet)):
                self.assertEqual(row["ctrl_polls"], 2)
                self.assertEqual((row["p1_reads"], row["with_pad"], row["samples"]),
                                 (2, 2, 1) if packet == 0xFF010401 else (0, 0, 0))

    def test_impossible_interrupt_evidence(self):
        raw = self.run_case([0x34080101, 0x40886000, 0x34080100, 0x40886800])
        event, = [line for line in raw.splitlines() if line.startswith("EDGE")]
        fields = event.split()
        fields[6], fields[8] = "0", "0"
        # Coherent aggregate zero, but enabled and pending mandates a vector.
        invalid = raw.replace(event, " ".join(fields)).replace("IP 0 1", "IP 0 0")
        lines = invalid.splitlines()
        end = lines[-1].split()
        end[14] = "0"
        lines[-1] = " ".join(end)
        swapped = raw.replace("IP 0 1", "IP 0 0").replace("IP 1 0", "IP 1 1")
        for changed in ("\n".join(lines) + "\n", swapped):
            self.log.write_text(changed)
            with self.assertRaises(ValueError):
                parse(self.log, 16, 1, 4, 0)

    def test_window_consistency(self):
        # Generate a genuine IRQ trace, then construct the minimum legal 60-VI tick envelope.
        raw = self.run_case([0x34080101, 0x40886000, 0x34080100, 0x40886800], "120")
        lines = raw.splitlines()
        end = lines[-1].split()
        end[2] = "120"
        tick = ["TICK", "60", "60", *end[3:]]
        last = ["TICK", *end[1:]]
        lines[-1] = " ".join(end)
        lines[2:2] = [" ".join(tick), " ".join(last)]
        self.log.write_text("\n".join(lines) + "\n")
        parse(self.log, 120, 1, 4, 0)
        for index, changes in ((2, {1: "120"}), (-1, {3: "0"}),
                               (3, {7: "1", 18: "58"}), (2, {13: "0", 14: "0"})):
            changed = lines.copy()
            fields = changed[index].split()
            for field, value in changes.items():
                fields[field] = value
            changed[index] = " ".join(fields)
            self.log.write_text("\n".join(changed) + "\n")
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                parse(self.log, 120, 1, 4, 0)

    def test_sample_and_sync_deltas(self):
        from c1 import FIELDS, window

        def check(tag, pre, **values):
            row = dict.fromkeys(FIELDS, 0)
            row.update(values)
            line = " ".join([tag, *map(str, row.values())])
            return window(line, tag, pre, 1024, [])

        args = dict(cycles=300, vi=60, si_dmas=100, ctrl_polls=100, p1_reads=100, with_pad=100)
        tick = check("TICK", {}, **args, samples=60)
        with self.assertRaises(ValueError):
            check("TICK", {}, **args, samples=61)
        args.update(cycles=500, si_dmas=102, ctrl_polls=102, p1_reads=102, with_pad=102)
        with self.assertRaises(ValueError):
            check("END", tick, **args, samples=62)
        check("END", tick, **args, samples=61)
        with self.assertRaises(ValueError):
            check("END", {}, cycles=16, commands=2, rdp_cmds=1, first_dp=12, first_sync=11)
        with self.assertRaises(ValueError):
            check("END", {}, cycles=16, commands=1, rdp_cmds=2, first_dp=10, first_sync=11)
