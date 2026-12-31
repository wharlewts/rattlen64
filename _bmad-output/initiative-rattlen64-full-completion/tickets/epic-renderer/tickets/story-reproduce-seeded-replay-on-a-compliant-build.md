---
id: 1
type: story
title: "Reproduce seeded replay on a compliant build"
parent: epic-renderer
covers: [E01-REQ-01, E01-REQ-02, E01-REQ-03]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, _bmad-output/initiative-rattlen64-full-completion/planning-inputs.md, docs/validation/wave9-rdp-copy-textured.md, crates/rdp/src/cmd.rt, crates/rdp/src/lib.rt, crates/n64/src/rdp_ops.rt, tools/renderer_diff/replay/src/main.rt, tools/renderer_diff/upstream_fill.py]
after: []
refined: true
hitl: false
risk: high
---

# Reproduce seeded replay on a compliant build

## Description

Qualify the existing texture store and replay runner while resolving the command length violation. Supply a hashed runner for draw and transfer scoring.

## Requirements

- **E01-REQ-01 — Outcome** The runner shall preserve all 4194304 RDRAM bytes and 4096 logical TMEM bytes across one sync at CURRENT = END.
- **E01-REQ-02 — Failure** IF a seed length differs by one byte, THEN the runner shall reject it without output files.
- **E01-REQ-03 (OKR-1) — Measurement** WHEN verification finishes, the reviewer shall record seed lengths, sync count, final pointer and both buffer digests.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E01-REQ-01 | Dirty candidate including manifests, asymmetric second pattern, fb4 seed, sync-only stream, short and long buffers | The runner shall preserve all 4194304 RDRAM bytes and 4096 logical TMEM bytes across one sync at CURRENT = END. |
| E01-REQ-02 | a seed length differs by one byte | The runner shall reject it without output files. |
| E01-REQ-03 | Completed run | Seed lengths, sync count, final pointer and both buffer digests. |

Verify: Run ledger R1 after a behavior-preserving step_one_cmd split. Require zero hygiene issues, independent 24-bit counter, unchanged unseeded results, exactly one detected last-bit fault and 14538 differing fb4 bytes against drawn output for a no-op.

## References

- Parent — [epic-renderer](../epic-renderer.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [Planning inputs](../../../planning-inputs.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
