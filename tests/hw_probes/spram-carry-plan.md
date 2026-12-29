# Does the pre-loop RDRAM observer change the first dispatch?

The [initial experiment](spram-plan.md) classified 96/96 origins but
failed its prediction gate. Eight wrong ACKs appeared at trial zero in
repeat, phase zero. No later trial changed its store residue between
the old template and that new panel. Freeze this follow-up after that
result and before replay on new inputs. Timing remains UNPINNED.

Use the identical RDRAM observer with 0, 1 or 2 NOPs immediately after
the final Count read and before publishing the seven reference words.
These cover the three possible CPU cycle residues without altering
the measured routine. All added instructions lie in the three code
lines already filled. Compare each with the matched DPC_STATUS arm.
Check that the only changes to the payload are shifts of the seven
stores, return and delay slot into nearby zero words. The old reference
has its stores one instruction later than the first RDRAM version.
No selection of a favorable padding is allowed.

Use new offline challenges 15–18 in all three treatments. Keep every
other gate and scope assumption of the original plan. This gives 288
clock/status pairs and 27,648 scored clock-arm SP targets. Require
all signature, Count, paired trace, issue, reference, context and
control gates on each treatment. Report the original two classifiers
against the **same old templates**, including trial zero. Score pooled
and held swap separately. No fitting on any challenge in this test.

Test these predictions separately from the original scores.

1. All origins remain recoverable. All gates pass. Within each padding
   the references may differ across inputs or boot images. Predict
   identical origin classifications across pads for every paired key.
2. All timing effects on timed-store issue residues relative to
   [the original templates](spref-followup.json) remain confined to
   absolute trial zero, as do deviations in resident observations.
   At least one first-trial residue changes across the three pads.
   Check every trial in each arm. Record the first counterexample if
   later fields differ.
3. Evaluate an independent conservative rule. Use the Count-only vote
   at trial zero of every schedule, direction and phase. Use the joint
   signature thereafter. Retain all abstentions and failures. Compare
   with Count-only, requiring strictly more correct predictions, no
   additional wrong or abstaining predictions in every treatment both
   overall and on swap. The original all-trial joint forecast still
   stands and fails on any added error.

This test cannot resolve the three divergent physical observations,
prove any hardware phase classification or justify a lab run.
