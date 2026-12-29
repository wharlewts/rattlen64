"""Offline panel integrity, selection, and negative controls."""
import struct
import unittest

import check_terminal as base
import dpgrid as d


class DPGrid(unittest.TestCase):
    def test_registry(self):
        previous = d.run.PLATFORM
        with d.registered():
            for p in d.PADS:
                self.assertEqual(len(d.physical.cases(d.name(p), True)), 125)
        self.assertEqual(d.run.PLATFORM, previous)

    def test_linked_words(self):
        for pad in d.PADS:
            checker = d.Checker(pad)
            kernel = checker.KERNEL
            lines = [f"{base.BASE:08x} <probe_terminal>:",
                     f"{base.TRIAL:08x} <terminal_trial>:",
                     f"{base.BASE+len(kernel):08x} <probe_terminal_end>:"]
            for i, (word,) in enumerate(struct.iter_unpack(">I", kernel)):
                lines.append(f"{base.BASE+4*i:08x}: {word:08x}")
            dis = "\n".join(lines)
            prefix = bytes(0x1000+base.BASE-0x80000400)
            self.assertEqual(checker.check_image(dis, prefix+kernel), base.BASE)
            for i in range(0, len(kernel), 4):
                bad = bytearray(kernel)
                bad[i+3] ^= 1
                with self.assertRaises(ValueError):
                    checker.check_image(dis, prefix+bad)
            with self.assertRaises(ValueError):
                checker.check_image(dis.replace("24000000", "24000001"), prefix+kernel)

    def test_receipt(self):
        for change in (lambda doc: doc["jobs"].pop(),
                       lambda doc: doc["jobs"][0].__setitem__(4,-1),
                       lambda doc: doc["vectors"][0].__setitem__(0,0),
                       lambda doc: doc["runners"].__setitem__(d.RUNNERS[0],"0"*64),
                       lambda doc: doc["jobs"][0][0].__setitem__(3,99)):
            doc = d.read(d.ARCHIVE)
            change(doc)
            with self.assertRaises(ValueError):
                d.score(doc)

    def test_single_trial_collision(self):
        rows = []
        for key in d.keys([8,12], d.MODELS, [0]):
            pad, order, start, service, silent, index = key
            words = [0]*125
            flag, first, second = d.expected(start,service)
            for j in (1,2,3):
                words[31*j+2] = flag*64
                words[31*j+4] = d.dpedge.terminal.START+8*(14 if order=="overlap" and j>1 else 12)
                words[31*j+7] = d.dpedge.terminal.START+8*first
                words[31*j+10] = d.dpedge.terminal.START+8*second
            rows.append(dict(key=key,words=words))
        result = d.combined(rows, [0])
        self.assertEqual(len(result["unresolved"]), 11)
        self.assertEqual(result["vote_ties"], [])
        rows[0]["words"][31*2+4] -= 16
        result = d.combined(rows, [0])
        self.assertEqual(len(result["vote_ties"]), 1)
        self.assertEqual(len(result["vote_misses"]), 1)

    def test_campaign(self):
        doc = d.read(d.ARCHIVE)
        self.assertEqual(len(doc["jobs"]), 748)
        out = d.score(doc)
        self.assertEqual(out["selected"], 12)
        self.assertEqual([r["cmd_misses"] for r in out["development"].values()],
                         [72,72,72,72,30,0,26])
        self.assertEqual(len(out["joint"]["order_misses"]), 2)
        self.assertEqual(len(out["extra"]["order_misses"]), 6)
        self.assertEqual(len(out["total"]["unresolved"]), 8)
        self.assertEqual(out["total"]["vote_misses"], [])
        self.assertEqual(out["total"]["vote_ties"], [])
        self.assertEqual(out["total"]["vote_signatures"], 22)
        panels = [*out["development"].values(), out["repeats"], out["supplemental"],
                  *out["majority"].values()]
        self.assertEqual(sum(r["current_misses"] for r in panels), 0)
        self.assertEqual(sum(len(r["observer_drift"]) for r in panels), 19)
        self.assertEqual(out["repeats"]["drift"], 0)
        self.assertEqual(out["majority"][12]["cmd_misses"], 0)
        self.assertEqual(out["majority"][12]["combined_ties"], [])
