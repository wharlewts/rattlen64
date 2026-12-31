# Proof mutation score

The [30-case release](release.md) replays the fixed sample and reports
concrete N64 observations separately from compiler diagnostics.

This tool changes one console function at a time and reruns the proof.
A rejection can reflect a failed obligation, a tactic limitation or a
reference to a generated proof field that changed with the program.

```
python3 mutate.py gen   --crates ../../crates --out mutants.json
python3 mutate.py run   --crates ../../crates --mutants mutants.json --scratch /work/tmp --out results.jsonl
python3 mutate.py score --mutants mutants.json --results results.jsonl --equivalent equivalent.json
```

`gen` picks lines with a fixed seed, before any result is known. It takes up to five mutants per crate from functions
with an `ensures` and five from functions without one. `run` proves the mutant's own crate. If that passes, it proves `n64` too.
It never edits a contract or a proof. The scorer requires exactly one
result for every planned ID and both clean controls. It checks when a
dependent N64 job is required and recomputes the verdict from each job.
Keep separate output files for each tree and plan. IDs alone do not
identify source content.

| Verdict | Meaning |
|---|---|
| killed | The theorem failed |
| survived | The mutant's crate and `n64` both still prove |
| equivalent | A survivor that a person reviewed and that cannot change behaviour. Reasons are in `equivalent.json` |
| invalid | The mutant does not compile, so it says nothing |
| timeout | No answer in 900 seconds |

Score is killed / (killed + survived). A failed proof can also mean that the solver gave up on a correct program,
so a kill shows that the proof does not accept the bug. It does not show that the prover found the bug.

## Wave 9 reconstruction

The [survivor inventory](wave9.md) separates the two historical 20261235 plans
and records the spent 20261236 panel and synthetic comparisons. The original
manifests remain unverified. Run `python3 -B tools/proof_mutation/wave9_inventory.py`
from the repository root to check the retained reconstruction.

## Baseline

Source: commit `eddb5f6`, seed 20261228, 110 mutants. The two unmodified control runs prove.

| Crate | Killed | Survived | Equivalent | Invalid | Timeout | Score | With contract | Without |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bits | 5 | 5 | 0 | 0 | 0 | 5/10 | 5/5 | 0/5 |
| bus | 4 | 5 | 0 | 0 | 0 | 4/9 | 2/5 | 2/4 |
| cop0_tlb | 3 | 7 | 0 | 0 | 0 | 3/10 | 3/5 | 0/5 |
| cache | 3 | 6 | 0 | 1 | 0 | 3/9 | 2/4 | 1/5 |
| rdp | 3 | 2 | 0 | 0 | 0 | 3/5 | 3/5 | n/a |
| pif | 5 | 5 | 0 | 0 | 0 | 5/10 | 1/5 | 4/5 |
| vi_ai | 3 | 3 | 0 | 0 | 0 | 3/6 | 3/5 | 0/1 |
| history | 5 | 5 | 0 | 0 | 0 | 5/10 | 5/5 | 0/5 |
| vr4300 | 2 | 7 | 0 | 1 | 0 | 2/9 | 2/4 | 0/5 |
| rcp_dma | 2 | 7 | 1 | 0 | 0 | 2/9 | 1/5 | 1/4 |
| rsp | 4 | 6 | 0 | 0 | 0 | 4/10 | 4/5 | 0/5 |
| n64 | 1 | 9 | 0 | 0 | 0 | 1/10 | 1/5 | 0/5 |
| total | 40 | 67 | 1 | 2 | 0 | 40/107 | 32/58 | 8/49 |

Read these numbers with care:

- The sample is small. Five mutants per group give a rough picture of a crate and no more.
- The groups have equal size, so the total is not an estimate for a random line of the code.
- "With contract" means only that the function has some `ensures`. It may say nothing about the changed line.
- The baseline is older than the cache contracts in `c5199b6` and the LW and SW contracts. The rerun below includes both.

## Rerun with the cache, LW and SW contracts

