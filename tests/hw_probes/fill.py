"""Guarded DP fills in two pixel formats through both command sources.

Nintendo Online Manuals v5.2, n64man/gdp, gDPFillRectangle includes both
ends in fill mode. gDPSetScissor restricts horizontal clipping to 4-pixel
alignment. gDPSetFillColor permits unequal 16-bit halves. gDPFullSync
signals DP completion. header/rcp.htm lines 337–361, 419 and 451 define
the source, freeze and flush flags and MI.DP acknowledgement.
"""


def framebuffer(bits):
    per_word = 32 // bits
    color = (0xf801, 0x07c1) if bits == 16 else (0x12ab34ff,)
    # Inclusive rectangle intersected with a half-open scissor.
    x0, x1 = (4, 8) if bits == 16 else (0, 4)
    words = list(range(0x6000, 0x6000 + 32 // per_word))
    for y in (1, 2):
        for x in range(x0, x1):
            i, lane = divmod(y*8 + x, per_word)
            shift = bits * (per_word - 1 - lane)
            mask = ((1 << bits) - 1) << shift
            words[i] = (words[i] & ~mask) | (color[lane] << shift)
    return words


GROUP = (1125, 1170, [1] + [6, 16, 6, 32]*2 + [1, 1])
EXPECTED = {(1125, 0): 0x464c3031}
for bank in range(2):
    for fmt, size in enumerate((16, 32)):
        first = 1170 + 4*bank + 2*fmt
        status = (0, 2 | bank, 0, 32, bank, 0)
        EXPECTED.update({(first, i): w for i, w in enumerate(status)})
        EXPECTED.update({(first+1, i): w for i, w in enumerate(framebuffer(size))})
EXPECTED.update({(1178, 0): 4, (1179, 0): 0})
