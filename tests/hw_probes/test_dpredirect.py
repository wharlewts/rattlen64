"""Guard and status checks for the guest redirect experiment."""
import struct
import unittest

import check_terminal as base
import dpredirect as d


class DPRedirect(unittest.TestCase):
    def test_registration(self):
        original = d.run.PLATFORM, d.run.EXPECTED.copy()
        with d.registered():
            for group in d.GROUPS:
                self.assertEqual(len(d.physical.cases(group,True)),125)
        self.assertEqual(original,(d.run.PLATFORM,d.run.EXPECTED))

    def test_linked_words(self):
        for i in range(4):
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
        words = d.read(d.ARCHIVE)["vectors"][0]
        for j in range(4):
            for i in (0,*range(20,31)):
                corrupt = words.copy()
                corrupt[31*j+1+i] ^= 1
                with self.assertRaises(ValueError):
                    list(d.trials(corrupt))

    def test_intervention(self):
        doc = d.read(d.ARCHIVE)
        result = d.score(doc)
        self.assertEqual((result["trials"],result["acked"],result["second"]),(576,576,144))
        self.assertEqual(result["deviations"],[])
        self.assertEqual(result["observer_drift"],[])
        for version, pair in (("original",[0,23]),("first",[4,24]),("corrected",[4,23])):
            for arm,expected in enumerate(pair):
                self.assertEqual(result["first_current"][f"{version}-{arm}"],[[expected],[expected]])

    def test_stale_and_ack(self):
        for group,offset,expected in ((1,8,"progress"),(3,10,"first"),(3,11,"ack"),(3,17,"held")):
            doc = d.read(d.ARCHIVE)
            job = next(r for r in doc["rows"] if r[0][:3]==["corrected","overlap",d.GROUPS[group]])
            words = doc["vectors"][job[-1]].copy()
            job[-1] = len(doc["vectors"])
            doc["vectors"].append(words)
            words[1+offset] = d.END if offset==8 else words[1+offset]^32
            result = d.score(doc)
            self.assertEqual(result["deviations"],[[tuple(job[0]),0,[expected]]])
            self.assertEqual(len(result["observer_drift"]),1)

    def test_inventory(self):
        for mutate in (lambda x:x["rows"].pop(),lambda x:x["runners"].pop("first-overlap"),
                       lambda x:x["rows"][0].__setitem__(4,-1)):
            doc = d.read(d.ARCHIVE)
            mutate(doc)
            with self.assertRaises(ValueError):
                d.score(doc)
