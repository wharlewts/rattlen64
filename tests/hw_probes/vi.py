"""Emulator-only VI and DP word oracle. No timing or arbitration claims."""

WORDS = {
    1086: (0x56493031,),
    1040: (0x320c, 0x240000, 320),          # blank, origin A
    1041: (0x320e, 0x240000, 320),          # active, origin A
    1042: (0x1357, 0x2468, 0x1357, 0x2468),  # uncached then cached A/B
    1043: (0x340010, 0x1357, 0x2468),       # active, origin B, uncached A/B
    1044: (0x320c, 0x240000, 320),          # blank again
    1045: (0x369a, 0x48cd, 0x1357, 0x2468),  # uncached writes, old cached words
    1046: (0x369a, 0x48cd),                 # invalidation forces refill
    1047: (0, 0, 0),                        # saved VI triplet XOR readback
    1048: (2,),                              # DP freeze set
    1049: (0,),                              # DP freeze clear
}
GROUP = (1086, 1040, [len(values) for values in WORDS.values()])
EXPECTED = {(cid, i): word for cid, values in WORDS.items() for i, word in enumerate(values)}
