# DP queue depth and retirement interrupts

This [annotation overlay](dp_queue.patch) targets the corrected
23/42 candidate after the [device contracts](dp_device_contracts.md).
It changes no executable statements, prices or queue parameters.
The [scope](dp_queue-plan.md) is a single function call on symbolic
inputs. No ROM, controller, reset state, guest horizon, hardware
measurement or added axiom applies. All timing stays UNPINNED.

## Obligations

* Initialization sets depth, age, queued bits and the transfer divider
  to zero. Copying the DP mirrors preserves MI and the DP sync count.
* Retirement leaves an empty queue untouched. It cannot increase depth.
  Starting below age 42 keeps the new age below 42. For a nonempty
  queue below age 41 it increments age and preserves depth, bits, MI
  and the DP sync count. At age 41 it removes one entry, resets age
  and shifts the stored bits right once.
* The low queue bit selects the interrupt behavior on that retirement.
  A zero increments the PipeSync count and preserves MI and the DP
  sync count. A one increments the two SyncFull counts modulo 2^64,
  clears the transient IRQ latch, preserves the mask and sets MI
  interrupt state to `(old | 32) % 64`. This preserves the other five
  modeled cause bits, including an already pending VI interrupt.
* Fetch preserves age, MI and the DP sync count. Given the current
  depth no greater than the prior depth and prior depth at most 26,
  fetch cannot shrink or overfill the queue. Growth is at most two.
  Prior depth 26 makes fetch a no-op even if retirement just freed
  a slot.

These obligations concern transitions. They do not establish a global
invariant through every call to N64::step, valid bits above the occupied
queue, input provenance, or eventual forward progress. The interrupt
postconditions describe the effect of the head already present. A
separate [synthetic source test](dp_source.md) checks examples of how
commands were queued. There is no hardware latency claim here.

## Controls

The [proof driver](dp_queue.py) uses isolated copies and fresh caches.
No mutant is a production change. The following witnesses illustrate
why the directed edits should be caught.

| Fault | Distinguishing input |
|---|---|
| Read bit 1 as the head | At age 41, queue bits 1 should signal SyncFull |
| Shift by two | At age 41, two entries with bits 2 should leave bits 1 |
| Advance age twice | At age 40, the head should stay queued at age 41 |
| Ignore batch size when checking capacity | A pair at depth 25 would reach 27 |
| Reuse a slot in the retirement tick | A full queue retiring one must finish at depth 25 |

The Python arithmetic tests enumerate depth 0–26, ages 0–41 and batch
sizes one and two. Separate bit-order tests cover every bit pattern
at lengths one through six and all 64 MI cause masks. These bounded
controls are independent of the proof verdicts.

## Scope of one tick

For `tick_rdp`, the depth and age bounds are separate implications.
Depth at most 26 stays at most 26. Age below 42 stays below 42. Neither
requires a nonempty queue. A nonempty queue with age below 41 or a
PipeSync due at age 41 preserves MI and the DP sync count. A nonfrozen
nonempty queue with a SyncFull due at age 41 sets MI.DP, preserves
the mask and increments the count. The frozen path retains its existing
no-op contract. A full queue retiring one entry ends at depth 25 with
age zero and the original bits shifted once. Empty-entry IRQ behavior
on other command paths is outside these clauses.

The first development check covered nonempty ticks only. Removing that
restriction exposed missing preservation arguments on three return
paths. The default loop invariants did not establish that rectangle,
span and triangle rendering leave queue state alone. The overlay
supplies depth, age and bit-vector equalities to the two rectangle
loops, the span loop and the triangle loop in `proofs/Invariants.antt`.
The three returns then passed. The development prover discharged the
overlap library in 55 steps with no unresolved goals under its usual
compiler, logic and standard library assumptions. This result covers
the 27 new postconditions and the four loop invariants. The
[overlap control report](dp_queue.json) records a successful fresh
baseline and five of five targeted faults rejected in the intended
functions. Zero unresolved controls. Independent kernel replay is
separate.

## Reproduction

Apply the patch to the corrected overlap candidate with the earlier
device contracts. The expected input tree hash is
`a406540753ded8384623aff834b936d32563dd6e38b3be34f4e0420a865505e1`.
The annotated tree hash is
`dbe2048d62f5cc0b28562a5e23dce3d3c50d5ffe299026e5e4d432f0ec29e517`.
The full patch also applies to the corresponding wait-first checkout.
Its hash after patching is
`65fb89f449068e05b5180349fd4630024acedca67698e2a26dfb7d6f4764c3f7`.
Only the overlap tree is accepted by the directed proof driver.

```sh
p=tools/timing_candidate
git apply "$p/dp_queue.patch"
(cd "$p" && python3 -B -m unittest test_dp_queue)
python3 -B "$p/dp_queue.py" --crates crates --logs "$PRIVATE_LOGS" --workers 1 --jobs 4
```

Use a new log directory. The driver requires a proved development
baseline and a named unproved obligation in the targeted function for
each mutant. Compiler errors, tactic limits and successes are rejected
as evidence against a mutant. Independent kernel replay is separate.
