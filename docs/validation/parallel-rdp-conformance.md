# ParaLLEl-RDP conformance intake

The imported pack uses synthetic command streams from ParaLLEl-RDP's native `rdp-conformance` generator. It covers four deterministic inputs in each of five fill families. The reference generator checks RDRAM and hidden RDRAM against its bundled Angrylion fork before exporting an input and expected RDRAM. The two renderers agree for these inputs, which makes this a differential oracle. A real-console replay can adjudicate disagreements. [ParaLLEl-RDP source](https://github.com/Themaister/parallel-rdp/tree/1cecd042b2619bc505c12bfdc713808386f2b54d) · [Angrylion revision](https://github.com/Themaister/angrylion-rdp-plus/tree/31bdb1f0a79dd726017a38432540c6b5db0fa117)

RattleN64 starts each case with 4 MiB of zeroed RDRAM. The replay tool places the command stream in SP DMEM, starts the DP through its XBUS MMIO path, and requires DPC_CURRENT to reach DPC_END and one SyncFull to be recorded. It hashes the entire resulting RDRAM. The snapshot compares ordinary memory bytes. CPU scheduling, VI output, and hidden RDRAM comparisons are outside this replay.

The files in [upstream-fill.json](../../tools/renderer_diff/upstream-fill.json) are command bytes and reference hashes. No ROM download or Vulkan driver is required to replay the pinned inputs. The upstream fixtures are host-generated command streams.

## Build and replay the imported pack

From the project root with the Rattle toolchain on PATH:

```sh
(cd tools/renderer_diff/replay && cargo-rattle build --release)
python3 tools/renderer_diff/upstream_fill.py replay \
  tools/renderer_diff/replay/target/release/rdp_reference_replay \
  > /var/tmp/rn64-rdp-fill-results.json
```

The runner emits a row for each valid replay and exits 1 if any RDRAM hash differs. A runner error or incomplete DP submission is reported as an error rather than a pixel mismatch. Keep the result JSON for comparison across the next RDP wave.

## Regenerate and expand the fixtures

Use GCC or Clang, CMake, Ninja and a working Vulkan ICD. The native replay here used a GeForce RTX 3090 and NVIDIA 580.784.448.

```sh
rdp_work=$(mktemp -d /var/tmp/rn64-rdp-fill.XXXXXX)
rdp_tools=$PWD/tools/renderer_diff
git clone https://github.com/Themaister/parallel-rdp "$rdp_work/upstream"
git -C "$rdp_work/upstream" checkout --detach 1cecd042b2619bc505c12bfdc713808386f2b54d
git -C "$rdp_work/upstream" submodule update --init --recursive
python3 "$rdp_tools/upstream_fill.py" prepare "$rdp_work/upstream" "$rdp_work/generated"
cmake -S "$rdp_work/upstream" -B "$rdp_work/build" -GNinja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
  -DCMAKE_PROJECT_INCLUDE="$rdp_tools/capture.cmake" \
  -DRN_RDP_CAPTURE_DIR="$rdp_work/generated"
cmake --build "$rdp_work/build" -j4 --target n64-rdp-capture rdp-conformance vi-conformance
python3 "$rdp_tools/upstream_fill.py" capture "$rdp_work/build/n64-rdp-capture" \
  "$rdp_work/cases" --iterations 4
cmp "$rdp_work/cases/fixtures.json" "$rdp_tools/upstream-fill.json"
python3 "$rdp_tools/upstream_fill.py" replay \
  "$rdp_tools/replay/target/release/rdp_reference_replay" \
  --fixture "$rdp_work/cases/fixtures.json" --exports "$rdp_work/cases" \
  > "$rdp_work/results.json"
```

The optional exporter creates a build-only instrumented copy of the pinned test program. It preserves the selected generator's seed, command words and upstream two-renderer verdict. Supply `--iterations 32` to generate up to 160 fill inputs, with each input independently captured and each expected result compressed on disk. With `--exports`, mismatch rows include the first differing address and total differing bytes. The adjacent native tools expose 235 RDP and 24 VI suites at this revision. Inspect the upstream registry and exercise those suites directly before widening RattleN64 replay coverage:

```sh
"$rdp_work/build/rdp-conformance" --list-suites
"$rdp_work/build/vi-conformance" --list-suites
"$rdp_work/build/rdp-conformance" --suite-glob fill- --range 0 3 --verbose
"$rdp_work/build/vi-conformance" --suite-glob aa-none-rgba --range 0 3 --verbose
ctest --test-dir "$rdp_work/build" -N
```

The native tools compare ParaLLEl-RDP and Angrylion independently of RattleN64. Seven fill suites and two VI suites passed in the native smoke. Running CTest's full registry exercises the upstream renderers. The imported pack is the RattleN64 coverage for this pass.

## Initial RattleN64 findings

All 20 imported inputs completed DP submission. The RDRAM comparison reports **20 mismatches** and no runner errors. The [machine-readable receipt](parallel-rdp-fill-replay.json) records the fixture and runner hashes, the first different byte, and the exact difference count for each input.

