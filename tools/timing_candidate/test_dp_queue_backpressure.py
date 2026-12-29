"""Backpressure projection at the full retirement boundary."""
import unittest
from test_dp_queue_opcode import check_overlay


class FullQueue(unittest.TestCase):
    def test_overlay(self):
        check_overlay("dp_queue_backpressure",4,{"n64/src/rdp_ops.rt"})

    def test_slot_reuse(self):
        differences = set()
        for phase in range(256):
            for batch in (1,2):
                def issue(observed):
                    if observed + batch > 26:
                        return (25,phase,0)
                    charged = (phase + 1) % 256
                    if charged < batch * 2:
                        return (25,charged,0)
                    return (25+batch,0,8*batch)
                correct = issue(26)
                reused = issue(25)
                self.assertEqual(correct,(25,phase,0))
                if correct != reused:
                    differences.add((phase,batch))
        # Even a non-issuing tick must not charge the divider prematurely.
        self.assertEqual(differences,{(phase,1) for phase in range(256)})
