# Can an earlier AI LEN read explain the ten observations?

**Locally yes, but one common adjustment fails the paused controls.**
The [prediction](aipoll-plan.md) was too strong for the zero profile.
All ten physical differences from the [carryover study](aicarry.md)
remain unresolved. This exercise changes the query time of LEN alone
on a fixed model timeline. It does not issue different CPU instructions,
move acknowledgments, change guest timing or calibrate a device.

## Keeping neighboring reads fixed

For each of 30 zero and 18 paused trials on two lanes and two observers,
we stepped the active AI queue one model clock at a time up to the MI
read. The 576 original STATUS, LEN and MI instants agree with the
archived head, queue flags and pending AI interrupt. Then we moved
the LEN query by integer offsets from −16 through +16, rejecting any
that reached or crossed STATUS or MI. All other guest reads are held
fixed. Negative shifts mean an earlier observation.

The first eight-byte transfer in each target window occurs on clock
37. A read originally at 44 must move at least eight clocks earlier
to miss the transfer. A read at 45 must move at least nine earlier.
That accounts for the following bounded matches, including every
other trial in the same acquisition. Numbers refer to physical repeat
order 1 through 6 for each profile, alternating normal and silent.
Each lane is an alternative model of the same captures.

| Affected captures | Physical +8 byte rows | Shared shift on overlap | Shared shift on wait |
| --- | --- | --- | --- |
| Zero 2, 3, 4, 6 | 2259.1 | none | −8 |
| Zero 5 | 2259.1 and 2260.1 | −16 through −9 | −16 through −9 |
| Paused 1 | 2416.3 | none | none |
| Paused 4 | 2413.3 | none | none |
| Paused 6 | 2404.3 and 2411.3 | none | none |

In zero, overlap observes 2259 at 45 and 2260 at 44. Wait reverses
those instants. Moving both by −8 therefore changes opposite trials.
The other 28 zero readings are unchanged within this search, including
lengths clipped to 32 by the guest. With paused, every affected row
changes from −16 through −9, but so do **eleven** originally agreeing
rows, including the prespecified 2405 and 2412. No single tested shift
fits all captures for either profile. A separate shift for each
observation would explain little without an independent predictor.

## Changing the DAC phase instead

Keeping the original read clocks, queue, timer and occupancy fixed,
none of 192 × 2927 local DAC phase choices changed even one packed
result. The first DAC edge can occur at most once by MI. We checked
each possible edge position and counted phases with no edge by MI
together. Since no alternate result appeared, no candidate reached
the subsequent state convergence check. The synthetic test with
12 ready bytes detects nine phases that can move one beat by LEN.
The local result does not cover phase changes before the anchor,
including changes to prefetch occupancy across trials.

Scope and image hashes follow the warm [AI window archive](../../tools/timing_candidate/ai-window.json)
and exact repeat captures in [carryover](aicarry.md). NTSC I_boot,
8 MiB, no controllers, 50 million steps per leg. No hardware runs,
new axioms or timing selection. Timing remains UNPINNED.

## Reproduction

The [reduced rows](aipoll-results.json) give trial, slots, head, tail,
ready bytes, timer, DAC phase, three read clocks and pending MI.AI
at submit or enable. Run from this directory. The optional last command
uses the original private inputs and trace jobs to verify all snapshots.

```sh
python3 -B aipoll.py
python3 -B -m unittest test_aipoll test_aicarry test_aioff test_paused test_zero
python3 -B aipoll.py --reduce "$MATRIX" "$ORIGINAL"
```
