# Testing issue timing inside the SP resident loop

At model origin 6, the two read-order policies returned identical
120-bit vectors in every [earlier comparison](sp_polarity.md).
The measured gap alone hides a timing difference. In the first
dispatch with no pre-loop padding, overlap predicts issue residue
6 and wait-first predicts 0. Neither meets the gap-18 deadline.

## Predeclared discriminator

The [protocol](sp-skip-plan.md) and [prediction table](sp-skip-plan.json)
were frozen before any ordinal 23 run. Their SHA-256 values are
`bee8d7c520ec7202efbdc281376574b33d0f26174545f7f9bea54043be0dfc79`
and `4dd37fac527ada1e6342fbe130b5353b356735e012bbb25293962700726afb68`.
The table includes SHA-256 values of both runners and all 288 images.

There are two independent delays. The guest already includes zero,
one or two NOPs after its clock reference. Inside each resident
trial we replace the first of four NOPs at 0x8000176c with a
[handwritten branch](probes/sp_skip.S). Its delay slot always runs.
The targets 0x80001774, 0x80001778 and 0x8000177c skip zero, one and
two instructions. All branches stay in one instruction cache line.
The unchanged four-NOP image controls for the branch itself.
The timed store at 0x80001788 and Cause read at 0x8000188c never move.
Every linked change is checked against the zero-filled interval
and its surrounding instructions. The reporter and dispatch controls
are those of the earlier polarity experiment.

Predictions subtract six ticks per skipped NOP, modulo nine, from
the first issue residue. A residue of 3 is the only one that meets
the deadline at gap 18. Acknowledging a pending source then gives
IP2 zero. Asserting it gives one. These predictions apply to the first
dispatch. Every later dispatch executes the same branch, allowing
timing changes to accumulate.

## Held result

**When origin 6 is known, both real skips separate the policies.**
All 288 clock-arm predictions for the first issue residue and IP2 bit
matched. All 288 clock/status pairs passed Count agreement, status,
word context, issue sequence, queue, bit and trace checks. The zero-skip
branch reproduced the original reference, issue sequence, Cause bits
and trace digest in all 72 clock-arm comparisons.

| Variant | First ACK bits at gap 18, overlap | Wait-first | First reads differing at gap 18 | Different full vectors | Different bits over all trials |
|---|---|---|---:|---:|---:|
| Four NOPs | 111 | 111 | 0/12 | 0/36 | 0/4,320 |
| Branch, skip zero | 111 | 111 | 0/12 | 0/36 | 0/4,320 |
| Skip one | 101 | 000 | 8/12 | 36/36 | 1,604/4,320 |
| Skip two | 010 | 111 | 8/12 | 36/36 | 1,640/4,320 |

First ACK triples run from zero to two pre-loop NOPs. Assertion
gave the complement in every paired first read. Gaps 17 and 19
never separated the first reads. These are deterministic checks,
with no new evidence for a preferred physical policy.

**Reject complete recovery of the hidden origin.** The earlier
clock signature identified 283/288 origins, with five abstentions
and zero incorrect labels. All five were normal overlap runs.
Their Count deltas were (37, 29, 30) and DPC deltas (72, 16), outside
the frozen dictionary. Two used a one-instruction skip and three
used a two-instruction skip. Keep those labels unresolved. The
[receipt](sp-skip-results.json) retains all observations. The known
origin calculation above was fixed independently of this classifier.

## Scope and replay

The 576 runs cross two policies with two reporters, two observer
arms, three pre-loop pads, gaps 17–19, ACK and assertion first, and
four resident variants including the original. Origin 6 only. Pipeline,
synthetic warm I_boot, 8 MiB NTSC, no controllers, same-image primer,
50 million steps per leg and 120 seconds per invocation. Each image
uses ordinal 23. Only the warm leg is scored. No hardware runs or new
proof assumptions. Timing stays UNPINNED. The 38 historical misses
and three colliding physical observations remain unresolved.

From this directory, run the public checks first. Full regeneration
needs the private carryover images, original origin-6 SP queue runners
for both read orders, and the MIPS cross toolchain. Image rows follow
pre-loop pad 0–2, gap 17–19, ACK then assertion, normal then silent,
clock then status. Within each row the image order is original,
zero, one and two skipped instructions.

```sh
python3 -B sp_skip_check.py
python3 -B -m unittest test_sp_skip
python3 -B sp_skip.py "$CARRY" | cmp - sp-skip-plan.json
python3 -B sp_skip.py "$CARRY" --held "$P6" "$W6" | cmp - sp-skip-results.json
```
