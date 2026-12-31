# RDP oracle with independent hidden memory

## Frozen inputs

On 2026-12-31 at 13:09:02 UTC the [inventory](../../tools/renderer_diff/upstream-inventory.json)
fixed 235 RDP suite names, 24 VI suite names and 445 RDP case IDs before scoring.
Its SHA-256 is `fca66470937d903d8806bd2cb70460d63663e382549d931ac404c96f23139b3b`.
Both ordered listings match the pinned generators. VI outputs remain untested here.

The RDP cases include the original 72 expanded cases, 20 fill cases, the first
12 trials from each of 12 texture load suites and iteration zero from the
other 209 suites. Each draw runs as a fresh process with `--range i i`.
Each load suite runs once and exports trials 0 through 11. These are samples
of every suite. Other iterations remain unmeasured.

* ParaLLEl-RDP revision `1cecd042b2619bc505c12bfdc713808386f2b54d`
* Angrylion revision `31bdb1f0a79dd726017a38432540c6b5db0fa117`
* [Seven SHA-256 values per case](../../tools/renderer_diff/upstream-hidden.json)
  with file digest `8b5eaadaa2d8ebb1cea39e2ebf54907cd4dc8a526e70edd188436140ffef778b`

The exporter checks both command streams and compares the full contents of
both renderers before and after execution. It writes one copy of each agreed
buffer. The command stream and 4 MiB RDRAM are in big-endian byte order.
The 4 KiB TMEM retains raw little-endian host words to match the archive.
Replay converts each TMEM byte index with XOR 3. Hidden RAM uses 2 MiB of
bytes in physical halfword order, one value from 0 through 3 per halfword.

Angrylion exposes enough hidden capacity for 8 MiB RDRAM. The generator
allocates ParaLLEl storage for 4 MiB RDRAM. The scratch instrumentation
bounds the GPU stores by the allocated extent while consuming the original
number of random values. Transfer suites explicitly clear both renderers
before their upstream source pattern and TMEM setup. The raw load commands
omit SyncFull. The comparator appends it for submission and hashes that stream
separately.

## Reproduction

Use a clean recursive checkout and a prebuilt Ninja tree for the pinned
[upstream tools](parallel-rdp-conformance.md). Supply the VI executable,
the original compressed 72-case archive and a fresh output directory.
Keep the build logs, case files and caches in private scratch storage.

```sh
tools=tools/renderer_diff
python3 -B "$tools/hidden_capture.py" "$UPSTREAM" "$BUILD" "$VI" "$ARCHIVE" "$OUT" --jobs 4
python3 -B "$tools/hidden_oracle.py" "$OUT/cases" "$ARCHIVE"
python3 -B -m unittest discover -s "$tools"
```

Keep the complete output tree. Intake requires the sibling `receipt.json`
for all 313 requests and checks every log hash against its successful
request, including the shared log for each group of 12 texture loads.
Candidate reports include the receipt digest. Repeat a receipt comparison
against the same export directory since independently generated logs can
differ in timing.

The second capture ran from 13:16:06 through 13:20:35 UTC. All 313 generator
processes returned success. The exporter binary SHA-256 was
`3f837b59fe803f28554876646c3cfe0f2a69bf6b102481912746b8a1bd510e77`.
The private receipt SHA-256 was
`a06cde07eab9e12ae96cb112e31b04bd7f8925267313f202b06aa49f3bfbf9bb`.
Scratch paths embedded by the compiler affect the binary digest. The
two exports matched all 445 case identities and memory hashes, including
all prior 72 expanded, 20 fill and 84 transfer comparisons. No oracle
conflicts were observed. These are software comparisons.

34 captures started with nonzero hidden data and 290 changed hidden memory.
Twelve captures left all three memories unchanged. They remain in the
inventory as preservation checks. The `coverage-save-image-read-0` case
preserves 1,573,273 nonzero hidden bytes. The one-cycle and two-cycle
RGBA5551 fog blender cases change 8,322 and 18,020 hidden bytes.
A disposable exporter with a one-bit fault at the last GPU hidden byte
rejected the first combiner fixture before command export.

## Historical diagnostic

Run this command on the source snapshot for the archived sampling runner.

```sh
python3 -B "$tools/hidden_baseline.py" "$BASELINE" "$OUT/cases" "$OUT/visible.json"
```

The historical default runner SHA-256 was
`c437f9b04ac1c83b42a21733e5ed376276994826a006642efbdebe778759febd`
with crates SHA-256
`306be4642b5647d337148a570e97550b321fda499a0d029d019d7ff90cb25c7c`.
The report SHA-256 was
`1d607cd75c383f17296bf643b9e0c807b5d3810068c54afa9e44228955861fa0`.
All 445 hidden comparisons were unsupported. The 942,144-byte and
188,480-byte many-primitive streams exceeded the legacy XBUS limit.

| RDP family | Visible RDRAM and TMEM exact | Different | Unsupported |
|---|---:|---:|---:|
| Fill | 22 | 0 | 0 |
| Copy | 27 | 14 | 0 |
| Texture rectangles | 16 | 0 | 0 |
| Rasterization | 0 | 3 | 2 |
| Interpolation | 10 | 91 | 0 |
| Combiner including alpha tests | 0 | 18 | 0 |
| Blender | 0 | 10 | 0 |
| Coverage | 0 | 8 | 0 |
| Color on coverage | 0 | 1 | 0 |
| Depth | 0 | 8 | 0 |
| Texture loads | 88 | 56 | 0 |
| Texture conversion | 14 | 57 | 0 |
| **Total** | **177** | **266** | **2** |

## Candidate comparison

Supply a runner, its matching frozen source tree and the independently
recorded source and binary digests. Use a new report path on each run.
Add `--check "$PRIOR_REPORT"` to compare every receipt field on repeat.

```sh
python3 -B "$tools/hidden_score.py" "$RUNNER" "$OUT/cases" "$OUT/candidate.json" \
  --source-root "$SNAPSHOT" --core-sha256 "$CORE_SHA" --runner-sha256 "$RUNNER_SHA"
```

The scorer requires sync-only preservation of three independent seeds,
detection of a single hidden bit at the last halfword, rejection of six
invalid hidden inputs and complete DP reports. For long streams it checks
every cumulative XBUS batch against independently decoded command boundaries.
It returns a failing exit code on a blocked control, missing input, timeout,
invalid submission, mismatch or changed receipt. Failed controls block
all 445 rows before any draws. A missing or different `--check` receipt
prevents report publication. The report retains distinct
expanded and full inventory totals. Release decisions require a separate
candidate receipt and the other release gates.
