# Interrupt visibility and device behavior on a warm N64

The first finding is a limit on prediction. Elapsed time explains more
than a rule that requires a device read. A fixed instruction gap still
fails at a boundary on the same console. **IP2 timing remains UNPINNED.**
The console changes in f1aa5ed and 4a48595 address register behavior
and audio submissions. They introduce no fitted interrupt delay.

## Scope and replay

The run began on 29 December 2026 UTC. Public main was pinned at
659c23a at 07:30 UTC. The [plan](../../goals.md) retained all 22
original model pairs. At 4a48595 the DGX builder ran 44 emulator pairs
and 30 physical-image pairs in both default and pipeline modes. The
[model inventory](architecture-model.csv) records 148 image hashes,
step counts and big-endian word hashes. All 296 model runs passed,
including 3,819 checks per logging variant and mode in the fixed suite.
The 30 additional pairs use the physical boot path. The emulator stub
is never sent to the console.

Physical observations cover one 8 MiB Expansion Pak console, warm
I_boot, no controller input, original probes only. A capture uses a
fresh nonce, increasing sequence numbers, a pre-run manifest, a final
telemetry block and a separate video check. Each block has three normal
and three silent captures. The run order is preserved. Model limits
are 50 million steps and 120 seconds per image. The hardware horizon
is one bounded probe per reset, through its final record. There is no
cycle correspondence assumption. No cold hardware result or additional
proof axiom is inferred.

The [first measurements](architecture-initial.json) and
[repeat measurements](architecture-repeat.json) record SHA-256 for
both images, capture commit and dirty-diff hash, frame size, measurement
digest, unresolved count and every varying field. Count one unresolved
word for each difference from that run's own prediction. A varying
field stays open even when a particular sample matches. Do not sum
repeated discrepancies as independent bugs. Apply original_predictions
to the current model table before applying the measurement differences.
This keeps the original failed predictions recoverable after a fix.
Only reduced observations are public.

From the repository root, replay the evidence without any ROMs.

```sh
p=tests/hw_probes
v=docs/validation
python3 -B -m unittest discover -s "$p" -p test_campaign.py
python3 -B "$p/post_study.py" "$v/architecture-initial.json" --frozen "$v/architecture-freeze.json"
```

## Interrupt visibility

The [resident prediction](ip2-post-predictions.md) uses six discovery
runs to freeze the first observed transition. The
[frozen table](architecture-freeze.json) gives gap 11 for MI and gap
18 for SP. The initial discovery did not sample gap 17. These are
instruction spacings in specific programs. CPU exception acceptance
is a separate question from the value read by MFC0.

In the first six fixed-address sled runs the prediction matched all
24 held-out words per run. Among 96 shared controls it missed 1, 2,
2, 1, 2 and 2 words respectively. Every miss was at gap 18, in
1852.2 or 1852.3. The discovery program itself subsequently varied.
The frozen table remains unchanged.

In the [ordering test](ip2-order-predictions.md) the elapsed-time
candidate matched 36 controls and 84 held-out observations in each
of six runs. The read-based alternative missed ten held-out words per
run. The current console model missed 20 words per run. The controls
distinguish those two candidates within the measured sequences.
They do not identify a universal store buffer or interrupt latency.
See the [source review](architecture-sources.md) for why the distinction
matters.

## Three register and queue corrections

* **MI.** A simultaneous set and clear preserves the prior mask bit.
  The original set rule missed 22 words per run. The revised rule
  matched all 117 conflict records and all 128 mask summary records
  per run. The latter sweep covers 64 starting masks and 4,096 paired
  commands each with CPU IE disabled. It tests register readback.
  Simultaneous SP source commands also preserved their prior level.
* **SI.** Readback cleared the low two address bits. Keeping all bits
  missed 60 alignment observations, and clearing three missed 40.
  The revised rule matched the address observations, including all
  102 readbacks per run in the independent full-word panel. Eight
  status discrepancies per run remain in each of the two panels.
  Bit 3 was already set. Its cause, power-on value and DMA address
  alignment cannot be inferred from these register writes.
* **AI.** Changing the address while the queue was full redirected the
  pending audio. A length that masks to zero can still raise an IRQ
  when idle or occupy the pending slot behind one buffer. The four
  original register differences in the latch panel disappeared.
  Short nonzero lengths still differed in 2–4 words per enabled run
  and 16–18 words per paused run. The first length read can observe
  progress. Timing and zero-length sample output remain open.

The [audio results](architecture-audio.json) record the PCM digest and
per-channel decisions. Each triple gives the onset in 2 ms windows,
frequency in Hz and winning share of candidate energy in thousandths.
The first strict decoder rejected all six calibration recordings.
The replacement [classifier](../../tests/hw_probes/audio_bands.py) was
calibrated on the unblinded four-tone sequence before decoding the
shuffled trials. Nine of twelve blind recordings gave 2, 1, 1, 1, 2, 2
kHz on both channels. The other three failed on marker strength,
recording extent or payload ambiguity. They remain unresolved. In the
separate latch panel, scoring individual trials produced 1, 2, 2, 1 kHz
for the first four trials on both channels in twelve recordings. The
last two trials had short or ambiguous payloads. No candidate address
is assigned to them. One earlier transport failure during the silent
latch collection was excluded and replaced with a fresh nonce.

