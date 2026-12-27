"""Control pairs must distinguish the two guest programs."""
import unittest

from rdram_control import observed_contrast


class RangeControl(unittest.TestCase):
    def test_original_and_control_must_differ(self):
        original = dict(steps=20, reference_match=False, frame_sha256="a")
        control = dict(steps=10, reference_match=True, frame_sha256="b")
        self.assertTrue(observed_contrast(original, control))
        self.assertFalse(observed_contrast(control, original))
        self.assertFalse(observed_contrast(control, control))
        self.assertFalse(observed_contrast(dict(original, reference_match=True), control))
        for change in (dict(steps=20), dict(steps=21), dict(reference_match=False),
                       dict(frame_sha256="a")):
            with self.subTest(change=change):
                self.assertFalse(observed_contrast(original, dict(control, **change)))
