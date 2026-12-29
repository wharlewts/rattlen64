# Count after an SP or MI write

**Offline preparation only.** No console session, hardware qualification,
service-time estimate or release change. All 22 primary hardware contrasts
per observer remain unresolved. This study changes the loader of the
[paired Count probe](drain_ip2.md). It keeps the assembly, timing candidates
and [historical predictions](../../tools/timing_candidate/drain-probe.json)
unchanged. Timing and retained state remain UNPINNED.

## Frozen scope

| Observer | Complete private image SHA-256 | Payload bytes | Checkpoint |
|---|---|---:|---|
| next_drain | `789613d929a7617e5cc08ffc83ed93b3e19e1c742fc95fdb0a2e625130038f71` | 21,840 | 50 records |
| next_drain-silent | `9148e31151aac1fa11c18175f649bc5adbc2f7b9f34f34655bfb2552bb447374` | 18,428 | none |

Both 1,052,672-byte images reproduced byte for byte locally with
MIPS GCC 12.4.0. [Packaging](drain_qualification_images.py) requires
the licensed libdragon stages, the ELF load segment at ROM offset
0x1960, the PI sentinel and the CIC-6102 checksums. The [word check](check_drain.py)
pins all 3,676 words from 0x80000690 through 0x80003ffc, including
dispatcher, fill instructions, branch delays, 48 timed windows and pads.
Kernel SHA-256 is
`4189a8fa469202d7606dec19cf2a6f3a3c637e285d9eab5d39efa07c15e54a2f`.
Only these complete images qualify for this comparison.

The two 87-word [probe_main](probes/next_drain_main.c) bodies begin at
0x80005540 and 0x80004a70. Seven words differ, the profile string address
and six logging call targets. The calls into the kernel at 0x8000568c
and 0x80004bbc both pass sp+24 in the delay slot. Each measurement
returns with unsigned Count subtraction in the delay slot after a NOP
following the final Count read. All samples precede publication.
[Normal display setup](common/vi_screen.c) clears VI_CURRENT, configures
scanout and draws the nonce **before** measurement. The silent display
functions return immediately. The normal checkpoint passes flag 1 in
the jump delay slot. The silent checkpoint is a return and NOP.

## Protocol and results

Each batch uses 12 distinct fresh model nonces, one per runner and observer.
The [overlap](../../tools/timing_candidate/rp-first.json) and
[wait-first](../../tools/timing_candidate/drain-first.json) binaries each
run phases 0, 3 and 6. Domain I_boot, 8 MiB, no controller input, pipeline
enabled. The [warm primer](../../tools/external_suites/warm-entry.patch)
runs the same image to EMUX exit and re-enters IPL3 with retained state.
The horizon is 50 million steps for the primer and another 50 million
for the measured leg, with 120 seconds per process. No hardware
axioms. This procedure does not model the instant of a physical NMI.

The primary contrast indices from the historical image remain **0–14,
18–23 and 26** in each observer. They cover SP with gaps 0–16, MI with
gaps 0 and 4, and MI with gap 8 and SP_STATUS read. Keep the other 14
as diagnostics. The interaction in Count ticks is the store-plus-read
delta minus store-only and read-only deltas plus the neither control.
Use the [original ordering and controls](drain_ip2.md). Preserve the
full six-bit readback including MI.VI, early and late IP2, pending SP,
mask and each of the four raw Count inputs. Reject invalid controls.

Freeze inclusive min/max ranges per observer, field, index and hypothesis
across the first two packaged batches. Derive interaction bounds from
the observed interactions. Combining unrelated raw extrema could invent
unobserved combinations. The [frozen table](drain_qualification_predictions.py)
encodes the changes relative to the original three-phase reference.
Its canonical JSON SHA-256 is
`25024f30baaf9d96d060c8f085bb8bed74602160985eafd91464621d7e8deec3`.
The same 22 interaction ranges separate in both observers. Do not choose
a phase, widen a range, discard a nonce or promote a diagnostic after
scoring. A value inside a range need not have occurred at a sampled phase.

