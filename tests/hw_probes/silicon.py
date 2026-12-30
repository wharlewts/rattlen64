"""Physical-N64-confirmed expectations for next_silicon (Case IDs 4499, 4400-4401, 4403-4413).

All 101 words were verified 6/6 on physical N64 silicon across paired normal
and silent warm captures (see docs/validation/multi-emu-silicon-tiebreak.md):
- 4499 (1):  Preflight magic 0x53493031 ("SI01")
- 4400 (10): SC/SCD with LLBit==0 (AdES, TLBS Refill, TLBMod) + LL+SC rt preservation
- 4401 (8):  CPU branch-in-delay-slot exception EPC - base == 0x4
- 4402 (0):  Reserved/omitted (open non-canonical 32-bit DIV hardware quirk)
- 4403 (8):  RSP branch-in-delay-slot (J+BEQ, J+JAL, J+JALR)
- 4404 (4):  RSP MTC0(0x12345678) -> MFC0 read-only c5, c6, c10, c13 (all 0)
- 4405 (6):  RSP unallocated SPECIAL functs (0x01,0x05,0x0A,0x10,0x18,0x3F) -> SRLV rd,rs,rs
- 4406 (8):  SI DMA RD64B at 0x1FC0_07C4 (PIF RAM) and 0x1FC0_07B0 (locked-out PIF ROM -> 0)
- 4407 (6):  PI_RD_LEN (len=0,1,7) 8-byte-aligned PI_DRAM_ADDR and 2-byte-aligned PI_CART_ADDR
- 4408 (8):  BC1F/T/FL/TL preserving FCSR.Cause
- 4409 (12): Dual-cause O|I trap handler suppressing disabled sticky flags
- 4410 (12): SUB.S exp=10, FS=1 exact cancellation with EN=0/U/I
- 4411 (4):  Config ($16) 4-bit EP writable mask with BE=1, K0=3
- 4412 (6):  KX=0 bit-31=0 non-zero upper bits raising TLBL Refill
- 4413 (8):  BLTZAL/BGEZALL/BLTZALL/BGEZAL $ra & LWL/LWR/LDL/LDR BadVAddr
"""

WORDS = {
    4499: [0x53493031],
    4400: [
        0x01010114, 0x55667788,
        0x01010114, 0xAABBCCDD,
        0x0001020C, 0xCAFEBABE,
        0x00010104, 0x13572468,
        0x00010114, 0x99887766,
    ],
    4401: [
        0x01110020, 0x00000004,
        0x01110020, 0x00000004,
        0x01110030, 0x00000004,
        0x01110010, 0x00000004,
    ],
    4402: [],
    4403: [
        0x00000000, 0x00003333,
        0x00000002, 0x000000BC, 0x00000000,
        0x00000002, 0x00000140, 0x00000000,
    ],
    4404: [
        0x00000000, 0x00000000, 0x00000000, 0x00000000,
    ],
    4405: [
        0x043B2A19, 0x043B2A19, 0x043B2A19,
        0x043B2A19, 0x043B2A19, 0x043B2A19,
    ],
    4406: [
        0xAA000000, 0xAA000001, 0xAA00000E, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x00000000,
    ],
    4407: [
        0x00245108, 0x13E00002,
        0x00245108, 0x13E00002,
        0x00245108, 0x13E00008,
    ],
    4408: [
        0x0101F07C, 0x0181F07C, 0x0101F07C, 0x0181F07C,
        0x0101F07C, 0x0181F07C, 0x0101F07C, 0x0181F07C,
    ],
    4409: [
        0x01005200, 0x01005080,
        0x01005200, 0x01005080,
        0x01005200, 0x01005080,
        0x01005200, 0x01005080,
        0x01005200, 0x01005080,
        0x01005240, 0x010050C0,
    ],
    4410: [
        0x00800000, 0x0100300E,
        0x00800000, 0x01000102,
        0x00800000, 0x01000082,
        0x80800000, 0x0100300F,
        0x80800000, 0x01000103,
        0x80800000, 0x01000083,
    ],
    4411: [
        0x7006E463, 0x7F06E46B, 0x7C06E463, 0x7006E463,
    ],
    4412: [
        0x00010208, 0x00249000,
        0x00010208, 0x00000000,
        0x00010208, 0x00000000,
    ],
    4413: [
        0x00010008, 0x00030008, 0x00000008, 0x00030008,
        0x00400003, 0x00400003, 0x00400003, 0x00400003,
    ],
}

GROUP = (4499, 4400, [len(v) for v in WORDS.values()])
EXPECTED = {(cid, i): w for cid, ws in WORDS.items() for i, w in enumerate(ws)}
CHECKPOINTS = (51,)
