# Window 22 · When Count sees a fetch stall

The same four intervening NOPs gave Count 1 or 22 depending on where
the read fell in a 32-byte line. The unfilled transition was between
0x80000b34 and 0x80000b38. Moving the write together with the reads
preserved spacing. The store at 0x80000b40 stayed fixed.

## Case 2000, record 0

Each console Count below repeated three times on warm reset. The two
published emulator columns also agreed between cold and experimental
warm entry for this field. Lookahead is a rejected warm experiment.

| Layout | Count write | Count read | Fill I at b40 | Console | Default | Pipeline | Lookahead |
|---|---|---|---|---:|---:|---:|---:|
| base | b20 | b38 | no | 22 | 5 | 1 | 24 |
| right | b24 | b3c | no | 22 | 5 | 1 | 24 |
| rightfill | b24 | b3c | yes | 1 | 5 | 1 | 1 |
| left | b1c | b34 | no | 1 | 5 | 24 | 1 |
| leftfill | b1c | b34 | yes | 1 | 5 | 24 | 1 |
| hold3 | b24 | b38 | no | 22 | 4 | 0 | 23 |
| hold3fill | b24 | b38 | yes | 0 | 4 | 0 | 0 |
| hold2 | b28 | b38 | no | 21 | 3 | 0 | 23 |

Cause was sampled one instruction earlier. Console and pipeline IP7 were
set for the five k=4 layouts and clear for k=2 and k=3. Default set IP7
throughout. The first base run after qualification returned 0x8020, then
0x8000 twice, including after checkpoint recovery. This affected five raw
Cause fields in 2000 and 2010. Its provenance remains open. Preserve the
[previous neighbor observation](window20-warm.md) of 22, 22, 59 as well.

In the pipeline trace, b38 sampled 1 before the miss. The b40 store
consumed 87 clocks on base versus 41 with the target filled. The first
extra service was at b40. On left, b20 took 47 clocks after the write
at b1c. Both observations follow the emulator's demand fetch rule.
They do not directly measure silicon fetch requests.

For a falsification test, request and fill the next cached KSEG0 line
when the current PC is at offset 24, using the existing miss service.
This moved the discontinuity and missed both held-out counts. All 24
complete traces still disagreed with the console in each mode including
the experiment. A next probe should move the result stores off the
boundary and retain the same read PCs to separate fetch and store overlap.

## Replay

[Image identities and output digests](validation/window22.csv) cover
14 linked layouts. Use the original local images and a disposable
checkout. The table records SHA-256 over the ordered big-endian aux and
detail pairs. The reader separately checks the envelope, all case IDs,
assertions and checkpoints. These are regression expectations for the
measured emulator builds. A difference needs review even if it removes
a discrepancy with silicon.

```sh
python3 tools/external_suites/differential_replay.py "$COLD" "$IMAGES" docs/validation/window22.csv
python3 tools/external_suites/differential_replay.py "$WARM" "$IMAGES" docs/validation/window22.csv --warm
```

Build the warm runner with [the primer patch](../tools/external_suites/warm-entry.patch).
For the optional diagnostic trace apply [this patch](../tools/external_suites/fetch22.patch)
after the primer, rebuild and run a staged image with
`50000000 --pipeline --timer-trace`. Line 90 is the b40 cache index.
The trace logs pre-step readiness, Count phase, elapsed clocks and t2
after retirement. The diagnostic build is excluded from the digest table.

Windows 22 and 23 use I_boot, 8 MiB, idle controller with no queued
input, fixed diagnostic code and a unique host nonce per run. Console
attempts used direct ROM boot, warm reset and a three-second collection
wait. The preceding work was qualification, layout tests, RSP and COP2
tests with recovery controls. The emulator used 50 million steps per
phase, with an optional same-ROM primer retaining RCP and RAM. Warm IPL3
re-entry omits timed NMI. Timing is UNPINNED. No new axioms. All physical
cold triples remain pending. No correctness claim extends beyond these
images and observations.

## First use and interrupt history

The [warm observations](validation/window22-observations.csv) give
hexadecimal fields keyed by layout and run. For 2020, 2023 and 2026,
the upper half of record 1 aux contains the target delta at offsets
2, 3 and 4. The lower half is the independent twin snapshot. Gap
controls hold MTC0 Compare at 0x80000744. The original and its
swapped-add control retain 0x80000740.

| Source and first use | Console target deltas | Console twin at 3 | Console polls at 2, 3, 4 |
|---|---|---:|---|
| MFC0 Count, gap 0 | 1, 2, 3 | 3 | limit, limit, immediate |
| MFC0 Count, gap 1 or 2 | 2, 3, 4 | 3 | limit, limit, immediate |
| Copy the previous Count snapshot, gap 0 or 2 | 2, 3, 4 | 3 | limit, limit, limit |

The limit was 4,096 polls. Both emulator paths produced 2, 3, 4
in all these layouts. Default returned twin 6 and pipeline returned 4.
Gap 1 delayed the first use without swapping add operands. The
previous swapped-add control also moved the console delta to 3 at
offset 3, with a different poll result. The register-copy substitution
uses an older sample. It isolates arithmetic dependence but cannot
predict the same poll phase. Test another consumer opcode before
generalizing the immediate-use effect. The independent prefix in
reg0 returned 22, 22, 23. The final run also differed in elapsed poll
time. All three observations remain in the record.

Replacing only the Compare acknowledgement at 0x80000d78 with a
NOP retained all eight orders and both SW1 captures per order.
Across all 42 console runs, case 2015 record 0 detail had IP7 set
after the minus-four restore and both EPCs were 0x8000131c. Pipeline
reproduced the EPCs but missed IP7. Default set IP7 but reported
0x80001318. Move acknowledgement across the restore itself in the
next test. None of the 42 full console record sets agreed with
either emulator mode. Ten of the 28 within-layout comparisons to
the first run differed. No production timer change was accepted.
