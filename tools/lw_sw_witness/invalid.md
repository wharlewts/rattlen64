# Invalid D-cache lines on LW and SW

The [fixture](invalid.rt) covers all eight combinations of operation
(bit 0 selects SW), stale dirty flag (bit 1) and matching stale tag
(bit 2). The KSEG1 instruction at physical `0x1000` is `lw $8, -4($9)`
or `sw $8, -4($9)`. Both target KSEG0 physical `0x2344`. The invalid
victim in slot 52 has tag 0 or 2, written mask `0x8001` and stale data.

A matching tag must still miss. A stale dirty bit must never trigger a
writeback. After one fill the line must be valid with tag 2. LW must
clear the mask and dirty bit and sign-extend `0x89ABCDEF` into GPR 8.
SW must write `55 66 77 88` in lanes 4–7, set the dirty bit and replace
the stale mask with `0x00F0`. The fixture also checks every remaining
byte, all GPRs, PC advancement, delay-slot and exception flags, the
other cache lines, RDRAM, MI mode, counters and last-writeback metadata.

[Results](invalid-results.json) identify the console and fixture hashes.
Eight baseline states passed. Eleven faults produced exactly the expected
differences, zero unresolved. Omitting the valid-bit check on a hit must
fail only cases 4–7. Omitting it on writeback must fail only cases 2, 3,
6 and 7. In the last two cases the victim address aliases the refill,
so stale data must also show up in the line and in the LW result.

These are bounded tests of I_synthetic, k = 1 model step per case. Each
uses an all-zero 4096-byte cartridge buffer with SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`.
There is no controller input. The RSP is halted, timing and interrupts
are disabled and MI Repeat is off. No new axioms or hardware assumptions
are used. These inputs do not establish reachability on silicon.

Run from the repository root with Rattle on PATH.

```sh
python3 -B -m unittest discover -s tools/lw_sw_witness
python3 -B tools/lw_sw_witness/run_invalid.py
```
