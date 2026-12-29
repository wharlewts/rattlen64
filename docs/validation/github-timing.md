# Timing experiments worth repeating

The most useful independent comparison for our [VI discrepancy](../critical-vi.md)
is the cache timing suite in **nemu64-test**. It already varies the bank
relative to the displayed buffer. Our next independent variable should be
the framebuffer origin. Keep the CPU addresses and instruction sequence
fixed while moving the source of scanout.

## What the repositories measure

| Source inspected | Useful control | Limit for this project |
|---|---|---|
| [nemu64-test cache timing](https://github.com/thelemmy/nemu64-test/blob/2084333b19399632d9f33a734b3c053392d60b65/src/tests/timing/cache.rs#L206-L314) | Derives a 1 MiB bank from the front buffer, tests loads in that bank and the next, and uses an 8 KiB alias to force a miss. Also tests video disabled. | Moving the CPU address can change its row and its interaction with other traffic. Its acceptance ranges do not calibrate our loop. |
| [nemu64-test statistics](https://github.com/thelemmy/nemu64-test/blob/2084333b19399632d9f33a734b3c053392d60b65/src/tests/timing/cache.rs#L122-L204) | Tests range, median and average separately. | A central value alone loses the outlying blank-mode visit in our archive. Keep every sample and the original interval test. |
| [n64-systembench](https://github.com/rasky/n64-systembench/blob/845635c68c759c92595edaf5369e76332ebb321d/src/main.c#L153-L169) | Issues six uncached RAM writes before a VI register write benchmark. | A useful way to vary prior traffic. Six writes do not establish buffer capacity or when Cause changes. |
| [RDP Timing Tests](https://github.com/Thar0/RDP-Timing-Tests/blob/a81ced93b28d51b920b5f9470d0bcc5f03726ae4/README.md#L3-L26) | Repeats rectangle draws while varying scanout, framebuffer and depth-buffer banks. | This measures DP rendering, whereas our disputed path is CPU data service. Keep DP idle during the CPU experiment. |

The [previous systemtest repository](https://github.com/lemmy-64/n64-systemtest/blob/196f5421173220eb2f63a7a99c64795dc0ea0698/README.md#L1-L16)
points to the successor already used in our [external suites](../../tools/external_suites/README.md).
Counting both as independent validation would duplicate evidence.

## Discriminating test

Use two initialized, disjoint framebuffers one MiB apart. Keep VI geometry
and pixel contents identical. Pair each origin with active and blank
scanout. Check restoration, control bits, the loaded word and the timed
instruction sequence. Record a vertical position bracket and keep the
hot-cache negative control. Cross the two CPU conflict placements with
the two origins. A scanout-bank interaction predicts the larger active
penalty will follow the matching bank when the origin moves. A fixed
CPU-address explanation predicts no reversal. A stable hot-loop effect
would confound both interpretations.

For the posted-store question, measure identical SW and Cause PCs with
prior uncached writes versus matched NOPs. Distinguish the final pending
source and mask from the early IP2 observation. Separate an intervening
uncached read from an equal number of arithmetic instructions.

These are source comparisons and hypotheses only. No external binary
was run for this review. No timing constants or test code were imported.
ROM, reset, input and horizon are inapplicable to the source comparison.
Both physical mechanisms remain unresolved. The earlier hardware
measurements retain their original scope and exclusions.
