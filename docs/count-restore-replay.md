# Replaying the Count restore experiments

## Disagreement at one instruction

In the [Window 22 base](window22.md) case 2015, the opt-in pipeline
restores Count before IP7 is latched. The relevant code runs twice.
The first visit supplies case 2011. Keep these visits separate because
a line fill can change which Count values the guest observes.

On the second visit, just before the restore at PC `80000e98`, the
pipeline trace has Count `ffffffff`, second half, Compare zero, both
write waits expired and IP7 clear. A clock charged for issuing MTC0
increments Count to zero. The pipeline checks equality before this
increment. The restore then replaces Count. The later Cause read at
`80000eac` returns IP7 clear. The base warm observations in Window 22
instead have IP7 set. Both software interrupts in this case precede
the Count sequence. Matching their EPCs separately checks interrupt
sampling and says nothing about delivering a masked timer interrupt.

Three isolated changes make different predictions. These substitutions
are UNPINNED and apply only to the pipeline, at the CPU instruction
that writes Count. They leave the architectural register helper alone.

| Model | Change | Gap 8–11 Count relative to Compare | Gap 8–11 IP7 |
|---|---|---|---|
| original | Unchanged | −2, −1, −1, 0 | 0, 0, 1, 1 |
| [sample](../tools/external_suites/restore-sample.patch) | Sample outgoing equality when neither write wait is active | −2, −1, −1, 0 | 0, 1, 1, 1 |
| [short](../tools/external_suites/restore-short.patch) | Shorten the Count wait to one clock | −1, −1, 0, 0 | 0, 1, 1, 1 |
| [stall](../tools/external_suites/restore-stall.patch) | Charge a further clock before writing Count | −2, −1, −1, 0 | 0, 1, 1, 1 |

The table refers to single-pass case 2015, record zero. Count comes
from one instruction before the restore. IP7 comes from the final
Cause sample. All four alternatives predict SW1 EPC `8000131c` twice.
An additional clock can mimic an equality sample in the short tests.
The separate issue-rate tests below distinguish these explanations.

## Image and record map

All variants start with the two local k4 controls pinned by
[timer_prefix.py](../tools/external_suites/timer_prefix.py). Only
the 19-word window from `80000e64` through `80000eac` and the two
header checksum words may change. The [builder](../tools/external_suites/restore.py)
compares GNU assembler output against separately encoded words before
checking both final ROM hashes in the [inventory](validation/restore-layouts.csv).
The case and record order remains unchanged. Both visits use the same
replacement. In the tables, `before` and `cause` are the raw aux and
detail of 2015 record zero.

* [Spacing and acknowledgement](validation/restore-predictions.csv).
  In [restore.S](../tools/external_suites/restore.S) slot 0 writes
  Count at `80000e74`. The gap gives the restore slot. Slot 14 reads
  Cause. Base and single9 retain the earlier Cause in aux. Pair9 and
  gap9 add the Count read for the two-pass and one-pass versions.
  Early and late write Compare zero one slot before and after restore,
  respectively. Early moves the Count read back to avoid collision.
  Short8 starts three ticks below zero. Held-out flat layouts omit the
  branch. Long layouts start five ticks below zero.
* [Translated targets](validation/restore-translated.csv). A Compare
  write immediately precedes Count. Zero, mid and high set targets of
  `00000000`, `40000000` and `80000000`. The first Count write
  starts four below the target. Record 1 detail reads Compare back.
* [Cause visibility](validation/restore-visibility.csv). Both words are
  Cause. Before9 samples one instruction before restore. After8 and
  after10 sample one instruction after it. Cause9d1 through cause9d4
  vary delay from the gap-9 restore. Preclear9 acknowledges one slot
  before that restore. Clear9d1 through clear9d3 vary delay after the
  acknowledgement one slot after restore. The second sample stays at
  slot 14 in all cases.
* [VI and DP clocks](../tools/external_suites/restore_clock.S). Aux
  packs VI_CURRENT before and after a loop into high and low halves.
  Detail is the DPC_CLOCK difference modulo 2^24. The VI calculation
  assumes V_SYNC 525, elapsed time below one field and no field parity
  correction. The four-instruction loop runs 30,000 or 60,000 iterations.
  One instruction varies between NOP, MTC0 Count and MTC0 Compare.
  At two RCP ticks per three CPU clocks, a sustained extra clock per
  Count write adds 20,000 or 40,000 DP ticks. Compare is a control
  for the baseline MTC0 issue cost.
* [Nested DP reads](../tools/external_suites/restore_dp.S). Aux and
  detail are outer and inner DPC_CLOCK intervals, each modulo 2^24.
  A quartet of reads brackets the same NOP loop. The first read
  moves from `80000e74` to `80000e80`. Suffix `once` runs one
  iteration instead of 60,000. The burst layouts remove the loop
  and separate reads by one, two or three instruction slots.
  Subtract inner from outer to measure the two additional intervals.
  Compare the two visits to separate a possible fetch stall from the
  cost that remains when the code is resident.

