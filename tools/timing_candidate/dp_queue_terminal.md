# One remaining sync word

The [terminal overlay](dp_queue_terminal.patch) adds a one-call
contract on `tick_rdp` after [opcode provenance](dp_queue_opcode.md).
The model schedule is UNPINNED. This local symbolic statement does
not need a guest ROM, controller, guest horizon, reset class, new
axioms or hardware assumptions.

## Preconditions

The command engine and DMA are busy and the DP is unfrozen. CURRENT
is eight-byte aligned and END is exactly eight bytes later within the
24-bit address space. The selected source byte encodes SyncPipe or
SyncFull. Queue depth is at most 26, older markers occupy only the
low bits below that depth, and age is below 41. Thus the existing
head cannot complete on this tick.

| State at entry | Result of this tick |
|---|---|
| Depth 26 | No transfer. RDP state, divider, depth and bits stay unchanged. |
| Depth below 26, divider zero | Divider reaches one. RDP state, depth and bits stay unchanged. |
| Depth below 26, divider one | CURRENT reaches END, DMA clears and divider returns to zero. Depth grows by one, preserving the older low bits. The new bit is one for SyncFull and zero for SyncPipe. |

MI state and the delivered sync count remain unchanged under the
preconditions, including admission of SyncFull. The head may still
age during a stall. Each row is a separate implication about one
call. Chaining two calls requires checking the next preconditions,
especially age and possible intervening writes. The final-word
statement leaves simultaneous retirement and admission, startup
delay, multiword progress and silicon IRQ visibility open.

## Validation

The initial combined overlay failed at the interface due to a
multiline contract delimiter. The corrected overlap library including
the opcode overlay passed the development prover with zero unresolved
obligations in 55 steps including 33 reused. This relies on the
compiler, development checker and proof kit. Independent kernel replay
is separate.

The [projection test](test_dp_queue_terminal.py) compares 73,640
state combinations covering representative prefixes, valid entry
ages without retirement, both commands and both stated divider
values. It compares arithmetic and marker lists independently of
the Rattle implementation. The overlap and wait-first inventories
both passed the static proof hygiene check with zero violations.

* Overlap `269d2121f29c5dadb5b8e922f390f442af3e36b7c87083d57118af8c0356c91a`
* Wait-first `78ef545457150daed368a03d036042ddeb6dccca7cb0fb74500ee54de943ca90`

Apply through `dp_queue_opcode.patch` first, then run these commands
from the project root in a disposable checkout.

```sh
p=tools/timing_candidate
git apply "$p/dp_queue_terminal.patch"
(cd "$p" && python3 -B -m unittest test_dp_queue_terminal)
(cd crates/n64 && ANTT_CACHE_DIR="$(mktemp -d)" cargo-rattle prove -j 4 --no-unfold --no-cache)
```
