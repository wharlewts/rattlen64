# RDP replay with independent hidden memory

The [complete receipt](hidden-rdp-replay.json) covers all 445 frozen cases across
235 RDP suites. The default console model matched the two software references
on every byte of RDRAM, texture memory and hidden memory, including untouched
bytes. All submissions reached their reported end with exactly one SyncFull.
The [input inventory and exporter](hidden-rdp-oracle.md) explain the sampled
iterations, dual-renderer agreement and ordering of each memory.

| Family | Exact / frozen | Differing hidden bits |
|---|---:|---:|
| Fill | 22/22 | 0 |
| Copy | 41/41 | 0 |
| Texture rectangles | 16/16 | 0 |
| Rasterization | 5/5 | 0 |
| Interpolation | 101/101 | 0 |
| One-cycle combiner | 8/8 | 0 |
| Two-cycle combiner | 10/10 | 0 |
| Blender | 10/10 | 0 |
| Coverage | 8/8 | 0 |
| Color on coverage | 1/1 | 0 |
| Depth | 8/8 | 0 |
| Texture loads | 144/144 | 0 |
| Texture conversion | 71/71 | 0 |

The historical 72 cases are a subset. Copy matched 32/32, I8 8/8,
interpolation 8/8, conversion 8/8 and each combiner 8/8. Two additional
two-cycle cases appear only in the full inventory. Every row includes
initial hashes, expected and actual SHA-256 over all 4,194,304 RDRAM bytes,
4,096 logical TMEM bytes and 2,097,152 hidden values, plus separate difference
counts. Of these cases, 290 changed hidden memory and 34 started with nonzero
hidden values. Twelve left all three memories unchanged.

## Replay protocol

The optional `--init-hidden FILE` expects one byte from 0 through 3 for
each physical RDRAM halfword, in ascending address order. The runner writes
the result to `OUTPUT.hidden`. This storage is separate from CPU-visible
bytes. Loading TMEM changes no DP counters. The logical TMEM input reverses
the bytes of each raw 32-bit capture word. No such conversion applies to
RDRAM or hidden memory. The scorer adds SyncFull to the raw transfer streams
and records the hash of the exact submitted bytes.

With hidden input, the runner accepts complete, aligned streams shorter
than 2²⁴ bytes. Each XBUS batch ends at a command boundary and occupies at
most 4,096 bytes in the DMEM ring. The next fill waits for the preceding
batch to drain. For streams of 4,096 bytes or more, `--report` prints
`CHUNK current end sync_count` after each batch using actual DP state.
The scorer checks each cumulative address and sync count with its own
command decoder. The 942,144-byte stream used 233 batches and its
188,480-byte alias variant used 47. The existing interface without hidden
input retains its single-buffer length limit and report format.

Sync-only controls use asymmetric seeds in all three memories. Flipping
one low bit of the last hidden value changed only byte 2,097,151 from
1 to 0. The scorer rejected that result against the unchanged expectation.
Short, long, out-of-range, duplicate, absent and missing-path hidden inputs
produced no accepted output. A failed control blocks all draws.

## Repeat the comparison

