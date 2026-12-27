"""Negative controls for the ephemeral Compare experiment."""
import unittest

from timer_order import ACK, CASES, FIRST, LAST, evaluate, variant


def event(step, pc, old, new, wait, count=0):
    return (f"TIMER step={step} pc=FFFFFFFF{pc} clocks=1 count=0 half=false compare=0 ip7={old} "
            f"next_count=0 next_half=true next_compare=0 next_ip7={new} count_wait={count} compare_wait={wait}\n")


def count_trace():
    trace = event(0, "A4000040", 0, 1, 0) + event(33, "A4000070", 1, 1, 0, 1)
    trace += event(34, "A4000074", 1, 0, 1)
    for i, pc in enumerate((0x2674, 0x2828, 0x294C, 0x2A70, 0x2B98, 0x2CBC)):
        step = 36 + 6*i
        trace += event(step, f"800C{pc:04X}", int(i > 0), int(i > 0), 0, 1)
        if i == 0:
            trace += event(step+1, "800C267C", 0, 1, 0)
        trace += event(step+2, f"800C{pc:04X}", 1, 1, 0, 1)
        trace += event(step+3, f"800C{pc+36:04X}", 1, 1, 0, 1)
    return trace


TRACE = count_trace() + event(80, "800C2CE4", 1, 0, 1)
LOG = ("RATTLEN64_PIPELINE enabled\nRunning Random...\nRunning MTC0/MFC0 COUNT hazards...\n"
       "Running S1...\nRunning S2...\nRunning S3...\n"
       "Finished in 0.04s. CP0-hazards: Failed 0 of 5 tests (100% success rate)\n"
       "NEMU64_DONE reason=emux_exit steps=100 final_pc=0xFFFFFFFF80000000\n")


class TimerOrder(unittest.TestCase):
    def test_patch_sites(self):
        data = bytearray(LAST + 8)
        for pos in (FIRST, LAST):
            data[pos:pos+4] = bytes.fromhex("40814800")
        original = bytes(data)
        self.assertEqual(variant(original, "original"), original)
        for key, pos in CASES.items():
            if pos is not None:
                self.assertEqual(variant(original, key), original[:pos] + ACK + original[pos+4:])
        data[LAST-1] = 1
        with self.assertRaises(ValueError):
            variant(data, "before")

    def test_trace_and_order(self):
        self.assertTrue(evaluate("cop0hazard_only", "after", LOG, TRACE)["matches_prediction"])
        for bad in ("", TRACE + TRACE, TRACE + "TIMER_TRACE truncated",
                    TRACE.replace("800C267C", "800C2678"), TRACE.replace("next_compare=0", "next_compare=2"),
                    TRACE.replace("next_ip7=0", "next_ip7=1"), TRACE.replace("step=80", "step=100"),
                    TRACE.replace("count_wait=1", "count_wait=0")):
            with self.assertRaises(ValueError):
                evaluate("cop0hazard_only", "after", LOG, bad)
        with self.assertRaises(ValueError):
            evaluate("count-last", "after", LOG, TRACE)
        with self.assertRaises(ValueError):
            evaluate("cop0hazard_only", "before", LOG, TRACE)

    def test_unexpected_guest_outcome(self):
        unchanged = "".join(TRACE.splitlines(keepends=True)[:-1])
        self.assertFalse(evaluate("cop0hazard_only", "original", LOG, unchanged)["matches_prediction"])
