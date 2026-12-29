# Occupied SyncFull markers

The [optional annotation overlay](dp_queue_bits.patch) extends the
[local queue contracts](dp_queue_mmio.md) with six postconditions
and an arithmetic lemma. The exact overlap tree fingerprint is
`f9a2b8928bcb586646a85419be1dfde12792ab9a985a6ea057cd0ce1cd89e49e`.
The wait-first fingerprint is
`18be517036d86dda10e240de16fd37ee7911a7e97443d91b469a7c18d2f29c4b`.
Both trees passed the static hygiene check with zero violations.

The queue stores one bit per pending sync. A set bit marks SyncFull
and an unset bit marks SyncPipe. If an empty queue had a stale bit
in position zero, admitting SyncPipe with a bitwise OR would leave
that bit set. The head would later retire as SyncFull and raise
MI.DP incorrectly. The model therefore needs a bound on the bits as
well as the depth.

## Checked implications

* Initialization from the preceding overlays gives depth zero and
  bits zero. Every tick starting with depth at most 26 and
  `bits < 2^depth` preserves both bounds. The other public DP
  operations preserve the two fields.
* Popping the head preserves the bound. Fetch without growth leaves
  the bits unchanged. For a clean queue with current depth at most
  the pre-retirement depth and the latter at most 26, fetch preserves
  the old low bits. If it adds commands, the first new bit is set
  exactly when the supplied first opcode is 41.
* The arithmetic lemma covers packets of any width that fits the
  remaining capacity. Shifting and ORing the packet leaves the older
  bits intact, returns the packet as the high quotient and introduces
  no bits outside the new depth. A second Full must count as part
  of a two-entry packet. The helper contract for `is_sync` rules out
  a rejected Full.

The initial attempt left two unresolved fetch obligations. Supplying
the arithmetic lemma and reading the new marker via quotient then
remainder discharged both. The overlap library development check
reported 55 steps including 32 reused, zero unresolved. This relies
on the compiler, proof kit and development checker. No new axioms.
Independent kernel replay is a separate gate. The scope is symbolic
DP calls without external field edits. No ROM, reset class, controller,
or guest instruction horizon applies. Timing remains UNPINNED.

The first opcode is a parameter. This overlay leaves the relationship
between fetched memory and the second marker outside its contract.
It also leaves command progress and hardware IRQ timing open.

## Reproduction

Apply through `dp_queue_mmio.patch` as in the preceding overlay.
From the project root run the following in a disposable checkout.

```sh
p=tools/timing_candidate
git apply "$p/dp_queue_bits.patch"
(cd "$p" && python3 -B -m unittest test_dp_queue_bits)
(cd crates/n64 && ANTT_CACHE_DIR="$(mktemp -d)" cargo-rattle prove -j 4 --no-unfold --no-cache)
```

The Python projection covers 5,394 cases across all allowed depths,
including single markers at every position, alternating patterns,
all zeros and all ones. It compares a list of expected completions
against packing and draining a 32-bit word. It includes possible
same-tick pops and checks capacity before retirement. The projection
uses representative prefixes and a ready issue slot, with no model
execution or claim about scheduling.
