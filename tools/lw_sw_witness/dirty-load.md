# Dirty LW with MI Repeat off

The [fixture](dirty_load.rt) fetches `lw $8, -4($9)` at KSEG1 physical
`0x1344` and loads from KSEG0 physical `0x2344`. A dirty victim occupies
slot 52. Its written mask contains only bit 0, but ordinary eviction must
copy the entire installed portion of the line. The writeback counter wraps
to zero. The fixture checks the writeback address, counters, all RDRAM,
MI mode, refill tag, dirty flag, cleared mask, all 16 bytes, all unrelated
lines, every GPR, PC advancement and exception and delay-slot flags.

| Case | Setup | Expected result |
|---|---|---|
| 0 | Disjoint victim at `0x4340` | All 16 bytes written back |
| 1 | Synthetic tag `0x100002` compares unequal to 2 but reduces to 2 for writeback | Refill and LW see the victim's bytes |
| 2 | RDRAM ends before `0x4347` | Seven bytes written back |
| 3 | Victim starts at `0x400340`, beyond 4 MiB | No RDRAM change |
| 4 | Victim starts at `0x1340` | LW executes before writeback overwrites the instruction |
| 5 | RDRAM ends before `0x2346` | No writeback bytes fit and LW reads `0x89AB0000` |

The [recorded output](dirty-load-results.json) identifies the console digest
and fixture SHA-256. All six baseline states passed. Twelve implementation
faults each produced exactly the expected differences, zero unresolved.
For three corruptions of the copy loop the absent writes in cases 3 and 5
must still have no observable effect. Case 1 must instead change memory,
refill data and the register result together.

These are bounded host tests. Each run starts from I_synthetic with no
controller input and k = 1 CPU step. The all-zero 4096-byte cartridge
buffer has SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`.
Pipeline timing, interrupts and MI Repeat are disabled. The RSP is halted.
No new axioms or hardware assumptions are used. The high tag bits and
shortened memory vectors are model boundary cases. They make no claim
about reachable console states.

Run with the Rattle compiler on PATH from the repository root.

```sh
python3 -B -m unittest discover -s tools/lw_sw_witness
python3 -B tools/lw_sw_witness/run_dirty_load.py
```
