# DP observations on the matched warm images

Both parent timing models miss 481 of 2,664 historical word comparisons.
The [overlap](dp-retirement/overlap.json) and [wait-first](dp-retirement/wait.json)
runs miss all 72 windows with CURRENT at END, command and pipe busy,
DMA idle and MI.DP low. These scores compare a single output per model
and image against every archived capture of that exact image.

The [development rules](../../docs/validation/dp-retirement.md) apply.
Only the 70-command terminal pair is the development target. These are
historical checks, including the 78-command pair. No fresh hardware,
cold resets or new proof axioms. Timing stays UNPINNED.

| Panel | Word misses | Joint window misses | Missed END with busy pipe and MI.DP low |
|---|---:|---:|---:|
| [Terminal](../../docs/validation/hourly-terminal.json) 70 | 84/372 | 48/96 | 24/24 |
| Terminal 78 | 96/372 | 48/96 | 12/12 |
| [Early acknowledgement](../../docs/validation/hourly-earlyack.json) 70 | 108/372 | 72/96 | 24/24 |
| Early acknowledgement 78 | 120/372 | 72/96 | 12/12 |
| [Progress](../../docs/validation/hourly-progress.json) 2,048 | 73/720 | 72/144 | No such sample |
| [FLUSH](../../docs/validation/architecture-initial.json) 2,048 | 0/432 | 0/72 | No such sample |

The table excludes 24 matching stage words, one per capture. Each model
contributes eight warm jobs with 888 words. Each image has three archived
captures, 24 in all. All six captures of a profile use two image hashes,
one normal and one silent. Both parent models recovered on every job.
Both missed the active early-acknowledgement eligibility gate on each
observer. This makes their suppression comparisons ineligible. The
post-write STATUS and MI.DP pair differed at 24/24 observations. Retain
these discrepancies when assessing a candidate.

[The earlier ledger](matched-jobs.csv) pins full image and parent log
SHA-256 values. The same eight jobs disagreed with the embedded synchronous
expectations at 168/888 words per build. The five differing words between
models remained wrong in all three matched captures each. This gives 15
changed errors, zero fixes and zero new misses against physical observations.

## Scoring

The [scorer](dp_score.py) checks the [archive set](triage.py), observer,
image digest, three-run coverage and restored output digest. The scope
is NTSC I_boot with 8 MiB and no controller input. The warm model uses
a same-image primer, at most 50 million steps per leg and a 120 second
invocation budget. The physical horizon is each probe's finite guest
sequence. No model step count is inferred for the console.

* A word is one 32-bit guest field. A packed field counts once, even
  if both STATUS and the interrupt bit differ.
* A joint window uses exact masked STATUS, CURRENT and MI.DP together.
  FLUSH records only CURRENT equality with END in the immediate window.
  The timeline reports that value as a Boolean and all other CURRENT
  values as byte offsets from 0x002e0000. STATUS, CURRENT and MI.DP were
  read sequentially. A window cannot resolve exact device event order.
* Busy bits use mask 0x160. The delayed-state target requires 0x60
  under that mask, END and no MI.DP. The joint match also checks the
  FLUSH latch. The immediate read following MI_MODE in the early ACK
  test has no second CURRENT and is scored as a separate STATUS/IRQ pair.
* The normal progress image varies on case 2563. Immediate STATUS and
  CURRENT offset were 0x164 and 0x50 in repeats one and three, 0x124
  and 0x48 in repeat two. Taking a separate modal value for every image
  and field leaves two mismatched words and one mismatched joint window.
  This empirical minimum applies only to one fixed prediction per image
  against these repeated observations. No observation was discarded.
* The optional regression diagnostics require eligible controls, exact
  delayed windows, exact post-write pairs, no new historical word miss
  and no case with more word or joint misses. They are an additional
  check on individual regressions. They do not select parameters or
  replace the development rules.

## Reproduction

Run these from this directory.

```sh
python3 -B -m unittest test_dp_score
python3 -B dp_score.py dp-retirement/overlap.json
python3 -B dp_score.py dp-retirement/wait.json --baseline overlap --timeline
```

Use `--rows` to list the per-case scores and every residual in order of
job ID, source archive and ordinal, case, index, hardware word, model word.
For a private replay, use the [matrix format](rdp_replay.py) with
`inputs`, `hashes` (cold then warm) and the eight warm DP discovery
directories under `replayed`. Run
`python3 -B dp_score.py --build MATRIX > candidate.json` and then
`python3 -B dp_score.py candidate.json --baseline overlap --rows`
or choose `wait` for the wait-first parent. Keep challenges and raw
output private. The decoder checks the frozen input set, manifest,
primer, final block, sequence numbers, CRC, checkpoints and guest
predictions independently of agreement with either reference.
