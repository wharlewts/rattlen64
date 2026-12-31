# Troubleshooting ROMs

Run these on software first. The diagnostics have different completion signals, so keep their results separate from instruction and hardware-conformance passes.

| Fixture | Pin | What the replay establishes |
| --- | --- | --- |
| N64Memtest v0.9 | Source `6335761101244ae4708393596ed8ebb1396585e8`, release ROM SHA-256 `9fcc69d4d0a034ee3c270841fa11da4dcd720b70bf0968178692a05085521bbc`. [Release](https://github.com/rasky/n64memtest/releases/tag/v0.9) | Disconnecting port 1 selects the stock continuous burn-in profile. At 200 million steps, both modes displayed a running random-value test and zero mismatches. The default frame showed 9,728 KiB in 1,216 slices. The pipeline frame showed 9,216 KiB in 1,152 slices. The test runs indefinitely and these snapshots cover one traffic pattern, not the complete test matrix. |
| N64 Systemcrash | Source `bd6c2a30493df5be7c6561067731b8594d606603`, compatibility build SHA-256 `3931a00d0512253cc0bf4ec9e2727d3eadebafc775d995cfef1fe0d13b7e67f9`. [Source](https://github.com/rasky/n64-systemcrash/tree/bd6c2a30493df5be7c6561067731b8594d606603) | Both modes reported that the program was alive and loaded state at case zero. No controller input selected a hang case. A future crash matrix needs per-case input, durable SRAM import/export, bounded execution, and a recovery check. Upstream hardware runs intentionally hang the console and can require a power cycle. |

The [replay receipt](troubleshooting-roms-replay.json) records both modes, fixture and runner hashes, the bounded observations and the guest exit lines.

## Replay

```sh
(cd tools/nemu64_runner && cargo-rattle build --release)
python3 -B tools/external_suites/run_troubleshooting_roms.py \
  --runner tools/nemu64_runner/target/release/nemu64_runner \
  --out /path/to/fresh-diagnostic-output
```

The tool fetches the pinned Memtest release and verifies its hash before launching. Add `--systemcrash PATH_TO_LOCALLY_BUILT_ROM` to include the menu checks. It records execution mode, ROM and runner hashes, step limit and exit evidence. `FRAME_OBSERVED` and `BOOT_OBSERVED` describe diagnostic observations. Check the PPM and log for test progress and mismatches. The runner flags `--no-controller` and `--framebuffer PATH HEIGHT` opt into the same controls for other ROMs. The native frame uses the guest VI width and a caller-provided height.

Large campaigns should use an output directory and `TMPDIR` on storage with room for framebuffer dumps. An early scratch-space run hit a user quota. Repeat a failed capture from fresh output and check the guest verdict before recording it as a console defect.

### Systemcrash build

Use an isolated checkout of the pinned revision and a Libdragon installation. The pilot used the locally installed SDK based on commit `494f1f586d3d6d5fc65b516a8ce29ccf42f85e15` and GCC 16.2.0. Its compilation required three declaration compatibility edits and a deprecation-warning override for the legacy controller API.

```sh
git clone https://github.com/rasky/n64-systemcrash systemcrash-fixture
cd systemcrash-fixture
git checkout bd6c2a30493df5be7c6561067731b8594d606603
python3 - <<'PY'
from pathlib import Path
p = Path("src/n64-systemcrash.c")
s = p.read_text()
s = s.replace("struct {\n    uint32_t id;", "alignas(8) struct {\n    uint32_t id;", 1)
s = s.replace("} State alignas(8);", "} State;", 1)
s = s.replace("uint8_t test[16] alignas(8)", "alignas(8) uint8_t test[16]", 1)
s = s.replace("uint8_t res[16] alignas(8)", "alignas(8) uint8_t res[16]", 1)
p.write_text(s)
makefile = Path("Build-local.mk")
makefile.write_text(Path("Makefile").read_text() +
                    "\nN64_CFLAGS += -std=gnu23 -Wno-error=deprecated-declarations\n")
PY
make -f Build-local.mk N64_INST=/path/to/n64-toolchain
```

The edits preserve the requested alignment and leave the guest test logic intact. Record the built SHA and toolchain if the local binary differs. A software menu observation does not require SRAM persistence across restarts. Run actual hang cases only in a dedicated emulator recovery harness with per-case state and a bounded completion observation.

## Finite Memtest bank and pattern matrix

The stock burn-in observation records progress at a fixed instruction budget.
The matrix uses the upstream assembly kernel at
`6335761101244ae4708393596ed8ebb1396585e8` and runs each of its 18 patterns
on one 8 KiB sample in each of eight RDRAM banks. It verifies the original
contents are restored after every pattern.

```sh
python3 -B tools/external_suites/memtest_matrix.py build \
  /path/to/n64memtest /path/to/libdragon-sdk /path/to/matrix-build
python3 -B tools/external_suites/memtest_matrix.py run \
  /path/to/nemu64_runner /path/to/matrix-build/memtest-matrix.z64 /path/to/matrix-replay
```

Use new output directories for each run. Both emulator modes must emit all
144 ordered case records, the expected byte and failure counts, and an
EMUX exit. Both modes passed. Each mode exercised 1,179,648 bytes across
the repeated samples with zero pattern or restoration errors. The matrix
uses the first pass of each pattern and samples 64 KiB of distinct RDRAM.
Systemcrash coverage remains limited to the boot and menu controls.
[Matrix receipt](memtest-matrix-replay.json)
