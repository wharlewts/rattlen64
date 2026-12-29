# Does the gap-18 result persist within one reset?

This protocol precedes new captures. The [previous series](../../docs/validation/architecture.md#after-the-power-cycle)
found changing early Cause.IP2 at gap 18 and an isolated gap-19 failure
in an earlier visit. It sampled each transition once per reset.
The new `next_repeat` pair measures each gap and direction 24 times
before sending telemetry. A different early bit on two otherwise valid
instances refutes an explanation based solely on the reset, image, gap
and direction. Even complete agreement cannot establish that reset
history caused the earlier drift.

## Scope

Use the [physical pair procedure](README.md#physical-builds-and-offline-comparison)
with discovery mode, one N64, 8 MiB with Expansion Pak, warm `I_boot`
only, halted RSP, CPU interrupt delivery disabled and no controller
requests. Use three normal and three silent resets. Preserve order,
source and dirty-diff identity, ROM hashes, nonce checks, per-run digests
and any invalid attempts. No proof axioms apply. The model limit is
50 million steps and 120 host seconds per leg. All 120 measurements
per run are unresolved here. Signature 2512.0 must equal `0x52505431`.
A cold power cycle would be a separate experiment.

## Registered sequence

Use the original [sled](sled.py) trial bytes and addresses. Each call
fills all 14 trial I-lines. The SW at `0x80001788` precedes JR, its
delay slot and a variable number of NOPs. The early MFC0 remains at
`0x8000188c`. Gap counts these intervening instructions. Elapsed time
and CPU/RCP phase remain UNPINNED. This measures visibility. It leaves
handler acceptance open.

A and B are SP acknowledgement and assertion at gap 18. C and D are
the corresponding actions at gap 19. The SP mask stays enabled. Each
control below explicitly names the operation and gap. Both MI controls
start with SP pending. Read each row from left to right. Repeat this
four-row schedule three times with no reset between rows.

| Case in first cycle | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| 2500 | A | B | SP ack 16 | C | D | D | C | SP assert 24 | B | A |
| 2501 | B | D | MI disable 18 | A | C | C | A | MI enable 19 | D | B |
| 2502 | C | A | SP assert 16 | D | B | B | D | SP ack 24 | A | C |
| 2503 | D | C | MI enable 18 | B | A | A | B | MI disable 19 | C | D |

Every target occupies every non-control position once per cycle.
The mirrored pairs at positions 4 and 5 are consecutive observations
of the same treatment. Preserve their individual words. The checkpoint
at record 41 occurs after all 120 measurements, during reporting only.

## Freeze and scoring

Train separately within each reset on cases **2500–2503** only. Reserve
**2504–2511** for validation without updating a predictor. That yields
32 training targets and 64 held targets. Evaluate the 24 controls
separately. The two held cycles have identical schedules. Treat them as
correlated repeats.

* **Immediate model** predicts the new level in every row.
* **Frozen threshold** uses the [previous freeze](../../docs/validation/architecture-freeze.json).
  MI is new from gap 11. SP is new from gap 18. The target predictions
  coincide with the immediate model. Only the SP gap-16 controls differ.
* **One gap later** predicts old at gap 18 for both SP directions,
  new at 19. All controls retain the frozen prediction.
* **First observation** copies the first training early bit for each of
  A, B, C and D independently to all held instances of that treatment.
* **Schedule** copies the training early bit at the corresponding
  position in the four-row schedule to both held cycles.

The last two rules also retain the frozen controls. Predict every
other bit from the [original transition layout](../../docs/validation/ip2-predictions.md#next_edges-and-next_predict).
Score full words. List context failures separately and invalidate a
conditional prediction if its training source has bad context. Never
substitute the majority result. Count within-reset changes independently
by gap and direction and preserve any gap-19 counterexample. A single
failed word rejects an exact prediction in its stated scope.

Reproduce the per-reset scores or export rows from a reduced
[campaign](campaign.py) inventory.

```sh
python3 -B tests/hw_probes/repeat_ip2.py campaign.json
python3 -B tests/hw_probes/repeat_ip2.py campaign.json --csv
```

The [NEC VR4300 manual](https://datasheets.chipdb.org/NEC/Vr-Series/Vr43xx/U10504EJ7V0UMJ1.pdf)
pp. 403–404 describes I-cache Fill. [SDK 5.2 rcp.h](https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm)
defines MI and SP commands. Neither reference establishes the thresholds.
