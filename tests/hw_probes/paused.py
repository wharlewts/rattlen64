"""AI submissions with CONTROL=0. Register timing UNPINNED.

SDK 5.2 rcp.h lines 609–658 define fields. Predictions here reflect the
prior disabled model. It gates consumption, allows nonzero submissions,
accepts masked zero at all depths, and raises MI.AI for first start and
promotion. No playback claims. Count priming writes separately from
observed occupancy. All audio storage and maximum transfer guards are zero.

2400 records completion magic, initial STATUS, initial MI.AI after ACK,
then final STATUS. Each wait has a 1,048,576-poll budget. On timeout
magic becomes the wait ordinal (1 idle at entry, then FULL and BUSY
clear per trial), CONTROL stays untouched on abort and unused words
remain all ones. CONTROL is disabled only with BUSY and both FULL bits
clear. A bounded drain follows every enable.

2401–06, 2407–12 and 2413–18 prime zero, one and two 256-byte buffers
respectively. Submit lengths 0, 1, 7, 8, 16 and 64. Rows are separate
STATUS, LEN and MI_INTR reads packed into one word, in this order.

0 after priming, before ACK
1 immediately after candidate write
2 after 8192 loop iterations, still disabled
3 after ACK and enable
4 after ACK at first FULL clear
5 after ACK at first idle, also recording MI.AI after a final ACK

Alternative signatures to check in discovery. MI.AI on rows 1–2 of
2401–03 would show disabled zero starts. FULL on 2407–09 with row 4
IRQ and BUSY clear supports a queued zero. An IRQ first seen at row 3
suggests deferred start. Compare LEN on 2404–06 across rows 1–3 to
distinguish an initial eight-byte decrement from progress after enable.
A decline by row 2 would contradict a frozen length during the wait.
"""
from ai import BUSY, FULL, IRQ

GROUP = (2400, 2401, [4] + [6]*18)
LENGTHS = (0, 1, 7, 8, 16, 64)
CONTROL = (0x50415531, 0, 0, 0)


def unpack(word):
    return dict(busy=bool(word & BUSY), full=word & FULL, irq=bool(word & IRQ),
                length=(word >> 3) & 0x3ffff, irq_after_ack=bool(word & 2))


def snapshots(depth, raw):
    length = raw & ~7
    head = BUSY | (256 << 3)
    new = BUSY | (length << 3) if length else 0
    primed = (0, head | IRQ, head | FULL | IRQ)[depth]
    pending = depth > 0
    current = head if depth else new
    enabled = current | FULL if pending else current
    written = enabled | IRQ if depth == 0 else enabled
    promoted = new | IRQ if pending else current
    return primed, written, written, enabled, promoted, 0


EXPECTED = {(2400, i): word for i, word in enumerate(CONTROL)}
EXPECTED.update({(2401 + depth*6 + j, i): word for depth in range(3)
                 for j, raw in enumerate(LENGTHS)
                 for i, word in enumerate(snapshots(depth, raw))})
