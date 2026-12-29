# SP assertion-first and ACK-first at a fixed dispatch PC

This experiment asks whether reversing interrupt polarity separates
otherwise identical dispatch responses in two read-order models.
The [previous displacement test](sp_dispatch.md) identified only a
first ACK at gap 18 as sensitive to the guest delay. Here we put
assertion and ACK in the same first slot, with gaps 17 and 19 as
controls.

## Frozen design

The repeat payload contains a 40-trial loop executed three times.
At 0x800006c8 we checked the six linked words for the first ACK
and the adjacent assertion. We substituted the assertion's two
command immediates, and selected a gap by changing only the low byte
of the jump displacement. The offline builder verifies these edits
and regenerates the header CRC. The timed store remains at 0x80001788
and the early Cause read at 0x8000188c. The edit affects trials 0,
40 and 80. Only trial 0 is a forecast target. Trials 40 and 80 check
whether that first-dispatch rule transfers to the repeated calls.

The [36 calibration runs](sp-polarity-controls.json) used a new
model challenge, ordinal 20, and only the wait-first ACK at gap 17.
For each origin and delay, the first issue residue agreed across
both reporters. Overlap residues came from the [prior displacement
plan](sp-dispatch-plan.json). We froze the [72 image hashes, six
runners and forecasts](sp-polarity-plan.json) at SHA-256
`0dc5840299073356e384da5f11f7d67999c97045b98ef70bbb22b0ac8cab905d`
before any ordinal 21 run. The table reads left to right across
zero, one and two guest NOPs. Bits are early Cause.IP2.

| Read order | Initial tick | Issue residues | ACK 18 | Assert 18 |
|---|---:|---|---|---|
| Overlap | 0 | 033 | 100 | 011 |
| Overlap | 3 | 666 | 111 | 000 |
| Overlap | 6 | 606 | 111 | 000 |
| Wait-first | 0 | 300 | 011 | 100 |
| Wait-first | 3 | 663 | 110 | 001 |
| Wait-first | 6 | 000 | 111 | 000 |

The [deadline calculation](sp_window.md) places the ACK or assertion
at 117, 114 or 120 ticks after issue for residues 0, 3 or 6.
Gap 17 samples at 108 ticks and always sees the old bit. Gap 19
samples at 120 ticks and always sees the new bit. Gap 18 samples
at 114 ticks and sees the new bit only at residue 3. The same rule
applies to both polarities.

## Held result and limits

[Ordinal 21](sp-polarity-results.json) comprises 432 synthetic warm
pipeline runs. All 216 clock/status pairs agreed on Count, issue
sequence, Cause bits and the 480-snapshot trace digest. The queue,
word context, signature, reference and resident controls passed.
The joint deltas classified 216/216 model origins correctly. All 216
first issue residues and early bits matched the predictions.

All 108 ACK/assertion pairs had complementary first bits and equal
issue sequences. The assertion provides no further distinction at
this dispatch. At origin 6, even the entire 120-bit response matches
across policies in all 36 clock comparisons. This is a collision on
these inputs only. Other observables may distinguish those models.

**Reject equality of the incoming reference across polarities.**
The guest images differ during the same-image primer. In 105 of
108 pairs at least one of the seven pre-dispatch words differed.
Count deltas changed in 74 pairs and DPC clock deltas in five.
Although the origin classification survived, this comparison cannot
attribute the bit change solely to the requested command.

Applying the first-dispatch prediction unchanged at trials 40 and
80 misses 72 and 60 of 216 issue residues respectively. It misses
20 and 16 bits among the 72 gap-18 comparisons at each later trial.
No later gap-17 or gap-19 bit disagrees. Keep this transfer failure
separate from trial zero.

Scope is model-only I_boot, NTSC 8 MiB, no controllers, synthetic
same-image primer followed by a warm leg, pipeline timing, 50 million
steps per leg and 120 seconds per process. Only the warm leg is
scored. No physical runs or new proof assumptions. Timing remains
UNPINNED. The 38 common historical misses and three colliding physical
observations remain unresolved. Interrupt delivery stays disabled.

## Reproduction

From this directory, use the [SP queue runners](sp_queue.md) for
overlap. Use the corresponding warm wait-first sources from
[the read-order study](sp_window.md), applying the queue patch alone
as the observer at each origin. The receipt uses the original
[private carryover packages](spram.md). The first two commands only
require the public files and Python.

```bash
python3 -B sp_polarity_check.py
python3 -B -m unittest test_sp_polarity
inputs=("$CARRY" "$P0" "$P3" "$P6" "$W0" "$W3" "$W6")
python3 -B sp_polarity.py controls "${inputs[@]}" | cmp - sp-polarity-controls.json
python3 -B sp_polarity_plan.py | cmp - sp-polarity-plan.json
python3 -B sp_polarity.py held "${inputs[@]}" | cmp - sp-polarity-results.json
```
