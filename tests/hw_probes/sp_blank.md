# Can the SP guest detect interference during its reference?

**A large reference delay was visible to the guest. Two smaller
changes were invisible to the single-run flag.** On the original
input, blanking video for the reference removed all five exceptional
signatures. On the fresh input, three signatures changed and only
one triggered the flag. No paired store issue residue or resident
IP2 bit changed on either input.

## What the guest can measure

The normal clock reporter emits four Count readings interleaved with
three DPC_CLOCK readings. From these seven guest words alone,
[guest()](sp_blank_check.py) computes three modulo-32-bit Count
differences and two modulo-24-bit DPC_CLOCK differences. It checks
the existing model-origin lookup without changing its entries. The
separate interval flag requires both a first Count delta above 29
and a first DPC delta above 61. These limits are the maxima from
the original [reference enumeration](spram.py). Flagged intervals
remain unclassified. The DPC_STATUS companion checks observer timing
but does not supply clock differences.

The reporter also emits 120 resident words including the sampled
Cause.IP2 bits. A paired guest comparison can identify changed words
and intervals. A single guest record cannot establish the actual
RDRAM slot, bank row, duration of a bus wait or phase on a physical
console. It cannot verify equal entry state or whether the host
restored VI mode. Those checks require the model observer.

## Intervention and controls

The [model patch](../../tools/timing_candidate/sp-blank.patch) clears
only the two VI pixel-type bits in the warm leg before 0x80000d00
and restores them before 0x80000d54. It adds no simulated clocks or
guest writes. This synthetic mode change bypasses normal MMIO timing.
The same active-video normal reporter, guest bytes and challenge
run on both sides. The primer is unchanged. The host checks recorded
entry state, the two mode boundaries, and restoration on the
subsequent instruction. All clock/status pairs passed the matched
Count, issue, IP2 and full queue trace checks.

Start with the [five prior abstentions](sp_reference.md) plus ten
matched normal controls, one from wait-first and one from the
zero-skip branch per case. Freeze the [plan](sp-blank-plan.json)
before running the interventions, SHA-256
`c3eb4e77127f95451efefe7ffcefe93c1885ba51e89a595e7084e904a0afb2f7`.
For ordinal 23, predict the blanked instruction durations and VI slot
progression, Count and clock deltas, and unchanged SP responses.
For fresh ordinal 24 compare the guest-only flag against any change
in the paired signature. Keep false alarms and misses separate.

| Clock-arm pairs | Ordinal 23 | Ordinal 24 |
|---|---:|---:|
| Matched active and blanked windows | 15 | 15 |
| Changed guest signatures | 5 | 3 |
| Active flags | 5 | 1 |
| False alarms | 0 | 0 |
| Missed changes | 0 | 2 |
| Blank flags | 0 | 0 |
| Unclassified active / blanked | 5 / 0 | 1 / 0 |
| Changed SP vectors | 0 | 0 |

All ordinal 23 active controls reproduced the earlier measurements.
All blanked predictions matched. The five active exceptions remain
abstentions in the original panel. A separate blanked measurement
does not relabel them.

On ordinal 24 the exceptional active signature was (38, 29, 29)
and (72, 16), versus (29, 29, 29) and (60, 16) blanked.
The host measured 18 extra CPU clocks. In both missed cases only
the first Count reading was one higher with video active. The first
uncached pre-read took 42 clocks instead of 41 and the first DP read
took 22 instead of 23. Their net effect on window duration was zero.
Both signatures were inside the lookup. Reject the flag as a complete
interference detector. A future guest test should retain the entire
reference, use matched repeated windows and account for the setup
instructions needed to control video on a console.

## Scope and replay

[120 model runs](sp-blank-results.json), origin 6, timed pipeline,
synthetic warm I_boot with same-image primer, NTSC 8 MiB, no
controller, 50 million steps per leg and 120 seconds per invocation.
The [image inventory](sp-skip-plan.json) pins the ROM SHA-256s.
The plan uses the corresponding zero-based combination indices
and branch labels. Each entry contains ordinal 23 then 24, active
then blanked. These selected cases do not estimate an incidence rate.
Timing stays UNPINNED. No hardware runs or new axioms. The 38 common
historical misses and three colliding observations remain unresolved.

Use the first three commands for public replay. For a private run
apply the blanking patch on top of the phase-6 [passive observer](sp_reference.md)
and name the binaries overlap/sp6 and wait/sp6.

```sh
python3 -B sp_blank_plan.py | cmp - sp-blank-plan.json
python3 -B sp_blank_check.py
python3 -B -m unittest test_sp_blank
python3 -B sp_blank.py "$CARRY" "$BINARIES" | cmp - sp-blank-results.json
```
