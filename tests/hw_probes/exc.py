"""NEC VR4300 manual U10504EJ7V0UM00 §§6.3.2, 6.3.5–7,
6.4.2, 6.4.7–8, 6.4.10, 6.4.18, TLBWI, ERET.

The interrupt EPC predicate tests the inclusive 129 NOP window starting
after the Status write. For synchronous faults it requires the linked PC
of the instruction or its branch for a delay-slot fault. The handler saves
only first-entry state. Reentry increments count and forces IE off.
"""
GROUP = (1200, 1201, [3] + [12]*10)
EXPECTED = {(1200, 0): 0x45583031, (1200, 1): 0, (1200, 2): 0}


def irq(mi, im, ie):
    enabled = int(mi and im and ie)
    status = (im << 10) | ie
    pending = 1 - enabled
    return [enabled, enabled, enabled << 10, (status | 2) if enabled else 0,
            enabled, 0, enabled, status, pending, mi, (mi & pending) << 10, 0x5ABE]


def fault(code, bad=0, delay=False, refill=False):
    cause = (code << 2) | (delay << 31)
    return [1, 2 if refill else 1, cause, 2, 1, bad, 0, 0, 0, 0, 0,
            0xCAFE if refill else 0x5ABE]


TRIALS = (
    irq(1, 1, 1), irq(0, 1, 1), irq(1, 0, 1), irq(1, 1, 0),
    fault(4, 0xA0200002), fault(4, 0xA0200002, delay=True),
    fault(8), fault(8, delay=True),
    fault(2, 0x00400000, refill=True), fault(2, 0x00400000),
)
EXPECTED.update({(cid, i): w for cid, row in enumerate(TRIALS, 1201)
                 for i, w in enumerate(row)})
