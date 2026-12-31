# C&C diagnostic extension

The initial matched VI 120 run reached device programming with no RDP
commands. Freeze this separate follow-up before execution. Keep the
same binary, experiment assumptions, ROM, empty input, CIC, TV, EEPROM,
8 MiB handoff, controller mask and default functional timebase. Change
only the horizon, testing 100,000,000 then 1,000,000,000 cycles or 10,000
VI interrupts, whichever comes first. Run both traced ordinary SRAM and
opt-in Flash modes at each horizon. No scorecard or classifier changes.

Require the prior controls and capture hashes, a rechecked 317-identity
inventory, identical C1 windows through the prior horizon in each mode,
exact trace event prefixes, and agreement of the ordinary billion-cycle
C1 projection with the historical P1-aware panel SHA-256
`b7e11abfde12a379883175a1437439df18299eb8bf1fabf39c944cb2f4850eab`.
Retain complete private logs capped at 512 MiB per run. Treat missing
terminators, counter reversals, ambiguous PI events and changed binary
or inputs as invalid. Compare VI, SP, RDP commands, syncs, first command,
first sync, P1 reads, supplied samples, exception-zero and confirmed
interrupt counters, stall and frame CRC observations separately. Retain
device command and DMA counts and the cycle of the last transfer as
diagnostic data. Report unchanged, failed or worse outcomes explicitly.
Never project a library total or claim save correctness from progress.
