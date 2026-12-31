import unittest

from pi_short import KEYS, score


def encoded_samples():
    values = (0x50495331, *((1 << 20 | 90 << 10 | 110, 92 << 20 | 112 << 10 | 8) * 60))
    return [(seq, cid, idx, 0, 0, 0, value, 0)
            for seq, ((cid, idx), value) in enumerate(zip(KEYS, values, strict=True), 1)]


class PiShortScoreTests(unittest.TestCase):
    def test_scores_target_and_matched_controls(self):
        result = score(encoded_samples())
        self.assertEqual(len(result), 60)
        target = [r for r in result if r["offset"] == "0x7c2" and r["size"] == 3]
        self.assertEqual([r["order"] for r in target], ["PI first", "MI first"])
        self.assertEqual((target[0]["last_busy"], target[0]["first_idle"]), (90, 110))
        self.assertEqual((target[0]["last_irq_clear"], target[0]["first_irq"]), (92, 112))

    def test_rejects_bad_or_unbounded_capture(self):
        samples = encoded_samples()
        for value in (0xffffffff, 1 << 20 | 110 << 10 | 110, 150 << 20 | 90 << 10 | 110):
            rows = list(samples)
            rows[1] = (*rows[1][:6], value, 0)
            with self.subTest(value=value), self.assertRaises(ValueError):
                score(rows)
        with self.assertRaises(ValueError):
            score(samples[:-2])

    def test_does_not_invent_a_busy_sample(self):
        samples = encoded_samples()
        samples[1] = (*samples[1][:6], 1 << 20 | 1023 << 10 | 12, 0)
        self.assertIsNone(score(samples)[0]["last_busy"])


class PiIdleScoreTests(unittest.TestCase):
    def test_idle_panel_rejects_busy_status_and_pending_irq(self):
        from pi_short import IDLE_KEYS, score_idle

        words = (0x50494931, *((12 << 8, 6 << 8, 0xC40, 0x600, 1 << 8) * 6))
        rows = [(seq, cid, idx, 0, 0, 0, value, 0)
                for seq, ((cid, idx), value) in enumerate(zip(IDLE_KEYS, words, strict=True), 1)]
        self.assertEqual(score_idle(rows)[0]["ticks"], 12)
        for i, bits in ((1, 1), (2, 16)):
            invalid = list(rows)
            invalid[i] = (*rows[i][:6], rows[i][6] | bits, 0)
            with self.subTest(index=i), self.assertRaises(ValueError):
                score_idle(invalid)


class PiEdgeScoreTests(unittest.TestCase):
    def test_one_shot_preserves_the_sample_window_and_state(self):
        from pi_short import EDGE_KEYS, EDGE_TRIALS, score_edge

        words = [0x50494531, *((1 << 30) | (1 << 20) | (gap << 10) | (gap + 12)
                                for _, _, gap, _ in EDGE_TRIALS)]
        rows = [(seq, cid, idx, 0, 0, 0, value, 0)
                for seq, ((cid, idx), value) in enumerate(zip(EDGE_KEYS, words, strict=True), 1)]
        first = score_edge(rows)[0]
        self.assertEqual((first["before_read"], first["after_read"], first["asserted"]), (100, 112, True))
        rows[1] = (*rows[1][:6], 1 << 20 | 99 << 10 | 112, 0)
        with self.assertRaises(ValueError):
            score_edge(rows)
