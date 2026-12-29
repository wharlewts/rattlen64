# DP first submission I-cache control

Freeze before the first warm prefill experiment. The original
[reversal](dpedge-reverse-plan.md) left the 74 then 70 gap intact.
Use the even-length CLEAR, SET, SET, CLEAR panel and its original
scope, thresholds, observers and three model challenges. Compare two
new entry paths with exactly four CACHE Fill I instructions before
entering the original setup. Keep virtual addresses of the measured
instructions unchanged, including the START and END writes.

* Test fills lines 0x80000840, 0x80000860, 0x80000880 and 0x800008a0.
* Matched control fills the same number of unused lines at 0x80001440
  through 0x800014a0. These have different direct-mapped indices.

For each arm require 24 valid warm model jobs, no observer word
drift, unchanged linked measurement words, activity, FLUSH and guard
checks and successful recovery. Preserve every failure. No hardware,
no timing promotion and no new axioms.

At the 1024 CURRENT read predict service 47 yields 74 then 70 in
control and 70 then 70 in test. Service 42 should give 76 twice in
both arms. Predict MI.DP low in both short trials on each arm. Expect
four measured I-cache fills before or at the first 1024 CURRENT in
control and none in test. Expect no corresponding fills in the second
trial. Check early reads, RCP clocks and predicted arrivals independently.
