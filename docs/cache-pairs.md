# Cache contract regression checks

The [paired results](validation/cache-pairs.csv) compare the earlier
console at `eddb5f65ad4388acdd1f2ada20dd9c8717bdd460` with the resident
contracts at `c5199b6a104c061334765f5109967e7ec320b498` and with the
writeback and miss contracts. The latter tree had SHA-256
`6cc5d7ae051a32d64ed962a5aef91c74b6da651470ef3f7ae0496c2f7ad56c6f`
for `crates/cache/src/dcache.rt`. All three runs used the native
cargo-rattle 0.1.0-preview.3 toolchain at `5e4eded2ac55`. Each comparison
is between corresponding runs in the same mode.

| Console | rom_runner SHA-256 | nemu64_runner SHA-256 |
|---|---|---|
| Earlier | `bae8e1965e0960280d0e5318ed75276deeb6f13aa6c3a62b4e526578bf832cf3` | `72b8fdc3207dc5895182123c7ab65bac1f4810bf22d2c82a948c5937a9663f64` |
| Resident | `9c5383c81064d6deaf9f7881cd4cd66cbe4eb2fe4816fe3a1057714841e425d3` | `1938aaeed1d5c6d2a9ce9c24205f54d29127209e165a13f26af9379f3b70f202` |
| Miss and writeback | `5ce5a808ec3caccaefa9e42d0f83cc1821c0b74f6e7c45cb24b8f4eaa75c0e2c` | `da6f805a3e2efcb9320137e4a7ba290bb3e6d73da792deb7a2b4dbfb64419033` |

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

## Executable source check

The existing executable-subset filter leaves the same 63 console source
files after normalizing a line break before an opening brace. This is
a source comparison, separate from the byte comparisons and proof
replays.

The observed shared SHA-256 was
`2a7e679939b9ff76051b57a7bd1b742961d491ae67b9230a2e3ff6e53f7cea91`.
The four [differential harness](mask-streams.md) input crates also
matched before filtering. The mask comparisons were retained from the
resident run, including the unresolved COP1 oracle differences.
