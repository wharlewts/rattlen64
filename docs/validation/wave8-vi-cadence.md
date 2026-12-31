# Wave 8 VI Cadence Experiment (`H_SYNC=3093` Inclusive)

**Date:** 2026-12-31  
**Baseline tree:** `main @ 7ca736c` (`crates_sha256 = 2ef9d603de51ebac8276520699af10b0ac1de1a14f119f75a2179df963372d34`)  
**Decision:** **Keep `crates/` clean** (do not merge `H_SYNC`-only cadence without the companion active-interval VI scanout contention model).

---

## 1. Hypothesis & Experimental Patch

Currently `crates/vi_ai/src/vi.rt` (`Vi::step_vi`) advances VI half-lines using `V_SYNC` alone (`2,976` CPU cycles/half-line for `V_SYNC = 525`), giving a 512-half-line Count window of `761,856` ticks (`1,523,712` CPU cycles; `761,847–761,860` observed in `--pipeline` mode).

Physical N64 console captures (`tests/hw_probes/vi-field-timing.md`) measured `762,658–762,678` Count ticks at `H_SYNC = 3093` and `764,629–764,646` Count ticks at `H_SYNC = 3101`. Treating `VI_H_SYNC & 0x0FFF` as an inclusive terminal count (`h_low + 1` video clocks per full scanline at `48,681,812` Hz vs `93,750,000` Hz CPU clock, reduced by `gcd = 4` to exact integer rational `24,340,906` ticks/CPU cycle and `(h_low + 1) * 23,437,500` ticks/half-line):

- `H_SYNC = 3093` (`3094` video clocks/scanline): `512` half-lines = `1,525,333.53` CPU cycles = **`762,666.76` Count ticks** (inside console `762,658–762,678`).
- `H_SYNC = 3101` (`3102` video clocks/scanline): `512` half-lines = `1,529,277.47` CPU cycles = **`764,638.74` Count ticks** (inside console `764,629–764,646`).

We patched an isolated scratch copy (`/work/w8-vi-cadence/crates/vi_ai/src/vi.rt` on `rattlen64-builder`) to use this exact rational `h_accum: u64` accumulator whenever `(self.h_sync & 0x0FFF) > 0`, built `tools/rom_runner`, and ran `PeterLemon-N64` `CP1TIMINGNTSC` and `CPUTIMINGNTSC` in `--pipeline` mode (`180,000,000` cycle budget).

---

## 2. Exact Before / After Results (`--pipeline`)

| Suite / Metric | Baseline (`V_SYNC=2976`) | `H_SYNC=3093` Inclusive | Physical Console Target | Delta (Experiment vs Baseline) |
| --- | ---: | ---: | ---: | ---: |
| `CP1TIMINGNTSC` exact matches | `0 / 40` | `0 / 40` | `40 / 40` | `0` |
| `CP1TIMINGNTSC` MAE | `593.67` | **`650.42`** | `0.00` | **`+56.75` (worse)** |
| `CP1` `ABSD` | `56,434` (`+339`) | **`56,494`** (`+399`) | `56,095` | `+60` |
| `CP1` `DIVS` | `56,432` (`+439`) | **`56,492`** (`+499`) | `55,993` | `+60` |
| `CP1` `ADDD` | `53,462` (`+287`) | **`53,519`** (`+344`) | `53,175` | `+57` |
| `CP1` `MULS` | `56,432` (`+439`) | **`56,492`** (`+499`) | `55,993` | `+60` |
| `CPUTIMINGNTSC` exact matches | `0 / 42` | `0 / 42` | `42 / 42` | `0` |
| `CPUTIMINGNTSC` MAE | `322.24` | **`377.88`** | `0.00` | **`+55.64` (worse)** |
| `CPU` `ADDU` | `56,432` (`+341`) | **`56,492`** (`+401`) | `56,091` | `+60` |
| `CPU` `DIV` | `24,186` (`+9`) | **`24,211`** (`+34`) | `24,177` | `+25` |
| `CPU` `MULT` | `50,790` (`+802`) | **`50,844`** (`+856`) | `49,988` | `+54` |

---

## 3. Root-Cause Explanation & Next Step

The experiment confirms **both** halves of the physical N64 geometry contrast in `tests/hw_probes/vi-field-timing.md`:

1. **Cadence matches the empty-`V_VIDEO` silicon control:** Extending the 512-half-line window by `+1,621.5` CPU cycles (`+810.8` Count ticks) adds `+1,621.5 / 27 = +60.06` loop iterations, lifting `ADDU`/`ABSD` to **`56,492–56,494`** — within **5–7 iterations** of the physical N64's **empty `V_VIDEO` interval** control (`56,486–56,487` iterations at `762,657–762,672` Count ticks).
2. **Active-interval scanout contention is the missing ~394-iteration term:** On physical N64 silicon with active 640×480 32-bit scanout, VI DMA fetches reduce `ADDU`/`ABSD` by ~`394` iterations (`56,487 -> 56,091–56,095`) and `DIV.S` by ~`535` iterations (`56,485 -> 55,946–55,955`). Without modeling that active-interval bus contention, fixing `H_SYNC` cadence alone **increases** `CP1TIMINGNTSC` / `CPUTIMINGNTSC` MAE by `+56` iterations and invalidates `Vi::step_vi`'s `2976`-pinned formal postconditions.

**Conclusion:** `crates/` remains untouched (`main @ 7ca736c`). `H_SYNC` rational cadence should be landed together with the silicon-measured active-interval VI fetch contention model once the authorized physical N64 session pins the active-interval bus cost.