| Upstream family | Inputs | RDRAM result |
| --- | ---: | --- |
| `fill-8` | 4 | Four mismatches. RattleN64 wrote no nonzero bytes, while both references wrote 785–2,690. |
| `fill-16` | 4 | Four mismatches. RattleN64 wrote no nonzero bytes, while both references wrote 1,569–5,380. |
| `fill-16-interlace` | 4 | Four mismatches. RattleN64 wrote no nonzero bytes, while both references wrote 784–2,696. |
| `fill-32` | 4 | Four mismatches. RattleN64 wrote no nonzero bytes, while both references wrote 3,141–10,760. |
| `fill-rect` | 4 | Four mismatches. Both sides wrote pixels, with 32,868–97,008 RDRAM byte differences per input. |

The generator submits fill triangles using the full `0x0f` triangle opcode. The [renderer dispatch](../../crates/n64/src/rdp_ops.rt) consumed those command words and advanced DPC_CURRENT. At intake, the pixel drawing callbacks handled `0x08` triangles and `0x36` rectangles. The four rectangle captures use `0x36` and give a separate visible mismatch. The reference command trace programs a combiner and fill color without emitting SetOtherModes in that family. Preserve that state when reducing the failure.

**Wave intake.** RDP-FILL-01 is the missing draw effect for `0x0f`, with one exact 16-bit capture as the first reduction and the other widths and interlaced cases as holdouts. RDP-RECT-01 is the explicit rectangle pixel discrepancy, with the emitted reset other-modes stream as the first reduction and an explicitly programmed fill cycle as a control. Both use an independent console observation before a RattleN64 correctness claim. RDP-IMPORT-02 expands the exporter to snapshot initial memory and state for additional suite families before bringing them under the same replay ledger.

Use these counts as the initial differential baseline. Reduce one 16-bit fill triangle to its smallest state and a visible edge, then compare the pixel writes on the N64 before adding a hardware-backed expectation. The explicit rectangle lead should be reproduced independently under reset other-modes state and with a programmed fill cycle. Expansion to copy and textured cases requires intake for nonzero initial RDRAM, TMEM, and hidden bits. VI scanout needs its own register/field and pixel comparisons.

## Repair wave results

Both identified failures now have a passing replay. All 20 imported cases match the two upstream renderers across the full 4 MiB RDRAM snapshot. The [post-repair replay receipt](parallel-rdp-fill-repaired-replay.json) retains the exact fixture and runner hashes.

| Repair | Before | After | Change |
| --- | ---: | ---: | --- |
| RDP-FILL-01 | 0/16 | 16/16 | Fill-cycle triangles accumulate the clipped, inclusive span across the four subrows. The draw honors interlaced scissor parity and writes the correct byte, halfword, or word from the fill color. |
| RDP-RECT-01 | 0/4 | 4/4 | The default one-cycle rectangle path uses the constant RGB combiner source when the RGB multiplier is zero. The first coverage sample gates the pixel write, and the packed color stores the visible coverage bits. |

A warm physical N64 with an Expansion Pak independently confirmed the framebuffer digests of `fill-16-0` and `fill-rect-0`. The ROM moves the framebuffer from address zero to `0x00200000`, preserving pixel lane alignment, and explicitly sets the rectangle's reset render modes. Its third command list changes only the rectangle's cycle type to fill. All three lists consumed their command words, raised SyncFull, and preserved the sentinel after the 128,000-byte measurement range.

| Console list | DPC_CURRENT | Framebuffer digest | Nonzero 32-bit words |
| --- | --- | --- | ---: |
| Reset-mode rectangle | `0x850` | `0xca044845` | 24,192 |
| Fill-mode 16-bit triangle | `0x8f8` | `0xc622c962` | 1,337 |
| Fill-mode rectangle control | `0x850` | `0xd146cec5` | 24,320 |

The digest starts at 2166136261. For each big-endian 32-bit framebuffer word, XOR the word into the digest and multiply by 16777619 modulo 2³². The [sealed console receipt](parallel-rdp-fill-silicon.json) records both observations per trial. The exact probe ROM also matches all six observations in RattleN64's default and PClock modes. Both modes passed the existing `next_fill` and `next_line` asserted probe pairs and the `next_tiebreak5` discovery pair. The RDP MMIO smoke passed all six checks, and `cargo-rattle prove` passed for the N64 crate and its ten dependencies.

Rebuild the probe with the verified libdragon donor and the existing MIPS cross toolchain, then compare a `nemu64_runner` build to the sealed console records:

```sh
python3 -B tests/hw_probes/rdp_reference.py build \
  "$LIBDRAGON_DONOR_ROM" "$LIBDRAGON_LICENSE" "$RDP_PROBE_OUT"
python3 -B tests/hw_probes/rdp_reference.py model \
  "$NEMU64_RUNNER" "$RDP_PROBE_OUT/next_rdp_reference-silent.z64"
```

The output also includes the case manifest for the physical capture tooling. RDP-IMPORT-02 remains open for suites with nonzero initial RDRAM, TMEM or hidden RDRAM. The one-cycle repair covers the constant RGB fast path with default render modes. General combiner and blender execution, hidden coverage, and RDP crash behavior remain outside this validation.
