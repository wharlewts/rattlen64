# Separating jump destination from instruction gap

Preregistered before the first `next_align` capture. The [swapped schedule](swap_ip2.md)
tested whether results followed the caller slot or the gap. Each gap still
selected a unique jump target. Here, different gaps share a target and the
same gap uses three targets across three static builds. No code changes at
runtime.

## Scope

Use the [physical procedure](README.md#physical-builds-and-offline-comparison)
in discovery mode. One N64, 8 MiB with Expansion Pak, warm `I_boot`, no
controller requests, RSP halted and CPU interrupt delivery disabled. Take three
normal and three silent warm resets per pair. Retain source commit and diff,
ROM SHA-256, host nonces, order, failed attempts, per-run digests and every
observed difference. Model limits are 50 million steps and 120 host seconds
per run. No proof axioms apply. Before capture 120 trials per reset are
unresolved, 2,160 over 18 resets. The six images stay outside ordinary
regression totals.

## Fixed geometry

Use the [repeat schedule](repeat_ip2.md#registered-sequence) shifted by
140, 160 and 180 case IDs. Each image retains the original 40 caller PCs,
three passes, 14 I-line fills per call, SW at `0x80001788`, early Cause
read at `0x8000188c` and unmodified post-read observations. Each pass
contains eight each of A (SP ack 18), B (assert 18), C (ack 19), D
(assert 19) and eight controls. SP 16/24 and MI 18/19 controls occupy
the same slots in all three builds.

| Image | Cases | Signature case and word | NOPs before JR | JR PC | Target 18 | Target 19 |
|---|---|---|---:|---|---|---|
| next_align0 | 2640–2651 | 2652.0 = 0x414c4e30 | 0 | 0x8000178c | 0x8000184c | 0x80001848 |
| next_align1 | 2660–2671 | 2672.0 = 0x414c4e31 | 1 | 0x80001790 | 0x80001850 | 0x8000184c |
| next_align2 | 2680–2691 | 2692.0 = 0x414c4e32 | 2 | 0x80001794 | 0x80001854 | 0x80001850 |

Gap counts pre-JR NOPs, JR, one delay NOP and all landed NOPs before
MFC0. All four target addresses are in one I-line. See the [original
references](repeat_ip2.md#freeze-and-scoring) for I-cache and MI definitions.
Phase, latency and actual stalls remain UNPINNED. The observer instructions,
including the pre-store Cause read, stay fixed. The late read follows MI
traffic. This cannot determine interrupt delivery time or eliminate a
common observer effect. Moving JR also changes spacing from SW and the
branch PC. Cross-image comparisons necessarily use different resets.

## Predictions and holdout

The immediate model predicts the new early bit in all trials. Score every
full word against that model, reporting any mismatch outside bit 10 as a
context failure. Keep controls separate. A short SP 16 control is expected
to show the old level under the [prior freeze](../../docs/validation/architecture-freeze.json).
Do not fit a new threshold.

Use pad 0 as the reference for pad 1. Reserve pad 2 completely for
validation against pad 1. Freeze both rules before reading either result.
Match normal and silent separately by acquisition ordinal within variant.
Keep every pass separate, with no majority vote. For each of the 48
gap-19 SP rows per reset in the new image, use two predictions.

* **Gap** copies the previous image's same row and column, also gap 19.
* **Target** copies the previous image's gap-18 row at the same jump
  destination, direction, pass, block and five-column half. Pair C with
  A and D with B. For example 2680.3 uses 2660.3 for gap and 2660.0 for
  target.

Compare full words. A training context failure invalidates only the dependent
prediction. Count held context failures independently. Among context-valid
comparisons, report gap only, target only, both and neither. The first two
distinguish the rules. Zero separating rows leaves them indistinguishable.
Apply the same fixed analysis to both transitions. Report equal-gap 18
changes between images separately, including context errors. Retain
individual results even if restoration, observer or reset drift is evident.
One failure refutes that exact prediction in the measured scope. A score
advantage cannot identify a unique mechanism.

## Offline commands

From the repository root, set `REFERENCE`, `LICENSE`, `RUNNER`, `ROOT`
(private evidence location) and `WARM_RUNNER` for this machine.

```sh
make -C tests/hw_probes align-images
tool=tests/hw_probes/align_ip2.py
for p in 0 1 2; do
    python3 -B "$tool" "$p" model "$RUNNER" tests/hw_probes/build
    python3 -B "$tool" "$p" build "$REFERENCE" "$LICENSE" "$ROOT/p$p"
    python3 -B "$tool" "$p" model "$WARM_RUNNER" "$ROOT/p$p" --warm
done
```

The first model command uses the cold test stub. Use only the resulting
physical bundles for warm hardware runs. Each model call checks normal
and silent images in default and pipeline modes. Run the existing lab
capture procedure separately. Supply six capture directories in acquisition
order for each bundle. For example, with Bash arrays `captures0` through
`captures2` and a CSV inventory containing `block,group,bundle,capture`
in dispatch order, one block per group, use

```sh
python3 -B "$tool" 0 audit "$ROOT/p0" warm "${captures0[@]}" > "$ROOT/p0.json"
python3 -B "$tool" 1 audit "$ROOT/p1" warm "${captures1[@]}" > "$ROOT/p1.json"
python3 -B "$tool" 2 audit "$ROOT/p2" warm "${captures2[@]}" > "$ROOT/p2.json"
python3 -B "$tool" compare "$ROOT/inventory.csv" > "$ROOT/align.json"
```

Audit and compare emit the reduced words and scores before exiting 1
on any model differences. Treat a rejected capture or missing report as
invalid. Compare requires 18 unique nonces and one source identity.
In the result, `comparison.locations.by_gap` and `by_target` list failed
predictions, while `gap_only` and `target_only` identify sole matches.
