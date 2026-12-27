import unittest

from check_base import check

LINES = [f"Running MI Repeat: case {i}..." for i in range(32)]
SUMMARY = "Finished in 7.44s. Base: Failed 0 of 4742 tests (100% success rate)"
EXIT = "NEMU64_DONE reason=emux_exit steps=350776672 final_pc=0xFFFFFFFF80014CB8 status=0x24000000 cause=0x80000034 epc=0xFFFFFFFF8003C1C8"
CLEAN = "\n".join([*LINES, SUMMARY, EXIT, ""])


class TranscriptTests(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(check(CLEAN), 350776672)

    def test_rejections(self):
        for log in (
            CLEAN + CLEAN,
            CLEAN + "trailing output",
            CLEAN.replace(EXIT, ""),
            CLEAN.replace(SUMMARY, ""),
            CLEAN.replace(SUMMARY, SUMMARY + "\n" + SUMMARY),
            CLEAN.replace("Failed 0", "Failed 18"),
            CLEAN.replace("4742", "4746"),
            CLEAN.replace("emux_exit", "step_limit"),
            CLEAN.replace("350776672", "500000001"),
            CLEAN.replace(LINES[1], LINES[0]),
            CLEAN.replace(LINES[1], ""),
            "NEMU64_ERROR unexpected input\n" + CLEAN,
            "Test 'example' failed with exception: unexpected trap\n" + CLEAN,
            "Test 'MI Repeat: example' failed: unexpected word\n" + CLEAN,
        ):
            with self.subTest(log=log), self.assertRaises(ValueError):
                check(log)
