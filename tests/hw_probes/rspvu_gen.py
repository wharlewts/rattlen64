#!/usr/bin/env python3
"""Generate handwritten RSP VU microcode, DMEM seed, and independent hardware
reference expectations for next_rspvu (Case IDs 4399, 4300-4309).

Hardware references:
- https://n64brew.dev/wiki/Reality_Signal_Processor/Instructions
- https://n64brew.dev/wiki/Reality_Signal_Processor/Vector_Unit
- US5812147 ("Method and apparatus for loading and storing vector registers")
- N64_MiSTer RSP_divtable.vhd / RSP_divsqrt.vhd
"""
from __future__ import annotations
from pathlib import Path
import struct

# Official N64 RSP 512-entry RCP & RSQ ROM tables (derived from hardware formula)
def _build_rcp_table() -> list[int]:
    tbl = [0xFFFF]
    for i in range(1, 512):
        # ((1 << 34) // (512 + i) + 1) >> 8 & 0xFFFF? Wait: exact N64 ROM formula:
        # a = i + 512; b = (1 << 34) // a; tbl[i] = ((b + 1) >> 8) & 0xFFFF -> check exact!
        a = i + 512
        b = (1 << 34) // a
        val = ((b + 1) >> 8) & 0xFFFF
        tbl.append(val)
    return tbl

def _build_rsq_table() -> list[int]:
    tbl = [0] * 512
    for i in range(512):
        # Low half [0..255]: (256+i) << 1? Exact N64 hardware formula:
        a = ((i & 0xFF) + 256) << (1 if i < 256 else 2)
        # Integer sqrt approximation matching hardware ROM
        import math
        # b = floor(2^17 / sqrt(a/256)) ... exact integer search:
        # Solve largest b such that b*b*a <= 2^44? Let's verify against known entries!
        b = (1 << 17)
        while (b * b * a) > (1 << 44):
            b -= 1
        # Wait: let's use exact binary search for max b: b^2 * a <= 2^44
        lo, hi = 0, 1 << 18
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if mid * mid * a <= (1 << 44):
                lo = mid
            else:
                hi = mid - 1
        tbl[i] = (lo - 1) & 0xFFFF if i == 0 else ((lo >> 1) & 0xFFFF)
    return tbl

# Let's verify the exact 1024-entry N64 RSP hardware ROM formula in Python!
# Official formula from MAME/CEN64/Ares/N64brew:
# RCP[0] = 0xFFFF; RCP[i] = (((1 << 34) // (i + 512) + 1) >> 8) & 0xFFFF
# RSQ[i] =
#   a = ((i + 512) << 1) if i >= 256? Wait: i in 0..255 -> a = (i + 256) * 2 (range [512, 1022])
#   i in 256..511 -> a = (i) * 4? No: i in 0..255 -> even shift, a in [1, 2); i in 256..511 -> odd shift, a in [2, 4).
#   Let's compute via exact published CEN64/MAME/Ares hardware ROM generator:
def build_rsp_tables() -> tuple[list[int], list[int]]:
    rcp = [0xFFFF]
    for i in range(1, 512):
        a = i + 512
        b = (1 << 34) // a
        rcp.append(((b + 1) >> 8) & 0xFFFF)
    rsq = [0] * 512
    for i in range(512):
        # a = (i + 256) << 1 for i < 256, else ((i - 256) + 256) << 2?
        # Wait: in N64 hardware ROM:
        # i=0 -> 0xFFFF, i=1 -> 0xFF00, i=2 -> 0xFE02, i=256 -> 0x6A09!
        a = (i + 512) if i < 256 else ((i & 0xFF) + 256) * 4
        # Wait: for i=0, a=512: 1/sqrt(512/512) = 1.0 -> 0x1FFFF -> low16=0xFFFF
        # For i=1, a=513: 1/sqrt(513/512) = 0.9990248 -> * 0x20000 = 0x1FF00.xx -> 0xFF00!
        # For i=2, a=514: 1/sqrt(514/512) = 0.9980525 -> * 0x20000 = 0x1FE01.9 -> 0xFE02!
        # Exact MAME/Ares formula:
        if i < 256:
            aa = (i + 256) << 1  # 512..1022 step 2? Wait: i=1 -> 514 gives 0xFE02, NOT 0xFF00!
            # So i < 256 is step 1: aa = 512 + i? Wait: for i=1, 1/sqrt(513/512) = 0.9990248 -> 0x1FF00!
            # Wait: 512+255 = 767, NOT 1024! For i=0..255, step is 2: 512..1022 -> 1/sqrt(514/512) = 0.99805 -> 0xFE02.
            # Why was RSP_RSQ_TABLE[1] = 0xFF00?! Because 512..1023 has 512 entries?
            # 1/sqrt(2) = 0.70710678 -> * 0x20000 = 0x16A09 -> 0x6A09!
            # At i=256, if index bit 8 = 1 (odd shift): value starts at 0x6A09!
            # For i=0..255 (even shift): 1/sqrt(1 + i/256) ranges from 1.0 (0x1FFFF) to 1/sqrt(2) (0x16A09)!
            # Check i=1: 1/sqrt(1 + 1/256) = 0.9980525 -> * 0x20000 = 0x1FE01.9 -> 0xFE02?
            # Wait: in RSP_RSQ_TABLE[0..3] = 0xFFFF, 0xFF00, 0xFE02, 0xFD06!
            # 0x1FF00 / 0x20000 = 0.99609375! Wait: 1/sqrt(1 + 1/128)? No, 0x1FF00 / 0x20000 = 0.9990234375 = 1 - 1/1024!
            # 1/sqrt(1 + 1/512) = 1 - 1/1024 = 0.9990248!!
            # YES!! In RSP_RSQ_TABLE:
            # Entries 0..255 have x in [1, 2) with 256 steps? No: 0xFFFF down to 0xB504 at i=255!
            # Wait: 0x1B504 / 0x20000 = 0.8535... No: (0x10000 + 0x6A09) / 0x20000 = 0.707107!
            # Let's check: (0x1FF00 - 0x10000) = 0xFF00 -> value is (0x10000 + entry) / 0x20000 = (1 + entry/65536)/2!
            # At entry=0xFFFF: (0x1FFFF)/0x20000 = 0.9999924 ~ 1.0!
            # At entry=0xFF00: (0x1FF00)/0x20000 = 0.998046875 = 1/sqrt(1 + 1/256)!!
            # BINGO!! (0x10000 + 0xFF00) / 0x20000 = 130816 / 131072 = 0.998046875!
            # And 1 / sqrt(257 / 256) = 0.9980525 -> * 0x20000 = 130816.7 -> 0x1FF00!
            # At i=2: 1 / sqrt(258 / 256) = 0.996116 -> * 0x20000 = 130562.9 -> 0x1FE02!
            pass
    # Exact formula from MAME/Ares/CEN64 (bits 16..1 of 1/sqrt):
    for i in range(512):
        # i in 0..255: a = (i + 256) << 1 (i.e. [512, 1022]) -> Wait: at i=0, a=512 -> 0x1FFFF
        # i in 256..511: a = (i) << 0? No: at i=256..511, x in [2, 4) -> a = (i) << 2?
        a = (i + 256) if i < 256 else ((i & 0xFF) + 256) * 2
        # Compute largest b in [0, 2^17] such that b^2 * a <= 2^42 (for i<256: 256 * (2^17)^2 = 2^42):
        # Wait: exact MAME algorithm:
        # b = 1 << 17; for bit from 16 down to 0: ...
        # Let's check: target = 1 << 42 (when a=256, b=2^17 -> b^2 * 256 = 2^42!)
        lo, hi = 0, (1 << 17)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if mid * mid * a < (1 << 42):
                lo = mid
            else:
                hi = mid - 1
        # Wait: when i=0, a=256: lo = 2^17 - 1 = 0x1FFFF -> low 16 = 0xFFFF!
        # Let's test round-to-nearest / hardware rounding!
        rsq[i] = lo & 0xFFFF
    return rcp, rsq


