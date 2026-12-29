# Cached instruction fetch with D-cache replacement

The [host fixture](cached.rt) executes one untimed `N64::step` per
synthetic state. It covers LW and SW with either a KSEG0 I-cache hit or
a valid tag mismatch requiring a fill. Each combination uses these four
D-cache states at index `0x34` for data address `0x80002344`.

| Path | Valid | Dirty | Old tag | Physical PC | Expected writeback |
|---|---|---|---|---|---|
| clean | yes | no | 4 | `4344` | none |
| invalid | no | yes | 2 | `4344` | none despite a matching stale tag |
| dirty | yes | yes | 4 | `4344` | `4340–434F`, including the instruction |
| alias | yes | yes | `100002` | `2344` | `2340–234F`, including instruction and data |

Addresses and tags are hexadecimal. The fourth path is a second witness
for each dirty cell. Its synthetic tag mismatches tag 2 but reduces to 2
when computing the writeback address. No hardware reachability is assumed.

The instruction is `8D28FFFC` (LW r8), `AD28FFFC` (SW r8), or
`8D20FFFC` (LW zero). The other fetch
source holds the opposite opcode. On an I-cache fill, all 32 expected
bytes come from **pre-step** memory. On a hit the whole I-cache must
stay unchanged. Dirty eviction overwrites the instruction in RDRAM while
the I-cache retains the fetched word.

LW r8 must load `FFFFFFFF89ABCDEF` or, on alias, `FFFFFFFF81234567`.
LW zero leaves every GPR unchanged while filling the same line as LW r8.
SW must store `55667788` to lanes 4–7 with written mask `00F0`.
On alias its other 12 lanes must be victim bytes. All three leave
a full victim copy in RDRAM on dirty eviction despite the initial
written mask of 1.

The checks cover every GPR, PC pair, delay and exception flags, HI/LO,
FPRs, FCSR, LL bit, TLB, Status, Config, public RSP fields, both cache
arrays, event counters, writeback metadata, MI mode and all RDRAM.
The private RSP load history and other device and COP0 fields are outside
the checks.

## Replay

Run in this directory with cargo-rattle available.

```sh
python3 run_cached.py > /tmp/cached-results.json
diff -u cached-results.json /tmp/cached-results.json
python3 -m unittest discover
```

The [runner](run_cached.py) changes one implementation site per temporary
copy. It checks the exact 24 rows before recording stdout SHA-256 and
grouping affected states by their failed fields in the [report](cached-results.json).
The tree digest covers console sources including specifications.

All 24 baseline states passed. All 18 controls matched their predictions
on every state, including unchanged rows. Fetching from the wrong source
swaps LW and SW only on the selected fetch path. Sampling data before
writeback affects just the six aliases. Updating cached instructions
during writeback affects all twelve dirty states. Skipping loads to zero
loses eight fills. Dropping the SW payload affects just eight stores.
Keeping the victim’s last byte is invisible on the six aliases and
corrupts the other eighteen refills. A wrong D-tag forces repeat misses
on later byte accesses and additional dirty evictions on stores.
Each state has separate
faults for its fetch path, operation and replacement path.

Scope is I_synthetic, k = 1, NTSC 4 MiB, zero-filled 4096-byte cart
placeholder (SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`),
no program ROM or controller input, kernel mode, aligned
accesses, interrupts disabled, halted RSP and MI Repeat off. Zero unresolved
comparisons in 456 host observations. No hardware, timed execution,
new axioms or kernel acceptance claims.

## Proof sensitivity

Run the [proof driver](prove_cached.py) separately from the native fixture.

```sh
python3 -B tools/lw_sw_witness/prove_cached.py --workers 4 --jobs 4 >proof-check.json
```

The [recorded diagnostics](cached-proof-results.json) separate failed
proofs from search limits. Both unmodified owners built successfully.
All 18 edits produced at least one direct proof failure, 13 in cache
and five in n64. Some are caught by lower-level contracts before the
step proof is reached. In particular, the frame and PC controls each
produced 15 direct failures and 11 limits. Of the eight new proof sites
for each of these two controls, three produced direct failures and five
reached a limit. A limit alone receives no credit. The independent
native checks above identify actual wrong results.
