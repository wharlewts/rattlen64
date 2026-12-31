# Offline paired bank test

Use the [Wave 5 projection](../../docs/validation/wave5-vi-bank-conflict.md)
unchanged at 0091d7af6ed1d68b3e07af519871b87e374ed70a. Freeze the
[band table](../../docs/validation/wave5-vi-bank-conflict.json) before
joining observations. Each band spans all 17,875 initial phases. For
differences, subtract at the same simulated phase before taking extrema.
The archive identifies visits and repeats but gives no initial tick.
Do not select a best phase, fit a parameter or infer a tick from a sum.

Use visit 2011 as diagnostic and 2015 as replication, both already seen.
Train on neither. For each visit use repeats 1–3 once each.

* For each of a, b and p at offsets 0 and 8, predict the archived paired
  sums independently under blank and active projections. The projections
  reuse the same trials. Hot predicts 18,432 (20,480 padded). Miss predicts
  98,304–100,684 blank and 98,304–98,428 active, plus 2,048 if padded.
* Pair VI active and blank by visit, state and repeat. Predict zero hot,
  −2,354 to 3 at bit 13 and −2,763 to 617 at bit 20. Require positive
  bit-13 effect with a strictly positive predictive band. Score inclusive
  membership separately from sign. Keep the historical 16 conflict
  contrasts visible alongside the 12 identifiable ones. Assign no
  identities, observations or credit to the remaining four.
* Reject any miss among 36 hot and 36 conflict trials per projection,
  six VI hot differences, six bit-13 and six bit-20 differences, or an
  unresolved or wrong bit-13 sign. Retain each signed distance from the
  nearest band edge outside the band (observed minus edge), zero inside.
  Reject altered inputs, missing or repeated trials and mismatched receipts.
  Keep admission open pending independent evidence even on full coverage.