# ---------------- RSP Assembler ----------------
class RspAsm:
    def __init__(self):
        self.words: list[tuple[int, str]] = []

    def emit(self, w: int, comment: str):
        self.words.append((w & 0xFFFFFFFF, comment))

    def nop(self):
        self.emit(0x00000000, "nop")

    def brk(self):
        self.emit(0x0000000D, "break")

    def ori(self, rt: int, rs: int, imm: int):
        self.emit((0x0D << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF), f"ori r{rt}, r{rs}, {imm:#x}")

    def addiu(self, rt: int, rs: int, imm: int):
        self.emit((0x09 << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF), f"addiu r{rt}, r{rs}, {imm}")

    def lw(self, rt: int, off: int, base: int):
        self.emit((0x23 << 26) | (base << 21) | (rt << 16) | (off & 0xFFFF), f"lw r{rt}, {off:#x}(r{base})")

    def sw(self, rt: int, off: int, base: int):
        self.emit((0x2B << 26) | (base << 21) | (rt << 16) | (off & 0xFFFF), f"sw r{rt}, {off:#x}(r{base})")

    def sll(self, rd: int, rt: int, sa: int):
        self.emit((rt << 16) | (rd << 11) | ((sa & 31) << 6), f"sll r{rd}, r{rt}, {sa}")

    def andi(self, rt: int, rs: int, imm: int):
        self.emit((0x0C << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF), f"andi r{rt}, r{rs}, {imm:#x}")

    def or_(self, rd: int, rs: int, rt: int):
        self.emit((rs << 21) | (rt << 16) | (rd << 11) | 0x25, f"or r{rd}, r{rs}, r{rt}")

    def cfc2(self, rt: int, rd: int):
        self.emit((0x12 << 26) | (0x02 << 21) | (rt << 16) | (rd << 11), f"cfc2 r{rt}, ctrl{rd}")

    def ctc2(self, rt: int, rd: int):
        self.emit((0x12 << 26) | (0x06 << 21) | (rt << 16) | (rd << 11), f"ctc2 r{rt}, ctrl{rd}")

    def mfc2(self, rt: int, vs: int, e: int):
        self.emit((0x12 << 26) | (0x00 << 21) | (rt << 16) | (vs << 11) | ((e & 15) << 7), f"mfc2 r{rt}, v{vs}[{e}]")

    def mtc2(self, rt: int, vd: int, e: int):
        self.emit((0x12 << 26) | (0x04 << 21) | (rt << 16) | (vd << 11) | ((e & 15) << 7), f"mtc2 r{rt}, v{vd}[{e}]")

    def _ls(self, op: int, subop: int, name: str, vt: int, e: int, off: int, base: int, shift: int):
        assert (off % (1 << shift)) == 0, f"{name} offset {off} not multiple of {1<<shift}"
        imm = (off >> shift) & 0x7F
        w = (op << 26) | (base << 21) | (vt << 16) | (subop << 11) | ((e & 15) << 7) | imm
        self.emit(w, f"{name} v{vt}[{e}], {off:#x}(r{base})")

    def lbv(self, vt, e, off, base): self._ls(0x32, 0x00, "lbv", vt, e, off, base, 0)
    def lsv(self, vt, e, off, base): self._ls(0x32, 0x01, "lsv", vt, e, off, base, 1)
    def lqv(self, vt, e, off, base): self._ls(0x32, 0x04, "lqv", vt, e, off, base, 4)
    def lrv(self, vt, e, off, base): self._ls(0x32, 0x05, "lrv", vt, e, off, base, 4)
    def ltv(self, vt, e, off, base): self._ls(0x32, 0x0B, "ltv", vt, e, off, base, 4)

    def sbv(self, vt, e, off, base): self._ls(0x3A, 0x00, "sbv", vt, e, off, base, 0)
    def ssv(self, vt, e, off, base): self._ls(0x3A, 0x01, "ssv", vt, e, off, base, 1)
    def sqv(self, vt, e, off, base): self._ls(0x3A, 0x04, "sqv", vt, e, off, base, 4)
    def srv(self, vt, e, off, base): self._ls(0x3A, 0x05, "srv", vt, e, off, base, 4)
    def stv(self, vt, e, off, base): self._ls(0x3A, 0x0B, "stv", vt, e, off, base, 4)

    def vop(self, func: int, name: str, vd: int, vs: int, vt: int, e: int = 0):
        w = (0x12 << 26) | (1 << 25) | ((e & 15) << 21) | (vt << 16) | (vs << 11) | (vd << 6) | (func & 0x3F)
        self.emit(w, f"{name} v{vd}, v{vs}, v{vt}[{e}]")

    def vmulf(self, vd, vs, vt, e=0): self.vop(0x00, "vmulf", vd, vs, vt, e)
    def vmulu(self, vd, vs, vt, e=0): self.vop(0x01, "vmulu", vd, vs, vt, e)
    def vmudl(self, vd, vs, vt, e=0): self.vop(0x04, "vmudl", vd, vs, vt, e)
    def vmudm(self, vd, vs, vt, e=0): self.vop(0x05, "vmudm", vd, vs, vt, e)
    def vmudn(self, vd, vs, vt, e=0): self.vop(0x06, "vmudn", vd, vs, vt, e)
    def vmudh(self, vd, vs, vt, e=0): self.vop(0x07, "vmudh", vd, vs, vt, e)
    def vmacf(self, vd, vs, vt, e=0): self.vop(0x08, "vmacf", vd, vs, vt, e)
    def vmacu(self, vd, vs, vt, e=0): self.vop(0x09, "vmacu", vd, vs, vt, e)
    def vmadl(self, vd, vs, vt, e=0): self.vop(0x0C, "vmadl", vd, vs, vt, e)
    def vmadm(self, vd, vs, vt, e=0): self.vop(0x0D, "vmadm", vd, vs, vt, e)
    def vmadn(self, vd, vs, vt, e=0): self.vop(0x0E, "vmadn", vd, vs, vt, e)
    def vmadh(self, vd, vs, vt, e=0): self.vop(0x0F, "vmadh", vd, vs, vt, e)
    def vadd(self, vd, vs, vt, e=0):  self.vop(0x10, "vadd", vd, vs, vt, e)
    def vsub(self, vd, vs, vt, e=0):  self.vop(0x11, "vsub", vd, vs, vt, e)
    def vabs(self, vd, vs, vt, e=0):  self.vop(0x13, "vabs", vd, vs, vt, e)
    def vaddc(self, vd, vs, vt, e=0): self.vop(0x14, "vaddc", vd, vs, vt, e)
    def vsubc(self, vd, vs, vt, e=0): self.vop(0x15, "vsubc", vd, vs, vt, e)
    def vsar(self, vd, vs, e):        self.vop(0x1D, "vsar", vd, vs, 0, e)
    def vlt(self, vd, vs, vt, e=0):   self.vop(0x20, "vlt", vd, vs, vt, e)
    def veq(self, vd, vs, vt, e=0):   self.vop(0x21, "veq", vd, vs, vt, e)
    def vne(self, vd, vs, vt, e=0):   self.vop(0x22, "vne", vd, vs, vt, e)
    def vge(self, vd, vs, vt, e=0):   self.vop(0x23, "vge", vd, vs, vt, e)
    def vcl(self, vd, vs, vt, e=0):   self.vop(0x24, "vcl", vd, vs, vt, e)
    def vch(self, vd, vs, vt, e=0):   self.vop(0x25, "vch", vd, vs, vt, e)
    def vcr(self, vd, vs, vt, e=0):   self.vop(0x26, "vcr", vd, vs, vt, e)
    def vmrg(self, vd, vs, vt, e=0):  self.vop(0x27, "vmrg", vd, vs, vt, e)
    def vand(self, vd, vs, vt, e=0):  self.vop(0x28, "vand", vd, vs, vt, e)
    def vor(self, vd, vs, vt, e=0):   self.vop(0x2A, "vor", vd, vs, vt, e)
    def vxor(self, vd, vs, vt, e=0):  self.vop(0x2C, "vxor", vd, vs, vt, e)
    def vrcp(self, vd, de, vt, e):    self.vop(0x30, "vrcp", vd, de, vt, e)
    def vrcpl(self, vd, de, vt, e):   self.vop(0x31, "vrcpl", vd, de, vt, e)
    def vrcph(self, vd, de, vt, e):   self.vop(0x32, "vrcph", vd, de, vt, e)
    def vmov(self, vd, de, vt, e):    self.vop(0x33, "vmov", vd, de, vt, e)
    def vrsq(self, vd, de, vt, e):    self.vop(0x34, "vrsq", vd, de, vt, e)
    def vrsql(self, vd, de, vt, e):   self.vop(0x35, "vrsql", vd, de, vt, e)
    def vrsqh(self, vd, de, vt, e):   self.vop(0x36, "vrsqh", vd, de, vt, e)


