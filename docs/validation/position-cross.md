# Separate VI boot and reporting changes

## Protocol before scoring

The [packaged position study](position-transfer.md) changed boot stages,
payload layout and reporting together. The −228 miss occurred twice on
the 240-pixel, silent, bank 2 cell of MB116. It was absent in the two
stub batches. To test the two changes separately, cross the original
and packaged payloads with each boot path. Keep complete payload bytes,
including the linked address layout, unchanged across boot paths.
Treat boot stages and their required load envelope as one factor.
Treat observer code, payload length and link layout as another.

Use the same 18 runner hashes, spans, modes, observers, CPU banks, warm
same-image primer, three fresh model challenges per leg type and
controls as in the packaged study. Scope is NTSC 8 MiB warm I_boot,
no input, k ≤ 50 million steps per primer and measured leg. No new
axioms. The two added corners require 864 offline legs. Failed controls
block interpretation. Preserve the existing 120 signed predictions and
24 unscored cells. Keep all 144 unresolved for silicon. Timing is UNPINNED.

For MB116 first inspect whether the miss follows the packaged boot,
the observer payload, both changes separately or only their combination.
Record any other misses in full. Report every cell's interval in each
corner. For each fixed payload, subtract the stub interval from the
packaged-boot interval. For each boot, subtract the plain payload
interval from the observer interval. Finally subtract the plain
payload's boot difference from the observer payload's boot difference.
For interval subtraction use [a,b] − [c,d] = [a−d,b−c]. Include both
existing batches in each available corner by taking the outer bounds.
Count differences excluding zero. These bounds describe the observed
inputs, without assuming statistical independence or extrapolating
to arbitrary inputs. No phase selection, retuning or physical transport.

## Results

**Only the combination of the packaged loader and observer payload
missed the registered threshold.** For MB116 at 240 pixels, silent
reporting, CPU bank 2, the interaction had to be strictly below −256
Count. Each observed interval at this location was a single value.

| Boot path | Plain payload | Observer payload | Observer minus plain |
|---|---:|---:|---:|
| Stub | −843 | −960 | −117 |
| Packaged ELF | −934 | −228 | +706 |
| ELF minus stub | −91 | +732 | +823 |

The loader change gave opposite signs depending on the payload. A
constant correction for the loader or observer alone cannot reproduce
these four values. The comparison leaves instruction placement, boot
history, memory traffic and clock phase coupled within each factor.
It cannot identify a physical cause.

Across all 144 cells the original stub, stub with observer and ELF with
plain payload each matched 120/120 scored predictions. ELF with observer
matched 119/120. Each corner retained 24 unscored cells. Both new panels
passed all controls. Their 864 new model legs used distinct challenges.
The independent comparisons below include both earlier batches for
each of the original corners as specified above.

| Interval difference | Above zero | Below zero | Contains zero |
|---|---:|---:|---:|
| Change boot with plain payload | 75 | 55 | 14 |
| Change boot with observer payload | 70 | 64 | 10 |
| Change payload with stub | 42 | 49 | 53 |
| Change payload with ELF | 66 | 77 | 1 |
| Difference of boot effects | 62 | 68 | 14 |

The [image guide](../../tests/hw_probes/vipos_cross.md) records the
complete hashes and rebuild procedure. The [reduced observations](../../tools/timing_candidate/position-cross.json)
contain no executable images. From `tests/hw_probes`, run
`python3 -B position_effects.py --cells` for every corner and signed
difference, or omit `--cells` for the totals. To reconstruct the archive
use `--build ROOT` with one directory per crossover kind and summaries
named `BINARY-SPAN.json`. The primary protocol was committed at
`cef3c31` before scoring. All 144 hardware cells remain unresolved.
