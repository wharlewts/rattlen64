# Windows 47–52 transition and DMA checks

Two source reviews per window targeted [7f6bdfd](https://github.com/wharlewts/rattlen64/tree/7f6bdfdf8f6ec1790ce0113efeaaba558421a093).
The main defect was a missing range in the SP DMA summary. The other
checks distinguish nearby behaviors that a test of only the final
destination register, status flag or zero register would miss.

## SP DMA across the 24-bit boundary

Use two eight-byte rows, zero skip, SP offset zero and DRAM address
0xFFFFF8. The model logs [0xFFFFF8, 0x1000000) and [0, 8). In the
32-byte synthetic RAM fixture only the latter row writes data. The
original summary retained the first start and the maximum end, so it
excluded the eight changed bytes. Taking the minimum start as well
gives the conservative interval [0, 0x1000000).

This interval may include skipped or unmapped addresses. Use the row log
for individual requested ranges and check backing RAM bounds separately.
The pinned [console call](https://github.com/wharlewts/rattlen64/blob/7f6bdfdf8f6ec1790ce0113efeaaba558421a093/crates/n64/src/mem.rt#L126)
discards the returned interval. The defect affects callers that rely on
the summary. The replay found identical RAM and row entries before and
after the change across starts 0 and 0xFFFFF8 and skips 0 and 8.

## Reproduce the checks

With the pinned revision in Git history and rustc on PATH (or set RUSTC),
run this command from the checkout containing the SP interval fix.

```sh
python3 tools/window47/check.py
```

Seven tests passed with the historical SP body and the wrap assertion
failed. All eight passed with the corrected SP body. The harness takes
the current SP write function and its interval helper from the checkout.
It extracts all other bodies from the pinned tree and removes proof
annotations before compiling them as Rust. Synthetic state contains
only fields needed by the selected helpers. DMA completion and interrupt
hooks are stubs. One test checks the order of calls in the step source
without executing a step.

## Review decisions

All 12 jobs returned structured replies on the first attempt. A single
pilot preceded a batch of 11 with at most six simultaneous workers.
Elapsed time from first launch to final reply was 297 seconds. The audit
matched each decision to a unique input and reply, with no unresolved
jobs. Verification here means independent review of each disposition,
including corrections to the proposed tests. No direct GPU work was
requested. Model gateway placement was outside this review.


| ID | Pinned file under crates | Independent check |
| --- | --- | --- |
| 47a | vr4300/src/branch.rt 19–43 | The reply tested a taken branch. An untaken likely branch at helper PC 0x2000 with old next PC 0x4444 instead advances to 0x2004 and 0x2008. |
| 47b | vr4300/src/branch.rt 46–65 | Correct the instruction word to 0x00200809. With both registers 1, JALR uses target 0x1230 before writing link 0x2008. |
| 48a | cop0_tlb/src/cop0.rt 218–242 | Count 0xFFFFFFFE plus two misses Compare 1. The next tick hits. The contract already requires wrap crossings. Testing unequal operands instead of nonzero modular distance is equivalent. |
| 48b | cop0_tlb/src/cop0.rt 336–341 | IE and IP7 alone leave the interrupt masked. Enabling IM7 with EXL and ERL clear makes it pending. |
| 49a | cache/src/dcache.rt 32–55 | At base zero, Repeat mode 0x80 writes only line byte 8. The test checks all 128 Repeat lengths against a ramp and sentinel bytes. |
| 49b | rcp_dma/src/sp.rt 113–150 | Confirmed the missing low range above. With a skip, the repaired interval can include an unwritten gap. |
| 50a | bits/src/lib.rt 245–270 | The proposed replay used mode 1. Use nearest mode 0, guard 1 and sticky 0. Increment equals the retained bit. |
| 50b | bits/src/lib.rt 323–357 | Correct the proposed significand 0x7FFFFF to 0xFFFFFF. In nearest mode, exponent 254 with trailing guard, round and sticky bits 100 overflows to signed infinity with flags 0x5000. One less yields maximum finite with flags 0x1000. |
| 51a | rsp/src/valu.rt 167–209 | Adding zero to 32767 gives destination 32767 with or without carry. Carry changes accumulator low from 32767 to 32768. |
| 51b | rsp/src/valu.rt 236–273 | On equal lanes 7 and 7, VLT keeps value 7. Lane zero sets its VCC bit only when both matching VCO bits were set. |
| 52a | n64/src/lib.rt 407–430 | With IE and IM2 set, stale IP2 can change the pending decision. Checked both timing flags, both old IP2 values and both MI masks with no deferred interrupt. |
| 52b | n64/src/lib.rt 407–459 | Interrupt and translation-fault exits call timers but bypass the explicit RSP step. A timer deletion can leave the zero-register postcondition intact. Timer callbacks may still advance devices. |

Scope is ROM-free synthetic state (I_synthetic), no controller input,
k = 0 guest steps, no boot or hardware timing assumptions and no new
axioms. These checks do not establish silicon behavior or discharge
formal obligations.
