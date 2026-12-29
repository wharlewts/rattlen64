"""Score published SP queue receipts without private inputs or a runner."""
from copy import deepcopy
import unittest

import sp_queue as q


def synthetic():
    """One synthetic gap-19 acknowledgement every 120 model cycles."""
    lines = []
    for j in range(120):
        step = (j+1)*120+2
        tick = step*6
        for pc, after, offset in ((q.STORE, 0, 0), (q.STORE, 1, 1), (q.READ, 0, 20), (q.READ, 1, 21)):
            posted = int(offset == 1)
            pending = int(pc == q.STORE)
            frame = q.Snapshot(step+offset-after, pc, after, step+offset, tick+offset*6,
                               posted, tick+6 if offset else 0, posted*(tick+114), tick*posted,
                               posted*(tick+114), posted*0x04040010, posted*8, pending, 1,
                               pending*1024, 0, 0x80001740+340-19*4, 0, 0, 0, 0)
            lines.append("SPQ " + " ".join(map(str, frame)))
    return "\n".join(lines).encode()


class Queue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = q.read(q.RECEIPT)
        cls.scores = q.score(cls.report)

    def test_published(self):
        self.assertEqual(q.digest(q.RECEIPT.read_bytes()),
                         "68a54b826564ee8bc4b5e446208928350ef321811f3448d3b3e10e994c074f66")
        self.assertEqual(len(self.report["states"]), 60)
        for phase, same, pairs in ((0, 32, 45), (3, 38, 76), (6, 33, 60)):
            m = self.scores[phase]
            self.assertEqual(m["counts"], dict(match=3230, shared=38, other=332, pre_pending=702,
                                                post_pending=357) if not phase else
                             dict(match=3548, shared=38, other=14, pre_pending=1044, post_pending=468))
            self.assertEqual(m["pairs"], dict(with_same_queue=same, same_queue_pairs=pairs,
                                               other_reset_matches=155, exact_pairs=3,
                                               with_exact_peer=3, same_block_exact=0))
            self.assertEqual(m["queue_floor"], 52)
            self.assertEqual(m["full_legs"], dict(pairs=66, equal=[
                ["t1:tail", 2, "t2:tail", 3, [[2841, 8], [2842, 4], [2842, 5]]]]))
            self.assertEqual(m["examples"], [["t1:tail", 2, cid, col, "t2:tail", 3]
                                             for cid, col in ((2841, 8), (2842, 4), (2842, 5))])
            for name in ("MI18", "MI19", "SP16", "SP24"):
                self.assertEqual(m["gaps"][name], {"match": 180})

    def test_deadlines(self):
        self.assertEqual(self.scores[0]["slack"]["SP18"], {-3: 234, 0: 342})
        self.assertEqual(self.scores[3]["slack"]["SP18"], {-6: 576})
        self.assertEqual(self.scores[6]["slack"]["SP18"], {-6: 492, -3: 84})
        self.assertEqual(self.scores[3]["slack"]["SP19"], {0: 576})
        self.assertEqual(self.scores[3]["shared_slack"], {0: 17, 6: 11, 12: 8, 18: 2})
        for m in self.scores.values():
            self.assertGreaterEqual(min(m["shared_slack"]), 0)
            self.assertEqual(sum(m["shared_slack"].values()), 38)

    def test_reject_lost_and_changed_evidence(self):
        damaged = deepcopy(self.report)
        damaged["phases"]["3"]["legs"][0]["codes"] = ""
        with self.assertRaises(ValueError):
            q.score(damaged)
        damaged = deepcopy(self.report)
        damaged["states"][0][4] -= 1
        with self.assertRaises(ValueError):
            q.score(damaged)
        damaged = deepcopy(self.report)
        damaged["phases"]["0"]["legs"][0]["exact"] = {}
        with self.assertRaises(ValueError):
            q.score(damaged)

    def test_no_state_aliases(self):
        damaged = deepcopy(self.report)
        states = damaged["states"]
        leg = damaged["phases"]["0"]["legs"][0]
        codes = leg["codes"]
        # Under the old check this split one miss into a new queue class
        # and lowered the phase-0 floor from 52 to 51.
        alias = deepcopy(states[q.ALPHABET.index(codes[100])])
        leg["codes"] = codes[:100] + q.ALPHABET[len(states)] + codes[101:]
        states.append(alias)
        with self.assertRaisesRegex(ValueError, "duplicate states"):
            q.score(damaged)
        alias[0] = float(alias[0])
        with self.assertRaisesRegex(ValueError, "invalid state fields"):
            q.score(damaged)
        alias[0] = int(alias[0])
        alias[7][0][0] = False
        with self.assertRaisesRegex(ValueError, "invalid state frames"):
            q.score(damaged)
        alias[7][0][0] = 0
        alias[0] += 1
        leg["codes"] = codes
        with self.assertRaisesRegex(ValueError, "unused"):
            q.score(damaged)

    def test_repeated_runner(self):
        damaged = deepcopy(self.report)
        phases = damaged["phases"]
        phases["6"]["runner_sha256"] = phases["0"]["runner_sha256"]
        with self.assertRaisesRegex(ValueError, "repeated phase runner"):
            q.score(damaged)

    def test_clock_regression_between_trials(self):
        lines = synthetic().splitlines()
        # Keep increasing step IDs but repeat the entire prior clock interval.
        for j in range(4):
            frame = lines[j].split()
            frame[1] = lines[j+4].split()[1]
            lines[j+4] = b" ".join(frame)
        with self.assertRaisesRegex(ValueError, "clock regressed"):
            q.snapshots(b"\n".join(lines), 0, 15000)

    def test_pending_write_retained(self):
        original = q.snapshots(synthetic(), 0, 15000)[0]
        store = original.store._replace(target=0x80001740+340-4*16)
        posted = original.posted
        def live(after):
            return posted._replace(pc=q.READ, after=after, step=store.step+17,
                                   cycles=store.cycles+17+after, tick=store.tick+6*(17+after),
                                   t8=q.IP2 if after else 0)
        # Gap 16 leaves the queue live on both sides of MFC0.
        frames = [store, posted, live(0), live(1)]
        q.verify(q.Trial(*frames), 16, 2, q.IP2)
        for i in (2, 3):
            for field in ("head", "accept", "issue", "due", "addr", "value"):
                changed = frames.copy()
                changed[i] = frames[i]._replace(**{field: getattr(frames[i], field)+1})
                with self.subTest(frame=i, field=field), self.assertRaisesRegex(ValueError, "pending write"):
                    q.verify(q.Trial(*changed), 16, 2, q.IP2)

    def test_snapshot_pairing(self):
        raw = synthetic()
        trials = q.snapshots(raw, 0, 15000)
        self.assertEqual(len(trials), 120)
        t = trials[0]
        q.verify(t, 19, 2, 0)
        self.assertEqual(t.slack, 6)
        with self.assertRaises(ValueError):
            q.verify(t, 19, 2, q.IP2)
        with self.assertRaises(ValueError):
            q.verify(t, 18, 2, 0)
        for bad in (raw + b"\nSPQ 0", raw.split(b"\n", 1)[1],
                    raw.replace(str(q.STORE).encode(), str(q.READ).encode(), 1)):
            with self.assertRaises(ValueError):
                q.snapshots(bad, 0, 15000)
        with self.assertRaises(ValueError):
            q.snapshots(raw, 3, 15000)


if __name__ == "__main__":
    unittest.main()
