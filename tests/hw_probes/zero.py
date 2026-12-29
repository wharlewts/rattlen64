"""AI_LEN writes at three queue depths. Timing UNPINNED.

SDK 5.2 rcp.h lines 609–658 define register fields. These postconditions
are hypotheses. Use register-only evidence, without inferring playback.
2250 holds completion magic, initial STATUS, initial MI.AI after ACK and
final STATUS. On timeout the magic is replaced by a 1-based wait index
(initial idle, then FULL and BUSY clear per trial). DMA is disabled and
AI acknowledged on exit. Unreached fields remain all ones.

2251–60 start empty, 2261–70 have one 256-byte buffer and 2271–80 have
two. Each panel submits lengths 0 through 8 then 16 in bytes. Read
STATUS, LEN, MI_INTR separately before submission, immediately after,
on first FULL clear and on first idle after that. ACK before measurement,
after submission readback, after FULL clear readback and after idle.
All sample data are silence. A 1,048,576-poll limit bounds each wait.
"""
from ai import BUSY, FULL, IRQ

GROUP = (2250, 2251, [4]*31)
LENGTHS = (*range(9), 16)
CONTROL = (0x5A455231, 0, 0, 0)


def unpack(word):
    return dict(busy=bool(word & BUSY), full=word & FULL, irq=bool(word & IRQ),
                length_capped_at_32=(word >> 3) & 63, irq_after_ack=bool(word & 2))


def snapshots(depth, raw):
    # Hypothesis: effective zero alters only a pending slot in a full queue.
    # Its promotion raises MI.AI but leaves the engine idle.
    size = raw & ~7
    start = BUSY | (32 << 3)
    small = BUSY | (size << 3) if size else 0
    if depth == 0:
        return 0, small | IRQ if size else 0, small, 0
    if depth == 1:
        return start, start | FULL if size else start, small | IRQ if size else start, 0
    return start | FULL, start | FULL, small | IRQ, 0


EXPECTED = {(2250, i): word for i, word in enumerate(CONTROL)}
EXPECTED.update({(2251 + depth*10 + j, i): word for depth in range(3)
                 for j, raw in enumerate(LENGTHS)
                 for i, word in enumerate(snapshots(depth, raw))})
