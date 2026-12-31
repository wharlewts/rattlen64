# Volatile cartridge experiment

This directory builds an isolated, unproved software hypothesis. Read the
[frozen controls](protocol.md) and [separate extension](extension.md).
The normal source tree has no new device. All candidate changes are confined
to a fresh copy of the traced runner. The hardware model never consults a
game identifier. The runner selects the device explicitly. No save file
is created or read.

## Reproduction

Use the [C1 input roots](../commercial_inputs/README.md) and an existing,
private scratch directory. The logs include guest code and register values.
The extension requires the pinned executable and initial summary. It uses
two workers and caps each additional raw log at 512 MiB.

```sh
umask 077
python3 -B -m tools.save_experiment.stage "$PRIVATE/build"
(cd "$PRIVATE/build/tools/rom_runner" && cargo-rattle build --release)
RUNNER="$PRIVATE/build/tools/rom_runner/target/release/rom_runner"
python3 -B -m unittest discover -s tools/save_experiment -v
python3 -B -m tools.save_experiment.controls "$RUNNER" "$PRIVATE/controls"
python3 -B -m tools.save_experiment.replay "$RUNNER" "$FLEET" "$ROMS" "$IDENTITIES" "$PRIVATE/initial"
python3 -B -m tools.save_experiment.extend "$RUNNER" "$FLEET" "$ROMS" "$IDENTITIES" "$PRIVATE/initial" "$PRIVATE/extended"
```

The first runner invocation uses `--save-controls OUT`. The replay repeats
those checks, validates the full identity inventory and selects only the
previously diagnosed Command & Conquer USA case. The paired commands are
`--c1 ROM PAD BUDGET 1 4` and `--mx29l1100 ROM PAD BUDGET 1 4`.
Both start with ROM-specific synthetic IPL3, 8 MiB RAM, CIC-6102 seed 63,
controller mask 1, neutral input and 4 kbit EEPROM. Only the device flag
changes. The opt-in run uses FF-initialized volatile Flash. The ordinary
run uses FF-initialized SRAM. Both run synchronous default mode.

## Observations

On 2026-12-31 at 14:20:58 UTC the controls and protocol were frozen.
The first build failed on three multiline ANTT clauses. Reformatting
those clauses onto single lines produced the candidate frozen at 14:21:46
UTC. No expected values changed. The first synthetic run at 14:22:12
matched all 84 memory files and stdout exactly. Repeating the controls
before the diagnostic gave the same result. Six Python tests passed,
including corrupted boundary bytes, missing files and invalid projections.

The 20M C1 outputs were byte-identical after removing the opt-in label.
At 43,748,391 cycles the ordinary diagnostic exactly reproduced the
[previous guarded trace](../save_trace/README.md). With Flash selected,
the first two D2 reads returned 008C008C. At 26,051,743 the eight-byte
E1 response was 11118001 00C2001E. The guest passed the nonzero check
and at 26,052,597 took the equality branch at 80057394 to 800573B0
after the delay slot. The ordinary run continued at 8005739C.

The first 512 array transfers still requested 128 bytes each. Their
cart offset increment fell from 128 to 64 within each of four passes.
After the first 78 erase command at cycle 26,956,087 the next two
CPU reads returned 008C008C. The first page upload followed at
26,957,853. By VI 120 Flash mode had issued eight erase confirmations,
68 page uploads and 68 program commands, plus 10,120 array DMAs and
one ID DMA. The 76 word writes of zero at 08000000 appear in the
initial private summary's write counts. They are separate from the
command port at 08010000. The total of 10,189 Domain 2 transfers
compares to 513 in the ordinary run. Neither run had any RDP commands.

The extension was frozen separately at 14:23:54 UTC. At 100M the
opt-in run had reached graphics. Its first RDP command was at cycle
55,643,644 and first DP sync at 55,647,733. Increased PI activity
also increased interrupt and exception-zero counts. The empty pad
provided zero samples in every run. Successful P1 reads show that
controller requests completed. They cannot establish input playback.

The 100M and billion-cycle runs matched the shorter event prefixes
and C1 windows within each mode. At a billion cycles the ordinary C1
projection exactly matched the frozen historical panel. Both modes
reported zero stall markers. Domain 2 DMA counts stayed at 513 and
10,189 through the end. The last Flash transfer was at cycle 43,731,441.

| Cycles | Device | VI | SP | RDP commands | Syncs | P1 reads | Exception zero | Confirmed | Distinct CRCs | CRC changes |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100M | SRAM | 300 | 173 | 0 | 0 | 2 | 4,954 | 1,237 | 2 | 1 |
| 100M | Flash | 300 | 321 | 23,174 | 142 | 191 | 45,621 | 11,474 | 3 | 2 |
| 1B | SRAM | 3,180 | 2,199 | 0 | 0 | 2 | 32,358 | 8,165 | 2 | 1 |
| 1B | Flash | 3,180 | 5,020 | 4,167,419 | 2,820 | 3,071 | 98,062 | 25,517 | 11 | 11 |