Source: the crates of commit `88ccf7a`. The same 110 mutants, moved to the same lines of the later tree
(`rerun-mutants.json`). The "With contract" column keeps the baseline grouping. Both control runs prove.

| Crate | Killed | Survived | Equivalent | Invalid | Timeout | Score | With contract | Without |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bits | 5 | 5 | 0 | 0 | 0 | 5/10 | 5/5 | 0/5 |
| bus | 4 | 5 | 0 | 0 | 0 | 4/9 | 2/5 | 2/4 |
| cop0_tlb | 5 | 5 | 0 | 0 | 0 | 5/10 | 3/5 | 2/5 |
| cache | 6 | 3 | 0 | 1 | 0 | 6/9 | 2/4 | 4/5 |
| rdp | 3 | 2 | 0 | 0 | 0 | 3/5 | 3/5 | n/a |
| pif | 5 | 5 | 0 | 0 | 0 | 5/10 | 1/5 | 4/5 |
| vi_ai | 3 | 3 | 0 | 0 | 0 | 3/6 | 3/5 | 0/1 |
| history | 5 | 5 | 0 | 0 | 0 | 5/10 | 5/5 | 0/5 |
| vr4300 | 2 | 7 | 0 | 1 | 0 | 2/9 | 2/4 | 0/5 |
| rcp_dma | 2 | 7 | 1 | 0 | 0 | 2/9 | 1/5 | 1/4 |
| rsp | 4 | 6 | 0 | 0 | 0 | 4/10 | 4/5 | 0/5 |
| n64 | 1 | 9 | 0 | 0 | 0 | 1/10 | 1/5 | 0/5 |
| total | 45 | 62 | 1 | 2 | 0 | 45/107 | 32/58 | 13/49 |

Five survivors are now killed and no verdict went the other way. `cop0_tlb-N2` and `cop0_tlb-N3` fall to the new address
translation contracts. `cache-N1`, `cache-N4` and `cache-N5` fall to the cache contracts in `c5199b6`. The score of `n64` did not change:
two of its survivors, `n64-E1` in `step` and `n64-E5` in `tick_timers`, run on every LW and SW. `n64-E1` changes only the timed mode,
and `n64-E5` changes COP0 Random, which no clause describes.

## Rerun with the instruction fetch contracts

Source: the crates of commit `8a05297` (`fetch-rerun-mutants.json`). Both control runs prove.

| Crate | Killed | Survived | Equivalent | Invalid | Timeout | Score | With contract | Without |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bits | 5 | 5 | 0 | 0 | 0 | 5/10 | 5/5 | 0/5 |
| bus | 4 | 5 | 0 | 0 | 0 | 4/9 | 2/5 | 2/4 |
| cop0_tlb | 5 | 5 | 0 | 0 | 0 | 5/10 | 3/5 | 2/5 |
| cache | 7 | 2 | 0 | 1 | 0 | 7/9 | 3/4 | 4/5 |
| rdp | 3 | 2 | 0 | 0 | 0 | 3/5 | 3/5 | n/a |
| pif | 5 | 5 | 0 | 0 | 0 | 5/10 | 1/5 | 4/5 |
| vi_ai | 3 | 3 | 0 | 0 | 0 | 3/6 | 3/5 | 0/1 |
| history | 5 | 5 | 0 | 0 | 0 | 5/10 | 5/5 | 0/5 |
| vr4300 | 2 | 7 | 0 | 1 | 0 | 2/9 | 2/4 | 0/5 |
| rcp_dma | 2 | 7 | 1 | 0 | 0 | 2/9 | 1/5 | 1/4 |
| rsp | 4 | 6 | 0 | 0 | 0 | 4/10 | 4/5 | 0/5 |
| n64 | 1 | 9 | 0 | 0 | 0 | 1/10 | 1/5 | 0/5 |
| total | 46 | 61 | 1 | 2 | 0 | 46/107 | 33/58 | 13/49 |

