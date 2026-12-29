# Device behavior and the strength of the proofs

Two questions motivated this experiment. Does a proof reject a change
that breaks a register or an interrupt? Does a platform regression
observe the wrong result when the proof misses it? These are separate
diagnostics. A passing proof only covers the stated contract.

## Same edits before and after

The seed 20261229 sample used at most ten functions per crate in each
of two strata, with and without an explicit postcondition. The
[original plan](architecture-before.json) names the source file,
statement, edit and original stratum. We checked the body and statement
position again when [relocating the sample](architecture-after.json).
The only console changes between 7f37854 and 6f62292 are specifications,
proofs and comments. Existing strata stay fixed even when a function
gains its first postcondition.

| Console | Rejected | Survived | Invalid | Timed out | Rejection rate |
|---|---:|---:|---:|---:|---:|
| [7f37854](architecture-before.jsonl) | 86 | 118 | 2 | 0 | 86/204 (42.2%) |
| [6f62292](architecture-after.jsonl) | 90 | 114 | 2 | 0 | 90/204 (44.1%) |

No invalid edit contributed to the numerator or denominator. We made
no equivalence exclusions. A survivor can be equivalent, outside the
contract or otherwise undetected. Original N64 and history controls
passed on each tree. Each proof job used a private source copy, a
fresh cache and a 900-second timeout. A change accepted by its own
crate was also proved through N64 where dependent. A failed theorem
can reflect solver limitations. These diagnostics do not extend the
[release proof](../../docs/validation/console-audit.json) or change
the [older fixed sample](release.md).

Exactly four outcomes changed. Each of the following edits now fails
a theorem in its own function. Each also changes exactly one output
in the [executable witness](architecture_witness.rt).

| ID | Observation | Original | Mutant |
|---|---|---:|---:|
| bus-E2 | Set MI mode bit 9 from zero with 0x2000 | 512 | 0 |
| vi_ai-E3 | IRQ latch after promoting a masked-zero buffer | 1 | 0 |
| n64-N1 | SI busy after starting a read and executing a NOP | 1 | 0 |
| n64-N3 | Idle PI accepts a DRAM address write | 4096 | 0 |

The witnesses use I_synthetic, an empty ROM, 4 MiB, NTSC, no input and
pipeline mode. The two DMA observations execute one store and one NOP
each. The other two call device functions directly. No hardware timing
claim follows. The SI contract preserves state on nonterminal ticks
and restores the programmed address. It does not specify every effect
of completed DMA. The mask contracts cover selected commands. The
entire mask sweep is a separate bounded test.

## Which surviving edits do the probes expose?

[Run the probe experiment](probe_survivors.py) on the original
console sources from 7f37854 using the updated host decoder. The
[image hashes](architecture-images.json) identify the 44 normal images
built with Debian MIPS GCC 12.2.0. I_boot, cold model startup, 8 MiB,
no input, neutral controller without a Pak for SI, default and pipeline,
50 million steps and 120 seconds per attempt. No mutated code was
sent to hardware. A separate control runner passed all 88 jobs.

The [per-runner results](architecture-probes.jsonl) omit successful
legs from the failure lists. Among 118 original survivors, 17 produced
a validated wrong word, seven produced only incomplete sessions and
94 passed all 88 probes. The 10,384 mutated runs yielded 85 wrong
observations and 616 incomplete sessions. The latter include missing
sessions, invalid headers and CRC failures. No verdict about the guest
word is inferred from an invalid session.

The first decoder treated 83 valid early failures as truncated blocks.
After checking the complete prefix, nonce, CRC and expected word, the
revised decoder identifies those 83 failures by case and index. The
set of failing image and mode pairs stayed the same. For example, the
SI countdown inversion produced 4096 instead of zero at 1521.4 in
pipeline mode. The four focused witnesses remain useful because the
normal regression images did not expose every one of those changes.

## Reproduce the offline checks

From the repository root run the following commands. The first two
require only Python. The last one needs cargo-rattle.

```sh
t=tools/proof_mutation
python3 -B -m unittest discover -s "$t"
python3 -B "$t/mutate.py" score --mutants "$t/architecture-after.json" --results "$t/architecture-after.jsonl"
python3 -B "$t/architecture_witness.py"
```

For the original panel use a separate archive of 7f37854 and substitute
its crates directory for the original path in the commands below.
Use a new scratch directory and a new result file per tree and plan.

```sh
python3 -B "$t/replay_sample.py" "$original/crates" crates --plan "$t/architecture-before.json" > "$scratch/relocated.json"
cmp "$scratch/relocated.json" "$t/architecture-after.json"
python3 -B "$t/mutate.py" run --crates crates --mutants "$scratch/relocated.json" --scratch "$scratch" --out "$scratch/observed.jsonl" --workers 8
```

## Held-out operators in the changed functions

