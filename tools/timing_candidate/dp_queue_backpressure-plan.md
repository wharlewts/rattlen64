# Full queue on the retirement edge

At depth 26 and age 41 the model already gives depth 25, zero age
and shifted markers after one unfrozen tick. Extend that implication
to show CURRENT and the issue divider are unchanged. The existing
queue contract alone would allow CURRENT to advance and discard the
waiting command. A full-queue pop should instead leave it pending
for reconsideration at the next tick. Do not require a specific
opcode, source, age of the waiting command, or DMA state.

This is a local symbolic model step, no guest ROM, controller, guest
horizon, reset class, new axiom or hardware assumption. All timing
remains UNPINNED.
