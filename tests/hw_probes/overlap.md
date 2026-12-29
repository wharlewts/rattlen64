# SI busy read regression, offline model only

**Do not deploy this experiment to a console.** It has no physical
registration or normal regression entry. Only the silent EMUX build is
supported. The C entry requires EMUX and 8 MiB, and the pinned assembly
checks EMUX again before touching SI. There is no hardware package or
cart publication path in the experiment. The full image hash covers
the emulator stub, common transport and linked code.

## Reproduce

From the repository root, use a cold NEMU64 runner. Optionally supply a
second runner built with the [same-image warm primer](../../tools/external_suites/warm-entry.patch).
Omit the warm option if that runner is unavailable. Use a fresh output
directory. The CLI builds in temporary storage, checks the image before
execution and removes it when finished.

```sh
python3 -B -m unittest discover -s tests/hw_probes -p test_overlap.py
python3 -B tests/hw_probes/overlap.py --runner "$COLD_RUNNER" \
    --warm-runner "$WARM_RUNNER" --output "$NEW_DIRECTORY"
```

The [checker](check_overlap.py) requires all 281 linked words, symbol
positions, disassembly and emulator image SHA-256
`284ae741fd245f8028b7af9874dd8f701309113173e9744de1713752ca72c197`.
A different toolchain or boot stub can change this hash. Treat a changed
image as unreviewed. The CLI uses the standard runner's nonce, CRC,
sequence, memory, reset and completion checks. Each leg records metadata,
a log and the 32 observations in the N64P auxiliary field. The summary
includes the base image, runner and log hashes, nonce, actual steps,
differences and unresolved word count.

## Scope and controls

I_boot in the software model only, 8 MiB, no controller input, default
and pipeline modes, 50 million guest steps and 120 seconds per attempt.
Timing is UNPINNED. No formal axioms or hardware measurements are involved.

All transfers are 64-byte PIF-to-RDRAM reads from `0x1fc00000` through
`0x1fc0003f`. This selects the [model's synthetic zero-filled region](../../crates/rcp_dma/src/si.rt)
outside PIF RAM. It bypasses [armed controller processing](../../crates/n64/src/mem.rt)
even if a previous controller transaction was armed. The guest issues
no PIF writes, controller requests or persistent writes. Sample contents
stay in scratch. The only payload observation is a nonzero flag.

The control and trial destinations are aligned physical addresses
`0x002b0100` and `0x002b0200`. Each is initialized to sixteen all-ones
words with guards immediately outside the range. The kernel checks guards,
idle and IRQ state, address readback, transfer completion, both interrupt
indications, every payload word, guards again and acknowledgement.
Only successful control completion permits the second trial.

The trial starts one read and samples masked SI_STATUS. Only an exact
DMA_BUSY value of 1 permits one additional request to the same source
and destination. There is no intervening address write. A busy sample
does not itself prove that the engine stayed busy through the second
store. The same destination cannot distinguish all possible execution
orders. [The timed model](../../crates/n64/src/ports.rt) rejects a request
while its countdown is active and sets bit 3. An acknowledgement clears
the IRQ and leaves that error bit alone. The model has no SI abort
operation. **A bounded wait cannot guarantee recovery from a wedged
engine.** Every failure bypasses further DMA and enters a separate
16,384-poll drain, unconditional acknowledgement and final readback.
An exhausted drain, residual busy flag, pending interrupt or unexpected
observation invalidates the leg and stops subsequent runs.

## Predictions fixed by model mode

| Entry and execution | Expected result |
|---|---|
| Cold default | Both first reads complete immediately. No extra request. |
| Cold pipeline | One successful control. Trial STATUS goes from 1 to 9, then 0x1008 at completion and 8 after ACK. |
| Warm default | Same-image primer leaves bit 3 clear. Same result as cold default. |
| Warm pipeline | Primer leaves bit 3 set. The measured run refuses both transfers and acknowledges on exit. |

A matching refused entry tests the refusal path only. It provides no
additional overlap observation. None of these results identifies what
set bit 3 in [previous warm captures](../../docs/validation/architecture.md).

## Records and failure stages

| ID | Indexed observations in order |
|---|---|
| 2800 | Completion or stage, entry SI and MI, SI and MI after initial ACK |
| 2801 | Control address, first STATUS, reissue indicator, next STATUS, completed SI and MI, two guards, nonzero flag, address again, acknowledged SI and MI |
| 2802 | Same fields for the busy trial |
| 2803 | Residual busy mask before final ACK, final SI and MI |

SI_STATUS is masked by 0x100b and MI_INTR by 2. A completed run reports
0x4f564c31. Unreached records remain 0xdeadbeef. Entry bit 3 gives stage
1, entry idle timeout 2 and initial acknowledgement failure 3.
For control add 10 to the following offsets and for the trial add 20.
Offset 0 checks initial guards, 1 readiness, 2 programmed address, 3
early control error (control only), 4 timeout, 5 completion and IRQ,
6 returned guards, 7 nonzero payload, 8 final address and 9 acknowledgement.
All four waits have at most 16,384 polls each.