The C1 CRC samples cover only the opening portion of each framebuffer.
In particular the ordinary run changed its sample once despite issuing
zero RDP commands. Keep those observations separate.

## Evidence scope

The starting checkout is based on
`0091d7af6ed1d68b3e07af519871b87e374ed70a`. Its staged
`git diff --cached --binary --full-index -- crates tools/rom_runner`
SHA-256 was `c442b8f538c58ffe00dba2a2d59400568152ba2579a015e1ac9ba411d5a371b5`.
The unchanged console digest was
`c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372`.
The observer generator and step fragment hashed to
`f69a5cae25777ce114f33cfb2b1dc0b0375eba79be66a00dba65612c4259758e`
and `14ab15490439e959f17c1bd8b7ec74d02d52496305357c3fe2bbda373a94acbe`.
The tools were Python 3.12.3 and cargo-rattle 0.1.0-preview.3+5e4eded2ac55.

| Input | SHA-256 |
|---|---|
| C1 inventory | `c144284865c824bc2853382ec22f88e16edf2d7ebb0fb52ae13333f96c71afcd` |
| NCCE ROM | `cd9113ba6ca54912c08378eef084e1bbb47f0609a8543702e1c07f89d053f908` |
| Empty pad | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

The [receipt](receipt.json) records tool, binary, generated source, raw
output and C1 projection SHA-256 values. Its source digest uses each
generated file outside target directories in Python Path order, with the
relative UTF-8 path, NUL and binary file digest. The console digest uses
`tree_digest` from replay_core.py. Recheck in the same scratch tree with

```sh
python3 -B -m tools.save_experiment.receipt "$PRIVATE/build" "$RUNNER" "$PRIVATE/initial" "$PRIVATE/extended"
```

The ordinary path in this build still emits private observer lines.
Only the stripped and validated C1 projections are comparable with
ordinary C1 logs. The extension uses the ordinary historical panel as
a regression control. No private input, generated runner or guest code
is included here.

The immediate-ready hypothesis cannot adjudicate native timing,
settle disputed status sequences, establish persistence or certify save
data. The two software references and known disagreements are in the
[protocol](protocol.md). Treat this as one bounded comparison on a
previously identified regression. No commercial score changes follow.
Any proposed release implementation would need independent hardware
adjudication for disputed behavior, new functional postconditions and
preservation proofs for command and DMA paths, reversible witness updates,
fresh dual-kernel verification, mutations and regression checks. None of
those release gates ran for this disposable build.

## Review follow-up

Each run resolves its executable strictly to an absolute path before
hashing or invocation. Candidate observations explicitly use a null
first DMA and empty CPU window when no transfer occurs. Otherwise the
window starts on the first DMA and includes up to 100,000 additional
steps through the actual horizon. Gaps, reordered events, out-of-range
cycles and extra rows invalidate the observation. The ordinary baseline
still requires the original complete witness. The extension still
requires the pinned original diagnostic pair.

The original receipt is unchanged. The checker verifies its entire file
digest, checks the reviewed versions of controls.py, replay.py and
extend.py against separate pins, and compares every original result and
remaining source hash. The reviewed host tools revalidated the original
outputs. No additional commercial measurements enter that receipt.

### Independent sector control

On 2026-12-31 at 14:32:38 UTC, before execution, a second synthetic
build froze a 19-file expectation. Program pages 127, 128, 255 and
256 with distinct repeated bytes 01, 02, 03 and 04. Arm sector 1 with
4B0000FF, then issue 78000000. Require a full-array match before setup,
while armed and after confirmation. Only pages 128 and 255 lose their
markers. Also compare the entire staging buffer, SRAM, ROM, RDRAM,
hidden plane and stdout. The separate runner passed all 19 outputs
and the original 85 controls. Ten Python tests passed, including
corruption of all four boundary markers. This build ran no commercial
images.

```sh
python3 -B -m tools.save_experiment.sectors "$PRIVATE/sector"
(cd "$PRIVATE/sector/tools/rom_runner" && cargo-rattle build --release)
SECTOR="$PRIVATE/sector/tools/rom_runner/target/release/rom_runner"
python3 -B -m tools.save_experiment.sectors "$SECTOR" "$PRIVATE/sector-results"
python3 -B -m tools.save_experiment.controls "$SECTOR" "$PRIVATE/sector-legacy"
```

| Sector artifact | SHA-256 |
|---|---|
| Generated source | `59a380fe38f77c8291f446de1947cd731e5223ac6cad1551efc07b75da07230a` |
| Synthetic runner | `69a4963e14070bd4d06a0dec57d7e1831b133e1a5e81ee37741edca95ac80f4e` |
| Expected and observed aggregate | `a1ef50afa0e3e371470ddda4b268e6765af2eb7129a988fc59a0a27cd60170b6` |
