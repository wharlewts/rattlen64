---
title: "Test bank conflict predictions offline"
ticket: 2
interactive: false
review: "none"
status: blocked
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
blocked_at: "2026-12-31"
blocked_reason: "E03-REQ-06 cannot link observed trials to initial ticks absent from the archive."
---

# Reject the Wave 5 bank prediction

The [offline protocol](../../../../../tools/timing_candidate/bank-plan.md)
preserves all 36 paired hot controls and misses all 36 conflicts in each
projection. The historical baseline hit one. The first blank miss,
cq-a0-miss at visit 2011 repeat 1, was 103301 against 98304–100684.
The model underpredicts by at least 2617. Active misses the same trial
by 4873. Keep this overlay isolated. No release timing change.

Ruling: Treat visit 2011 as diagnostic and 2015 as replication. Both are
known observations. No initial tick is archived, so compare each trial
to the entire pre-existing 17875-phase band. This may overstate coverage.
Use no new training or phase selection. The archived scorer ran as a
negative control before the written protocol. All bands already existed
at baseline. Neither visit can support an unseen-evidence claim.

## Paired sums by visit

Each cell gives repeats 1–3 in order. Every hot sum is in band for both
projections. Every miss sum falls outside both. The same observations
supply both projections. The archive has 36 hot trials and 36 conflicts.

| Layout | 2011 | 2015 | Blank prediction | Active prediction |
|---|---|---|---|---|
| cq-a0-hot | 18432, 18432, 18432 | 18432, 18432, 18432 | 18432 | 18432 |
| cq-a8-hot | 18432, 18432, 18432 | 18432, 18432, 18432 | 18432 | 18432 |
| cq-p0-hot | 20480, 20480, 20480 | 20480, 20480, 20480 | 20480 | 20480 |
| cq-p8-hot | 20480, 20480, 20480 | 20480, 20480, 20480 | 20480 | 20480 |
| cq-b0-hot | 18432, 18432, 18432 | 18432, 18432, 18432 | 18432 | 18432 |
| cq-b8-hot | 18432, 18432, 18432 | 18432, 18432, 18432 | 18432 | 18432 |
| cq-a0-miss | 103301, 103728, 103751 | 103832, 103716, 103779 | 98304–100684 | 98304–98428 |
| cq-a8-miss | 103715, 103779, 103721 | 103800, 103729, 103775 | 98304–100684 | 98304–98428 |
| cq-p0-miss | 105038, 104341, 105876 | 104351, 105059, 105518 | 100352–102732 | 100352–100476 |
| cq-p8-miss | 105777, 105840, 104834 | 105830, 105789, 105760 | 100352–102732 | 100352–100476 |
| cq-b0-miss | 103762, 103785, 103728 | 103793, 103750, 103774 | 98304–100684 | 98304–98428 |
| cq-b8-miss | 103789, 103781, 103239 | 102774, 103838, 103781 | 98304–100684 | 98304–98428 |

## Active minus blank

Bold marks in-band differences in repeat order. The bit-13 band spans
zero and fails to predict the positive sign. The archive identifies
12 of 16 previously claimed conflict contrasts. Four lack IDs and
observations. No credit or inferred layout for those four.

| State | Prediction | 2011 | 2015 | Covered |
|---|---|---|---|---|
| Hot | 0 | **0, 0, 0** | **0, 0, 0** | 6/6 |
| Bit 13 | −2354…3 | 2401, 2359, 2263 | 2399, 2399, 2387 | 0/6 |
| Bit 20 | −2763…617 | 743, **310**, 968 | 730, **459, −2146** | 3/6 |

## Phase attribution and review

The optional phase replay uses the unchanged Wave 5 projector. Each
prediction vector starts at tick zero and advances six ticks per index.
Each trial lists all matching phase indices where its exact observed
sum or difference equals the prediction. Envelope membership keeps
the original inclusive rule. No clock is inferred from a match.
The observed initial tick is null. E03-REQ-06 remains blocked for
observed phase attribution until records with starting ticks exist.

Independent comparison checked all 162 trial rows against the CSVs
and all 17875 entries of their respective prediction vectors. All hot
observations matched every phase. No paired conflict, bit-13 or bit-20
observation matched any phase exactly. The three bit-20 observations
inside the envelope therefore remain interval hits only.

Before the repair, emptying one 2011 sum removed all six hot differences.
The new test reproduced six missing instead of one. Each blank cell now
invalidates the receipt while preserving five hot differences and all
35 intact hot sums in the paired test, including the 2015 counterparts.
All 36 misses per projection have explicit false membership and zero
missing slots. The first miss above checks both signed gaps.

## Reproduction

Use an empty scratch RUN_DIR. Both report producers and their verification
commands return 1 for valid rejection, 2 for invalid evidence. The archived
projection and comparison return 0. The paired protocol uses 32 warmups,
2048 iterations and warm archived sums. For 180M pipeline geometry, binary,
EEPROM, input and short-loop settings see the [3.1 receipt](story-distinguish-active-scanout-from-empty-video-result.md).
This run recomputed scores from those archived outputs.

```sh
export TMPDIR="$RUN_DIR"
t=tools/timing_candidate
python3 -B "$t/vi_bank_conflict_score.py" > "$TMPDIR/bank.json"
cmp "$TMPDIR/bank.json" docs/validation/wave5-vi-bank-conflict.json
for key in ntsc_score bank_trials; do
  python3 -B "$t/$key.py" > "$TMPDIR/$key.json"
  python3 -B "$t/$key.py" --verify "$TMPDIR/$key.json"
done
python3 -B "$t/bank_trials.py" --phases > "$TMPDIR/phases.json"
python3 -B "$t/bank_trials.py" --phases --verify "$TMPDIR/phases.json"
python3 -B -m unittest discover -s "$t" > "$TMPDIR/tests.log" 2>&1
python3 -B "$t/check_evidence.py" > "$TMPDIR/check.log" 2>&1
```

