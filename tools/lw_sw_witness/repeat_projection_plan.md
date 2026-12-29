# MI Repeat postcondition projection experiment

Freeze before running the second panel. The first direct edits to
`N64::step` reached limits in existing dirty replacement proofs. Keep
those outcomes. This panel asks a different question. Does a specific
KSEG1 LW or SW postcondition tolerate clearing MI_MODE bit 7 after one
step? No implementation claim about unrelated clauses follows.

Use six separate functions per tree. Cross LW and SW with a hit, a clean
miss and an invalid line. Each wrapper calls unchanged `N64::step` and
promises one corresponding existing statement. The baseline does nothing
else. The mutant adds only `n.bus.mi.mode &= !0x80u32;`. No selector or
conditional is added to the verified function. Compile the six functions
together. Count their obligations separately from the two build outcomes.
Use the same bodies and diagnostic rules before and after strengthening.

Require a successful baseline, and require each expected failure to name
its wrapper and a concrete unproved goal. Record limits, syntax errors,
unknown diagnostics and missing failures separately. The prediction is
that the original tree accepts all six faulty projections and the
strengthened one rejects all six. Reject the prediction on any exception.

Use the [144-row witness](repeat_hits.md), same domains and horizon.
Select a wrapper on the first step of each KSEG1 row only. The second
instruction remains unchanged. KSEG0 remains an unchanged control.
Exactly 24 armed KSEG1 rows must lose mode and readback, with no other
outcome changes. The original clean/invalid predicates exclude armed
inputs. Acceptance there may result from their preconditions. Check
the actual predicate changes when interpreting the result.
