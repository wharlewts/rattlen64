# VI position pairs with the physical boot layout

This offline check asks whether the [registered position prediction](vipos.md)
transfers from the clean-room stub to the [equal-span study](viiso.md)
boot layout. The same assembly and position decoder apply. Each
observer is rebuilt with the discovery driver, the verified libdragon
stages and the ELF load envelope. Thus a changed outcome alone cannot
attribute drift to any one change in boot or link layout.

The package checks the boot reference and license against their known
digests, the complete 433-word VI kernel and its loop address, the boot
call, the 8 MiB gate, the case base and counts, and the VI call with its
delay slot. All four payloads and pre-challenge images are pinned in
[vipos_qualification_images.py](vipos_qualification_images.py). A
different compiler or linker can invalidate a pin. Review the layout
before comparing any such build. This tool has no device commands.

| Span | Header | Visits | Restore | Observer | ROM SHA-256 |
|---|---|---|---|---|---|
| 160 | 2900 | 2901–2916 | 2917 | normal | `aa1200b33429811196430c9ac05afc0f5ad7a566f8b411c8f6337e6ccf42a200` |
| 160 | 2900 | 2901–2916 | 2917 | silent | `7a91dd7005953322ea194467d618a705a490f8c4a252ad77aa82bdfffdb91120` |
| 240 | 2920 | 2921–2936 | 2937 | normal | `20162810792f7a411ccfba4d1887bf49dacca0cbe6236806271a516072c6fe64` |
| 240 | 2920 | 2921–2936 | 2937 | silent | `e93f9962a1b7ce5151f109d9ad9245fda6562c2a00b4490880d54af06af80725` |

Both observers publish 128 discovery records in order, comprising ten
header words, sixteen visits of seven words and six restore words. Normal
also publishes a checkpoint with the first 66 records. Silent omits it.
Each pair has a bundle manifest and one complete case inventory per image.
Keep images, challenges and raw logs in private scratch.

## Run offline

From this directory use the original verified reference and license,
and a runner with same-image warm primer support. Set `TMPDIR` to
private scratch outside the checkout. The two destination bundle
directories must be new.

```bash
set -eu
work=$(mktemp -d)
python3 -B -m unittest test_vipos_qualification test_vipos
for span in 160 240; do
    bundle="$work/vipos$span"
    python3 -B vipos_qualification.py "$span" build "$REFERENCE" "$LICENSE" "$bundle"
    python3 -B vipos_qualification.py "$span" verify-bundle "$bundle"
    python3 -B vipos_qualification.py "$span" model "$RUNNER" "$bundle" --warm --repeat 3 > "$work/$span.json"
done
```

Each model invocation prints its private evidence directory to stderr.
For a saved run, use the same runner file and span to reconstruct the
result from pre-run manifests and logs.

```bash
python3 -B vipos_qualification.py "$span" verify "$RUNNER" "$EVIDENCE"
```

The report keeps the [position model](vipos_study.py) JSON structure for
the archived reducer. Each span and binary gets 12 fresh challenges,
three per observer in each of default and pipeline modes. Default checks
controls only. Only pipeline results enter the signed bank contrasts,
including all 81 choices per interaction. Keep ±256 Count inclusive
and zero exclusion separate. A transport failure stops the run. Any
failed control in either mode gives an invalid result and nonzero exit.
Retain each span, observer, bank and binary separately.

Scope is warm `I_boot`, NTSC 8 MiB with no controller input, one same-image
primer per leg, k ≤ 50,000,000 instructions per primer and measured run,
120 host seconds per invocation, no new axioms. Timing remains UNPINNED.
The four interaction cells per span remain unresolved on hardware.

The portable build test checks the linked kernel, layout and control
instructions independently of the compiler's other emitted bytes.
Qualification still requires the exact payload and whole-image pins.
See [the frozen plan and two model batches](../../docs/validation/position-transfer.md).