Each batch produced 1,152 valid trials and 432 contrasts including 264
primary contrasts. No control failures. The table counts rows outside
the corresponding hypothesis's interval in at least one field.
Observer differences count changed raw Count values across 576 paired
positions per batch with different nonces.

| Batch | Historical trial misses | Historical primary misses | Packaged trial misses | Packaged primary misses | Observer differences |
|---|---:|---:|---:|---:|---:|
| Calibration 1 | 148 | 4 | 0 | 0 | 71 |
| Calibration 2 | 149 | 3 | 0 | 0 | 168 |
| Held out | 146 | 2 | 2 | 4 | 103 |

All contrast misses were primary. **The packaged intervals miss four
held-out interactions**, more than the historical two. In wait-first
silent phase 3 the raw Count at trial indices 33 and 34 was 21 against
20. Interactions 5, 6, 7 and 14 were 8, 6, 6 and 2, each one tick
above its bound. These misses stay open. The historical normal image
predicted MI.VI high on all 24 MI_INTR reads. Every packaged normal
run gave low, accounting for 144 historical trial misses per batch.
The silent observer also read low. Neither readback nor IP2 separated
the service hypotheses.

Observer and repeat drift are confounded by nonce and prior state.
In [publication](common/n64p.c), the CRC loop branches on data that
includes the nonce. Primer duration can vary before the measured
re-entry. The normal image also draws the nonce. These are possible
contributors, with no unique cause established.

## Reproduction

Run from `tests/hw_probes`. Use new private directories outside the
checkout. The following commands operate offline. The tests and range
listing need no licensed input.

```sh
python3 -B -m unittest test_drain_ip2 test_drain_qualification
python3 -B drain_qualification.py ranges
python3 -B drain_qualification.py build "$ROM" "$LICENSE" "$BUNDLE"
python3 -B drain_qualification.py predict "$BUNDLE" "$FRESH" \
    "$OVERLAP0" "$OVERLAP3" "$OVERLAP6" "$WAIT0" "$WAIT3" "$WAIT6"
python3 -B drain_qualification.py verify "$FRESH"
python3 -B drain_qualification.py archive "$FIRST" "$SECOND" "$HELD"
```

`predict` writes each model plan before execution, then saves a compact
result and log digest. `verify` recomputes comparisons from those private
results. Either exits nonzero for any packaged range miss. Miss tuples
give index, value, lower bound and upper bound. `archive` verifies the three
original private batches, including distinct nonces and log digests,
pinned result and auxiliary digests and reconstruction of all frozen intervals.
Fresh results need not match the archive. The summaries alone cannot
authenticate the discarded raw logs. Keep ROMs, private outputs and
actual nonces out of git.

## Future capture gate

Only the lab coordinator may schedule an authorized session under the
exclusive lab lock after normal transport qualification. No device
command, dispatch registration or automated retry is supplied here.
Keep three normal then three silent warm resets in order. Require one
source and toolchain, Expansion Pak, no controller inputs, a pre-run
manifest with exact image, source commit, diff hash, cases and a fresh
ledger nonce per reset. Never substitute a model nonce or pool cold boots.

The coordinator must verify direct boot and observe upload, ROM-write
enable, cleared headers in all three cart slots, independent nonce
readback at 0x03f00fc0 and only then reset. Preserve the two independent
24 KiB cart SDRAM reads and the RTSP-over-TCP frame with dimensions.
Keep existing stream ownership. Stop on a failed gate and retain the
first discrepancy. No SI commands occur in the measured kernel.

```sh
python3 -B drain_qualification.py audit "$BUNDLE" "$N1" "$N2" "$N3" "$S1" "$S2" "$S3"
```

The [auditor](drain_qualification.py) checks stage and host identities,
dual reads, PNG framing, 98 ordered discovery records, echo on every row,
trailer, CRC and warm header. The even checkpoint must match the first
50 records exactly on normal. Require zero unused headers. Entry, trial
and cleanup controls must pass before comparison. The auditor reports
both hypotheses for every reset, primary misses outside both, repeat
drift and corresponding observer differences. Drift or lack of a single
hypothesis covering every checked interval causes nonzero exit. No vote.
A clean result establishes only consistency within these intervals.
Manifest timestamps, global nonce freshness and physical ordering require
independent lab records.
