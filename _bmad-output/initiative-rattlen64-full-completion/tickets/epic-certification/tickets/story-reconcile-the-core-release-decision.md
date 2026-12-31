---
id: 3
type: story
title: "Reconcile the core release decision"
parent: epic-certification
covers: [E05-REQ-07, E05-REQ-08, E05-REQ-09]
okrs: [OKR-5]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, Makefile, docs/validation/console-audit.json, docs/validation/diagnostic-waves.md, tools/verify_cleanroom/replay_core.py, tools/verify_cleanroom/audit_proofs.py, tools/timing_candidate/frame_panel.py, tools/verify_cleanroom/check_recorded.py]
after: [1, 2]
refined: true
hitl: false
risk: high
---

# Reconcile the core release decision

## Description

Join proof, platform and gate receipts into a reproducible decision for the candidate.

## Requirements

- **E05-REQ-07 — Outcome** The report shall account for every required row against one candidate identity.
- **E05-REQ-08 — Failure** IF a gate is unresolved, THEN the report shall withhold core certification.
- **E05-REQ-09 (OKR-5) — Measurement** WHEN verification finishes, the reviewer shall record the status and evidence digest of each mandatory core gate.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E05-REQ-07 | All gate inventories with hashes, raw results, adjudications and diagnostic receipts | The report shall account for every required row against one candidate identity. |
| E05-REQ-08 | a gate is unresolved | The report shall withhold core certification. |
| E05-REQ-09 | Completed run | The status and evidence digest of each mandatory core gate. |

Verify: Run G3 for the core only. Keep downstream sign-off open for the initiative owner. Join by digest and case ID. Check that a stale binary, excluded failure or missing silicon record independently prevents sign-off. Reproduce the verdict from the sanitized evidence index.

## References

- Parent — [epic-certification](../epic-certification.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [Makefile](../../../../../Makefile)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
