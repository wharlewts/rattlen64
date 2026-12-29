# Reproduce the complete DP queue panel

The candidate is separate from the shipped console model. It pairs
the corrected device and retirement schedule with optional contracts.
The last four overlays add 26 postconditions across the N64 and RDP
crates plus AnTT arithmetic, memory and interface proofs.

| Stage | Additional scope |
|---|---|
| [Occupied bits](dp_queue_bits.md) | No stale markers above the occupied depth, preserved older bits, first marker |
| [Opcode provenance](dp_queue_opcode.md) | XBUS and RDRAM memory reads through the second marker |
| [Terminal word](dp_queue_terminal.md) | A final SyncPipe or SyncFull under explicit engine, age and divider conditions |
| [Backpressure](dp_queue_backpressure.md) | CURRENT and issue divider preserved on full retirement |

These are symbolic local calls in the model. They use no guest ROM,
guest horizon, controller or reset class. The logic, compiler,
development checker and proof kit are trusted for the development
checks. No added axioms. Independent kernel replay is a separate
requirement. Timing remains UNPINNED. No silicon claim follows.

## Build both exact trees

Start with the original BASE console crates, fingerprint
`bf20ceca6ba64ddfcae62a6e7902a94bec0dbf6de4fd700cf2c3dd3cf9da74c9`.
For a later MASKED checkout, reconstruct BASE in a temporary directory
before applying the overlays. The commands below use a local Git
archive of the recorded BASE revision. This step requires its history.

```sh
set -eu
p="$PWD/tools/timing_candidate"
work=$(mktemp -d)
for mode in overlap wait; do
  mkdir "$work/$mode"
  git archive 2570640ebace14360e774bbfd916d03d0400c553 crates | tar -xf - -C "$work/$mode"
  (
    cd "$work/$mode"
    start=tandem
    if test "$mode" = wait; then start="tandem drain"; fi
    for patch in $start lane dp-retirement dp_device dp_device_boundaries \
        dp_device_contracts dp_queue dp_queue_mmio dp_queue_bits dp_queue_opcode \
        dp_queue_terminal dp_queue_backpressure; do
      git apply --include='crates/*' "$p/$patch.patch"
    done
    PYTHONPATH="$p" python3 -B -c 'from pathlib import Path
from dp_queue_combined import TREE, WAIT, runner
import sys
actual = runner.tree_hash(Path("crates"))
if actual != (TREE if sys.argv[1]=="overlap" else WAIT):
    raise SystemExit("unexpected candidate")
print(sys.argv[1],actual)' "$mode"
  )
done
```

The [directed verifier](dp_queue_combined.py) runs the baseline and
four distinct edits on separate copies of the overlap tree with fresh
proof caches. Only an explicit failure to prove the expected function
qualifies as a rejection. A generic compiler failure, timeout or
tactic step limit does not count.

| Edit | Witness | Target |
|---|---|---|
| Reject Full | Opcode 41 must pass classification | `is_sync` |
| Reject Pipe | Opcode 39 must pass classification | `is_sync` |
| Require three ticks per word | Final word, depth zero, divider one must issue now | `fetch_sync` |
| Flip the divider at capacity | Unfrozen tick, depth 26, age 41 must preserve the divider | `tick_rdp` |

```sh
python3 -B "$p/dp_queue_combined.py" --crates "$work/overlap/crates" \
  --logs "$work/proof-logs" --workers 1 --jobs 4
(cd "$p" && python3 -B -m unittest discover -p 'test_dp_queue*.py')
```

The receipt tests reconstruct only the changed RDP integration source.
That file is identical on BASE and MASKED. The full tree verification
above checks all inventoried source files for each mode.

## Independent dual-kernel certificates

Both read orders passed clean-room dual-kernel (`new` and `proved`)
replay, static hygiene (0 violations), 25/25 standard mutations and
all 13 directed frame mutations at every certified stage:

| Stage | Overlap proof | Wait-first proof | Modules per kernel |
|---|---|---|---:|
| Queue + MMIO (`dp_queue`, `dp_queue_mmio`) | [overlap-queue-proof.json](dp-retirement/overlap-queue-proof.json) | [wait-queue-proof.json](dp-retirement/wait-queue-proof.json) | 9,002 |
| Occupied bits (`dp_queue_bits`) | [overlap-bits-proof.json](dp-retirement/overlap-bits-proof.json) | [wait-bits-proof.json](dp-retirement/wait-bits-proof.json) | 9,003 |
| Complete 4-stage panel (`dp_queue_opcode`, `dp_queue_terminal`, `dp_queue_backpressure`) | [overlap-combined-proof.json](dp-retirement/overlap-combined-proof.json) | [wait-combined-proof.json](dp-retirement/wait-combined-proof.json) | 9,003 |

The archived [directed control receipt](dp_queue_combined.json) records
the baseline proof (`rattlen64_n64`) and all four target refusals
(`miss-full` and `miss-pipe` at `rdp_ops-is_sync`, `late-issue` at
`rdp_ops-fetch_sync`, `early-charge` at `rdp_ops-tick_rdp`). All
certificates are verified offline by `python3 -B tools/timing_candidate/check_evidence.py`.
