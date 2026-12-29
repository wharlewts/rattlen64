# SP visibility at gaps 21 and 22

Preregistered before the first `next_tail` capture. The [gap-20 panel](margin_ip2.md#first-warm-capture-results)
found 11 old early levels in 288 reads. The independent prediction here
is **new at both gaps, for both directions, on every context-valid
target**. Freeze both blocks before seeing either. Do not fit a threshold
or use the first block to revise the second.

## Addresses and controls

Use the [repeat schedule](repeat_ip2.md#registered-sequence) shifted by
340 IDs. Require signature 2852.0 equal to `0x52505431`, new case IDs,
ROM hashes and the [linked checker](check_tail.py). The signature alone
is shared with the earlier probe. The [assembly](probes/next_tail_asm.S)
changes only 32 target immediates in the linked repeat kernel. Preserve
14 I-line fills before every call, pre-store Cause at `0x8000177c`,
SW at `0x80001788`, JR at `0x8000178c`, its delay NOP and early Cause
at `0x8000188c`. Gap counts intervening instructions, including JR and
its delay slot.

| Tag | Action | Gap | JR destination | Predicted full word |
|---|---|---:|---|---|
| A | SP acknowledgement | 21 | 0x80001840 | 0x01010202 |
| B | SP assertion | 21 | 0x80001840 | 0x01000c03 |
| C | SP acknowledgement | 22 | 0x8000183c | 0x01010202 |
| D | SP assertion | 22 | 0x8000183c | 0x01000c03 |

Gap 21 lands at the first word of a 32-byte I-cache line. Gap 22 lands
at the last word of the preceding line and crosses into the next line
after one NOP. Both lines receive Fill. A difference could reflect the
extra instruction, the line transition, target alignment or elapsed
phase. Fill alone cannot establish identical stalls. The observer and
later MI traffic remain fixed. This experiment measures visibility,
leaving interrupt delivery latency open. All timing is UNPINNED.
See the [repeat references](repeat_ip2.md#freeze-and-scoring) for CACHE
and MI definitions.

Keep the original control positions. SP 16 predicts old, SP 24 and MI
18/19 predict new. Require the [transition context](../../docs/validation/ip2-predictions.md#next_edges-and-next_predict)
outside bit 10 in every measurement. The immediate model predicts new
even at SP 16. Keep its differences separate from the target test.

## Scope and two-block validation

Follow the [physical discovery procedure](README.md#physical-builds-and-offline-comparison)
on one N64 with Expansion Pak, 8 MiB, warm `I_boot`, halted RSP, CPU
interrupt delivery disabled and no controller input. Retain harness
revision, dirty diff, both ROM SHA-256 hashes, acquisition order, nonce
checks, digests and any rejected attempts. Require the same harness
identity and images in both blocks and 12 distinct nonces. No proof
axioms apply. Model bounds are 50 million steps and 120 host seconds
per leg. All 1,440 measurements are unresolved at registration.

Take one block of three normal then silent pairs and one block of
three silent then normal pairs. Retain actual block order. Each reset
has three 40-call cycles (2840–2843, 2844–2847, 2848–2851). Alternate
primary and held cycles continuously from primary. Each block has
nine cycles per split, 72 trials per tag per split and 144 controls.
Across both blocks each gap has 576 targets. Report each block and
split, then compare first versus second position and normal versus
silent. Reversing image order balances these comparisons, while elapsed
time, reset history and correlated observations still limit attribution.

Reject on **any** context-valid early target mismatch, including held
cycles. Report the full word and its location. Retain other failures
even when a control fails. A failed context invalidates that row. Any
context or control failure makes an otherwise clean result incomplete.
Never replace observations with a vote. A clean result covers only the
sampled rows of these images.

## Offline commands

Use Bash in `tests/hw_probes`. Reserve the physical discovery bundle
for the warm procedure. Supply actual capture directories in acquisition
order. The inventory CSV has columns `block,group,bundle,capture` with
two contiguous six-row blocks named separately, group `next_tail`.

```sh
make build/next_tail{,-silent}.{z64,dis}
python3 -B check_tail.py
python3 -B tail_ip2.py model "$RUNNER" build
python3 -B tail_ip2.py build "$REFERENCE" "$LICENSE" "$BUNDLE"
python3 -B tail_ip2.py model "$WARM_RUNNER" "$BUNDLE" --warm
python3 -B tail_ip2.py audit "$BUNDLE" warm N1 S1 N2 S2 N3 S3 > "$FIRST"
python3 -B tail_ip2.py audit "$BUNDLE" warm S4 N4 S5 N5 S6 N6 > "$SECOND"
python3 -B tail_ip2.py compare "$INVENTORY" > "$REPORT"
python3 -B tail_ip2.py score "$REPORT"
python3 -B -m unittest test_tail_ip2 test_margin_ip2
```

Audit and compare emit compact campaign JSON plus scores and exit 1
for any immediate-model differences. Invalid transport or a missing
report fails the audit. Use `scores.total.verdict` for the target test.
Only combined comparison checks nonce uniqueness across both blocks.

## Warm results

Both acquisition orders rejected the prediction. In [12 warm resets](../../docs/validation/hourly-tail.json)
eight of 576 gap-21 targets and two of 576 gap-22 targets still showed
the old SP level. Each block contributed one primary and four held
exceptions. At gap 21 there were two acknowledgements and six assertions
across the blocks. Both gap-22 exceptions followed assertions.

All 288 control predictions and 1,440 context checks passed. The
immediate model missed 82 words including the 72 gap-16 controls.
There were no other unresolved words against that model. Both gaps
can have exceptions in this program. Their relative frequencies cannot
isolate the effect of crossing an instruction cache line.
