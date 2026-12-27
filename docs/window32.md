# Window 32 · DMA visibility and scanout controls

**The SP DMA data matched, but completion was visible too early in
the emulator.** On three warm captures from one 8 MiB console all 96
non-timing records per run agreed with both emulator modes. All 12
poll and Count records per run differed. Timing remains UNPINNED.
The results support keeping service timing separate from byte movement.

## SP transfers

The [measurements](validation/window32-dma.csv) preserve each observation
in submission order. Warm I_boot, no input, image SHA-256
`e267e70945e9b1b7b8e4ead69cfeb21dea1c3b436cfb2d75250b971d8af38cdd`.
The exclusive operator used separate manifests, echoed nonces, ordered
records and checked matching copies and CRC. Both timing modes used
the [warm primer](window20-warm.md), 50 million steps per phase and
runner SHA-256
`611449be1c9877e5e50fbb5783298e6d76f144c0f2fb33aa733f002d7f731800`.
No cold captures, model changes or new proof axioms in this experiment.

The SP stays halted. Each direction tests 8 and 16 bytes, two 8-byte
rows, an 8-byte skip between rows and transfers wrapping at offset FF8
in each SP bank. The external memory window is 00200FF8–0020100F
with guard words at 00200FF4 and 00201010. The six successive RDRAM
words start at 13570010 and the six SP words at 24680020. Software
primes the D-cache on both sides of the boundary. After transfer it
checks cached values, invalidates both lines, then compares refreshed
values, uncached memory and SP bank readback. This exercises a 4 KiB
boundary inside installed memory.

The handwritten MIPS observer reads Count before the LEN write, polls
SP_STATUS bits 2 and 3 up to 65,536 times and reads Count again.
The elapsed value includes instruction fetch and MMIO overhead.
Hardware required two polls on the 8-byte read and on all writes.
Longer reads took three to six. The skipped read took 3, 6 and 3 polls
across repetitions. The emulator always completed on the first poll.
[CPU-initiated DMA](../crates/n64/src/mem.rt) calls a synchronous helper
that clears busy and full before the caller's next load. A constant
delay would miss the observed variation. To separate service from
observer cost, hold the instruction cache state fixed, measure an
idle status loop, then vary one transfer length with fixed spacing.
Keep CPU/RSP contention and queued transfers outside these conclusions.

[Dillonb/n64's SP implementation](https://github.com/Dillonb/n64/blob/cd84737b6a1b83e8fef1edc2bd3562954df44300/src/cpu/rsp.h#L148-L260)
also selects the bank separately from the wrapped byte address and
applies skip between rows. This source comparison gives no independent
timing measurement.

## Installed-memory boundary

Run the separate model-only probe with

```sh
(cd tools/memory_edges && cargo-rattle build --release && ./target/release/memory_edges)
```

All 20 cases passed at source 18f8849. I_synthetic, empty ROM
(SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`),
NTSC, no controller or CPU steps. One direct SP helper call per case,
at most 16 transferred bytes. The final installed word starts at
13579BDF. A distinct CAFE4107 write is attempted at the first absent
word. A low-address 2468ACE1 guard detects wrapping. The matrix crosses
4 and 8 MiB configurations with both directions and five shapes.
Missing bytes read as zero and uninstalled writes are discarded by
the software bus. This differs from a test using zero as a sentinel.
No physical out-of-range probe was issued. Keep the [original NOR and
XOR diagnostic](window25.md#rdram) separate. The 138 NOR pixel errors
remain open.

## VI field boundaries and XBUS

```sh
python3 tools/external_suites/scanout_boundaries.py "$MANIFEST" "$RUNNER"
```

Cold NTSC post-IPL3 I_boot, 8 MiB, no controller, [pinned ROMs and
references](validation/external.csv). The runner used revision 65912a9,
SHA-256 `f0b49dd9a7a85719adda52c863e01bdb1b96afb7f075bd45ca544795b93a4c87`.
The seven additional pipeline captures each have an 800 million step
bound. They supplement the original [13 fields](video-diagnostics.md).
All seven matched the specified guest counter or DMA source rows.
InterruptVI displayed 1, 2, 2 at fields 119, 120, 121. Both scrolling
images selected source rows 237 and 2 at fields 238 and 243. Those
observations establish completed-frame contents only.

For RSPXBUSRDP the two depth-50 rectangles win their respective overlaps.
An independent pixel construction matches both raw RGBA and native
filtered RGB in default and pipeline runs, with a 20 million step cap
each. The guest stopped after 86 and 2,814 steps respectively. The PNG
first differs at (16,32), with 816 differing pixels. The existing
237-row projection gives zero differences, which leaves the reference
capture method unresolved. None of these controls changes a suite
verdict.
