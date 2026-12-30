"""VR4300i COP0/TLB & Trap expectations for next_tlbext (Case IDs 4299, 4200-4209).

NEC VR4300, VR4305, VR4310 User's Manual (U10504EJ7V0UMJ1) Ch. 5, 6, 16:
- 4299: Preflight magic 0x544C4232 ("TLB2")
- 4200: PageMask variable page sizes (4K, 16K, 64K, 256K, 1M, 4M, 16M) even & odd pages
- 4201: Global bit G = EntryLo0.G & EntryLo1.G, ASID match & mismatch (TLBL Refill)
- 4202: Dirty D=0 store -> TLB Modified (ExcCode=1) ordinary & BD, BadVAddr/Context/XContext/EntryHi
- 4203: TLB Invalid on Store (ExcCode=3, general) vs TLB Refill on Store (ExcCode=3, refill)
- 4204: TLBP hit/mask/miss and TLBR readback masking of PageMask, EntryHi, EntryLo0, EntryLo1
- 4205: Register traps TAKEN (TEQ, TNE, TLT, TLTU(BD), TGE, TGEU(BD)) -> ExcCode=13
- 4206: Register traps NOT TAKEN (32-bit) + 64-bit register trap comparisons
- 4207: Immediate traps TAKEN (TEQI, TNEI, TLTI, TLTIU(BD), TGEI, TGEIU(BD)) -> ExcCode=13
- 4208: Immediate traps NOT TAKEN (including sign-extended -1 on TGEIU)
- 4209: Odd-vs-even V split, TLBWR with Wired=31, full TLB + vector teardown check
"""

WORDS = {
    4299: [0x544C4232],
    4200: [
        0x4B000001, 0x4B000002,
        0x16B00001, 0x16B00002,
        0x64B00001, 0x64B00002,
        0x25600001, 0x25600002,
        0x10000001, 0x10000002,
        0x40000001, 0x40000002,
        0x16000001, 0x16000002,
    ],
    4201: [
        0xA1100001, 0x00000001,
        0xA1100001, 0x00000001,
        0x01020008, 0x80000000,
        0x80000000, 0x00000000,
        0x80000000, 0x00000000,
    ],
    4202: [
        0x00000001, 0x00000001, 0x00000004, 0x00000001,
        0x10020008, 0x00080100, 0x00080100, 0x10020033,
        0x55AA1234,
        0x00010110, 0x80000004,
        0xDEADBEEF,
    ],
    4203: [
        0x00000001, 0x00000001, 0x0000000C, 0x10030004, 0x10030044,
        0x00000001, 0x00000002, 0x0000000C, 0x10040004, 0x10040044,
    ],
    4204: [
        0x00000005, 0x00000005, 0x80000000,
        0x0001E000, 0x123400AA, 0x03FFFFFE, 0x03FFFFFE,
        0x00000005, 0x00000000, 0x123400AA, 0x00009017, 0x00009057,
    ],
    4205: [
        0x00010110, 0x00000034,
        0x00010110, 0x00000034,
        0x00010110, 0x00000034,
        0x00010110, 0x80000034,
        0x00010110, 0x00000034,
        0x00010110, 0x80000034,
    ],
    4206: [
        0x00000001, 0x00000001, 0x00000001, 0x00000001, 0x00000001, 0x00000001,
        0x00000001, 0x00010034, 0x00010034, 0x00010034, 0x00010034, 0x00000001,
    ],
    4207: [
        0x00010110, 0x00000034,
        0x00010110, 0x00000034,
        0x00010110, 0x00000034,
        0x00010110, 0x80000034,
        0x00010110, 0x00000034,
        0x00010110, 0x80000034,
    ],
    4208: [
        0x00000001, 0x00000001, 0x00000001, 0x00000001, 0x00000001, 0x00000001,
    ],
    4209: [
        0xE0E01111, 0x00000001, 0x00000001, 0x00000008,
        0x0000001F, 0x55315531, 0x00009157,
        0x80000000, 0x00000000, 0x00000000,
    ],
}

GROUP = (4299, 4200, [len(v) for v in WORDS.values()])
EXPECTED = {(cid, i): w for cid, ws in WORDS.items() for i, w in enumerate(ws)}
CHECKPOINTS = (59,)
