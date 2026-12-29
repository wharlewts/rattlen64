"""Audio discriminator controls. Never infer source from a length or IRQ."""
from pathlib import Path
import struct
import tempfile
import unittest
import wave

from tone_capture import classify


def frames(order):
    data = [0]*713
    for hz in order:
        for freq in (500, hz):
            data.extend(8192 if (i*freq//24000) % 2 else -8192 for i in range(768))
        data.extend([0]*1920)
    return data


class AudioControls(unittest.TestCase):
    def run_pair(self, left, right):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/"stereo.wav"
            with wave.open(str(path), "wb") as out:
                out.setparams((2, 2, 48000, 0, "NONE", ""))
                out.writeframes(b"".join(struct.pack("<hh", a, b) for a, b in zip(left, right)))
            return classify(path)

    def test_blind_permutations(self):
        for order in ([1000, 2000, 2000, 1000], [2000, 1000, 2000, 2000]):
            result = self.run_pair(frames(order), frames(order))
            self.assertEqual(result["payload_hz"], order)

    def test_bad_controls(self):
        a = frames([1000, 2000, 1000, 2000])
        for b in ([0]*len(a), frames([1000, 2000, 2000, 1000]), a[:9000],
                  frames([1000, 2000, 500, 2000]), [x//256 for x in a]):
            with self.assertRaises(ValueError):
                self.run_pair(a, b)
