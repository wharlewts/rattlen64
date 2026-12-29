# Isolating the first SP command after a common primer

**Switching only the first command pair reversed the first IP2 bit in
216 of 216 paired model runs.** The seven incoming reference words,
all 120 issue residues and the other 119 bits stayed equal. The
prediction of equal total instruction counts failed in every pair.

In the [two-image test](sp_polarity.md), 105 of 108 ACK/assertion
pairs differed before dispatch. Here each pair runs a single image
twice, including the same primer. The first arm runs unchanged. In
the other arm the [host patch](../../tools/timing_candidate/sp-flip.patch)
interchanges the already loaded SP setup and timed commands in
registers t8 and t6 immediately before the first call at 0x800006d8.
It leaves the argument instructions, simulated time and all other
registers alone. Later calls at trials 40 and 80 retain their original
commands. A host register substitution without elapsed time is an
explicit synthetic assumption. A physical guest cannot make that
change for free.

## Scope and frozen checks

The [plan](sp-flip-plan.json) was frozen at SHA-256
`fb7aae334b081f3f8e1dbb006721da7f520ca13870042c91bd9ac7132988f389`.
Use ordinal 22 and the 36 clock images in the
[previous plan](sp-polarity-plan.json), in its order with status
images omitted. It contains the image SHA-256s. The new plan records
the six runner hashes. Pair order is overlap then wait-first, origin
0, 3, 6, delay 0, 1, 2, gap 17, 18, 19, original ACK then assertion,
normal then silent. Synthetic warm I_boot, NTSC 8 MiB, no controllers,
pipeline, 50 million steps per primer and warm leg, 120 seconds per
invocation. Only the warm leg is scored.

The [receipt](sp-flip-results.json) records 432 runs. All 216 pairs
matched the predicted first issue residue and both early bits. Each
intervention logged exactly one command swap before the timed store.
The two arms agreed on primer length, reference words, first store
step and clocks, issue sequence and all later bits. Setup, MI mask,
queue deadlines, signature, resident context and control checks
passed. The origin inferred from guest deltas agreed in all runs.
Reversing polarity adds no separation to the earlier first-bit
patterns. Neither policy is identified at origin 6 by that test.

## Why total instruction counts changed

The treated arm executed between 339 fewer and 407 more guest
instructions. We repeated the run and retained the timeline digest
of all 480 samples per leg. The earlier receipt fields reproduced
exactly. Sampled step, CPU cycle, master tick and Count were equal
through the last Cause read in all 216 pairs.

After the measurement the [guest reporter](common/n64p.c) computes
a CRC-32. Its linked loop conditionally executes one XOR instruction.
Changing the first word can change many branch outcomes. The
[post-hoc check](sp_flip_steps.py) reconstructs the discovery
records, including the original guest expectation in the detail
field, and counts these conditional instructions. It checks each
computed CRC against Python's standard library. Normal runs include
a checkpoint at 48 records and a final packet at 128. Silent runs
only include the final packet. The difference in conditional
instructions accounts for the total step difference in all 216 pairs,
with zero residual. This explains the failed prediction and does
not establish why the earlier two-image references differed.

No new proof assumptions or hardware runs. Timing stays UNPINNED.
The 38 historical hardware misses and three colliding observations
remain unresolved. Keep the observer offline. A next model test could
alter only the primer's reporting work and leave the measured guest
identical to isolate carryover into the reference words.

## Reproduction

From this directory, the public check needs Python. For full replay,
apply the host patch to the six queue runner sources in the
[polarity test](sp_polarity.md). Name the binaries sp0, sp3 and sp6
under overlap and wait subdirectories. Keep original private packages
outside the repository.

```sh
python3 -B sp_flip_check.py
python3 -B -m unittest test_sp_flip
python3 -B sp_flip_plan.py "$BINARIES" | cmp - sp-flip-plan.json
python3 -B sp_flip.py "$CARRY" "$BINARIES" | cmp - sp-flip-results.json
```
