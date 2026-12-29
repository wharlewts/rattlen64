# Phase 6 branch test protocol

Freeze the 288 image hashes and predictions before any ordinal 23 run.
This model-only experiment targets the previous phase 6 collision at
the first dispatch. The 120-trial repeat loop is unchanged except for
one resident instruction before the timed store. Reuse the [polarity
panel](sp_polarity.md) and its gap 17, 18 and 19 windows. Pair clock
and status for every schedule, delay, reporter, origin and policy.
Only origin 6 is in scope. Keep all other settings of the earlier
warm panel. No claim about physical devices or a hidden phase.

Use the original four NOPs as a control. Add a taken branch in place
of the first NOP with three destinations. Count the delay slot. Skip
zero, one or two NOPs and keep the store and sample PCs unchanged.
The zero-skip branch must reproduce the original issue sequence and
early bits to accept the timing comparison as a length-only test.
Check raw reference equality separately because the primer can differ.

Predict the first store issue residue by subtracting six ticks per
skipped instruction modulo nine from the frozen polarity table.
For every first assertion or ACK use the existing queue deadline
formula. Require all paired clock/status gates and publish all failures.
Score the following independently.

1. Issue residue and IP2 should match every first-read forecast,
   including both reporters. The gap-17 and gap-19 bits should be
   unchanged. At matched gap, policy, reporter and padding the two
   polarities should be complements.
2. In guest delay order 0, 1, 2, gap-18 ACK should give 111 on both
   policies in both controls. One skip predicts 101 under overlap and
   000 under wait-first. Two skips predict 010 under overlap and 111
   under wait-first. This test is specific to origin 6.
3. Compare the full resident bit vector between policies at each
   displacement. Do not apply the first-store formula to later trials.
   A difference later cannot rescue a failed first-dispatch forecast.
