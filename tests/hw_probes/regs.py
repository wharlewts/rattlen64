"""Halted SP_STATUS signal controls for the paired emulator runner.

SDK header rcp.h revision 1.21, online manual 5.2, allman52/header/rcp.htm
lines 198–199 (register), 219–245 (commands), 248–264 (read fields).
The 5.1 N64OnlineManuals51/header/rcp.htm has the same definitions.
https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm

No test sends both commands for one bit at once. No latency is assumed.
"""

HALTED = 1
ALL = HALTED | (255 << 7)
WORDS = {1121: (0x52454731, HALTED, 0)}
for i in range(8):
    flag = 1 << (7+i)
    one = HALTED | flag
    others = ALL ^ flag
    WORDS[1130+i] = (one, one, HALTED, HALTED, ALL, others, others, HALTED)
# Leave single-step and interrupt-on-break enabled during the mixed writes.
CONTROL = HALTED | (1 << 5) | (1 << 6)
WORDS[1138] = tuple(CONTROL | (bits << 7) for bits in (0, 255, 0xaa, 0x55))
WORDS[1139] = (CONTROL | (0x55 << 7), CONTROL, HALTED, 0)
GROUP = (1121, 1130, [len(words) for words in WORDS.values()])
EXPECTED = {(cid, i): word for cid, words in WORDS.items() for i, word in enumerate(words)}