## Active video and clean cache conflicts

The [prespecified study](../../tests/hw_probes/vibank.md) held the
processor addresses fixed while moving the active display buffer.
The second configuration changed both start half-line and display
origin offset. Each had six hardware runs and twelve model runs.
The [measurements](architecture-vi.json) include all 124 diagnostic
fields per image separately from the fixed regression count.

| Configuration | Hardware bounds | Pipeline bounds | Varying hardware fields |
|---|---:|---:|---:|
| Half-line 80, original origins | +3,191 to +3,249 | −60 to +60 | 16 |
| Half-line 256, origins +0x10000 | +3,201 to +3,268 | −60 to +60 | 16 |

Values are differences in Count over 2,048 iterations, presumed same
bank minus different bank. Each range encloses the separate forward
and reverse bounds for both processor placements and both logging
variants. Every hardware lower bound exceeded the preregistered
+1,024 cutoff. All hot hardware totals were 18,432 and all guard
checks passed. The default runner supplies a fixed-step control only.
Both hardware audits returned nonzero on drift. All eight contrasts
per configuration remain unexplained by pipeline mode. Row service,
arbitration, refresh and phase are still confounded. No per-miss timing
constant follows from dividing these totals by the iteration count.

## Time-separated repetitions

The initial 234 warm captures, 12 video captures and 24 captures at
08:30 UTC used 270 distinct nonces. Visit 1 repeated phase, cross,
post and sled in that order. The phase pair had 39 differences in
each run. Cross varied at three fields including a previously unseen
value at 1405.6. At gap 18 the post pair differed at both 1817.2 and
1817.3 in all three normal runs and matched the frozen prediction in
all three silent runs. This observation motivated the
[spaced predictions](ip2-spaced-predictions.md). It cannot establish
that logging caused the split.

Visit 2 at 09:30 UTC reversed the groups and started each pair silent.
Of the 12 gap-18 observations the frozen rule missed eight, logging and
position each missed six, and always inverting both fields missed four.
Two runs split the directions. All four exact predictions failed.
The first silent sled run also missed case 1853.2 at gap 19. This is
the first held-out miss in 18 sled runs, or one of 432 held-out samples.
The other 431 matched. No context bits changed in the failing sample.
Phase varied at 1344.4, and 1345.6 and 1345.7 remained unchanged within
these visits. Earlier drift keeps those two fields open.

Run the comparison from the repository root with
`python3 -B tests/hw_probes/spaced.py docs/validation`.
Visit 2 adds 24 valid warm captures for a total of 294 including VI.
At 10:30 and again at 10:36 UTC the phase image produced no telemetry.
A separate self-test also failed before its first record. The video
capture changed to 720×576 and displayed `ELF HEADER NOT FOUND` in
all three attempts. These are invalid attempts, excluded from the
warm totals. The cause is undetermined. Collection stopped pending
a power cycle and fresh qualification.

## Other controls and unresolved cases

The initial [IP2 comparison](../../tests/hw_probes/ip2_predictions.py)
uses H0 for immediate visibility. H1 retains the previous level for
short gaps unless an invalidated instruction line lies in the selected
fetch window. Each cell below reports mismatched early reads in a
single run or the minimum and maximum across that block's six runs.
The JSON retains every observation and its logging variant.

| Panel | H0 misses | H1 misses | Varying fields |
|---|---:|---:|---:|
| SP | 1 | 0 | 0 |
| IP | 4 | 0 | 0 |
| Gap | 42 | 0 | 0 |
| Fine | 33 | 2 | 0 |
| Phase, normal first | 39 | 9 | 0 |
| Phase, silent first | 39–40 | 8–9 | 1 |
| Cross | 69–71 | 17–19 | 7 |
| Edges | 28 | 4 | 0 |
| Predict | 36–38 | 2–4 | 4 |
| Offsets | 57–60 | 7–10 | 5 |

The offset panel uses its [own scorer](../../tests/hw_probes/offsets.py).
The four stable edge misses are SP transitions at gaps 12 and 16.
Hardware and the control fields agree outside IP2 for these scored
comparisons. Neither a universal gap nor an address-specific adjustment
is justified by the results. Cases 1345.6 and 1345.7 remain excluded
from stable claims because of the [previous drift](platform-followup.md).

