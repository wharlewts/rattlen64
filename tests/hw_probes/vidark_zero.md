# Pre-registration for the VI blank end-line diagnostic

This second analysis was specified **after** an invalid transport pilot
showed VI_CURRENT zero at the end of blank visits. That pilot and the six
earlier DP guard exits are excluded. Use one new batch of three normal
and three silent warm captures, NTSC 8 MiB, I_boot, no input, the same
[images and assembly](vidark.md), after successful DP SyncFull priming.
The original audit and eligibility rule remain unchanged. Retain failed
attempts separately. Require valid transport, fresh nonce, matching
source and observed capture dimensions for every accepted packet.

## One predeclared exception

Require exactly the eight original blank phase failures in each of the
six samples. Every blank end must be zero. Mixed behavior is inconclusive.
No synthetic end value is substituted. Independently verify all of the
following before scoring any observer.

- Entry, initialized buffers, restoration and DP checks must pass.
  Require all expected origins, all starts at half-line 80, and the
  requested mode before and after the loop with active mode restored.
- Active end half-lines must be even in 82–510. Each active conflict
  must end later than its matched active hot visit. Every blank visit
  must be followed by a successful new start gate. The last visit is
  active. The linked loop waits for 516 then 80 with video restored.
- Require the original data, marker, Count and tally controls. Additionally
  require hot tally 1,024 in both modes. Compare all raw digests and
  reconstruct drift, preserving all six observations in order.

If any gate fails, keep the full audit and report inconclusive without
scores. Otherwise use the [original five contrasts](vidark.md), observer
and CPU separation, cross-pass extrema and ±1,024 band. Predict positive
active and interaction contrasts and blank within the band in all four
comparisons. Retain mixed or straddling results as unresolved. Report
only paired Count observations conditioned on a zero blank end.
Blank elapsed phase, in-frame placement, scanout cessation and causal
attribution remain unknown. This analysis cannot convert any failed
original control into a regression pass.

Run the original offline audit first. Retain its JSON even when the
strict verdict is invalid. Use only a complete six-capture report from
that audit. The second command verifies its internal consistency. It
cannot authenticate capture transport by itself.

    python3 -B tests/hw_probes/vidark_zero.py "$STRICT_AUDIT" > "$CONDITIONAL"

An ineligible batch returns nonzero with an inconclusive report.
An eligible batch can still yield unresolved contrasts. Archive both
outputs with the original failed entry batch in a separate field.
