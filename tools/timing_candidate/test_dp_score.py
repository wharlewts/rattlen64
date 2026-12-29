"""Check historical joins, DP controls, packed readbacks and the warm model transport."""
from copy import deepcopy
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
import zlib

import dp_score as dp


class DPPanels(unittest.TestCase):
    def test_reference_scores(self):
        first, second = [dp.score(dp.baseline(k)) for k in dp.BASELINES]
        for result in first, second:
            self.assertEqual(result["total"], dict(
                words=2664, runs=24, misses=481, windows=600, joint_misses=312,
                status=145, current=192, interrupt=192, at_end=72, busy_bits=145,
                delayed=72, delayed_misses=72, post_write=24, post_write_misses=24,
                embedded_misses=168))
            self.assertEqual(result["failed_controls"],
                             [k for k in dp.jobs() if k.startswith("obs-earlyack-")])
            self.assertEqual({k: row["misses"] for k, row in result["panels"].items()},
                             {"terminal-70": 84, "terminal-78": 96, "earlyack-70": 108,
                              "earlyack-78": 120, "progress-2048": 73, "flush-2048": 0})
            self.assertEqual(len(result["cases"]), 15)
            self.assertEqual(result["minimum"], dict(words=2, windows=1))
        self.assertEqual(dp.regression_checks(first, second), dict(eligible=False,
            delayed_exact=False, post_write_exact=False, no_new_miss=True, no_case_regression=True))
        self.assertEqual(dp.transitions(first, second),
                         dict(fixed=0, introduced=0, changed_wrong=15, still_wrong=481))

    def test_reject_scope_and_inventory_damage(self):
        ref = dp.baseline("wait")
        for mutation in ("scope", "missing", "observer", "hash", "stdout", "word", "steps"):
            doc = deepcopy(ref)
            rows = doc["records"]
            a, b = list(rows)[:2]
            if mutation == "scope":
                doc["scope"]["reset"] = "cold"
            if mutation == "missing":
                del rows[a]
            if mutation == "observer":
                rows[a]["image"] = rows[b]["image"]
            if mutation == "hash":
                rows[a]["output"] = "0"*64
            if mutation == "stdout":
                rows[a]["stdout"] = rows[b]["stdout"]
            if mutation == "word":
                rows[a]["delta"][0][-1] ^= 1
            if mutation == "steps":
                rows[a]["steps"] = 50000001
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                dp.vectors(doc)

    def historical(self, name):
        key = f"obs-{name}-next_{name}-pipeline"
        runs = dp.triage.samples("next_"+name, dp.jobs()[key], False, dp.triage.history())
        return [r for _, r in runs]

    def test_per_capture_variation(self):
        first, second, third = self.historical("progress")
        self.assertEqual(first, third)
        self.assertEqual({k: (first[k], second[k]) for k in first if first[k] != second[k]},
                         {(2563, 2): (0x164, 0x124), (2563, 3): (0x2e0050, 0x2e0048)})
        errors = dp.compare(dp.progress, first, second, [2563])
        self.assertEqual((errors["misses"], errors["joint_misses"]), (2, 1))
        self.assertEqual((errors["busy_bits"], errors["current"], errors["at_end"]), (1, 1, 0))

    def test_held_windows(self):
        words = self.historical("terminal")[0]
        for cid in dp.terminal.CASES:
            end = 0x2e0000 + 8*dp.terminal.LENGTHS[cid]
            flag = 4 if cid in dp.terminal.SET else 0
            samples = dp.joint(dp.terminal, words, cid)
            self.assertEqual(samples["after1024"][3], cid in (2621, 2622))
            self.assertEqual(samples["after1280"], (0x60 | flag, end, 0, True, 0x60))
            self.assertEqual(samples["after2048"], (flag, end, 32, True, 0))
        wrong = dict(words)
        wrong[2623, 11] ^= (0x60 << 8) | 0x20
        result = dp.compare(dp.terminal, words, wrong, [2623])
        self.assertEqual((result["misses"], result["joint_misses"], result["delayed_misses"]),
                         (1, 1, 1))
        self.assertEqual((result["interrupt"], result["status"], result["current"]), (1, 1, 0))

    def test_post_write_is_separate(self):
        words = self.historical("earlyack")[0]
        wrong = dict(words)
        wrong[2762, 11] ^= 1 << 30
        self.assertTrue(dp.eligible(dp.earlyack, words))
        self.assertFalse(dp.eligible(dp.earlyack, wrong))
        result = dp.compare(dp.earlyack, words, wrong, [2762])
        self.assertEqual((result["misses"], result["joint_misses"], result["post_write_misses"]),
                         (1, 0, 1))

    def test_recovery_rejects_and_boolean_is_not_an_address(self):
        words = self.historical("flush")[0]
        self.assertIs(dp.joint(dp.flush, words, 1752)["immediate"][1], False)
        inv = dict(words)
        inv[1752, 3] = 2
        with self.assertRaises(ValueError):
            dp.joint(dp.flush, inv, 1752)
        for key in ((1750, 0), (1751, 23), (1752, 14), (1753, 16)):
            inv = dict(words)
            inv[key] ^= 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                dp.eligible(dp.flush, inv)


def synthetic_log(records):
    body = b"".join(struct.pack(">8IQ", *row, 42) for row in records)
    block = struct.pack(">3IQ7I", 0x4E363450, 1, len(body)+56, 42, 1,
                        8 << 20, len(records), 0, len(records)+1, 0, 0) + body + b"END!"
    block += struct.pack(">I", zlib.crc32(block))
    lines = [b"N64P " + block[i:i+32].hex().encode() for i in range(0, len(block), 32)]
    return (b"RATTLEN64_PIPELINE enabled\nRATTLEN64_WARM_PRIMER steps=99\n" +
            b"\n".join(lines) + b"\nNEMU64_DONE reason=emux_exit steps=100 final_pc=0\n")


class DPTransport(unittest.TestCase):
    def test_private_decode(self):
        name = "next_terminal-silent"
        key = "obs-terminal-"+name+"-pipeline"
        image = dp.jobs()[key]
        records = [[i, *k, 0, 0, 0, v, v] for i, (k, v) in enumerate(dp.terminal.EXPECTED.items(), 1)]
        meta = dict(profile=name, pipeline=True, nonce=f"{42:016x}", domain="I_boot", reset="warm",
                    memory_bytes=8 << 20, controllers="none", discovery=True, max_steps=50000000,
                    runner_sha256="e"*64, rom_sha256=image, steps=100, records=records)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root/"replayed"/key
            folder.mkdir(parents=True)
            path = folder/(name+".json")
            path.write_text(json.dumps(meta))
            log = folder/(name+".log")
            log.write_bytes(synthetic_log(records))
            self.assertEqual(dp.decode(root, key, image, "e"*64, 42)["delta"], [])
            for runner, token in (("a"*64, 42), ("e"*64, 43)):
                with self.assertRaises(ValueError):
                    dp.decode(root, key, image, runner, token)
            path.write_text(json.dumps(dict(meta, reset="cold")))
            with self.assertRaises(ValueError):
                dp.decode(root, key, image, "e"*64, 42)
            path.write_text(json.dumps(meta))
            records[-1][0] -= 1
            log.write_bytes(synthetic_log(records))
            with self.assertRaises(ValueError):
                dp.decode(root, key, image, "e"*64, 42)
