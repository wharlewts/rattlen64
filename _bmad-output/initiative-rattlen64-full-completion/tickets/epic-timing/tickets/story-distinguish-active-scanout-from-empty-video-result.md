---
title: "Distinguish active scanout from empty video"
ticket: 1
status: built
interactive: false
review: "none"
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# Reject both isolated NTSC candidates

The [frozen experiment](../../../../../tools/timing_candidate/ntsc-plan.md) reproduced the cadence regression.
Serializing VI register reads behind whole 64-byte fetches overstates the active penalty.
The six [pipeline runs](../../../../../tools/timing_candidate/ntsc-replay.json) all reached
`vi_loop`. Every model scored CP1 0/40 and CPU 0/42. No release code changed.

| 180M budget | CP1 MAE | CPU MAE | ADDU error | ABS.D error | DIV.S error |
|---|---:|---:|---:|---:|---:|
| Same parent | 593.675 | 322.238 | +341 | +339 | +439 |
| Inclusive cadence | 650.425 | 377.881 | +401 | +399 | +499 |
| Cadence and fetch wait | 2177.950 | 3856.595 | −4499 | −4502 | −4401 |

Warm geometry below is a single-phase projection. The last three columns are archived
silicon intervals. The common projected cost cannot separate DIV.S from the other operations.

| Geometry | Projected Count | Cadence iterations | With waits | ADDU | ABS.D | DIV.S zero |
|---|---:|---:|---:|---|---|---|
| 3093 empty | 762667 | 56494 | 56494 | 56486–56487 | 56486–56487 | 56484–56485 |
| 3093 active | 762667 | 56494 | 51594 | 56091–56094 | 56091–56095 | 55946–55955 |
| 3101 holdout | 764639 | 56640 | 51604 | 56222–56225 | 56224–56225 | 56105–56106 |

Both aggregate H_SYNC Count bands pass. The narrower 3093 active ADDU geometry
band ends at 762661. The first profile's ABS.D Count band ends at 762666.
Both miss. The empty ADDU prediction alone overshoots by at least seven iterations.
The cleared pixel-type control skipped console preflight. It supplies no timing band.

Story 3.2 can read `models.contention.projection.next_vi_field_timing_geometry.active_minus_empty`
in the score output. Match the 12 samples by record and repetition. The projected loss
is 4900 iterations against 392–396 for ADDU, 391–396 for ABS.D and 530–538 for DIV.S.
Retain separate bank trials. The archived bank negative control matched its original
JSON exactly, with hot 36/36, conflict 0/36 against the prior 1/36, bit 13 at 0/6 and
bit 20 at 3/6. Only 12 of the older 16 contrasts are recoverable.

## Fresh warm short loops

The first scorer misattributed 37 historical discrepancies to each candidate and
omitted paired interval failures. The corrected scorer keeps the original 191/228
separate. Before the new replay at 12:53:29 UTC, we fixed the short-loop rule.
Use the same profile, observer ROM, operation and arm across three archived
captures for the interval. Require exact no-VI counts and preserve every
historical and same-parent exact row, even inside a variable band. Reject a
missing control or any missed paired interval for either Count or iterations.

| Software replay | Exact /228 | In band /228 | No VI /114 | Historical exact lost | Parent exact lost |
|---|---:|---:|---:|---:|---:|
| Parent | 193 | 213 | 114 | 5 | 0 |
| Cadence | 193 | 213 | 114 | 5 | 0 |
| Contention | 195 | 214 | 114 | 3 | 0 |

Cadence misses 17 controls and contention misses 15 after taking the union.
For example, next_cop1_vi-2 MUL.S with a VI read returned 1008 in cadence,
inside 1008–1009 but losing the historical exact 1009. Contention returned 1009.
Both candidates fail all three paired iteration intervals. The new negative
test pairs DIV.S 55946 and 56485. Both lie inside the respective arm ranges,
but −539 falls outside the matched range −538 to −530.

## Replay

Use an empty private scratch directory for `RUN_DIR` and an authorized local
Peter Lemon `CPUTest` directory for `IMAGES`. The scorer alone needs neither ROMs
nor the Rattle toolchain. Its default source is the historical Git archive.
Use `--source-root .` to explicitly check a matching checkout. A changed release
tree requires a fresh experiment.

