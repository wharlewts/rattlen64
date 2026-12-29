# Next eight hours of N64 validation

**Release decision: keep the verified console on main.** The
[experimental timing model](tools/timing_candidate/README.md) reduces
many immediate-visibility errors, but the repaired model still has
121 words outside every tested phase and one unresolved proof. The
[next run prompt](goal-prompt.md) starts from this checkpoint.
[Previous plan](docs/validation/dec29-plan.md) and [warm measurements](docs/validation/hourly.md)
remain available.

## What would change the decision?

| Elapsed | Owner and work | Evidence to deliver |
|---|---|---|
| 0–60 min | Coordinator reproduces the candidate in a clean archive. CPU worker isolates the aligned-load proof failure. | Show the failing goal. Prove the untimed register and memory frames, including register zero. Preserve the actual loaded value on the timing path. No weaker postconditions. |
| 60–150 min | CPU worker separates the FIFO, failed SC, load-lane and read-retirement changes. Coordinator runs matched replays on the builder. | Per-change residuals on the same 78 inputs. Explain the 104 additional phase-zero misses and the change from 39 to 121 outside the phase union. All eleven synthetic checks must pass. |
| 150–240 min | Timing worker predicts the third visit before scoring it. Device worker runs the VI geometry controls. | Freeze one phase or a measurable selector for each reset. Never choose a phase per word. Compare held gaps, contexts and full words. Report VI interaction by bank, span and observer. |
| 240–330 min | Device worker checks DP partial/resume, AI split/batch, and refresh/address contrasts. Proof worker targets concrete surviving edits. | Extend the partial-command test to freeze and END writes. Separate refresh toggles from address changes. Add fresh witnesses for the 19 RDP/VI survivors. Keep the existing holdout historical. |
| 330–420 min | Coordinator runs the baseline and candidate with identical model inputs. Proof worker starts the release audit early enough to finish. | Reconcile every change across 336 jobs. Keep assertion failures distinct from improved discovery words. Require 12/12 crates, fresh independent kernels, 25/25 mutation controls and a clean source audit. |
| 420–480 min | Coordinator publishes the decision and releases resources. | Report invalid and unresolved counts, reproducible commands, hardware status, CI and the synchronized public commit. Keep the patch separate if any gate remains open. |

## Lab constraints

Start offline. The third warm visit is held back from fitting. A new
physical campaign needs its own frozen predictions, image hashes,
qualification and exclusive lab lock. Keep warm and cold separate.
The [one-shot guard](docs/validation/hourly.md#guarded-si-control-stopped-before-reissue)
stopped before overlap. First design a serialized write-only SI address
test with guarded buffers and several aligned bases. Compare starting
address, last beat and end pointer predictions. Abort on unknown status.
Never repeat the guarded SI attempt under the prior authorization.
Skip hardware when the required initial state is unavailable. No game
images or private traces belong in git. Timing remains UNPINNED.
