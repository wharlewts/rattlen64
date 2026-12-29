"""Check the archived MI Repeat tree, module inventory, mutation ledger and model reference."""
from copy import deepcopy
import unittest

from repeat_certificate import check, run


class Certificate(unittest.TestCase):
    def test_certificate(self):
        report = run()
        inventory = report["inventory"]
        self.assertEqual((inventory["functions"], inventory["annotated"], inventory["postconditions"]),
                         (791, 428, 1680))
        for field, key in (("audit", "mutants_killed"), ("matched", "records"),
                           ("replay", "checked"), ("inventory", "annotated")):
            altered = deepcopy(report)
            altered[field][key] -= 1
            with self.assertRaises(ValueError):
                check(altered, inventory)
