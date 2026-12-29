# How much SP history predicts the early IP2 bit?

**Three late observations have both kinds of counterexample.** In the same
reset the previous schedule cycle reached the same slot after at least
40 identical trials and returned the new bit. In a different reset the
same ROM reached the same absolute trial after an identical measured
prefix and also returned the new bit. The missed observation still saw
the old bit in each case.

| Block | Run | Miss | Gap and direction | Earlier peer | Equal prior trials | Other runs with identical full prefix | Prefix length |
|---|---:|---|---|---|---:|---|---:|
| within:repeat | 5 | 2508.6 | 19 ack | 2504.6 | 46 | 3 | 86 |
| side:margin | 4 | 2789.8 | 20 assert | 2785.8 | 58 | 2 and 6 | 98 |
| t2:tail | 2 | 2848.0 | 21 ack | 2844.0 | 40 | 6 | 80 |

Runs are one-based within each block. The digit after the dot is a
zero-based column. Each prior trial must match in gap, action and full
recorded word, including intervening controls. Comparisons stop at the
reset boundary and exclude the observation being predicted.

## Scope and reconstruction

Run `python3 -B sp_history.py` here for all 38 witnesses and the six
ROM SHA-256 values. Run `python3 -B -m unittest test_sp_history test_phase_replay`
for the offline checks. The [reducer](sp_history.py) pins the three
[read-order reports](../../tools/timing_candidate/read-order.md) by
SHA-256. It uses [read_order.py](read_order.py) to restore and verify
measured and predicted words for 78 resets. A shared miss differs from
all nine predictions (three read orders at phases 0, 3 and 6) at that
same block, run and word. Each difference is exactly early Cause.IP2
(`0x400`). All 38 are in the following 30 resident resets.

| Archive with ROM SHA-256 and run digests | Resets | SP target gaps |
|---|---:|---|
| [repeat](../../docs/validation/hourly-repeat.json) and [repeat2](../../docs/validation/hourly-repeat2.json) | 12 | 18, 19 |
| [margin](../../docs/validation/hourly-margin.json) | 6 | 17, 20 |
| [tail](../../docs/validation/hourly-tail.json) | 12 | 21, 22 |

One N64, 8 MiB Expansion Pak, warm `I_boot`, halted RSP, interrupt
delivery disabled, no controller requests. Each reset contributes three
40-trial cycles and a separate signature. The replay limit is 50 million
steps per leg. No additional axioms. These are historical observations
with UNPINNED timing. The immediate model disagrees on 1,068 of 3,600
trial words, including old SP16 controls. The 38 common discrepancies
remain unresolved in 19 of 30 resets.

## Denominators and controls

| Gap | Targets | Old bit | Shared misses on ack | Shared misses on assert |
|---:|---:|---:|---:|---:|
| 17 | 288 | 288 | 0 | 0 |
| 18 | 576 | 562 | 0 | 0 |
| 19 | 576 | 17 | 9 | 8 |
| 20 | 288 | 11 | 5 | 6 |
| 21 | 576 | 8 | 2 | 6 |
| 22 | 576 | 2 | 0 | 2 |

Each gap splits evenly by direction. The simple rule “old through gap
18, new thereafter” misses 52/2,880 targets, including 14 early changes
at gap 18 outside the shared set. All 720 controls have the expected
outcome, old for SP16 and new for SP24 and MI mask transitions at 18/19.
Every other recorded bit matches the expected context.

Pairing adjacent normal and silent runs at the same absolute trial gives
48/1,440 target disagreements and 0/360 control disagreements. Of 36
target pairs with any shared miss, two have one in both legs. Normal
and silent runs contribute 26 and 12 misses respectively, first and
second legs 21 and 17, each over 1,440 targets. Order reverses for the
second repeat and tail blocks only. These are different resets, so a
telemetry effect cannot be isolated. Cycles 1, 2 and 3 contribute 11,
9 and 18 misses respectively over 960 targets each.

## Same reset, different cycles

Compare each unordered pair of cycles at each of 32 target slots in each
reset. Available pairs have sufficient earlier trials on both sides.

| Prior trials required | Available | Exactly matched | Different early bit | Differences involving shared miss | Distinct shared misses with a contrasting peer |
|---:|---:|---:|---:|---:|---:|
| 0 | 2,880 | 2,880 | 102 | 76 | 38 |
| 1 | 2,820 | 2,744 | 95 | 73 | 37 |
| 40 | 960 | 401 | 3 | 3 | 3 |

All 38 have an equal preceding action and gap with at least one peer.
At t1:tail run 2, 2842.5 follows another old bit at 2842.4 where both
peers saw new. This explains why requiring the entire preceding word
drops one event. Only cycles 2 and 3 can supply 40 prior trials each.

## Same cycle, different resets

Group targets by block, exact image, absolute trial (fixing slot,
cycle, gap and action) and up to the specified number of prior trials.
For each group a deterministic function of that key must miss at least
the minority count on this archive. Sum those counts to get the minimum.
Separately, exclude the current reset and vote among identical keys from
other resets. Ties and unseen keys abstain. This retrospective check uses
observed earlier outcomes in the evaluated run.

| History | Keys | Minimum errors / 2,880 | Of those at gaps 19–22 | Vote errors / scored | Unseen | Tied |
|---|---:|---:|---:|---:|---:|---:|
| None | 960 | 51 | 38 | 51 / 2,778 | 0 | 102 |
| One | 998 | 50 | 37 | 53 / 2,748 | 38 | 94 |
| Last 40 | 1,820 | 21 | 16 | 29 / 1,745 | 1,109 | 26 |
| Full prefix | 2,006 | 17 | 13 | 24 / 1,488 | 1,372 | 20 |

Even the complete prefix leaves 13 shared misses with contrasting peers.
Longer histories also cost vote coverage. Adding reset identity to the
absolute trial makes every key unique and gives no reusable prediction.
The archive cannot distinguish hidden reset state, CPU/RCP phase, cache
or bus activity. Count and elapsed cycles were unobserved. The fixed
store and Cause read PCs constrain instruction placement only. There
is no inference of randomness, silicon latency or handler acceptance.

## Falsifiable follow-up

For a fresh replication, freeze two six-reset blocks of the existing
margin pair, normal first then silent first, alternating within each
block. Hold both blocks out of tuning. Keep the same warm scope, hashes,
nonce, manifest and digest requirements. Preserve invalid attempts and
stop interpretation on any signature, context or control failure.
Score both blocks together only after reporting each separately.

1. Predict all 576 gap-17 targets old and at least one of 576 gap-20
   targets old. One new at 17 or zero old at 20 rejects the corresponding
   forecast.
2. Predict at least one gap-20 disagreement across resets with identical
   full prefixes, same block, image and absolute trial. Score all 12
   same-image reset pairs at 48 gap-20 positions each. Report the matched
   denominator out of 576. Zero disagreements with positive coverage
   rejects the forecast. Zero coverage is inconclusive.
3. Independently report cycle 2 versus 3 disagreements after 40 matching
   prior trials out of 192 possible gap-20 pairs. A single disagreement
   rejects exact 40-trial replay on this fresh sample. Preserve the
   denominator even if none match. No changes to the timing model follow
   from agreement alone.
