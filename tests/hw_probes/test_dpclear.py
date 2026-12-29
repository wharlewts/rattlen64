"""Guard and status checks for the guest counter experiment."""
import struct
import unittest

import check_terminal as base
import dpclear as d


class DPClear(unittest.TestCase):
    def test_registration(self):
        original = d.run.PLATFORM, d.run.EXPECTED.copy()
        with d.registered():
            for group in d.GROUPS:
                self.assertEqual(len(d.physical.cases(group,True)),125)
        self.assertEqual(original,(d.run.PLATFORM,d.run.EXPECTED))

    def test_linked_words(self):
        for i in range(2):
            checker = d.Checker(i)
            kernel = checker.KERNEL
            lines = [f"{base.BASE:08x} <probe_terminal>:",
                     f"{base.TRIAL:08x} <terminal_trial>:",
                     f"{base.BASE+len(kernel):08x} <probe_terminal_end>:"]
            for j,(word,) in enumerate(struct.iter_unpack(">I",kernel)):
                lines.append(f"{base.BASE+4*j:08x}: {word:08x}")
            dis = "\n".join(lines)
            prefix = bytes(0x1000+base.BASE-0x80000400)
            self.assertEqual(checker.check_image(dis,prefix+kernel),base.BASE)
            for offset in range(0,len(kernel),4):
                bad = bytearray(kernel)
                bad[offset+3] ^= 1
                with self.assertRaises(ValueError):
                    checker.check_image(dis,prefix+bad)

    def test_guards(self):
        words = d.read(d.ARCHIVE)["rows"][0]["words"]
        for j in range(4):
            for i in (0,*range(17,31)):
                corrupt = words.copy()
                corrupt[31*j+1+i] ^= 1
                with self.assertRaises(ValueError):
                    list(d.trials(corrupt))

    def test_intervention(self):
        doc = d.read(d.ARCHIVE)
        result = d.score(doc)
        self.assertEqual((result["trials"],result["changed"]),(192,72))
        for key in ("deviations","observer_drift","unexpected"):
            self.assertEqual(result[key],[])
        for offset,bad in ((11,1),(12,32),(13,8),(14,32)):
            doc = d.read(d.ARCHIVE)
            doc["rows"][24]["words"][32+offset] ^= bad
            result = d.score(doc)
            self.assertEqual(len(result["deviations"]),1)
            self.assertEqual(len(result["unexpected"]),1)
            self.assertEqual(len(result["observer_drift"]),1)
