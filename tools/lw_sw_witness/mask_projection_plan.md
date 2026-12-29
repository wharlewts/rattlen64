# Hit metadata fault experiment

Use the preserved MI_MODE tree and its hit accounting overlay, each in
a temporary copy. Do not modify console sources outside scratch. Pin the
plan before testing. Static scope and model consistency only.

Six counter wrappers each promise the original corresponding LW or SW
hit statement. Add a branch-free fill_count low-bit flip after one
`N64::step`. Separate the five newly specified cases from KSEG1 LW,
which already preserves the entire cache. Predict that the five edits
pass together before and fail in all five named wrappers after. KSEG1 LW
should fail separately on both versions.

In a third fault build, use three SW wrappers with the identical hit
statements specialized by an extra `line_index va ≡ 127` premise.
Clear the post-store written mask for existing slot 127. The premise
is essential. A fixed edit to another slot could violate the prior
frame for unrelated lines. Predict prior acceptance and three named
refusals after strengthening. Each tree also needs a positive baseline
with all nine wrappers and no implementation faults.

Count build outcomes separately from named failing goals. A partial
failure, unrelated diagnostic, missing baseline, timeout or tactic limit
cannot establish the prediction. Run the equal-value store witness
in every build. A counter fault must change only the first counter
check and the downstream counter check on subsequent eviction if any.
A mask fault must change the D-cache and provenance checks on every
SW hit while leaving both eviction checks intact. All comparisons use
the same 192 synthetic hit inputs and 96 paired evictions.
