# VI position crossover

The [packaged transfer](../../docs/validation/position-transfer.md)
changed both the loader and the linked discovery driver. This
offline diagnostic fills the other two cells of a 2×2 comparison
using the exact payload bytes from the original images.

| Loader | Plain linked driver | Driver built with N64P_OBSERVE |
|---|---|---|
| Clean-room stub | Original position study | `stub-observer` |
| Verified two-stage ELF | `elf-plain` | Packaged position study |

Normal and silent reporting are both present in every cell. The observer
build flag is separate from this reporting choice. Both plain and
observer drivers use discovery records directly. The normal checkpoint
is emitted after the measurements and the silent driver omits it.
All four configurations retain the same 433 measured instruction words
within a span.

The [builder](vipos_cross.py) checks the complete source image hashes,
both payload digests, linked boot call, memory gate, case layout and
kernel call. Each stub receives the flat observer payload at 0x1000.
For the ELF variant the verified stage bytes stay in place and a fresh
minimal ELF header at 0x1900 describes the plain payload at 0x1960.
The unused area before the sentinel is zeroed. Cartridge checksums are
recomputed. Complete crossover hashes, boot bytes, envelope and
discovery inventories are checked again before model execution.

## Private offline commands

Use the original [stub builds](vipos.md) and separately qualified
[ELF bundles](vipos_qualification.md). Use private scratch for `TMPDIR`,
inputs, output and logs. Keep all cartridge images outside the checkout.
From `tests/hw_probes`, choose a new directory for `CROSS`.

```bash
set -eu
python3 -B -m unittest test_vipos_cross test_vipos_qualification
python3 -B vipos_cross.py build "$STUBS" "$ELF160" "$ELF240" "$CROSS"
for kind in stub-observer elf-plain; do
    for span in 160 240; do
        python3 -B vipos_cross.py "$kind" "$span" verify-bundle "$CROSS/$kind"
        python3 -B vipos_cross.py "$kind" "$span" model "$RUNNER" "$CROSS/$kind" --warm --repeat 3 > "$CROSS/$kind-$span.json"
    done
done
```

Each invocation writes 12 private pre-run manifests and logs plus
`summary.json` under the directory printed on stderr. Use
`python3 -B vipos_cross.py "$kind" "$span" verify "$RUNNER" "$EVIDENCE"`
to recheck a saved study with the original binary. The image hashes
are available in each bundle manifest and through
`vipos_cross.pins(kind, name)[2]`. The summary is compatible with the
position reducer when supplied those image identities.

## Interpretation

For each fixed scheduler, phase, span, reporting mode and CPU bank,
retain the interaction interval for all four configurations. First
compare the two loaders for each fixed payload. Then compare the two
payloads under each loader. Report any disagreement across these
comparisons. A difference between the payload effects under the two
loaders indicates interaction. Boot includes differences in memory
initialization, loader execution and ELF framing. Driver changes also
alter link addresses. These comparisons cannot identify an individual
instruction or separate all timing causes. Fresh challenges can also
differ across runs. Compare drift within the two original batches before
interpreting small shifts. The existing thresholds remain fixed.

Scope is synthetic model execution of warm NTSC 8 MiB `I_boot`, no
controllers, one same-image primer and k ≤ 50 million instructions per
leg, with 120 host seconds per invocation. Use three fresh challenges
per mode and reporting variant, 128 final records each and a matching
66-record normal checkpoint. Default checks controls only. Pipeline
keeps all 81 combinations for each signed interaction. A failed control
blocks interpretation. No new axioms. Timing is UNPINNED. All four
cells per span per scheduler remain unresolved against silicon. This
tool has no live operations.

See the [frozen protocol and results](../../docs/validation/position-cross.md)
for the signed intervals and differences across the four corners.
