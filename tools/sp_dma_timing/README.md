# Experimental CPU-submitted SP DMA

This is a local timing experiment. The production crates, runner and build
configuration remain unchanged. The default staging command creates an
off-mode warm runner and a synthetic self-test. Enabling an experiment
requires explicitly staging that runner and passing `--pipeline`.

## Observation

We tested nine warm images from Window 49 against a detached copy of
`d0ff092`. Each profile contains twelve packets. We compared each prediction
to all three hardware observations, keeping outliers. Two profiles replace
the submit with an SP address write, two submit and poll immediately, and
five insert 0, 8, 16, 32 or 64 NOPs. Each of the last five keeps its overall
code size constant. The active profiles poll STATUS or DMA_BUSY. The model
uses neither profile labels nor instruction addresses.

| Pipeline variant | Poll hits | Joint poll and Count hits | Mean absolute Count error |
| --- | ---: | ---: | ---: |
| Off | 102/324 | 0/324 | 35.824 |
| MMIO only | 102/324 | 58/324 | 19.108 |
| Deferred | 288/324 | 146/324 | 5.330 |

For deferred service, control polls matched 72/72, active polls 216/252 and
the staggered subset 152/180. **178 timing comparisons remain unresolved**.
Of these, 36 differ on polling and 142 on Count alone. The 32-NOP profile
matched only 21/36 polls and zero joint observations. Hardware replicates
disagreed on the joint result for 52 of 108 packets. One fixed prediction
per packet can match at most 258 of these specific 324 observed pairs.

The 36 emulator runs showed zero changes to non-timing records relative to
the corresponding baseline, including guard and cache observations. The
deferred runner without pipeline timing and the off runner with pipeline
timing also matched all baseline timing records in their respective modes.
Comparison excludes per-run nonces after validation. This is a diagnostic
result. Timing assumptions remain UNPINNED, with no silicon equivalence
claim and no change to the release configuration.

## Mechanics and limits

* The off variant retains the original synchronous helpers. The MMIO variant
  models a 17-PClock posted store window including the issue clock and a
  24-PClock blocking read. A read waits for any remaining posted clocks,
  then samples after its blocking delay. Timing applies to the SP register
  window only. These round values approximate the control gap and the cost
  of an additional polling iteration.
* The deferred variant adds one active and one pending request. Both latch
  addresses, direction and length. The boot loader polls FULL before further
  submissions during zero fill. Servicing only one request with no queue
  rejected ten boot submissions on the first trial.
* The active request waits for its launch window, then consumes model RCP
  edges during instructions and stalls. Setup is 48 edges for RDRAM to SP
  and 24 for the reverse direction. One edge per eight bytes follows.
  These are coarse hypotheses suggested by the read/write polling asymmetry.
  The experiment assumes the staging costs include the full source access.
  No physical latency was identified by this comparison.
* On completion, the existing CPU helper reads the source and commits the
  whole transfer atomically while preserving the SP interrupt. It restores
  any later programmed addresses, clears the flags and promotes a pending
  request on the same edge. A third submission while full, a running RSP
  during a transfer, or an unfinished request at exit invalidates the run.
* The scope excludes RSP-submitted work, intermediate byte visibility,
  progress registers, per-row restart costs and explicit RDRAM contention.
  FIFO promotion samples the current posted window. The order of CPU SP
  writes relative to completion remains a hypothesis. An independent
  holdout is needed before assessing a different latency model.

References include the [SP interface](https://n64brew.dev/wiki/Reality_Signal_Processor/Interface)
and [MiSTer RSP RTL](https://github.com/MiSTer-devel/N64_MiSTer/blob/main/rtl/RSP.vhd).
The numeric timing choices are experimental.

## Reproduce

Run these commands at the repository root on a Rattle builder. Use a fresh
directory outside this checkout. Staging creates a separate model under
`tools/experiment_n64`, rewires only scratch runners and aborts on missing
or ambiguous source anchors.

```sh
trial=tools/sp_dma_timing
python3 "$trial/compare.py"
python3 -m unittest discover -s "$trial"
scratch=$(mktemp -d)
python3 "$trial/controls.py" "$scratch/checks"
python3 "$trial/stage.py" "$scratch/run" --mode off --mode mmio --mode deferred
for variant in off mmio deferred
do
    (cd "$scratch/run/tools/$variant" && cargo-rattle build --release)
done
```

The synthetic tests use an empty ROM, no controllers and 4 MiB NTSC
`I_synthetic`. CPU cases retire at most 66 steps each. The direct edge
case advances 74 PClocks. All six positive checks passed. Five independent
mutations triggered the intended checks for immediate completion, missing
FULL, incorrect RCP cadence, stale address selection and a spurious IRQ.
A fresh `cargo-rattle prove --no-cache` library run in the generated
`tools/experiment_n64` succeeded for 11 libraries. This checks declared
contracts, including the bounded service calculation. No independent
kernel replay or formal FIFO correctness result is claimed.

The runner in each `target/release/nemu64_runner` takes
`ROM.z64 50000000 --pipeline`. The host supplies the nonce-injected image
and validates telemetry. The same image primes the emulator up to EMUX
exit before re-entering IPL3 with retained state. Each phase has a budget
of 50 million CPU steps. This warm approximation omits physical NMI timing.
Only warm `I_boot:ipl3_warm_8mb` with Expansion Pak and no controller input
is compared here. No project axioms were added. Never pool cold and warm
observations.

[replay.json](replay.json) lists ROM SHA-256 values and the exact binaries
used. [results.csv](results.csv) contains the original data-only table
and all trial outputs. Without arguments `compare.py` verifies the two
table digests and recomputes the scores. With private evidence it accepts
the Window 49 timing CSV, the baseline directory containing
`PROFILE-{default,pipeline}` and the trial directory containing
`{off-pipeline,mmio-pipeline,deferred-pipeline,deferred-default}/PROFILE`.
It checks sealed run artifacts, nonce uniqueness, full packet order,
counter diagnostics, baseline identity and non-timing fields before
scoring. Use `--detail` and `--hashes` with new output paths to archive
a replay. Fresh nonces may move the sampled half-clock phase.
