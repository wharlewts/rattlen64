# Dirty replacement with MI Repeat armed

The release proves six additional one-instruction cases. Both LW and SW
cover uncached KSEG1 fetch, cached KSEG0 hit and cached KSEG0 miss.
The original 30 cases and the new six have different premises.
No hardware match, general game correctness or timing result follows.

## What is proved

The [step contracts](../../crates/n64/src/lib.rt) and
[predicates](../../crates/n64/specs/Lib.antt) use the same quiet, untimed
kernel assumptions as the [original cases](../../docs/spec/toplevel.md).
The access is an aligned cached word in the RDRAM region, with bit 7
of MI_MODE set and an existing, valid, dirty D-cache entry with a
different tag. The instruction is selected before writeback. An I-cache
hit may be stale. A miss fills from the earlier bytes. The D-cache
allocation uses the bytes after writeback. LW sign-extends the loaded
word for a nonzero destination. SW replaces four bytes in the new line
and marks them written. Both account for writeback and refill counters.

When the evicted physical base is below 0x03F00000, the model consumes
the arm bit. It uses the second doubleword of the victim repeatedly for
one plus the low seven count bits, wrapping within its 2 KiB row.
The memory statement is limited to installed bytes and preserves the
other bytes. The conditional clause leaves out-of-region writeback open.
See the [earlier model assumptions](repeat-lw.md). No additional axioms
or execution changes. The theorem has no cartridge, controller or reset
input. Its horizon is one step from a state satisfying the predicates.

## Independent checks

* [24 synthetic programs](repeat-programs.json) cross three fetch modes,
  two instructions and four aligned offsets. [Guest encoding](repeat_program.py)
  and [Rattle setup](repeat_paths.rt) start from I_synthetic via
  PowerOn::ntsc_4mb at 0xA0001000, no controller. The 22-step setup
  takes two more steps for the hit. The target and MI readback yield
  horizons 24 and 26. The dirty victim overlaps the instruction. In
  the hit case, the other opcode is placed in memory after priming.
  All 24 setups passed. All six [executable edits](repeat-paths-results.json)
  changed exactly the predicted observations.
* [84 additional states](repeat_boundaries.md) exercise injected address
  boundaries and register zero. These are separate from the setup paths.
* [Proof controls](repeat-paths-proofs.json) used two intact checks,
  six edits on each of two trees and nine earlier edits on the new tree.
  The three store errors proved on the single-case tree and failed at
  the SW obligation on the expanded tree. All nine earlier controls
  still failed. Three instruction-fetch edits on both trees yielded
  diagnostics outside the strict classifier. **Six proof outcomes remain
  unclassified.** Their concrete effects do not earn proof credit.
* The [release audit](../../docs/validation/console-audit.json) records
  the independent full rebuild and both kernels. The targeted controls
  below use fast proofs only. All physical comparisons remain open.

Run from this directory with the repository toolchain. Keep the fresh
logs directory outside the checkout.

```sh
python3 -B repeat_program.py
python3 -B run_repeat_paths.py
python3 -B repeat_boundaries.py
python3 -B prove_repeat_paths.py "$LOGS" --workers 2
python3 -B -m unittest test_repeat_paths test_repeat_boundaries
```

The [first](repeat-step.patch) and [second](repeat-paths.patch) diffs
reconstruct both earlier trees in temporary directories by reversal.
The archive check pins all three digests and compares executable source
lines, so historical verdicts retain their original source locations.
