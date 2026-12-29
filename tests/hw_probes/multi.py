"""Concurrent SP and DP pending state with IE and IM2 enabled.

Nintendo SDK 5.2 rcp.h lines 198–264, 337–361 and 419–480.
NEC VR4300 U10504EJ7V0UM00 sections 6.3.5–7, 6.4.2, 6.4.18 and ERET.
A level remaining at ERET should cause a second delivery. Reasserting
and clearing SP within EXL should leave no extra delivery. The model
windows cover 129 NOPs per entry plus a final 129-NOP guard. Latency
and whether a 16-NOP gap suffices for IP2 settling remain UNPINNED.
"""

GROUP = (1600, 1601, [3] + [24]*5)
SP, DP = 1, 32
BOTH = SP | DP
IP2 = 1 << 10
EXPECTED = {(1600, 0): 0x4D554C31, (1600, 1): 0, (1600, 2): 0x34000000}


def trial(cid):
    # Setup, total entries, first handler (Cause, Status, EPC window, MI).
    first = [0, BOTH, BOTH, IP2, 1 + int(cid >= 1604), IP2, IP2 | 3, 1, BOTH]
    # MI and IP2 after each acknowledgement, reassertion and final clear.
    remaining = SP if cid == 1602 else DP
    cleared = DP if cid == 1605 else 0
    repeat = SP if cid in (1603, 1604) else cleared
    exit_bits = 0 if cid == 1603 else repeat
    states = (remaining, cleared, repeat, exit_bits)
    samples = [x for state in states for x in (state, IP2 if state else 0)]
    second = [IP2, IP2 | 3, 1, exit_bits] if exit_bits else [0]*4
    return first + samples + second + [IP2 | 1, 0, 0]


EXPECTED.update({(cid, i): w for cid in range(1601, 1606)
                 for i, w in enumerate(trial(cid))})
