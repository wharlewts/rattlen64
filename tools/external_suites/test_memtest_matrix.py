import unittest

from memtest_matrix import EXPECTED_CASES, verdict


class MemtestVerdictTests(unittest.TestCase):
    def log(self, *, missing=False, restore_error=False, reason="emux_exit"):
        cases = EXPECTED_CASES[:-1] if missing else EXPECTED_CASES
        records = [
            f"RN64_MEMTEST_CASE bank={bank} pattern={pattern} fail=00000000 "
            f"restore={int(restore_error and (bank, pattern) == (7, 17))}"
            for bank, pattern in cases
        ]
        records.append(f"RN64_MEMTEST_DONE cases=144 bytes=1179648 failures={int(restore_error)}")
        records.append(f"NEMU64_DONE reason={reason} steps=100 pc=0")
        return "\n".join(records)

    def test_complete_matrix(self):
        self.assertEqual(verdict(self.log(), False)["status"], "PASS")

    def test_missing_case(self):
        self.assertEqual(verdict(self.log(missing=True), False)["status"], "INCOMPLETE")

    def test_guest_restoration_error(self):
        result = verdict(self.log(restore_error=True), False)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["failures"][0]["restore_errors"], 1)

    def test_budget_exit(self):
        self.assertEqual(verdict(self.log(reason="limit"), False)["status"], "INCOMPLETE")

    def test_runner_mode_mismatch(self):
        self.assertEqual(verdict(self.log(), True)["status"], "ERROR")

    def test_summary_before_last_case(self):
        records = self.log().splitlines()
        records[-3], records[-2] = records[-2], records[-3]
        self.assertEqual(verdict("\n".join(records), False)["status"], "INCOMPLETE")


if __name__ == "__main__":
    unittest.main()
