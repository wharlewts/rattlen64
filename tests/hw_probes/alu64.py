"""VR4300i manual expectations for next_alu64 (Case IDs 4099, 4000-4009).

NEC VR4300, VR4305, VR4310 User's Manual (U10504EJ7V0UMJ1) Ch. 16:
- 4099: Preflight magic 0x414C3634 ("AL64")
- 4000: DSLL, DSRL, DSRA, DSLL32, DSRL32, DSRA32 on 0x81234567_89ABCDEF
- 4001: DSLLV, DSRLV, DSRAV shift-amount masking (& 63)
- 4002: SLL, SRL, SRA, SRLV on non-canonical 64-bit inputs (sign-ext bit 31 & & 31)
- 4003: DMULT (signed), DMULT (INT64_MIN^2), DMULTU (unsigned max)
- 4004: MULT, MULTU (64-bit sign-extension of HI/LO), DIV, DIV INT32_MIN/-1, DIVU
- 4005: DDIV, DDIVU, DDIV INT64_MIN/-1, DIV (+5/0 -> LO=-1, HI=5; -5/0 -> LO=+1, HI=-5)
- 4006: LWL/LWR at offsets 0..3 with non-canonical seed (64-bit sign-extension check)
- 4007: SWL/SWR at offsets 0..3 + LDL/LDR unaligned pair & partial LDL
- 4008: SDL/SDR at offsets 2, 3, 5 + spanning SDL+SDR pair across doublewords
- 4009: Overflow traps (ADD, ADDI, SUB in BD, DADD, DADDI, DSUB in BD): ExcCode=12, dest preserved
"""

WORDS = {
    4099: [0x414C3634],
    4000: [
        0x12345678, 0x9ABCDEF0,
        0x08123456, 0x789ABCDE,
        0xF8123456, 0x789ABCDE,
        0x9ABCDEF0, 0x00000000,
        0x00000000, 0x08123456,
        0xFFFFFFFF, 0xF8123456,
    ],
    4001: [
        0x12345678, 0x9ABCDEF0,
        0x9ABCDEF0, 0x00000000,
        0x00000000, 0x08123456,
        0x81234567, 0x89ABCDEF,
        0xFFFFFFFF, 0xF8123456,
        0xFFFFFFFF, 0xFFFFFFFF,
    ],
    4002: [
        0xFFFFFFFF, 0x80000004,
        0xFFFFFFFF, 0x80000008,
        0x00000000, 0x40000002,
        0xFFFFFFFF, 0x80000004,
        0x00000000, 0x40000002,
        0xFFFFFFFF, 0x80000004,
    ],
    4003: [
        0xFFFFFFFF, 0xFFFFFFFF, 0x3FFFFFFF, 0xFFFFFFFD,
        0x40000000, 0x00000000, 0x00000000, 0x00000000,
        0xFFFFFFFF, 0xFFFFFFFD, 0x00000000, 0x00000002,
    ],
    4004: [
        0xFFFFFFFF, 0xFFFFFFFF, 0x00000000, 0x00000002,
        0xFFFFFFFF, 0xFFFFFFFE, 0x00000000, 0x00000001,
        0xFFFFFFFD, 0xFFFFFFFF,
        0x80000000, 0x00000000,
        0x40000000, 0x00000001,
    ],
    4005: [
        0xFFFFFFFF, 0xFFFFFC18, 0xFFFFFFFF, 0xFFFFFFFD,
        0x00000000, 0xFFFFFFFF, 0x00000000, 0xFFFFFFFF,
        0x80000000, 0x00000000, 0x00000000, 0x00000000,
        0xFFFFFFFF, 0x00000005,
        0x00000001, 0xFFFFFFFB,
    ],
    4006: [
        0x89ABCDEF, 0xABCDEF04, 0xCDEF0304, 0xEF020304,
        0xFFFFFFFF, 0xFFFFFFFF,
        0x01020389, 0x010289AB, 0x0189ABCD, 0x89ABCDEF,
        0x12345678, 0xFFFFFFFF,
    ],
    4007: [
        0x11223344, 0x55112233, 0x55661122, 0x55667711,
        0x44667788, 0x33447788, 0x22334488, 0x11223344,
        0x04050607, 0x08090A0B,
        0x06070811, 0xCC22DD33,
    ],
    4008: [
        0xF0F1F211, 0x22334455,
        0xF0F1F2F3, 0xF4112233,
        0x667788F3, 0xF4F5F6F7,
        0x33445566, 0x7788F6F7,
        0xAAAAAA01, 0x23456789, 0xABCDEFBB, 0xBBBBBBBB,
    ],
    4009: [
        0x00000131, 0x5ABE1234,
        0x00000131, 0x5ABE1234,
        0x80000131, 0x5ABE1234,
        0x00000131, 0x5ABE1234,
        0x00000131, 0x5ABE1234,
        0x80000131, 0x5ABE1234,
    ],
}

GROUP = (4099, 4000, [len(v) for v in WORDS.values()])
EXPECTED = {(cid, i): w for cid, ws in WORDS.items() for i, w in enumerate(ws)}
CHECKPOINTS = (63,)
