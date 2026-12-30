# Wave 4 archived silicon discovery

The archives cover seven probe pairs in the `I_boot:ipl3_warm_8mb` domain
on physical N64 with an Expansion Pak, warm reset and no controller inputs.
Each included capture had a pre-run manifest, a nonzero host nonce echoed in
every record and a strictly increasing sequence starting at 1. The ROM digest
was checked against the archived image. The horizon is the complete
instrumented guest sequence through the final observation, as shown by the
word count in the table. These are finite measurements on those images and
that boot configuration. The comparison uses the original guest prediction
word, which is a historical model output.

| Profile | Normal / silent captures | Words | Stable words | Different values by observer build | Unresolved words |
| --- | ---: | ---: | ---: | ---: | ---: |
| `next_tiebreak3` | 3 / 3 | 45 | 31 | 13 | 33 |
| `next_tiebreak4` | 3 / 3 | 99 | 99 | 0 | 33 |
| `next_tiebreak5` (fresh capture set) | 3 / 3 | 93 | 93 | 0 | 73 |
| `next_tiebreak6` | 3 / 3 | 101 | 101 | 0 | 71 |
| `next_tiebreak7` | 3 / 3 | 75 | 74 | 1 | 19 |
| `next_tiebreak8` | 2 / 1 | 57 | 47 | 10 | 16 |
| `next_timing_cal` | 3 / 3 | 85 | 53 | 20 | 50 |

A stable word has the same value in every included capture. A word is
unresolved when the captures vary or a stable observation differs from the
original guest prediction. The observer-build column compares the sets of
values from normal and silent captures. Different sets can arise from ordinary
run-to-run variation, especially with the small Wave 8 sample.

[Capture manifests](wave4-silicon-manifests.csv) identify the exact ROM SHA-256,
source commit and dirty diff SHA-256 for each archived run.
[Observations](wave4-silicon-observations.csv) give the hexadecimal words in
capture order, grouped by build. Each slash-delimited list has one value per
capture. The manifests contain identities only. The probe ROMs and raw capture
files remain in the hardware archive.

## Emulator replay

```sh
make -C tests/hw_probes wave4-discovery-images
python3 -B tests/hw_probes/run.py \
  --runner tools/nemu64_runner/target/release/nemu64_runner \
  --images tests/hw_probes/build/wave4-discovery \
  --discovery --group next_tiebreak3
```

The image target checks both rebuilt images against the SHA-256 of the
corresponding original linked MIPS kernel. The normal and silent images share
those words. The emulator run checks the nonce, sequence, record schema and
checkpoint. It prints the number of equal observations between the two build
variants and stores the full logs and run metadata. The default emulator
replay is cold. Pass `--warm` with a same-image warm-primer runner, or
`--pipeline` with a pipeline-capable runner. The seven discovery profiles
are explicitly selected one at a time. The fully asserted platform gate
covers the existing 55 pairs. The archived differences remain open where
hardware and model observations disagree.

The Wave 4 release-gate emulator binary (SHA-256
`eea986491c817a8e7440bd4dfe7aa45874c6aeb55188b32daa8e4efd56164551`)
completed six cold pairs with 498 equal normal/silent observations in each
timing mode. The cold `next_tiebreak8` replay reached the 50,000,000-step
budget before final telemetry in both default and pipeline timing. In default
timing the final PC was `0xFFFFFFFF800018A0`, inside the exception handler,
with EPC `0xFFFFFFFF80000CFC` and Cause `0x00000100`. That EPC is the
first diagnostic-disarm store after return in case 5203A, which sets the
software interrupt IP0 before executing ERET. Pipeline timing reached the
same EPC. Emulator runs record the ROM and runner hashes in the generated
evidence directory. The Wave 8 emulator result awaits reconciliation.
