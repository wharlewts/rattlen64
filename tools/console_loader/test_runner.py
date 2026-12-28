"""Synthetic scheduling tests. No cart, firmware or physical reset."""
from dataclasses import replace
from tempfile import TemporaryDirectory
import unittest

from .evidence import Journal
from .fake_cart import FakeCart
from .session import NoData, Session

from .runner import Batch, CanaryFailed, Outcome, Runner


BATCH = Batch(b"test", b"inputs", 7, case_first=31)


def values(attempt):
    return Outcome(tuple(i.to_bytes(4, "big") for i in attempt.indices))


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.events = []

    def runner(self, execute=values, answers=None, **options):
        def dispatch(attempt):
            self.events.append(attempt)
            return execute(attempt)

        def canary():
            self.events.append("canary")
            return True if answers is None else next(answers)

        return Runner(dispatch, canary, lambda: self.events.append("reset"), **options)

    def test_seeded_order_and_case_mapping(self):
        report = self.runner(seed=19).run(BATCH)
        start, a, b, end = self.events
        self.assertEqual((start, end), ("canary", "canary"))
        self.assertEqual(a.indices, tuple(range(31, 38)))
        self.assertNotEqual(a.indices, b.indices)
        self.assertCountEqual(a.indices, b.indices)
        self.assertEqual(report.matching, dict(zip(a.indices, values(a).values)))
        self.assertCountEqual(report.standalone_sample, a.indices)
        self.runner(seed=19).run(BATCH)
        self.assertEqual(self.events[-2], b)

    def test_sampling_ceiling(self):
        report = self.runner().run(replace(BATCH, case_count=2001))
        self.assertEqual(len(set(report.standalone_sample)), 21)

    def test_failed_canary_discards_only_unchecked_results_and_stops(self):
        runner = self.runner(interval=1, answers=iter([True, True, False]))
        with self.assertRaises(CanaryFailed) as raised:
            runner.run(BATCH)
        failure = raised.exception
        self.assertEqual(len(failure.report.forward), 7)
        self.assertEqual(failure.report.shuffled, {})
        self.assertEqual(failure.report.matching, {})
        self.assertEqual([a.order for a in failure.discarded], ["shuffled"])
        with self.assertRaisesRegex(RuntimeError, "queue stopped"):
            runner.run(BATCH)

    def test_failed_initial_canary_dispatches_nothing(self):
        with self.assertRaises(CanaryFailed):
            self.runner(answers=iter([False])).run(BATCH)
        self.assertEqual(self.events, ["canary"])

    def test_fault_bisection_reaches_only_bad_case_and_persists_across_orders(self):
        def crash(attempt):
            return Outcome(crashed=True) if 36 in attempt.indices else values(attempt)

        history = {}
        report = self.runner(crash, crashes=history).run(BATCH)
        self.assertEqual(report.quarantined, {36})
        good = {31, 32, 33, 34, 35, 37}
        self.assertEqual(set(report.matching), good)
        self.assertEqual(sum(getattr(a, "indices", ()) == (36,) for a in self.events), 2)
        self.assertEqual(self.events.count("reset"), sum(history.values()))
        self.events.clear()
        resumed = self.runner(crashes=history).run(BATCH)
        self.assertEqual(set(resumed.matching), good)
        self.assertFalse(any(36 in getattr(a, "indices", ()) for a in self.events))
        for batch in (replace(BATCH, payload=b"next"), replace(BATCH, inputs=b"new")):
            self.assertIn(36, self.runner(crashes=history).run(batch).matching)

    def test_shuffled_bisection_keeps_nonzero_descriptor_offset(self):
        def crash(attempt):
            if attempt.order == "shuffled" and 33 in attempt.indices:
                return Outcome(crashed=True)
            return values(attempt)

        report = self.runner(crash).run(BATCH)
        self.assertEqual(set(report.forward) - set(report.shuffled), {33})
        self.assertEqual(report.quarantined, {33})
        for attempt in self.events:
            if isinstance(attempt, str):
                continue
            start = attempt.case_first - BATCH.case_first
            self.assertGreaterEqual(start, 0)
            self.assertEqual(len(attempt.indices), attempt.case_count)
            self.assertEqual(attempt.indices, attempt.permutation[start:start + attempt.case_count])

    def test_timing_crash_retries_whole_batch_only(self):
        report = self.runner(lambda a: Outcome(crashed=True, recovered=True)).run(
            replace(BATCH, kind="T"))
        self.assertEqual(report.matching, {})
        self.assertEqual(report.quarantined, set(range(31, 38)))
        self.assertEqual([a.case_count for a in self.events if not isinstance(a, str)], [7, 7])
        self.assertNotIn("reset", self.events)

    def test_risky_expected_fault_passes_with_reset_before_and_after(self):
        result = self.runner(lambda a: Outcome(cause=4)).run(
            replace(BATCH, kind="X", expect_cause=4, case_count=1))
        self.assertEqual(result.matching, {31: 4})
        self.assertEqual(result.quarantined, set())
        sequence = [getattr(item, "order", item) for item in self.events]
        expected = ["canary"]
        for order in ("forward", "shuffled"):
            expected.extend(["reset", "canary", order, "reset", "canary"])
        self.assertEqual(sequence, expected)

    def test_wrong_fault_is_no_data(self):
        report = self.runner(lambda a: Outcome(cause=5)).run(
            replace(BATCH, expect_cause=4, case_count=1))
        self.assertEqual(report.quarantined, {31})
        self.assertFalse(report.matching)

    def test_order_dependence_survives_isolation(self):
        def dirty(attempt):
            if attempt.order == "shuffled":
                return Outcome(tuple(b"*" if i == 34 else i.to_bytes(4, "big") for i in attempt.indices))
            return values(attempt)

        report = self.runner(dirty).run(BATCH)
        self.assertEqual(report.order_dependent, {34})
        self.assertNotIn(34, report.matching)
        self.assertEqual(report.isolated, {34: report.forward[34]})
        self.assertEqual(self.events[-4:-2], ["reset", "canary"])
        self.assertEqual(self.events[-2].indices, (34,))

    def test_clean_failure_retries_without_counting_crash(self):
        results = iter([False, True, True])
        runner = self.runner(lambda a: values(a) if next(results) else Outcome(clean=False))
        self.assertEqual(len(runner.run(BATCH).matching), 7)
        self.assertEqual(self.events[2:4], ["reset", "canary"])
        self.assertFalse(runner.crashes)
        with self.assertRaisesRegex(RuntimeError, "clean receipt"):
            self.runner(lambda a: Outcome(clean=False)).run(BATCH)

    def test_terminal_errors_are_not_retried(self):
        def stop():
            raise RuntimeError("power cycle")

        runner = self.runner(lambda a: Outcome(crashed=True))
        runner.reset = stop
        with self.assertRaisesRegex(RuntimeError, "power cycle"):
            runner.run(BATCH)
        self.assertEqual(len(self.events), 2)
        self.assertTrue(runner.stopped)

    def test_hanging_echo_case_through_session(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        journal = Journal(tmp.name, {"backend": "synthetic"})
        self.addCleanup(journal.close)
        cart = FakeCart("repeat", "lost_done")
        session = Session(cart, journal, lambda: cart, lambda c: True)

        def echo(attempt):
            # FakeCart echoes the entire buffer. Select the descriptor slice.
            inputs = bytes(attempt.permutation)
            cart.faults.discard("hang")
            if 3 in attempt.indices:
                cart.faults.add("hang")
            try:
                result = session.submit(attempt.batch.payload, inputs, inputs,
                                        case_first=attempt.case_first, case_count=attempt.case_count)
            except NoData:
                return Outcome(crashed=True, recovered=True)
            return Outcome(tuple(result.body[i:i + 1] for i in
                                 range(attempt.case_first, attempt.case_first + attempt.case_count)))

        runner = Runner(echo, lambda: True, lambda: self.fail("session already recovered"))
        report = runner.run(Batch(b"echo", bytes(range(5)), 5))
        self.assertEqual(report.matching, {i: bytes([i]) for i in (0, 1, 2, 4)})
        self.assertEqual(report.quarantined, {3})
        self.assertEqual(sum(runner.crashes.values()), cart.resets)
        self.assertEqual([item.seq for item in cart.executions], list(range(1, journal.seq + 1)))
        for item in cart.executions:
            bad = 3 in item.inputs[item.case_first:item.case_first + item.case_count]
            self.assertEqual((journal.root / str(item.seq) / "seal.json").exists(), not bad)

    def test_invalid_data_never_answers_a_case(self):
        with self.assertRaises(ValueError):
            Outcome(crashed=True, values=(b"x",))
        with self.assertRaises(ValueError):
            Outcome()
        with self.assertRaises(ValueError):
            self.runner(lambda a: Outcome((b"short",))).run(BATCH)
        with self.assertRaises(ValueError):
            self.runner().run(replace(BATCH, expect_cause=4, case_count=1))
        with self.assertRaises(ValueError):
            replace(BATCH, expect_cause=4)
        with self.assertRaises(ValueError):
            self.runner(interval=0)


if __name__ == "__main__":
    unittest.main()
