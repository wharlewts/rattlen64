import unittest
from mutate import diagnostic_lines, verdict


class Diagnostics(unittest.TestCase):
    def test_many_failed_clauses(self):
        diagnostics = 'error: tactic failed\n' * 25
        for message, expected in [
            ('the theorem of `n64` failed, so nothing is proved', 'killed'),
            ('the contracts of `n64` failed, so nothing is proved', 'invalid'),
            ('compiler terminated', 'invalid'),
        ]:
            errors = diagnostic_lines(diagnostics + 'error: ' + message + '\nhelp: retry')
            self.assertEqual(len(errors), 12)
            self.assertEqual(verdict(dict(errors=errors, rc=101)), expected)
