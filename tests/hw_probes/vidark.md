# Does blanking change the VI origin effect?

This discovery test compares the [early scanout experiment](vibank.md)
with the [blank-mode control](../../docs/critical-vi.md) **within each
run**. Only bits 0–1 of VI_CTRL select video mode. See the [VI register
reference](https://n64.readthedocs.io/#video-interface). The control
starts in 16-bit mode (2). The experiment writes either the saved value
or that same value with bit 1 toggled to request blank (0).

## Before collecting data

For each CPU placement and observer separately, take the clean conflict
sums in four cells. Define A as same minus other origin while active,
B as same minus other while blank and D as A minus B. Report the three
paired values for each contrast and the most conservative bounds using
all cross-pass combinations of the cells. Also report active minus
blank for each origin. No pass or observer pooling, rounding or outlier
exclusion. Keep drift visible even if every control passes.

- **Primary prediction** — active scanout makes the same-bank penalty
  larger. Require A and D lower bounds above +1,024 and B wholly
  within ±1,024 in both CPU placements and both observers.
- A mode-independent origin cost predicts positive A and B and D
  wholly within the band. A uniform scanout cost alone predicts
  positive active-minus-blank in both origin cells with A, B and D
  inside the band. A model with no such sensitivity predicts all five
  contrasts inside the band.
- An upper bound below −1,024 indicates a negative contrast. Keep
  all threshold-straddling or inconsistent outcomes unresolved.
  Failed controls invalidate the affected observer. Never turn a timing
  result into a fixed pass or infer the physical row map from this test.

Scope is an NTSC 8 MiB console, I_boot, no input, one reset class per
batch, three normal then three silent captures. The silent build also
initializes video, suppressing only the intermediate checkpoint.
This experiment inherits the consecutive Count and 1 MiB grouping
hypotheses. Neither immediate scanout cessation nor suppression of all
VI memory traffic follows from a control readback. Mode changes can
affect sync and timing independently. Prior padding failures remain open.

## Timing and safeguards

Both builds initialize active NTSC 320 × 240 RGBA5551 scanout at
0x00100000. Fill and verify 256 KiB at each of 0x00200000 and 0x00300000.
The two cached load addresses are 0x00280c40 and 0x00380c40 physical.
Prime each with itself or toggle address bit 13 before the timed load.
Verify both values and the target word at +8. Across the two CPUs the
order of the eight relative cells is reversed.

Change VI_ORIGIN at half-line 516 and gate the requested mode at 80.
Each gate permits 262,144 reads with video active. The same 44 words
at 0x80000a80 as the early experiment run 32 warmups and 2,048 measured
iterations, accumulating (E0 + E1) − (S0 + S1) modulo 2^32. Sample end
phase and mode, restore the full saved control immediately, and check
it before polling again. Require an even end half-line in 82–510.
No blank-mode synchronization wait. Restore origin and control on
completion, timeout or bad per-visit mode restoration.

Require hot 18,432 and conflict excess over hot between 32,768 and
393,216 inclusive, phase tally at most 2,048, zero marker and data
masks, readbacks as requested, clean entry and final checks. Default
untimed replay instead requires 32,768, tally 2,048 and marker 3.
Do not infer timing from this replay.

**Blank may interrupt video sync.** Follow the existing capture protocol.
Retain every failed attempt separately, including RTSP loss. Do not
accept a missing frame, a stale replay or a partial batch. Selection
effects remain possible even when all subsequent runs pass.

## Discovery records

Use 124 auxiliary words and zero reserved detail. No fixed passes.

- 2520 stores completion 0x56444b31, masked control 0x20e, original
  origin, width, buffer error, DP busy bits, V_SYNC 525 and H_SYNC 0xc15.
  Codes 1–5 replace completion on entry guard failure, buffer mismatch,
  timeout at 516, timeout at 80 or per-visit restoration failure.
- 2521–2536 store origin, packed start, packed end, paired sum, phase
  tally, Count marker and load error. Bits 0–9 hold the respective
  half-line, bits 10–19 the respective VI_CTRL masked by 0x30f (active
  0x20e or blank 0x20c). End bits 20–29 additionally hold the masked
  restored control 0x20e. Remaining bits must be zero.
- 2537 stores final XOR differences from masked control, saved origin
  and width followed by DP busy bits. Require four zeroes.

| CPU bank | Prime | Same active | Other active | Same blank | Other blank |
|---|---|---|---|---|---|
| 2 | Hot | 2521 | 2528 | 2522 | 2527 |
| 2 | Conflict | 2523 | 2526 | 2524 | 2525 |
| 3 | Hot | 2536 | 2529 | 2535 | 2530 |
| 3 | Conflict | 2534 | 2531 | 2533 | 2532 |

## Offline commands

Run from the repository root. Never upload the emulator images. Supply
the same private loader reference and license as the paired guide. The
adapter requires separate normal and silent physical images. The offline
audit checks the full captures and returns nonzero on any raw drift or
failed control. Its JSON preserves every accepted visit for interpretation.

    h=tests/hw_probes
    make -C "$h" vidark-images
    python3 -B "$h/vidark_study.py" model "$RUNNER" "$h/build"
    python3 -B "$h/vidark_study.py" build "$LIBDRAGON_ROM" "$LIBDRAGON_LICENSE" "$BUNDLE"
    python3 -B "$h/vidark_study.py" model "$WARM_RUNNER" "$BUNDLE" --warm --repeat 3
    python3 -B "$h/vidark_study.py" audit "$BUNDLE" warm "$N1" "$N2" "$N3" "$S1" "$S2" "$S3"
