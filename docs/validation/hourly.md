# Warm IP2 observations across four hours

Protocol frozen before the first visit on December 29, 2026. Use the
[post-cycle qualification](architecture.md#after-the-power-cycle) and
[original predictions](architecture-freeze.json) without refitting.
This is a new series, separate from both earlier series. All timing
remains UNPINNED. A repeated discrepancy keeps dependent claims open.

Start visits at 16:25, 17:25, 18:25 and 19:25 UTC. At visits 1 and 3
run phase, cross, post, sled in that order with normal logging first.
At visits 2 and 4 reverse panel order and start silent. Alternate
logging modes three times per panel. Both factors change together,
so this design cannot isolate either effect. Retain each leg separately.
Mark interrupted visits incomplete and keep invalid attempts out of
the measurement counts. Record other experiments between visits.

Use the same eight SHA-256 identities as [before](architecture-restart.json),
one 8 MiB console with Expansion Pak, warm I_boot, no controller requests,
one finite panel per reset and no proof axioms. Require the physical
pair gates, independent manifest and nonce checks and unchanged control
fields. Report unresolved immediate-model words per run. Count frozen
rule errors separately by panel and gap. Check if phase fields 1345.6
and 1345.7 retain the restart values 0x201 and 0x601. Check both SP
directions at gaps 18 and 19 and flag any errors outside those gaps.
Preserve all exceptions even when a majority agrees. These correlated
observations cannot establish a clock constant, a drift mechanism or
cold behavior. The [within-reset test](../../tests/hw_probes/repeat_ip2.md)
has a separate schedule and scoring protocol.

## First visit and within-reset results

The first 24 runs completed before the [repeat experiment](hourly-repeat.json)
at 16:29 UTC. All six phase pairs retained the restart values. The
straight-line and shared sled panels each missed five frozen predictions,
all at SP gap 18. All 144 held sled predictions matched. The phase and
cross panels still had context-dependent early-read discrepancies.

The repeat experiment sampled each transition 24 times in one run.
The table gives early IP2 **ones** out of 24, then full-word errors on
the 64 reserved targets. Acknowledgement should eventually clear the
bit and assertion should eventually set it. Each run used 32 training
targets and 24 additional controls. All controls matched the frozen
prediction, including the six delayed SP gap-16 words per run. No
signature or context fields failed. All 121 records per run are
recoverable with the model and the stored word differences.

| Run | Ack 18 | Assert 18 | Ack 19 | Assert 19 | Immediate or frozen errors | Later or first errors | Schedule errors |
|---|---:|---:|---:|---:|---:|---:|---:|
| Normal 1 | 24 | 1 | 1 | 22 | 34 | 4 | 4 |
| Silent 1 | 24 | 0 | 1 | 24 | 33 | 1 | 1 |
| Normal 2 | 24 | 0 | 0 | 24 | 32 | 0 | 0 |
| Silent 2 | 22 | 2 | 1 | 24 | 31 | 3 | 7 |
| Normal 3 | 24 | 0 | 1 | 23 | 34 | 2 | 2 |
| Silent 3 | 23 | 1 | 1 | 23 | 32 | 4 | 4 |

Five resets contain both values for at least one fixed direction and
gap. Gap 19 itself varies in those five resets. A fixed answer per
reset, image, direction and gap cannot explain the observations.
The later rule predicts the old level at gap 18 and the new one at 19.
It and the first-observation rule agree on all held targets, yet both
fail on 14 of 384. Position, predecessor, cache state, alignment and
clock phase remain possible influences. These data measure visibility
at the sampled Cause read, with CPU interrupt delivery disabled.

Run the offline scorer from the repository root.

```sh
python3 -B tests/hw_probes/repeat_ip2.py docs/validation/hourly-repeat.json
```
