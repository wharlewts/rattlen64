"""SI marker predictions for a neutral controller, no accessory.

SDK 5.2 rcp.h lines 823–852 describe SI_DRAM_ADDR [23:0] as R/W and
the SI_PIF_ADDR_*64B commands as W only. Immediate readback and survival
across warm entry are separate hypotheses. Only the latter depends on
what was run previously.
"""
IDLE_MARK = 0x00275480
DMA_MARK = 0x0027a9c0
CONTROL = (0x00271040, 0x0027b280)
IDLE = (0, 0)
IRQ = (0x1000, 2, *IDLE)
INFO = (0xff010300, 0x050002fe, 0, 0, 0x1122, 0x3344)
STATUS = ((1, 3), (0, 2, 4, 6, 8), (1, 4, 6, 9, 12))


def table(base):
    """Two lossless XORs in indices 2 and 5 expect a same-image warm primer."""
    if base == 1510:
        tag, mark, service = 0x53494d31, IDLE_MARK, IDLE * 4
    elif base == 1520:
        tag, mark, service = 0x53494431, DMA_MARK, IRQ * 2 + INFO
    else:
        raise ValueError("unknown SI marker")
    words = {
        base: (tag, 0, 0, 0, 0, 0),
        base + 1: IDLE + service,
        base + 2: (CONTROL[0], *IDLE, CONTROL[1], *IDLE, *IDLE, mark, *IDLE, mark, *IDLE),
    }
    group = (base, base + 1, [len(row) for row in words.values()])
    return group, {(cid, i): value for cid, row in words.items() for i, value in enumerate(row)}


def predicted(cid, i, word, fixture):
    if fixture not in (None, "pak", "sticky", "both"):
        raise ValueError("unknown SI fixture")
    if fixture in ("pak", "both") and (cid, i) == (1521, 11):
        return 0x050001fe
    if fixture in ("sticky", "both") and i in STATUS[cid % 10]:
        return word | 8
    return word


GROUP, EXPECTED = table(1510)
