"""DP FLUSH observation for guarded, sync-only RDRAM commands.

SDK 5.2 rcp.h lines 310–361, 419, 451 define DPC and MI fields.
gDPPipeSync and gDPFullSync supply synchronization and IRQ semantics.
No prediction about physical flush timing follows from those definitions.
The current model consumes the entire list on DPC_END. It therefore
predicts idle and a pending DP IRQ even at the first observation.
"""

COMPLETE = 0x464c5331
BUSY = 0x160
END = 0x002e4000
SYNC_FULL = 0xe9000000
RECOVERY = (32, 0, 0x002e4108, 0)
GUARDS = (0x1357, 0x2468, SYNC_FULL, SYNC_FULL, 0x369c)


def trial(active):
    flag = 4 if active else 0
    return (0, 0, flag, 1, 32, flag, END, 32, 0, END, 32, 0, END, 32, 0, *RECOVERY, *GUARDS)


GROUP = (1750, 1751, [1, 24, 24, 24])
EXPECTED = {(1750, 0): COMPLETE}
for cid in range(1751, 1754):
    EXPECTED.update({(cid, i): word for i, word in enumerate(trial(cid == 1752))})


def diagnose(words):
    """Separate an active-window observation from idle or incomplete controls."""
    stage = words[1750, 0]
    if stage != COMPLETE:
        return dict(stage=stage, recovered=False, controls=False, bracketed=False)
    records = [tuple(words[cid, i] for i in range(24)) for cid in (1751, 1752, 1753)]
    before, active, after = records
    recovered = all(row[0] == row[14] == 0 and row[11:13] == (0, END)
                    and row[15:] == RECOVERY + GUARDS for row in records)
    controls = recovered and all(
        not (row[1] & 7 or row[2] & 7) and row[5:14] == (0, END, 32) * 3
        for row in (before, after))
    # No TMEM commands. Require DMA, command or pipe activity on both
    # sides of SET_FLUSH, with the latch high through the held sample.
    bracketed = bool(controls and active[1] & BUSY and active[2] & BUSY
                     and active[1] & 7 == 0 and active[2] & 7 == 4
                     and active[5] & 7 == 4 and active[8] & 7 == 0)
    return dict(stage=stage, recovered=recovered, controls=controls, bracketed=bracketed,
                held=active[5:8], released=active[8:11], idle=active[11:14])
