"""Expected cold emulator observations for the SP mask to Cause.IP2 sweep."""
GAPS = (0, 1, 2, 3, 4, 8, 16, 32)
# Idle source and IP2, enabled mask, then the four original SP observations.
# Mask readback and late IP2, IP2 on re-enable, source and IP2 after ACK,
# and the final cleared mask. Timing on other systems remains UNPINNED.
WORDS = (0, 0, 1, 1, 0x400, 0, 1, 0, 0, 0x400, 0, 0, 0)
GROUP = (1120, 1100, [1] + [len(WORDS)] * len(GAPS))
EXPECTED = {(1120, 0): 0x49503031}
EXPECTED.update({(cid, i): value for cid in range(1100, 1100+len(GAPS))
                 for i, value in enumerate(WORDS)})