One more survivor is killed, `cache-E3`, by the D-cache writeback contracts in `8a3e1e1` on main. No verdict went the other way.
The instruction fetch contracts kill none of the random mutants, because the only mutant in `icache.rt`,
`cache-E4` in `icache_fill_line_vi`, was already killed in the baseline.

## Survivors of the baseline

| Survivor | Location | Function | Contract | Change |
|---|---|---|---|---|
| bits-N1 | bits/src/f64.rt:1156 | f64_cvt_l_d | no | `return if sign != 0 { (0u64.wrapping_sub(inc)) as i64 } else { inc as i64 };` → `return if sign != 0 { (0u64.wrapping_add(inc)) as i64 } else { inc as i64 };` |
| bits-N2 | bits/src/f64.rt:985 | f32_cvt_s_l | no | `let mag = if sign != 0 { 0u64.wrapping_sub(bits) } else { bits };` → `let mag = if sign != 0 { 0u64.wrapping_add(bits) } else { bits };` |
| bits-N3 | bits/src/lib.rt:1180 | f32_cvt_w_s | no | `return if sign != 0 { (0u32.wrapping_sub(inc)) as i32 } else { inc as i32 };` → `return if sign != 0 { (0u32.wrapping_add(inc)) as i32 } else { inc as i32 };` |
| bits-N4 | bits/src/f64.rt:936 | f64_cvt_d_l | no | `(sign << 63) \| ((exp.wrapping_add(1) as u64) << 52)` → `(sign << 63) & ((exp.wrapping_add(1) as u64) << 52)` |
| bits-N5 | bits/src/f64.rt:1200 | f32_cvt_l_s | no | `if exp == 190 && frac == 0 && sign != 0 {` → `if exp == 190 \|\| frac == 0 && sign != 0 {` |
| bus-E1 | bus/src/regs.rt:102 | write_mode | yes | `if (val & (1 << 12)) != 0 { self.mode &= !(1 << 9); }` → `if (val & (1 << 12)) == 0 { self.mode &= !(1 << 9); }` |
| bus-E3 | bus/src/regs.rt:859 | write | yes | `if (val & (1 << 0)) != 0 && (val & (1 << 1)) == 0 { self.status &= !(1 << 0); }` → `if (val & (1 << 0)) != 0 && (val & (1 << 1)) != 0 { self.status &= !(1 << 0); }` |
| bus-E5 | bus/src/lib.rt:259 | read_u8 | yes | `let off = phys.wrapping_sub(ISV_BUF_START) as usize;` → `let off = phys.wrapping_add(ISV_BUF_START) as usize;` |
| bus-N1 | bus/src/regs.rt:746 | write_status | no | `if (val & (1 << 1)) != 0 && (val & (1 << 0)) == 0 { self.status \|= 1 << 0; }` → `if (val & (1 << 1)) == 0 && (val & (1 << 0)) == 0 { self.status \|= 1 << 0; }` |
| bus-N3 | bus/src/lib.rt:170 | read_rom_u8 | no | `let off = phys.wrapping_sub(CART_ROM_START) as usize;` → `let off = phys.wrapping_add(CART_ROM_START) as usize;` |
| cop0_tlb-E2 | cop0_tlb/src/tlb.rt:136 | find_matching_index | yes | `if r1 < 32 { return r1; }` → `if r1 >= 32 { return r1; }` |
| cop0_tlb-E5 | cop0_tlb/src/exception.rt:293 | raise_exception | yes | `cop0.context = (cop0.context & 0xFFFF_FFFF_FF80_0000) \| bad_vpn2_32;` → `cop0.context = (cop0.context & 0xFFFF_FFFF_FF80_0000) & bad_vpn2_32;` |
| cop0_tlb-N1 | cop0_tlb/src/tlb.rt:215 | tlb_lookup | no | `let cached = cache_algo != 2;` → `let cached = cache_algo == 2;` |
| cop0_tlb-N2 | cop0_tlb/src/cop0.rt:386 | is_reverse_endian | no | `self.effective_mode() == MODE_USER && (self.status & 0x0200_0000) != 0` → `self.effective_mode() == MODE_USER \|\| (self.status & 0x0200_0000) != 0` |
| cop0_tlb-N3 | cop0_tlb/src/translate.rt:140 | translate_32bit | no | `if (vaddr >> 32) != 0xFFFF_FFFF {` → `if (vaddr >> 32) == 0xFFFF_FFFF {` |
| cop0_tlb-N4 | cop0_tlb/src/cop0.rt:380 | is_64bit_mode | no | `_ => (self.status & STATUS_KX) != 0,` → `_ => (self.status & STATUS_KX) == 0,` |
| cop0_tlb-N5 | cop0_tlb/src/tlb.rt:83 | entry_from_cop0 | no | `let lo1 = (cop0.entry_lo1 & 0x03FF_FFFE) \| g_bit;` → `let lo1 = (cop0.entry_lo1 & 0x03FF_FFFE) & g_bit;` |
| cache-E2 | cache/src/ops.rt:95 | cache_op_dcache_index | yes | `if cur.valid && cur.dirty {` → `if cur.valid \|\| cur.dirty {` |
| cache-E3 | cache/src/dcache.rt:54 | dcache_writeback_keep_dirty_mi | yes | `if (*mode & 0x80) != 0 && base < 0x03F0_0000 {` → `if (*mode & 0x80) == 0 && base < 0x03F0_0000 {` |
| cache-N1 | cache/src/dcache.rt:191 | dcache_read_u64_vi | no | `let lo = dcache_read_u32_vi(cache, rdram, vaddr.wrapping_add(4), paddr.wrapping_add(4)) as u64;` → `let lo = dcache_read_u32_vi(cache, rdram, vaddr.wrapping_sub(4), paddr.wrapping_add(4)) as u64;` |
| cache-N3 | cache/src/lib.rt:314 | word_provenance | no | `byte_provenance(cache, paddr.wrapping_add(1)),` → `byte_provenance(cache, paddr.wrapping_sub(1)),` |
| cache-N4 | cache/src/dcache.rt:185 | dcache_read_u32_vi | no | `(b0 << 24) \| (b1 << 16) \| (b2 << 8) \| b3` → `(b0 << 24) & (b1 << 16) \| (b2 << 8) \| b3` |
| cache-N5 | cache/src/dcache.rt:220 | dcache_write_u32_vi | no | `dcache_write_u8_vi(cache, rdram, vaddr.wrapping_add(3), paddr.wrapping_add(3), (val & 0xFF) as u8);` → `dcache_write_u8_vi(cache, rdram, vaddr.wrapping_sub(3), paddr.wrapping_add(3), (val & 0xFF) as u8);` |
| rdp-E1 | rdp/src/cmd.rt:224 | exec_command | yes | `OP_SYNC_LOAD => rdp.sync_load_count = rdp.sync_load_count.wrapping_add(1),` → `OP_SYNC_LOAD => rdp.sync_load_count = rdp.sync_load_count.wrapping_sub(1),` |
| rdp-E5 | rdp/src/mmio.rt:216 | write_dpc_status | yes | `rdp.cmd_busy = false;` → `rdp.cmd_busy = true;` |
| pif-E1 | pif/src/joybus.rt:119 | process_joybus | yes | `} else if b == JOYBUS_END_MARKER {` → `} else if b != JOYBUS_END_MARKER {` |
| pif-E2 | pif/src/cic.rt:33 | cic_boot_pif_ram | yes | `ram[0x25] = ((w >> 16) & 0xFF) as u8;` → `ram[0x25] = ((w >> 8) & 0xFF) as u8;` |
| pif-E3 | pif/src/crc.rt:58 | joybus_addr_crc5 | yes | `crc = crc \| 1;` → `crc = crc & 1;` |
| pif-E5 | pif/src/joybus.rt:148 | process_control_byte | yes | `if (cmd & PIF_CMD_CLEAR_RAM) != 0 {` → `if (cmd & PIF_CMD_CLEAR_RAM) == 0 {` |
| pif-N2 | pif/src/eeprom.rt:108 | dispatch_eeprom | no | `if tx_len < 2 \|\| blk_pos >= 63 {` → `if tx_len >= 2 \|\| blk_pos >= 63 {` |
| vi_ai-E1 | vi_ai/src/ai.rt:86 | ai_sample_period_cycles | yes | `let div = ((dacrate % 0x4000) as u64).wrapping_add(1);` → `let div = ((dacrate % 0x4000) as u64).wrapping_sub(1);` |
| vi_ai-E2 | vi_ai/src/ai.rt:147 | ai_drain_active_slot | yes | `(0, false)` → `(0, true)` |
| vi_ai-N1 | vi_ai/src/coverage.rt:23 | filtered_channel | no | `else { i.wrapping_add(stride) };` → `else { i.wrapping_sub(stride) };` |
| history-N1 | history/src/hash.rt:26 | read_be_u32 | no | `\| ((buf[off + 1] as u32) << 16)` → `& ((buf[off + 1] as u32) << 16)` |
| history-N2 | history/src/tape.rt:439 | decode_tape | no | `if pos3 != bytes.len() {` → `if pos3 == bytes.len() {` |
| history-N3 | history/src/m64.rt:85 | to_u32 | no | `\| ((self.stick_y as u8) as u32)` → `& ((self.stick_y as u8) as u32)` |
| history-N4 | history/src/hash.rt:37 | read_be_u64 | no | `(hi << 32) \| lo` → `(hi << 32) & lo` |
| history-N5 | history/src/m64.rt:91 | from_u32 | no | `buttons: ((word >> 16) & 0xFFFF) as u16,` → `buttons: ((word >> 8) & 0xFFFF) as u16,` |
| vr4300-E2 | vr4300/src/branch.rt:106 | exec_primary_branch_jump | yes | `0x16 => apply_branch(cpu, cur_pc, imm, (rs as i64) <= 0, true),` → `0x16 => apply_branch(cpu, cur_pc, imm, (rs as i64) <= 0, false),` |
| vr4300-E5 | vr4300/src/alu.rt:62 | exec_imm | yes | `if ((rs_val ^ sum) & (imm_se ^ sum) & 0x8000_0000_0000_0000) != 0 {` → `if ((rs_val ^ sum) & (imm_se ^ sum) & 0x8000_0000_0000_0000) == 0 {` |
| vr4300-N1 | vr4300/src/cop1.rt:224 | check_inputs_s | no | `if f32_is_subnormal(a) \|\| (is_bin && f32_is_subnormal(b)) {` → `if f32_is_subnormal(a) \|\| (is_bin \|\| f32_is_subnormal(b)) {` |
| vr4300-N2 | vr4300/src/mem.rt:144 | exec_swr | no | `bus.write_u8(base.wrapping_add(1), b1);` → `bus.write_u8(base.wrapping_sub(1), b1);` |
| vr4300-N3 | vr4300/src/cop1.rt:382 | exec_fmt_s_arith | no | `if chk == 1 { return; }` → `if chk != 1 { return; }` |
| vr4300-N4 | vr4300/src/alu.rt:133 | exec_special_trap | no | `_ => false,` → `_ => true,` |
| vr4300-N5 | vr4300/src/mem.rt:170 | exec_sdr | no | `let merged = if n == 7 {` → `let merged = if n != 7 {` |
| rcp_dma-E1 | rcp_dma/src/vi.rt:36 | vi_advance_line | yes | `let serrate = (bus.vi.ctrl & 0x40) != 0;` → `let serrate = (bus.vi.ctrl & 0x40) == 0;` |
| rcp_dma-E2 | rcp_dma/src/pi.rt:96 | pi_copy_cart_block | yes | `raw_write.wrapping_add(1) & !1u32` → `raw_write.wrapping_sub(1) & !1u32` |
| rcp_dma-E4 | rcp_dma/src/pi.rt:138 | pi_dma_cart_to_rdram | yes | `let b_end = dram.wrapping_add(written);` → `let b_end = dram.wrapping_sub(written);` |
| rcp_dma-E5 | rcp_dma/src/sp.rt:103 | sp_dma_rdram_to_sp | yes | `dram = dram.wrapping_add(row_len) & 0x00FF_FFF8;` → `dram = dram.wrapping_sub(row_len) & 0x00FF_FFF8;` |
| rcp_dma-N1 | rcp_dma/src/vi.rt:64 | vi_read_rdram_u32 | no | `let b3 = read_rdram_ro(bus, paddr.wrapping_add(3)) as u32;` → `let b3 = read_rdram_ro(bus, paddr.wrapping_sub(3)) as u32;` |
| rcp_dma-N4 | rcp_dma/src/pi.rt:67 | pi_next_block_len | no | `if dist_row < blen {` → `if dist_row >= blen {` |
| rcp_dma-N5 | rcp_dma/src/pi.rt:50 | pi_write_status | no | `bus.pi.status = bus.pi.status & !(PI_STATUS_DMA_BUSY \| PI_STATUS_ERROR);` → `bus.pi.status = bus.pi.status & !(PI_STATUS_DMA_BUSY & PI_STATUS_ERROR);` |
| rsp-E3 | rsp/src/lib.rt:112 | new | yes | `cop0_read_sem: false,` → `cop0_read_sem: true,` |
| rsp-N1 | rsp/src/scalar.rt:178 | write_sp_status | no | `if (val & 0x0040) != 0 && (val & 0x0020) == 0 { st \|= 0x0020; }` → `if (val & 0x0040) != 0 \|\| (val & 0x0020) == 0 { st \|= 0x0020; }` |
| rsp-N2 | rsp/src/valu.rt:500 | exec_vzero | no | `if n < 8 {` → `if n >= 8 {` |
| rsp-N3 | rsp/src/valu.rt:218 | exec_vadd_sub | no | `new_vco = set_bit(new_vco, i.wrapping_add(8), s != 0);` → `new_vco = set_bit(new_vco, i.wrapping_add(8), s == 0);` |
| rsp-N4 | rsp/src/scalar.rt:202 | exec_cop0 | no | `} else if rd == COP0_SP_SEMAPHORE {` → `} else if rd != COP0_SP_SEMAPHORE {` |
| rsp-N5 | rsp/src/vtable.rt:152 | div_calc | no | `if data == 0 {` → `if data != 0 {` |
| n64-E1 | n64/src/lib.rt:518 | step | yes | `let decoded = self.decoded_valid && self.decoded_pc == self.cpu.pc;` → `let decoded = self.decoded_valid \|\| self.decoded_pc == self.cpu.pc;` |
| n64-E2 | n64/src/mem.rt:119 | sync_after_sp_dma | yes | `if !n64.rsp.halted {` → `if n64.rsp.halted {` |
| n64-E3 | n64/src/lib.rt:481 | power_on | yes | `pif_joybus_armed: false,` → `pif_joybus_armed: true,` |
| n64-E5 | n64/src/lib.rt:236 | tick_timers | yes | `if !n64.power_on.pipeline_timing && n64.cop0.wired <= 31 {` → `if n64.power_on.pipeline_timing && n64.cop0.wired <= 31 {` |
| n64-N1 | n64/src/pipeline.rt:99 | cached | no | `if !line.valid \|\| line.tag != dcache_tag(phys) {` → `if !line.valid \|\| line.tag == dcache_tag(phys) {` |
| n64-N2 | n64/src/mem.rt:354 | vi_read_u16 | no | `} else if !n64.rsp.halted && is_sp_mem(phys) {` → `} else if !n64.rsp.halted \|\| is_sp_mem(phys) {` |
| n64-N3 | n64/src/interlocks.rt:74 | float_cycles | no | `if a.exp >= bias.wrapping_add(limit) \|\| (a.exp == 0 && a.fraction) { 2 }` → `if a.exp >= bias.wrapping_sub(limit) \|\| (a.exp == 0 && a.fraction) { 2 }` |
| n64-N4 | n64/src/lib.rt:183 | load_ipl3_image | no | `let copy_len = if avail < max_copy { avail } else { max_copy };` → `let copy_len = if avail >= max_copy { avail } else { max_copy };` |
| n64-N5 | n64/src/pipeline.rt:37 | issue | no | `if mips_opcode(word) == 0x10 && (rs == 4 \|\| rs == 5) {` → `if mips_opcode(word) != 0x10 && (rs == 4 \|\| rs == 5) {` |