For SI, the initial retained-state profile had 24 differences per run.
The model with an accessory present accounted for two. Assuming status
bit 3 was already set accounted for 22. Assuming both accounted for all
24. The entry sample follows boot code and precedes the first payload
DMA. Acknowledging with zero and eight both left the bit set. This
narrows the earliest observation, without establishing its cause.
The [address-marker experiment](../../tests/hw_probes/marker_study.py)
ran six DMA profiles, six idle profiles and then six alternating DMA
and idle pairs. The first had no predecessor. All 23 subsequent entry
reads matched the preceding marker. Status bit 3 remained set. This
is warm retention evidence only.

The simultaneous-source and nested EXL panels matched all 123 and 124
records respectively on every run. In contrast, the active DP flush
panel had 12 repeatable differences per run. Activity bracketed the
flush write, the latch was visible and recovery checks passed. The
model executes the list immediately. Its intermediate status cannot
yet support a claim about hardware progress or flush latency.

## Release replay

At 7deb015 the builder reran the regression, smoke and runner checks
and independently executed all 296 model jobs with 24 workers. The
148 image hashes, record counts and observation hashes in the
[initial model inventory](architecture-model.csv) all matched.
The [step-count comparison](architecture-model-replay.csv) uses
4a48595 as old and 7deb015 as new. Each image and mode first ran with
two independent model nonces. Step counts differed on all 296 jobs,
by at most 444 steps. Swapping those two inputs and repeating both
jobs reproduced all 592 counts for the respective nonce and preserved
every record. These are model-only inputs. Never reuse a nonce for
physical captures. This comparison explains the observed differences
in run length without establishing hardware timing.

The capture audit now checks all 96 bytes of the physical ELF envelope,
including the load segment, in addition to the payload hash. Offline
validation matched 74 distinct image hashes across 294 accepted warm
runs. The local files used in both failed phase attempts and the
separate self-test also passed. The on-disk ELF header at offset
0x1900 was intact. This does not establish what was visible on the
cartridge bus when the error screen appeared.

The [proof diagnostics](../../tools/proof_mutation/architecture.md)
include the four strengthened guarantees, a disjoint set of operator
edits and the results of running proof survivors through both model
modes. The hardware queue stopped pending power and fresh
qualification. Five of seven scheduled hourly blocks lack valid data.

### Matching the capture inputs

For each warm capture whose physical image was still in the current
regression inventory, the builder also ran that exact image with a
copy of its original nonce in both model modes. This is offline model
replay. The lab never reused a nonce. The comparison omits 30 runs with
superseded predictions and 12 separate VI diagnostics, leaving 252
accepted warm runs. The [paired evidence](architecture-matched.csv)
indexes the original block and acquisition order. Private capture
nonces are omitted.

Both model modes reproduced the original model word digest on all 252
runs each. Sixty hardware runs agreed in full. The other 192 accounted
for 6,011 differing word occurrences, including 5,189 in 126 runs of
the twelve IP2 panels from SP through order. Repeated observations of
one field count repeatedly here. This comparison cannot reproduce
unobserved RCP or controller state. It shows that matching the nonce
alone does not close the timing discrepancies.

The [offline replay tool](../../tests/hw_probes/matched_inputs.py)
reproduced the paired CSV byte for byte on a second host using the
same warm runner. The comparison exits nonzero when differences remain.
An independent fresh-cache proof run at a1b91a7 reproduced the audit
status, both kernels' module inventories, the dependency coverage and
the ten earlier N64 witness results. Both kernels checked 8,940 modules
including 2,733 console modules, with only Prim.Axiom.ac and
Prim.Axiom.lem allowed. The final model matrix again verified 296 jobs
with the same 148 image hashes and observation digests.

## After the power cycle

On December 29 at 16:04 UTC the console returned to 720×480 capture
after the owner cycled power. The warm self-test passed, the deliberately
bad image produced its expected single mismatch and the checkpoint
self-test passed with three checkpoints. The first boot after power-on
was not instrumented. All measurement runs used warm resets.

The [new series](architecture-restart.json) used the same eight image
hashes as before, with a fresh qualification record and 24 distinct
measurement nonces. Scope remains I_boot, 8 MiB, no controller input,
one bounded probe per reset. Three silent-first pairs ran per panel in
the same order as visit 2. These runs cannot recover the five missed
time points. They add no proof assumptions or cold observations.

Using the [original frozen predictions](architecture-freeze.json), all
144 held-out sled words matched, including six observations of 1853.2.
Among 576 shared controls the first silent run missed 1852.2 at gap 18.
The straight-line post panel had 2, 2, 1, 0, 1 and 1 differences from
the frozen prediction per run, all at gap 18. Four occurred at 1817.2
and three at 1817.3. There were zero context errors in these panels.
The earlier gap-19 miss remains a counterexample. Timing is UNPINNED.

The cross panel varied at 1404.0, 1405.0, 1405.5 and 1405.15. H1
missed 19, 17, 20, 18, 19 and 17 early reads. Phase had 39 immediate
model differences and nine H1 misses in each run. Fields 1345.6 and
1345.7 read 0x201 and 0x601 respectively in all six runs. Earlier
drift remains unresolved. The JSON reports differences against the
immediate model separately from these candidate scores.
