# Serial patterns in repeated Cause.IP2 measurements

This is a descriptive follow-up to the [repeat protocol](repeat_ip2.md).
Run from the repository root. Supply additional campaign files in visit order.

```sh
python3 -B tests/hw_probes/serial_ip2.py docs/validation/hourly-repeat.json
python3 -B tests/hw_probes/serial_ip2.py docs/validation/hourly-repeat.json --csv
python3 -B tests/hw_probes/serial_ip2.py docs/validation/hourly-repeat.json "$NEXT_VISIT"
(cd tests/hw_probes && python3 -B -m unittest test_serial_ip2 test_repeat_ip2)
```

## Reading the output

Each reset has three cycles of 40 trials, each with eight controls and
eight instances of each SP transition. The original one-gap-later rule
expects the old level at gap 18 and the new level at gap 19. For A and B
(acknowledge and assert at 18) it predicts early IP2 of 1 and 0. For C
and D (the same actions at 19) it predicts 0 and 1. Gap counts instructions.
Elapsed time and relative phase remain UNPINNED.

* Within each transition, `bits` marks departures from this rule with 1.
  `raw_ip2` retains the actual level. Runs continue across cycle boundaries
  within a reset. Lag 1 compares consecutive instances of that transition,
  often separated by other trials. `adjacent` restricts comparison to
  successive trials at indices 4 and 5 of each case.
* Lag 8 compares identical positions in successive cycles. Lag 16 compares
  the first and third cycles. `fixed` groups the three observations at
  each position. Alternation means 010 or 101. These windows overlap.
* A context failure replaces that departure bit with `?`, breaks runs
  and invalidates pairs touching that endpoint. Any context or frozen
  control failure marks the run ineligible and exits nonzero after printing
  diagnostics. Integrity errors stop reconstruction.
* For each observer, `histories` aligns three resets by exact case and
  index. Recurrent means at least two departures there. Between consecutive
  blocks, the JSON lists positions with changed counts and reports the
  later count minus the earlier one. Unknowns give a null delta. Resets
  remain separate, with no pairing by reset ordinal between visits.
  Supply distinct visits only. The tool rejects identical file hashes but
  cannot authenticate the original telemetry or establish independence.

## First visit

[hourly-repeat.json](../../docs/validation/hourly-repeat.json) covers one
console, warm `I_boot`, 8 MiB Expansion Pak, halted RSP, CPU interrupt
delivery disabled and no controller requests. No new axioms apply.
ROM SHA-256 values are
`0297c742fa879b2bb80e029ccebf3fc79d7fa24d87c5fa708a8257721be3c1ad`
(normal) and
`0cb04d077fe163a670d20c1a6a00b4d2e02518e1a43c29e39752497101a45604`
(silent). All 720 trials remain unresolved. The archived model differs
on 326 words. All 144 controls match the frozen rule, with zero context
failures across all trials.

| Reset | Observer | Model differences | Departures by cycle | Lag 1 flips /92 | Lag 8 flips /64 | Lag 16 flips /32 | Adjacent flips /12 |
|---|---|---:|---|---:|---:|---:|---:|
| 1 | normal | 56 | 0, 2, 2 | 8 | 6 | 2 | 1 |
| 2 | silent | 55 | 0, 1, 0 | 2 | 2 | 0 | 0 |
| 3 | normal | 54 | 0, 0, 0 | 0 | 0 | 0 | 0 |
| 4 | silent | 51 | 2, 2, 1 | 10 | 7 | 3 | 2 |
| 5 | normal | 56 | 0, 0, 2 | 4 | 2 | 2 | 0 |
| 6 | silent | 54 | 0, 2, 2 | 8 | 6 | 2 | 0 |

The 16 departures in 576 target trials each lasted one observation
within their transition stream. Across 192 fixed triplets within resets,
176 were 000, two were 100, seven were 010 and seven were 001.
Within each observer's three resets, the only recurring location was
silent A at 2506.8, with history 011. These counts leave serial dependence,
stationarity, observer effects and causes open. Handler acceptance is outside
the measurement.
