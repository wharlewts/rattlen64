# Hardware questions from the Nintendo and SGI patents

The most useful lead for memory timing is [US6331856B1, figures 6A,
36 and 37](https://patents.google.com/patent/US6331856B1/en#description).
The three graphics filings give us more precise pixel tests. This review
uses selected design descriptions as hypotheses. Repeated drawings in
related patents count as one design source. None establishes which
revision Nintendo shipped or a new axiom for the model.

## Memory and bus contention

Go directly to the [internal bus, figure 6A](https://patentimages.storage.googleapis.com/cb/d3/de/ee843bd6ae146a/US6331856.pdf#page=15)
and the [register drawings, figure 37](https://patentimages.storage.googleapis.com/cb/d3/de/ee843bd6ae146a/US6331856.pdf#page=51).
Figure 37H shows valid and dirty bits per bank in the example. A useful
model experiment would remember the last page opened in each bank and
test when that state stops predicting latency. The drawing alone does
not establish the retail register map or page size.

| Design description | What the code does | Test that would distinguish the alternatives |
|---|---|---|
| Fig. 6A separates the 32-bit address and 64-bit data paths inside the RCP. It also describes a private SP to DP path. | [DP command fetch](../crates/n64/src/rdp_ops.rt) can select SP DMEM or RDRAM. [SP DMA](../crates/rcp_dma/src/sp.rt) guarantees the result of an operation. | Run the same short DP command list from DMEM and from RDRAM. Keep command words and output fixed. Measure CPU reads at different phases of the list. Use an idle DP control and record completion independently. |
| Fig. 36 places input and output buffers between the internal bus and Rambus. Figs. 37E–H describe overlap, refresh, error and bank status controls. | [RI](../crates/bus/src/regs.rt) stores six fields. [Timed CPU fills](../crates/n64/src/pipeline.rt) use a 40-clock base and an amortized penalty. | The [paired experiment](critical-pair.md) excludes a simple initial-phase explanation for 35 of 36 conflict sums under its assumptions. The [bank](critical-bank.md) and [upper memory](critical-expansion.md) tests change the priming address. Keep these separate from any future DMA timing test. |

[US6342892B1](https://patents.google.com/patent/US6342892B1/en#description)
also describes a write-only current-load register. The model reads it
back. Treat this as a documentation question until the retail register
map is confirmed. In particular, do not translate the example register
sequence straight into MMIO offsets. A DMA overlap register alone gives
no priority rule or grant latency. See the [CPU and memory references](r4300i-review.md).

### A reason to check the design against software

[The vector-unit description on PDF page 67](https://patentimages.storage.googleapis.com/cb/d3/de/ee843bd6ae146a/US6331856.pdf#page=67)
calls it CP1 and describes eight lanes of 16-bit data. The
[model vector dispatcher](../crates/rsp/src/valu.rt) also uses eight
lanes but decodes COP2, opcode 0x12. Keep the instruction encoding
grounded in [RSP tests](window58.md). The name in this design document
does not justify changing the decoder.

[The DP source test](../tools/dp_paths/README.md) reproduced all 16
synthetic observations. With identical five-command lists, the model
drew the same two pixels from both sources. Changing only the unselected
list left the result unchanged. Replacing SyncFull with SyncPipe
preserved the pixels and suppressed the interrupt. A zero-length list
left different status bits from the idle control. The test calls MMIO
directly, so concurrent CPU reads and physical timing remain open.

## Graphics controls

These checks use the executable model from the
[recorded console tree](validation/console-audit.json). All three
hardware comparisons remain open. The [existing scanout discrepancies](video-diagnostics.md)
still constrain broader claims.

### Silhouette coverage

[US5742277A, figures 6–7](https://patentimages.storage.googleapis.com/e9/9a/9b/7ce82de3a82ff8/US5742277.pdf#page=5)
and [figure 11](https://patentimages.storage.googleapis.com/e9/9a/9b/7ce82de3a82ff8/US5742277.pdf#page=7)
suggest testing fully covered neighbors and rejecting extremes. The
[VI filter](../crates/vi_ai/src/coverage.rt) uses six taps. The
[synthetic capture tests](../tools/rom_runner/test_capture.py) used
a 5×3 RGBA32 patch with center red 64, alpha 0x60, and two bright
neighbors at red 192.

| Placement and coverage | Center red, AA 0 and 1 | AA 2 and 3 |
|---|---:|---:|
| Both upper diagonals, alpha 0xE0 | 128 | 64 |
| One diagonal lowered to 0xDF | 64 | 64 |
| Both moved to immediate horizontal neighbors | 64 | 64 |

Raw center red stayed 64. This checks the consumer of coverage.
The [ZAP triangle path](../crates/n64/src/rdp_ops.rt) forces full
coverage, so producing general partial coverage remains open.

### Restoring truncated color

[US5699079A, figures 2–4](https://patentimages.storage.googleapis.com/d5/6b/98/06cbf6d15302bf/US5699079.pdf#page=3)
describes using neighbor comparisons to restore low bits. For an
interior five-bit channel of 16, zero-fill gives 128. Three neighbors
below it and five equal suggest 125. Three above and five equal
suggest 131. The model instead expands by bit replication.

The host test kept the raw RGBA5551 center at 0x8001 and changed the
three pixels above it from red 15 to 17. Red stayed **132** for both
patterns with VI control bit 16 clear and set, in both converted
capture paths. The [capture code](../tools/rom_runner/src/main.rt)
therefore misses this proposed spatial effect. Test matched hardware
patterns with restoration off and on, keeping scaling and gamma fixed.
A compressed video pixel cannot establish a one-code-value change
without capture calibration.

Both VI checks use I_synthetic, NTSC 8 MiB, pipeline enabled, default
pad state, no supplied input, 20,000-step cap and self-loops after 56
or 38 steps. The [36 captures](validation/patent-vi.csv) list all
16 synthetic ROM hashes and complete output digests. The runner for
that table was `33f6bcea543b53ccf61a2197696f7126768b8a26d64aee559fe13225b8072b3d`.
Zero unresolved host expectations. Neither is a physical measurement.

### Depth-range merging

[US5854631A, section 3](https://patents.google.com/patent/US5854631A/en#description)
relates fragment merging to depth range overlap. The console filing
connects depth range to the blender in figure 33. The
[opaque rectangle control](../tools/pipeline_smoke/src/depth_checks.rt)
varied primitive dZ on each of two draws over 0, 15, 16, 255, 256,
4095, 4096 and 65535, in both orders. Each draw sent six commands via
DP MMIO and checked the registers, cursor, coverage, color, stored depth
and adjacent sentinels before VI.

| Red and blue depths | Stored center bits | Outcome | Pairs |
|---|---|---|---:|
| 80 and 88 | 0x0028 and 0x002C | Red won in both orders | 128 |
| 80 and 87 | Both 0x0028 | First draw won | 128 |

The low two dZ bits followed the winner. All 512 draw observations
matched. The model masks dZ during this comparison. A future test should
hold center depths fixed while varying gradients on two complementary
partial fragments, then inspect the merged pixel before scanout.
Gradient-derived ranges, hidden bits and partial coverage remain open.

## Controller routing

[US6383079B1, figures 7 and 9A](https://patents.google.com/patent/US6383079B1/en#description)
describes per-channel selection and a RAM command list. The
[channel control](../tools/ports_smoke/src/channel_checks.rt) exercises
all 16 connection masks. It writes one four-channel list by SI DMA,
then reads twice with distinct pad samples without rewriting that list.
All 128 channel replies matched. Present channels returned their own
updated values. Absent channels set the receive error and preserved the
payload sentinel. Each list produced two poll-counter increments even
when no controllers were connected. That counter measures armed reads,
so it cannot stand in for the number of player inputs.

Depth and controller controls use I_synthetic, NTSC 4 MiB, empty cartridge
(SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`),
k = 0 CPU steps and direct model operations. Depth uses no pad input.
Controller samples are the four words in the fixture and the same
words XOR 0x101. Zero unresolved host expectations. The electrical
Joybus sequence and timing remain unmeasured. Timing is UNPINNED.

## Reproduction

```sh
make smoke SMOKE_TOOLS="tools/ports_smoke tools/pipeline_smoke"
(cd tools/rom_runner && cargo-rattle build --release --offline)
python3 -B tools/rom_runner/test_capture.py -v
```
