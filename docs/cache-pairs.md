# Cache contract regression checks

The [paired results](validation/cache-pairs.csv) compare the earlier
console at `eddb5f65ad4388acdd1f2ada20dd9c8717bdd460` with the resident
contracts at `c5199b6a104c061334765f5109967e7ec320b498` and two
successive cache candidates. The complete `crates/` digests computed by
`tools/verify_cleanroom/replay_core.py` were as follows.

| Candidate | Console tree SHA-256 |
|---|---|
| Miss and writeback | `b7091d83e9e92bf9c1d8bf32ff72cd24047de520abc441b2824719cc461c0323` |
| Extended access contracts | `9fcaac68ff6568dd82d55e98c3ef339b41810800b26960c0f75fbe2aa208d496` |

All four runs used the native
cargo-rattle 0.1.0-preview.3 toolchain at `5e4eded2ac55`. Each comparison
is between corresponding runs in the same mode.

| Console | rom_runner SHA-256 | nemu64_runner SHA-256 |
|---|---|---|
| Earlier | `bae8e1965e0960280d0e5318ed75276deeb6f13aa6c3a62b4e526578bf832cf3` | `72b8fdc3207dc5895182123c7ab65bac1f4810bf22d2c82a948c5937a9663f64` |
| Resident | `9c5383c81064d6deaf9f7881cd4cd66cbe4eb2fe4816fe3a1057714841e425d3` | `1938aaeed1d5c6d2a9ce9c24205f54d29127209e165a13f26af9379f3b70f202` |
| Miss and writeback | `5ce5a808ec3caccaefa9e42d0f83cc1821c0b74f6e7c45cb24b8f4eaa75c0e2c` | `da6f805a3e2efcb9320137e4a7ba290bb3e6d73da792deb7a2b4dbfb64419033` |
| Extended access contracts | `aa4c46dd4107348bde1d031884142bd404fd36f7a6197abcc5f21ff48d1d7b5f` | `f5342ec948ff52eb659aceb85bac56663b526319bd5eb34039653949df9a367e` |

* [External suite](validation/external.csv) uses each image's
  `default_limit` or `pipeline_limit` as the step horizon. Each mode
  has 249 stdout comparisons and 242 frame comparisons. The same nine
  guest failures remain in each mode.
* [Historical runner pairs](validation/runner-pairs.csv) use `step_budget`
  and the default raw framebuffer. RDRAMTest uses 20 million steps here.
  All 242 stdout and frame digests matched, including 13 images stopping
  at their step limits.
* [System tests](validation/systemtest.csv) use `limit` for each of
  16 pipelined images. There are 29 existing guest assertion failures in
  eight images. All logs matched, including those failures.
* [Timer grid](validation/timer-boundary.csv) covers offsets 2 through
  27, each in three layouts with a five-million-step limit. Six runs
  reached the limit at offsets 2 and 3. They remain unresolved at that
  horizon. The other 72 passed the guest check.

All 834 paired cases agreed on the compared fields. These are bounded
software observations assuming the compiler, runner and reference inputs.
Each I_boot case is cold NTSC IPL3, 8 MiB with no controller input.
Each I_synthetic case starts at the header PC in NTSC 8 MiB post-IPL3
state with neutral input. Timing remains UNPINNED. No hardware result
or new proof axiom is inferred. Some inventories reuse images.

The CSV lists the sum of the individual limits, including runs that
halt early. The timer budget column pertains only to the grid. The
shared digest covers compact JSON of the sorted tuples of case name,
image SHA-256, step limit, status, stdout SHA-256 and framebuffer SHA-256
or empty string. System tests use the combined log, and the grid uses
the decoded log re-encoded as UTF-8. Runner pair status means the
historical pins matched. A matching digest preserves existing failures.

## Reproduce

Build each source tree from a fresh copy. Use the updated host scripts
for all comparisons so the earlier executable also records raw output
hashes. Supply absolute paths to the runner tree, a new results directory,
the staged external manifest, the pinned system-test ROM directory and
the [boundary image](timer-boundary.md).

