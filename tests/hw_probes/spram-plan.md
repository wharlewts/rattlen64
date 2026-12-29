# RDRAM phase reference before the SP resident loop

This is a prospective **model-only** check. Keep the [old observer
score](spref.md) unchanged. Ask a different question. Given a warm
model job whose initial timing tick is hidden, can a code sequence
before the first trial select among frozen model predictions? Selecting
a simulator variant directly from its known label, the input token,
absolute counters or a trial result is forbidden.

## Mechanism and assumptions

The overlap runners vary the origin of the RDRAM timing tick by
0, 3 or 6 units of the 562.5 MHz clock. They do not vary the origin of
the CPU cycle counter used by the DPC MMIO edge calculation. Pure
DPC and Count windows can reveal arrival residue without directly
measuring the relative alignment of those two domains. Add a read-only
RDRAM row hit in each window. Neither the set of model phases nor this
clock relation is asserted for hardware. Timing remains UNPINNED.

Retain the cold metadata suppression of the second SP reference
transport. Before entering the resident loop, fill the observer's
instruction lines, then pre-read an aligned word at uncached address
0xA0700000. That word is never consumed. Alternate Count, DPC and
further reads of the same word. Schedules, assertions, acknowledgements,
MI mask controls, 120-trial loop and signatures stay as in
[spref](spref.md). Replace only the three DPC_CLOCK load offsets
with DPC_STATUS in the control. Keep the Count timing and uncached
RDRAM reads identical in both arms. Check emitted words.

## Prediction before replay

Enumerate six possible entry states combining CPU cycle modulo three
and Count half bit, crossed with the three timing origins. At a DPC
load, wait one cycle if CPU residue is 1, pay 21 CPU cycles and
sample DPC_CLOCK, then advance one issue cycle. The clock advances
twice per three CPU cycles. At an uncached load in a warmed bank,
issue at tick t = 6 × CPU cycle + origin. Advance to the next multiple
of nine including t, add 183 ticks, round up to a multiple of six,
then add twelve. Advance by the integer quotient of the elapsed ticks
divided by six. This is the existing uncached path with no intervening
refresh, bus or row stalls. All other instructions take one CPU cycle.

In a bounded layout search, each of three successive Count intervals
contains one DP and one RAM load in either order, with zero or one NOP
before, between and after them. Minimize ambiguous joint signatures
across origins, maximize ambiguous Count-only signatures then distinct
joint signatures, minimize total NOPs plus RAM-first intervals and
break ties in lexicographic order. The chosen intervals are NOP/DP/RAM,
NOP/RAM/DP and DP/NOP/RAM. Predict five ambiguous Count-only keys,
15 distinct joint keys, no joint key shared across origins. Require
a valid signature and the correct hidden origin for every clock arm.
An unexpected signature or a misclassification rejects the prediction.
The classifier receives only three Count deltas and two DPC deltas.

## Controls, denominators and decision

Use the three [sp_queue](sp_queue.md) overlap runners, warm I_boot
8 MiB NTSC with same-image primer, no controller, no physical reset,
50 million steps per leg and 120 seconds per invocation. No new proof
axioms. For repeat, swap, margin and tail, use both observer builds and
fixed offline challenge ordinals 11–14 from spref_model.token.
This gives 96 clock/status pairs. Require identical four Count readings,
all resident outputs, all store residues and all 480 recorded snapshots
per pair. Require stable idle control status, valid signatures,
context, MI and SP controls. Any paired drift rejects the experiment.
Preserve all failures. Stop interpretation on any failed gate.

Use the prior [follow-up archive](spref-followup.json), SHA-256
`d4154e85d3381f657578ce7d220ac80c04ac25e1377b74b0c1c915376ec1a037`,
as frozen prediction templates. Within each fixed model phase and
schedule the previous 120 resident outputs were identical across
observers and all challenges. No observations from this new panel
train the predictor. Keep the entire swap schedule as a separate
transfer test. For each new clock-arm run and absolute trial, predict
only if all phases compatible with the reference agree. Report correct,
wrong and abstaining targets by schedule, gap and direction. Compare
Count alone with Count plus DPC. Report phase classification separately
from resident predictions. Require more correct predictions, no more
errors and no more abstentions on both the pooled and swap panels,
at least one split Count key, and a successful paired control. Preserve
the 38 unresolved historical misses. The two equal recorded trajectories
in [sp_queue](sp_queue.md) have no such observer samples. Success
would still need a separate test of within-phase variability before any
lab consideration.
