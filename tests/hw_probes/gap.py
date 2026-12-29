"""SP mask visibility. Gap lengths count instructions, timing is UNPINNED.

IDs 1180..1187 index GAPS. Each ID tests NOP then ALU slots, in each
case placing the SW at line offsets 8 then 28. Even rows execute after
I-cache invalidation and odd rows repeat the identical subroutine.
Bit 0 is SP pending after the early Cause sample, bits 1..6 are MI mask,
bits 9, 10, 11 are IP2 before, immediately after the gap and after readback.
The model predicts immediate IP2 deassertion. Use discovery on hardware.
"""
GAPS = (0, 1, 2, 3, 4, 8, 16, 32)
GROUP = (1188, 1180, [1] + [8] * len(GAPS))
EXPECTED = {(1188, 0): 0x47415031}
EXPECTED.update({(cid, index): 0x201 for cid in range(1180, 1188) for index in range(8)})


def pcs(cid, index):
    """Return the virtual addresses of the mask SW and early MFC0."""
    if not 1180 <= cid <= 1187 or not 0 <= index < 8:
        raise ValueError("unknown gap trial")
    trial = (cid - 1180) * 4 + index // 2
    store = 0x80001100 + trial * 320 + (92 if index & 2 else 72)
    return store, store + 4 * (1 + GAPS[cid - 1180])
