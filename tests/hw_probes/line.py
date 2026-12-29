"""VI comparator and acknowledgement under non-interlaced NTSC.

Nintendo Online Manuals 5.2, header/rcp.htm lines 448–451, 520–544.
VI_V_INTR selects a half-line, CURRENT reports the live position,
and any write acknowledges the interrupt. Bit zero is excluded from
position samples. The 262144-poll limit is a timeout, not a timing bound.
Stage 1 refuses to seed sync on active video. Stages 2–3 wait for MI.VI
clear and position 64. Stages 4–6 and 7–9 wait for MI.VI, two further
scanlines and acknowledgement. A timeout invalidates the whole run.
"""


def match(target):
    return (target, 0, 8, target, target+4, 8, 0, target+4)


WORDS = {
    1260: (0x4c4e3031,),
    1261: (1022, 0),
    1262: match(80),
    1263: match(160),
    1264: (0, 0, 0, 0),
}
GROUP = (1260, 1261, [len(words) for words in WORDS.values()])
EXPECTED = {(cid, i): value for cid, words in WORDS.items() for i, value in enumerate(words)}
