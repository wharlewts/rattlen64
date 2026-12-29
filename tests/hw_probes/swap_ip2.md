# Does early Cause.IP2 follow the gap or the caller slot?

This preregistration freezes the design before the first `next_swap` capture.
The [repeat panel](repeat_ip2.md) showed variation within a reset at
gaps 18 and 19. The next experiment changes which gap occupies each
target slot in the middle pass. It tests two exact predictions per reset.
It cannot identify a hardware cause from a better score alone.

## Scope and controls

Follow the [physical procedure](README.md#physical-builds-and-offline-comparison)
in discovery mode for three normal and three silent warm resets. Use one
N64 with Expansion Pak, 8 MiB, warm `I_boot`, halted RSP, CPU interrupt
delivery disabled and no controller requests. Preserve reset order, ROM
SHA-256, source revision, dirty diff identity, nonce, digest and rejected
attempts in the campaign records. Keep cold boots separate. Model bounds
are 50 million steps and 120 host seconds per leg. No proof axioms apply.
Before capture all 120 trials per run are unresolved.

Require signature 2552.0 = `0x53575031`. Run all measurements before
reporting, with a checkpoint at record 41. Keep the [repeat schedule](repeat_ip2.md#registered-sequence)
with case IDs shifted by 40. A and C are SP acknowledgement at gaps 18
and 19 respectively. B and D are SP assertion at gaps 18 and 19.
In every pass, retain columns 2 and 7 as fixed SP 16/24 and MI 18/19
controls. Keep all 24 controls separate from the 96 targets.

| Cases | Pass | Target sequence | Use |
|---|---|---|---|
| 2540–2543 | 0 | Original | Train 32 target words |
| 2544–2547 | 1 | Exchange A with C and B with D | Score 32 held targets |
| 2548–2551 | 2 | Original | Score 32 held restoration targets |

The loop keeps the same 40 caller PCs. Two base registers move by −4
and +4 bytes only on pass 1. The [checker](check_swap.py) verifies the
linked code including the selector, 14 I-line fills and the original
sled. The store at `0x80001788` and early Cause read at `0x8000188c`
stay fixed. Gap 18 jumps to `0x8000184c` and 19 to `0x80001848`.
Both land in one line. The gap includes JR and its delay slot.
See [the original references](repeat_ip2.md#freeze-and-scoring) for CACHE
and register definitions. CPU/RCP phase and timing remain UNPINNED.

## Frozen comparison

For each reset, freeze predictions after pass 0. The slot rule copies
the trained early bit at the same row and column. The gap rule copies
the trained early bit at the same gap and direction within the same
row and five-column half. For example, 2544.0 uses 2540.0 for slot and
2540.3 for gap. For 2548.0 both use 2540.0. Never retrain on pass 1.
Every other bit must match the [original transition context](../../docs/validation/ip2-predictions.md#next_edges-and-next_predict).
Score the immediate model (new level everywhere) and frozen threshold
(old level at SP 16 only) on all passes and controls.

Report all full-word errors per rule. A failed word refutes that exact
prediction for the run. A bad training context invalidates only its
dependent predictions. Record all context failures, including simultaneous
training and held failures. For pass 1, classify each target once in order.

1. Missing training context for either predictor gives `missing_source`.
2. Invalid held context gives `bad_context`.
3. Equal predictions give `both` or `neither`, according to the observed word.
4. Differing predictions give `gap` or `slot`, naming the match.

Use the fourth group for the primary comparison. Report counts for both
rules and the number of separating rows even if pass 2 drifts. Zero
separating rows leaves the rules indistinguishable. Cross-tabulate every
group by restoration at the same slot (stable, changed, or invalid context
at either endpoint). This diagnostic never selects or discards primary
rows. Give individual reset scores. Paired positions share training data
and observations can be correlated.

A gap effect still includes jump alignment and predecessor timing. Caller
cache warmth, elapsed Count, the pre-store Cause observer and intervening
MI reads before the late sample remain potential confounders. No handler
latency follows from this panel.

Run `python3 -B tests/hw_probes/swap_ip2.py campaign.json` for scores.
Append `--csv` for individual predictions, contexts and observed words.
