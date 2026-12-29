"""Regression checks for matched Count, IRQ history and refresh accounting."""
from copy import deepcopy
import unittest

import count_drift as drift
import count_drift_trace as trace
import drain_qualification_predictions as predictions


class CountDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = drift.published()
        cls.result = drift.score(cls.data)

    def test_holdout_is_still_a_miss(self):
        self.assertEqual(len(self.result["rows"]), 12)
        self.assertEqual(self.result["failed_controls"], 0)
        self.assertEqual(self.result["unresolved_hardware_per_observer"], 22)
        held = self.data["runs"]["held-elf-silent"]
        decoded = predictions.decode(held["aux"])
        verdict = predictions.compare(decoded, predictions.frozen()["silent"]["wait_first"])
        self.assertEqual(verdict["misses"]["count"], [[33, 21, 20, 20], [34, 21, 20, 20]])
        self.assertEqual(verdict["misses"]["interaction"],
                         [[5, 8, 7, 7], [6, 6, 4, 5], [7, 6, 4, 5], [14, 2, 1, 1]])
        for label in ("first", "second"):
            row = self.result["rows"][label+"-elf-silent"]
            self.assertEqual(row["primary"], [])
            self.assertEqual(row["count"], [20, 20])
            self.assertEqual(row["interactions"], [7, 4, 4, 1])

    def test_forty_one_clock_windows(self):
        for run in self.data["runs"].values():
            for i in (33, 34):
                w = trace.Window(*run["windows"][i])
                self.assertEqual((w.accept_delta, w.due_delta), (9, 117))
                self.assertEqual((w.read_cycles, w.elapsed), (26, 41))
                self.assertEqual(w.count_delta, 20 + w.half)
                # Both sides of the half-tick boundary, with service held fixed.
                flipped = w._replace(half=1-w.half)
                self.assertEqual(trace.predict(i, flipped)[-1], 21-w.half)

    def test_vi_edges(self):
        for name, run in self.data["runs"].items():
            rows = predictions.decode(run["aux"])["trials"]
            high = name.endswith("stub-normal")
            self.assertEqual([row["read"] & 8 for row in rows[1::4]], [8 if high else 0]*24)
            event = self.result["rows"][name]["vi"]
            if name.endswith("silent"):
                self.assertEqual(event, {})
            else:
                self.assertLess(event["clear_end"], event["first_read"])
                self.assertEqual(event["clear_line"], 512 if high else 292)
                self.assertEqual(event["edge_end"] < event["first_read"], high)

    def test_crc_and_post_reset_stalls(self):
        wake = self.result["wake"]
        self.assertEqual([r["xors"] for r in wake["crc"]], [15748, 15916, 15854])
        self.assertEqual({r["other_steps"] for r in wake["crc"]}, {174066})
        self.assertEqual(wake["changing_steps"], 13)
        self.assertEqual(wake["elapsed_delta"], [0, 66, 33])
        self.assertEqual(wake["blocking_refresh_steps"],
                         [[64277, 66245], [64229, 66197, 67790], [64245, 66213]])

    def test_reject_malformed_trace(self):
        for raw in (b"", b"junk\n", b"DT " + b"0 " * 16 + b"\n",
                    b"DT " + b"0 " * 16 + b"\nDA 1 " + b"0 " * 13):
            with self.assertRaises(ValueError):
                trace.reduce_events(raw)

    def test_faults(self):
        for fault in ("scope", "missing", "early", "input", "control", "clock", "half",
                      "queue", "elapsed", "vi", "reset", "crc", "refresh", "stall"):
            data = deepcopy(self.data)
            run = data["runs"]["held-elf-silent"]
            wake = data["wake"]
            if fault == "scope":
                data["scope"]["phase"] = 6
            elif fault == "missing":
                del data["runs"]["second-elf-normal"]
            elif fault == "early":
                run["primer_end"][0] += 1
            elif fault == "input":
                run["aux"][35] ^= 1 << 16
            elif fault == "control":
                run["aux"][1] = 1
            elif fault in ("clock", "half", "queue", "elapsed"):
                i = {"clock": 1, "half": 2, "queue": 4, "elapsed": 6}[fault]
                run["windows"][33][i] ^= 1
            elif fault == "vi":
                data["runs"]["held-stub-normal"]["vi"][1][3][4] = 0
            elif fault == "reset":
                wake["reset"][0][1][4] = 1
            elif fault == "crc":
                wake["crc"][0][1][2] += 1
            elif fault == "refresh":
                wake["differences"][0][1][7] = 0
            else:
                wake["differences"].pop(0)
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                drift.score(data)


if __name__ == "__main__":
    unittest.main()
