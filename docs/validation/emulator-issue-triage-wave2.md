# Emulator issue triage expansion

Reviewed **85 additional tracker records** across **7 sources**. These are a different unit from the 29 behavior cases in the [original ledger](emulator-issues.md). Several records refer to fixtures or behaviors already represented there, so the counts cannot be added to obtain a unique defect total.

By tracker record, 60 have recorded passes, two have fresh passes, two have freshly reproduced fixture failures, and one now has a passing standalone regression. The remaining 20 have related evidence, a fixture or oracle gap, or a timing gap.

A recorded pass means the fixture identified from the report has matching `PASS` entries in both modes in [external.csv](external.csv). The archived upstream reports usually say they used the latest test and development builds at the time. The pinned receipts establish the exact RattleN64 fixtures. Byte equivalence to the unpinned historical upstream runs remains unknown. The two fresh passes are in the [first replay receipt](emulator-issues-replay.json). The new failure replays and standalone regression are below.

| Tracker record | Outcome | Fixture or next verification |
| --- | --- | --- |
| [ares-emulator/ares #14](https://github.com/ares-emulator/ares/issues/14) | Adjacent evidence | `rdp_smoke` T02 freezes a queued list, checks that CURRENT and SyncFull stay idle, then clears FREEZE and checks both commands execute. Timing in the named games remains unmeasured. |
| [ares-emulator/ares #967](https://github.com/ares-emulator/ares/issues/967) | Fixture gap | Pin the linked homebrew digest and compare a specific test-case screen against paired console output. Existing DPC command-source checks are adjacent coverage. |
| [ares-emulator/ares #2509](https://github.com/ares-emulator/ares/issues/2509) | Fixture gap | The report links source for a deterministic RDP state homebrew. Use the same reset, save, mutate, load and redraw sequence with a state-aware runner, then compare framebuffer and DP state with a no-restore control. |
| [gopher64/gopher64 #207](https://github.com/gopher64/gopher64/issues/207) | Adjacent evidence | `next_silicon` covers COP1 branch trap and cancellation, but the screenshot report does not pin the instruction stream causing the unusable exception. Capture Status.CU1, Cause.CE and EPC before matching it. |
| [gopher64/gopher64 #1178](https://github.com/gopher64/gopher64/issues/1178) | Fixture gap | Pin the linked libdragon homebrew and boot state. Record the first CpU cause, EPC and Status.CU1. The report describes inconsistent occurrence, so one completed run is insufficient. |
| [libretro/parallel-n64 #240](https://github.com/libretro/parallel-n64/issues/240) | Adjacent evidence | `next_sp` checks SP semaphore and DMA. CPU/RSP wakeup and timing in the reported games require independent checkpoints and should not inherit the semaphore result. |
| [libretro/parallel-n64 #791](https://github.com/libretro/parallel-n64/issues/791) | Oracle required | The report hypothesizes that a blank VI should suppress IRQ. Compare equal VI_INTR/VSYNC settings in blank and active modes using hardware V_CURRENT, MI pending and Cause.IP2 observations before asserting either behavior. |
| [MiSTer-devel/N64_MiSTer #120](https://github.com/MiSTer-devel/N64_MiSTer/issues/120) | Fixture gap | Construct one-cycle textured triangles with distinct mip-level colors. Prime the candidate stale coordinates with a preceding two-cycle command and use an otherwise identical unprimed control. A host renderer screenshot alone cannot establish guest mip selection. |
| [n64dev/cen64 #149](https://github.com/n64dev/cen64/issues/149) | Adjacent evidence | RSP vector load/store smoke and `next_rspvu` exercise transfers, but these four opcode and alignment families should be verified individually with per-byte sentinels. |
| [n64dev/cen64 #155](https://github.com/n64dev/cen64/issues/155) | New regression passed | T11 in [rsp_smoke](../../tools/rsp_smoke/src/main.rt) checks the successor store in both RSP modes. DMEM retains the sentinel at BREAK and during halt, then changes only on the first step after resume. |
| [n64dev/cen64 #161](https://github.com/n64dev/cen64/issues/161) | Timing gap | The original ledger N64-ISS-008 already records the related asynchronous SP DMA gap. Compare a DMA of measurable duration against simultaneous CPU/RSP progress and data retirement; the queue-full test alone cannot prove overlap. |
| [n64dev/cen64 #162](https://github.com/n64dev/cen64/issues/162) | Timing gap | RattleN64 steps one RSP instruction at a time. Time matched scalar-only, vector-only, and independent mixed streams with a synchronized CPU observer; add a dependent pair as the negative control. |
| [n64dev/cen64 #163](https://github.com/n64dev/cen64/issues/163) | Adjacent evidence | `next_silicon2` covers uncached SWL/SWR/SDL/SDR to SP DMEM. Use ordinary SB/SH across every word lane with an initialized word and a fullword control to check the posted report. |
| [n64dev/cen64 #169](https://github.com/n64dev/cen64/issues/169) | Adjacent evidence | `rdp_smoke` T01 covers the FLUSH bit and T02 checks FREEZE pause and resume. An in-flight flush and restart need a separate command progress and interrupt trace. |
| [project64/project64 #1917](https://github.com/project64/project64/issues/1917) | Recorded pass | `peterlemon/COP0Register` |
| [project64/project64 #1918](https://github.com/project64/project64/issues/1918) | Fixture gap | Report uses the older CP1/C/F fixture. The newer compare matrix has a passing `c.f.s` row, but no pinned receipt for the older image. |
| [project64/project64 #1919](https://github.com/project64/project64/issues/1919) | Fixture gap | Report uses the older CP1/C/SF fixture. The newer compare matrix has a passing `c.sf.s` row, but no pinned receipt for the older image. |
| [project64/project64 #1920](https://github.com/project64/project64/issues/1920) | Recorded pass | `peterlemon/FPUCompare-c.f.s` |
| [project64/project64 #1921](https://github.com/project64/project64/issues/1921) | Recorded pass | `peterlemon/FPUCompare-c.sf.s` |
| [project64/project64 #1922](https://github.com/project64/project64/issues/1922) | Recorded pass | `peterlemon/FPUCompare-c.ueq.s` |
| [project64/project64 #1923](https://github.com/project64/project64/issues/1923) | Fresh fixture failure | `peterlemon/CP1TIMINGNTSC` matched 0 of 40 timing counts in both modes. |
| [project64/project64 #1924](https://github.com/project64/project64/issues/1924) | Adjacent evidence | The title calls out DADDI while the report links the broader DADD ROM. `peterlemon/CPUDADD` passed, and `next_alu64` case 4009 covers DADDI overflow. Capture the exact DADDI instruction and operands before declaring equivalence. |
| [project64/project64 #1925](https://github.com/project64/project64/issues/1925) | Recorded pass | `peterlemon/CPUDDIV` |
| [project64/project64 #1926](https://github.com/project64/project64/issues/1926) | Recorded pass | `peterlemon/CPUDDIVU` |
| [project64/project64 #1927](https://github.com/project64/project64/issues/1927) | Recorded pass | `peterlemon/CPUDIV` |
| [project64/project64 #1928](https://github.com/project64/project64/issues/1928) | Recorded pass | `peterlemon/CPUDIVU` |
| [project64/project64 #1929](https://github.com/project64/project64/issues/1929) | Recorded pass | `peterlemon/CPUDMULTU` |
| [project64/project64 #1930](https://github.com/project64/project64/issues/1930) | Recorded pass | `peterlemon/CPUDSUB` |
| [project64/project64 #1931](https://github.com/project64/project64/issues/1931) | Recorded pass | `peterlemon/CPUDSUBU` |
| [project64/project64 #1932](https://github.com/project64/project64/issues/1932) | Fresh replay | `peterlemon/LL_LLD_SC_SCD` |
| [project64/project64 #1933](https://github.com/project64/project64/issues/1933) | Recorded pass | `peterlemon/CPUDSLLV` |
| [project64/project64 #1934](https://github.com/project64/project64/issues/1934) | Fixture gap | Pin the linked FastZigZagQuantizationBlockDecode homebrew and compare its output blocks against a console. |
| [project64/project64 #1935](https://github.com/project64/project64/issues/1935) | Fixture gap | Pin the linked FastZigZagQuantizationMultiBlock16BIT and YUV homebrew variants separately. Require a complete decoded-frame observation for each. |
| [project64/project64 #1936](https://github.com/project64/project64/issues/1936) | Recorded pass | `peterlemon_extra/RSPCP2LWV` |
| [project64/project64 #1937](https://github.com/project64/project64/issues/1937) | Recorded pass | `peterlemon_extra/RSPTransposeMatrix`; `peterlemon_extra/RSPTransposeMatrixVMOV` |
| [project64/project64 #1938](https://github.com/project64/project64/issues/1938) | Recorded pass | `peterlemon_extra/RSPCP2V056` |
| [project64/project64 #1939](https://github.com/project64/project64/issues/1939) | Fresh fixture failure | `peterlemon_extra/RSPCP2V073` passed four of eight checks in both modes. Six directed console captures reproduced the model’s accumulator retention. The fixture expects zeros for the VNULL controls. [Hardware-backed follow-up](../../tests/hw_probes/vnull.md) |
| [project64/project64 #1940](https://github.com/project64/project64/issues/1940) | Recorded pass | `peterlemon_extra/RSPCP2VACC` |
| [project64/project64 #1941](https://github.com/project64/project64/issues/1941) | Recorded pass | `peterlemon_extra/RSPCP2VADDB` |
| [project64/project64 #1942](https://github.com/project64/project64/issues/1942) | Recorded pass | `peterlemon_extra/RSPCP2VEXTN` |
| [project64/project64 #1943](https://github.com/project64/project64/issues/1943) | Recorded pass | `peterlemon_extra/RSPCP2VEXTQ` |
| [project64/project64 #1944](https://github.com/project64/project64/issues/1944) | Recorded pass | `peterlemon_extra/RSPCP2VEXTT` |
| [project64/project64 #1945](https://github.com/project64/project64/issues/1945) | Recorded pass | `peterlemon_extra/RSPCP2VMULQ` |
| [project64/project64 #1946](https://github.com/project64/project64/issues/1946) | Recorded pass | `peterlemon_extra/RSPCP2VRNDP` |
| [project64/project64 #1947](https://github.com/project64/project64/issues/1947) | Recorded pass | `peterlemon_extra/RSPCP2VSAC` |
| [project64/project64 #1948](https://github.com/project64/project64/issues/1948) | Recorded pass | `peterlemon_extra/RSPCP2VSUBB` |
| [project64/project64 #1949](https://github.com/project64/project64/issues/1949) | Recorded pass | `peterlemon_extra/RSPCP2VSUT` |
| [project64/project64 #1950](https://github.com/project64/project64/issues/1950) | Recorded pass | `peterlemon_extra/RSPCP2VABS` |
| [project64/project64 #1953](https://github.com/project64/project64/issues/1953) | Recorded pass | `peterlemon_extra/RSPCP2VADD` |
| [project64/project64 #1954](https://github.com/project64/project64/issues/1954) | Recorded pass | `peterlemon_extra/RSPCP2VAND` |
| [project64/project64 #1955](https://github.com/project64/project64/issues/1955) | Recorded pass | `peterlemon_extra/RSPCP2VCL` |
| [project64/project64 #1956](https://github.com/project64/project64/issues/1956) | Recorded pass | `peterlemon_extra/RSPCP2VCR` |
| [project64/project64 #1957](https://github.com/project64/project64/issues/1957) | Recorded pass | `peterlemon_extra/RSPCP2VEQ` |
| [project64/project64 #1958](https://github.com/project64/project64/issues/1958) | Recorded pass | `peterlemon_extra/RSPCP2VLT` |
| [project64/project64 #1959](https://github.com/project64/project64/issues/1959) | Recorded pass | `peterlemon_extra/RSPCP2VMACF` |
| [project64/project64 #1960](https://github.com/project64/project64/issues/1960) | Recorded pass | `peterlemon_extra/RSPCP2VMADL` |
| [project64/project64 #1961](https://github.com/project64/project64/issues/1961) | Recorded pass | `peterlemon_extra/RSPCP2VMADN` |
| [project64/project64 #1962](https://github.com/project64/project64/issues/1962) | Recorded pass | `peterlemon_extra/RSPCP2VMUDL` |
| [project64/project64 #1963](https://github.com/project64/project64/issues/1963) | Recorded pass | `peterlemon_extra/RSPCP2VMUDN` |
| [project64/project64 #1964](https://github.com/project64/project64/issues/1964) | Recorded pass | `peterlemon_extra/RSPCP2VMULF` |
| [project64/project64 #1965](https://github.com/project64/project64/issues/1965) | Fresh replay | `peterlemon_extra/RSPCP2VNOP` |
| [project64/project64 #1966](https://github.com/project64/project64/issues/1966) | Recorded pass | `peterlemon_extra/RSPCP2VOR` |
| [project64/project64 #1967](https://github.com/project64/project64/issues/1967) | Recorded pass | `peterlemon_extra/RSPCP2VRCP` |
| [project64/project64 #1968](https://github.com/project64/project64/issues/1968) | Recorded pass | `peterlemon_extra/RSPCP2VRCPH` |
| [project64/project64 #1969](https://github.com/project64/project64/issues/1969) | Recorded pass | `peterlemon_extra/RSPCP2VRCPL` |
| [project64/project64 #1970](https://github.com/project64/project64/issues/1970) | Recorded pass | `peterlemon_extra/RSPCP2VSAR` |
| [project64/project64 #1971](https://github.com/project64/project64/issues/1971) | Recorded pass | `peterlemon_extra/RSPCP2VSUB` |
| [project64/project64 #1972](https://github.com/project64/project64/issues/1972) | Recorded pass | `peterlemon_extra/RSPCP2VXOR` |
| [project64/project64 #1975](https://github.com/project64/project64/issues/1975) | Recorded pass | `peterlemon_extra/RSPCPUADD` |
| [project64/project64 #1976](https://github.com/project64/project64/issues/1976) | Recorded pass | `peterlemon_extra/RSPCPUADDU` |
| [project64/project64 #1977](https://github.com/project64/project64/issues/1977) | Recorded pass | `peterlemon_extra/RSPCPUAND` |
| [project64/project64 #1978](https://github.com/project64/project64/issues/1978) | Recorded pass | `peterlemon_extra/RSPCPUOR` |
| [project64/project64 #1979](https://github.com/project64/project64/issues/1979) | Recorded pass | `peterlemon_extra/RSPCPUSLL` |
| [project64/project64 #1980](https://github.com/project64/project64/issues/1980) | Recorded pass | `peterlemon_extra/RSPCPUSLLV` |
| [project64/project64 #1983](https://github.com/project64/project64/issues/1983) | Recorded pass | `peterlemon_extra/RSPCPUSRA` |
| [project64/project64 #1984](https://github.com/project64/project64/issues/1984) | Recorded pass | `peterlemon_extra/RSPCPUSRAV` |
| [project64/project64 #1985](https://github.com/project64/project64/issues/1985) | Recorded pass | `peterlemon_extra/RSPCPUSRL` |
| [project64/project64 #1986](https://github.com/project64/project64/issues/1986) | Recorded pass | `peterlemon_extra/RSPCPUSRLV` |
| [project64/project64 #1987](https://github.com/project64/project64/issues/1987) | Recorded pass | `peterlemon_extra/RSPCPUXOR` |
| [project64/project64 #1988](https://github.com/project64/project64/issues/1988) | Recorded pass | `peterlemon_extra/RSPIMEM` |
| [project64/project64 #1989](https://github.com/project64/project64/issues/1989) | Recorded pass | `peterlemon_extra/DMAAlignment-SP-FROM`; `peterlemon_extra/DMAAlignment-SP-TO` |
| [project64/project64 #1990](https://github.com/project64/project64/issues/1990) | Recorded pass | `peterlemon_extra/RDPTestCPU` |
| [project64/project64 #1991](https://github.com/project64/project64/issues/1991) | Recorded pass | `peterlemon_extra/RDPTestRSP` |
| [project64/project64 #2034](https://github.com/project64/project64/issues/2034) | Adjacent evidence | `next_rspvu` includes RCP/RSQ tables and the pinned Peter Lemon RSP VRCP, VRCPH and VRCPL fixtures passed. The complete hardware ROM and reciprocal square-root sweep need separate coverage. |
| [rasky/r64emu #8](https://github.com/rasky/r64emu/issues/8) | Implementation evidence | `crates/rsp/src/vls.rt` decodes a signed 7-bit offset before scaling. Pin negative and positive offsets and an address wrap, with different sentinel values at the signed and unsigned effective addresses. |

## Regression intake

1. **RSP signed vector offset.** Use the same vector register and base for matching negative and positive offsets, with a DMEM boundary control. Assert all touched and untouched bytes.
2. **CPU writes to SP DMEM.** Extend the existing uncached access probes with ordinary SB/SH and an aligned SW control. Capture all four byte lanes on hardware before selecting a reference.
3. **RDP save and restore.** Pin the linked homebrew source revision and determine whether the runner can reset, save, restore and compare its state without relying on a frontend. Preserve the full initial state when checking repeated runs.

The [hardware probe catalog](../../tests/hw_probes/README.md) and [external suite runner](../../tools/external_suites/README.md) describe how to replay the mapped cases. Find fixture hashes and mode outcomes by ID in [external.csv](external.csv).

## Targeted replays

Both fixtures were checked with the release `rom_runner` from RattleN64 revision `36c38063c350242c87bd3610e4e3eafad1c7f204`, SHA-256 `2601d5fc0fb59c8c345c1f08a8f2815591f88eb3b297b8fe58b109bf63850a90`. The ROMs and V073 reference PNG match [external.csv](external.csv) exactly. Stage the [PeterLemon revision](https://github.com/PeterLemon/N64/tree/7085543e4a19d8c539fc9e0a4d2869e788b4ed4b) to reproduce them.

| Fixture path under PeterLemon/N64 | Default and pipeline budgets | Default result | Pipeline result |
| --- | --- | --- | --- |
| `CPUTest/CP1/TIMINGNTSC/CP1TIMINGNTSC.N64` | 90M and 180M steps | 0/40 counts exact, framebuffer SHA-256 `adc070d9c375033df47a2420ca2ee19fe56ab43e19d2cd41e55fd84ad67d2762` | 0/40 counts exact, framebuffer SHA-256 `714429b4c321466be18e4d3d993750ef47637fe9fc140eb3d8e8b7a32491a0e5` |
| `RSPTest/CP2/RESERVED/V073/RSPCP2V073.N64` | 20M steps each | 4/8 PASS, 4 FAIL, framebuffer SHA-256 `7f939ec674752239a7d74e2f8587d3f41293827e4dcde21991e708c88e1f9b58` | 4/8 PASS, 4 FAIL, identical framebuffer |

Use the generated suite manifest with `run_external_suites.py --suite peterlemon,peterlemon_extra --filter CP1TIMINGNTSC` and then `--filter RSPCP2V073`. Repeat with `--pipeline`. Use `--rom-runner` when the binary is outside the default location. Include `FontBlack8x8.bin` alongside the CP1 timing ROM for the exact digit decoder. For the first CP1 row, ABSD, the fixture expects 56,095 iterations. Default returned 60,948 and pipeline returned 56,434. That fixture measures instruction work and VI timing together. [Timing analysis](../../tools/external_suites/timing_roms_analysis.md)

The V073 run showed PASS at framebuffer rows 56, 104, 152 and 200, which are the four V073 checks in the fixture source. The four FAIL rows at 248, 296, 344 and 392 are VNULL checks after the V073 subprograms. Decoding the first three failing rows shows zero accumulator high and middle lanes and low lanes beginning `FFDC BB98 7754 3310`. This is the low-accumulator pattern from the preceding V073 case D. The fixture expects zeros in all three accumulator bands for VNULL. The standalone VNOP fixture passed in the first replay. A [directed hardware replay](../../tests/hw_probes/vnull.md) reproduced the retained low slice across the same V073 case D to first VNULL transition on all six warm starts. A second test with all three slices nonzero retained all slices. The first VNULL control’s zero-accumulator expectation conflicts with the measured console behavior. The original fixture remains an immutable historical replay. [Pinned fixture source](https://github.com/PeterLemon/N64/blob/7085543e4a19d8c539fc9e0a4d2869e788b4ed4b/RSPTest/CP2/RESERVED/V073/RSPCP2V073.asm)

## BREAK regression result

All 11 `rsp_smoke` checks passed in the release build. T11 exercised both RSP modes. In an isolated control build, forcing the successor store's effect during the first BREAK failed T11 in both modes, with T01–T10 still passing.
