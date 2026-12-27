# Windows 47–52 · Architectural equivalence

Start at public revision 7f6bdfdf8f6ec1790ce0113efeaaba558421a093.
Use $swarm for independent review and CPU proof jobs. Keep one console
operator. Use GPUs only for measured profitable batches with a valid lease.

## Completion criteria

| Window | Required result |
|---|---|
| 47 | Prove the CPU instruction transition, including PC, delay slots, destination, exceptions and preserved state, for every admitted encoding. |
| 48 | Relate interrupt arbitration, Count, Compare and exception entry to independent timed observations across stalls and reset classes. |
| 49 | Prove byte effects, ordering and visibility across cache and DMA agents, including conflicts and completion events. |
| 50 | Establish COP1 results and flags for every modeled operation, rounding mode, special value and enabled exception using integer semantics. |
| 51 | Prove RSP vector lane, accumulator, flag, memory and retirement effects for all supported operations. |
| 52 | Define a reference relation with explicit inputs, observations and assumptions. Establish initialization and preservation for each interleaved step, then lift to traces. |

## Execution and gates

1. Produce counterexample-driven reviews per window. Pin sources, reproduce
   findings and retain unresolved or timed-out assignments explicitly.
2. Strengthen contracts alongside executable code. Start with exception entry,
   interrupt sampling, transfer boundaries, floating comparisons, vector
   saturation and step composition. Keep hardware discrepancies open.
3. Run isolated proofs, fresh two-kernel replay, deliberate mutation tests,
   smoke suites, differential masks and both external modes. Compare individual
   observations with Window 46 and explain every difference before release.
4. Publish validated increments with the crate digest, assumptions and
   remaining obligations. Record any hardware run with its manifest, nonce,
   reset class, ROM hash, input domain and horizon. Freeze dependent claims
   on unexplained divergence. A green software audit alone cannot close a window.

Resume with `$swarm Execute GOAL_WINDOW_47.md through Window 52, starting
with the first open obligation in the latest release report.`
