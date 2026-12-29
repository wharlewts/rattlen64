# Equal-value stores expose hit metadata

An SW of an existing word can change byte provenance without changing
any data bytes. The [witness](repeat_hit_mask.rt) deliberately makes the
operand equal to the cached word, including a zero register arm. The
[MI_MODE tree](repeat_hit_mask-before.json) and the [accounting overlay](repeat_hit_mask-after.json)
gave identical responses for all 192 hits and 96 pairs of evictions.
Zero unresolved comparisons on this synthetic panel.

## What changes

For each of the four aligned offsets, a clean line starts with zero
written bits. A dirty line starts at `0x1111`, one prior write per
word. SW must preserve prior bits and mark every byte of its word.
The expected totals are four written bytes for the clean case and
seven for the dirty case. LW controls leave all bytes, dirty state and
mask intact. The test queries `byte_provenance` separately for every
byte. It distinguishes a written byte from an unwritten neighbor even
when both are dirty in the same cache line.

The 64-bit fill counter starts at its maximum. An I-cache miss must
wrap it to zero even on a D-cache hit. KSEG1 fetch and an I-cache hit
must leave it untouched. Check the writeback and invalidation counters,
the previous writeback address and validity, and both MI Repeat settings.

## What remains identical

After every SW the witness repeats the first step on a matched copy and
inverts all 16 written bits on the copy. This changes every provenance
answer while keeping the data intact. A second guest LW then evicts
the dirty line in both copies. With Repeat disarmed, the model writes
the entire 16-byte line. With Repeat armed, it writes the final eight
bytes four times across a 2 KiB wrap and consumes Repeat. Both copies
must match the full expected RDRAM and writeback state, including a
writeback count wrapping to zero. In this model the mask is metadata.
It does not select which dirty bytes reach memory.

## Scope

`I_synthetic`, NTSC 4 MiB, kernel mode, RSP halted, no controller or
pending interrupt. A 4096-byte zero ROM has SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`.
CPU, cache, MI and memory state are injected. One untimed instruction
for LW. Two instructions per copy for SW. No added axioms, guest
reachability or physical hardware claim. The full RDRAM comparison
does not test uninstalled memory.

Run `python3 -B repeat_hit_mask.py --crates /path/to/crates` here
against either recorded source tree. Run
`python3 -B -m unittest test_repeat_hit_mask` for the saved output
digests, negative controls and a host cross-check of the mask formula
on every 16-bit input and aligned word offset. The separate
[fault plan](mask_projection_plan.md) tests whether a changed
postcondition detects a metadata error.
