"""Offline regression controls for the AI first-read timing experiment."""
from copy import deepcopy
import struct
import unittest

import aioff as a
import check_aioff as check


class Offset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = a.read(a.ARCHIVE)
        cls.result = a.score(cls.doc)

    def test_archive(self):
        self.assertEqual(a.digest(a.ARCHIVE.read_bytes()),
                         "de954747d10d0a37adbd6794b129460bc7520504c3c54273a1476ccfecea9933")
        self.assertEqual(len(self.doc["runs"]), 96)
        counts = self.result["tally"]
        self.assertEqual(dict(counts), dict(windows=2304, read_model_miss=0, post_step_miss=144,
                         second_nonzero=0, coincident=144, outside_prediction=0))
        self.assertEqual((self.result["last_active"], self.result["first_idle"]), (15,16))
        self.assertEqual(self.result["first_clock"][37], dict(reads=144,old=144,slots=0))
        self.assertEqual(self.result["first_clock"][38], dict(reads=48,old=0,slots=0))

    def test_pairing(self):
        expected = dict(duration=0, old_new=0, pairs=1152)
        for factor in ("order", "hold", "observer", "trigger"):
            self.assertEqual(self.result["comparisons"][factor], expected)
        self.assertEqual(self.result["comparisons"]["lane"], dict(expected,duration=672))

    def test_exact_images(self):
        hist = self.doc["meta"]["history"]
        self.assertEqual(hist["next_zero"]["lengths"], [0,8,8,8,8,8])
        self.assertEqual(hist["next_paused"]["lengths"], [0,0,0,0,0,8])
        self.assertEqual(sum(sum(v["other"]) for v in hist.values()), 4)
        self.assertEqual(self.result["archive"]["overlap"], dict(bins={44:[6,6]}, lower_bound=6))
        self.assertEqual(self.result["archive"]["wait"], dict(bins={43:[1,5],44:[5,1]}, lower_bound=2))

    def test_scope_rejection(self):
        for field in ("meta", "runners", "images", "vectors", "runs"):
            with self.assertRaises(ValueError):
                a.score(dict(self.doc, **{field: [] if field in ("runs", "images") else {}}))
        item = deepcopy(self.doc)
        item["runs"][0]["guest"] = "0"*64
        with self.assertRaises(ValueError):
            a.score(item)
        duplicate = deepcopy(self.doc)
        duplicate["runs"][1] = duplicate["runs"][0]
        with self.assertRaises(ValueError):
            a.score(duplicate)

    def test_disabled_and_first_read(self):
        first = self.doc["runs"][0]
        windows = deepcopy(self.doc["vectors"][first["samples"]])
        self.assertEqual(a.expected(0, windows)[4:9], [0,0,0,0x40000004,0])
        self.assertEqual(a.expected(2, windows)[5:7], [0x40000044]*2)
        for field in (1,7):
            fault = deepcopy(windows)
            fault[0][field] += 1
            row = dict(first, samples=a.digest(a.compact(fault).encode()))
            with self.assertRaises(ValueError):
                a.restore(a.KEYS[0], fault, row)

    def test_linked_contract(self):
        labels = "80000690 <probe_aioff>:\n80000900 <probe_aioff_end>:\n"
        rom = bytearray(0x101000)
        rom[:4] = bytes.fromhex("80371240")
        for i in range(8):
            kernel = check.kernel(i)
            words = struct.unpack(">156I", kernel)
            trigger = (check.TRIGGER-check.BASE)//4
            read = (check.FIRST-check.BASE)//4
            self.assertEqual(words[trigger], check.ENABLE if i & 2 else check.SUBMIT)
            self.assertEqual(words[trigger+1:read], (0,)*23)
            self.assertEqual(words[read], check.LEN if i & 1 else check.STATUS)
            rom[0x1290:0x1500] = kernel
            check.check_image(i, labels, rom)
            for offset in (trigger, trigger+1, read):
                bad = rom.copy()
                bad[0x1290+4*offset] ^= 1
                with self.assertRaises(ValueError):
                    check.check_image(i, labels, bad)

    def test_phase_linkage(self):
        labels = "80000690 <probe_aioff>:\n80000920 <probe_aioff_end>:\n"
        for group in range(8):
            images = []
            for pad in (0,1,2):
                idx = group + 8*(pad+1)
                rom = bytearray(0x101000)
                rom[:4] = bytes.fromhex("80371240")
                rom[0x1290:0x1520] = check.kernel(idx)
                check.check_image(idx, labels, rom)
                images.append(rom[0x1290:0x1520])
                self.assertEqual(struct.unpack_from(">I", images[-1], 0x7f4-0x690)[0], 0x10000003-pad)
            self.assertEqual([i for i, values in enumerate(zip(*images)) if len(set(values)) > 1],
                             [0x7f7-0x690])

    def test_boundary(self):
        # At +37 the read precedes the final tick. Only the read returns the active state.
        self.assertTrue(a.transition(37))
        self.assertFalse(a.transition(38))
        self.assertFalse(a.ai_window.advance([1,1519,1,8,0,0,37,0,0,0],37)[1])
        for s in [b"AO 3", b"wrong prefix", b"AO "+b"1 "*23]:
            with self.assertRaises(ValueError):
                list(a.events(s))

    def test_all_trial_phase(self):
        self.assertEqual(a.digest(a.PHASE_ARCHIVE.read_bytes()),
                         "d2f05d9d951b6065ac68551dd324470e29893e69aa2725cb002085f7050a1bc2")
        result = a.score(a.read(a.PHASE_ARCHIVE), "phase")
        self.assertEqual(result["phase"]["splits"], {15:96})
        self.assertEqual(result["phase"]["residues"], {0:2304, 1:2352, 2:2256})
        self.assertEqual(result["phase"]["by_lane"]["overlap"]["ordered"], 96)
        self.assertEqual(result["phase"]["by_lane"]["wait"]["ordered"], 1152)
        self.assertEqual(result["first_clock"][23]["reads"], 288)
        self.assertEqual(result["tally"]["post_step_miss"], 288)
        self.assertEqual(result["tally"]["read_model_miss"], 0)

    def test_single_trial_phase(self):
        self.assertEqual(a.digest(a.TARGET_ARCHIVE.read_bytes()),
                         "7c26f99bff86a79bac54dc9ec56ee1135ce2aae89e1ee482d3d4556fca25d842")
        doc = a.read(a.TARGET_ARCHIVE)
        result = a.score(doc, "target")
        self.assertEqual(result["target"]["result"], dict(triples=48, shift=48, two_old=48))
        self.assertEqual(result["target"]["patterns"], {"OON":24, "NOO":24})
        self.assertEqual(result["target"]["later"], dict(compared=384,duration=72,outcome=0))
        self.assertEqual(result["tally"]["post_step_miss"], 168)
        self.assertEqual(result["tally"]["read_model_miss"], 0)
        for key in ("trigger", "ordinal", "primer"):
            bad = deepcopy(doc)
            bad["runs"][0][key] += 1
            with self.assertRaises(ValueError):
                a.score(bad, "target")
        doc["runs"][0]["prefix"] = "0"*64
        with self.assertRaises(ValueError):
            a.score(doc, "target")

    def test_single_trial_program(self):
        for group in range(4):
            blocks = [check.kernel(32+group+4*n) for n in range(3)]
            self.assertEqual([i for i, values in enumerate(zip(*blocks)) if len(set(values)) > 1],
                             [0x7ff-0x690])
            for arm, block in enumerate(blocks):
                self.assertEqual(struct.unpack_from(">II", block, 0x7fc-0x690), (0x10000009-arm,0))
                self.assertEqual(struct.unpack_from(">I", block, 0x720-0x690), (0x38af0001,))

    def test_transport_inventory(self):
        snapshot = (a.run.PLATFORM, dict(a.run.GROUPS), dict(a.run.EXPECTED), dict(a.run.CHECKPOINTS))
        with a.registered():
            self.assertEqual(a.run.GROUPS[a.GROUPS[0]], (3480,3481,[4]+[5]*24))
            with self.assertRaises(ValueError), a.registered():
                self.fail("duplicate registration")
        self.assertEqual(snapshot, (a.run.PLATFORM,a.run.GROUPS,a.run.EXPECTED,a.run.CHECKPOINTS))


if __name__ == "__main__":
    unittest.main()
