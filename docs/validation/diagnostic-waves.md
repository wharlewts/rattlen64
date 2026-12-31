# RattleN64 diagnostic waves

The accuracy goal is to match the console for every behavior in the supported scope. Use pinned test inputs and count completed obligations against a declared inventory. A timing range, framebuffer comparison, smoke assertion and historical compatibility report measure different things. Preserve that distinction when tracking progress.

## Imported workload

| Workload | Entry point | Scope |
| --- | --- | --- |
| Peter Lemon CPU, vector, memory and graphics ROMs | `generate_manifest.py` and `run_external_suites.py` | 190 pinned fixtures across the two suites, with default and pipeline budgets from the archive. |
| Libdragon developer tests | [Hardware-facing pilot and full staging instructions](libdragon-diagnostics.md) | Isolated guest entry points allow later tests to run after an earlier failure. |
| ParaLLEl-RDP command streams | [Renderer conformance](parallel-rdp-conformance.md) | Pin the generator, command words and framebuffer oracle. Compare renderer output separately from full-game execution. |
| N64Memtest and Systemcrash | [Troubleshooting ROMs](troubleshooting-roms.md) | Bounded burn-in snapshots and boot checks. Hang and recovery cases require a separate harness. |
| ares releases, compatibility notes, N64brew and SaveTest | [Hardware-source intake](hardware-source-intake.md) | Thirteen reproduction leads and a pinned cartridge diagnostic. |
| Existing architectural and hardware suites | [External suite staging](../../tools/external_suites/README.md) · [Hardware probe catalog](../../tests/hw_probes/README.md) | Rasky PI, n64-systemtest, Dillonb ALU checks, systembench, platform probes and RSP VNULL. |

## Kick off the pinned ROM matrix

Run from the RattleN64 checkout with the Rattle toolchain on PATH. Choose a scratch volume with room for ROMs, temporary framebuffers and receipts. This recipe starts both emulator modes sequentially, with parallel ROM jobs inside each mode.

```sh
wave_root=$(mktemp -d /path/to/large/scratch/rn64-wave.XXXXXX)
mkdir -p "$wave_root/refs/repos" "$wave_root/tmp"
repo="$wave_root/refs/repos/PeterLemon-N64"
git clone --filter=blob:none --no-checkout https://github.com/PeterLemon/N64 "$repo"
git -C "$repo" sparse-checkout set CPUTest RSPTest CP1/Fractal Interrupt RCP RDPTest RDRAMTest
git -C "$repo" checkout 7085543e4a19d8c539fc9e0a4d2869e788b4ed4b

(cd tools/rom_runner && cargo-rattle build --release)
(cd tools/nemu64_runner && cargo-rattle build --release)
python3 -B tools/external_suites/generate_manifest.py \
  --refs-root "$wave_root/refs" --out "$wave_root/manifest.json"
awk -F, 'NR == 1 || $1 ~ /^peterlemon(_extra)?\//' docs/validation/external.csv \
  > "$wave_root/peterlemon-inventory.csv"

for mode in default pipeline; do
  case "$mode" in
    default) set -- ;;
    pipeline) set -- --pipeline ;;
  esac
  TMPDIR="$wave_root/tmp" python3 -Bu tools/external_suites/run_external_suites.py \
    --manifest "$wave_root/manifest.json" --suite peterlemon,peterlemon_extra \
    --require-inventory "$wave_root/peterlemon-inventory.csv" --workers 8 "$@" \
    --json-out "$wave_root/$mode.json" > "$wave_root/$mode.log" 2>&1
  wave_status=$?
  if [ "$wave_status" -gt 1 ] || [ ! -s "$wave_root/$mode.json" ]; then
    tail -n 30 "$wave_root/$mode.log"
    exit 1
  fi
  jq '.status_counts' "$wave_root/$mode.json"
done
```

A completed runner may return 1 for guest mismatches. Require JSON for both modes, verify all 190 identities per mode and inspect `status_counts` before ranking the failures. Record runner and manifest hashes and use the same fixture revision on the next replay. Use `make regression` for paired platform images and the VNULL guard. Add the other suite inputs and verify the full [249-fixture archive](external.csv) separately. For intentional hangs, keep each case in a fresh bounded software process and attach a recovery control.

## Completed pilot

The pinned Peter Lemon matrix finished with **181 passes and nine failures in each mode**, matching the published classifications for all 380 replays. The [case receipt](diagnostic-wave-peter-lemon.json) preserves fixture identity, framebuffer digest and result. The first pipeline attempt stopped when scratch output hit its quota. The complete rerun used a larger scratch volume and the same runner and inputs.

The Libdragon pilot isolated 16 cases. Across both modes, 28 original-fixture runs passed after extending the EEPROM budget, two were upstream skips, and two hit a stale cache expectation. Both replays passed with the separately pinned corrected cache fixture. The complete 107-entry SDK intake remains a wider follow-up. [Libdragon replay](libdragon-diagnostics-replay.json)

The RDP intake completed 20 RattleN64 replays with 20 differential RDRAM mismatches. Both reference renderers agreed. Sixteen inputs exercise the shared missing drawing effect for the fill-triangle command, and four exercise rectangle pixel behavior. Count these as two leads pending hardware checks. [RDP replay](parallel-rdp-fill-replay.json)

The Memtest and Systemcrash runs produced two bounded burn-in snapshots and two observed menu boots. SaveTest ran in all four emulator mode and EEPROM capacity combinations. The ares and N64brew intake also replayed six related platform probe groups with 330 assertions per mode. [Troubleshooting replay](troubleshooting-roms-replay.json) · [Source intake](hardware-source-intake.md)

