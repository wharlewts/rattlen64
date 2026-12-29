# Warm IP2 observations across four hours

Protocol frozen before the first visit on December 29, 2026. Use the
[post-cycle qualification](architecture.md#after-the-power-cycle) and
[original predictions](architecture-freeze.json) without refitting.
This is a new series, separate from both earlier series. All timing
remains UNPINNED. A repeated discrepancy keeps dependent claims open.

Start visits at 16:25, 17:25, 18:25 and 19:25 UTC. At visits 1 and 3
run phase, cross, post, sled in that order with normal logging first.
At visits 2 and 4 reverse panel order and start silent. Alternate
logging modes three times per panel. Both factors change together,
so this design cannot isolate either effect. Retain each leg separately.
Mark interrupted visits incomplete and keep invalid attempts out of
the measurement counts. Record other experiments between visits.

Use the same eight SHA-256 identities as [before](architecture-restart.json),
one 8 MiB console with Expansion Pak, warm I_boot, no controller requests,
one finite panel per reset and no proof axioms. Require the physical
pair gates, independent manifest and nonce checks and unchanged control
fields. Report unresolved immediate-model words per run. Count frozen
rule errors separately by panel and gap. Check if phase fields 1345.6
and 1345.7 retain the restart values 0x201 and 0x601. Check both SP
directions at gaps 18 and 19 and flag any errors outside those gaps.
Preserve all exceptions even when a majority agrees. These correlated
observations cannot establish a clock constant, a drift mechanism or
cold behavior. The [within-reset test](../../tests/hw_probes/repeat_ip2.md)
has a separate schedule and scoring protocol.

## First visit and within-reset results

The first 24 runs completed before the [repeat experiment](hourly-repeat.json)
at 16:29 UTC. All six phase pairs retained the restart values. The
straight-line and shared sled panels each missed five frozen predictions,
all at SP gap 18. All 144 held sled predictions matched. The phase and
cross panels still had context-dependent early-read discrepancies.

The repeat experiment sampled each transition 24 times in one run.
The table gives early IP2 **ones** out of 24, then full-word errors on
the 64 reserved targets. Acknowledgement should eventually clear the
bit and assertion should eventually set it. Each run used 32 training
targets and 24 additional controls. All controls matched the frozen
prediction, including the six delayed SP gap-16 words per run. No
signature or context fields failed. All 121 records per run are
recoverable with the model and the stored word differences.

| Run | Ack 18 | Assert 18 | Ack 19 | Assert 19 | Immediate or frozen errors | Later or first errors | Schedule errors |
|---|---:|---:|---:|---:|---:|---:|---:|
| Normal 1 | 24 | 1 | 1 | 22 | 34 | 4 | 4 |
| Silent 1 | 24 | 0 | 1 | 24 | 33 | 1 | 1 |
| Normal 2 | 24 | 0 | 0 | 24 | 32 | 0 | 0 |
| Silent 2 | 22 | 2 | 1 | 24 | 31 | 3 | 7 |
| Normal 3 | 24 | 0 | 1 | 23 | 34 | 2 | 2 |
| Silent 3 | 23 | 1 | 1 | 23 | 32 | 4 | 4 |

Five resets contain both values for at least one fixed direction and
gap. Gap 19 itself varies in those five resets. A fixed answer per
reset, image, direction and gap cannot explain the observations.
The later rule predicts the old level at gap 18 and the new one at 19.
It and the first-observation rule agree on all held targets, yet both
fail on 14 of 384. Position, predecessor, cache state, alignment and
clock phase remain possible influences. These data measure visibility
at the sampled Cause read, with CPU interrupt delivery disabled.

Run the offline scorer from the repository root.

```sh
python3 -B tests/hw_probes/repeat_ip2.py docs/validation/hourly-repeat.json
```

## Swapping the gap while retaining the caller position

The [crossover](../../tests/hw_probes/swap_ip2.md) repeated the same
32 positions in each warm reset, swapped the two gaps, then restored
the original assignments. The [six runs](hourly-swap.json) followed
the first video pilot. Each had 121 records. All 24 frozen controls per
run matched. Each position has a slot prediction and a gap prediction
trained solely on the first pass of its own run.

| Run | Different predictions | Gap only | Slot only | Both | Neither | Restoration drift |
|---|---:|---:|---:|---:|---:|---:|
| Normal 1 | 32 | 32 | 0 | 0 | 0 | 0 |
| Silent 1 | 32 | 32 | 0 | 0 | 0 | 1 |
| Normal 2 | 32 | 32 | 0 | 0 | 0 | 0 |
| Silent 2 | 32 | 30 | 2 | 0 | 0 | 2 |
| Normal 3 | 30 | 30 | 0 | 1 | 1 | 2 |
| Silent 3 | 32 | 31 | 1 | 0 | 0 | 0 |

Of 190 positions where the rules disagreed, 187 followed the gap.
All three slot-only results persisted as counterexamples even when
restricted to positions with successful restoration. One of the two
positions where both rules agreed contradicted both. The number of
skipped instructions and the branch target address still change together.
There is no exact timing rule here. No independent-trial inference is
warranted.

```sh
python3 -B tests/hw_probes/swap_ip2.py docs/validation/hourly-swap.json
```

## VI blanking and cache conflicts

The [paired VI experiment](../../tests/hw_probes/vidark.md) measured
the additional Count cost of moving the display origin into the
presumed bank used by a fixed pair of conflicting CPU load addresses.
The [audit](hourly-vi.json) separates four records.

1. The first six captures (`rejected`) had DPC_STATUS & 0x770 equal
   to 0x20 at entry and exit. No timed visit ran. Each report lists 66
   failed controls, including checks on untouched sentinel fields.
2. A separate normal `next_multi` run completed all 123 checks including
   SyncFull. The next VI pilot lost RTSP during blanking. Its missing
   capture invalidates the entire run. Its diagnostic windows suggested
   blank mode may end with VI_CURRENT zero. After the crossover study,
   we allowed 16 seconds for the local capture pipeline to reconnect.
   The original two ROM images stayed unchanged.
3. Six new captures (`hardware`) passed transport at 720×480 and had
   clear DP guards. Every run failed the original phase condition on all
   eight blank visits. The warm runner (`model`) passed those controls
   in three normal and three silent runs per mode. The discrepancy is
   unresolved. No blank duration or position within a field is known.
4. The [conditional diagnostic](../../tests/hw_probes/vidark_zero.md)
   was fixed after the pilot and before the six new runs. It requires
   exactly these eight zero readings, valid active phases, successful
   mode restoration and independent controls. All six met those gates.
   The separate `zero` record retains the original failures.

Each interval gives the minimum and maximum using all combinations
across the three passes of that observer. Numbers are differences in
Count over 2,048 iterations. Interaction is active minus blank contrast.

| Observer | CPU placement | Active same minus other | Blank same minus other | Interaction |
|---|---:|---:|---:|---:|
| Normal | 2 | 3,214 to 3,240 | −2 to 1 | 3,213 to 3,242 |
| Normal | 3 | 3,207 to 3,221 | −1 to 3 | 3,204 to 3,222 |
| Silent | 2 | 3,197 to 3,242 | −3 to 1 | 3,196 to 3,245 |
| Silent | 3 | 3,192 to 3,231 | −4 to 1 | 3,191 to 3,235 |

The conditional prediction holds across both placements and observers.
The origin effect appears with active video and largely disappears
during blanking. This does not identify a memory arbitration rule.
Changing the mode may affect synchronization and phase as well as
memory requests. Keep timing UNPINNED.

## DP command progress under FLUSH

[Four trials per image](../../tests/hw_probes/progress.md) used a
2,048-command sync-only list, with CLEAR, SET, SET, CLEAR written at
the same instruction site. Six [warm runs](hourly-progress.json)
each had 40 differences in 121 words versus immediate execution.
Activity bracketed SET in every run, both CLEAR controls progressed
asynchronously, all recovery checks passed and the predicted SET-only
stall did not occur.

| Observation | CURRENT offset in 8-byte commands | MI.DP |
|---|---:|---|
| Immediate | 9 once, 10 in the other 23 trials | Clear |
| 64 loop iterations | 30 | Clear |
| 1,024 loop iterations | 70 | Clear |
| 131,072 loop iterations, before release | 2,048 | Set |
| Released and idle | 2,048 | Set |

The exception occurred in the second normal run at 2563.3, accompanied
by a status difference at 2563.2. In this workload FLUSH remained
visible while CURRENT advanced. CURRENT is an address observation.
The sequential reads do not establish retirement, FIFO depth, exact
IRQ latency or behavior on drawing commands.

## Model and proof checks

The [model receipts](hourly-model.csv) at `ffaf635` cover 320 jobs,
with both runner modes on 47 pairs of source builds and 33 pairs of warm
images. The separate VI measurements stay outside those totals. The
swarm returned 320 unique verified receipts with no missing or unexpected
jobs. The regression, smoke tests and 13 runner tests also passed.
Each run has a 50-million-step bound. Digests name the image and its
ordered output words. The build pairs use cold model I_boot
and the warm I_boot images use the separate warm-entry adapter. No controller
input is supplied. A model match does not discharge a console mismatch.
Public probe sources and private capture harness identities are separate.
The reduced inventories retain the harness commit and dirty-diff hash.
Raw images and telemetry remain private.

The new MI contracts cover repeat count latching and isolated mode
writes. AI contracts cover integer sample period, byte budget, address
wrap, counters and promotion across two slots. Executable bodies did
not change. At `609fd65` the [fresh replay](console-audit.json) verified
8,939 modules per kernel, 2,732 from the console. The 12-crate audit
rejected 25/25 standard mutations. Several AI conditions now share a
single conjunction, so the count of ensures clauses fell from 1,598 to
1,595. Annotated functions stayed at 428/791 (54.1%). The audit states
the proof kit assumptions. No additional axiom ties timing to silicon.

The [64 previously held mutations](../../tools/proof_mutation/hourly-held.json)
moved from 51 to [63 rejections](../../tools/proof_mutation/hourly-held.jsonl).
This is a targeted rerun on known edits. The sole survivor, held-041,
alters an intermediate address update overwritten on both completion
paths. It stays in the denominator. Neither score estimates the fraction
of correct hardware behavior.

```sh
python3 -B -m unittest discover -s tests/hw_probes -p 'test_hourly.py'
python3 -B -m unittest discover -s tests/hw_probes -p 'test_vidark*.py'
python3 -B tools/proof_mutation/mutate.py score \
  --mutants tools/proof_mutation/hourly-held.json \
  --results tools/proof_mutation/hourly-held.jsonl
```

## Jump destination and gap

The [alignment crossover](../../tests/hw_probes/align_ip2.md) placed
zero, one or two NOPs before JR. With the store and sample PCs held
fixed, the same JR destination now occurs at two different gaps. The
[18 captures](hourly-align.json) include six per configuration, with
three resets of each observer. For the 48 gap-19 words in each run,
one predictor copied the prior image's answer for the same gap and
the other copied its answer for the same jump destination. Rules
were frozen before capture. Comparisons retain the observer and
ordinal across different resets.

| Configuration | Comparisons | Gap errors | Destination errors | Neither matched | Both matched |
|---|---:|---:|---:|---:|---:|
| One NOP against zero | 288 | 12 | 281 | 8 | 3 |
| Two NOPs against one, reserved | 288 | 10 | 275 | 4 | 7 |

There were no context failures. Both exact rules fail on the reserved
image. A shared target alone explains few outcomes. JR position,
its spacing after the store and clock phase still need separation.

## Terminal synchronization

The [short lists](../../tests/hw_probes/terminal.md) ended after
70 or 78 commands. For the [six runs](hourly-terminal.json) the two
CLEAR and two SET trials per run all met activity and recovery gates.
Each run had 42 immediate-model differences in 125 words, with no
word varying between runs. At 70 commands the first sampled equality
between CURRENT and END came after 1,024 loop iterations. At the
reserved 78 commands it came after 1,280. The first positive MI.DP
observation came after 2,048 in both cases, including with FLUSH set.

A model that raises the terminal interrupt as soon as CURRENT reaches
END cannot reproduce the observed intermediate register states. These
samples bound the observation sequence in this test. They do not count
DP cycles or establish the event ordering inside a sampling interval.

## Active video without blanking

The [active-window tests](../../tests/hw_probes/viwidth.md) left
VI_CTRL untouched. Each reduced the nominal source span from 320 to
160 pixels while keeping stride fixed. Each [six-run study](hourly-span.json)
passed all controls. Each still had 16 varying fields. Below are bounds
on the presumed same-bank penalty and the change in that penalty over
2,048 iterations. Each row retains its three individual passes in the
linked evidence. The X scale configuration was reserved.

| Register | Observer | CPU placement | Full | Reduced | Full minus reduced |
|---|---|---:|---:|---:|---:|
| Horizontal window | Normal | 2 | 3,233–3,307 | 554–636 | 2,597–2,753 |
| Horizontal window | Normal | 3 | 3,146–3,270 | 536–550 | 2,596–2,734 |
| Horizontal window | Silent | 2 | 3,238–3,282 | 535–556 | 2,682–2,747 |
| Horizontal window | Silent | 3 | 3,117–3,253 | 524–552 | 2,565–2,729 |
| X scale | Normal | 2 | 3,130–3,276 | 1,056–1,106 | 2,024–2,220 |
| X scale | Normal | 3 | 3,148–3,157 | 1,055–1,081 | 2,067–2,102 |
| X scale | Silent | 2 | 3,135–3,259 | 1,064–1,092 | 2,043–2,195 |
| X scale | Silent | 3 | 3,116–3,254 | 1,062–1,086 | 2,030–2,192 |

All interaction lower bounds exceeded the preregistered 1,024 cutoff.
The pipeline model stayed within the band. The two reduced settings
have disjoint observed ranges despite equal nominal source span.
That cross-study contrast is exploratory. Fetch cadence, filtering,
prefetch and phase may all matter. No conversion to a per-miss cost
is justified.

The [expanded model receipts](hourly-release.csv) at `6efac93` add
the terminal pair, bringing the matrix to 328 verified jobs. The 160
images shared with the earlier matrix retained identical hashes and
output digests. With fresh host nonces, 319 of 320 shared step counts
changed. A separate 320-job replay on the new runners with the earlier
nonces reproduced the earlier CSV byte for byte. Those nonces were used
only for offline replay. The alignment and VI studies stay separate.

## Moving the first Cause read

The [observer control](../../tests/hw_probes/observer_ip2.md) moved
the pre-store MFC0 Cause four instructions earlier. It preserved the
store, gap, early sample and destination. The [six captures](hourly-observer.json)
had valid contexts and controls. Relative to the matched zero-NOP run,
the first normal and silent passes changed the number of old levels by
−3 and +2 at gap 18 and by zero at gap 19. Neither gap reached the
predeclared 12-of-48 shift in both passes. The four later runs are
diagnostic only. No shift exceeded three observations. Smaller effects
and an effect from the presence of the observer remain open.

## Acknowledgement after END

The [early-clear test](../../tests/hw_probes/earlyack.md) compared
an MI clear-DP-interrupt command with a zero mode command while the
address had reached END. In all [six runs](hourly-earlyack.json),
both lengths met the guards before and after the write. Both showed
a later interrupt in the 2,048-iteration sample. No command suppressed
the later signal in these trials. An intervening pulse between the
last pre-read and the write would not be visible. Each run had 50
differences from immediate execution in 125 words. No words varied
across the six runs. The [new model receipts](hourly-ack.csv) at
`98cc793` cover all 336 jobs across 49 build pairs and 35 warm pairs.
All receipts verified.

## Equal nominal span within one reset

The [paired experiment](../../tests/hw_probes/viiso.md) placed both
configurations in each run, with constant active mode, row stride
and CPU addresses. A uses the wider window with a smaller X increment.
B uses the narrower window with a larger increment. The table reports
same-bank minus other-bank conflict costs at the two settings, then
their difference. Each entry bounds all combinations across the three
passes in that observer. The two studies have separate gates and scores.

| Pixels | Observer | CPU placement | A | B | A minus B |
|---|---|---:|---:|---:|---:|
| 160 | Normal | 2 | 1,077–1,090 | 552–706 | 371–538 |
| 160 | Normal | 3 | 1,073–1,094 | 548–556 | 517–546 |
| 160 | Silent | 2 | 1,048–1,089 | 530–673 | 375–559 |
| 160 | Silent | 3 | 1,075–1,089 | 668–701 | 374–421 |
| 240 | Normal | 2 | 4,441–4,552 | 680–863 | 3,578–3,872 |
| 240 | Normal | 3 | 4,407–4,557 | 782–959 | 3,448–3,775 |
| 240 | Silent | 2 | 4,397–4,543 | 701–881 | 3,516–3,842 |
| 240 | Silent | 3 | 4,427–4,537 | 615–883 | 3,544–3,922 |

Every lower bound exceeded +256, including the independent 240-pixel
transfer test. All [12 captures](hourly-iso.json) passed controls.
Both studies retained 16 varying fields. The pipeline interactions
stayed between −60 and +120. Equal nominal source span alone cannot
predict these measurements. The relative roles of window duration,
X increment and request timing are unresolved.

At 160 pixels, the wide-minus-narrow change for same-bank accesses
was only +87 to +110. Other-bank accesses changed by −449 to −279
and drove the interaction. At 240 pixels, both contributed, with
+3,004 to +3,210 for same-bank and −732 to −444 for other-bank.
These ranges enclose the separate per-observer and per-placement
bounds. Adjusting only the same-bank case would miss the first effect.

## Prespecified time-separated checks

After the four original panels in visits 2, 3 and 4, repeat the
within-reset gap experiment once per visit (three pairs), using
the same alternating observer order as that visit. Check for any
within-reset changes in each direction and gap. Reuse the frozen
control and held predictions. At visits 2 and 4 also repeat both
equal-span studies, 240 first and then 160, silent first in each
pair. Preserve each study separately and require every interaction
lower bound above +256 under the original controls. A failed gate
leaves the affected study unresolved. Stop further add-on runs on
transport or recovery failure. No additional model fitting.

## Warm SI repeat protocol

After visit 1 and the standalone diagnostics, before visit 2, run the
original idle SI marker and INFO DMA marker in alternating order.
For each logging mode take three idle and three DMA measurements, in
normal then silent pairs of alternating profiles. No unrelated payload
may intervene. Use the original [marker scorer](../../tests/hw_probes/marker_study.py).
The first entry address is unconstrained. Each later entry should
match the preceding final marker. Test whether status bit 3 is already
set at the first sample, and whether any write, transfer or warm reset
changes it. Follow with three normal/silent retained-state pairs,
including INFO and READ. Record all four prior fixture predictions
without tuning to the replies. The controller is left untouched.
Report observed accessory responses separately from assumptions about
physical attachment. This warm sequence cannot identify power-on state.

The follow-up register-only controls use the current `next_siword`
pair, then `next_sibits`, three warm pairs each after the retained
test. Neither initiates DMA. Predict low-two-bit masking on every
address and unchanged bit 3 at the status observations. Even a clean
result leaves a transient between observations untested.

## SI status differs between warm series

All 30 [post-cycle SI captures](hourly-si.json) showed bit 3 clear
at every sampled point, including the first entry. The [earlier
campaign](architecture.md#other-controls-and-unresolved-cases) observed
it set at entry. No cold boot was instrumented. These series bracket a
power cycle and other intervening activity. They cannot establish a
cause for either state or identify the first instruction changing it.

We replayed all 30 image and nonce pairs offline under the four original
warm fixtures in both runner modes (240 jobs). Both modes produced the
expected words for each fixture. The table gives unresolved words **per
hardware run** against each fixture. Each profile has three normal and
three silent runs. The post-cycle channel 0 INFO response indicated an
accessory and READ reported neutral input.

| Profile | Default | Accessory | Bit 3 set | Accessory and bit 3 set |
|---|---:|---:|---:|---:|
| Idle marker | 2 | 2 | 14 | 14 |
| DMA marker | 3 | 2 | 15 | 14 |
| Retained INFO and READ | 2 | 0 | 24 | 22 |
| Full-word SI address | 0 | 0 | 8 | 8 |
| Low-bit SI address | 0 | 0 | 8 | 8 |

The warm runner primes each image with itself. Alternating the marker
images on the console leaves two entry addresses per run different
from that prediction. The initial pair has no known predecessor.
All 11 subsequent entries returned the preceding final address on
both reads. Accounting for the preceding marker and the observed
accessory leaves no residual in those 11 runs. The first entry remains
unexplained. No observed address write, acknowledgement or serialized
transfer changed the sampled bit. The default state is unchanged.

To repeat the comparison, build the [warm and SI fixture adapters](../../tests/hw_probes/README.md)
and pass the private inventory in acquisition order. The tool verifies
all model words and keeps the original unresolved counts. It exits
nonzero for hardware differences.

```sh
python3 -B tests/hw_probes/si_compare.py "$SI_RUNNER" "$INVENTORY"
python3 -B -m unittest discover -s tests/hw_probes -p test_si_compare.py
```

A separate [offline overlap test](../../tests/hw_probes/overlap.md)
used a synthetic model bus and no controller requests. Its [four
runs](hourly-overlap.json) had zero unexpected results in 128 words.
The cold pipeline model observed busy, reissued once and retained
bit 3 after acknowledgement. The warm pipeline primer left bit 3 set
and the measured payload refused a new transfer. In both default-mode
runs the first request completed before the reissue check. The fixture
has no physical registration. These are model transitions only.

## Second proof replay

At `6efac93` the [independent kernels](console-audit.json) each
checked 8,948 modules including 2,741 console modules. All 12 crates
proved with fresh caches. The standard audit again rejected 25 of
25 mutations and reported zero size or hygiene violations. There
are 1,626 ensures clauses on 428 of 791 functions. New contracts
cover DP configuration writes and partial command readiness,
primitive depth decoding, VI field changes and cycle arithmetic,
and the full-coverage pixel path. These are properties of the
model. The VI clock constants remain UNPINNED, and none of these
theorems establishes equivalence to the measured hardware.

## SP gap 20 has exceptions

After visit 2 the [first margin block](hourly-margin.json) found
[11 exceptions in 288 reads](../../tests/hw_probes/margin_ip2.md#first-warm-capture-results)
at SP gap 20. Ten came from the normal image. Both directions and
both scoring splits had exceptions. Gap 17 always showed the old
level. The immediate model missed 335 of 720 transition words.

Before visits 3 and 4, reserve one more six-reset block after each
visit's other measurements. Start silent at visit 3 and normal at
visit 4. Use the same images and splits. Report each block separately,
including controls and the number of old-level responses by gap,
direction and logging mode. The original rejection stands regardless
of these results. Order and time may still affect the comparison.

## Proof coverage after the replay

On the same 206 edits at `6efac93`, [97 of 204 compilable changes](../../tools/proof_mutation/hourly-final-architecture.jsonl)
were rejected (47.5%). The two invalid edits remain excluded and 107
survived. Seven previous survivors now fail proofs. They affect RDP
initialization, DPC status writes, command readiness, decoding, VI field
selection, coverage and VI stepping. The [previously held operators](../../tools/proof_mutation/hourly-final-held.jsonl)
remained at 63/64, with one survivor.

The [new frozen sample](../../tools/proof_mutation/new_holdout.md#frozen-results)
improved from 12 to 49 rejections in 68 compilable edits. The
[software witnesses](../../tools/proof_mutation/pixel_witness.md) found
different results for all seven newly rejected architecture edits
and all 68 new operators. Three additional operators did not compile.

At `2608615` a fresh builder ran 336 jobs across the 49 regression
pairs and 35 warm discovery pairs. A second 336-job wave used the
[earlier release](hourly-ack.csv) inputs. Every image, output digest
and step count matched the earlier release in the matched wave. This
confirms reproducibility for those model inputs. The observed
hardware disagreements remain open.

## Beyond gap 20

The [gap 21 and 22 test](../../tests/hw_probes/tail_ip2.md#warm-results)
took place after visit 2 and the first margin block, before visit 3.
Both six-reset blocks had five exceptions, including one at gap 22.
The [serial diagnostics](../../tests/hw_probes/serial_ip2.md) keep
within-reset comparisons separate from variation across resets.

## Stopping point

Three of four planned visits completed before the requested stop.
The fourth visit and the later repeat, geometry and margin extensions
were cancelled. The [72 warm captures](hourly-visits.json) and their
[matched model inputs report](hourly-matched.csv) preserve all three
visits. Each visit used its scheduled observer order. Every phase pair
retained 0x201 and 0x601. No context checks failed.

| Panel | Transition words | Immediate misses | Frozen rule misses |
|---|---:|---:|---:|
| Phase | 1,080 | 703 | 161 |
| Cross | 2,160 | 1,252 | 332 |
| Post | 2,160 | 1,022 | 14 |
| Sled | 2,160 | 629 | 17 |

All 432 held sled predictions matched. The 17 sled misses occurred
in the shared subset. The [second resident block](hourly-repeat2.json)
and [second equal-span study](hourly-geometry.json) are additional
measurements outside that table. The geometry captures ran at 240
then 160 pixels with the silent image first in each pair. The archive
groups each width by observer. Both spans again supported the frozen
contrast prediction.

See the [independent handoff review](tandem-review.md) and
[timing candidate](../../tools/timing_candidate/README.md). The third
visit was excluded from the candidate comparison.

## Guarded SI control stopped before reissue

The [single attempt](hourly-busy.json) followed an idle, non-DMA
marker. Both used warm 8 MiB I_boot, no controller requests, separate
manifests, unique echoed nonces and 720×480 capture. The host verified
mailbox consumption. The [pinned program](../../tests/hw_probes/busy.md)
ran through the serialized control only. The 32-word discovery block
passed transport checks. The control failed at stage 18 because
SI_DRAM_ADDR changed from 0x002B0100 to 0x002B0138 after the initial
64-byte write. The guards and source were unchanged. The stage branch
went straight to cleanup, leaving all 12 trial fields unreached.
The 17 differences from the full prediction include unreached fields.

The cleanup busy mask, SI status and MI.SI were all zero. No overlap,
additional reset or retry followed. The cause of bit 3 remains open.
One readback cannot establish a universal increment. The next useful
test observes address progression during a single serialized write.
