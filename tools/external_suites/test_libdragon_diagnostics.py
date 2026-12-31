"""Verify that incomplete or ambiguous guest outcomes cannot pass."""

import unittest

from libdragon_diagnostics import parse_result


CASE = "test_dma_read_misalign"
DONE = "NEMU64_DONE reason=emux_exit steps=357 final_pc=0xff\n"


class GuestVerdict(unittest.TestCase):
    def test_named_result_and_exit(self):
        for code, status in enumerate(("pass", "fail", "skip")):
            with self.subTest(code=code):
                text = f"RATTLE_LIBDRAGON_RESULT {CASE} {code}\n" + DONE
                self.assertEqual(parse_result(text, CASE), {"status": status, "steps": 357})

    def test_budget_without_result_is_incomplete(self):
        text = "NEMU64_DONE reason=budget steps=1000 final_pc=0xff\n"
        self.assertEqual(parse_result(text, CASE), {"status": "incomplete", "steps": 1000})

    def test_rejects_wrong_missing_duplicate_or_reordered_markers(self):
        result = f"RATTLE_LIBDRAGON_RESULT {CASE} 0\n"
        for text in (
            result, DONE, DONE + result, result * 2 + DONE, result + DONE * 2,
            result.replace(CASE, "test_exception") + DONE, result + "NEMU64_ERROR\n" + DONE,
        ):
            with self.subTest(text=text):
                self.assertEqual(parse_result(text, CASE)["status"], "error")
        self.assertEqual(parse_result(result + DONE, CASE, returncode=1)["status"], "error")


if __name__ == "__main__":
    unittest.main()
