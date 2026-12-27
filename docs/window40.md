# Windows 40, 43 and 44 — local transition contracts

These contracts compare executable mask, shift and branch logic against
arithmetic field definitions, interval tests and equalities over old and new
state. They add no executable behavior or project axioms. Each claim covers
one helper call for all inputs satisfying its declared requirements on the
x86_64-linux target. ROM hash, controller input, boot domain and frame horizon
do not apply. There is no game search or silicon equivalence claim.

## Window 40 — SP DMA and cache

- The SP request specifies 1–512 eight-byte units per row, 1–256 rows and
  an aligned skip. The completion helper aligns and truncates both addresses,
  mirrors the skip and terminal length into both length registers, clears
  busy and full, and preserves status and PC.
- Row and byte loop invariants preserve RDRAM contents on SP reads and
  RDRAM length on SP writes. Writes preserve both SP memory banks. The
  bank store preserves the unselected bank. These checks leave the exact
  transferred byte sequence and row log for separate validation.
- Cache line reconstruction combines a 20-bit tag with the low index bits.
  TagLo contracts specify the tag, valid and dirty bits in both directions.
  The backing byte helper changes only its addressed byte, leaves the whole
  slice unchanged out of bounds, and preserves length. The paired read
  returns zero out of bounds. Cache replacement timing remains open.

## Window 43 — DP command stream

The command length contract covers every opcode alias modulo 64. Triangle
length adds depth, texture and shade contributions to four base words.
Texture rectangles use two words. The other commands use one. The contracts
also cover START and END latching, selected image and scissor fields,
SyncFull and IRQ state, and dispatch counters. Idle and partial dispatch
preserve the aligned cursor and execution count. Pixel coverage and VI
filtering require separate evidence.

## Window 44 — COP0 transitions

Count advances modulo 2^32. Compare hits use the forward interval open at
the old Count and closed at the new Count, including wrap. Starting on
Compare requires a full revolution to hit it again, beyond a single u32
delta. A hit sets IP7 and preserves all other Cause bits. The PClock helper
toggles phase and advances Count only on the second half. Random decrements
or reloads 31 at the Wired boundary. The separate six-bit counter wraps
modulo 64. These contracts assume the existing call ordering and do not
calibrate instruction costs or interrupt delivery latency.

## Replay

Run `cargo-rattle prove --no-cache` in each of `crates/bus`, `crates/cache`,
`crates/rcp_dma`, `crates/rdp` and `crates/cop0_tlb`, each with a fresh
`ANTT_CACHE_DIR`. Library checks are intermediate evidence. Use the repository
clean-room audit for independent kernel replay and mutation checks on the
integrated revision.
