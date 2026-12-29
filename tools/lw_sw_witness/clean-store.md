# Untimed SW allocating a clean line

The [fixture](clean_store.rt) executes one `sw $8, -4($9)` per fresh state.
KSEG1 fetch at `0xFFFFFFFFA0001000` reads `0xAD28FFFC` despite a NOP in
the corresponding I-cache line. The destination is in KSEG0 at physical
`0x1FF0` plus offset 0, 4, 8 or 12. D-cache slot 511 starts valid, clean
and tagged 0. The expected tag is 1.

All four runs must allocate the line, store `55 66 77 88` from the low
word of `0x1122334455667788`, preserve the twelve other bytes from the
refill and leave the line dirty. The expected written masks are `000F`,
`00F0`, `0F00` and `F000`. The fill counter wraps to zero. The other
cache lines, writeback metadata, invalidation count, MI mode, RDRAM
and GPRs must remain unchanged. The PC advances by four and the
instruction completes without an exception or delay slot.

The [recorded output](clean-store-results.json) names its exact console
digest and fixture SHA-256. All four baseline cases passed. Eleven
implementation faults each produced exactly the predicted differences
at all four offsets, with zero unresolved cases. These are bounded tests.
Each case uses I_synthetic, k = 1 CPU step, no controller input and an
all-zero 4096-byte cartridge buffer with SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`.
Pipeline timing, interrupts and MI Repeat are disabled. The RSP is halted.
The test adds no proof axioms and assumes no silicon or timing behavior.

Run from the repository root with the Rattle compiler on PATH.

```sh
python3 -B -m unittest discover -s tools/lw_sw_witness
python3 -B tools/lw_sw_witness/run_clean_store.py
```

The [runner](run_clean_store.py) uses the same isolated staging as the
[clean LW test](clean-miss.md). It requires a passing baseline before
running faults. Missing or duplicate offsets, failed preconditions,
extra differences, crashes and build errors all fail the run.
