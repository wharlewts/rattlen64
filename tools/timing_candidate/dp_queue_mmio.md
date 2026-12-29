# Local queue invariant across the DP interface

The [second proof overlay](dp_queue_mmio.patch) builds on the
[admission and retirement contracts](dp_queue.md). Its target is
one invariant on three ordinary model fields.

* Depth is at most 26.
* Age is below 42.
* Zero depth implies zero age.

The [scope](dp_queue_mmio-plan.md) is initialization followed by calls
to the five public functions in `n64::rdp_ops`. A ROM identity,
controller, reset mode and guest instruction horizon do not enter these
local symbolic contracts. No new axioms or timing changes. All timing
remains UNPINNED.

## Composition

`N64::power_on` initializes depth, age, queue bits and divider to zero.
The following table covers every public function in the checked
module. The first overlay supplies initialization, mirror preservation,
and tick bounds. The second adds five postconditions and one loop
invariant. The development prover discharged the overlap library in 55
steps with zero unresolved goals under its compiler, logic and proof
kit assumptions. Independent kernel checks are separate.

| Call | Effect on the invariant |
|---|---|
| `rdp_read_mmio_n64` | Reads through a shared reference and cannot update the queue. |
| `sync_rdp_mirrors` | Preserves depth, age and queue bits. |
| `rdp_run_commands` | Preserves those three fields even through repeated command execution. |
| `rdp_write_mmio_n64` | Preserves those fields for every offset and value, including redirects, status updates and synchronous fallback. |
| `tick_rdp` | Preserves both bounds. When starting empty at age zero the new age stays zero. When ending empty from a positive bounded depth the new age is zero. |

The empty-age case follows in two steps. A retirement that removes
the last entry resets age. Subsequent fetch may add entries but
cannot reduce a valid depth. Starting empty, a tick can introduce
the first entry without charging it a service edge. For the direct
command drain, the loop invariant compares depth, age and bits with
their values on function entry at every iteration. It leaves the
divider, IRQ and command counts free to change where appropriate.

This gives the induction argument for any finite sequence of these
calls without intervening state edits. Each per-call implication is
the proof target. There is no separately mechanized whole-machine
induction over `N64::step`.

## Review of other accesses

The [inventory check](dp_queue_mmio.py) finds queue field references
in the corrected console crates only in `n64/src/lib.rt` and
`n64/src/rdp_ops.rt`. Outside initialization, the only direct writers
of depth are the private `retire_sync` and `fetch_sync` helpers called
by `tick_rdp`. CPU MMIO commits route the DP region through
`rdp_write_mmio_n64`. RSP COP0 writes to registers 8, 9 and 11 use
that same interface. `tick_rcp` advances the DP through `tick_rdp`.
This source audit is separate from the per-call proof. Queue fields
are public, so arbitrary callers can directly create invalid states.
The invariant places no cleanliness requirement on unoccupied bits
and says nothing about interrupt latency on silicon or forward progress.

The [directed proof report](dp_queue_mmio.json) records a successful
overlap development baseline and 3 of 3 targeted changes rejected at
the expected functions. Zero unresolved cases in this panel.
The receipt test reconstructs the changed source for each of the
two panels and checks its checksum and verdict. Run this test in a
clean checkout before applying any overlays.

```sh
(cd tools/timing_candidate && python3 -B -m unittest test_dp_queue test_dp_queue_mmio test_dp_queue_reports)
```

## Reproduction

Start with the corrected overlap tree and the first proof overlay.
For a clean build apply the following patches from `tools/timing_candidate`
in order. Apply `drain.patch` only for wait-first.

1. `tandem.patch`, optional `drain.patch`, then `lane.patch`.
2. `dp-retirement.patch`, `dp_device.patch` and `dp_device_boundaries.patch`.
3. `dp_device_contracts.patch` and `dp_queue.patch`.

The commands below apply the last patch. Both complete source inventories
were checked independently from fresh console source archives.
The combined tree hash for overlap is
`ca45f86256d486cc41e1a586864bb4315d35124f2e5cbed0a3b4e1b468a04555`.
For wait-first it is
`f99a3ec3e1ef2fc96bb12254cedb46bfb8d186b3ef7c2fc468d522c869ec700f`.
Use a new private log directory. The directed controls target the
overlap build. One flips queued bits in the direct drain, one corrupts
age on a START write at offset zero outside the prior END clauses,
and one changes age on an empty tick. The Python checks enumerate
the arithmetic for 1,093 valid depth and age pairs with zero, one
or two requested admissions, independently of the prover.

```sh
p=tools/timing_candidate
git apply "$p/dp_queue_mmio.patch"
python3 -B "$p/dp_queue_mmio.py" --crates crates --logs "$PRIVATE_LOGS" --workers 1 --jobs 4
```
