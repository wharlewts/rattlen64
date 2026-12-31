# Wave 9: Clean-Room Validation of `rabbitizer` (+ `spimdisasm`) on `rattlen64` Fixtures & Stall Windows

**Date:** 2026-12-31  
**Environment:** `/local/storage/abec/dev/.work/wave9_decomp_tools/venv`  
**Versions:** `rabbitizer==1.16.2`, `spimdisasm==1.43.0`  
**Scope:** Clean-room decode validation on original `rattlen64` compiled probe fixtures (`tests/hw_probes/build/`) and diagnostic disassembly of commercial stall/fault windows (`BattleTanx (USA)`, `BattleTanx - Global Assault (USA)`, `Donkey Kong 64 (USA)`).

---

## 1. Original Fixture Decode Validation

### 1.1 Flat Binary Sweep (`tests/hw_probes/build/*.bin`, 147 files)
All 147 compiled probe `.bin` fixtures were decoded word-by-word with `rabbitizer.Instruction(word, vram, InstrCategory.CPU)`:

| Metric | Count | Share |
|---|---:|---:|
| Total 32-bit words scanned | 348,364 | 100.00% |
| Valid VR4300i / MIPS III instructions | 338,363 | 97.13% |
| Invalid / embedded data words (`.rodata`, ASCII e.g. `0x4E455854` = `"NEXT"`) | 10,001 | 2.87% |
| Delay-slot instructions (`hasDelaySlot() == True`) | 38,140 | branches: 23,550 / jumps: 14,590 |
| Instructions with register R/W metadata (`readsRs`/`readsRt`/`modifiesRd`/`modifiesRt`) | 255,291 | — |
| COP0 instructions (`mfc0`/`mtc0`/`dmfc0`/`dmtc0`/`eret`/`cache`/`tlb*`) | 11,392 | — |
| COP1 / FPU instructions | 2,011 | — |
| MIPS III 64-bit instructions (`dadd*`, `dsll*`, `ld`, `sd`, etc.) | 1,438 | — |

### 1.2 Pure `.text` Section Verification (5 Representative `.elf` Fixtures)
Extracting only the `PROGBITS .text` section from 5 compiled ELF fixtures (`next_regs.elf`, `next_vi.elf`, `next_sled.elf`, `next_terminal.elf`, `next_sibits.elf`):

- **Valid instructions:** `10,612 / 10,632` (**99.81%**)
- **Decode edge case observed:** Every ELF contained the exact same 4 non-standard/data words embedded in `.text` (`0x4200006C`, `0x42800060`, `0x42848065`, `0x4200006C`), which `rabbitizer` safely flagged as `isValid() == False` (`CPU_COP0` / `CPU_COP0_TLB`) and emitted as `.word` directives without crashing or mis-decoding surrounding instructions.

### 1.3 Metadata & Delay-Slot Spot-Check (`next_fpext.bin`)
Verified accurate per-instruction metadata on `mfc0`, `lui`, `lw`, `srl`, `andi`, `mtc0`, `addiu`:
- `mfc0 $s7, Status` → `delay=False, rd_rs=False, rd_rt=False, mod_rd=False, mod_rt=True`
- `lw $t1, 0x8($t0)` → `delay=False, rd_rs=True, rd_rt=False, mod_rd=False, mod_rt=True`
- `srl $s6, $t1, 8` → `delay=False, rd_rs=False, rd_rt=True, mod_rd=True, mod_rt=False`
- `mtc0 $t0, Status` → `delay=False, rd_rs=False, rd_rt=True, mod_rd=False, mod_rt=False`

---

## 2. Stall-Window Diagnostic Disassembly

