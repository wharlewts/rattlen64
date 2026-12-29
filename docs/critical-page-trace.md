# Why record 2020 changes in timed software

The [single-bit sweep](critical-page.md) has 18 normal versus silent
differences outside its measured visits. All 18 are the same 30 extra
Count ticks on held conflict layouts in the silent profile. The
[trace](validation/critical-page-trace.csv) accounts for all 18 in the
software model. The original discrepancies remain in the
[replay](validation/critical-page-pipeline.jsonl). **Silicon timing,
observer equivalence and page geometry remain unresolved.** No hardware
run, console change or new axiom enters this check.

## A store changes the phase

Record 65 is the last record before case 2020. In the linked Window 20
program, the store at 0x8000161c writes its first nonce word. The
record offset is 48 header bytes + 64 × 40 bytes + 32 bytes. The normal
buffer starts at 0x80002f40, the silent buffer at 0x800021f0. The resulting
store addresses are 0x80003990 and 0x80002c40. Only the latter has
[D-cache index](../crates/cache/src/lib.rt#L132) 196, shared with the
calibration target 0x00200c40. The held target uses index 212. The
addresses refer to different physical lines throughout.

On all 20 silent lower-target images including both padding controls,
the store replaces tag 512 with tag 2. It takes 41 clocks including issue.
On the 20 silent upper-target images, tag 2 is already resident. The
store takes one clock. All normal stores take one clock. The table
gives the service phase at each monitored instruction before execution.
Each phase advances modulo 1,500. The two intervening phase advances
from just after the store to the terminal fetch are 322 in the normal
profile and 276 in the silent profile, modulo 1,500.

| Profile and target | Type | Images | Store before → after | Fetch before → after | Count delta |
|---|---|---:|---:|---:|---:|
| Normal, both | hot | 5 | 986 → 986 | 1308 → 1354 | 16414 |
| Normal, both | conflict | 35 | 426 → 426 | 748 → 794 | 16414 |
| Silent, lower | hot | 3 | 268 → 308 | 584 → 630 | 16414 |
| Silent, upper | hot | 2 | 268 → 268 | 544 → 590 | 16414 |
| Silent, lower | conflict | 17 | 1208 → 1248 | 24 → 70 | 16414 |
| Silent, upper | conflict | 18 | 1208 → 1208 | 1484 → 30 | 16444 |

## Count arithmetic

Case 2020, index 0 uses offset 2, mode 0. Both profiles exhaust 4,096
polls, yielding auxiliary 0x80001000. The detail field subtracts Count
at PC 0x80000734 after warmup from Count read at 0x80000780.
[Issue timing](../crates/n64/src/pipeline.rt#L33) gives nine setup
instructions, one dependent read stall and one MTC0 stall, then 4,096
iterations of seven instructions plus a Cause dependency stall, then three
exit instructions. That is 32,782 clocks to the boundary before the final
fetch. All 80 traces agree and the service phase is unchanged across
that body.

At 0x80000780, [instruction fetch](../crates/n64/src/pipeline.rt#L87)
finds line 60 invalid and loads tag 0. Its 46 clocks incur
[60 extra clocks](../crates/n64/src/pipeline.rt#L132) exactly when
the incoming phase is at least 1,454. Only 1,484 satisfies this condition.
The final MFC0 samples after the fill and before its own issue tick.
Consequently the fetch step lasts 47 or 107 clocks, and
[Count](../crates/cop0_tlb/src/cop0.rt#L301) advances by
(32,782 + 46) / 2 = 16,414 or (32,782 + 106) / 2 = 16,444
between samples. The constants are UNPINNED. This calculation is
conditional on the observed phases and does not establish a physical
refresh schedule.

## Replay

Use the [inventory](validation/critical-page.csv) and locally built
normal and silent images. Scope is warm I_boot on synthetic NTSC 8 MiB
software with no controllers. The same-image primer and re-entry each
have k ≤ 50,000,000 steps. Each fresh nonce is shared only within its
instrumented and ordinary comparison. The [checker](../tools/external_suites/observe_page.py)
compares all 92 ordered auxiliary/detail pairs per image, verifies the
saved replay projections and differences, and checks the timing equations.
The CSV stores SHA-256 of the 92 big-endian word pairs. Index 196 uses
−1 for invalid. Store and fetch clock columns include issue.

Build with Rattle preview.3 at 5e4eded2ac5599c3f13a62d70219694c4853e85e
in a temporary checkout. The original warm runner had SHA-256
`6478c662263ca20b70180808b806ee7ff33676d22c3f025872d2e25a65c46353`.
The rebuilt ordinary and instrumented runners had SHA-256
`33276a3c6688660e99101f94911592f2646a4cd409d1bd2e98c32fb4662fa077`
and `a1f3e8c19f533cb6ed8b50bd052e468bc27220511f4713fbf742773ed1fa6c6f`.
Two fresh-nonce passes with the original produced identical CSVs.
A third pass with the rebuilt ordinary runner also reproduced the CSV.
Executable hashes varied with build location. The explicit `--rebuild`
option prints both identities and accepts relocated builds only if the
normalized trace, including all record digests, reproduces exactly.

```sh
set -eu
s=tools/external_suites
v=docs/validation
d=$(mktemp -d)
git archive 75afad6 | tar xf - -C "$d"
(cd "$d" && git apply "$s/warm-entry.patch")
(cd "$d/tools/nemu64_runner" && cargo-rattle build --release --offline -j 4)
cp "$d/tools/nemu64_runner/target/release/nemu64_runner" "$d/ordinary"
(cd "$d" && git apply "$OLDPWD/$s/critical-page-trace.patch")
(cd "$d/tools/nemu64_runner" && cargo-rattle build --release --offline -j 4)
python3 -B "$s/observe_page.py" --rebuild "$d/ordinary" "$d/tools/nemu64_runner/target/release/nemu64_runner" \
  "$IMAGES" "$v/critical-page-pipeline.jsonl" "$d/results"
cmp "$d/results/trace.csv" "$v/critical-page-trace.csv"
```

A separate build using the candidate console digest
`505dd83c4e05928aa02c1132e4817c12b3a91980f6a2c266b96876dd7b1e50de`
produced instrumented runner
`7d83373292aebf8eaf181246437f28776690b087f6af9c0b224942c297964b3b`.
It matched all 7,360 record pairs against the original warm runner and
reproduced the same CSV byte for byte.
