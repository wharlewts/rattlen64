"""Synthetic positive and adversarial controls for the blind classifier."""
import unittest

from audio_bands import channel
from test_tone_capture import frames


class BandTests(unittest.TestCase):
    def test_order_and_shift(self):
        for order in ([1000, 2000]*2, [2000, 1000, 1000, 1000, 2000, 2000]):
            for prefix in (0, 31, 93):
                trace = channel([0]*prefix + frames(order), len(order))
                self.assertEqual([hz for _, hz, _ in trace], order)

    def test_missing_or_conflicting_signal(self):
        a = frames([1000]*4)
        b = frames([2000]*4)
        for signal in ([0]*len(a), frames([500]*4), a[:4000], a+a,
                       [x+y for x, y in zip(a, b, strict=True)]):
            with self.assertRaises(ValueError):
                channel(signal, 4)
