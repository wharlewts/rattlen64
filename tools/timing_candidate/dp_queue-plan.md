# Local queue invariants for the corrected 23/42 overlay

No behavior or parameter changes. One local function call on symbolic
model inputs. No ROM, boot, controller or guest horizon, hardware
inference or added axiom. Timing remains UNPINNED.

Check empty initialization, a bounded age and non-increasing depth at
retirement, one exact pop at age 41 with positive depth, pre-retirement
and PipeSync interrupt isolation, SyncFull MI and counts, and capacity
under admission from a valid prior depth. Check preservation through
tick_rdp on nonempty bounded queues, including frozen state. Extend to
empty queues separately if the raster paths can be framed. Preserve
the distinction between transition lemmas and a reachability theorem.
Directed faults should change depth, age, queue order or IRQ behavior.
Record prover failures and any cases left open.
