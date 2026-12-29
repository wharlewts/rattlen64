# MI Repeat without a dirty eviction

[The witness](repeat_hits.rt) checks whether a cached LW or SW can leave
MI Repeat armed across a hit, a clean miss or an invalid line. A second
guest instruction reads MI_MODE. The neighboring [boundary cases](repeat_boundaries.md)
cover dirty eviction instead.

Each of six initial D-cache states crosses three fetch paths (KSEG1,
KSEG0 hit and KSEG0 miss), LW/SW, register 0/register 8 and two initial
MI modes. The paired modes are `0x19F` armed and `0x11F` disarmed. Both
retain the same high mode bit and count. Physical data address `0x3688`
selects D slot 360, page tag 3 and byte offset 8.

| Initial line | Expected result before any store |
|---|---|
| Clean hit | Retain cached bytes |
| Dirty hit | Retain cached bytes, dirty state and mask `0xF00F` |
| Clean miss | Refill from RDRAM without writeback |
| Invalid clean, matching tag | Refill and discard stale mask |
| Invalid dirty, matching tag | Refill and discard stale dirty state |
| Invalid dirty, wrong tag | Refill and discard stale dirty state |

On a hit the cached word is `0x93BCDEF1`. It must sign-extend for LW to
register 8. A refill supplies `0x12345678`. SW writes `0xBADC0FFE` or
zero into the line. A dirty hit must keep the previous writes, resulting
in mask `0xFF0F`. All other stores yield `0x0F00`. The unused instruction
source encodes the opposite opcode. Both program steps check all GPRs,
both cache arrays, fill and invalidation counts, existing writeback
metadata, MI mode, RDRAM, PC progression and lack of an exception.

These are injected `I_synthetic` states. A 4096-byte zero ROM has SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`.
NTSC 4 MiB, untimed kernel mode, halted RSP, no pending interrupt, no
controller input. Horizon two guest steps. No added axioms. Cache and
RAM intentionally differ even on a clean hit. This checks model
behavior without claiming guest reachability, physical timing or
silicon agreement.

## Reproduction and negative controls

The [recorded baseline](repeat_hits-results.json) matched 144 of 144 cases
with zero unresolved rows. Each deliberate implementation edit produced
the full expected diagnostic vector on every row. These are behavioral
checks. They do not establish which clauses a prover will discharge.

| Injected error | Rows with at least one unexpected field relative to baseline |
|---|---:|
| Consume Repeat on a hit | 24 |
| Clear dirty metadata on LW | 12 |
| Drop the previous mask on SW | 12 |
| Treat clean misses as hits | 12 |
| Accept invalid matching lines | 24 |
| Skip the LW to register zero | 24 |

From this directory, run `python3 -B repeat_hits.py` for the baseline
or `python3 -B repeat_hits.py --faults` to reproduce the full report.
Each run copies the console crates into private scratch space. Run
`python3 -B -m unittest test_repeat_hits` to check recorded output and
the instruction encodings without a compiler.
