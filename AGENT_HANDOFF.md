# RattleN64 handoff · Wave 9 · 2026-12-31

Resume at `ff4a16e` on main. Check `git status --short` and preserve local research notes.
Work offline. Physical N64 access requires explicit permission. Use `../.work/` for scratch.
Treat the commands below as references. Publishing, deployment and sibling sync are separate operations.

## Start here

[Blind study and verification](docs/validation/wave10-blindstudy.md) · First verify seeded memory with a sync-only replay. Three of four copy cases require triangles. No capture tests texture loads or flips. Keep total functions ≤60 lines and fully annotated. The original handoff is preserved at `../.work/study10/original.md`.

## Release decisions

[Release matrix](README.md#adjudicated-release-matrix--mode-scope) governs scoring.
Default owns functional execution. Pipeline owns timing. Keep the VNULL silicon override
and the variable warm-reset Cause.IP2 bracket at gaps 18–22.

| Open gate | Evidence | Next decision |
|---|---|---|
| [Rendering](docs/validation/wave9-rdp-copy-textured.md) | 20/20 fill and rect, 0/8 copy and textured. All eight need seeded TMEM. One also needs seeded RDRAM. | Verify initial state and untouched bytes before scoring writes. Separate rectangle, triangle and combiner coverage. |
| [Commercial](docs/validation/wave8-discriminators.md) | 313/317 active SP+VI, 286 clean. DK64 and booting Banjo-Tooie share a missing cookie and a zero IMEM sample at 0x120..0x140. | Trace IMEM writes and instruction fetches. Watch the null list link in both BattleTanx titles. Trace the first wait after PI in Namco Museum 64. |
| Proof resilience | 80/103 on seed 20261236. Target ≥85%. | Hold out fresh seeds. Preserve all existing proof and mutation gates. |
| [Timing](docs/validation/wave8-vi-cadence.md) | H_SYNC 3093 approximates empty video and worsens active timing. | Test the contention hypothesis offline. Keep cadence and bank changes experimental. |

## Historical Wave 9 receipts

Snapshot only. Local `trueN64` has since advanced to `0fcee53`, still pinned to `7ca736c`. `gameReplays` remains at `de75582`. `frameZero` is at `d1e9de2`.

| Repo | Branch / HEAD | Clean? | Key Verified State |
|---|---|---|---|
| `rattlen64` | `main @ ff4a16e` (pushed to `origin/main`) | Clean tracked tree (untracked scratch `goals-*.md`, `LOCKIN-*.md`, `AAR-*.md`, `BLINDSTUDY-*.md`) | **Wave 9 certified:** `822/822` (100%) annotated & proved, `9,216` dual-kernel modules, `0` hygiene violations, `25/25` standard mutations, `5,088/5,088` paired HW checks, `24,512/24,512` PI DMA (`--pipeline`), `20/20` ParaLLEl-RDP fill/rect, `96/96` VNULL, `313/317` (98.7%) commercial active SP+VI, `77.7%` (`80/103`) unseen `seed 20261236`. |
| `trueN64` | `main @ 5e62fe6` (local) | Clean | Synced to `rattlen64 @ 7ca736c` (`core/PIN.json`), `v0.1.0-preview.1` SDL2 frontend, `7/7` workspace tests, `5/5` real-input `.m64` replays (`215–316` polls, `250M` cycles). |
| `gameReplays` | `main @ de75582` (local) | Clean | `101` validated N64 replays, `0.74 ms` P1 `.m64` extractor, Dam Agent `4,398`-tick audit reproduced. |
| `frameZero-turbo` | local dir (non-git) | Clean | `17.23M` steps/s (512-block AOT + safe idle-loop fast-forward), `23 ms` checkpoints, `preflight` PASS on `007` & `Perfect Dark`, `scripts/deploy_fleet.sh` SHA-256 matched (`07269252...`) across `ai`, `DGX-1`, `DGX-2`. |

---

## Evidence and resources

- [PI DMA](docs/validation/precision-hardware-wave.md), [fill and rect](docs/validation/parallel-rdp-conformance.md), [instruction decoding](docs/validation/wave9-rabbitizer-validation.md).
- Local captures live in `../.work/wave9_rdp/cases`. Replay through `tools/renderer_diff/replay/src/main.rt`. Keep the 24-bit DPC_TMEM counter separate from texture storage.
- One-way core sync flows from this repo into trueN64. gameReplays contains input streams only. FrameZero investigations run separately.

## Failed / Rejected Approaches (Do Not Repeat)
1. **Blind offline VI/RDRAM bank-conflict tuning (`tools/timing_candidate/vi-bank-conflict.patch`):** Regressed paired conflicts `1/36 → 0/36` and missed bit-13 sign (`0/6`). Keep offline until active-scanout VI contention is pinned on physical hardware.
2. **Changing COP1 latencies to chase `CP1TIMINGNTSC`:** `114/114` no-VI COP1 controls already pass; active-scanout contention remains a hypothesis.
3. **Fixing `rattlen64` to match `RSPCP2V073` PNG:** Physical N64 silicon proved `VNULL` retains the accumulator (`96/96`); `V073` is an adjudicated silicon oracle override.
4. **Using `/tmp` on `ai`:** `/tmp` has a tight disk quota. Always use `/local/storage/abec/dev/.work/` for scratch/temp files.
5. **Chasing frozen mutation panel `seed 20261232` (`95.3%`):** Overfits; always grade contract hardening on a fresh unseen seed (`seed 20261236` = `77.7%`).

---

## Compute Resources & Key Commands
- **Hosts:** `ai` (32T, local), `DGX-1` (256T EPYC, `cyxtera@100.64.0.8`), `DGX-2` (256T EPYC, `cyxtera@100.64.0.6`, k3s pod `sudo kubectl -n rattlen64 exec rattlen64-builder -- ...`), physical 8 MiB N64 + SummerCart64 (**never touch without explicit user authorization**).
- **RattleN64 Certification (on `DGX-2` `rattlen64-builder`):**
  ```bash
  make source-check && make check && make prove
  python3 -B tools/verify_cleanroom/audit_proofs.py --crates-root crates
  python3 -B tools/verify_cleanroom/replay_core.py --out /tmp/cert-replay
  python3 -B tests/hw_probes/run.py --platform
  ```
- **trueN64 Sync & 5-Game Real-Input Smoke Gate:**
  ```bash
  cd /local/storage/abec/dev/trueN64 && python3 scripts/verify_replays.py --sync
  ```
- **FrameZero-Turbo Build, Preflight & Fleet Deploy:**
  ```bash
  bash /local/storage/abec/dev/frameZero-turbo/scripts/deploy_fleet.sh
  ```

---