```sh
(cd "$TREE/tools/rom_runner" && cargo-rattle build --release)
(cd "$TREE/tools/nemu64_runner" && cargo-rattle build --release)
rom="$TREE/tools/rom_runner/target/release/rom_runner"
nemu="$TREE/tools/nemu64_runner/target/release/nemu64_runner"
suite=tools/external_suites
mkdir -p "$OUT/matrix"
python3 "$suite/verify_runner_pairs.py" --runner "$rom" --manifest "$MANIFEST" \
  --out "$OUT/pairs" --workers 4
for mode in default pipeline; do
  flag=
  if [ "$mode" = pipeline ]; then flag=--pipeline; fi
  python3 "$suite/run_external_suites.py" --suite all --manifest "$MANIFEST" \
    --rom-runner "$rom" --nemu-runner "$nemu" --workers 4 --timeout 500 $flag \
    --require-inventory docs/validation/external.csv --json-out "$OUT/$mode.json"
done
for group in quick historical controls experimental triangle-controls quirks combined; do
  python3 "$suite/systemtest_matrix.py" --roms "$SYSTEMTEST_ROMS" --runner "$nemu" \
    --group "$group" --out "$OUT/matrix/$group"
done
python3 "$suite/timer_grid.py" --runner "$nemu" --rom "$BOUNDARY" --workers 4 \
  --first 2 --last 27 --steps 5000000 --out "$OUT/matrix/grid"
```

Keep each exit status. The two external suite commands, historical,
experimental, triangle-controls and timer grid return 1 for the recorded
guest failures or budget stops. The remaining commands return 0. Check
each comparison with the earlier runner as BEFORE and the later runner
as AFTER. The checker rejects missing evidence and changes in the
compared outcomes. It cannot attest provenance or independent execution.

```sh
python3 tools/external_suites/cache_pairs.py "$BEFORE" "$AFTER" > paired.csv
cmp paired.csv docs/validation/cache-pairs.csv
```

## Release with 18 LW and SW step cases

The frozen console tree
`57bacfa8b2041a0f3c5e16bab39414250b1448277d760404180ee6bec7fb5914`
was built with the same Rattle kit using `--release --offline -j 1`.
The resulting SHA-256 values were
`155bfc03496d2f7ebe54d21f46938d84b62403ec7022123bff174ecd98ca53b9`
for `rom_runner` and
`92c67ff729a99b87142ad85a058fc552552eff22e3995c6dfed5138da2b24a8d`
for `nemu64_runner`.

The earlier executables pinned above were run again alongside the release
using one relocated manifest. All 249 external image hashes matched,
including six systembench images rebuilt with
[`build_systembench.py`](../tools/external_suites/build_systembench.py).
Both comparison orders reproduced the [same CSV](validation/cache-pairs.csv)
byte for byte (SHA-256
`e56c3fd94d83308684d4381e125211aa07c4cba2848c7d7350c72f9e8eb2f3ff`).
All 834 case comparisons and 726 frame hashes agreed. The same guest
failures and six unresolved timer stops remain under the limits above.

## Executable source check

The existing executable-subset filter leaves the same 63 console source
files after removing full-line comments and normalizing a line break
before an opening brace. The extended candidate adds four comment lines
to `cache/src/dcache.rt` alongside the contract edits. This is
a source comparison, separate from the byte comparisons and proof
replays.

Across all five trees the shared digest is
`5b7e39aeef92d536f7a48f4b388b07bc80eef35b59963908d25f630e3a608b24`.
This check also normalizes indentation before the opening brace of
methods and handles nested translation contracts. The original check
on the first four trees normalized only unindented braces and gave
`48254f1ac4b046b5b1583a9548d30a565e0d2da3761733a6397e48302aef15ed`.
The four [differential harness](mask-streams.md) input crates also
matched before filtering on those four trees. The mask comparisons were
retained from the resident run, including the unresolved COP1 oracle differences.

## Thirty-case replay

The same [834-case inventory](validation/cache-pairs.csv) was repeated on
`62de27f` and console digest
`505dd83c4e05928aa02c1132e4817c12b3a91980f6a2c266b96876dd7b1e50de`.
All 249 external image hashes matched after rebuilding six systembench
inputs. Both comparison orders reproduced the earlier CSV byte for byte,
including 726 framebuffer hashes. The domains, per-case horizons and
assumptions above apply unchanged.

| Tree | rom_runner SHA-256 | nemu64_runner SHA-256 |
|---|---|---|
| 62de27f | `dbf36cb612672b04104cf2210f3174a3c4ed364a738d570ccc357639b1a22c54` | `2f0c316c94e5ddb6e0a94e411c59d754ed3cbeabb95ea849980daec12441f751` |
| 505dd83c | `605f25437e8945205eac334c6a526ef77ca7330345912f510d8c1bb153bed573` | `6f0cb53e56f00da0a8da0bb7a2ec35c6ed2c7495eea14e686dd7dad20e274680` |

Each mode still has nine external guest failures. The system tests retain
29 failing assertions out of 27,292 across eight images. Thirteen
historical budget stops and six timer-grid stops remain unresolved.
