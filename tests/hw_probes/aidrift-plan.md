# One common change in bus phase

The [first-beat calculation](aiservice.md) found no matching phase
at both 2404 and 2411 in paused repeat 6. Keep every per-window
threshold and test two changes to the shared schedule. Keep timing
UNPINNED, the ten historical differences unresolved and all previous
domains, images, budgets and assumptions. No device runs or axioms.

1. Apply a signed whole-CPU-clock phase displacement to all windows
   after **one** boundary between 2404 and 2411 inclusive of the
   boundary immediately before 2411. Test all seven boundaries as
   separate alternatives. All earlier windows retain the original
   phase. Bound the displacement to 5,958 clocks in each direction,
   just short of one line. Sweep until the first match for each
   direction or the bound. Report per-boundary minima and phase
   counts there. Hold both absolute edge residues coherent with
   elapsed time. The previous zero-shift ruling must reproduce.
2. Independently test gradual drift of the schedule, with zero shift
   at 2404 and an offset proportional to the elapsed trigger clocks
   at each later trial. Use integer parts per million, rounding the
   resulting CPU-clock offsets to nearest with ties away from zero.
   Test up to 1,000 in each direction. Report the nearest match by
   sign, or no match in range. Do not combine with the step change.
3. Retain all 18 windows, both lanes, both read conventions, all
   eight schedule variants and both levels of controls. The original
   normal and silent waits use distinct absolute model clocks.
   Score only the silent jobs corresponding to this physical pair.
   A trial with no eligible beat contributes no phase restriction.
   Keep the queue state and local sample times fixed as before.
4. Predict no change of at most 12 CPU clocks, or up to ten parts
   per million, suffices. Predict a step shorter than half a line
   can support both anomalies with video enabled and all controls
   intact. A solution is a synthetic timing witness only. Do not
   attribute this to measured clock drift or calibrate any model.
