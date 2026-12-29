# Optional occupied-bit proof target

Preserve the exact queue MMIO candidate. In a separate annotation-only
experiment, require the compact queue bits to be below two raised to
the occupied depth. A zero-depth queue must therefore have no stale
SyncFull markers. A pop must preserve this bound. Admission into a
valid queue must preserve all older occupied bits and append the first
new indicator at the previous depth. Attempt the two-word case as
well, keeping second-opcode provenance separate if it needs a new
memory contract. Earlier bounds and public MMIO frames stay in force.

The domain is local symbolic initialization and operations in rdp_ops,
without a ROM, guest horizon, controller, reset class, new axiom or
hardware inference. Timing stays UNPINNED. Record all outstanding proof
obligations and keep the established queue overlays unchanged.
