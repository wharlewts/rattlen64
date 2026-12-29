"""Protect the guest-only flag, the missed in-range changes and host mode gates."""
from copy import deepcopy
import unittest

from sp_blank_check import guest,old,OBSERVATIONS,score


class Blank(unittest.TestCase):
    def test_word_only(self):
        raw = [40,62,77,134,106,150,136]
        sig,flag,label = guest(raw,[29,61])
        self.assertEqual(sig,([37,29,30],[72,16]))
        self.assertTrue(flag)
        self.assertIsNone(label)
        with self.assertRaises(ValueError):
            guest(raw[:-1],[29,61])

    def test_pairs(self):
        before,after = score(old.read(OBSERVATIONS))
        self.assertEqual(before["signature_changes"],5)
        self.assertEqual(before["alerts"],5)
        self.assertEqual(after["signature_changes"],3)
        self.assertEqual(after["alerts"],1)
        self.assertEqual(after["miss"],2)
        self.assertEqual(after["first_count_only"],2)
        self.assertEqual(after["host_cancel"],2)
        for counts in (before,after):
            self.assertEqual(counts["alerts"],counts["host_plus_18"])
            self.assertFalse(any(v for k,v in counts.items() if k.endswith("_errors")))
            self.assertEqual(counts["bit_changes"]+counts["issue_changes"],0)

    def test_bad_restore(self):
        panel = deepcopy(old.read(OBSERVATIONS))
        panel["pairs"][0][0][1]["host"]["markers"][1][-1] &= ~3
        with self.assertRaisesRegex(ValueError,"mode window"):
            score(panel)


if __name__=="__main__":
    unittest.main()
