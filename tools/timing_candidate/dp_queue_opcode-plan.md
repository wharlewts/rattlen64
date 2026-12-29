# Second sync marker provenance

Keep the occupied-bit overlay fixed. In a separate proof experiment
tie the second marker of a two-command admission to the actual opcode
byte in either XBUS DMEM or RDRAM. Start with the memory selection,
alignment and zero-fallback rules already used by the RDP. Require
the observed second word to be before END. The second marker must
be one exactly for opcode 41 and zero otherwise. When two commands
are admitted the second opcode must be either 39 or 41.

Only annotations and proofs may change. No guest ROM or controller,
guest horizon, reset class, new axioms or hardware inference. This is
a local symbolic statement about fetch and the memory available at
admission time. Timing stays UNPINNED.
