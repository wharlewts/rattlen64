"""Physical-N64-confirmed Wave 2 expectations for next_silicon2 (Case IDs 4599, 4500-4511).

All 72 words were verified 6/6 on physical N64 silicon across paired normal
and silent warm captures (see docs/validation/wave2-silicon-tiebreak.md).
Each contiguous Case ID maps from the raw 87-word Wave 2 tie-breaker
(`next_tiebreak2`, excluding open hardware discoveries `4502` and `4511`):
- 4599 (1)  <- tb2 4599: Preflight magic 0x53493032 ("SI02")
- 4500 (4)  <- tb2 4500: RSP BREAK with INT_ON_BREAK=1 when BROKE=0 and BROKE=1 (MI_INTR_SP=1)
- 4501 (6)  <- tb2 4501: RSP SINGLE_STEP across taken J 0x040 & JALR 0x040 delay slots
- 4502 (4)  <- tb2 4503: TLB large PageMask (16KB/64KB) unaligned low PFN data reads
- 4503 (5)  <- tb2 4504: TLB OOB Index=0x25 readback & TLBWI preserves slot 5, Wired=33/48 TLBWR->TLBP miss
- 4504 (6)  <- tb2 4505: Invalid COP0 sub-ops (rs=3, 7, RFE) in User/Sup (CU0=0) -> CpU(11)
- 4505 (8)  <- tb2 4506: Uncached SWL/SWR/SDL/SDR to SP DMEM 0xA400_0840 (incl. swl +1 0x44556677)
- 4506 (4)  <- tb2 4507: Cart ROM 0xB000_0000 LL->SC/SC/LL->SCD/SCD rt updates (1, 0, 1, 0)
- 4507 (6)  <- tb2 4508: DPC_STATUS simultaneous CLR+SET (0x03, 0x0C, 0x30) masked & 0x07
- 4508 (8)  <- tb2 4509: PI_RD_LEN unaligned PI_DRAM_ADDR & 2 KiB row crossing -> 0x13E0_xxxx
- 4509 (4)  <- tb2 4510: AI_STATUS (& 0xC3100001) + VI_CTRL bit-16 dedither & 0x0001FFFC mask
- 4510 (6)  <- tb2 4512: MI_MODE repeat count without SET_REPEAT & 0x0180/0x0600/0x3000 NO-OP
- 4511 (10) <- tb2 4513: Unaligned CACHE (AdEL), Status.ERL=1 KUSEG direct, Config.K0=2 uncached,
                         User CU0=0 CACHE (CpU=11), User 32-bit DMFC0 (RI=10)
"""

WORDS = {
    4599: [0x53493032],
    4500: [
        0x00000043, 0x00000001, 0x00000043, 0x00000001,
    ],
    4501: [
        0x00000004, 0x00000040, 0x00001111, 0x0000600D,
        0x00000040, 0x000C0044,
    ],
    4502: [
        0xAA000000, 0xAA001111, 0xBB005555, 0xBB001111,
    ],
    4503: [
        0x00000025, 0x10500055, 0x00010021, 0x00000001, 0x00000001,
    ],
    4504: [
        0x0001010B, 0x0001010B, 0x0001010B,
        0x0001010B, 0x0001010B, 0x0001010B,
    ],
    4505: [
        0x44556677, 0xA4A5A6A7, 0x88000000, 0xA4A5A6A7,
        0x00112233, 0x44556677, 0x44556677, 0x88000000,
    ],
    4506: [
        0x00000001, 0x00000000, 0x00000001, 0x00000000,
    ],
    4507: [
        0x00000000, 0x00000000, 0x00000000,
        0x00000001, 0x00000002, 0x00000004,
    ],
    4508: [
        0x00220108, 0x13E00146, 0x00220108, 0x13E00184,
        0x002207F8, 0x13E01002, 0x00220808, 0x13E0104A,
    ],
    4509: [
        0x01100000, 0x03100000, 0x00010000, 0x0001FFFC,
    ],
    4510: [
        0x000000AA, 0x00000000, 0x000000AA,
        0x00000000, 0x00000100, 0x00000200,
    ],
    4511: [
        0x00010104, 0x11110001, 0x00010104, 0x11110002,
        0x00000000, 0xCAFE1234, 0xBB000002, 0xCC000002,
        0x0001010B, 0x0001010A,
    ],
}

GROUP = (4599, 4500, [len(v) for v in WORDS.values()])
EXPECTED = {(cid, i): w for cid, ws in WORDS.items() for i, w in enumerate(ws)}
CHECKPOINTS = (38,)
