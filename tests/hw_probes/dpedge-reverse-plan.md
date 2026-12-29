# Matched order reversal

Follow the [first experiment](dpedge-plan.md). Keep inputs, list lengths,
offsets, startup, service, reset and control checks identical. Invert
CLEAR, SET, SET, CLEAR into SET, CLEAR, CLEAR, SET at the same instruction
sites with two changed immediates. Change only the corresponding guest
expectations and retain the ordered sample and recovery schedules.

Freeze before the reverse jobs. Service 47 previously gave CURRENT at
74 commands for the first short trial, then 70 on the next at iteration
1024. Predict the readings remain 74 then 70 after reversing FLUSH.
The competing latch hypothesis predicts 70 then 74. Preserve any other
outcome. Predict 70 for both long trials at service 47. At service 42
predict the same 1024 readings as before, namely short END then 76 for
either long length. Require MI.DP low throughout that sample.

At iteration 1280 predict END and IRQ low for all lengths and both
services, except length 84 at service 47 where CURRENT remains at 82
with IRQ low. By 2048 predict END and MI.DP high throughout. Compare
all sample triples ignoring only the intended FLUSH latch bit. Score
any boot, transport or alignment sensitivity separately. Compare with
the first image on each exact challenge. No physical claims.
