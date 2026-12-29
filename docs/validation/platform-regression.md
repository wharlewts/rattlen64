# Platform regression on one N64

For probe source `cb671507be25eccf6a940f397eace788bff82ef8`, **641 of 646** distinct
warm-reset observations agreed with both model modes. Five unresolved
observations involve the same interrupt path. Keep dependent timing claims
on hold. The results do not establish a general delay or a proof.

See the [follow-up campaign](platform-followup.md) and [coverage review](platform-review.md).

## Where the console diverged

With a software SP interrupt pending, the probe clears the SP mask via
MI_INTR_MASK, inserts a controlled number of NOPs and reads CP0 Cause.
The model reports IP2 clear at every tested gap.

| Case and zero-based word | NOPs | Console Cause & 0x400 | Model |
|---|---|---|---|
| 1037.2 | 2 | 0x400 | 0 |
| 1100.5 through 1103.5 | 0, 1, 2, 3 | 0x400 | 0 |
| 1104.5 through 1107.5 | 4, 8, 16, 32 | 0 | 0 |

In the sweep, the SP source remained pending, mask readback showed SP
disabled and a later Cause sample was clear. Each result repeated in
three normal and three silent runs. The [linked instruction check](../../tests/hw_probes/check_ip.py)
pins the original sequence and the store offsets. Vary independent ALU
instructions and instruction-cache placement before attributing the result
to elapsed cycles, MMIO completion or the CPU interrupt sampling point.

## Evidence and bounds

* The [model inventory](platform-model.csv) identifies each base image by
  SHA-256 before nonce injection and gives the step horizon reached per mode.
  The 96 DGX jobs cover 24 emulator images and 24 physical-format images
  in default and pipeline modes. The 12 emulator pairs passed 707 checks
  per set. Physical-format builds include assertion and discovery versions
  of SP. Each model leg had a 50 million step limit and 120 second timeout.
  Cold emulator entry uses a stub. The separate experimental
  [warm entry](../../tools/external_suites/warm-entry.patch) primes the same
  image and retains RDRAM and RCP state.
* The [warm summary](platform-warm.json) lists the normal and silent base
  hashes in order, frame dimensions, record horizon, observed SHA-256 and
  all differences. Digests cover concatenated big-endian 32-bit output words.
  The [host test](../../tests/hw_probes/test_evidence.py) reconstructs both
  digests. Raw captures and images remain outside Git.
* The domain was `I_boot`, 8 MiB with Expansion Pak, no controller input.
  Only the emulator exercised the 61 SI records with a synthetic neutral
  controller on channel 0 and no Pak. No cold physical boots were sampled.
  Warm resets retain RCP state. No formal axioms were used.
* Each of 11 physical groups contributed six accepted runs, 3,876 words
  total. The host waited three seconds after reset before collection.
  The [pair audit](../../tests/hw_probes/audit_pair.py) checked manifests,
  nonce uniqueness, sequence, image identity, paired reads and repeat
  agreement. Two attempts were excluded. The initial SP assertion stopped
  at record 33 of 42 and one VI attempt lost its video capture. Complete
  SP discovery runs and a fresh VI run supplied the accepted records.
  A successful discovery capture can contain a disagreement.

See the [probe guide](../../tests/hw_probes/README.md#platform-regression-pair)
for the manual references and separate build and audit commands.
