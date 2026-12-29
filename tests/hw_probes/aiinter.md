# Can swapped STATUS and LEN loads separate an early read from a late beat?

**Yes, when a beat retires or promotes a descriptor.** Exchanging the
first two loads (`STATUS` then `LEN` becomes `LEN`, `STATUS`, `LEN`)
places `STATUS` at the +44 clock sample without adding an instruction.
On an eight-byte head descriptor, that single swap separates an early
first `LEN` read from a beat delayed by eight or nine clocks, even at
trial 2416 where promotion leaves both `LEN` reads equal to eight.
These results validate an experimental model distinction. All ten
physical differences in [carryover](aicarry.md) remain unresolved.

## Guest variants and frozen predictions

The [plan](aiinter-plan.md) fixes four long-hold guests (`256-sll`,
`256-lsl`, `8-sll`, `8-lsl`) derived from the [dual-LEN guest](aipair.md).
The [driver](aiinter.py) checks every linked machine word against
`check_paused` after inverting the designated edits and verifies that
`256-sll` matches the archived `long-paired` parent SHA-256 byte for
byte. Swapping the first two loads changes only the two words at
`0x824` and `0x828`. Changing the priming length from 256 to 8 bytes
changes only the immediate at `0x738`.

The [interleaved diagnostic patch](../../tools/timing_candidate/ai-interleave.patch)
extends `ai-pair.patch` so `mode = 1` (sample first `LEN` nine clocks
early) triggers at `0x824` on `lsl` guests and `0x828` on `sll` guests.
Its patched runner source SHA-256 is
`d828336f264348f1694461bb07775e438a55aacb07fb7e4921448678c95c3edd`.
Every intervention modifies exactly one trial while keeping primer
steps, prior trace prefix, and all unrelated guest words fixed.

## Results across 32 baselines and 384 interventions

Each row below summarizes eight matched runs (both read orders, both
reporters, challenges 33 and 34) with the packed guest word
`STATUS | (LEN1 << 3) | (LEN2 << 12)` and `MI.AI` after the second load
(`0x828`).

| Guest and trial | Early `LEN1` (`mode=1`) | Delay 7 | Delay 8 | Delay 9 |
|---|---|---|---|---|
| `256-sll` / `8-sll` 2404 | `0x40000040` (BUSY, 8, 0) | `0x40000000` (BUSY, 0, 0) | `0x40000040` (BUSY, 8, 0) | `0x40000040` (BUSY, 8, 0) |
| `256-lsl` / `8-lsl` 2404 | `0x00000040` (idle, 8, 0) | `0x00000040` (idle, 8, 0) | `0x40000040` (BUSY, 8, 0) | `0x40000040` (BUSY, 8, 0) |
| `8-sll` 2411 | `0xc0010041` (FULL, 8, 16, IRQ 4) | `0xc0010081` (FULL, 16, 16, IRQ 4) | `0xc0010041` (FULL, 8, 16, IRQ 4) | `0xc0010041` (FULL, 8, 16, IRQ 0) |
| `8-lsl` 2411 | `0x40010040` (BUSY, 8, 16, IRQ 4) | `0x40010040` (BUSY, 8, 16, IRQ 4) | `0xc0010041` (FULL, 8, 16, IRQ 4) | `0xc0010041` (FULL, 8, 16, IRQ 0) |
| `8-sll` 2416 | `0xc0008041` (FULL, 8, 8, IRQ 4) | `0xc0008041` (FULL, 8, 8, IRQ 4) | `0xc0008041` (FULL, 8, 8, IRQ 4) | `0xc0008041` (FULL, 8, 8, IRQ 0) |
| `8-lsl` 2416 | `0x40008040` (BUSY, 8, 8, IRQ 4) | `0x40008040` (BUSY, 8, 8, IRQ 4) | `0xc0008041` (FULL, 8, 8, IRQ 4) | `0xc0008041` (FULL, 8, 8, IRQ 0) |

All three frozen predictions held across every lane, reporter and
challenge:

* **2404 (single 8-byte descriptor):** Original order (`sll`) ties early
  `LEN1` with delays 8 and 9 (`0x40000040`). Reversed order (`lsl`)
  reads `STATUS` idle (`0x00000040`) under early `LEN1` and delay 7, and
  `BUSY` (`0x40000040`) under delays 8 and 9.
* **2411 (256-byte vs 8-byte head, 16-byte tail):** With 256-byte
  priming, `STATUS` stays `FULL` across both orders and all four modes.
  With 8-byte priming, reversed `STATUS` transitions from `BUSY` (early
  `LEN1` and delay 7) to `FULL` (delays 8 and 9), while `MI.AI` at
  `0x828` separates delay 8 (`4`) from delay 9 (`0`).
* **2416 (two 8-byte descriptors):** Promotion leaves both `LEN` reads
  at `8`, making all four modes identical in `8-sll` (`0xc0008041`).
  Reversed `8-lsl` separates `BUSY` (`0x40008040`, early `LEN1` and
  delay 7) from `FULL` (`0xc0008041`, delays 8 and 9), and `MI.AI` at
  `0x828` again separates delay 8 (`4`) from delay 9 (`0`). With
  256-byte priming, `STATUS` stays `FULL` across all modes and orders.

## Verification

From `tests/hw_probes`, rescore the [receipt](aiinter-results.json) and
run the negative controls:

```sh
python3 -B aiinter.py
python3 -B -m unittest test_aiinter test_aipair test_aidrift test_aiservice
```

Scope is synthetic warm NTSC `I_boot`, 8 MiB, no controllers, 50 million
steps per leg, 120 seconds per run. Image and runner digests are in the
receipt. No cold boots, physical captures or proof axioms. Timing
remains UNPINNED.