After the contract edits, the [generator](architecture_controls.py)
selected all remaining operator candidates in the nine targeted
functions, excluding every line used by the first sample. This left 64
edits across seven functions. The two register methods named write
contributed no additional candidates. The same functions occur in both
experiments. The new edits test generalization to other lines within
those functions. They cannot estimate coverage across the console.

| Function | Earlier rejections | Current rejections |
|---|---:|---:|
| MI write_mode | 1/8 | 4/8 |
| MI write_mask | 18/18 | 18/18 |
| pi_write_blocked | 0/5 | 5/5 |
| tick_si | 0/5 | 5/5 |
| ai_drain_active_slot | 1/16 | 9/16 |
| enqueue | 8/8 | 8/8 |
| step_ai | 1/4 | 2/4 |
| **Total** | **29/64 (45.3%)** | **51/64 (79.7%)** |

See the [earlier plan](held-before.json), [earlier jobs](held-before.jsonl),
[current plan](held-after.json) and [current jobs](held-after.jsonl).
There were zero invalid edits, timeouts or lost rejections. No result
from this second panel was used to adjust the tested contracts.

The [native observations](held-witness.json) cover all 13 survivors.
Twelve changed at least one observed field. In held-050, consuming
one four-byte sample from an eight-byte buffer left 12 bytes instead
of four. In held-006, the mode write produced 16 instead of 256.
Held-041 changed an address update immediately before reassignment.
It produced no difference in these observations. No equivalence claim
is made. Keep all 13 survivors in the denominator.

The [witness](held_witness.rt) uses I_synthetic, empty ROM, NTSC 4 MiB,
no input, three MI register writes and two independent AI advances
of one and two sample periods. It uses no CPU instructions and no
hardware timing assumptions. Run `python3 -B tools/proof_mutation/held_witness.py`
with cargo-rattle to regenerate the deltas. The output is a bounded
model comparison, separate from the proofs.

## Repeating the model comparison across builds

The workstation and builder used Ubuntu MIPS GCC 12.4.0 and Debian
MIPS GCC 12.2.0 respectively. The 44 normal image hashes differed.
The 44 silent hashes matched. Only the normal images enter this
diagnostic. Run the following from an archive of 7f37854 with
`tests/hw_probes/run.py` and `tools/proof_mutation/probe_survivors.py`
from 6f62292. Supply the absolute path to the mutation evidence as
`$evidence`. The output filename must be new.

```sh
make -C tests/hw_probes -j6 all
python3 -B tools/proof_mutation/probe_survivors.py "$evidence/architecture-before.json" "$evidence/architecture-before.jsonl" observed.jsonl --workers 6
```

The [second run](architecture-published.jsonl) used the exact hashes
from the [published regression](../../docs/validation/architecture-model.csv).
Each pass executed 10,472 model jobs including 88 unmodified controls.
Every failure classification, profile, case and index agreed. Runner
binaries were rebuilt independently and their hashes differ. Four
observed values changed, all for vr4300-N4, which inverts the COP1
enable test. In both timing modes the failed FCR0 controls returned
0x80002209 versus 0x80002219 at 1084.0 and 0x80002ec9 versus
0x80002ed9 at 1087.0. The expected value was always 0x0a00.

The [fixed-runner check](architecture-cop1.json) repeated those four
combinations three times on each image build with the same mutated
runner. All 24 values followed their respective image. This isolates
image sensitivity of the incorrect words. It does not identify the
underlying data source or imply any change to hardware COP1 behavior.

## Does intermediate logging affect detection?

Adding `--silent` to the experiment gives a [third run](architecture-silent.jsonl)
with final-only reporting. All 10,472 outcomes matched the normal
published images at the level of failure class, profile, first failing
case and index. Of 85 wrong words, six had different observed values.
The COP1 edit returned 32 for both FCR0 controls in both modes.
For vi_ai-E9 the VI accumulator subtracted the elapsed cycles.
Case 1284.2 changed from 286 to 110 in default mode and from 520 to
120 in pipeline mode. Its expected value is 64.

The [fixed-runner repeats](architecture-observer.json) used a single
runner per edit and eight model nonces per image and mode. All 128
observations reproduced their respective values, including the
unchanged line control. This describes intentionally altered software.
It gives no hardware explanation for the IP2 logging split.

## Final contract revision

The [final survivor replay](architecture-final.jsonl) used the
6f62292 console tree, the current normal images and the 114 survivors
from the revised proof sample. One original runner and 114 edited
runners each executed 88 model jobs, for 10,120 attempts. All failure
lists and observed mismatch values matched the corresponding runners
in the earlier published-image experiment. Twenty-two surviving edits
failed at least one model job, while 92 had no detected failures.
The 82 wrong words and 528 incomplete sessions remain distinct. This
checks consistency for the tested observations and inputs only.
