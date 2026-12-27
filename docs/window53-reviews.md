# Window 53 software review

Two SP integration defects reproduced at `d0ff092d6f6e353d72c4977f0fc3c39bea46f1b1`.
The native Rattle smoke test passed 1 of 6 cases there and 6 of 6 after
the fixes. The offline Rust suite passed 21 of 24 before and 24 of 24 after.

## Replay

From the repository root with Cargo on PATH, run

```sh
python3 tools/window53/check.py
python3 tools/window53/check.py --baseline
(cd tools/window53 && cargo-rattle run)
```

Only the optional baseline command requires the historical Git object.
It prints Cargo's failing test report and succeeds only for the three expected
failures and 21 passes. The native run should print `WINDOW53 ALL 6/6 PASSED`.
The Python runner stages local runtime bodies and dependencies in a temporary
Cargo workspace, strips Rattle annotations and adds internal tests. It uses
offline host Rust and integer reference calculations. These are executable
checks. They do not establish a theorem over guest execution.

## Confirmed defects

* **CPU-triggered SP DMA lost a pending branch.** In the legacy timing
  configuration the CPU executes NOP, SW, NOP. The SW requests eight bytes
  between DMEM 0 and RDRAM 0x100 via SP_RD_LEN or SP_WR_LEN. The RSP executes
  J 32 at PC 0 followed by a delay slot setting r1 to 1. The DMA refresh
  reconstructed next PC as 8, causing r2 to become 2 instead of 3 at the
  target. Both directions now preserve the live PC pair across the refresh.
  The native test also checks transferred bytes and a no-DMA control.
* **HALT could overwrite simultaneous status updates.** A stale RSP COP0
  snapshot replaced the bus command result. The halt path now mirrors the
  updated status and BROKE before copying state back. From zero, writes
  0x42 and 0x402 produce 0x21 and 0x81 respectively. From 0x20, writing
  0x22 produces 1. The host suite sweeps 80 combinations covering single
  step, interrupt-on-break and eight signals, both initial polarities and
  all four clear/set pairs.

## Review decisions

All 18 fresh Hermes jobs returned on the first attempt, with six workers
at peak. Receipt audit found 18 expected, 18 verified, zero unexpected and
zero unresolved reviews. Each row records the result of an independent
source check and executable replay. The IDs label questions in this batch.

| ID | Finding or correction |
|---|---|
| 53a | Adjacent loads to v2 leave the older operand for reserved function 0x1C and the newest for VADD. |
| 53b | MFC2/CFC2 lookahead changes operand selection for 0x3C–0x3E depending on destination alias. The unissued transfer leaves the GPR unchanged. |
| 53c | VNOP, VNULL and MFC2 age out the tested history. A scalar zero word retains it. |
| 54a | With overflow enabled alone, exception 15 preserves the destination. Disabled inexact still sets sticky bit 0x4, giving FCSR 0x01005204. |
| 54b | Exact tiny products also receive the model's underflow and inexact packet. This is a hardware validation target. |
| 54c | In this legacy encoding 0x7FC00001 is signaling. Subnormal 1 takes precedence in either input order. |
| 55a | DADDIU versus ADDIU with a nonzero destination isolates the width guard. |
| 55b | SPECIAL functions 0x35 and 0x37 are holes. The trap neighbor is 0x34, while 0x0C is SYSCALL. |
| 55c | All 32 REGIMM selectors checked. Selector 0x14 encodes as 0x04140000 with zero source and immediate and raises code 10. |
| 56a | J, J in slot, TEQ at first target sets architectural EPC to base + 4. The CPU shadow holds base + 28. ERET reads the architectural value. Nested branch behavior remains uncalibrated. |
| 56b | With EXL set, both old BD polarities survive an opposite new slot bit. EPC persists and exception code changes. |
| 56c | TLTIU sign-extends immediate 0xFFFF before unsigned comparison. The threshold is the largest u64. |
| 57a | At phases 0, 1, 2 the load helper adds DP costs 0, 1, 0 and VI costs 21, 22, 21 PClocks. Count increments by half the added cost plus prior half-cycle, rounded down. |
| 57b | VI byte, halfword and word loads charge once. Doubleword loads charge twice with only one phase adjustment. |
| 57c | PI latch mask 2 corresponds to bit index 1. With zero domain parameters the first read consumes the latch at zero extra cost, then the second costs 47. |
| 58a | Halted DPC clock advances at phases 0 and 2 with SP PC fixed. |
| 58b | Single step is sampled before issue. Setting affects the next instruction, clearing still halts the current one without BROKE. |
| 58c | From 0xFFFFF8 one 16-byte row leaves low RAM unchanged. Two 8-byte rows write bytes 0–7. Row crossing needs hardware validation. |

The forwarding matrix covers 2,880 sequences and 23,040 accumulator lanes
across six functions, five gaps, two destinations, three lookaheads and 16
element selectors. The single-precision product check covers 1,032,256
normalized power-of-two pairs with the second operand positive, both signs
of the first operand, four rounding modes and both flush settings.

## Scope and open questions

`I_synthetic`, no ROM (SHA-256 inapplicable), no controller inputs, NTSC
4 MiB for machine fixtures. Horizon k is at most three whole-machine steps
per trace. Separate helper tests include direct ERET, up to six RSP issues
per forwarding sequence and 80 individually initialized status commands.
Load costs exclude instruction issue and fetch. All timing values are
UNPINNED. No hardware, reset samples, silicon comparisons or extra proof
axioms were used. The checks assume the host compiler and annotation removal
preserve the exercised runtime semantics. Forwarding, tiny flags, nested
branches, timing, single step and DMA boundaries remain open for silicon
comparison. No claim of full-machine equivalence follows.
