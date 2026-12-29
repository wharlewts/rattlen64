"""Aligned PI cart-to-RDRAM transfers in the base and expansion regions."""
SENTINEL = (0xCAFEBABE, 0x1337C0DE, 0x0BADF00D, 0xFACEB00C)
GROUP = (1123, 1150, [1] + [2, 4, 2, 8, 2]*2)
EXPECTED = {(1123, 0): 0x50493031}
for first, seed in ((1150, 0x4100), (1155, 0x6200)):
    rows = (
        (0, 0),                                  # PI idle, no MI.PI
        tuple(seed+i for i in range(2, 6)),        # initial destination
        (0, 0x10),                               # completed, interrupt pending
        (seed, seed+1, *SENTINEL, seed+6, seed+7),
        (0, 0),                                  # acknowledged, still idle
    )
    for cid, words in enumerate(rows, first):
        EXPECTED.update({(cid, i): word for i, word in enumerate(words)})
