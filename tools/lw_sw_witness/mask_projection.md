# Hit counter and written mask controls

**The original proof comparison is inconclusive.** Both the
[prior](mask_projection-before.json) and [strengthened](mask_projection-after.json)
baseline failed on the same three SW wrappers. In each wrapper the
available step guarantee is universally quantified. The requested
conclusion adds an extra premise midway through the quantifiers.
Automatic proof did not derive this specialization even when the
wrapper just called step. The original runtime checks had zero
unexplained differences across all eight builds.

| Build | Other failing wrappers before | Other failing wrappers after |
|---|---|---|
| Baseline | None | None |
| Five counter flips | None | All five targets |
| KSEG1 LW flip | KSEG1 LW | KSEG1 LW |
| Clear SW mask | None | None |

The driver records `all-refused` for the mask builds because exactly
the three targeted names failed. Those same names failed without
the edit. Neither that label nor the additional failures in counter
builds count as a new detection. The [follow-up](count_projection_plan.md)
removes the specialized wrappers so the six counter obligations can
be checked independently. Three mask guarantees remain unresolved
by the original experiment.

## What the tests isolate

Each wrapper calls the original `N64::step` and promises one hit
contract. The three SW mask wrappers add a premise fixing the accessed
line to slot 127. This permits an edit to just that slot without
disturbing guarantees about other lines. The counter tests flip the
low bit of `fill_count`. The other counter fields are part of
`hit_account`, but the injected fault does not perturb them. KSEG1
LW is a separate control because its prior statement already preserved
the whole cache. The [plan](mask_projection_plan.md) pins the prediction
and criteria. Each variant is one build of all nine wrappers. Failing
wrapper counts and failing builds measure different things.

The [equal-value witness](repeat_hit_mask.md) checks 192 synthetic
hits and 96 eviction pairs per build. The five counter edits altered
160 hit rows and all 96 original-side eviction checks. KSEG1 LW
affected 32 hit rows only. Clearing the mask changed the line and
provenance checks on all 96 SW hits, while every subsequent eviction
comparison passed. In particular, a missing provenance bit can be
observable in cache metadata despite identical guest-visible bytes.

Scope is `I_synthetic`, NTSC 4 MiB, kernel mode, RSP halted, no
pending interrupt or controller. A 4096-byte zero ROM has SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`.
One untimed guest instruction per LW, two per copy for SW. No added
axioms, hardware or guest reachability claim. Development proof
diagnostics are separate from independent kernel verification.

## Replay

From this directory run
`python3 -B -m unittest test_mask_projection test_repeat_hit_mask`
to rebuild the eight source trees and check statement changes,
wrapper edits, classifications and full expected output digests.
Full replay requires a fresh private directory and the Rattle toolchain.

```sh
python3 -B - "$PRIVATE" <<'PY'
from pathlib import Path
import sys
from prove_repeat_lw import PRESERVED, MASKED, materialize
for name,tree in (("before",PRESERVED),("after",MASKED)):
    materialize(Path(sys.argv[1])/name,tree)
PY
for name in before after
do
  python3 -B mask_projection.py --crates "$PRIVATE/$name/crates" \
    --logs "$PRIVATE/$name/logs" > "$PRIVATE/$name/report.json"
  cmp "$PRIVATE/$name/report.json" "mask_projection-$name.json"
done
```

## Checking the failed baselines

Both unmodified controls subsequently passed with three explicit
proofs. The [forwarding script](check_mask_forwarding.py) leaves each
baseline's executable, wrapper and specification text untouched.
Each proof binds the extra slot premise, then supplies all the other
arguments in order to the original step guarantee. Those guarantees
are clauses 5, 9 and 13. The slot premise is unused in these proofs.
This isolates the original failure to automatic proof of the
specialized implication. It does not establish sensitivity to the
mask fault.

For the follow-up use a different fresh directory. The expected
source digests are
`7d8f8c4fa39ca25e9163fcb9020de6c4360c961989ecc51d7379d243dbd6c7f1`
and `38fdf168630581d9e3cf9bb0a42a499c2ea0983b3cf573a71b6f683cf8de5b2e`.

```sh
python3 -B check_mask_forwarding.py "$FORWARD"
for name in before after
do
  (cd "$FORWARD/$name/crates/n64" &&
    ANTT_CACHE_DIR="$PWD/fresh" cargo-rattle prove --no-unfold)
done
```

## Isolated follow-up results

Removing the three specialized slot wrappers isolates the six counter
obligations ([plan](count_projection_plan.md)). In the recorded
[before](count_projection-before.json) and
[after](count_projection-after.json) runs, both unmodified baselines
proved, the prior KSEG1 LW control failed on both trees, and the five
hit-counter flips proved on the prior tree (`PRESERVED`) but were
explicitly refused by all five named wrappers (`count_lw_hit`,
`count_lw_miss`, `count_sw_hit`, `count_sw_miss`, `count_sw_uncached`)
on the strengthened tree (`MASKED`).

Separately, [check_mask_fault.py](check_mask_fault.py) reapplies the
SW written-mask fault with the explicit specialization proofs. That
fault proved on `PRESERVED` (`slot-before`) and was explicitly refused
at all three target lines (`2025`, `2031`, `2037`) on `MASKED`
(`slot-after`) with zero resource limits. Run
`python3 -B -m unittest test_count_projection test_mask_fault` to verify
both follow-up checks offline.