Use the [frozen exporter](hidden-rdp-oracle.md#reproduction) and its private
output tree, including the sibling generator receipt and logs. The 2026-12-31
run used `cargo rattle 0.1.0-preview.3+5e4eded2ac55` on x86_64 Linux.
Use a new directory for reports.

```sh
set -eu
tools=tools/renderer_diff
(cd "$tools/replay" && cargo-rattle build --release)
runner="$tools/replay/target/release/rdp_reference_replay"
core=c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372
binary=265e7c88ba03a42e09cf294d4edd18dab9af5b2734d2a0afb6353fee879856dd
python3 -B "$tools/check_seeded_cli.py" "$runner"
python3 -B -m unittest discover -s "$tools"
python3 -B "$tools/hidden_score.py" "$runner" "$OUT/cases" "$REPORTS/run.json" \
  --source-root . --core-sha256 "$core" --runner-sha256 "$binary"
python3 -B "$tools/hidden_score.py" "$runner" "$OUT/cases" "$REPORTS/repeat.json" \
  --source-root . --core-sha256 "$core" --runner-sha256 "$binary" --check "$REPORTS/run.json"
```

The scorer rejects different source or runner digests. To compare every
field against the recorded run, use `--check docs/validation/hidden-rdp-replay.json`
with the same generator receipt. A newly timed capture has its own receipt
digest. Each run allows 15 seconds per short draw and 120 per long draw.

## Addressing control

These five independent single-pixel fills check physical halfword parity,
32-bit lane order and writes ending at the last RDRAM byte. Each compares
all three buffers. Seed values 1 and 2 make an omitted hidden write visible.
All five passed on the recorded runner.

```sh
PYTHONPATH="$tools" python3 -B - "$runner" <<'PYTHON'
from pathlib import Path
import struct, sys
from hidden_score import submit

seed = dict(rdram=b'\xa5' * (4 << 20), tmem=b'\x5a' * 4096,
            hidden=bytes([1, 2]) * (1 << 20))
for size, address, pixel, bits in [
    (2, 0x100, 'ffff', [3]), (2, 0x102, '1234', [0]),
    (3, 0x104, 'ffff1234', [3, 0]), (2, 0x3ffffe, '1234', [0]),
    (3, 0x3ffffc, 'ffff1234', [3, 0]),
]:
    stream = struct.pack('>10I', 0x3f000000 | (size << 19), address,
                         0x2f300000, 0, 0x37000000, 0xffff1234,
                         0x36000000, 0, 0x29000000, 0)
    expected = {k: bytearray(v) for k, v in seed.items()}
    expected['rdram'][address:address + 2 * len(bits)] = bytes.fromhex(pixel)
    start = address // 2
    expected['hidden'][start:start + len(bits)] = bytes(bits)
    if submit(Path(sys.argv[1]), stream, seed) != expected:
        raise SystemExit(f'fill mismatch at {address:#x}')
PYTHON
```

## Command and combiner controls

The [probe](../../tools/renderer_diff/replay_probe/src/main.rt) and
[synthetic vectors](../../tools/renderer_diff/check_rdp_ports.py) isolate
three behaviors outside the original sample selection. Run the same probe
sources against both revisions of the core.

```sh
(cd tools/renderer_diff/replay_probe && cargo-rattle build --release)
python3 -B tools/renderer_diff/check_rdp_ports.py \
  tools/renderer_diff/replay_probe/target/release/rdp_reference_replay
```

Each input draws a two-row, eight-pixel-wide span. The test compares all
4 MiB of visible memory and all 2 MiB of hidden values against independently
packed expectations. Commands start at 0x1800 in RDRAM and 0x800 in DMEM.
Both copies are present for both transports.

| Control | Original | Reviewed |
|---|---|---|
| Depth at 0x03fffff8, with two distinct SP memory patterns | Different | Exact |
| Color writes over the active shade coefficients | Different | Exact |
| Color writes over the active texture coefficients | Different | Exact |
| Color writes over the active depth coefficients | Different | Exact |
| Two-cycle TEXEL1 RGB | Different | Exact |
| Two-cycle TEXEL1 alpha controlling coverage | Different | Exact |
| Two-cycle TEXEL0 alternate tile | Exact | Exact |
| One-cycle TEXEL1 adjacent pixel | Exact | Exact |

At pixel four, a CPU bus access to depth would reach SP DMEM. The physical
RDP depth port reads zero beyond RDRAM. The overlap checks compare XBUS
against RDRAM command DMA after deliberately overwriting the active payload.
Only the current command is latched. The texture test distinguishes alternating
red, green, blue and white texels with alternating alpha from a solid green
second tile. Both pinned references swap the current samples at the second
combiner stage. See Angrylion `rdp/combiner.c` in `combiner_2cycle_cycle1`
and ParaLLEl-RDP `parallel-rdp/shaders/shading.h` at `tmp_texel`.

| Probe receipt item | SHA-256 |
|---|---|
| Original core | 51c3c68e0007c17f985bc08ae28b4f7e794b558671784cf1383da292f058d7f2 |
| Original probe binary | 3330a1b0b1ac917a7ece811c98c2612d166435ce2a405e5d65ae2816563fe31b |
| Reviewed probe binary | ff10a7315bc5420f0e71ba0ef7248a1918f4207abbc5f76630f6dd074b72304b |
| Probe source | 044f2da2c9145d5aad1587bfc0f82aec3040cf75c8c01174d3d601a75c14e73a |
| Vector generator | fbb310fc9bc5e6b8ef72e628ab4e03c77ce0bb01a5d081274744d93ba08c059a |
| Original output with stream hashes | 9e19db7f670776830c179d4a438c6e4da6c29861a6d8ffdbe4505757046d89bc |
| Reviewed output with stream hashes | 8c68f2fc9a9ae9b4e5bc6224cc3b22a81dd342d58bdc92022d7e00fd1ee04079 |

## Scope

The combiner keeps signed nine-bit feedback through the first cycle. Pixel
coverage uses the eight subpixel tests. RGBA5551 stores one coverage bit in
the visible pixel and two in the hidden plane. Depth uses the hidden plane
at the depth image address. Dither and noise derive deterministically from
pixel coordinates and primitive ordinal using the ParaLLEl-RDP validation
convention. That convention has no silicon calibration here.

This result measures the frozen software corpus. It leaves unselected
iterations, VI output, timing and silicon adjudication open. Contract proofs
cover their stated arithmetic, memory and state properties. They do not
establish the equivalence of the entire renderer to an N64.