## Deliberate LW and SW bugs

`lw-sw-mutants.json` has 14 hand-written bugs for the theorems in [toplevel.md](../../docs/spec/toplevel.md).
They were chosen to be caught, so they are a check on those theorems and not part of the score.

Source: commit `88ccf7a`. Both unmodified control runs prove, and the proof fails for all 14 bugs.

| Bug | Place | Result |
|---|---|---|
| LW zero-extends | n64/src/mem.rt:696 | killed |
| LW reads the other word of the doubleword | n64/src/mem.rt:694 | killed |
| LW writes the neighbouring register | n64/src/mem.rt:696 | killed |
| LW drops its result | n64/src/mem.rt:696 | killed |
| SW does nothing | n64/src/mem.rt:1055 | killed |
| SW stores the upper half of the register | n64/src/mem.rt:1055 | killed |
| LW does not sign-extend its offset | n64/src/mem.rt:770 | killed |
| SW does not sign-extend its offset | n64/src/mem.rt:1026 | killed |
| A cached LW hit reads RDRAM | n64/src/mem.rt:401 | killed |
| A cached SW hit writes RDRAM and not the line | n64/src/mem.rt:486 | killed |
| KSEG1 is treated as cached | cop0_tlb/src/translate.rt:85 | killed |
| Uncached reads swap two byte lanes | bus/src/lib.rt:294 | killed |
| step skips an instruction | n64/src/lib.rt:770 | killed |
| A cached SW stores a wrong byte | cache/src/dcache.rt:334 | killed |