```sh
export TMPDIR="$RUN_DIR"
t=tools/timing_candidate
python3 -B "$t/ntsc_score.py" > "$RUN_DIR/score.json"
python3 -B "$t/ntsc_score.py" --verify "$RUN_DIR/score.json"
python3 -B "$t/vi_bank_conflict_score.py" > "$RUN_DIR/bank.json"
cmp "$RUN_DIR/bank.json" docs/validation/wave5-vi-bank-conflict.json
python3 -B -m unittest discover -s "$t"
python3 -B "$t/check_evidence.py"
```

The first two commands return 1 for a valid rejection. Invalid evidence returns 2.
For the original capture build three separate trees with cargo-rattle
`0.1.0-preview.3+5e4eded2ac55`. The capture tool checks binary identity before execution.

```sh
for mode in baseline cadence contention; do
  out="$RUN_DIR/$mode"
  mkdir "$out"
  git archive 0091d7af6ed1d68b3e07af519871b87e374ed70a crates tools/rom_runner tools/nemu64_runner maraca.toml | tar xf - -C "$out"
  if [ "$mode" != baseline ]; then
    git -C "$out" apply --no-index "$PWD/$t/ntsc-cadence.patch"
  fi
  if [ "$mode" = contention ]; then
    git -C "$out" apply --no-index "$PWD/$t/ntsc-contention.patch"
  fi
  (cd "$out/tools/rom_runner" && cargo-rattle build --release)
  git -C "$out" apply --no-index "$PWD/$t/ntsc-warm.patch"
  (cd "$out/tools/nemu64_runner" && cargo-rattle build --release)
done
bin=tools/rom_runner/target/release/rom_runner
python3 -B "$t/ntsc_capture.py" "$IMAGES" --baseline "$RUN_DIR/baseline/$bin" \
  --cadence "$RUN_DIR/cadence/$bin" --contention "$RUN_DIR/contention/$bin" > "$RUN_DIR/replay.json"
cmp "$RUN_DIR/replay.json" "$t/ntsc-replay.json"
```

For the warm software replay, use the local nemu64-base-rdp.z64 reference
(SHA-256 `6056f2c464782771e6632526b80b2bb6180f904d9b637f6a6cc20028d7a24b9d`)
and libdragon LICENSE.md (`88d9b4eb60579c191ec391ca04c16130572d7eedc4a86daa58bf28c6e14c9bcd`).
Each of the four observer images matched the archived SHA-256 before nonce
injection. The runner primes the same image before warm entry with a 50M
step budget per stage. All 36 raw stdout digests are in the three short-loop
receipts. Both the 36 warm runs and six cold runs repeated byte for byte.

```sh
python3 -B tests/hw_probes/cop1_vi.py build "$REF" "$LICENSE" "$RUN_DIR/generic"
python3 -B tests/hw_probes/cop1_vi.py --extended build "$REF" "$LICENSE" "$RUN_DIR/extended"
for mode in baseline cadence contention; do
  python3 -B "$t/ntsc_short.py" "$mode" "$RUN_DIR/$mode/tools/nemu64_runner/target/release/nemu64_runner" \
    "$RUN_DIR/generic" "$RUN_DIR/extended" "$RUN_DIR/raw-$mode" > "$RUN_DIR/short-$mode.json"
  cmp "$RUN_DIR/short-$mode.json" "$t/ntsc-short-$mode.json"
done
```

All runs used the default 4 Kbit EEPROM (512 bytes accessible) and a volatile
2048-byte backing array initialized to 0xFF, with no save file. The warm primer
retains PIF state. See crates/n64/src/lib.rt:552, crates/pif/src/lib.rt:165,
tools/rom_runner/src/main.rt:223 and tools/nemu64_runner/src/main.rt:128.
No input was supplied. The warm runner used ROM-specific IPL3, 8 MiB NTSC,
`IMAGE 50000000 --pipeline` without the 16 Kbit EEPROM flag.