### 2.1 `BattleTanx (USA)` (`EPC=0x80121854`, ROM `0x0B1854`, entry `0x80071000`)
```mips
0x80121828: 3C0E8014  lui         $t6, 0x8014
0x8012182C: 8DCE6110  lw          $t6, 0x6110($t6)
0x80121830: AFA20024  sw          $v0, 0x24($sp)
0x80121834: 8FB80038  lw          $t8, 0x38($sp)
0x80121838: 8DCF0000  lw          $t7, 0x0($t6)
0x8012183C: AFAF0034  sw          $t7, 0x34($sp)
0x80121840: 8F090014  lw          $t1, 0x14($t8)
0x80121844: 8F080010  lw          $t0, 0x10($t8)
0x80121848: AFA9002C  sw          $t1, 0x2C($sp)
0x8012184C: 11EE0029  beq         $t7, $t6, . + 4 + (0x29 << 2)
0x80121850: AFA80028  sw          $t0, 0x28($sp)
0x80121854: 8DEA0010  lw          $t2, 0x10($t7)      # <-- EPC (FAULT: NULL+0x10)
0x80121858: 8DEB0014  lw          $t3, 0x14($t7)
0x8012185C: 010A082B  sltu        $at, $t0, $t2
0x80121860: 14200024  bnez        $at, . + 4 + (0x24 << 2)
0x80121864: 0148082B  sltu        $at, $t2, $t0
0x80121868: 14200003  bnez        $at, . + 4 + (0x3 << 2)
0x8012186C: 0169082B  sltu        $at, $t3, $t1
0x80121870: 10200020  beqz        $at, . + 4 + (0x20 << 2)
0x80121874: 00000000  nop
```

### 2.2 `BattleTanx - Global Assault (USA)` (`EPC=0x801111D4`, ROM `0x0A11D4`, entry `0x80071000`)
```mips
0x801111C0: 8F090014  lw          $t1, 0x14($t8)
0x801111C4: 8F080010  lw          $t0, 0x10($t8)
0x801111C8: AFA9002C  sw          $t1, 0x2C($sp)
0x801111CC: 11EE0029  beq         $t7, $t6, . + 4 + (0x29 << 2)
0x801111D0: AFA80028  sw          $t0, 0x28($sp)
0x801111D4: 8DEA0010  lw          $t2, 0x10($t7)      # <-- EPC (FAULT: NULL+0x10)
0x801111D8: 8DEB0014  lw          $t3, 0x14($t7)
0x801111DC: 010A082B  sltu        $at, $t0, $t2
0x801111E0: 14200024  bnez        $at, . + 4 + (0x24 << 2)
```

**Diagnostic Takeaway (BattleTanx & BattleTanx GA):** Both titles fault at the exact same instruction sequence (`lw $t2, 0x10($t7)`), immediately after loading a sentinel-headed circular linked list (`$t7 = *($t6)` and checking `beq $t7, $t6`). A `NULL+0x10` fault means `$t7 == 0` (the list head pointer `$t6->next` is `NULL` instead of pointing to `$t6` or a valid node), bypassing the `beq $t7, $t6` empty-list guard and dereferencing `0x10($zero)` for the 64-bit timestamp comparison (`$t2:$t3` vs `$t0:$t1`).

---

### 2.3 `Donkey Kong 64 (USA)` CIC-6105 RSP Program (`ROM 0x7D4..0x870`, `InstrCategory.RSP`)
**Decode Summary:** `39 / 39` valid instructions (`0` invalid, `4` VU/COP2 ops, `4` delay-slot branches), with full symbolic RSP COP0 register names (`SP_SEMAPHORE`, `SP_DRAM_ADDR`, `SP_MEM_ADDR`, `SP_RD_LEN`, `SP_DMA_BUSY`, `SP_WR_LEN`, `DPC_STATUS`):

