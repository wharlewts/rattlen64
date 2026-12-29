"""Model predictions for five individually latched MI sources.

NEC U10504EJ7V0UM00 §§6.3.5–7, 6.4.2, 6.4.18 and ERET.
Nintendo SDK v5.2 allman52/header/rcp.htm MI, PI, DP, AI, VI registers.
The VI CURRENT sample is the first masked half-line after observing
MI.VI. Timing and its value on other consoles remain UNPINNED.
"""
GROUP = (1280, 1281, [3] + [24]*5)
EXPECTED = {(1280, 0): 0x49525131, (1280, 1): 0, (1280, 2): 0x34000000}
SOURCES = ((16, 0xCAFEBABE), (32, 0x00250008), (4, 0), (8, 64), (8, 320))


def trial(src, sample):
    # Three negative controls combine entry count << 16 and Status.
    masked = (0x401, 0, 0x001, 0x400, 0x400, 0x400)
    handler = (1, 0x400, 0x403, 1, src, src)
    return (0, src, sample, 0, *masked, src, src, *handler, 0x401, 0, 0, src, 0, 0x34000000)


EXPECTED.update({(cid, i): w for cid, source in enumerate(SOURCES, 1281)
                 for i, w in enumerate(trial(*source))})