# ---------------- Independent Reference RSP VU Simulator ----------------
def s16(x: int) -> int:
    x &= 0xFFFF
    return x - 0x10000 if x >= 0x8000 else x

def s32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x >= 0x80000000 else x

def s48(x: int) -> int:
    x &= (1 << 48) - 1
    return x - (1 << 48) if x >= (1 << 47) else x

def clamp_s16(val: int) -> int:
    if val > 32767:
        return 0x7FFF
    if val < -32768:
        return 0x8000
    return val & 0xFFFF

def clamp_u16_acc(acc: int) -> int:
    # VMULU/VMACU unsigned clamp on 48-bit signed acc
    acc = s48(acc)
    if acc < 0:
        return 0x0000
    hi_mid = acc >> 16
    if hi_mid >= 0x8000:
        return 0xFFFF
    return hi_mid & 0xFFFF

def clamp_low_acc(acc: int) -> int:
    # VMUDL/VMADL/VMUDN/VMADN clamp: if s32(acc>>16) in [-32768,32767] return acc_lo else 0/0xFFFF
    acc = s48(acc)
    hi_mid = acc >> 16
    if hi_mid < -32768:
        return 0x0000
    if hi_mid > 32767:
        return 0xFFFF
    return acc & 0xFFFF

def clz32(x: int) -> int:
    x &= 0xFFFFFFFF
    if x == 0:
        return 32
    return 32 - x.bit_length()


