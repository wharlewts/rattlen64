import unittest

import aipoll as poll


class PollStudy(unittest.TestCase):
    def setUp(self):
        self.records = poll.read(poll.ARCHIVE)

    def test_held_controls(self):
        self.assertEqual(poll.digest(poll.ARCHIVE.read_bytes()),
                         "691c6a18fa9c76c458f347cab73d12a74ecc0899bcd453a2600038508bb5afd8")
        result = poll.score(self.records)
        self.assertEqual(result["unresolved"],10)
        self.assertEqual(sum(map(len,self.records.values())),192)
        for name,r in result["jobs"].items():
            self.assertFalse(any(r["phase_changes"].values()))
            self.assertTrue(all(-9 in ds for ds in r["isolated"].values()))
            if "paused" in name:
                self.assertEqual(len(r["held_changes"]),11)
                for c in (2405,2412):
                    self.assertEqual(r["held_changes"][c],list(range(-16,-8)))
                for n,ds in r["capture"].items():
                    self.assertEqual(bool(ds), n in (2,3,5))
            else:
                self.assertFalse(r["held_changes"])
                for n,ds in r["capture"].items():
                    if n == 5:
                        self.assertEqual(ds,list(range(-16,-8)))
                    elif n != 1:
                        self.assertEqual(ds,[-8] if name.startswith("wait-") else [])

    def test_sensitive_synthetic_control(self):
        # With 12 ready bytes, a DAC service at or before clock 9 unblocks
        # the 37-clock beat by LEN at clock 45. Test coincident service.
        row = [0,1,16,0,12,37,0,22,45,60,0]
        busy = 0x40000000
        _, phases = poll.sweep(poll.PAUSED,row,busy+128)
        self.assertEqual(phases,{busy+64:9,busy+128:poll.PERIOD-9})

    def test_read_order(self):
        with self.assertRaisesRegex(ValueError,"sample order"):
            poll.packed(poll.ZERO,[None]*61,22,22,60)

    def test_missing_control(self):
        self.records["wait-obs-zero-next_zero-pipeline"].pop()
        with self.assertRaisesRegex(ValueError,"missing window"):
            poll.score(self.records)

    def test_reference_changed(self):
        self.records["overlap-obs-paused-next_paused-pipeline"][0][1] = 2
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            poll.score(self.records)
