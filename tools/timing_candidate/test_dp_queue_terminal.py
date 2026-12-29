"""Check the arithmetic behind the single remaining sync command contract."""
import unittest

from test_dp_queue_bits import admit,decode,prefixes


def projected_tick(depth,word,age,phase,op):
    """One eligible terminal transfer in the absence of a service edge."""
    next_age = age + 1 if depth else 0
    if depth == 26:
        return word,depth,next_age,phase,0
    phase += 1
    if phase < 2:
        return word,depth,next_age,phase,0
    bits,count = admit(word,depth,depth,op,0)
    return bits,count,next_age,0,8


class QueueTerminal(unittest.TestCase):
    def test_ready_path(self):
        cases = 0
        for d in range(27):
            for old in prefixes(d):
                for op in (39,41):
                    for age in range(41 if d else 1):
                        for phase in (0,1):
                            word,size,after,divider,advance = projected_tick(d,old,age,phase,op)
                            self.assertEqual(after,age+int(d>0))
                            if d==26 or phase==0:
                                self.assertEqual((word,size,advance),(old,d,0))
                                self.assertEqual(divider,phase if d==26 else 1)
                            else:
                                self.assertEqual((size,divider,advance),(d+1,0,8))
                                self.assertEqual(decode(word,size),decode(old,d)+[int(op==41)])
                            cases += 1
        self.assertEqual(cases,73640)

    def test_terminal_overlay(self):
        from test_dp_queue_opcode import check_overlay
        check_overlay("dp_queue_terminal",5,{"n64/src/rdp_ops.rt","n64/specs/Lib.antt"})
