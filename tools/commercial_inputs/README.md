# C1 commercial input check

Run from the repository root with Python 3.10 or later. Keep the output in
a private scratch directory. The input check performs no replay or scoring.

```sh
python3 -B -m unittest discover -s tools/commercial_inputs
python3 -B -m tools.commercial_inputs --fleet "$FLEET" --roms "$ROMS" \
    --pads "$PADS" > "$PRIVATE/inventory.json"
```

The fleet directory must contain the [C1](../../_bmad-output/initiative-rattlen64-full-completion/release-ledger.md#c1--commercial-scoring)
`results_317.json`, `run_fleet.py` and a zero-byte `empty.pad`. ROM names come
from the pinned manifest. Each TAS pad is named `<slug>.pad` with four bytes
per sample. The default pads directory is `tas_full_library/inputs` beside
the fleet directory. The verifier hashes the fleet script and parses the
`classify_game` syntax tree without importing or executing it. Every status
branch must match the local function after dropping the diagnostic strings.

The original manifest predates full SHA-256 coverage. The additional
`IDENTITIES` digest pins the observed local inventory for all 317 entries.
It covers the UTF-8 JSON list of `_read_game` identity records in original
manifest order, sorted keys, two-space indentation, no final newline.
The verifier recomputes it from ROM and pad bytes every time. Optional
`--identities` also checks an existing private copy. An absent or mismatched
required file blocks the run. Treat any failure as a subset or invalid
inventory and withhold library scores.

## Observer integration

Call `tools.commercial_inputs.validate_inputs(fleet, roms, identities, pads=pads)`
with `Path` arguments. Omit `identities` if no saved inventory is available.
Only select diagnostic cases after the full call succeeds. Keep the returned
dictionary private because it includes file paths and original manifest rows.
Use each record's `rom`, `pad`, `tv` and `eeprom` for the runner. Pad size is in
bytes. Use `classify(row)` on complete, validated runner telemetry, including
`cic` and string-keyed `exc_counts`. Recheck input identity before accepting
a receipt. The CLI emits only input metadata and historical references.

Use default functional mode, synthetic 8 MiB IPL3 via
`PowerOn::ipl3_8mb_for_rom(&rom)`, controller mask 1, TV 1 and 4 kbit EEPROM
except for the four Wave 5 PAL handoffs (TV 0) and the established Mario
Party 3 16 kbit configuration. Preserve the unknown CIC label and the core's
fallback seed 0x3f. Historical status joins the original, Wave 4 and Wave 5
rows in that order, preferring Wave 5 configuration trials over baseline.
Log hashes are historical CSV references only. No original log is inferred
for titles outside those reruns.

Story 2.4 uses 20 million steps for first divergence, then the full horizon
of one billion cycles or 10,000 VIs, whichever comes first. Retain original
labels separately from confirmed interrupts. Story 2.5 needs unique full
receipts for all 62 streams and 255 attract cases on the frozen candidate.
Record active, clean, strict gameplay, polls and consumed samples separately.
A stream on disk provides no evidence of controller playback.
