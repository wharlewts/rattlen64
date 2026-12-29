# Frozen partial-command window predictions

Test the unmodified DP sequences from devchecks and devchecks2 against
the corrected 23/42 queue. Use direct tick_rdp calls. Warm/cold state
does not apply. I_synthetic, NTSC 4 MiB, empty ROM SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`,
halted RSP, no guest instructions, controller input or new proof axioms.
Each fixed advance uses the same h, sampled at every integer from 63
through 128. Preserve the original tests. Timing remains UNPINNED.

Without a PipeSync prefix predict the triangle waits at edge 25.
After END extends the list, the triangle issues at 25, SyncFull enters
at 27 and retires at 69. Predict whole-test passes at 69 through 128.

With the prefix, expect admission at 25, retirement at 67, then partial
decode at 69. Compare the DUT and peer across the idle and frozen
holds. After extension and release expect the same 25/27/69 sequence
relative to rearming. The uninterrupted reference executes the triangle
at 69, admits SyncFull at 71 and retires it at 113. It advances only h
times. Predict readiness, unchanged idle and matching freeze at h>=69,
and full reference equality, resumed and once at h>=113. Require all
four prefix paths including both frozen extensions to agree.

Add an uninterrupted reference for the unprefixed test, record exact
fields before and after each phase, and retain all intermediate edges at
h=128. Advance one extra h after the final check for the unprefixed case.
Require exactly one triangle, one SyncFull, the intended prefix count,
zero residual queue and stable idle state after completion. A final
extra h after MI.DP acknowledgement must not reassert IRQ. Maximum
seven sequential advances of 128 edges on one instance. Report failures
without moving the endpoints. No hardware or model edits.
