# Controller, interrupt, graphics and audio regression results

**The console exposed two audio errors.** A third nonzero length written
to a full queue changed the length class of the next buffer. The model
discarded the write. When the final buffer drained, the model raised
another interrupt. The console did not. The [audio correction](../../crates/vi_ai/src/ai.rt)
matched all 131 measured words in the two audio probes, including
twelve fresh captures with the revised predictions.

The 22 paired probes now run 1,556 checks per image set per model mode.
The remaining interrupt discrepancy prevents a claim of timing parity.
Use the [probe guide](../../tests/hw_probes/README.md) to reproduce the builds.

## What ran

The DGX builder used up to 24 CPU workers and no GPUs. Jobs execute
sequential guest instructions in independent processes. Each image
ran in both default and pipeline modes. Normal builds checkpoint the
measurements. Silent builds only emit the final block.

| Probe version | Model jobs | Purpose |
|---|---:|---|
| `3fd5533` | 124 | Establish [baseline predictions](platform-baseline.csv) for 21 pairs and 10 physical discovery pairs |
| `573e979` | 124 | Repeat after correcting AI, including both replacement discovery pairs |
| `220f7f0` | 132 | Run the [expanded matrix](platform-corrected.csv) with the additional cache placement probe |

Each inventory identifies the base image by SHA-256 before nonce injection,
the record count, output digest and observed step counts for each mode.
Runs had an independent 50 million step limit per leg and a 120 second
host timeout. Step counts can vary between nonce-bearing runs. The last
two matrices agreed on all shared base image hashes and output digests.
The [earlier campaign](platform-regression.md) has its own image inventory.

## Hardware scope

One N64, Expansion Pak, 8 MiB, `I_boot`, warm reset only. No controller
input was requested. The SI test queried channel 0 and received a neutral
sample. The warm model primes the same image and retains RCP state.
It cannot establish the power-on state of this console. Hardware
comparisons use no proof axioms. No cold boots or second console were
sampled. The findings apply only to the recorded cases and horizons.

The [capture summary](platform-followup.json) preserves 78 distinct
nonce-checked captures. Each pair used three normal and three silent
runs with two matching 24 KiB reads per capture. All screens measured
720 × 480. The first ten pairs agreed across repeats, as did the two
rebuilt audio pairs. The six runs of the additional placement probe
failed the repeat-agreement gate and remain separate. No votes were
used to select a result.

| Stable profile | Records | Initial differences | After AI correction |
|---|---:|---:|---:|
| RDP fill and scissor | 123 | 0 | 0 |
| PI boundaries | 121 | 0 | 0 |
| SP interrupts and CPU exception recovery | 123 | 0 | 0 |
| PI, DP, AI and VI interrupt delivery | 123 | 0 | 0 |
| VI line matching | 23 | 0 | 0 |
| Audio FIFO | 16 | 2 | 0 |
| Audio controls | 115 | 16 | 0 |
| SI controller | 61 | 10 | 10 |
| IP2 instruction sweep | 65 | 42 | 42 |
| IP2 fine sweep | 79 | 33 | 33 |
| **Total** | **849** | **103** | **85** |

Only the two changed audio pairs needed fresh physical captures.
Both models replayed every other image against its original observations.
The 85 remaining differences include 75 interrupt samples and 10 controller
state differences. The five IP2 observations in the earlier report remain open.

## Audio controls

The first buffer contained 256 bytes of silence. The seven trials used
one buffer, then a second buffer of 64 or 1,024 bytes with an optional
third submission of either length. In cases 1324 and 1326, reversing the
last two submissions reversed the AI_LEN classification at FULL clear.
After acknowledging the promotion interrupt, MI.AI stayed clear at final
drain and after another 4,096 status reads. The one-buffer trial also
showed no new IRQ at drain. The wait bound was 262,144 polls.

The model updates the pending length without increasing queue depth.
The probe distinguishes lengths above 128 from shorter nonzero lengths.
It cannot determine which sample address hardware uses. The address
remains unchanged in the model and unverified on hardware.

## SI initial state

The physical INFO reply reported an accessory and SI status bit 3
was already set before the first transfer. The default model had no
accessory and a clear bit. A [16-run comparison](../../tests/hw_probes/si_study.py)
varied those two conditions independently. Only the combined condition
reproduced the entire observed digest. The cause of the retained bit
remains open. The default model and its expectations are unchanged.

## Where IP2 still differs

The store clears the SP mask with the source pending. The model clears
Cause.IP2 immediately. The hardware samples below are counts of intervening
instructions. They do not establish a fixed cycle delay.

| Store offset within 32-byte line | After invalidation, first tested clear | Immediate repeat, first tested clear |
|---|---:|---:|
| 8 | 4 | 12 |
| 28 | 7 | 11 |

NOP and independent integer instructions agreed at the shared tested gaps.
The controlled [placement probe](../../tests/hw_probes/phase.py) held store
and sample PCs fixed. At gap 4 and offset 8, invalidating the next line
changed the early read. At gap 7 and offset 28, the second following
line mattered. At gap 11, case 1345 indices 6 and 7 traded values in
one silent run. All six runs had 39 differences, but the identities
changed. The summary stores six strings per run in case order 1340–1345.
Each bit records early IP2 in index order 0–9. Each run retains its own
word digest. The [host checks](../../tests/hw_probes/test_evidence.py)
reconstruct these results and the stable pairs independently.

Keep timing claims on hold. The next experiment should vary CPU/RCP
phase independently of fetch stalls and record source assertion and
deassertion separately. A global delay would miss the placement effect.
