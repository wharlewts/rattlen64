"""Synthetic controls for the drain experiment. No device I/O."""
from copy import deepcopy
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import check_drain
import drain_ip2 as probe
import run


def control_words():
    words = {(2888, 0): 0x44524e31, (2888, 1): 0}
    for cid, index in probe.KEYS[2:]:
        late = (0xc1, 1, 0xc1, 64)[cid-2880]
        read = (63, (late >> 6) & 1, late & 63, 1)[index % 4]
        count = 8 + index//4 + (0 if index % 4 == 0 else 6)
        words[cid, index] = (count << 16) | (read << 10) | ((late & 128) << 1) | late
    return words


def archive():
    identities = probe.runner_ids()
    runs = {k: [] for k in probe.KINDS}
    for index in range(6):
        silent = bool(index % 2)
        for k in probe.KINDS:
            words = control_words()
            if silent:
                words[2880, 1] |= 8 << 10
            if k == "wait_first":
                words[2881, 1] += 6 << 16
            row = dict(phase=probe.PHASES[index//2], silent=silent,
                       runner_sha256=identities[k][index//2], rom_sha256=probe.ROM_SHA256[int(silent)],
                       nonce_sha256=f"{index+1:064x}", log_sha256=probe.digest(f"{k}{index}".encode()),
                       steps=2000, primer_steps=2100, aux=list(words.values()))
            runs[k].append(row)
    return probe.reconstruct(runs)


class DrainTest(unittest.TestCase):
    def test_link_and_mutations(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            normal, silent = probe.build_linked(folder)
            changed = bytearray(normal)
            changed[-1] ^= 1
            with patch.object(probe, "build_linked", return_value=[changed, silent]):
                with self.assertRaisesRegex(ValueError, "synthetic observer images changed"):
                    probe.build(folder)
            dis = (folder / "next_drain.dis").read_text()
            start = 0x1290
            self.assertEqual(normal[start:start+len(check_drain.KERNEL)],
                             silent[start:start+len(check_drain.KERNEL)])
            # Dispatcher, bounded loop, status commands, cache gate, timing
            # opcodes, delay slots, NOPs, pad and final instruction window.
            for pc in (0x690, 0x71c, 0x738, 0x870, 0x984, 0x1000, 0x100c, 0x110c,
                       0x1310, 0x1510, 0x1710, 0x1718, 0x1720, 0x172c, 0x3ffc):
                changed = bytearray(normal)
                changed[pc + 0xc00] ^= 1
                with self.assertRaises(ValueError):
                    check_drain.check_image(dis, changed)
            for changed in (dis.replace("ac6e0000", "ac6e0004"), dis.replace("probe_drain_end", "other"),
                            dis.replace("40064800", "00000000")):
                with self.assertRaises(ValueError):
                    check_drain.check_image(changed, normal)

    def test_windows(self):
        for gap_index, gap in enumerate(probe.GAPS):
            for lane, load in enumerate((0, 0x8d8f0008, 0x8d8f000c, 0x8d0f0010)):
                offset = 0x970 + (4*gap_index + lane)*512
                a = struct.unpack_from(">64I", check_drain.KERNEL, offset)
                b = struct.unpack_from(">64I", check_drain.KERNEL, offset+256)
                self.assertEqual([i for i in range(64) if a[i] != b[i]], [3])
                self.assertEqual(b[3], 0xac6e0000)
                self.assertEqual(b[4:4+gap], (0,)*gap)
                self.assertEqual(b[4+gap:9+gap], (load, 0, 0x40076800, 0, 0x40024800))

    def test_registration(self):
        before = deepcopy((run.GROUPS, run.EXPECTED, run.PLATFORM, run.CHECKPOINTS))
        with self.assertRaisesRegex(ValueError, "collision"), probe.registered():
            self.assertIn(probe.GROUP, run.PLATFORM)
            self.assertEqual(run.CHECKPOINTS[probe.GROUP], (50,))
            with probe.registered():
                self.fail("duplicate registration")
        self.assertEqual(before, (run.GROUPS, run.EXPECTED, run.PLATFORM, run.CHECKPOINTS))

    def test_paired_math(self):
        words = control_words()
        all_valid = probe.score(words)
        self.assertEqual(len(all_valid["trials"]), 96)
        self.assertEqual([c["interaction"] for c in all_valid["contrasts"]], [0]*36)
        # D - B - C + A, with an early old IP2 value and a separate raw read.
        for key, delta in [((2881, 1), 7), ((2881, 0), 3), ((2880, 1), 5), ((2880, 0), 2)]:
            words[key] += delta << 16
        words[2881, 1] |= 1 << 8
        c = probe.score(words)["contrasts"][0]
        self.assertEqual((c["interaction"], c["posted_ip2"], c["read"]), (1, 1, 0))
        words[2881, 1] |= 1 << 9
        result = probe.score(words)
        self.assertIsNone(result["contrasts"][0]["interaction"])
        self.assertEqual(result["unresolved"], 1)

    def test_guards(self):
        for key in ((2888, 0), (2888, 1)):
            words = control_words()
            words[key] ^= 1
            with self.assertRaises(ValueError):
                probe.score(words)
        for key, bit in [((2880, 0), 8), ((2881, 0), 6), ((2880, 2), 10),
                         ((2883, 1), 10), ((2882, 3), 10), ((2883, 0), 10)]:
            words = control_words()
            words[key] ^= 1 << bit
            self.assertEqual(probe.score(words)["invalid_trials"], 1)

    def test_reconstruct(self):
        d = archive()
        self.assertEqual(probe.check(d)["invalid_contrasts"], 0)
        self.assertEqual(d["paired"][2]["delta"], [6] + [0]*35)
        self.assertEqual(d["observer_drift"]["overlap"][0]["read"], [1])
        self.assertEqual(d["disjoint_ranges"]["silent"]["interaction"], [0])
        # If one wait-first phase overlaps, that observer loses separation.
        d["runs"]["wait_first"][1]["aux"][27] -= 6 << 16
        r = probe.reconstruct(d["runs"])
        self.assertEqual(r["disjoint_ranges"]["silent"]["interaction"], [])
        self.assertEqual(r["disjoint_ranges"]["normal"]["interaction"], [0])

    def test_published_results(self):
        path = probe.HERE.parents[1] / "tools/timing_candidate/drain-probe.json"
        data = probe.read_report(path)
        result = probe.check(data)
        self.assertEqual(result["inputs_sha256"],
                         "9c93881e806c15a22900cf5964c220c61979fed410a31c9a3cb2238b01735e39")
        self.assertEqual(result["invalid_contrasts"], 0)
        for ranges in result["disjoint_ranges"].values():
            self.assertEqual((len(ranges["count"]), len(ranges["interaction"])), (24, 22))
            self.assertEqual((ranges["ip2"], ranges["read"]), ([], []))
        differences = [p["differences"] for p in data["paired"]]
        self.assertEqual(sum(len(d["count"]) for d in differences), 202)
        self.assertFalse(any(v for d in differences for k, v in d.items() if k != "count"))
        for name, rows in data["runs"].items():
            for row in rows:
                scored = probe.score(dict(zip(probe.KEYS, row["aux"], strict=True)))
                self.assertFalse(scored["invalid_trials"])
                self.assertFalse(any(t["ip2"] for t in scored["trials"]
                                     if t["posted"] and t["access"] != "nop"))
            for i, diff in enumerate(data["observer_drift"][name]):
                self.assertEqual(diff["read"], list(range(1, 96, 4)))
                self.assertEqual(len(diff["count"]), 36 if name == "overlap" and i == 1 else 0)
                for t in diff["read"]:
                    a, b = [r["aux"][2+t] for r in rows[2*i:2*i+2]]
                    self.assertEqual(((a ^ b) >> 10) & 63, 8)

    def test_invalid_raw_archive(self):
        data = archive()
        for key, value in (("phase", 6), ("runner_sha256", "a"*64), ("rom_sha256", "b"*64),
                           ("nonce_sha256", "e"*64), ("silent", 0), ("steps", 0),
                           ("primer_steps", run.LIMIT + 1), ("nonce", "unredacted")):
            runs = deepcopy(data["runs"])
            runs["overlap"][0][key] = value
            with self.assertRaises(ValueError):
                probe.reconstruct(runs)
        for k in probe.KINDS:
            data["runs"][k][0]["nonce_sha256"] = data["runs"][k][1]["nonce_sha256"]
        with self.assertRaises(ValueError):
            probe.reconstruct(data["runs"])

    def test_invalid_summary(self):
        data = archive()
        data["paired"][0]["delta"][0] += 1
        with self.assertRaises(ValueError):
            probe.check(data)


if __name__ == "__main__":
    unittest.main()
