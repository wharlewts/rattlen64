# What the load proofs cover

The original timing patch made a second call inside the aligned-load
path. Its helper promised to preserve the machine only in untimed mode.
The existing uncached LW theorem also covers timed execution. The
[repaired patch](tandem.patch) states the CPU, bus, COP0, RSP,
power configuration, TLB and cache frames for uncached recording.
No existing theorem or precondition was weakened.

A frame specifies what stays unchanged. It does not specify the
value that should be recorded. Replacing `val` by `val ^ 1` in
`record_cop2_load32` passed the frame-only proof. The executable
[load-to-zero test](tandem_checks/src/main.rt) distinguished the
mutation on both candidates. Its uncached 32-bit load produced
`0x1234567900000000` instead of `0x1234567800000000` on the
experimental COP2 bus, whether the load targeted zero or register 9.
The cached and 64-bit controls still passed.

The [lane postcondition](lane.patch) requires the selected word
at index `(phys >> 2) & 1` to equal the actual data argument in
timed uncached mode. It does not specify cached fills, the opposite
lane or the physical behavior of COP2. The two timing models have
different read service ordering and remain experimental.

## Scope and reproduction

The standard audit covers twelve console crates with no ROM,
controller input or finite hardware horizon. The kernel reports
record their exact tree digests, primitive assumptions, budgets and
module counts. Software tests use synthetic state, NTSC 4 MiB and
no controller requests, at most 64 CPU steps per load test. No
hardware conclusion follows from the proof or synthetic witness.

Use a clean checkout, Bash and the project Rattle toolchain. Run
each version in its own empty directory. For the wait-first version
apply drain.patch before lane.patch. For the frame-only control
omit lane.patch.

```bash
set -euo pipefail
work=$(mktemp -d)
git archive HEAD | tar xf - -C "$work"
cd "$work"
p=tools/timing_candidate
git apply "$p/tandem.patch"
# git apply "$p/drain.patch"
git apply "$p/lane.patch"
mkdir audit-cache replay-cache scratch
ANTT_CACHE_DIR="$work/audit-cache" python3 -B tools/verify_cleanroom/audit_proofs.py \
  --crates-root crates --output audit.json
ANTT_CACHE_DIR="$work/replay-cache" python3 -B tools/verify_cleanroom/replay_core.py \
  --out verify -j 8
python3 -B "$p/frame_panel.py" crates > panel.json
python3 -B tools/proof_mutation/mutate.py run --crates crates --mutants panel.json \
  --scratch "$work/scratch" --out results.jsonl --workers 4
python3 -B tools/proof_mutation/mutate.py score --mutants panel.json --results results.jsonl
```

The six timing edits target enqueue, MI delay, queue preservation,
VI bank selection, untimed prefetch and DP freeze. The freeze edit
removes only the freeze guard in tick_rdp. Four more perturb CPU
or COP0 state in the two load helpers. The final edit corrupts the
selected load lane. This is a targeted regression panel. The lane
defect was known when the final postcondition was written. It is
not a blind generalization estimate.

## Verified results

| Build | Modules per kernel | Standard edits rejected | Directed edits rejected |
|---|---:|---:|---:|
| [Overlap, frame only](overlap-proof.json) | 8,983 | 25/25 | 10/11 |
| [Wait first, frame only](wait-proof.json) | 8,983 | 25/25 | 10/11 |
| [Overlap with lane value](overlap-lane-proof.json) | 8,983 | 25/25 | 11/11 |
| [Wait first with lane value](wait-lane-proof.json) | 8,983 | 25/25 | 11/11 |

All 12 crates passed in each build. Both unmodified controls passed
in each directed panel. No directed edits timed out or failed to compile.
The optional lane guarantee changed none of the 336 matched runner logs
per timing variant. These 672 comparisons include the same 80 pipeline
expectation differences per variant. The [ledger](matched-jobs.csv)
uses the same log hashes before and after lane verification.

From an unpatched checkout, run
`python3 -B tools/timing_candidate/check_evidence.py` to apply the
patches to disposable source copies, compare all four tree digests
and check directed results. That command validates the archived data.
It does not rerun either proof kernel.