## Reproduction and scope

Use revision `eddb5f65ad4388acdd1f2ada20dd9c8717bdd460` for the
console crates, runners and regression inputs. Use this report's
probe scripts, assembly and validation tables. Work in disposable
copies. GNU MIPS binutils must provide `mips-linux-gnu-as` and
`mips-linux-gnu-objcopy`. K4 contains the normal and silent
`next_order` images with the original two-stage IPL3.
No game, lab service or connected console is needed.

```sh
python3 -B -m unittest discover -s tools/external_suites -p test_restore.py
python3 tools/external_suites/restore.py "$K4" "$IMAGES"
(cd tools/nemu64_runner && cargo-rattle build --offline --release)
runner=tools/nemu64_runner/target/release/nemu64_runner
python3 tools/external_suites/restore_replay.py "$runner" "$IMAGES"
python3 tools/external_suites/restore_replay.py "$runner" "$IMAGES" --pipeline
```

In a separate checkout apply the [experimental primer](../tools/external_suites/warm-entry.patch),
rebuild and repeat both replay commands with `--warm`. Use a fresh
checkout per alternative. Apply its single patch in addition to the
primer, rebuild and replay with `--warm --pipeline --model sample`,
substituting `short` or `stall` as appropriate. Use the unmodified
cold runner for baseline comparisons. These are emulator checks only.

The scope is I_boot, NTSC 8 MiB, no controller, 50 million steps per
IPL3 phase. Cold boot and same-image warm re-entry are separate. The
primer preserves RCP and RAM but omits timed NMI. Each run stages a
fresh host nonce outside the hashed image. The checker requires EMUX
exit and validates framing, nonce, sequence, checksums, mode and record
identity. For 36 deterministic layouts it compares every aux and detail
word of the two builds and checks the pinned output hash. Clock phase
can change with checkpoint work and nonce. The 17 clock layouts retain
all differences and reject observer drift outside record zero of cases
2011 and 2015. The issue-rate check also tests the hot DP interval.
No extra proof axiom is introduced. Emulator agreement cannot establish
hardware equivalence. No candidate here is a verified production change.

## Software checks

The 106 images reproduced the pinned hashes. All 252 deterministic
observer pairs matched across 92 records, with zero digest differences
from the selected prediction or baseline. The 36 warm pipeline digests
for sample and stall coincide. Sixteen differ between sample and original.
The remaining 119 clock pairs are reported separately. Counts below
give the number of pairs with at least one different clock record.
No pair differed outside the two permitted clock records in those layouts.

| Runner and mode | Runner SHA-256 | VI and DP / 6 | Nested DP / 11 |
|---|---|---:|---:|
| orig-cold | `72b8fdc3207dc5895182123c7ab65bac1f4810bf22d2c82a948c5937a9663f64` | 6 | 0 |
| orig-cold-pipeline | `72b8fdc3207dc5895182123c7ab65bac1f4810bf22d2c82a948c5937a9663f64` | 6 | 6 |
| orig-warm | `6f7425296aaef5dd1e301375ae70b030bd6308f305fa3381ad67318f2273d8ed` | 6 | 0 |
| orig-warm-pipeline | `6f7425296aaef5dd1e301375ae70b030bd6308f305fa3381ad67318f2273d8ed` | 6 | 5 |
| sample-warm-pipeline | `9826feff979e7f97f5df5aa7deb682aa855d8aa0e84570817975e8a1a32edd55` | 6 | 4 |
| short-warm-pipeline | `fbf1fcd0e5a9a9deef783b648b0d3d9005fa13c56160d66a89004e8636c33b88` | 6 | 5 |
| stall-warm-pipeline | `2f81a362892c95e02f2e0dd423c0304008c27b64150111c7a70373a5b197b264` | 6 | 3 |

The separate cold sample experiment used nemu runner
`969ffa24cf41c8373aa55584555953ade89560e3a50b322103d06dbdfb51aeec`
and ROM runner
`fe0223b69ed8d5e4a6ae4f741406c0f0536fc22dff6e93877713b48b1179654a`.
In pipeline mode the [16 system test logs](validation/systemtest.csv)
and [78 boundary results](validation/timer-boundary.csv) remained
byte-identical to the baseline. Six boundary points exhausted their
budgets. Two of five standalone COP0 checks still failed. All 249
[external records](validation/external.csv) matched after dropping
elapsed time, including status, detail and reported framebuffer checksum.
Nine external outcomes remain unresolved. The linked inventories pin
the separate ROM hashes and horizons. Each starts from cold I_boot or
the runner's synthetic post-IPL3 state, NTSC 8 MiB without controllers.
These overlapping suites include uncorrected guest failures.
