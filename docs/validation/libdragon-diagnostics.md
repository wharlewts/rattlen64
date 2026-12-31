# Libdragon diagnostics intake

The initial pilot covers 16 diagnostics drawn from the [107 entries in the pinned Libdragon test table](https://github.com/DragonMinded/libdragon/blob/494f1f586d3d6d5fc65b516a8ce29ccf42f85e15/tests/testrom.c). Build and run the selected diagnostics as separate guest ROMs in both RattleN64 modes. Each ROM starts from fresh emulator state and reports its upstream result before exiting via EMUX. The adapter changes test selection and logging. It retains the upstream test routines and assertions. The original `testrom_emu.z64` is useful for suite integration, including state carried from one test into the next.

## Run the stock suite and isolated tests

Use a local SDK checkout that contains revision `494f1f586d3d6d5fc65b516a8ce29ccf42f85e15`, a matching installed SDK prefix with `include/n64.mk` and the cross compiler, and a RattleN64 IS-Viewer-enabled `nemu64_runner`. The pilot used GCC 16.2.0. The build and replay receipts record the compiler, SDK library SHA-256, each ROM SHA-256, the runner SHA-256, and the step budget. Keep the generated ROMs, raw logs and build products in scratch storage.

Build and run the stock emulator profile on a clean checkout of the pin.

```sh
make -C "$LIBDRAGON_SOURCE/tests" N64_INST="$LIBDRAGON_SDK" testrom_emu.z64
"$NEMU64_RUNNER" "$LIBDRAGON_SOURCE/tests/testrom_emu.z64" 100000000
"$NEMU64_RUNNER" "$LIBDRAGON_SOURCE/tests/testrom_emu.z64" 100000000 --pipeline
```

For a per-test diagnosis, use the [isolated harness](../../tools/external_suites/libdragon_diagnostics.py) from the RattleN64 root. The output directories must be new. These runs are emulator-only. The EEPROM fixture writes scratch emulated storage, and the adapter emits an emulator exit instruction.

```sh
python3 tools/external_suites/libdragon_diagnostics.py build \
  --source "$LIBDRAGON_SOURCE" --sdk "$LIBDRAGON_SDK" --out "$STAGE/libdragon-roms"
python3 tools/external_suites/libdragon_diagnostics.py run \
  --roms "$STAGE/libdragon-roms" --runner "$NEMU64_RUNNER" \
  --out "$STAGE/libdragon-results" --steps 30000000 --jobs 6
```

To stage the entire table in a dedicated wave, choose `build --all` with a new output directory. Build one test at a time when troubleshooting a single case using `build --case test_eepromfs`. That keeps its linked ELF at `sdk-source/tests/build/testrom_emu.elf` for symbolic lookup with `mips64-elf-addr2line`. Full staging builds per case and can take several minutes. Replay all 107 entries as 214 jobs, with the same runner and budget recorded in the JSON receipt. A host timeout applies separately from the emulated step limit. Keep scratch on storage with enough space for all the ROMs and logs.

A pass, fail, or skip requires one case-matching guest verdict followed by a clean EMUX exit. A budget stop before the verdict is incomplete. Host timeouts and malformed or inconsistent receipts are infrastructure outcomes. Use the JSON receipt for these distinctions. The script's zero exit status indicates completion of the requested campaign and receipt generation.

## Pilot and follow-up results

The [machine-readable receipt](libdragon-diagnostics-replay.json) preserves both stock runs, the 32 isolated pilot runs, the backported cache-oracle check and the extended EEPROM replay. The stock emulator ROM did not finish in either 100-million-step run. The default run reached the RSP queue overlay test. The pipeline run reached EEPROM filesystem setup. The stock debug stream reports test starts and assertion details, so those logs alone cannot establish intermediate pass counts.

| Case | Default | Pipeline |
| --- | --- | --- |
| Exceptions, syscall, timer oneshot, IRQ reentrancy | Pass | Pass |
| DragonFS file read, misaligned DMA | Pass | Pass |
| COP1 denormalized float | Pass | Pass |
| RSPQ single queue, overlay load, wait sync in block | Pass | Pass |
| RDPQ clear, SyncFull callback, triangle | Pass | Pass |
| Timer tick benchmark | Upstream emulator skip | Upstream emulator skip |
| EEPROM filesystem | Pass | Pass at 51,391,964 steps in the extended run |
| Pinned cache invalidation | Fixture assertion failure | Fixture assertion failure |
| Cache invalidation with Realitydevkit's updated oracle | Pass | Pass |

At the initial 30-million-step budget, the pilot returned 27 passes, two upstream skips, two fixture assertion failures and one incomplete replay. The longer EEPROM run adds the 28th original-fixture pass. The corrected cache check adds two passes in a separate fixture.

### Cache fixture diagnosis

The pinned [cache diagnostic](https://github.com/DragonMinded/libdragon/blob/494f1f586d3d6d5fc65b516a8ce29ccf42f85e15/tests/test_cache.c) asks DMA to read from `DFS_DEFAULT_LOCATION`, which is zero in this SDK. The installed SDK's [DMA address normalization](https://github.com/DragonMinded/libdragon/blob/494f1f586d3d6d5fc65b516a8ce29ccf42f85e15/src/dma.c) maps this direct transfer into the start of cartridge ROM. Both RattleN64 modes therefore report cartridge magic bytes `80 37 12` where the fixture expects the DragonFS prefix `de ad be`. Its earlier `dfs_init(0)` used the zero as an auto-discovery sentinel. The direct DMA call does not use that discovery result.

The [Realitydevkit correction](https://github.com/n64brew/realitydevkit/blob/1b4bb921c852cdcedd947973308b47f1249f4cb7/tests/test_cache.c) is staged separately against the same installed SDK. It obtains the actual ROM address of `counter.dat` and uses its known byte sequence as the reference. The adapter translates the newer `pi_addr_t` declaration to the pinned SDK's `uint32_t` return type, and verifies the replacement source hash. Both modes pass the resulting cache check.

```sh
curl -fL https://raw.githubusercontent.com/n64brew/realitydevkit/1b4bb921c852cdcedd947973308b47f1249f4cb7/tests/test_cache.c \
  -o "$STAGE/test_cache-current.c"
python3 tools/external_suites/libdragon_diagnostics.py build \
  --source "$LIBDRAGON_SOURCE" --sdk "$LIBDRAGON_SDK" \
  --out "$STAGE/cache-roms" --case test_cache_invalidate \
  --updated-cache "$STAGE/test_cache-current.c"
python3 tools/external_suites/libdragon_diagnostics.py run \
  --roms "$STAGE/cache-roms" --runner "$NEMU64_RUNNER" \
  --out "$STAGE/cache-results" --steps 60000000 --jobs 2
```

### EEPROM budget diagnosis

The isolated pipeline case reached its 30-million-step budget inside joybus_exec at PC 0xffffffff800591cc. A symbol build reproduced the exact ROM SHA-256. The same ROM exited successfully at 51,391,964 steps with a larger budget. The stock suite's earlier cases had already consumed some of its 100-million-step budget when it reached EEPROM, so the stock termination cannot establish an EEPROM defect.

### Next Libdragon waves

1. **EEPROM budget and timing.** Use a 60-million-step minimum for the isolated pipeline case. If a later run exceeds that horizon, classify scheduler and interrupt progress using the final PC, Cause and EPC before investigating command or bus timing. Any physical replay of EEPROM initialization requires an explicitly disposable save environment.
2. **Whole-table integration.** Stage all registered cases. Record the named guest verdict per mode, preserve any minimum failing case, and compare independent replays with the stock ordering. Measure state carryover separately from case coverage.
3. **Modern SDK delta.** Build Realitydevkit against its own pinned toolchain. Compare the expanded tests and corrected cache oracle with the compatibility backport above. The [archived Libdragon changelog](https://github.com/DragonMinded/libdragon/wiki/Stable-branch--Changelog) and [Realitydevkit issue tracker](https://github.com/n64brew/realitydevkit/issues) are additional sources.
4. **SDK issue reproducers.** Use original synthetic data for RSP/CPU coherency cases. The [Libdragon cache-coherency report](https://github.com/DragonMinded/libdragon/issues/822) motivates a cache-line sharing probe that compares CPU observations and SP DMA before and after a writeback. [Libdragon's VI source](https://github.com/DragonMinded/libdragon/blob/494f1f586d3d6d5fc65b516a8ce29ccf42f85e15/src/display.c) also provides a PAL-M board-variation lead that needs a region-matched hardware oracle.
