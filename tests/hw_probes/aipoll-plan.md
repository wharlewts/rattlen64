# Held controls for AI polling before counterfactual replay

Use the original archived images and all eight warm pipeline jobs
from [carryover](aicarry.md). Preserve the ten differences. Do not
select a timing change. No new guest, console run or proof assumption.
Use all 30 zero and 18 paused windows, including unselected 2405 and
2412 as held controls. Hold STATUS, MI.AI, every other snapshot and
device progress fixed while querying LEN at a different instant.

1. Enumerate integer LEN latch shifts from −16 to +16 model clocks,
   strictly between STATUS and MI. Predict an earlier read can give
   the observed +8 in each target window. Predict no shared shift
   reproduces an affected capture with every other field intact.
   Test shifts per capture and per target. Check normal and silent
   observations against the matching model job only.
2. Separately sweep all 2927 DAC phases at the original read clocks,
   holding post-submit or post-enable occupancy, timer and queue fixed.
   Predict none produces an isolated +8 in these six cases. Compare
   STATUS and MI, and require any successful phase witness to converge
   in all other state by the next sample before counting it as isolated.
   Treat this as local sensitivity only. DAC changes that alter the
   prior descriptor or the future are outside this test.
3. Check the independent per-clock rule against archived snapshots
   and split the holdout counts by lane and image. Do not count the
   same physical observation twice. Scope stays warm I_boot NTSC,
   8 MiB, no controller, 50 million steps per leg. Timing UNPINNED.
