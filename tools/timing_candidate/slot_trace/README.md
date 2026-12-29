# Synthetic VI slot traces

[The reduced report](summary.json) covers 48 scratch schedulers, 14
fresh one-step cases each. Every field of the 5,312 recorded scheduler
slots and 672 load endpoints matched the Python predictions. The slots
include 3,112 active VI transfers with 2,440 row hits and 216 refreshes.
Refresh can coincide with an active transfer in the same slot.

**Scope.** Each case uses `I_synthetic`, an empty ROM (SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`),
no controller input, halted RSP, 4 MiB NTSC and k = 1 CPU step. No
new axioms. Timing remains UNPINNED. All 14 inputs remain unresolved
against silicon. The cases seed a phase and assume continuous scanout
with static registers. They cannot determine the physical timing,
reconstruct earlier register writes, or settle the warm-run discrepancies.

## What the trace shows

The harness executes a cold cached load from physical 0x2000 with an
uncached instruction fetch. The CPU uses bank 0 so its load leaves
the VI rows in banks 2 and 3 available for inspection. A scratch patch
records the values used inside the actual scheduler and burst target
functions. The host prints after the step. Buffer overflow or a failed
halt guard leaves an incomplete trace which the checker rejects.

* Cases 1–3 request 160 nominal pixels across the full, left and right
  windows. Cases 4–6 do the same for 240. Five or eight 64-byte requests
  cover the nominal span, plus the optional extra fetch at slot zero.
  The last 240-pixel request includes rounding to a whole burst.
  For midpoint timing the first regular offsets are 7,950, 6,471 and
  21,261 ticks at 160 pixels. All three loads finish with bus-free tick
  35,163. Checking only the endpoint loses these differences.
* Case 7 spans two full lines. In the recorded event-LS11 example,
  slot zero refresh runs from tick 2,961 to 3,447. The extra VI fetch
  starts at 3,447. Index 1 hits bank 2 row 511 at 0x2fffc0. Index 2
  misses at 0x300000 in bank 3 row 0. The next line starts 35,750
  ticks later and advances the source by 640 bytes.
* Cases 8–10 service earlier requests across the start and end of
  active scanout and a source row boundary. Cases 11–12 look ahead
  across the first active edge at fixed/leading and midpoint offsets.
  Cases 13–14 isolate refresh disabled and enabled at slot zero.

## Reproduce

Use Python 3.10+ in this directory. The first command checks the
published counts, samples and all 48 hashes against independently
regenerated slot predictions. It cannot authenticate the original
execution. The second prints a **prediction** for inspection.

```sh
python3 -B oracle.py --verify summary.json
python3 -B oracle.py --expected event-LS11
python3 -B -m unittest -v test_slot_trace.py
```

For actual traces, use a separate archive for each variant. From this
directory, run the following in Bash with cargo-rattle available. Keep
logs and instrumented code in scratch. The installer modifies the
scratch pipeline source and creates a new package in that tree.

```bash
set -eu
src=$PWD
work=$(mktemp -d)
mkdir "$work/logs"
for mode in legacy event; do
  for name in {F,L,M}{B,S}{0,1}{0,1}; do
    tree="$work/$mode-$name"
    python3 -B ../schedule.py "$name" 0 "$tree"
    if [ "$mode" = event ]; then
      (cd "$tree" && git apply "$src/../event.patch")
    fi
    label=$(python3 -B instrument.py "$tree")
    test "$label" = "$mode-$name"
    (cd "$tree/tools/slot_trace" && cargo-rattle build --release &&
      target/release/slot_trace > "$work/logs/$label.log")
  done
done
python3 -B oracle.py "$work/logs" > "$work/reduced.json"
python3 -B oracle.py --verify "$work/reduced.json"
```

## Format and independent calculations

All fields are decimal. Values after `S` follow `sample_columns` in the
report, omitting the variant prefix. Line tick plus offset gives nominal
time in 562.5 MHz ticks. Refresh and VI service each have a separate
start and exclusive end, zero when absent. Disabled slots carry
half-line 1024. Enabled slots outside the vertical window keep the
half-line but leave address, bank, row, hit and service fields zero.
`E` gives case, count, loaded value, final bus-free tick, row 2 and
row 3 (65535 when unopened).

The oracle takes nominal pixels directly from the case definition.
It uses rational leading or midpoint window fractions, rounding to
the nearest tick with ties up. Fixed timing begins at 4,992 and steps
by 2,958. Legacy uses the service half-line. Event mode adds the
signed elapsed tick displacement to the current sub-line phase,
divides by 17,875 rounding down and wraps the half-line modulo 525.
The active interval is [37,511). Service begins on a nine-tick clock
boundary after previous reservations. VI takes 99 ticks on a row hit
or 144 on a miss. Refresh occupies 486 ticks when selected and enabled.
The CPU cold load costs 99 bus ticks after arbitration and both passes
over pending slots. The checker requires exact ordered ASCII output
including newlines and rejects missing, extra or relabelled traces.
