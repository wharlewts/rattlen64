# MI Repeat synthetic boundaries

All 84 rows passed on the [recorded tree](repeat_boundaries-results.json).
This is an executable check of injected states, separate from the guest setup
paths in [repeat_paths.rt](repeat_paths.rt). The synthetic tags and byte-length
RDRAM vectors need no guest reachability assumption. These rows establish no
silicon or timing result and add no proof obligations discharged.

Each row executes a single untimed `N64::step` with a dirty victim at slot
127, Repeat armed for 32 bytes and a KSEG0 access at physical `0x27F4`.
Every case crosses LW/SW, register zero/register 8 and KSEG1 fetch/KSEG0 hit/
KSEG0 miss. The other opcode sits in the unused fetch source. Even an LW
to register zero must evict the victim. SW from zero must allocate four
zero bytes. The checks compare all GPRs, PC progression, both cache arrays,
writeback metadata, counters, all installed RDRAM and MI mode.

| Case | Synthetic condition | Installed bytes before / after 2 KiB wrap | LW to register 8, low word |
|---|---|---|---|
| 0 | Victim tag `0x100002` aliases refill on writeback | 16 / 16 | `8596A7B8` |
| 1 | Same alias, only six bytes of the line installed | 6 / 16 | `85960000` |
| 2 | Only six victim bytes installed | 6 / 16 | `12233445` |
| 3 | Partial refill and absent victim | 0 / 0 | `12230000` |
| 4 | Full refill and absent victim | 0 / 0 | `12233445` |
| 5 | Victim base `0x03F007F0` outside Repeat aperture | 0 / 0 | `12233445` |
| 6 | Disjoint full control | 16 / 16 | `12233445` |

Case 1 catches filling before writeback and stopping at the first absent
byte. Cases 4 and 5 distinguish consuming Repeat without an installed
destination from leaving it armed above the aperture. Case 5's mode
check exceeds the conditional memory and mode guarantee in the contract.

Scope is `I_synthetic`, no controller input, horizon one, halted RSP, kernel
mode, no pending interrupts, no extra axioms, zero unresolved baseline
rows. Initialization uses 4096 zero bytes as a dummy ROM, SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`.
The witness then explicitly injects CPU, cache, MI and memory state.

Run `python3 -B repeat_boundaries.py` here with cargo-rattle to regenerate
the report. Run `python3 -B -m unittest test_repeat_boundaries` to check
the recorded rows, rejection of malformed output and independent
reconstruction of the expected installed byte counts and signed loads.
