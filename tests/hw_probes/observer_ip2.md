# Does moving the pre-store Cause read change SP visibility?

Preregistered before the first `next_observer` capture. The [alignment
panel](align_ip2.md) kept the pre-store observer at one PC. This pair
exchanges the MFC0 Cause at `0x8000177c` with the NOP at `0x8000176c`.
Six NOPs now separate that read from SW instead of two. The linked
assembly checker requires byte identity with pad 0 everywhere else.
SW remains at `0x80001788`, the early MFC0 at `0x8000188c`, and the
jump targets at `0x8000184c` and `0x80001848` for gaps 18 and 19.

Keep the [repeat schedule](repeat_ip2.md#registered-sequence) with case
numbers shifted by 200. Cases 2700–2711 give 24 SP acknowledgements and
24 assertions at each target gap, plus 24 controls per reset. The signature
2712.0 stays `0x414c4e30` for assembly identity. Require new case IDs and
verified image hashes. The signature alone cannot distinguish these ROMs.

## Scope and comparison

Use one N64, 8 MiB with Expansion Pak, warm `I_boot` only, halted RSP,
CPU delivery disabled and no controller requests. Follow the [discovery
procedure](README.md#physical-builds-and-offline-comparison) with source
commit and dirty diff, ROM SHA-256, nonce, ordered captures and rejected
attempts. Take three pairs, one normal and one silent reset per pair.
Do not reorder the runs. No proof axioms apply. Model limits are 50 million
steps and 120 host seconds per leg. All 720 measurements are unresolved
at registration.

Freeze [hourly-align.json](../../docs/validation/hourly-align.json) at SHA-256
`840821ba7cfb2a3d5eb0e2aa38fae9c88ed028f2902d7051fdfb879954472c36`.
The [scorer](observer_ip2.py) checks the file hash, both pad-0 ROM hashes,
each reconstructed result digest, signature, controls and context. Pair
each reset with pad 0 by normal/silent and ordinal. Counts of old early IP2
levels out of 48 are

| Ordinal | Normal 18 | Normal 19 | Silent 18 | Silent 19 |
|---|---:|---:|---:|---:|
| 1 | 48 | 3 | 46 | 0 |
| 2 | 48 | 1 | 48 | 3 |
| 3 | 48 | 1 | 47 | 0 |

The immediate model expects the new level everywhere. Old means the
opposite early bit for that operation. Require the [original context](../../docs/validation/ip2-predictions.md#next_edges-and-next_predict)
for every word outside bit 10. For control validity require old on SP 16
and new on SP 24 and MI 18/19, with no other changes. Keep failed
positions and raw old counts, including invalid runs.

1. For each gap separately, subtract the matched reference count from
   the new count. The first two resets alone decide advancement. Require
   both valid and both differences at least +12, or both at most −12.
   Advance every qualifying gap with its sign fixed.
2. Always record the remaining four resets. For an advanced gap require
   all four valid, each crossing 12 in that same direction. A failed
   control or context prevents replication. Report each failure. If no
   gap advanced, use all four for diagnostics only.
3. Report acknowledgement and assertion counts separately as diagnostics.
   Never combine gaps, replace a failed reset with a vote or select a new
   cutoff after looking at held results.

A replicated shift would justify testing sensitivity to observer spacing
or visibility of the earlier setup. It would leave reset history and
elapsed phase unresolved. A null result leaves smaller effects and
observer presence open. All timing remains UNPINNED. See the [original
references](repeat_ip2.md#freeze-and-scoring) for CACHE and MI definitions.

## Offline commands

From `tests/hw_probes`, use Bash and private evidence paths.

```sh
make build/next_observer{,-silent}.{z64,dis}
python3 -B check_observer.py
python3 -B observer_ip2.py model "$RUNNER" build
python3 -B observer_ip2.py build "$REFERENCE" "$LICENSE" "$BUNDLE"
python3 -B observer_ip2.py model "$WARM_RUNNER" "$BUNDLE" --warm
python3 -B observer_ip2.py audit "$BUNDLE" warm N1 S1 N2 S2 N3 S3 > "$REPORT"
python3 -B observer_ip2.py score "$REPORT"
```

Use only physical bundles for console runs. Replace N1 through S3 with
actual capture directories in acquisition order, reversing pairs when
appropriate. Audit emits the compact campaign plus `scores` and exits 1
on any difference from the immediate model. A rejected transport or
missing report is invalid. The score command reconstructs all words and
recomputes the comparison. `advance` maps qualifying gaps to +1 or −1.
`replicated` contains held outcomes only for those gaps. `rows` records
per-reset counts, differences and failure positions.
