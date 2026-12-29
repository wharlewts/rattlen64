# One untimed LW with a clean D-cache miss

[Recorded results](clean-miss-results.json) use the console crates from
`496aab16084bb79507479df8fe65d342828ed747`. The source digest matches
the [combined review](../../docs/validation/combined-review.json).
The baseline passed. Eleven separate implementation faults produced the
expected mismatches, with zero unresolved checks. This is an executable
witness for a proposed additional case. The twelve existing step theorems
and their sixteen witness states remain separate.

## State and checks

The [fixture](clean_miss.rt) starts in I_synthetic with an all-zero
4096-byte cartridge buffer (SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`).
It uses no game data or controller input. Each run takes k = 1 model step.
Pipeline timing, interrupts and MI Repeat are disabled. The RSP is halted.
This host test adds no axioms and assumes no silicon or timing behavior.

The uncached fetch at `0xFFFFFFFFA0001000` reads `0x8D28FFFC`, or
`lw $8, -4($9)`. A conflicting I-cache hit would give a NOP. The base
register holds `0xFFFFFFFF80002348`, giving aligned KSEG0 data at
physical `0x2344`. Index `0x34` contains a valid clean line with tag 4
and stale bytes. The expected tag is 2.

| Output | Required observation |
|---|---|
| pre | The fixture satisfies the setup checks before execution |
| word, sign, regs | Register 8 gets `0xFFFFFFFF89ABCDEF` and all other GPRs stay unchanged |
| pc | PC and next PC advance to offsets 4 and 8 with no exception or delay slot |
| tag, bytes | Tag 2, valid and clean, zero written mask, all 16 bytes from `0x2340` |
| others | The other 511 D-cache lines and all 512 I-cache lines stay unchanged |
| memory | RDRAM and MI mode stay unchanged |
| counters | One fill and unchanged writeback and invalidation metadata |

## Reproduction

Run from the repository root with the Rattle compiler on PATH.

```sh
python3 -B -m unittest discover -s tools/lw_sw_witness
python3 -B tools/lw_sw_witness/run_clean_miss.py
```

The runner takes one console source snapshot. It builds each case in a
temporary directory with the existing witness manifest and the independent
fixture as its entry point. The baseline must pass before any mutation runs.
Every mutant must keep the preconditions true and fail exactly its listed
checks. For example, a bad tag also changes the fill count because later
bytes of the same load miss again. A changed byte outside the loaded word
must fail the full-line check alone. Build failures, crashes, timeouts,
missing rows and duplicate rows cannot count as successful controls.

A fresh run on another tree will have a different source digest. The
general theorem through `step`, SW allocation, dirty eviction, timed
execution and hardware agreement remain open.