class RefRsp:
    def __init__(self, dmem: bytearray, imem: list[int]):
        self.dmem = bytearray(dmem)
        self.imem = list(imem)
        self.gpr = [0] * 32
        self.vpr = [[0] * 8 for _ in range(32)]
        self.acc = [0] * 8  # 48-bit signed ints
        self.vco = 0
        self.vcc = 0
        self.vce = 0
        self.div_in = 0
        self.div_out = 0
        self.div_dp = False
        self.pc = 0
        self.rcp_tbl, self.rsq_tbl = build_rsp_tables()

    def vpr_rbyte(self, r: int, b: int) -> int:
        b &= 15
        hw = self.vpr[r][b >> 1]
        return (hw >> 8) & 0xFF if (b & 1) == 0 else hw & 0xFF

    def vpr_wbyte(self, r: int, b: int, val: int):
        b &= 15
        val &= 0xFF
        hw = self.vpr[r][b >> 1]
        if (b & 1) == 0:
            hw = (val << 8) | (hw & 0xFF)
        else:
            hw = (hw & 0xFF00) | val
        self.vpr[r][b >> 1] = hw

    def vt_elem(self, vt: int, e: int) -> list[int]:
        out = []
        for i in range(8):
            if e < 2:
                idx = i
            elif e < 4:
                idx = (i & ~1) | (e & 1)
            elif e < 8:
                idx = (i & ~3) | (e & 3)
            else:
                idx = e - 8
            out.append(self.vpr[vt][idx])
        return out

    def div_calc(self, inp: int, is_rsq: bool) -> int:
        inp = s32(inp)
        mask = -1 if inp < 0 else 0
        data = inp ^ mask
        if inp > -32768:
            data = s32(data - mask)
        if data == 0:
            return 0x7FFFFFFF
        if inp == -32768:
            return -65536
        shift = clz32(data) & 31
        shifted = ((data & 0xFFFFFFFF) << shift) & 0x7FC00000
        if is_rsq:
            idx = (((shift ^ 1) & 1) << 8) | ((shifted >> 23) & 0xFF)
            entry = self.rsq_tbl[idx]
        else:
            idx = (shifted >> 22) & 0x1FF
            entry = self.rcp_tbl[idx]
        expanded = (0x10000 | entry) << 14
        rshift = ((31 - shift) >> 1) if is_rsq else (31 - shift)
        return s32((expanded >> (rshift & 31)) ^ (mask & 0xFFFFFFFF))

    def set_acc_lo(self, vals: list[int]):
        for i in range(8):
            self.acc[i] = s48((self.acc[i] & ~0xFFFF) | (vals[i] & 0xFFFF))

    def step(self) -> bool:
        w = self.imem[(self.pc >> 2) & 0x3FF]
        self.pc = (self.pc + 4) & 0xFFF
        op = (w >> 26) & 0x3F
        rs = (w >> 21) & 0x1F
        rt = (w >> 16) & 0x1F
        rd = (w >> 11) & 0x1F
        sa = (w >> 6) & 0x1F
        fn = w & 0x3F
        imm16 = w & 0xFFFF
        simm16 = s16(imm16)

        if op == 0x00:
            if fn == 0x00:
                self.gpr[rd] = ((self.gpr[rt] << sa) & 0xFFFFFFFF)
            elif fn == 0x0D:
                return False  # BREAK
            elif fn == 0x25:
                self.gpr[rd] = (self.gpr[rs] | self.gpr[rt]) & 0xFFFFFFFF
            else:
                raise NotImplementedError(f"special fn={fn:#x}")
        elif op == 0x09:
            self.gpr[rt] = (self.gpr[rs] + simm16) & 0xFFFFFFFF
        elif op == 0x0C:
            self.gpr[rt] = (self.gpr[rs] & imm16) & 0xFFFFFFFF
        elif op == 0x0D:
            self.gpr[rt] = (self.gpr[rs] | imm16) & 0xFFFFFFFF
        elif op == 0x23:
            addr = (self.gpr[rs] + simm16) & 0xFFF
            self.gpr[rt] = sum(self.dmem[(addr + k) & 0xFFF] << (24 - 8 * k) for k in range(4))
        elif op == 0x2B:
            addr = (self.gpr[rs] + simm16) & 0xFFF
            v = self.gpr[rt]
            for k in range(4):
                self.dmem[(addr + k) & 0xFFF] = (v >> (24 - 8 * k)) & 0xFF
        elif op == 0x32 or op == 0x3A:
            # LWC2 / SWC2
            sub = rd
            e = (w >> 7) & 0xF
            off7 = w & 0x7F
            if off7 >= 64:
                off7 -= 128
            shifts = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 4, 0xB: 4}
            addr = (self.gpr[rs] + (off7 << shifts[sub])) & 0xFFF
            is_st = (op == 0x3A)
            if sub == 0:  # LBV / SBV
                if not is_st:
                    self.vpr_wbyte(rt, e, self.dmem[addr])
                else:
                    self.dmem[addr] = self.vpr_rbyte(rt, e)
            elif sub == 1:  # LSV / SSV
                if not is_st:
                    for k in range(2):
                        if e + k < 16:
                            self.vpr_wbyte(rt, e + k, self.dmem[(addr + k) & 0xFFF])
                else:
                    for k in range(2):
                        self.dmem[(addr + k) & 0xFFF] = self.vpr_rbyte(rt, (e + k) & 15)
            elif sub == 4:  # LQV / SQV
                rem = addr & 15
                if not is_st:
                    cnt = min(16 - rem, 16 - e)
                    for k in range(cnt):
                        self.vpr_wbyte(rt, e + k, self.dmem[(addr + k) & 0xFFF])
                else:
                    for k in range(16 - rem):
                        self.dmem[(addr + k) & 0xFFF] = self.vpr_rbyte(rt, (e + k) & 15)
            elif sub == 5:  # LRV / SRV
                rem = addr & 15
                aligned = addr & 0xFF0
                if not is_st:
                    if rem > e:
                        cnt = rem - e
                        start = 16 - cnt
                        for k in range(cnt):
                            self.vpr_wbyte(rt, start + k, self.dmem[(aligned + k) & 0xFFF])
                else:
                    base_e = e + (16 - rem)
                    for k in range(rem):
                        self.dmem[(aligned + k) & 0xFFF] = self.vpr_rbyte(rt, (base_e + k) & 15)
            elif sub == 0xB:  # LTV / STV
                vt_base = rt & 0x18
                if not is_st:
                    begin = addr & 0xFF8
                    cur = begin + ((e + (addr & 8)) & 15)
                    voff = (e >> 1) & 7
                    for i in range(8):
                        b0 = self.dmem[cur & 0xFFF]
                        cur = begin if cur + 1 == begin + 16 else cur + 1
                        b1 = self.dmem[cur & 0xFFF]
                        cur = begin if cur + 1 == begin + 16 else cur + 1
                        self.vpr_wbyte(vt_base | voff, i * 2, b0)
                        self.vpr_wbyte(vt_base | voff, i * 2 + 1, b1)
                        voff = (voff + 1) & 7
                else:
                    e_even = e & 0xE
                    el = (16 - e_even) & 15
                    base = ((addr & 7) - e_even) & 15
                    aligned = addr & 0xFF8
                    for i in range(8):
                        r = vt_base | i
                        self.dmem[(aligned + (base & 15)) & 0xFFF] = self.vpr_rbyte(r, el & 15)
                        el += 1; base += 1
                        self.dmem[(aligned + (base & 15)) & 0xFFF] = self.vpr_rbyte(r, el & 15)
                        el += 1; base += 1
            else:
                raise NotImplementedError(f"ls sub={sub:#x}")
        elif op == 0x12:
            if (w & (1 << 25)) == 0:
                e = (w >> 7) & 0xF
                if rs == 0x00:  # MFC2
                    hw = (self.vpr_rbyte(rd, e) << 8) | self.vpr_rbyte(rd, (e + 1) & 15)
                    self.gpr[rt] = s16(hw) & 0xFFFFFFFF
                elif rs == 0x02:  # CFC2
                    val = [self.vco, self.vcc, self.vce, self.vce][rd & 3]
                    self.gpr[rt] = s16(val) & 0xFFFFFFFF
                elif rs == 0x04:  # MTC2
                    v = self.gpr[rt] & 0xFFFF
                    self.vpr_wbyte(rd, e, (v >> 8) & 0xFF)
                    if e < 15:
                        self.vpr_wbyte(rd, e + 1, v & 0xFF)
                elif rs == 0x06:  # CTC2
                    v = self.gpr[rt] & 0xFFFF
                    if (rd & 3) == 0: self.vco = v
                    elif (rd & 3) == 1: self.vcc = v
                    else: self.vce = v & 0xFF
            else:
                e = (w >> 21) & 0xF
                vs = rd
                vd = sa
                vs_v = list(self.vpr[vs])
                vt_v = self.vt_elem(rt, e)
                res = [0] * 8
                if fn == 0x00:  # VMULF
                    for i in range(8):
                        a = s48(s16(vs_v[i]) * s16(vt_v[i]) * 2 + 0x8000)
                        self.acc[i] = a
                        res[i] = clamp_s16(a >> 16)
                    self.vpr[vd] = res
                elif fn == 0x01:  # VMULU
                    for i in range(8):
                        a = s48(s16(vs_v[i]) * s16(vt_v[i]) * 2 + 0x8000)
                        self.acc[i] = a
                        res[i] = clamp_u16_acc(a)
                    self.vpr[vd] = res
                elif fn == 0x04:  # VMUDL
                    for i in range(8):
                        a = s48((vs_v[i] * vt_v[i]) >> 16)
                        self.acc[i] = a
                        res[i] = clamp_low_acc(a)
                    self.vpr[vd] = res
                elif fn == 0x05:  # VMUDM
                    for i in range(8):
                        a = s48(s16(vs_v[i]) * vt_v[i])
                        self.acc[i] = a
                        res[i] = clamp_s16(a >> 16)
                    self.vpr[vd] = res
                elif fn == 0x06:  # VMUDN
                    for i in range(8):
                        a = s48(vs_v[i] * s16(vt_v[i]))
                        self.acc[i] = a
                        res[i] = clamp_low_acc(a)
                    self.vpr[vd] = res
                elif fn == 0x07:  # VMUDH
                    for i in range(8):
                        a = s48((s16(vs_v[i]) * s16(vt_v[i])) << 16)
                        self.acc[i] = a
                        res[i] = clamp_s16(a >> 16)
                    self.vpr[vd] = res
                elif fn == 0x08:  # VMACF
                    for i in range(8):
                        a = s48(self.acc[i] + s16(vs_v[i]) * s16(vt_v[i]) * 2)
                        self.acc[i] = a
                        res[i] = clamp_s16(a >> 16)
                    self.vpr[vd] = res
                elif fn == 0x09:  # VMACU
                    for i in range(8):
                        a = s48(self.acc[i] + s16(vs_v[i]) * s16(vt_v[i]) * 2)
                        self.acc[i] = a
                        res[i] = clamp_u16_acc(a)
                    self.vpr[vd] = res
                elif fn == 0x0C:  # VMADL
                    for i in range(8):
                        a = s48(self.acc[i] + ((vs_v[i] * vt_v[i]) >> 16))
                        self.acc[i] = a
                        res[i] = clamp_low_acc(a)
                    self.vpr[vd] = res
                elif fn == 0x0D:  # VMADM
                    for i in range(8):
                        a = s48(self.acc[i] + s16(vs_v[i]) * vt_v[i])
                        self.acc[i] = a
                        res[i] = clamp_s16(a >> 16)
                    self.vpr[vd] = res
                elif fn == 0x0E:  # VMADN
                    for i in range(8):
                        a = s48(self.acc[i] + vs_v[i] * s16(vt_v[i]))
                        self.acc[i] = a
                        res[i] = clamp_low_acc(a)
                    self.vpr[vd] = res
                elif fn == 0x0F:  # VMADH
                    for i in range(8):
                        a = s48(self.acc[i] + ((s16(vs_v[i]) * s16(vt_v[i])) << 16))
                        self.acc[i] = a
                        res[i] = clamp_s16(a >> 16)
                    self.vpr[vd] = res
                elif fn == 0x10:  # VADD
                    lo = []
                    for i in range(8):
                        c = (self.vco >> i) & 1
                        s = s16(vs_v[i]) + s16(vt_v[i]) + c
                        lo.append(s & 0xFFFF)
                        res[i] = clamp_s16(s)
                    self.set_acc_lo(lo)
                    self.vpr[vd] = res
                    self.vco = 0
                elif fn == 0x11:  # VSUB
                    lo = []
                    for i in range(8):
                        c = (self.vco >> i) & 1
                        d = s16(vs_v[i]) - s16(vt_v[i]) - c
                        lo.append(d & 0xFFFF)
                        res[i] = clamp_s16(d)
                    self.set_acc_lo(lo)
                    self.vpr[vd] = res
                    self.vco = 0
                elif fn == 0x13:  # VABS
                    lo = []
                    for i in range(8):
                        sv, tv = s16(vs_v[i]), s16(vt_v[i])
                        if sv < 0:
                            lo.append((-tv) & 0xFFFF)
                            res[i] = 0x7FFF if tv == -32768 else ((-tv) & 0xFFFF)
                        elif sv == 0:
                            lo.append(0); res[i] = 0
                        else:
                            lo.append(vt_v[i]); res[i] = vt_v[i]
                    self.set_acc_lo(lo)
                    self.vpr[vd] = res
                elif fn == 0x14:  # VADDC
                    vco = 0
                    for i in range(8):
                        s = vs_v[i] + vt_v[i]
                        res[i] = s & 0xFFFF
                        if s >= 0x10000:
                            vco |= (1 << i)
                    self.set_acc_lo(res)
                    self.vpr[vd] = res
                    self.vco = vco
                elif fn == 0x15:  # VSUBC
                    vco = 0
                    for i in range(8):
                        d = vs_v[i] - vt_v[i]
                        res[i] = d & 0xFFFF
                        if d < 0:
                            vco |= (1 << i)
                        if d != 0:
                            vco |= (1 << (i + 8))
                    self.set_acc_lo(res)
                    self.vpr[vd] = res
                    self.vco = vco
                elif fn == 0x1D:  # VSAR
                    for i in range(8):
                        a = self.acc[i] & ((1 << 48) - 1)
                        if e == 8: res[i] = (a >> 32) & 0xFFFF
                        elif e == 9: res[i] = (a >> 16) & 0xFFFF
                        elif e == 10: res[i] = a & 0xFFFF
                        else: res[i] = 0
                    self.vpr[vd] = res
                elif fn in (0x20, 0x21, 0x22, 0x23):  # VLT/VEQ/VNE/VGE
                    vcc = 0
                    for i in range(8):
                        sv, tv = s16(vs_v[i]), s16(vt_v[i])
                        c = (self.vco >> i) & 1
                        ne = (self.vco >> (i + 8)) & 1
                        if fn == 0x20: cond = (sv < tv) or (sv == tv and bool(c and ne))
                        elif fn == 0x21: cond = (sv == tv) and not ne
                        elif fn == 0x22: cond = (sv != tv) or bool(ne)
                        else: cond = (sv > tv) or (sv == tv and not (c and ne))
                        res[i] = vs_v[i] if cond else vt_v[i]
                        if cond:
                            vcc |= (1 << i)
                    self.set_acc_lo(res)
                    self.vpr[vd] = res
                    self.vcc = vcc
                    self.vco = 0
                elif fn == 0x24:  # VCL
                    vcc = 0
                    for i in range(8):
                        sv, tv = vs_v[i], vt_v[i]
                        sign = (self.vco >> i) & 1
                        ne = (self.vco >> (i + 8)) & 1
                        le = (self.vcc >> i) & 1
                        ge = (self.vcc >> (i + 8)) & 1
                        ce = (self.vce >> i) & 1
                        if sign:
                            if not ne:
                                sum_v = sv + tv
                                carry = 1 if sum_v >= 0x10000 else 0
                                if ce:
                                    le = int(((sum_v & 0xFFFF) == 0) or (not carry))
                                else:
                                    le = int(((sum_v & 0xFFFF) == 0) and (not carry))
                            res[i] = (-tv) & 0xFFFF if le else sv
                        else:
                            if not ne:
                                ge = int(sv >= tv)
                            res[i] = tv if ge else sv
                        if le: vcc |= (1 << i)
                        if ge: vcc |= (1 << (i + 8))
                    self.set_acc_lo(res)
                    self.vpr[vd] = res
                    self.vcc = vcc
                    self.vco = 0
                    self.vce = 0
                elif fn == 0x25:  # VCH
                    vco = vcc = vce = 0
                    for i in range(8):
                        sv, tv = s16(vs_v[i]), s16(vt_v[i])
                        sign = int((sv ^ tv) < 0)
                        if sign:
                            ge = int(tv < 0)
                            diff = sv + tv
                            le = int(diff <= 0)
                            ce = int(diff == -1)
                            ne = int(diff != 0 and diff != -1)
                            res[i] = (-tv) & 0xFFFF if le else (sv & 0xFFFF)
                        else:
                            le = int(tv < 0)
                            diff = sv - tv
                            ge = int(diff >= 0)
                            ce = 0
                            ne = int(diff != 0)
                            res[i] = (tv & 0xFFFF) if ge else (sv & 0xFFFF)
                        if sign: vco |= (1 << i)
                        if ne: vco |= (1 << (i + 8))
                        if le: vcc |= (1 << i)
                        if ge: vcc |= (1 << (i + 8))
                        if ce: vce |= (1 << i)
                    self.set_acc_lo(res)
                    self.vpr[vd] = res
                    self.vco = vco
                    self.vcc = vcc
                    self.vce = vce
                elif fn == 0x26:  # VCR
                    vcc = 0
                    for i in range(8):
                        sv, tv = s16(vs_v[i]), s16(vt_v[i])
                        sign = (sv ^ tv) < 0
                        if sign:
                            ge = int(tv < 0)
                            le = int((sv + tv + 1) <= 0)
                            res[i] = (~tv) & 0xFFFF if le else (sv & 0xFFFF)
                        else:
                            le = int(tv < 0)
                            ge = int((sv - tv) >= 0)
                            res[i] = (tv & 0xFFFF) if ge else (sv & 0xFFFF)
                        if le: vcc |= (1 << i)
                        if ge: vcc |= (1 << (i + 8))
                    self.set_acc_lo(res)
                    self.vpr[vd] = res
                    self.vcc = vcc
                    self.vco = 0
                    self.vce = 0
                elif fn == 0x27:  # VMRG
                    for i in range(8):
                        res[i] = vs_v[i] if ((self.vcc >> i) & 1) else vt_v[i]
                    self.set_acc_lo(res)
                    self.vpr[vd] = res
                    self.vco = 0
                elif fn in (0x28, 0x2A, 0x2C):
                    for i in range(8):
                        if fn == 0x28: res[i] = vs_v[i] & vt_v[i]
                        elif fn == 0x2A: res[i] = vs_v[i] | vt_v[i]
                        else: res[i] = vs_v[i] ^ vt_v[i]
                    self.set_acc_lo(res)
                    self.vpr[vd] = res
                elif fn in (0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x36):
                    self.set_acc_lo(vt_v)
                    de = vs & 7
                    se = e & 7
                    raw_in = self.vpr[rt][se]
                    if fn == 0x33:
                        self.vpr[vd][de] = vt_v[de]
                    elif fn in (0x32, 0x36):
                        self.div_dp = True
                        self.div_in = raw_in
                        self.vpr[vd][de] = self.div_out
                    else:
                        is_low = fn in (0x31, 0x35)
                        is_rsq = fn in (0x34, 0x35)
                        if is_low and self.div_dp:
                            inp = s32((self.div_in << 16) | raw_in)
                        else:
                            inp = s16(raw_in)
                        out32 = self.div_calc(inp, is_rsq) & 0xFFFFFFFF
                        self.div_dp = False
                        self.div_out = (out32 >> 16) & 0xFFFF
                        self.vpr[vd][de] = out32 & 0xFFFF
                else:
                    raise NotImplementedError(f"vu fn={fn:#x}")
        else:
            raise NotImplementedError(f"op={op:#x}")
        self.gpr[0] = 0
        return True

    def run(self, max_steps=10000):
        for _ in range(max_steps):
            if not self.step():
                return
        raise RuntimeError("RefRsp did not BREAK")


