"""Independent cached CPU, backing memory and SP expectations for next_join."""
BASE = 0x80000690
TRIGGERS = (0x118, 0x1AC, 0x23C, 0x2D0, 0x368, 0x40C, 0x46C, 0x4E0, 0x578, 0x624)
STRIDE = 0x5F8
GROUP = (1088, 1060, [1] + [6] * 20)
EXPECTED = {(1088, 0): 0x4A4F494E}


def cases(old):
    dirty, first, second, guard = 0x89ABCDEF, 0x55667788, 0x99AABBCC, 0x7777
    return (
        (dirty, old, old, dirty, dirty),                 # SP read before and after WB
        (old, old, first, first, first),                 # stale clean hit
        (dirty, first, guard, dirty, guard),             # dirty conflict
        (old, first, second, old, dirty),                # DMA into same line
        (dirty, first, first, first, second),            # discard dirty line
        (old, dirty, old, dirty, first),                 # hit miss vs index WB
        (old, 0xEF000000 | (old & 0xFFFFFF), 0xCDEF,
         (old & 0xFFFF0000) | 0x89AB, 0xCDEF7777),      # SB, SH, SWL, SWR
        (guard, first, second, old, guard),              # bracket transfer
        (guard, first, dirty, first, second),            # adjacent line survives
        (dirty, dirty, guard, first, second),            # clean conflict, other bank
    )


for bank, initial in enumerate((0x13579BDF, 0x2468ACE0)):
    for case, data in enumerate(cases(initial)):
        pc = BASE + bank * STRIDE + TRIGGERS[case]
        for i, value in enumerate((*data, pc)):
            EXPECTED[1060 + bank*10 + case, i] = value
