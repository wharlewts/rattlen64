# Where the second marker comes from

The [opcode overlay](dp_queue_opcode.patch) adds eleven postconditions
and AnTT proofs on top of [occupied marker validity](dp_queue_bits.md).
It changes no executable statements or timing. The scope is a symbolic
command fetch on the model. No ROM, controller, guest horizon, reset
mode, additional axiom or silicon assumption. Timing stays UNPINNED.

## Scope

For a clean queue with current depth at most the pre-retirement depth
and the latter at most 26, consider a fetch that increases depth by
two. The next address, computed by wrapping 32-bit addition of eight,
must be strictly below END. The selected second byte uses these rules.

1. Align the second address down to a multiple of eight and retain
   the low 24 bits.
2. Read from the selected source. On XBUS use the low 12 address
   bits in SP DMEM. Otherwise use the 24-bit address in RDRAM.
   An absent byte reads as zero.
3. Keep the low six bits of the first byte in this big-endian word.
   Opcode 41 means SyncFull and sets the second marker. The only
   other admitted opcode is 39, SyncPipe, which clears it.

The new contracts expose the leading byte through the 32-bit read,
the 64-bit read and the opcode extraction. The arithmetic lemma in
the preceding overlay supplies the shifted packet value. The second
marker is read as its upper bit. This implication describes a
successful two-word admission. It leaves the question of when a
packet is accepted open, along with GPU execution, arbitration and
real hardware timing.

## Validation

The first draft used the wrong generated name for the first
`sync_kind` clause. That iteration failed. The corrected proof
uses the unnumbered `returns` goal. The overlap development proof
with [terminal admission](dp_queue_terminal.md) included succeeded
in 55 steps including 33 reused, with zero unresolved obligations.
This depends on the compiler, development checker and proof kit.
Independent kernel replay is separate.

The [independent projection](test_dp_queue_opcode.py) exercises
4,096 source reads and 8,192 admissions. It varies all 256 leading
bytes, both sources and eight alignments around DMEM wrap, using
nonzero tails and distinct data for each source. END equality and
the out-of-range fallback have separate checks. The projection
simulates the helper inputs, including unaligned addresses, and
makes no claim that all of them occur at the public interface.

The source inventories passed static proof hygiene with zero
violations. The overlap fingerprint is
`85e317015cfdedd4d662585d0053eb95d11ae902372d754daac6406c49eea8f1`.
The wait-first fingerprint is
`2a3d96cac62b6302ffc665940d56182b911e7513871d344e1a63c2f8b339b1c7`.

For reproduction apply through `dp_queue_bits.patch` first, then
run these commands from the project root in a disposable checkout.

```sh
p=tools/timing_candidate
git apply "$p/dp_queue_opcode.patch"
(cd "$p" && python3 -B -m unittest test_dp_queue_opcode)
(cd crates/n64 && ANTT_CACHE_DIR="$(mktemp -d)" cargo-rattle prove -j 4 --no-unfold --no-cache)
```
