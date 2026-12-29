"""Ordinary and delayed faults at EXL 0 and 1, with bounded recovery.

NEC VR4300 U10504EJ7V0UM00 §§6.3.6–7, Table 6-4, §§6.4.7–8, 6.4.10,
Figures 6-14 and 6-15, ERET p.434 and Table 19-1. Use the general offset
0x180 for a nested TLB miss per Table 6-4 and §6.4.8. Figure 6-15 labels
a general path 0x080, the XTLB offset. Identify all three by trampoline.

Preflight is completion or the first stopped ID, vector restoration error,
Status and EntryHi. The ten trials report entry count, then two triples
of vector offset OR Status[2:0], masked Cause (BD and ExcCode), EPC.
Only nested cases use the first triple for the outer SYSCALL. The
second describes the load fault. Final words are BadVAddr, Status after
ERET, destination, resumed case ID and an ERET fallthrough marker.

The first exception selects BD and EPC. If EXL is set, a second fault
changes ExcCode and BadVAddr but preserves the first BD and EPC. Inner
instructions deliberately use the opposite delay slot placement. On a
misdelivery the kernel stops before another trial. Subsequent zero
records do not describe executed instructions.
"""

GROUP = (1700, 1701, [4] + [12]*10)
STATUS = 0x34000000
CONTROL = (0x4E455331, 0, STATUS, 0x80000000)
EXPECTED = {(1700, i): w for i, w in enumerate(CONTROL)}
ADEL = 0xA0200002
MISS = 0x00400034
INVALID = 0x00601040
TARGETS = (ADEL, MISS, MISS, INVALID, ADEL, ADEL, MISS, MISS, INVALID, INVALID)
# Indexed by (nested, delay on first fault). Use the linked branch PC
# for each delay slot and the instruction PC for ordinary faults.
EPCS = ((0x80000AB4, 0x80000AA4), (0x80000A88, 0x80000A78))


def trial(cid, target):
    nested = cid >= 1705
    delay = cid in (1701, 1703, 1704, 1706, 1708, 1710)
    epc = EPCS[nested][delay]
    bd = int(delay) << 31
    outer = (0x182, bd | 32, epc) if nested else (0, 0, 0)
    vector = 0 if target == MISS and not nested else 0x180
    code = 4 if target == ADEL else 2
    return (1 + int(nested), *outer, vector | 2, bd | (code << 2), epc,
            target, STATUS, 0x5ABE, cid, 0)


EXPECTED.update({(cid, i): word for cid, target in enumerate(TARGETS, 1701)
                 for i, word in enumerate(trial(cid, target))})
