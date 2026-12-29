# Can a pop consume a waiting command?

At entry depth 26 and age 41 the full queue is about to retire one
entry on an unfrozen tick. Observing a final depth of 25 alone
cannot exclude skipping a waiting command or advancing the divider.
The [backpressure overlay](dp_queue_backpressure.patch) explicitly
requires both CURRENT and the issue divider to keep their entry
values. The two frame conditions hold on frozen ticks as well.

This is a symbolic one-call model condition with arbitrary
command source, opcode and DMA state. No guest ROM, controller,
guest horizon, reset mode or new axiom. All timing stays UNPINNED.
This condition leaves progress on later ticks and silicon behavior
unresolved.

The [projection](test_dp_queue_backpressure.py) exercises 512
combinations of divider and batch size. Charging admission against
depth 25 instead of 26 changes all 256 single-word results. A
two-word batch cannot fit at either depth. This calculation includes
arbitrary 8-bit divider states and makes no reachability claim.

The overlap development proof including all preceding overlays
reported 55 steps, 33 reused and zero unresolved. This relies on
the compiler, development checker and proof kit. Independent kernel
replay is separate. The source trees passed static proof hygiene
with zero violations. See the [combined panel](dp_queue_combined.md)
for the full patch order and controls.

* Overlap `8c9c1d8e7a307bf0bb6b554cc43e091acfed5fa4c3ca990e341c205efd3dc8d0`
* Wait-first `51e3c8e4c18f63c3e0b6c4c01c7f88b1ae0f785b1e92b10878ff3a0ed6241341`

Apply through [terminal admission](dp_queue_terminal.md) first.
From the project root in a disposable checkout run the following.

```sh
p=tools/timing_candidate
git apply "$p/dp_queue_backpressure.patch"
(cd "$p" && python3 -B -m unittest test_dp_queue_backpressure)
(cd crates/n64 && ANTT_CACHE_DIR="$(mktemp -d)" cargo-rattle prove -j 4 --no-unfold --no-cache)
```
