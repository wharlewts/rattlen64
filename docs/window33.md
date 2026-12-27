# Window 33 · Which cache line does an address select?

A range check alone permits the wrong line. We strengthened six
[implementation contracts](../crates/cache/src/lib.rt) with an
arithmetic specification independent of the implementation's shifts
and masks. For every unsigned 32-bit address A, use integer division
with the remainder in the interval from zero through divisor minus one.

| Function | Exact result | Retained upper bound, exclusive |
|---|---|---|
| dcache_index | floor(A / 16) mod 512 | 512 |
| dcache_offset | A mod 16 | 16 |
| icache_index | floor(A / 32) mod 512 | 512 |
| icache_offset | A mod 32 | 32 |
| dcache_tag, icache_tag | floor(A / 4096) | 1,048,576 |

The [AnTT proofs](../crates/cache/proofs/Lib.antt) reduce masking by a
power of two minus one to a remainder. The 32-bit input bound makes
the final tag remainder redundant. This relates line selection to
the arithmetic geometry of the VR4300 caches described in
[the manual, chapter 11](https://n64dev.org/p/U10504EJ7V0UMJ1.pdf).
Callers still choose the indexed virtual address and physical tag
address. These proofs do not check that choice.

The original negative control widens the D-cache index to ten bits.
Address 8192 would select 512. The new control halves the correct
index. Address 16 would select 0 instead of 1 while remaining within
range. The latter mutation fails the equality part of the explicit
proof. The checker requires a proof-goal diagnostic and the matching
crate theorem failure. The explicit omega path also checks the exit
code, address expression and absence of unrelated errors. A diagnostic
from a different crate or an isolated syntax error fails the audit.

The scope is I_synthetic with one function call, all u32 inputs, no
ROM, controller, reset, timing hypothesis or added axiom. No claim
about cache hit logic, writeback, coherence, external timing or
whole-machine refinement follows from the arithmetic contracts. The
[release report](window34.md) gives the final audit and kernel results.
