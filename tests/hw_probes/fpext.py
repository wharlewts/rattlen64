"""VR4300i COP1 FPU expectations for next_fpext (Case IDs 4199, 4100-4109).

NEC VR4300, VR4305, VR4310 User's Manual (U10504EJ7V0UMJ1) Ch. 7, 8, 17:
- 4199: Preflight magic 0x46504558 ("FPEX")
- 4100: Subnormal outputs (underflow): FS=1 RM=RN (+0.0), FS=1 RM=RP (+min_normal),
        FS=1 DIV.S/MUL.D, FS=0 MUL.S/MUL.D -> Unimplemented (E) trap
- 4101: Subnormal inputs under FS=1 (ADD.S, SUB.S, MUL.S, DIV.S, SQRT.S, ADD.D) -> E trap
- 4102: ROUND/TRUNC/CEIL/FLOOR.W.S with FCSR.RM=3 (must ignore FCSR.RM)
- 4103: CVT.W.{S,D} boundaries (-2^31, +2^31, -Inf, QNaN, -2^31-1, +2^31-1)
- 4104: CVT.L.{S,D} and ROUND/TRUNC/CEIL/FLOOR.L.D in-range
- 4105: CVT.L.{S,D} 2^52, 2^53-1 (in range) vs 2^53, -2^53, +Inf, QNaN (E trap)
- 4106: All 16 C.cond.S and C.cond.D condition codes on (-0,+0), (1,2), (QNaN,1)
- 4107: SQRT.{S,D} on -0.0 (preserves -0.0), -1.0 (VR4300i QNaN + V), +Inf
- 4108: ABS.{S,D} & NEG.{S,D} on -0.0, +0.0, and VR4300i QNaN
- 4109: Enabled FPU traps (Enable.Z ordinary & BD, Enable.V, Enable.O, CTC1 self-trap)
"""

WORDS = {
    4199: [0x46504558],
    4100: [
        0x00000000, 0x0100300C,
        0x00800000, 0x0100300E,
        0x00000000, 0x0100300C,
        0x00000000, 0x0100300C,
        0xDEADBEEF, 0x103E0000,
        0xDEADBEEF, 0x103E0000,
    ],
    4101: [
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
    ],
    4102: [
        0x00000002, 0x01001007,
        0x00000004, 0x01001007,
        0xFFFFFFFE, 0x01001007,
        0xFFFFFFFE, 0x01001007,
        0xFFFFFFFF, 0x01001007,
        0x00000002, 0x01001007,
    ],
    4103: [
        0x80000000, 0x01000000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
        0x7FFFFFFF, 0x01000000,
    ],
    4104: [
        0x00000001, 0x00000000,
        0xFFFFFFFE, 0xFFFFFFFF,
        0x00000002, 0x01001007,
        0xFFFFFFFE, 0x01001007,
        0xFFFFFFFF, 0x01001007,
        0xFFFFFFFE, 0x01001007,
    ],
    4105: [
        0x00100000, 0x01000000,
        0x001FFFFF, 0x01000000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
    ],
    4106: [
        0x0000CCCC, 0x00000000,
        0x0000F0F0, 0x00000000,
        0x0000AAAA, 0x0000FF00,
        0x0000CCCC, 0x00000000,
        0x0000F0F0, 0x00000000,
        0x0000AAAA, 0x0000FF00,
    ],
    4107: [
        0x80000000, 0x01000000,
        0x7FBFFFFF, 0x01010040,
        0x7F800000, 0x01000000,
        0x80000000, 0x01000000,
        0x7FF7FFFF, 0x01010040,
        0x7FF00000, 0x01000000,
    ],
    4108: [
        0x00000000, 0x01000000,
        0x80000000, 0x01000000,
        0x00000000, 0x01000000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
        0xDEADBEEF, 0x113E0000,
    ],
    4109: [
        0x0011003C, 0x01008400,
        0x8011003C, 0x01008400,
        0x0011003C, 0x01010800,
        0x0011003C, 0x01005200,
        0x0011003C, 0x01010800,
    ],
}

GROUP = (4199, 4100, [len(v) for v in WORDS.values()])
EXPECTED = {(cid, i): w for cid, ws in WORDS.items() for i, w in enumerate(ws)}
CHECKPOINTS = (61,)
