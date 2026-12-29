# Single-trial control for the AI offset boundary

A pilot pair in the [phase study](aioff-phase-plan.md) showed that
adding one instruction on every trial need not shift a later trigger
by one clock. This additional offline comparison changes a single
branch displacement used **only in warm trial 15**. The branch enters
0, 1 or 2 NOPs. The primer and all other trials bypass that branch.
Do not use results after the intervention to claim identical history.

Use only the 64-iteration hold. Pair both trigger types and both read
orders, both normal and silent transports, overlap and wait-first,
and three fresh model challenge ordinals 7–9. Use the [initial study
scope](aioff-plan.md), controls, time limits and register encoding.
There are 24 synthetic images, 144 model jobs and 48 matched triples.
Use a plain and an instrumented warm runner for every job and require
identical output. This is not a console experiment. No new proof
assumptions or physical results. Timing remains UNPINNED.

* Match the entire measured trace of the first 15 windows and all
  sampled state of the targeted window through the variable branch
  delay slot. Match primer length. The observer does not record every
  field of the console or the full primer. Require the same registered
  MMIO control values. Stop interpretation if any pair fails.
* Require the three trigger cycle counts to differ by exactly +1 and
  +2 compared to the zero-NOP arm. Count any deviations as unresolved.
* At offset 15 expect 22 clocks for the first AI load unless the
  cycle at load entry modulo three is one, in which case expect 23.
  The total after the trigger is +37 or +38. Predict that each triple
  contains two old and one new first-read result. Require all second
  reads idle. Test the old/new rule at the first MMIO sample, one
  clock before load completion. Include every exception to this rule
  even if the guest word still matches another model run.
* Report carryover at later trials separately. No global latency fit
  or adjustment of physical scores is authorized by this test.
