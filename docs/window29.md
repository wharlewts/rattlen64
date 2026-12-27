# Window 29 · The preceding read changes COP2 results

The six variable high words from [Window 23](window23.md) equal the
CRC32 of the preceding four-record checkpoint. This relationship held
for six new offset-zero runs on a different target register. The
checkpoint depends on the host nonce. Those twelve observations no
longer need an arbitrary high word to explain their variation.

## What changed on the console

Every entry below has three warm repetitions per layout. The linked
controls use an uncached, aligned sentinel at a03fd000 with words
deadbeef and cafebabe. LWC2 reads a word, then SD or SDC2 stores
register 10. The older lwfirst and lwnear layouts select register 9
for both operations. All values below are hexadecimal.

| Layouts | Load target and byte offset | Intervening input before LWC2 | Stored high and low |
|---|---|---|---|
| lwfirst, lwnear, samesd, samesc | Same, +0 | Checkpoint | CRC32, deadbeef |
| plussd, plussc | Same, +4 | Checkpoint | 4e363450, cafebabe |
| crosssd, crosssc | Other, +4 | Checkpoint | fedcba98, 76543210 |
| ldleft, lwleft | Same, +0 | LD or LW of opposite word into t3 | cafebabe, deadbeef |
| ldright, lwright | Same, +4 | LD or LW of opposite word into t3 | deadbeef, cafebabe |

The last four layouts were added after the checkpoint correlation.
All 12 runs matched the predicted change. They isolate the prior read
without requiring SDC2, since the final store is an ordinary SD.
The evidence supports a retained word from the other half of the
read path for these addresses. It does not locate a physical latch.

## Why instrumentation matters

The cartridge publisher verifies the checkpoint body through its last
word (CRC), then commits and reads the first word (4e363450). In the
logged T05 program the publishing loop loads t2 with LW at 80002028,
then stores it at 8000205c. The subsequent test uses LWC2 targeting
9 and SDC2 selecting 10, without first initializing t2. Reconstructing
the checkpoint from the first 38 records predicts the sign-extended
word at record 40 in all three logged captures. The three low words
are f71448b9, 850fd243 and f3cd23f0. All have bit 31 set, so these
three alone cannot establish behavior for positive values. The silent
build has a different instruction history and remains separate.

The emulator uses EMUX lines instead of cartridge publication. A
scratch implementation tracking uncached RAM and cart reads and
using GPR[rt] for SDC2 matched the final pair in the four prior-read
and two cross-register controls on first-run nonce replay. It missed
all four same-register checkpoint layouts. All ten full record sets
still differed. Keep the production COP2 behavior under investigation.
Hard-coding telemetry words would make the CPU depend on its observer.

## Scope and replay

[Observations](validation/window29-observations.csv) pin the 13 image
hashes, CRCs and stored pairs for 39 separately sealed runs. I_boot,
warm IPL3, 8 MiB, no input, 3-second capture wait, UNPINNED timing,
no added axioms. All 39 selected pairs agree with the conditional
prediction. The ten new layouts remain open for complete emulator
equivalence. No physical cold runs or general DMFC2 rule are claimed.

After validating manifests, nonce echoes, sequence and both raw copies
independently, use the original final window of a supported image.

```sh
python3 tools/external_suites/cop2_prior.py samesd "$RUN/window-a.bin"
```

The verifier reconstructs the preceding CRC from the final prefix,
without reading the predicted record to calculate it. The
[emulator digest table](validation/window29.csv) uses the
[Window 22 replay procedure](window22.md#replay) on ten images.
