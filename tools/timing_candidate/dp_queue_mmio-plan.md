# Queue preservation at the public DP boundary

Build on [the corrected queue proof](dp_queue.md), changing annotations
and proof data only. Restrict the domain to N64 initialization followed
by the five public functions in rdp_ops. Check the following local
invariant under symbolic inputs.

* Queue depth is at most 26.
* Age is below 42.
* Empty queues have age zero.

Use the existing zero initialization and exact mirror frames. The
read-only MMIO interface has an immutable receiver. Require both the
direct command drain and every MMIO write, at any offset or value, to
preserve depth, age and queued SyncFull bits. Exclude the transfer
divider from that frame. Tick needs the empty-age relation in addition
to its prior bounds. Test changes that corrupt an idle age or queue
fields on a direct drain or MMIO operation.

No claim about arbitrary state mutation, whole-machine stepping,
source provenance, clean high bits or liveness. No ROM, reset mode,
controller domain or guest horizon applies. No new axioms. Timing
stays UNPINNED and no hardware sessions are involved.