Every command used local software or the isolated software builder. Runner arguments
were `IMAGE 180000000 FRAME 640 480 --pipeline` from the default cold post-IPL3
8 MiB NTSC state with no input. The score contains signed per-operation residuals,
exact totals, MAE, warm intervals, sample IDs, control IDs and input hashes.

## Verification & AC Proof

Paths below are under [tools/timing_candidate](../../../../../tools/timing_candidate/).

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E03-REQ-01 | ntsc_score.py:64 | test_holdout_and_matched_contrasts | All 3 geometry arms and first profile active reported separately |
| E03-REQ-02 | ntsc_score.py:116,155 | test_controls_and_single_lost_match | A one-tick lost control alone rejects |
| E03-REQ-03 | ntsc_score.py:57,142 | test_fixture_regression | 82 errors per model and both mean regressions reproduced |
| INV-1 | ntsc_capture.py:84 | git write-tree and sibling rev-parse before and after | Index e993fd2f6a0063616951956cb90836385397e10a initially, de296f4db1b7d0a678993de6b21741df1ef62d42 during review, trueN64 144697b and gameReplays de75582 unchanged |
| INV-2 | ntsc_capture.py:58 | git diff --exit-code -- crates, check_evidence.py | No core diff, 16 historical checks consistent |
| INV-3 | ntsc_score.py:96 | test_strict_receipt and control test | 191/228 historical exact including 114/114 no-VI, 37 VI-load differences retained |
| INV-4 | ntsc_capture.py:51 | test_source_substitution, test_binary_substitution, cmp | Both substitutions refused, repeated capture identical |
| INV-5 | ntsc_score.py:221 | test_strict_receipt | Missing field, duplicate, wrong mode, false for zero and altered source invalid. Restored report still rejected |
| OKR-3 | ntsc_score.py:177 | ntsc_score.py, vi_bank_conflict_score.py | Failed exact and geometry checks, release open |

## Receipt

Frozen plan at 2026-12-31 12:43:03 UTC. Last repeated capture at 12:55:19 UTC.
Python 3.12.3 and NumPy 2.2.6. The raw replay records each binary, ROM, font,
frame and source SHA-256 and complete stdout. The 110 build inputs cover root
maraca.toml plus Rattle.json, .rt and .antt under crates and tools/rom_runner,
excluding target. Warm build hashes substitute tools/nemu64_runner. Source hashes concatenate relative path, NUL and raw SHA-256
in sorted path order. The full snapshot uses Git index order for tracked files
and the twelve new experiment files, excluding this result.

| SHA-256 subject | Digest |
|---|---|
| Full snapshot | `3f370cb02078f1df04d252591b6a54c15fc5da1158afd6263a951febe50540cc` |
| git diff --cached --binary --full-index -- tools/timing_candidate | `1b2b9ad65eba3080cbae98baacc84e9858ce92aa684c106e065a3a5f5f6caf41` |
| Unchanged clean-room crates | `1c08085853e1add7e1e6c35656b979d41cf30932fa3458acdc1b1c6ea5c6e989` |
| Python binary | `e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f` |
| Capture tool | `e6d4a6ba0a9bac755c1de1da222ff319bc6a2e75a27cdc860c37e3232c5b1181` |
| Raw six-run log | `ded4d440e860e0c8b7e58146ac3e54483f2c481d9586456bc70ace6060693361` |
| Scorer | `d29d803657f66efd393017e4e576847e191fc8159429e8bd25ed27bf184dc9fd` |
| score.json | `e9610ea6b5d9685b25d1c7afa8f6b864b7ca43eb4881892ab439372bb93b6f62` |
| bank.json | `5b1f5b578d1555d1817aaf6c445930fa9a996cf58c4af49cca6e1eece40f8011` |
| 92 passing timing tests | `ea82f43a6f8321c0519ae386010ca555e57f19733f76b8a206af6b6b0082e103` |
| Historical evidence check | `96aac91253242422d62b2fea9a9a2c6a948aa61771da796a460cf9eb9d6988b2` |

Blocked pending independent warm and cold evidence. No physical probes ran.
NOT VERIFIED for warm field execution, formal proof, PI, paired platform,
SP, AI, SI, DP or reboot matrices. Their historical scores remain unchanged.
Neither rejected patch is eligible for release. No arbitration parameter was retuned.