The proof can fail in a contract below `step`, because each function on the path has its own contract. In `sw-dropped`,
one of the errors is a proof script that names the removed call. Another goal in the same run fails without that.

## Deliberate instruction fetch bugs

`fetch-mutants.json` has 11 hand-written bugs for the I-cache theorems. Source: the crates of commit `8a05297`. Both unmodified control runs prove,
and the proof fails for all 11 bugs.

A failed proof does not show that a theorem is false, because a proof script can also break on a changed name.
`tools/lw_sw_witness/run_mutants.py` answers that. It runs 16 concrete states that meet the preconditions. For each of these 11 bugs and
the 14 LW and SW bugs above, at least one state gives a wrong result. The unmodified code passes all 16.

| Bug | Place | Proof | States with a wrong result |
|---|---|---|---:|
| The fetch returns the other word of a doubleword | cache/src/icache.rt:135 | killed | 12 |
| A line with the wrong tag counts as a hit | cache/src/icache.rt:128 | killed | 4 |
| An invalid line counts as a hit | cache/src/icache.rt:128 | killed | 4 |
| A hit on a stale line is refilled from RDRAM | cache/src/icache.rt:128 | killed | 4 |
| The fetch swaps two byte lanes | cache/src/icache.rt:140 | killed | 12 |
| The fill reads the neighbouring line | cache/src/icache.rt:36 | killed | 8 |
| The fill swaps the words of each doubleword | cache/src/icache.rt:39 | killed | 8 |
| The filled line is not marked valid | cache/src/icache.rt:42 | killed | 8 |
| The filled line gets the wrong tag | cache/src/icache.rt:43 | killed | 8 |
| A cached fetch reads RDRAM | n64/src/lib.rt:977 | killed | 12 |
| The fetch uses the neighbouring index | n64/src/lib.rt:981 | killed | 12 |