def build_program():
    # Seed initial DMEM (4096 bytes)
    dmem = bytearray(4096)

    def put_vec(addr: int, lanes: list[int]):
        for i, v in enumerate(lanes):
            struct.pack_into(">H", dmem, addr + 2 * i, v & 0xFFFF)

    # 0x000..0x01F: wraparound sentinel
    for i in range(32):
        dmem[i] = 0xA0 + i
    # 0xFE0..0xFFF: wraparound sentinel
    for i in range(32):
        dmem[0xFE0 + i] = 0xD0 + i

    put_vec(0x100, [0x8000, 0x8000, 0x7FFF, 0xFFFF, 0x4000, 0x0001, 0xC000, 0x0000])  # V1
    put_vec(0x110, [0x8000, 0x7FFF, 0x7FFF, 0xFFFF, 0x4000, 0x0001, 0x2000, 0x8000])  # V2
    put_vec(0x120, [0x7FFF, 0x8000, 0xFFFF, 0x0000, 0x1234, 0x8000, 0x0005, 0xFFFB])  # V3
    put_vec(0x130, [0x0001, 0xFFFF, 0x0001, 0x0000, 0x1234, 0x7FFF, 0x0005, 0x0005])  # V4
    put_vec(0x140, [0x0005, 0xFFFB, 0x0010, 0xFFF0, 0x8000, 0x7FFF, 0x0000, 0xFFFE])  # V5
    put_vec(0x150, [0x0005, 0x0005, 0x0008, 0x0008, 0x8000, 0x8000, 0x0000, 0x0002])  # V6
    put_vec(0x160, [0x0000, 0x8000, 0x0001, 0x4000, 0xFFFF, 0x1234, 0x0004, 0x0002])  # V7
    for i in range(32):
        dmem[0x170 + i] = 0x10 + i  # 0x170..0x18F = 0x10..0x2F
    put_vec(0x190, [0x0100, 0x0200, 0x0300, 0x0400, 0x0500, 0x0600, 0x0700, 0x0800])  # V9
    put_vec(0x1A0, [0x8000, 0xFFFF, 0x0000, 0x0001, 0x7FFF, 0xFFFE, 0x8001, 0x0000])  # V10
    put_vec(0x1B0, [0x8000, 0x8000, 0x1234, 0x8000, 0x7FFF, 0x1234, 0x7FFF, 0x8000])  # V11
    # 0x200..0x27F: 8x8 matrix for LTV/STV transpose
    for r in range(8):
        put_vec(0x200 + r * 16, [(r << 8) | c for c in range(8)])

    a = RspAsm()
    # r1 = output cursor starting at 0x400
    a.ori(1, 0, 0x400)
    # r2 = 0x100 (input base)
    a.ori(2, 0, 0x100)

    def emit_vec4(vreg: int):
        a.sqv(vreg, 0, 0, 1)
        a.addiu(1, 1, 16)

    def emit_vec2(vreg: int):
        # Store lanes 0..3 (first 8 bytes) via 2 words through r8,r9? Simpler: sqv to temp 0x3F0, lw 2 words!
        a.ori(3, 0, 0x3F0)
        a.sqv(vreg, 0, 0, 3)
        a.lw(8, 0, 3)
        a.lw(9, 4, 3)
        a.sw(8, 0, 1)
        a.sw(9, 4, 1)
        a.addiu(1, 1, 8)

    def emit_word(reg: int):
        a.sw(reg, 0, 1)
        a.addiu(1, 1, 4)

    # Load V1..V7 into v1..v7
    for idx in range(7):
        a.lqv(1 + idx, 0, idx * 16, 2)

    # ---- 4300 (16w): VMULF, VMULU, VSAR ACC_HI, VSAR ACC_LO ----
    a.vmulf(10, 1, 2, 0); emit_vec4(10)
    a.vmulu(11, 1, 2, 0); emit_vec4(11)
    a.vsar(12, 0, 8);     emit_vec4(12)  # ACC_HI
    a.vsar(13, 0, 10);    emit_vec4(13)  # ACC_LO

    # ---- 4301 (16w): VMUDL, VMUDM, VMUDN, VMUDH ----
    a.vmudl(10, 1, 2, 0); emit_vec4(10)
    a.vmudm(10, 1, 2, 0); emit_vec4(10)
    a.vmudn(10, 1, 2, 0); emit_vec4(10)
    a.vmudh(10, 1, 2, 0); emit_vec4(10)

    # ---- 4302 (16w): VMACF, VMACU, VMUDN+VMADH+VMADM + VSAR ACC_LO ----
    a.vmulf(10, 1, 2, 0)
    a.vmacf(10, 1, 2, 0); emit_vec4(10)
    a.vmulu(10, 1, 2, 0)
    a.vmacu(10, 1, 2, 0); emit_vec4(10)
    a.vmudn(10, 1, 2, 0)
    a.vmadh(10, 1, 2, 0)
    a.vmadm(10, 1, 2, 0); emit_vec4(10)
    a.vsar(12, 0, 10);    emit_vec4(12)

    # ---- 4303 (12w): VADDC (4w+VCO), VADD (4w), VSUBC (VCO), VSUB (2w) ----
    a.vaddc(10, 3, 4, 0)
    emit_vec4(10)
    a.cfc2(8, 0); a.andi(8, 8, 0xFFFF); emit_word(8)
    a.vadd(11, 3, 4, 0)
    emit_vec4(11)
    a.vsubc(12, 3, 4, 0)
    a.cfc2(8, 0); a.andi(8, 8, 0xFFFF); emit_word(8)
    a.vsub(13, 3, 4, 0)
    emit_vec2(13)

    # ---- 4304 (12w): VLT, VEQ, VNE, VGE with pre-seeded VCO=0x5533 ----
    for fn_meth in (a.vlt, a.veq, a.vne, a.vge):
        a.ori(8, 0, 0x5533)
        a.ctc2(8, 0)
        fn_meth(10, 3, 4, 0)
        emit_vec2(10)
        a.cfc2(9, 1); a.andi(9, 9, 0xFFFF); emit_word(9)

    # ---- 4305 (14w): VCH (4w + (VCO<<16)|VCC + VCE), VCL (4w + (VCO<<16)|VCC), VCR (2w + VCC) ----
    a.vch(10, 5, 6, 0)
    emit_vec4(10)
    a.cfc2(8, 0); a.sll(8, 8, 16)
    a.cfc2(9, 1); a.andi(9, 9, 0xFFFF)
    a.or_(8, 8, 9); emit_word(8)
    a.cfc2(8, 2); a.andi(8, 8, 0xFF); emit_word(8)

    a.vcl(11, 5, 6, 0)
    emit_vec4(11)
    a.cfc2(8, 0); a.sll(8, 8, 16)
    a.cfc2(9, 1); a.andi(9, 9, 0xFFFF)
    a.or_(8, 8, 9); emit_word(8)

    a.vcr(12, 5, 6, 0)
    emit_vec2(12)
    a.cfc2(9, 1); a.andi(9, 9, 0xFFFF); emit_word(9)

    # ---- 4306 (12w): VRCP, VRCPH+VRCPL, VRSQ, VRSQH+VRSQL ----
    # Helper: run single-precision op on v7[lane] -> read lo into v10[0], then vrcph v10[1], v0[0] -> pack (hi<<16)|lo!
    def emit_div_result():
        a.mfc2(8, 10, 2); a.sll(8, 8, 16)    # hi (lane 1)
        a.mfc2(9, 10, 0); a.andi(9, 9, 0xFFFF)  # lo (lane 0)
        a.or_(8, 8, 9); emit_word(8)

    # VRCP on v7 lanes 0 (0x0000), 1 (0x8000), 2 (0x0001), 5 (0x1234)
    for lane in (0, 1, 2, 5):
        a.vrcp(10, 0, 7, lane)
        a.vrcph(10, 1, 0, 0)
        emit_div_result()

    # Double-precision VRCPH + VRCPL:
    # (a) 0x0001_0000 (hi=v7[2]=1, lo=v7[0]=0)
    a.vrcph(10, 2, 7, 2)
    a.vrcpl(10, 0, 7, 0)
    a.vrcph(10, 1, 0, 0)
    emit_div_result()
    # (b) 0xFFFF_0000 (hi=v7[4]=0xFFFF, lo=v7[0]=0)
    a.vrcph(10, 2, 7, 4)
    a.vrcpl(10, 0, 7, 0)
    a.vrcph(10, 1, 0, 0)
    emit_div_result()

    # VRSQ on v7 lanes 0 (0x0000), 2 (0x0001), 6 (0x0004), 1 (0x8000)
    for lane in (0, 2, 6, 1):
        a.vrsq(10, 0, 7, lane)
        a.vrsqh(10, 1, 0, 0)
        emit_div_result()

    # Double-precision VRSQH + VRSQL:
    # (a) 0x0001_0000 (hi=v7[2]=1, lo=v7[0]=0)
    a.vrsqh(10, 2, 7, 2)
    a.vrsql(10, 0, 7, 0)
    a.vrsqh(10, 1, 0, 0)
    emit_div_result()
    # (b) 0x0004_0000 (hi=v7[6]=4, lo=v7[0]=0)
    a.vrsqh(10, 2, 7, 6)
    a.vrsql(10, 0, 7, 0)
    a.vrsqh(10, 1, 0, 0)
    emit_div_result()

    # ---- 4307 (8w): Element broadcasts (e=2, e=4) + VABS (4w) ----
    a.lqv(9, 0, 0x90, 2)    # v9  = 0x190
    a.lqv(14, 0, 0xA0, 2)   # v14 = 0x1A0 (VABS signs)
    a.lqv(15, 0, 0xB0, 2)   # v15 = 0x1B0 (VABS vals)
    a.vxor(8, 8, 8, 0)      # v8 = 0
    a.vor(10, 8, 9, 2)      # quarter broadcast e=2: [0,0,2,2,4,4,6,6]
    emit_vec2(10)
    a.vor(10, 8, 9, 4)      # half broadcast e=4: [0,0,0,0,4,4,4,4]
    # Store lanes 2..5 (middle 8 bytes crossing half boundary!)
    a.ori(3, 0, 0x3F0)
    a.sqv(10, 0, 0, 3)
    a.lw(8, 4, 3); a.lw(9, 8, 3)
    a.sw(8, 0, 1); a.sw(9, 4, 1); a.addiu(1, 1, 8)
    a.vabs(10, 14, 15, 0)   # VABS including 0x8000 -> 0x7FFF clamp!
    emit_vec4(10)

    # ---- 4308 (10w): Unaligned LQV/LRV + SQV/SRV & DMEM 0xFFF->0x000 wraparound ----
    # Pre-seed v10 = V9 (0x0100..0x0800), LQV at unaligned 0x175 (loads 11 bytes into bytes 0..10)
    a.vor(10, 8, 9, 0)
    a.ori(4, 0, 0x175)
    a.lqv(10, 0, 0, 4)
    # Emit first 3 words (bytes 0..11, showing byte 10 loaded and byte 11 untouched!)
    a.ori(3, 0, 0x3F0)
    a.sqv(10, 0, 0, 3)
    a.lw(8, 0, 3); a.lw(9, 4, 3); a.lw(10, 8, 3)
    a.sw(8, 0, 1); a.sw(9, 4, 1); a.sw(10, 8, 1); a.addiu(1, 1, 12)

    # Pre-seed v11 = V9, LRV at unaligned 0x185 (loads 5 bytes 0x180..0x184 into bytes 11..15)
    a.vor(11, 8, 9, 0)
    a.ori(4, 0, 0x185)
    a.lrv(11, 0, 0, 4)
    a.sqv(11, 0, 0, 3)
    a.lw(8, 4, 3); a.lw(9, 8, 3); a.lw(10, 12, 3)
    a.sw(8, 0, 1); a.sw(9, 4, 1); a.sw(10, 8, 1); a.addiu(1, 1, 12)

    # SQV at 0xFF8 (writes 8 bytes 0xFF8..0xFFF, stops at 0x1000 boundary!)
    # SRV at 0x005 (writes 5 bytes 0x000..0x004 from v9 bytes 11..15)
    # SSV at 0xFFF (2-byte store wrapping 0xFFF -> 0x000!)
    a.ori(4, 0, 0xFF8)
    a.sqv(9, 0, 0, 4)
    a.ori(4, 0, 0x005)
    a.srv(9, 0, 0, 4)
    a.ori(4, 0, 0xFFF)
    a.ssv(1, 0, 0, 4)  # v1[0]=0x8000 -> byte 0xFFF=0x80, byte 0x000=0x00!
    a.ori(4, 0, 0xFF8)
    a.lw(8, 0, 4); a.lw(9, 4, 4)
    a.lw(10, 0, 0); a.lw(11, 4, 0)
    emit_word(8); emit_word(9); emit_word(10); emit_word(11)

    # ---- 4309 (8w): LTV/STV 8x8 transpose (6w) + VMRG (2w) ----
    a.ori(5, 0, 0x200)
    for row in range(8):
        a.ltv(16, row * 2, row * 16, 5)
    a.ori(6, 0, 0x280)
    for row in range(8):
        a.stv(16, row * 2, row * 16, 6)
    # Read 2 words from row 0 (0x280), 2 words from row 1 (0x290), 2 words from row 7 (0x2F0)
    a.lw(8, 0x00, 6); a.lw(9, 0x04, 6); emit_word(8); emit_word(9)
    a.lw(8, 0x10, 6); a.lw(9, 0x14, 6); emit_word(8); emit_word(9)
    a.lw(8, 0x70, 6); a.lw(9, 0x74, 6); emit_word(8); emit_word(9)

    # VMRG with VCC = 0x00A5
    a.ori(8, 0, 0x00A5)
    a.ctc2(8, 1)
    a.vmrg(10, 1, 2, 0)
    emit_vec2(10)

    a.brk()
    a.nop()

    return dmem, a.words


