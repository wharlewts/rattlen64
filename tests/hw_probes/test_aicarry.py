import unittest

import aicarry as ac


class CarryStudy(unittest.TestCase):
    def setUp(self):
        self.data = ac.read(ac.RECEIPT)

    def test_receipt(self):
        self.assertEqual(ac.digest(ac.RECEIPT.read_bytes()),
                         "a00a5aeced328bfdb24f5a791a80292ab9e0d7eca7513a24a1d23e7aa24b91d4")
        score = ac.score(self.data)
        self.assertEqual(score["paired_runs"],96)
        self.assertEqual(score["unresolved"],10)
        self.assertEqual(score["short_nonempty_by_ready_bytes"],{0:36,4:21,8:15,12:12,16:456})

    def test_wrong_trial(self):
        self.data["runs"][0][3] = 2
        with self.assertRaisesRegex(ValueError, "job grid"):
            ac.score(self.data)

    def test_wrong_tail(self):
        v = self.data["original"]["overlap-obs-paused-next_paused-pipeline"]
        v[12][6] = 256
        with self.assertRaisesRegex(ValueError, "tail"):
            ac.check_vector("long",v)

    def test_blocked(self):
        v = self.data["original"]["overlap-obs-paused-next_paused-pipeline"]
        v[10][7] = 16
        with self.assertRaisesRegex(ValueError, "readback"):
            ac.check_vector("long",v)

    def test_recovery_time(self):
        with self.assertRaisesRegex(ValueError, "event gap"):
            ac.elapsed([], -1)

    def test_reduction_hash(self):
        next(iter(self.data["vectors"].values()))[0][3] += 1
        with self.assertRaisesRegex(ValueError, "vector"):
            ac.score(self.data)
