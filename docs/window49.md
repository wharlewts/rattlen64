# Window 49 · SP DMA busy and Count observations

**An immediate poll saw busy on all 72 transfers and none of the 72
address-only controls.** Both emulator modes returned idle on the first
poll in every case. Even the address-only controls disagree on elapsed
Count. Correcting just the DMA busy flag cannot resolve both discrepancies.

## Matched experiment

The SP remained halted. Each image ran the [Window 32](window32.md)
packet sequence, six RDRAM-to-SP and six SP-to-RDRAM transfers. The
packets exercise eight and sixteen bytes, two rows, skip, and SP bank
boundaries. The DRAM addresses were inside installed memory. The
synthetic 24-bit wrap regression in the [review](window47-reviews.md)
is a separate experiment.

The handwritten MIPS loop reads either SP_STATUS at 0xA4040010 with mask
12 or SP_DMA_BUSY at 0xA4040018 with mask 1. Each control replaces the
transfer launch with a write of the existing SP memory address. Each
delay variant moves the indicated number of NOPs from after the return
to directly after the launch. The five variants have the same size and
launch address. The poll and return move, so instruction fetch alignment
can affect timing. Compare wait variants against wait0. The shorter
images have a different layout.

| Image | Operation | One poll on console | Median Count delta | Most matching pairs possible with one fixed pair per packet |
|---|---|---:|---:|---:|
| dma48 | Address only, status | 36/36 | 24 | 34/36 |
| dma52 | Address only, busy | 36/36 | 24 | 32/36 |
| dma32 | Transfer, status | 0/36 | 55 | 25/36 |
| dma49 | Transfer, busy | 0/36 | 55 | 28/36 |
| wait0 | Transfer, busy, 0 NOPs | 0/36 | 55 | 27/36 |
| wait8 | Transfer, busy, 8 NOPs | 3/36 | 55 | 26/36 |
| wait16 | Transfer, busy, 16 NOPs | 3/36 | 55 | 28/36 |
| wait32 | Transfer, busy, 32 NOPs | 6/36 | 55.5 | 26/36 |
| wait64 | Transfer, busy, 64 NOPs | 18/36 | 61 | 32/36 |

For wait64 all three repetitions agreed on which packets finished by
the first poll. Only the eight-byte read did so in the read direction.
All writes except the skipped two-row write finished by the first poll.
This is a useful discriminator for a scheduling model. The final column
sums the frequencies of the most common observed (polls, Count) pair
for each packet. It bounds a table keyed only by image and packet for
these records. A model with additional state can make different predictions.

## Evidence and limits

The [table](validation/window49.csv) contains all 324 warm observations.
Each of 27 captures had a fresh pre-run manifest, echoed nonce, ordered
records, duplicate telemetry and CRC checks. The lab passed positive,
intentional mismatch and checkpoint qualification. Video measured 720×480
over TCP for each run. Warm I_boot, 8 MiB Expansion Pak, no controller,
three-second capture wait, 65,536-poll guard, no cold trials. The two
emulator modes each ran once per image with a 50 million step limit per
phase. The same emulator observation is compared with three console
repetitions. The warm diagnostic runner SHA-256 was
`06ac1541ff91115dde3244e57daf2a9ddd2ae7f08bda3d58d006b0754ccfe454`.

Each mode matched 102/324 poll counts, 0/324 Count deltas and 0/324
complete pairs. All 324 timing comparisons per mode remain unresolved.
The eight other records per packet agreed within their respective
transfer or control groups. Timing is UNPINNED. No new axioms. This
experiment does not establish a universal latency or rule out any game
scenario. It leaves all dependent hardware equivalence claims open.

The [reducer](../tools/window47/polling.py) pins all nine ROM SHA-256
values and checks sealed artifacts. Raw images and manifests stay local.
To reproduce the aggregate table from the published observations run

```sh
python3 tools/window47/summarize.py docs/validation/window49.csv
```
