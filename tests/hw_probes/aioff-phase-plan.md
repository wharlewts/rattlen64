# AI trigger phase follow-up before replay

The first [AI offset study](aioff.md) observed trigger completion
residues 0 and 2 modulo three. All 144 first loads ending at +37
reported a nonempty descriptor despite an empty post-step queue.
Test the sampling explanation with a new pre-trigger phase control.
All timing remains UNPINNED. Keep the first study and its archive intact.

Add an eight-word block after the cache fill and SYNC, before computing
the JR destination. A branch with a NOP delay slot enters 0, 1 or 2
extra NOPs. Only the branch displacement changes across the phase arms.
Keep the same data, hold, trigger and first-read order permutations and
observe all 24 post-trigger offsets. Check complete linked instructions
and pairwise layout before replay. Shift all three new trigger PCs and
load PCs one I-cache line later than the original experiment.
Use three new deterministic challenge ordinals 4–6 for each offline
comparison. Scope and guards remain those of [the first plan](aioff-plan.md).
This is 48 synthetic images across two warm pipeline model builds
and three challenges. There are no silicon scores or new assumptions.

1. Predict all three trigger residues and a first load at +23 clocks
   somewhere in this panel. Test the stronger proposition that adding
   an instruction also advances each corresponding trigger by one
   modulo three. Count phase collapse or deviations as well as successes.
   The same shift recurs every trial, so the carry-in is not held fixed.
2. Predict the first register still active exactly when the load ends
   at +37 or earlier. Require all second samples idle or zero length.
   Test both writes, both orders, both holds and both read models.
   Count errors in the post-step shortcut separately.
3. The earliest possible distinction between phase arms is offset
   15. At 15 NOPs, the first load can end at +37 or +38, depending
   on alignment. Predict at least one old/new split there and no
   splits elsewhere. Report observer effects and retain exceptions.
   No new service constant is fitted. Do not change the old hardware
   comparisons based on a synthetic trace.