## Verification & AC Proof

Paths refer to [tools/timing_candidate](../../../../../tools/timing_candidate/).

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E03-REQ-04 | bank_trials.py:55 | test_projection_counts and independent CSV join | 144 paired decisions across two projections agree |
| E03-REQ-05 | bank_trials.py:115 | test_missing, test_empty_sum, test_invalid_archive | Removing a bit-13 active record leaves two unknown slots of six, paired hot retains 36, historical target stays 16 |
| E03-REQ-06 | bank_trials.py:85 | --phases and independent CSV join | All 18 same-repeat differences agree across both visits. Observed phase attribution BLOCKED without starting ticks |
| INV-1 | bank_trials.py:27 | git ls-files -s and local commands above | Index unchanged, no hardware or sibling writes |
| INV-2 | bank_trials.py:115 | git diff --exit-code -- crates, check_evidence.py | No core changes and 16 consistent historical checks |
| INV-3 | bank_trials.py:36 | test_identity, cmp | Duplicate, relabel and altered sum invalidate, archived prediction reproduced exactly |
| INV-4 | bank_trials.py:156 | --verify with source replaced by 64 zeros, sha256sum | Exit 2, independent snapshot digest agrees |
| INV-5 | bank_trials.py:160 | --verify after deleting paired from copy, then original | Invalid exit 2, original rejection exit 1 |
| OKR-3 | bank_trials.py:115 | bank_trials.py, ntsc_score.py | Open. Both NTSC alternatives rejected, 0/40 CP1, 0/42 CPU, historical 191/228 including 114/114 no-VI, bank 0/36 |

## Receipt

Candidate 2026-12-31 13:39:47 UTC, bank report 13:40:01 UTC.
Python 3.12.3, NumPy 2.2.6. Worker snapshot covers 2117 tracked paths
plus the 12 supplied NTSC files and three new bank files, excluding
result notes and local guidance. Hash sorted relative paths, each
followed by NUL and the raw SHA-256 of its bytes. Concatenate
`git diff --no-index --full-index --binary /dev/null FILE` in bytewise
path order over those 15 additions for the binary diff.

| SHA-256 subject | Digest |
|---|---|
| Full source | `ac572f2f1fea6e7981e299116eb5bb6973a83576dd453885f89a56498fa9a02c` |
| Binary diff | `2f06a7c9efb2b237005fd1af5e0fa2e430fc8efb4bccc458b09e0deec7f2803a` |
| git ls-files -s before and after | `e8c0da3d168beae82c6f79bc27fb811c2d87fd2e5de5133fb0d77c7b86db150e` |
| Clean-room crates | `1c08085853e1add7e1e6c35656b979d41cf30932fa3458acdc1b1c6ea5c6e989` |
| Python binary | `e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f` |
| bank_trials.py | `43258cbdbeffb150dd425b2338ae542bf279a2731749349e84ddbceeb72ab970` |
| bank_trials.json | `c502d631f5dc5fa1acf960e1586070653ec015c7290003d134dce91f77d3faa8` |
| phases.json (13:40:56 UTC) | `2a348088d4954203a063c880bbc965da19a97a4a0f86e9d26da01fd12c842649` |
| Pre-fix test log | `b35713b9427d24d7fd0b81aadc88ac29d12b2534e42db32c584ba88acd0ad0c7` |
| ntsc_score.json | `e9610ea6b5d9685b25d1c7afa8f6b864b7ca43eb4881892ab439372bb93b6f62` |
| tests.log (100 passed) | `d8d5b661deb4bd46b67b9ab965effd157694a6d41bdb31134eeae7796fc59706` |
| check.log | `96aac91253242422d62b2fea9a9a2c6a948aa61771da796a460cf9eb9d6988b2` |
| bands and bank.json | `5b1f5b578d1555d1817aaf6c445930fa9a996cf58c4af49cca6e1eece40f8011` |
| model | `d6b399838129cc5b42bd3213e60bd511a1e5fc0f5406bfbb426ff63e404f29ed` |
| pair | `54526d80d421c7dae92e56fb1bb8c119febd0cf64c11b9e5e09df0afaf568ddc` |
| pair_inventory | `e27f80e81f9360511fbaa764481c4cb498f9bc685d3f1c906d4af0ffe69b0f7a` |
| plan | `da900ba2034f5482a980d62a20a216a32b47ffab1f71501cbc95c8e8f9d54fa9` |
| vi | `5ba78afd43a328e2747ac32eaf22568f7f4a372419b4638174c96f6356211ce7` |
| vi_inventory | `58434c1a8db603ba41dba3b479decc93dd6be9de851bb21846987b2ab6fa0490` |

Parent check at 13:32:51 UTC recorded trueN64 144697b pinned to 7ca736c,
gameReplays de75582 and frameZero d1e9de2. Parent owns integrated pin
comparison. No hardware or probe generation. Skipped built-in review
per workflow. NOT VERIFIED for fresh proof, PI, paired platform, SP,
AI, SI, DP or reboot reruns. Independent warm and cold adjudication
remains blocked pending disjoint evidence. Next for story 3.3, run
`python3 -B tools/timing_candidate/bank_trials.py --verify "$RUN_DIR/bank_trials.json"`
on the reproduced receipt and keep the failed prediction out of release.
