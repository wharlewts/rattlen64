# Window 60 · Where RSPCP2V073 fails

**Both modes fail four of eight rows.** The failures come from the
second program in the image, VNULL (function 3F). The first program
(function 3B) passes all four. Changing VNULL to clear the accumulator
would contradict all 32 disputed low lanes in each of three archived
warm-console captures. We kept the production model, guest and verdicts
unchanged.

## First difference in the original guest

At revision `663756d`, the [observer](../tools/window60/src/main.rt)
steps the unmodified image from the same NTSC 8 MiB post-IPL3 entry as
rom_runner. It reads state between CPU steps without performing guest bus
accesses. It checks all eight lanes before the vector operation and after
BREAK. Default mode also exposes the boundaries just after the operation,
VSAR low and SQV. A pipeline CPU step may cross several RSP instructions.
The [checker](../tools/window60/check.py) validates every visible sample
without interpolating the missing ones.

The last 3B row adds two vectors beginning with FFEE. Summing lane by
lane modulo 65536 leaves the following ACC_LO vector at BREAK.

```text
FFDC BB98 7754 3310 EECC AA88 6644 2200
```

The first VNULL row begins with that same low vector. Its newly loaded
v0 starts at 0000 and v1 at 0011. The [dispatcher](../crates/rsp/src/valu.rt)
performs no vector write for 3F. VSAR low subsequently copies the old
low slice to v0. SQV stores that vector at DMEM 0x30. The high and middle
slices and the three flags are zero. All four VNULL rows end with the
same eight low lanes.

The CPU passes the two destination and four high/middle comparisons.
At the seventh BNE, t0 contains FFDCBB9877543310 from the saved result
and t1 contains zero from the reference table. Both modes reach the
failure target after the delay slot. Steps below count completed CPU
steps just before BNE. Addresses show the low 32 bits.

| VNULL row | Steps | BNE PC | Table word address | PC after delay slot |
| --- | ---: | --- | --- | --- |
| A | 1,655,344 | 8001249C | 8001CD88 | 8001256C |
| B | 1,798,811 | 80015B88 | 8001CDB8 | 80015C58 |
| C | 1,942,278 | 80019274 | 8001CDE8 | 80019344 |
| D | 2,085,745 | 8001C960 | 8001CE18 | 8001CA30 |

The guest branches before reading the second low doubleword. We check
both halves separately against the image table. The branch operands
alone expose only lanes 0 through 3.

## Independent controls and scope

* Original image SHA-256
  `228a3323a0b9d9ca5c97a3e57ecbe56753c73f3c25e461afd17eae704ecc273c`.
  Cold I_boot, no controller, k ≤ 20,000,000 CPU steps. Observer and
  release runner stopped on the VI loop at 3,099,213 default and
  2,740,761 pipeline steps. The [inventory](validation/external.csv)
  pins the reference PNG. Each mode retains four unresolved guest rows.
* [Window 30](window30.md) reservedrows probe SHA-256
  `ba151bd260e03e9c77d8589af0688527febe0691aced2ba36d1e076285a042f6`.
  One 8 MiB N64, warm I_boot via IPL3, no input, three separate 3-second
  observations of the 32-task probe. We revalidated the three archived
  evidence seals offline. For IDs 3044–3051 the IMEM and initial DMEM
  hashes match the [generator](../tools/external_suites/rsp_rows.py).
  The destination/upper guards pass, flags are clear and every low lane
  matches the halted guest output in each mode (64/64 per capture).
  This compares SP workloads across distinct boot contexts. A physical
  boot of the complete external CPU image remains unverified.
* I_synthetic uses a standalone RSP with no ROM or input, k = 3 issues.
  VNULL, VSAR low and SQV have words 4A00003F, 4B40001D and E8002003.
  ACC_LO lane i starts at seed + 0x2223 × i modulo 65536. v0 and the
  DMEM destination start at the bitwise complement to expose a missing
  readback or store. Upper slices and flags have nonzero sentinels.
  All 65,536 paired seeds passed with operand history disabled and
  enabled. This exercises each 16-bit value per lane in correlated
  vectors. It leaves arbitrary vector combinations untested.

All observations are bounded execution checks. Timing is UNPINNED.
No new proof axioms or theorems. The checker succeeds when it reproduces
the conflict and fails closed on changed operands, targets or captures.
It does not award a suite pass.

## Reproduce

Use a private copy of the [pinned image](https://github.com/PeterLemon/N64/tree/7085543e4a19d8c539fc9e0a4d2869e788b4ed4b/RSPTest/CP2/RESERVED/V073)
and a fresh output directory. ROM is the path to RSPCP2V073.N64.

```sh
(cd tools/window60 && cargo-rattle build --release)
python3 -m unittest discover -s tools/window60
python3 tools/window60/check.py "$OUT" --rom "$ROM" \
    --observer tools/window60/target/release/window60
```

An optional second pass reads saved logs and the existing private archive.
ARCHIVE contains reservedrows-1 through reservedrows-3. Without the
archive the report explicitly shows zero hardware captures.

```sh
python3 tools/window60/check.py "$OUT" --hardware "$ARCHIVE"
```

To repeat the independent framebuffer verdicts use the
[local manifest](../tools/external_suites/README.md) and a built
rom_runner. Each command exits 1 for the known guest failure.

```sh
for mode in '' --pipeline; do
    python3 tools/external_suites/run_external_suites.py --manifest "$MANIFEST" \
        --suite peterlemon_extra --filter RSPCP2V073 --rom-runner "$RUNNER" \
        --json-out "$OUT/suite$mode.json" $mode
done
```
