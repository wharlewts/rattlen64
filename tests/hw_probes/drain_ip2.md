# Posted writes followed by MMIO reads

**Count differentiates these two software models in the archived run.**
The IP2 samples alone did not. The [paired report](../../tools/timing_candidate/drain-probe.json)
compares two hypotheses. In the overlap model the following read can
make progress while the write retires. In the wait-first model the read
waits for that retirement before beginning service. Neither hypothesis
has been established on silicon by this study.

## Reproduce offline

Run from the repository root. This isolated CLI builds the normal and
silent synthetic IPL3 variants in a temporary directory. It has no
physical packaging path. The three arguments for each model must be in
phase order 0, 3, 6. The paired command checks their SHA-256 digests
against [overlap](../../tools/timing_candidate/rp-first.json) and
[wait-first](../../tools/timing_candidate/drain-first.json).

    p=tests/hw_probes/drain_ip2.py
    python3 -B "$p" model "$A0" "$A3" "$A6" > one-model.json
    python3 -B "$p" paired "$A0" "$A3" "$A6" "$B0" "$B3" "$B6" > paired.json
    python3 -B "$p" check tools/timing_candidate/drain-probe.json
    python3 -B -m unittest discover -s tests/hw_probes -p test_drain_ip2.py

The single-model diagnostic emits individual trials and exits nonzero on
invalid contrasts or observer drift. The paired comparison retains drift
as an explicit output. Invalid contrasts give a nonzero exit. No phase
or observer is selected after measurement. The checker reconstructs the
comparisons from the archived auxiliary words and checks the pinned ROM
and runner identities. It cannot recover the private nonces, authenticate
the original logs or prove which binary produced a log.

Each pair shares one fresh nonzero synthetic nonce across its two
executables. The six phase and observer combinations have distinct nonce
fingerprints. This reuse is confined to fresh emulator processes. The
report records SHA-256 of each big-endian 8-byte nonce and stdout, with
no host paths. New runs can change counts because the primer executes
the full recorder and screen code.

## Design

The scope is I_boot, experimental same-image warm primer, 8 MiB, pipeline
enabled, no controller input and at most 50 million model steps for
each primer and measured leg. There are no hardware axioms, no timing
fit and no SI operations in the measured kernel. The synthetic normal
and silent image hashes are respectively
`60c2d340645ba7d287ae4b7a4b66d1d8820853fd4e6e5135fa503203fe03defc`
and `dde8fc1865ea5b9ab7d3e68ed44725bbb5caaef23a2637360ce72e3e4d11ab6e`.

The [assembly](probes/next_drain_asm.S) requires CPU interrupt delivery
disabled and SP halted. It uses only interrupt commands from the
[SDK register definitions](https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm).
Before each trial, MI.SP must be pending, the mask must enable only SP
and Cause.IP2 must be high. Failure goes to cleanup and leaves the
completion marker missing. Cleanup disables all six masks, clears SP's
interrupt and checks the final source, mask and IP2. No polling is needed.
The 48 setup and recovery NOPs are unpinned spacings.

For each gap and read slot the kernel interleaves four trials.

| Case | Store slot |
|---|---|
| 2880 | NOP control for SP |
| 2881 | SP_STATUS clear interrupt, value 8 |
| 2882 | NOP control for MI |
| 2883 | MI_INTR_MASK disable SP, value 1 |

Index is four times the gap ordinal plus the read ordinal. Gap order is
0, 4, 8, 12, 16, 32 intervening NOPs. Read order is NOP, MI_INTR,
MI_INTR_MASK, SP_STATUS. A NOP occupies precisely the instruction slot
of the matching write or read. The measured routine starts at
`0x80001000 + 512*index + 256*posted` and all eight lines are prefilled.
This preserves relative alignment. Control and store routines have
different absolute addresses. Count is read at entry, SW is at +12,
the read at +16 plus four times the gap, early Cause two instructions
later and final Count two instructions after Cause. The [checker](check_drain.py)
compares the complete machine words from 0x80000690 up to 0x80004000,
including cache fills, loop bounds, all 48 windows and padding.

The guest emits 98 discovery records with detail zero. Case 2888 holds
completion magic 0x44524e31 and cleanup zero. Cases 2880–2883 follow
in grouped order. Normal emits one checkpoint after 50 records,
silent emits none. The auxiliary word packs the following fields.

| Bits | Meaning |
|---|---|
| 31–16 | Low 16 bits of modular Count delta |
| 15–10 | Low six bits read or 63 for NOP |
| 9 | Count delta exceeded 16 bits |
| 8 | Early IP2 |
| 7 | Late IP2 |
| 6 | Late MI.SP pending |
| 5–0 | Late MI mask |

A zero or overflowing delta, wrong final state, missing IP2 on a
no-store control or invalid read control invalidates dependent contrasts.
Early IP2 after an actual write and the affected readback remain
observations. MI_INTR retains all six bits, including unrelated MI.VI.

## Comparison and limitations

For one target and gap, let C denote Count delta and R a read.

    interaction = C(store,R) - C(store,NOP) - C(NOP,R) + C(NOP,NOP)

This removes the observed cost of the read alone and the write alone.
It is a difference of four measurements. Count quantization, phase,
code placement and other activity can move it below zero. Each paired
delta is wait-first minus overlap. No interpolation, phase fitting or
independence of trials is assumed.

Trial indices in the difference lists are zero based across the four
24-trial cases. Contrast indices are zero based across SP then MI, with
six gaps each and the three non-NOP reads in order. A disjoint range
requires that the largest value for one model be strictly below the
smallest for the other across all three phases within that observer.
It does not compare unmeasured phases.

In the archived 12 synthetic runs, 1,152 trials produced 432 valid
contrasts with zero control failures. At gap zero, SP interactions
ranged from −1 to 3 Count ticks under overlap and 8 to 10 under
wait-first. MI interactions ranged from −1 to 1 and 5 to 7 respectively.
Each observer separated 22 of 36 interaction ranges and 24 of 96 raw
Count ranges. Of 576 paired trials, 202 differed in Count and none in
early IP2 or readback. Every post-write read sampled IP2 low in both
models. This leaves hardware selection unresolved.

Observer differences remain open. Each of six normal/silent comparisons
differed on MI.VI in all 24 MI_INTR reads. The overlap phase-3 comparison
also differed on 36 Count fields. The two observer programs have distinct
screen and checkpoint activity. These results cannot attribute the drift
to a unique mechanism or establish a universal service time.

### Compiler version and image identity

The logging driver can differ across cross-compiler versions. The
portable link test verifies every measured assembly word, address,
delay slot and pad in both variants. The build and replay commands
also require the full image hashes used for the archive. A different
logging image cannot be substituted for a recorded observer.