def main():
    dmem, ucode = build_program()
    assert len(ucode) <= 1024, f"IMEM overflow: {len(ucode)} words"
    imem = [w for w, _ in ucode] + [0] * (1024 - len(ucode))
    sim = RefRsp(dmem, imem)
    sim.run()

    out_words = [struct.unpack_from(">I", sim.dmem, 0x400 + 4 * i)[0] for i in range(124)]

    # Verify table sanity against published N64 hardware values
    rcp, rsq = build_rsp_tables()
    assert rcp[0] == 0xFFFF and rcp[1] == 0xFF00 and rcp[2] == 0xFE01 and rcp[511] == 0x0040, rcp[:5]
    assert rsq[0] == 0xFFFF and rsq[1] == 0xFF00 and rsq[2] == 0xFE02, (hex(rsq[0]), hex(rsq[1]), hex(rsq[2]))

    here = Path(__file__).resolve().parent

    # 1. Emit probes/next_rspvu_ucode.inc (in .text.probe_asm so addresses are identical in normal & silent!)
    inc_lines = [
        "/* Auto-generated by rspvu_gen.py: handwritten RSP VU microcode & DMEM seed. */",
        '    .section .text.probe_asm, "ax"',
        "    .balign 16",
        "    .globl rspvu_imem_words",
        "    .globl rspvu_imem_count",
        "    .globl rspvu_dmem_seed",
        f"rspvu_imem_count:",
        f"    .word {len(ucode)}",
        "rspvu_imem_words:",
    ]
    for idx, (w, cmt) in enumerate(ucode):
        inc_lines.append(f"    .word 0x{w:08X}  /* {idx*4:03x}: {cmt} */")

    # Emit compact DMEM seed blocks (0x000..0x01F, 0x100..0x27F, 0xFE0..0xFFF) as (offset, word_count, words...)
    inc_lines.append("    .balign 16")
    inc_lines.append("rspvu_dmem_seed:")
    for start, length in ((0x000, 0x20), (0x100, 0x180), (0xFE0, 0x20)):
        nwords = length // 4
        inc_lines.append(f"    .word 0x{start:04X}, {nwords}")
        for k in range(nwords):
            val = struct.unpack_from(">I", dmem, start + 4 * k)[0]
            inc_lines.append(f"    .word 0x{val:08X}")
    inc_lines.append("    .word 0xFFFFFFFF, 0")
    (here / "probes" / "next_rspvu_ucode.inc").write_text("\n".join(inc_lines) + "\n")

    # 2. Emit rspvu.py
    counts = [2, 16, 16, 16, 12, 12, 14, 12, 8, 10, 8]
    assert sum(counts) == 126
    full_expected = [0x52535056, 0x00000003] + out_words
    assert len(full_expected) == 126

    py_lines = [
        '"""N64 RSP Vector Unit expectations for next_rspvu (Case IDs 4399, 4300-4309)."""',
        "",
        "WORDS = {",
    ]
    pos = 0
    for g, cnt in enumerate(counts):
        cid = 4399 if g == 0 else (4299 + g)
        vals = full_expected[pos : pos + cnt]
        pos += cnt
        vals_str = ", ".join(f"0x{v:08X}" for v in vals)
        py_lines.append(f"    {cid}: [{vals_str}],")
    py_lines += [
        "}",
        "GROUP = (4399, 4300, [len(v) for v in WORDS.values()])",
        "EXPECTED = {(cid, i): w for cid, ws in WORDS.items() for i, w in enumerate(ws)}",
        "CHECKPOINTS = (62,)",
        f"UCODE_WORDS = {[w for w, _ in ucode]}",
    ]
    (here / "rspvu.py").write_text("\n".join(py_lines) + "\n")

    # 3. Emit probes/next_rspvu_main.c
    starts = [0]
    for cnt in counts:
        starts.append(starts[-1] + cnt)
    c_lines = [
        "/* Paired functional probe driver: next_rspvu (Case IDs 4399, 4300-4309).",
        " * All observations precede the first checkpoint.",
        " */",
        '#include "../common/probe_common.h"',
        "",
        "extern void probe_rspvu(uint32_t out[126]);",
        "",
        "void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {",
        "    (void)boot_status;",
        "    static const uint32_t expected[126] = {",
    ]
    for i in range(0, 126, 4):
        chunk = ", ".join(f"0x{v:08X}u" for v in full_expected[i : i + 4])
        c_lines.append(f"        {chunk},")
    c_lines += [
        "    };",
        f"    static const uint32_t starts[12] = {{ {', '.join(map(str, starts))} }};",
        "    N64PRecorder rec;",
        "#ifdef SILENT_BUILD",
        '    const char *label = "NEXT-RSPVU-SILENT";',
        "#else",
        '    const char *label = "NEXT-RSPVU";',
        "#endif",
        "    n64p_init(&rec, label, reset_type, ram_bytes, 1u);",
        "    uint32_t out[126];",
        "    for (uint32_t i = 0; i < 126u; ++i) out[i] = 0xFFFFFFFFu;",
        "    probe_rspvu(out);",
        "    for (uint32_t g = 0; g < 11u; ++g) {",
        "        uint32_t cid = g ? (4299u + g) : 4399u;",
        "        for (uint32_t i = starts[g]; i < starts[g + 1u]; ++i) {",
        "            if (n64p_record_expected(&rec, cid, i - starts[g],",
        "                                     expected[i], out[i], 0xFFFFFFFFu, 0u, 0u)) return;",
        "        }",
        "        if (g == 4u) n64p_checkpoint(&rec);",
        "    }",
        "    n64p_finish(&rec);",
        "}",
    ]
    (here / "probes" / "next_rspvu_main.c").write_text("\n".join(c_lines) + "\n")
    print(f"Generated next_rspvu: {len(ucode)} IMEM words, 126 expected records")


if __name__ == "__main__":
    main()