```mips
ROM 0x7D4 | +0x00: 40083800  mfc0        $8, SP_SEMAPHORE
ROM 0x7D8 | +0x04: 400B0800  mfc0        $11, SP_DRAM_ADDR
ROM 0x7DC | +0x08: C80C2000  lqv         $v12[0], 0x0($zero)
ROM 0x7E0 | +0x0C: 8C040040  lw          $4, 0x40($zero)
ROM 0x7E4 | +0x10: 00000000  nop
ROM 0x7E8 | +0x14: 00000000  nop
ROM 0x7EC | +0x18: 40800000  mtc0        $zero, SP_MEM_ADDR
ROM 0x7F0 | +0x1C: 38030180  xori        $3, $zero, 0x180
ROM 0x7F4 | +0x20: 40830800  mtc0        $3, SP_DRAM_ADDR
ROM 0x7F8 | +0x24: 40801000  mtc0        $zero, SP_RD_LEN
ROM 0x7FC | +0x28: 3C050020  lui         $5, 0x20
ROM 0x800 | +0x2C: 04A0001B  bltz        $5, . + 4 + (0x1B << 2)
ROM 0x804 | +0x30: 40033800  mfc0        $3, SP_SEMAPHORE
ROM 0x808 | +0x34: 1460FFFD  bnez        $3, . + 4 + (-0x3 << 2)
ROM 0x80C | +0x38: 20A5FFFF  addi        $5, $5, -0x1
ROM 0x810 | +0x3C: 8C060000  lw          $6, 0x0($zero)
ROM 0x814 | +0x40: 40800000  mtc0        $zero, SP_MEM_ADDR
ROM 0x818 | +0x44: 38030400  xori        $3, $zero, 0x400
ROM 0x81C | +0x48: 40830800  mtc0        $3, SP_DRAM_ADDR
ROM 0x820 | +0x4C: 38030FFF  xori        $3, $zero, 0xFFF
ROM 0x824 | +0x50: 40831000  mtc0        $3, SP_RD_LEN
ROM 0x828 | +0x54: 40033000  mfc0        $3, SP_DMA_BUSY
ROM 0x82C | +0x58: 1460FFFE  bnez        $3, . + 4 + (-0x2 << 2)
ROM 0x830 | +0x5C: 38030FF0  xori        $3, $zero, 0xFF0
ROM 0x834 | +0x60: 4A0D6B51  vsub        $v13, $v13, $v13
ROM 0x838 | +0x64: C86E2000  lqv         $v14[0], 0x0($3)
ROM 0x83C | +0x68: 2063FFF0  addi        $3, $3, -0x10
ROM 0x840 | +0x6C: 0461FFFD  bgez        $3, . + 4 + (-0x3 << 2)
ROM 0x844 | +0x70: 4A0E6B54  vaddc       $v13, $v13, $v14
ROM 0x848 | +0x74: 3803B120  xori        $3, $zero, 0xB120
ROM 0x84C | +0x78: 40830000  mtc0        $3, SP_MEM_ADDR
ROM 0x850 | +0x7C: 3C03B12F  lui         $3, 0xB12F
ROM 0x854 | +0x80: 3863B1F0  xori        $3, $3, 0xB1F0
ROM 0x858 | +0x84: 40830800  mtc0        $3, SP_DRAM_ADDR
ROM 0x85C | +0x88: 3C03FE81  lui         $3, 0xFE81
ROM 0x860 | +0x8C: 38637000  xori        $3, $3, 0x7000
ROM 0x864 | +0x90: 40831800  mtc0        $3, SP_WR_LEN
ROM 0x868 | +0x94: 38030240  xori        $3, $zero, 0x240
ROM 0x86C | +0x98: 40835800  mtc0        $3, DPC_STATUS
```

**Diagnostic Takeaway (DK64 CIC-6105 RSP):** `rabbitizer` (`InstrCategory.RSP`) immediately exposes the exact hardware interactions in the DK64 RSP stub:
1. Bounded `SP_SEMAPHORE` poll loop (`+0x28..+0x38`, `$5 = 0x200000` countdown).
2. `0x1000`-byte RDRAM→DMEM DMA (`0x400`→`0x0`) followed by `SP_DMA_BUSY` spin (`+0x40..+0x5C`).
3. 128-bit vector checksum loop (`vsub`, `lqv`, `vaddc` across `0xFF0..0x000`, `+0x60..+0x70`).
4. Final `SP_MEM_ADDR` / `SP_DRAM_ADDR` / `SP_WR_LEN` / `DPC_STATUS` writes (`+0x74..+0x98`).

---

## 3. Verdict

`rabbitizer` (`1.16.2`) + `spimdisasm` (`1.43.0`) provide immediate, high-signal diagnostic leverage for `rattlen64` with zero clean-room boundary violations:
- Fast, accurate VR4300i MIPS III and RSP (`InstrCategory.RSP`) decoding, including symbolic COP0/SP/DPC register names, VU vector ops, delay-slot detection, and register read/write metadata.
- Directly pinpoints both the BattleTanx `NULL+0x10` uninitialized/corrupted sentinel-list head dereference and the DK64 CIC-6105 RSP DMA/semaphore/VU checksum sequence.