The independent reviews recommended freezing fixture and runner identities, tracking state and completion separately, and prioritizing reproducible memory, boot, and graphics failures over raw mismatch counts.

## Next waves

| Objective | Priority and work | Acceptance and stopping condition |
| --- | --- | --- |
| DIAG-01 | P0. Preserve a trustworthy, repeatable diagnosis. Finish the pinned matrix and carry forward the candidate case lists. | Every scheduled row has a completed receipt, an explicit failure, or a named blocker. Refuse hidden inventory loss, host storage errors, missing references and incomplete snapshots as evidence of an emulation defect. |
| RDP-01 | P1. Reproduce missing triangle-command output and isolate FillRectangle pixel differences. Use equivalent command lists through the renderer and normal guest path. | Reproduce minimal command streams, distinguish dispatch from pixel semantics, and compare a held-out command family. Promote new assertions only where the oracle is independent or resolved on silicon. |
| IO-01 | P1. Replay SDK cases with proven budgets, then measure EEPROM write busy/ready and controller/Pak status transitions. | Capture submit, pending, completion and readback with positive and negative controls. Match the console and complete the isolated SDK case. SaveTest establishes capacity/ID coverage for this work. |
| CPU-01 | P1. Isolate the full CPU and COP1 timing fixtures using a VI-controlled loop and matched field-window controls. | Keep the already measured isolated COP1 results and PI pipeline sweep passing. Demonstrate the timing discrepancy under active scanout and the branch/window used by the fixture before changing instruction costs. |
| MEM-01 | P2. Move from finite observations of Memtest burn-in to a finite pattern/bank matrix. Implement persistent isolated recovery trials for Systemcrash. | Require each selected memory pattern to finish with bytes, banks and errors recorded. For hang cases, show the expected guest progress boundary, state persistence and a successful recovery control. A host budget alone is not a guest verdict. |

For each repaired defect, preserve the original failure, first matching revision, accepted stimulus and oracle, and a check that fails against the earlier behavior. Re-evaluate the wave based on exact reproduced failures and residual gaps. A suite pass rate applies only to the declared suite and mode.

## Repair wave replay

- **RDP-01.** Fill-triangle dispatch and reset-mode rectangle output now
  match all 20 pinned command streams byte for byte. A warm console probe
  confirmed the reduced triangle, rectangle, and explicit fill-mode control.
  [RDP conformance](parallel-rdp-conformance.md) · [Console receipt](parallel-rdp-fill-silicon.json)
- **IO-01.** Both modes reproduced immediate EEPROM readiness, immediate
  readback, and acceptance of a competing write at both EEPROM capacities.
  The capacity and SaveTest controls passed. The native cartridge timing
  measurement is required before setting write latency. [EEPROM probe](../../tests/hw_probes/eeprom.md)
- **CPU-01.** Twelve warm captures linked the measured field period to
  H_SYNC and the extra loop cost to the active vertical interval. The existing
  fixed-period model misses both effects. The timing fixtures still need a
  repair that preserves the isolated arithmetic, VI phase, and interrupt
  controls. [Field-window probe](../../tests/hw_probes/vi-field-timing.md)
- **MEM-01.** The bounded Memtest matrix passed all 144 cases in each
  mode with zero pattern or restoration errors. Systemcrash remains
  boot/menu coverage pending an isolated persistence and recovery harness.
  [Replay instructions](troubleshooting-roms.md#finite-memtest-bank-and-pattern-matrix)

The repaired core passed the 55-group platform replay with 5,088 assertions
per mode, the paired VNULL regression, and the full 24,512-case Rasky PI DMA
sweep in pipeline mode. The PI sweep completed all 64 offset blocks with
zero reported timing or payload errors. The N64 crate and its ten
dependencies passed `cargo-rattle prove`.

## Console capture recovery

Run warm, repeat-safe probes in a fresh campaign directory. Schedule
`self`, `bad`, and `self-cp` first with their verified ROMs and case
manifests, followed by the new probe. Use the console's existing verified
boot bundle and complete any active test before starting.

```sh
python3 -B tests/hw_probes/capture_campaign.py \
  --loader ../rattlen64-loader --n64 ../n64_decompiliation --out "$CAMPAIGN" \
  --authorize-hardware --confirm-active-test-finished --retry-safe-trials \
  --trial self "$CANARIES/self.z64" "$CANARY_CASES/self.json" \
  --trial bad "$CANARIES/bad.z64" "$CANARY_CASES/bad.json" \
  --trial self-cp "$CANARIES/self-cp.z64" "$CANARY_CASES/self-cp.json" \
  --trial pilot "$PILOT_ROM" "$PILOT_CASES"
```

The campaign holds the lab lock, checks the controller and reset line,
and requires a decoded RTSP frame before staging each trial. Set
`PAD_PORT` explicitly if several ESPressif serial devices are attached.
The campaign saves `interlocks.json` in the campaign directory before
starting video and in each attempt before staging. It records the
selected controller port, the checks performed, and the output and
status of each check. A blocked campaign still leaves its initial receipt.
Each attempt has its own logs and evidence. With `--retry-safe-trials`,
video unavailability before staging or the observed RTSP DESCRIBE 404
can trigger a stream restart, up to three attempts per trial. An RTSP 404
after staging also requires a passing offline audit of both SDRAM windows
before another warm boot. Guest failures, the negative canary's lost
video, reset and staging failures, host timeouts, and failed seals stop
the campaign. Leave retry off for ROMs whose effects must occur once.

Use the [VI pilot qualification](../../tests/hw_probes/vi-field-timing.md)
before scheduling repeat captures. The native EEPROM fixture requirements
are in the [EEPROM probe guide](../../tests/hw_probes/eeprom.md).
`make proof-preflight` checks the known source-level invariant errors
before a full `make prove` run.
