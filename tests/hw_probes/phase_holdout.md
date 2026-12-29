# Fixed phase for the third IP2 visit

**Phase 0 is fixed for every scored reset.** This rule was chosen using
the first two visits alone. The selector sums strict 32-bit word
mismatches across all six warm resets per panel per visit. It uses the
four panels below, including preflights, without weights or discarded
resets. Ties go to the earliest phase in order 0, 3, 6. Repeat, margin
and tail panels are excluded. No visit-three measurement, per-reset
minimum or union of different runners enters selection.

| Training panel | Words | Phase 0 errors | Phase 3 errors | Phase 6 errors |
|---|---:|---:|---:|---:|
| phase | 732 | 95 | 97 | 109 |
| cross | 1,452 | 119 | 79 | 127 |
| post | 1,452 | 10 | 38 | 26 |
| sled | 1,452 | 8 | 40 | 28 |
| **48 resets** | **5,088** | **232** | **254** | **290** |

The selector pins the byte hashes of the [repaired replay](../../tools/timing_candidate/rp-first.json)
and [comparison replay](../../tools/timing_candidate/cp-first.json).
Only repaired runner errors enter the totals. The comparison file
checks that training captures, images and immediate counts agree.
The three repaired runner SHA-256 digests must match in phase order.
The selected digest is
`7bc493710d5f78062dbdae52d4d7dcdf3bd042fb70a0543edaf6345174b4a0b6`.

## Offline scoring

From the repository root, print the frozen selection and run the
synthetic checks without supplying third-visit observations.

    python3 -B tests/hw_probes/phase_holdout.py
    python3 -B -m unittest discover -s tests/hw_probes -p test_phase_holdout.py

To score, supply the JSON output of [phase_replay.py](phase_replay.py)
and the corresponding [campaign](campaign.py) inventory. The replay
contains error counts and predicted deltas. Hardware deltas from the
inventory are needed to reconstruct individual wrong words.

    python3 -B tests/hw_probes/phase_holdout.py "$THIRD_REPLAY" docs/validation/hourly-visits.json

Only h3:phase, h3:cross, h3:post and h3:sled enter the score. Each
panel must have three normal and three silent resets in acquisition
order. Each pair of input rows must agree on image and observation
digest. The scorer reconstructs the selected runner's predicted
words and measured words, checks both digests and verifies the
reported fixed-phase mismatch count. A valid report can contain
errors. A malformed or incomplete input fails scoring.

Report the errors and denominator for each reset and panel and the
full 24-reset total of 2,544 words. Sled gaps 17, 19, 21, 23, 25 and
27 are a prespecified subset with four actions each. The 144 reserved
words are included once within sled's 726 words. Earlier visits also
included those gaps. The holdout concerns the visit, not new gap
values. Never replace this score with the lowest error reported
after inspecting the third visit.

Scope is warm I_boot, 8 MiB, no controller input, one same-image
primer per replay, pipeline enabled, up to 50 million model steps per
leg. The report carries image digests and steps. Unresolved counts are
word mismatches. A replay score cannot identify the physical clock
phase or certify timing accuracy. Published summaries preserve
digests but omit individual nonces. Nonce uniqueness and reset
provenance depend on the upstream capture audit.

## Results after the freeze

The [freeze](../../docs/validation/phase-freeze.md) preceded the
[candidate replay](../../tools/timing_candidate/third.json) of this
existing visit. The same runner binaries as the training study were
used. The [score](../../tools/timing_candidate/third-score.json)
counts every word, including the preflight signatures.

| Third visit panel | Words | Phase 0 misses |
|---|---:|---:|
| Phase | 366 | 48 |
| Cross | 726 | 69 |
| Post | 726 | 4 |
| Sled | 726 | 9 |
| Total | 2,544 | 130 |

All 144 reserved sled words matched. The other 130 differences
remain unresolved. No reset-specific phase choice was made.
The scoring author was blinded to the third visit during selection.
This is retrospective validation using existing warm captures.
