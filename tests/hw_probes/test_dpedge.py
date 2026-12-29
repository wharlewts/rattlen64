"""Boundary controls, including every measured instruction and every guard."""
import struct
import unittest

import check_terminal as parent
import dpedge as d


class DPEdge(unittest.TestCase):
    def test_linked_words(self):
        for n in d.LENGTHS:
            for rev in (False, True):
                checker = d.Checker(n, rev)
                kernel = checker.KERNEL
                body = [f"{parent.BASE:08x} <probe_terminal>:",
                        f"{parent.TRIAL:08x} <terminal_trial>:",
                        f"{parent.BASE+len(kernel):08x} <probe_terminal_end>:"]
                for i, (word,) in enumerate(struct.iter_unpack(">I", kernel)):
                    body.append(f"{parent.BASE+4*i:08x}: {word:08x}")
                dis = "\n".join(body)
                prefix = bytes(0x1000+parent.BASE-0x80000400)
                self.assertEqual(checker.check_image(dis, prefix+kernel), parent.BASE)
                for i in range(0, len(kernel), 4):
                    broken = bytearray(kernel)
                    broken[i+3] ^= 1
                    with self.assertRaises(ValueError):
                        checker.check_image(dis, prefix+broken)
                altered = dis.replace(f"{next(iter(checker.edits.values())):08x}", "00000000")
                with self.assertRaises(ValueError):
                    checker.check_image(altered, prefix+kernel)

    def test_registry(self):
        prior = d.run.PLATFORM
        for rev in (False, True):
            with d.registered(rev):
                for g in d.groups(rev):
                    self.assertEqual(len(d.physical.cases(g, True)), 125)
                with self.assertRaises(ValueError), d.registered(not rev):
                    self.fail()
            self.assertEqual(d.run.PLATFORM, prior)

    def test_payload_pair(self):
        def payload(reverse):
            table = struct.pack(">125I", *d.layout(76, reverse)[1].values())
            return bytes(0x1960)+d.Checker(76, reverse).KERNEL+table
        key = (76, False)
        one, two = payload(False), payload(True)
        d.compare_images({key: one}, {key: two})
        with self.assertRaises(ValueError):
            d.compare_images({key: one}, {key: two+b"!"})

    def test_guards(self):
        words = d.audit_pair.read(d.ARCHIVE)["runs"][0]["words"]
        for trial in range(4):
            for index in (0, 21, *range(22, 31)):
                broken = words.copy()
                broken[1+31*trial+index] ^= 1
                with self.assertRaises(ValueError):
                    d.windows(76, broken)
        with self.assertRaises(ValueError):
            d.windows(76, words, True)
        with self.assertRaises(ValueError):
            d.windows(75, words)

    def test_campaign(self):
        self.assertEqual(d.digest(d.ARCHIVE.read_bytes()),
                         "638590290b8894671b96c87ac8479bae426284ad302055895d2f929b3300f538")
        self.assertEqual(d.digest((d.HERE/"dpedge-reverse.json").read_bytes()),
                         "57681b5ef5259174e465deb714832db7913615f4ccdaab331cb6aa88383d0912")
        a = d.audit_pair.read(d.ARCHIVE)
        b = d.audit_pair.read(d.HERE/"dpedge-reverse.json")
        for rev, doc in enumerate((a, b)):
            result = d.score(doc, bool(rev))
            self.assertEqual(result["drift"], [])
            self.assertEqual(result["errors"], [])
            self.assertEqual(result["commands"], {
                "42/76": [76], "42/84": [76], "42/75": [75], "42/83": [76],
                "47/76": [70, 74], "47/84": [70], "47/75": [70, 74], "47/83": [70]})
        result = d.reversal(a, b)
        self.assertEqual(result["misses"], [])
        self.assertEqual(result["changed"], [])
        self.assertEqual(result["primer"], [-425, 275])
        self.assertEqual(result["steps"], [-243, 475])
        b["runs"][0]["words"][10] -= 8
        self.assertTrue(d.score(b, True)["errors"])
        self.assertTrue(d.score(b, True)["drift"])
        self.assertTrue(d.reversal(a, b)["misses"])
        b["runs"].pop()
        with self.assertRaises(ValueError):
            d.score(b, True)
