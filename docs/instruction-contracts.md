# Windows 38, 39, 41 and 42 — instruction contracts

These are local specifications of model functions over arbitrary well-typed arguments and state. They use no ROM, controller input, hardware timing assumption or new axiom. Each obligation covers one function call. There is no execution horizon, boot or reachability result. The release audit records the checker verdict and outstanding obligations separately.

## Integer floating-point helpers

For binary32 and binary64, the specifications in `crates/bits/src/{lib,f64}.rt` express field extraction by division and remainder. They cover sign flip, absolute value, both signed zeros, infinity, NaN, subnormal and legacy MIPS signaling NaN. With the sign removed, the signaling interval includes the upper half of the all-ones exponent range. The flush helper preserves the sign of a flushed subnormal and returns all other encodings unchanged.

`round_inc` covers all four low-two-bit rounding modes, including nearest-even ties, exact results and directed rounding by sign. Guard, sticky and retained low bit are tested for zero versus nonzero. These statements leave arithmetic pipelines, exception signaling and the choice of FCSR mode at call sites outside scope.

## VR4300

GPR access uses the low five bits. Reads of register zero return zero even for arbitrary backing data. Writes targeting zero leave the array untouched. Other writes preserve every other entry. The register helper preserves both PCs. PC setup specifies wraparound and clears the delay flag.

The branch helper uses the incoming pipeline PC, including when distinct from the issuing PC plus four. The target adds the signed 16-bit displacement scaled by four, modulo 2^64. Ordinary untaken branches keep the slot. Untaken likely branches skip it. JR and JALR take their target from the old register file, even when the link destination aliases the source. The link value uses the incoming pipeline PC plus four.

The ALU contracts cover the destination value for 24 decoded cases with a nonzero destination. Operands come from the incoming GPR array with register zero forced to zero, including aliases of the destination. The decoder helpers and GPR accessors have separate contracts.

| Dispatcher | Cases |
| --- | --- |
| Immediate | ADDIU, DADDIU, ANDI, ORI, XORI, LUI |
| SPECIAL arithmetic | ADDU, SUBU, DADDU, DSUBU, AND, OR, XOR, NOR |
| SPECIAL shifts | SLL, SRL, SLLV, SRLV, DSLL, DSRL, DSLLV, DSRLV, DSLL32, DSRL32 |

Word operations express the wrapped 32-bit result followed by sign extension. The logical shifts specify multiplication or division by powers of two, with counts taken from the instruction or masked source. Arithmetic right shifts, traps, overflow exceptions and the CPU step-to-dispatch path remain outside these destination contracts.

## RSP

* The GPR rules mirror the CPU at 32 bits. PC setup clears the low two bits, wraps in the 4 KiB instruction window and initializes the following PC. Unhalt clears the halted and broke flags.
* A byte access selects DMEM modulo 4096. Writes preserve all other bytes. Accumulator writes split the low 48 bits across three slices in the selected lane, preserve other lanes and leave all slices unchanged for invalid indices.
* Vector byte access selects the low five register bits and low four byte-index bits. Even byte addresses select the high byte. Writes preserve the adjacent byte, other lanes and other rows.
* The Window 19 review of VNULL seed retention motivated an identity check at the vector ALU dispatcher. For function 55 (VNOP) and 63 (VNULL), the complete RSP state at dispatcher return equals its input, for any initial accumulator and either timing mode. Instruction stepping, pipeline retirement and hardware timing are separate questions.

## Replay

Run `cargo-rattle prove --lib --no-cache` separately from `crates/bits`, `crates/vr4300` and `crates/rsp` in the pinned builder. The public AnTT discharges are in each crate's `proofs/Lib.antt`. Local library checks are preliminary. Rely on the whole-program audit and independent kernel checks for release claims.
