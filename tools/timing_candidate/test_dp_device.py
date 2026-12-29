"""Offline checks of the event oracle and the recorded candidate traces."""
from hashlib import sha256
import json
import unittest

import dp_device as dp


def hypothetical_lines():
    for k, t in dp.ticks():
        yield " ".join(map(str, ("dp", k, t, *dp.expected(k, t).values())))


class DeviceTests(unittest.TestCase):
    def test_sync_transfer_and_retirement(self):
        # Reconstruct by reserving space in whole batches, independently
        # of the scorer's closed-form event times.
        for k, n in enumerate(dp.LENGTH[:10]):
            fetched, retired = [], []
            t = 23
            while len(fetched) < n:
                batch = min(2, n-len(fetched))
                while sum(r > t for r in retired) + batch > 26:
                    t += 1
                t += 2*batch
                for _ in range(batch):
                    fetched.append(t)
                    retired.append(max(t, retired[-1] if retired else 0)+42)
            self.assertEqual(list(zip(fetched, retired)), [(a,r) for a,r,_ in dp.schedule(k)])
            self.assertEqual(dp.expected(k,retired[-1]-1)["mi"], 8)
            self.assertEqual(dp.expected(k,retired[-1])["mi"], 40)

    def test_pause_and_ack(self):
        for k, stop in dp.FREEZE.items():
            for t in range(stop,stop+8):
                want = dp.expected(1,stop)
                want["clock"] = (0xFFFFF0+t) & 0xFFFFFF
                if t < stop+7:
                    want["status"] |= 2
                self.assertEqual(dp.expected(k,t), want)
        self.assertEqual([dp.expected(13,t)["mi"] for t in (68,69,70,152,153,154)],
                         [8,40,8,8,40,8])

    def test_redirect(self):
        self.assertEqual(dp.expected(21,11), dp.expected(1,11))
        self.assertEqual(dp.expected(22,40), dp.expected(1,40))
        for k, t in [(24,11),(25,40)]:
            self.assertEqual(dp.expected(k,t)["start"], dp.BASE+8)
            self.assertEqual(dp.expected(k,t)["current"], dp.BASE+8)
            self.assertEqual(dp.expected(k,t)["end"], dp.BASE+16)
        self.assertEqual([dp.expected(k,154)["full"] for k in [24,25]], [1,2])

    def test_frozen_qualification_and_capacity(self):
        self.assertEqual(len(dp.LENGTH), 26)
        self.assertEqual(len(set(dp.NAMES)), 26)
        self.assertEqual(len(list(dp.ticks())), 18416)
        self.assertEqual(dp.schedule(5)[-1], (77,1161,"F"))
        self.assertEqual(dp.schedule(6)[-1], (115,1203,"F"))
        self.assertEqual(dp.expected(14,27)["status"], dp.expected(2,27)["status"] | 5)
        self.assertEqual([dp.expected(18,u)["divider"] for u in range(57,61)], [22,0,1,0])
        self.assertEqual(dp.expected(18,25)["current"], dp.BASE)
        self.assertEqual(dp.expected(18,60)["current"], dp.BASE+16)
        self.assertEqual(dp.expected(18,60)["rects"], 1)
        self.assertEqual(dp.expected(23,40)["clock"], 0)
        self.assertEqual(dp.expected(23,41)["clock"], 1)
        self.assertEqual(dp.expected(15,25)["color"], 0xABCD1234)

    def test_reject_bad_rows(self):
        row = next(hypothetical_lines())
        for lines in ([], [row], [row,row], [row+" 0"], [row[:-1]], [row+"x"]):
            with self.assertRaises(ValueError):
                dp.evaluate(lines)

    def test_detect_fault(self):
        def corrupted():
            for i,row in enumerate(hypothetical_lines()):
                if i == 67:
                    fields = row.split()
                    fields[3+dp.FIELDS.index("mi")] = "8"
                    row = " ".join(fields)
                yield row
        cases = dp.evaluate(corrupted())
        self.assertEqual(sum(c["bad_ticks"] for c in cases), 1)
        self.assertEqual(cases[0]["first"], {"mi":[67,40,8]})

    def test_reports(self):
        witness = sha256((dp.HERE/"dp_device/src/main.rt").read_bytes()).hexdigest()
        for suffix in ("results", "overlay"):
            report = json.loads((dp.HERE/f"dp_device-{suffix}.json").read_text())
            self.assertEqual(report["witness_sha256"], witness)
            self.assertEqual([row["case"] for row in report["cases"]], dp.NAMES)
            self.assertEqual([row["samples"] for row in report["cases"]], [42*n+151 for n in dp.LENGTH])
            failures = {i for i,c in enumerate(report["cases"]) if c["bad_ticks"]}
            if suffix == "results":
                self.assertEqual(failures,{10,11,15,16,18,19,21,22,25})
            else:
                self.assertFalse(failures)
                predicted = "".join(line+"\n" for line in hypothetical_lines())
                self.assertEqual(report["trace_sha256"], sha256(predicted.encode()).hexdigest())


if __name__ == "__main__":
    unittest.main()
