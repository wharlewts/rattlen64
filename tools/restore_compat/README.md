# Offline trueN64 checkpoint preflight

This experiment calls the generated `N64::restore_from` directly. In the
examined trueN64 archive the only occurrences are the generator and the
generated definition. `Console::load_state` decodes a fresh N64 via bincode.
The result establishes no impact on an application, replay or release gate.

## Reproduce

Use an unpacked local Git archive of trueN64
`144697b830358e4594532036b0e49dca9452e10d` with its original
`core/PIN.json`, including dotfiles and without a Git directory. Set
`TRUE_ARCHIVE` to that directory and `SCRATCH` to a private directory
outside both inputs. Use stable Rust with the locked dependencies already
cached. Each output directory must be absent.

```sh
python3 -B -m unittest discover -s tools/restore_compat
python3 -B tools/restore_compat/check.py --archive "$TRUE_ARCHIVE" \
  --out "$SCRATCH/experiment" --try-fix > "$SCRATCH/experiment.log"
```

Omit `--try-fix` to stop after the original pin and unmodified candidate.
This mode returns 1 with a reproduction message on the known mismatch.
With the flag, the script first requires the same failure signature and
then expects exact restoration in a third, disposable build. A traceback
indicates a failed precondition or unexpected result. For independent
negative controls, each of these commands must fail at the hidden buffer
assertion.

```sh
"$SCRATCH/experiment/candidate/target/debug/examples/restore_probe" exact
"$SCRATCH/experiment/adapted/target/debug/examples/restore_probe" stale
```

## Inputs and limits

The pin is commit `7ca736c4ac395fd6f3030fe0aea5ac8a399ded92`. The default
candidate is local Git **tree** `c3da77ff40daea70402345b7e8dc4c5a4e5a344e`.
If unavailable, pass `--candidate` with a full local tree or commit ID.
All Rattle paths and contents under `crates/` must still match the recorded
manifest. The ID enters the state header via the pin digest, so a new ID
changes the snapshot hashes.

Each build runs `scripts/sync_core.py` with a fresh adjacent Git repository
that reads this repository's object store. The checker verifies the 63 or
64 Rattle files and all 61 or 62 synchronized hashes independently.
The generator excludes `crates/bits/tests/softfloat_selftest.rt` and
`crates/loader_protocol/src/lib.rt`. Manifest hashes use SHA-256 over
Python's UTF-8 `json.dumps(path_to_sha256, sort_keys=True)` with paths
relative to each repository root. Existing generated crates are ignored.
The flag adds one unconditional hidden buffer copy before SRAM restoration
in the private generator. Exactly that line must appear in the generated
N64 library. All other candidate file bytes, including the pin, must
remain identical.

The probe powers on empty input, runs zero guest steps and checks matching
4 and 8 MiB configurations. Each full and differential restore runs with
both dirty and identical visible RDRAM. The candidate destination starts
with every two-bit hidden value inverted. The test compares the entire
buffer and serialized state, plus SRAM, visible RDRAM, the DPC TMEM counter,
texture RAM, tiles, tile sizes, primitive LOD fraction, minimum level,
both key fields and conversion coefficients. A modified pin digest must
fail to load. The test excludes cross-version migration, performance,
host audio, cartridge retention, physical rendering and consumer parity.

## Local result on 2026-12-31

With the default tree, Cargo 1.101.0 and rustc 1.101.0, the run from
15:33:57 to 15:34:50 UTC reproduced stale hidden bytes in all eight
candidate restores. The other seeded fields matched. The disposable
adaptation matched the complete serialized snapshot in all eight cases.
The pin control passed and all three builds passed both bincode round trips.
Both inverted expectations failed with `hidden buffer mismatch`.
These binary SHA-256 values identify this run only.

| Build | Probe binary SHA-256 |
| --- | --- |
| Original pin | `dd71f3539434b7bcd2fa3c32d5f5b96108cebfdf4650d16fb639eaef08fcf07f` |
| Candidate | `41146e1be2be124bd4572ecf6b173b0a830fa9569f97e4a619684623b61bec17` |
| Disposable adaptation | `23812bc188c27addb1410eed9ec1e9e05ca84df07ed6a3db2c1cbe73273cc417` |

The probe source SHA-256 was
`76f0ca5582ad6217f66b9ae459ff31ea51f7c95571e6cde987fabc4b1df13585`.
Both candidate builds kept the same PIN.json SHA-256
`5c73e9cd5042b8d2114347c39a59b0ab22d6be130ed85a9e7f8ca18787e43910`.
