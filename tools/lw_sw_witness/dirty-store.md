# Ordinary dirty victim on SW

This [one-step fixture](dirty_store.rt) exercises a KSEG1 instruction
fetch and KSEG0 store. The index is 511. The victim has only byte 0
marked written, but eviction must transfer every installed byte. The
store writes `55 66 77 88` to physical lanes 8–11, leaving a dirty tag-1
line with mask `0x0F00`. Both event counters wrap to zero. All other
cache lines, MI mode and GPRs must remain unchanged. The fixture also
checks PC advancement, delay-slot and exception flags, RDRAM, last
writeback address and validity, and the invalidation count.

| Case | Victim base | Expected RAM effect |
|---|---|---|
| 0 | `0xFF0` | All 16 bytes written back |
| 1 | `0x1FF0` | All 16 bytes written back before allocating the same physical line |
| 2 | `0x2FF0` | Only seven bytes fit |
| 3 | `0x400FF0` | No bytes fit |

In case 1 the synthetic tag `0x100001` mismatches tag 1 but reduces to 1
for writeback. The twelve untouched refill lanes must contain victim
bytes. RDRAM must still hold the entire victim, including the four
lanes subsequently written in the cache. The unusual tag in case 1 and shortened
backing vector in case 2 test model boundaries. They are not hardware
reachability claims.

[Results](dirty-store-results.json) identify the source and fixture
digests. All four baseline states passed. Sixteen implementation faults
produced exactly the expected differences, zero unresolved. The three
faults affecting only copied bytes must remain unobservable in case 3
and corrupt both memory and the refill in case 1.

Each run is an I_synthetic host test, k = 1 step, no controller input,
pipeline timing off, RSP halted, interrupts disabled, MI Repeat off.
The 4096-byte zero cartridge buffer has SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`.
It adds no axioms or silicon assumptions. Reproduce with Rattle on PATH.

```sh
python3 -B -m unittest discover -s tools/lw_sw_witness
python3 -B tools/lw_sw_witness/run_dirty_store.py
```
