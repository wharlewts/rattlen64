# Fixed mutation sample after the 18 step cases

The [clean-room audit](../../docs/validation/console-audit.json) identifies the source
by its replay digest `57bacfa8b2041a0f3c5e16bab39414250b1448277d760404180ee6bec7fb5914`.
Both kernels checked 8,912 modules each, including 2,705 console modules.
The allowed axioms are `Prim.Axiom.ac` and `Prim.Axiom.lem`. The audit
rejected all 25 standard changes. The separate experiments below use
isolated proof jobs or native executions. They add no proof assumptions.

## Same edits, new contracts

[Replay](replay_sample.py) matched all 110 edits from the
[fetch sample](fetch-rerun-mutants.json) at `8a05297`, seed 20261228.
It compares the function body after masking strings and comments,
the statement position within it, the file, function and both sides of
the edit. Original contract groups stay fixed. The mutation tool's
different tree hashing convention gives
`8f1ddd27b64dfda5d2129c2e10ce00649e918b4902cb81c5d7a545d4a071ef67`.

| Source | Rejected | Survived | Equivalent | Invalid | Timeouts | N64 rejected |
|---|---:|---:|---:|---:|---:|---:|
| [Fetch](fetch-rerun-results.jsonl) | 46 | 61 | 1 | 2 | 0 | 1/10 |
| [18 cases](pinned-release.jsonl) | 52 | 55 | 1 | 2 | 0 | 7/10 |

Both unmodified jobs passed. The denominator of 107 excludes
[rcp_dma-N3](equivalent.json) and two invalid edits, cache-E5 and
vr4300-E3. All six verdict changes were N64 rejections. E4 was
already rejected. This is a compiler rejection score. Four rejections
(cache-E3, cache-N1, cache-N5 and history-E4) include references to
generated fields that disappeared. A failed tactic or a broken proof
reference alone gives no concrete counterexample.

The [ten native observations](n64-release.json) reproduce the
[original inputs, values and scope](n64-replay.md#concrete-inputs-and-observations).
All 110 measurements matched the predicted pattern. Each edit changed one
selected observation and preserved the other nine. No hardware, commercial
ROM or boot reachability claim is involved.

| Change | Proof outcome and scope |
|---|---|
| E2 | Rejected at SP DMA synchronization. The halted-state frame catches the inverted test. The running RSP byte observed in the witness still needs its own transfer theorem. |
| E3, E4, E5 | Rejected at Joybus initialization, pad bounds and Random respectively. |
| N1 | Rejected at the cached service contract. A hit must preserve timing state. Miss latency remains UNPINNED. |
| N2 | Rejected at the halfword read contract. Uncached RDRAM and live SP memory have separate conditions. |
| N4 | Rejected at the IPL3 copy contract. The one-byte copy must preserve the next byte. |
| E1, N3, N5 | Survived. The stale decoded instruction, floating-point issue timing and Compare issue timing remain exposed. The cycle counts are UNPINNED. |

## Independent controls

The [25 deliberate LW and SW edits](bugs-release.jsonl) had two passing
unmodified jobs and 25 rejections. Each produced a [concrete wrong
result](../lw_sw_witness/mutant-results.jsonl) on the original sixteen
synthetic states. The I-cache bypass diagnostic includes generated field
references. The behavioral comparison establishes the wrong result
independently. The [replacement fixtures](../../docs/spec/toplevel.md)
add 23 states and 61 targeted variations with both expected differences
and unchanged outputs checked. The [44 cache controls](../../docs/validation/cache-release-controls.json)
check specific diagnostics. These sets overlap in subject matter and
should be reported separately.

## Reproduction

Use Rattle preview.3 at `5e4eded2ac5599c3f13a62d70219694c4853e85e`
from the repository root. Each run needs a new output file because
the worker skips completed IDs. Seven CPU workers ran the sample and
five ran the deliberate changes. No GPU was required.

```sh
set -eu
d=$(mktemp -d)
t=tools/proof_mutation
git archive 8a05297 crates | tar xf - -C "$d"
python3 -B "$t/replay_sample.py" "$d/crates" crates > "$d/pinned.json"
python3 -B tools/lw_sw_witness/proof_plan.py > "$d/bugs.json"
for run in pinned bugs; do
  workers=7
  if [ "$run" = bugs ]; then workers=5; fi
  python3 -B "$t/mutate.py" run --crates crates --mutants "$d/$run.json" \
    --workers "$workers" --scratch "$d" --out "$d/$run.jsonl"
done
python3 -B "$t/mutate.py" score --mutants "$d/pinned.json" \
  --results "$d/pinned.jsonl" --equivalent "$t/equivalent.json"
python3 -B "$t/n64_replay.py" --workers 4
python3 -B tools/lw_sw_witness/run_mutants.py "$t/lw-sw-mutants.json" "$t/fetch-mutants.json" --workers 4
```
