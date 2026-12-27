# Window 65 · Why RDRAMTest reports 63 MiB

**The guest accepts a zero read from missing memory as a successful
write.** That explains every one of the 138 pixel differences in default
and pipeline mode. All ten displayed RDRAM register addresses and all
ten register values match the reference. A change to display alignment
or chip register constants is unsupported. The behavior of missing
memory on a real console remains open.

## First false success

The [test program](https://github.com/PeterLemon/N64/tree/7085543e4a19d8c539fc9e0a4d2869e788b4ed4b/RDRAMTest)
starts at virtual address A0400000 and advances 256 bytes per probe.
After 16,384 probes of installed RAM, it reaches A0800000, the uncached
alias of physical 00800000. The [software bus](../crates/bus/src/lib.rt)
returns zero and drops writes there. The guest uses NOR with an all-ones
mask at image offset 1354. For every input x, ~(x OR −1) is zero.
The test therefore writes the same value the bus already returns.

The observer samples **after** each instruction. Both clocks give
these one-based CPU step numbers on the unmodified image.

| Step | Guest PC | Observation at A0800000 |
|---:|---|---|
| 56,754,905 | 80001350 | Source load into s0 returns zero. |
| 56,754,906 | 80001354 | NOR produces zero. |
| 56,754,907 | 80001358 | The store attempts to write zero outside installed memory. |
| 56,758,347 | 8000143C | Readback into t0 returns zero. |
| 56,758,348 | 80001440 | Equality selects 80001340 after the delay slot. |

The [observer](../tools/window65/observer.rt.inc) also checks every
comparison for the expected probe address, all-ones s2 and zero s0 and
t0 before any readback intervention. The original performs 241,664
comparisons, including 225,280 beyond installed memory. It finally exits
at the guest's A3F00000 limit. The last printed probe is A3EFFF00.

## Controls on the same machine model

The PNG shows A0800000 at the address, 04 extended MiB and 08 total
MiB. Each mode produced the following results. Values on screen are
hexadecimal. Every run stopped at the terminal loop.

| Variant | Steps | Address | Extended | Total | Differing pixels |
|---|---:|---|---|---|---:|
| Original runner | 833,564,842 | A3EFFF00 | 3B | 3F | 138 |
| Observer only | 833,564,842 | A3EFFF00 | 3B | 3F | 138 |
| Inject s0 = 1 after the first missing source load | 833,564,842 | A3EFFF00 | 3B | 3F | 138 |
| Inject t0 = 1 after the first missing readback | 56,925,218 | A0800000 | 04 | 08 | 0 |
| One-bit XOR control | 56,925,218 | A0800000 | 04 | 08 | 0 |

The two interventions change one CPU register once and preserve the
original image. NOR removes the first intervention. The second selects
80001448 after the delay slot, ending the loop at comparison 16,385.
The slot still advances a3 to A0800100. Subtracting A0400000 and taking
whole MiB gives four extra MiB. The address printed before comparison
remains A0800000. An independent [temporary XOR change](../tools/external_suites/rdram_control.py)
makes a zero source produce all ones. Its entire RGBA buffer matches
the readback intervention, including alpha. The no-intervention trace
and source-load control match the original frame byte for byte.

## Pixel and register checks

The [decoder](../tools/window65/decode.py) uses all 64 RGB samples of
each hexadecimal glyph from the pinned black and green fonts. It
checks all 76,800 RGB pixels against the PNG. The first difference is
at (149,24). The distribution by 8 × 8 tile accounts for all 138.

| Row | Tile left edges | Differing pixels per tile |
|---:|---|---|
| 24, address | 144, 152, 160, 168, 176 | 15, 11, 17, 17, 17 |
| 24, extended MiB | 216, 224 | 15, 18 |
| 40, total MiB | 216, 224 | 15, 13 |

The ten register rows span A3F00000 through A3F00024 in four-byte
steps. Offsets 00, 08 and 18 show B4190010, 2B3B1A0B and 101C0A04.
The other seven values are zero. These are displayed observations
only. The two matching controls cannot establish how the PNG was
generated or what real absent memory would return. Keep the original
failure in both modes. No production code or score was changed.

## Reproduction and limits

Source `663756dba283918cd003a066ea365bd0aba50a41`, I_boot, cold
post-IPL3 entry at 80001000, NTSC 8 MiB, no controller, k ≤ 900,000,000
steps per run. Timing is UNPINNED. No hardware, proof or new axioms.
One original image disagreement per mode remains unresolved against
silicon. SHA-256 pins follow.

| Input or binary | SHA-256 |
|---|---|
| Original ROM | `c64e1b484bd53e924c2f4cd08b4c701e82dcdcb50668b9346baa6df1c843e1cb` |
| Temporary XOR ROM | `443c6d41fa4304c13e5d303e3949964895b19123fc230b16c014521d38bdc81d` |
| Reference PNG | `e02d925d15f760da4716c2ba2c595ed8068ba2494fb71c880dd1c71834a7366d` |
| Base runner | `884b4a78b656f976337cc728003b4f7288907ee3b1e19ea6603dea78de250724` |
| Instrumented runner | `32ab90c578a1b8e338c5d9e03dafc765fca62d71dddd00fd6ab25009179c6b04` |

Set RDRAM to the local RDRAMTest directory with the image, PNG and
fonts. Use a private working directory for the generated captures.
The build script stages source in temporary storage and removes build
targets automatically. The following commands require no console.

```sh
python3 -m unittest discover -s tools/window65
out=$(mktemp -d)
python3 tools/window65/stage.py "$out/bin"
python3 tools/window65/collect.py "$RDRAM" "$out/bin" "$out/default"
python3 tools/window65/collect.py "$RDRAM" "$out/bin" "$out/pipeline" --pipeline
python3 tools/window65/report.py "$RDRAM" "$out/bin" "$out"
```
