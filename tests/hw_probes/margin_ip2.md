# Can SP visibility vary outside gaps 18 and 19?

Preregistered before the first `next_margin` capture. Test two exact
predictions in the resident [repeat program](repeat_ip2.md). At gap 17
the early Cause.IP2 bit must still show the old SP level. At gap 20
it must show the new level. Keep acknowledgement and assertion separate.
No threshold or timing parameter is fitted.

## Fixed comparison

Use the original [four-block order](repeat_ip2.md#registered-sequence)
with case IDs increased by 280. Replace A and B by gap 17 and C and D
by gap 20. Preserve both control columns, including MI gaps 18 and 19.
The [linked checker](check_margin.py) requires byte identity with the
repeat assembly outside the 32 target immediates. Keep all 14 I-line
fills, the pre-store Cause read at `0x8000177c`, SW at `0x80001788`,
JR and its delay NOP, and early Cause read at `0x8000188c`. The jump
targets are in a single line. Gap counts intervening instructions.

| Tag | Action | Gap | JR target | Predicted early IP2 | Predicted full word |
|---|---|---:|---|---:|---|
| A | SP ack | 17 | 0x80001850 | 1 | 0x01010602 |
| B | SP assert | 17 | 0x80001850 | 0 | 0x01000803 |
| C | SP ack | 20 | 0x80001844 | 0 | 0x01010202 |
| D | SP assert | 20 | 0x80001844 | 1 | 0x01000c03 |

For controls, expect old at SP 16 and new at SP 24 and MI 18/19.
Check every bit outside bit 10 against the [transition context](../../docs/validation/ip2-predictions.md#next_edges-and-next_predict).
The guest still reports the immediate model prediction of new in every
row. Its discrepancies are recorded separately. Require signature 2792.0
equal to `0x52505431`, new case IDs and both ROM and kernel identity.
The unchanged signature alone cannot distinguish these images.

## Scope and rejection

Use the [physical discovery procedure](README.md#physical-builds-and-offline-comparison).
One N64 with Expansion Pak, warm 8 MiB `I_boot`, RSP halted, CPU interrupt
delivery disabled, no controller requests. Keep source revision, dirty
diff, ROM SHA-256, host nonces, run order and rejected attempts. Model
limit per leg is 50 million steps and 120 host seconds. No proof axioms
apply. All 720 measurements are unresolved before capture.

Take three pairs of warm resets, one normal and one silent per pair,
retaining dispatch order. Each reset contains three 40-call cycles
(2780–2783, 2784–2787, 2788–2791). Alternate primary and held cycles
continuously, starting primary in the first reset. Odd resets in
one-based order are primary, held, primary. Even resets are held,
primary, held. Each split contains nine cycles, 72 trials per tag and
72 controls. Treat repeated calls as correlated.

**Reject on any single context-valid target counterexample** in either
split. Record the location, action, gap and full words. Never suppress a
counterexample because another row failed. A context failure makes that
row unscorable. Any failed context or control leaves an otherwise clean
result incomplete. No majority vote or retry substitutes for a failed row.
Report both splits, including all held observations if primary fails.

A clean finite sample covers only these two gaps in this program. It
cannot establish monotonicity, all intermediate states or interrupt
delivery timing. Branch destination, CPU/RCP phase and the pre-store
observer remain possible influences. Timing is UNPINNED. See the
[original references](repeat_ip2.md#freeze-and-scoring) for instruction
cache and register documentation.

## Offline workflow

Use Bash from `tests/hw_probes`. Only physical bundles go to the lab.

```sh
make build/next_margin{,-silent}.{z64,dis}
python3 -B check_margin.py
python3 -B margin_ip2.py model "$RUNNER" build
python3 -B margin_ip2.py build "$REFERENCE" "$LICENSE" "$BUNDLE"
python3 -B margin_ip2.py model "$WARM_RUNNER" "$BUNDLE" --warm
python3 -B margin_ip2.py audit "$BUNDLE" warm N1 S1 N2 S2 N3 S3 > "$REPORT"
python3 -B margin_ip2.py score "$REPORT"
python3 -B -m unittest test_margin_ip2
```

Replace the six capture placeholders with directories in actual order.
The audit emits compact campaign JSON plus `scores` and exits 1 when
any word differs from the immediate model. Invalid transport or missing
output is a failed audit. Read `scores.total.verdict` for the margin
hypothesis. The archive test reconstructs all words and checks warm
model receipts in `docs/validation/hourly-margin.json`.

## First warm capture results

**The gap-20 prediction failed in both splits.** In the [first six
resets](../../docs/validation/hourly-margin.json), 11 of 288 gap-20
reads still showed the old level. Five followed acknowledgements and
six followed assertions. Six failures occurred in primary cycles and
five in held cycles. Every gap-17 read showed the old level (288/288).
All 720 context checks and 144 control predictions passed.

| Acquisition order | Image | Old at 17 | Old at 20 after ack | Old at 20 after assert | Immediate model mismatches |
|---|---|---:|---:|---:|---:|
| 1 | Normal | 48 | 0 | 2 | 56 |
| 2 | Silent | 48 | 0 | 0 | 54 |
| 3 | Normal | 48 | 3 | 1 | 58 |
| 4 | Silent | 48 | 0 | 1 | 55 |
| 5 | Normal | 48 | 2 | 2 | 58 |
| 6 | Silent | 48 | 0 | 0 | 54 |

The immediate model disagreed on 335 of 720 trials, comprising 36 SP
gap-16 controls, 288 SP gap-17 targets and 11 SP gap-20 targets. Each
discrepancy affected only early IP2. SP 24 and MI 18/19 all showed the
new level. The 10 normal and one silent gap-20 failures cannot isolate
logging effects because every normal reset preceded its silent partner.
No universal boundary follows from these observations.

The [offline test](test_margin_ip2.py) matches both warm image hashes to
the default and pipeline receipts, checks the expected kernel bytes and
reconstructs every ordered output digest. The recorded capture harness
commit and dirty-diff hash match [the original repeat
campaign](../../docs/validation/hourly-repeat.json). Those identifiers
describe the private capture harness. The [public assembly](probes/next_margin_asm.S)
and its [word checker](check_margin.py) specify the measured code.

| Artifact | SHA-256 |
|---|---|
| Normal ROM | `10e5de89186b668c3d2af75b4c2c47a91ead8aa2359ffe3be9779c6d645d8dab` |
| Silent ROM | `7d696d5ded8d44277891966d6bea166bab34c96180629765591cbc18971e2a85` |
| Expected linked kernel | `0c90869f234247db85126b2c3834a244df8cfc67fb331c6858a70fd5696e72ce` |
