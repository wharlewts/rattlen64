# One-step checks of VI request timing

Each case starts with an empty ROM, NTSC 4 MiB `I_synthetic`, halted
RSP, no input and empty row table. A single cached LW from a KSEG1
instruction stream must load 0x13572468. Check the bus-free tick and open
rows in banks 2 and 3. A row of 65535 is unopened. All 11 cases remain
unresolved against silicon. No new axioms apply. Timing is UNPINNED.

Copy this package directly to `tools/line_checks` in the scratch tree
produced by [schedule.py](../schedule.py). Build there. The four flags
must match the compiled timing, address progression, extra-fetch and
refresh options. Seeded ticks replace the constructor phase.

```sh
cargo-rattle build --release
target/release/line_checks L S 0 0 legacy
target/release/line_checks L S 0 0 event
```

The last argument selects only the expected values. Inspect stdout for
`LINE_CHECKS 11/11 MATCHED`. The legacy scheduler uses the service-time
half-line. The event prediction uses the half-line at the request's
nominal tick. Switching just this expectation should invalidate both
lookback and lookahead groups while retaining bank and refresh controls.

## Derivation

A half-line takes 17,875 ticks under the candidate's NTSC settings.
For the current half-line and remainder, add the signed difference
between the request tick and the current tick to the remainder. Divide
by 17,875 rounding down. Add that quotient to the current half-line
and wrap modulo 525. This predicts the request's half-line when the
registers stay fixed. It leaves the physical phase and historical
register changes open.

* **Lookback** uses tick 18,000 with 125 elapsed in the current
  half-line. Pending left requests through arbitration at 18,054
  predate the transition. At the start of active scanout the legacy
  same-row load ends at 18,108. Event timing predicts a miss at 18,153.
  A right-aligned 160-pixel window delays the first scheduled request
  beyond this arbitration point except under fixed timing. Separate
  loads in bank 0 preserve the VI row for inspection at both active
  edges and across a row change in the middle of scanout.
* **Lookahead** places a half-line transition 49 ticks ahead. The
  request arrives 54 ticks ahead for fixed and leading-edge schedules,
  or 57 for midpoint. The bank-0 cold load ends 144 ticks later if the
  request is active. The two cases cross opposite edges.
* **Bank crossing** starts at 0x002fffc0. Only stepped addressing puts
  the second burst in bank 3. At the second arbitration point that new
  row costs 45 more ticks than a hit. The independent CPU bank prevents
  a CPU row-hit discount from cancelling the VI miss.
* **Slot zero** has a baseline of 3,060 ticks. Serviced refresh adds
  486 ticks when RI_REFRESH bit 17 is set. The extra VI fetch adds 144
  and opens bank 2. The other groups seed cursor 1 to isolate scheduled
  requests.

Times and rows are deliberately seeded. The checks do not reconstruct
a cold boot, settle scanout initialization or constrain register writes
in skipped periods.

## Observations

With all 24 phase-zero configurations built twice, the 48 binaries
each matched 11/11 predictions. Switching the expected rule without
rebuilding invalidated the lookback and lookahead groups on all 48.
Every bank and refresh control still passed. For example, in LS00
the first left-window load finishes at 18,108 when the scheduler uses
the CPU service half-line. Reconstructing the earlier inactive
half-line gives 18,153. The paired right-window control remains at
18,153. These are synthetic bus ticks.

For the second build pass `--event` to schedule.py. This applies
[event.patch](../event.patch) before choosing the schedule. Use a
different scratch directory for each binary. The slot-level
[trace check](../slot_trace/) records the timing and bank arithmetic.
