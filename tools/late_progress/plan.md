# Late progress comparison

Frozen 2026-12-31 at 14:49 UTC before diagnostic runs. Preserve the historical
C1 decisions including the 300 consecutive VI repeats of PC and origin.
Keep synthetic 8 MiB ROM-specific IPL3, controller 1, original TV, pad and
EEPROM. Use the 317-input inventory. Retain separate default-mode 20M and
1B runs with the normal 10,000 VI bound. Compare stripped ordinary output
byte for byte to the fixed 42-case panel at both horizons. Require exact
diagnostic prefixes through every complete VI. Finish the short panel first.

* Use Chameleon Twist, FIFA Soccer 64, Jet Force Gemini, Mickey's Speedway
  USA, Resident Evil 2 and Yoshi's Story. Use Super Mario 64 and Mario
  Party 3 (16 kbit) as active controls.
* Locate the first repeat base and compare with the last SP launch, DP
  command, full sync, PI, SI and successful P1 response through the horizon.
  Later work falsifies permanent loss at the repeated sample. Examine SP
  halt and break, DPC current and end, freeze and pending interrupts.
* Check for a CPU self-branch in the interval using delay-slot state and
  branch target. Distinguish an interruptible idle loop from exclusive
  spinning with VI assertions, accepted VI sources, acknowledgments and
  controller traffic. Trace noninterrupt EXL entries landing on vectors.
  A serviced interrupt need not imply a correct handler. An exception
  preceding loss alone cannot identify a faulty instruction.
* Where P1 replies persist after a repeat stamp, compare a separate pad
  intervention from the next VI, alternating Start and neutral every 30
  VIs, against the original run. Require a successful response with Start
  before inferring input exposure. Record any resumed graphics production
  versus ordinary. This test covers only that stimulus.
* Keep host traces private. No new thresholds, scores, hardware claims or
  inferences of guest intent from inactivity.
