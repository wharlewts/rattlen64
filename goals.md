# Next eight hours of N64 validation

Keep the verified console on main. Experimental patches stay under
[tools/timing_candidate](tools/timing_candidate/README.md). Timing
remains UNPINNED. Use the [run prompt](goal-prompt.md) to resume.

## What changed in the one-hour review

* The [aligned-load proof and lane guarantee](tools/timing_candidate/proofs.md)
  now pass for both read orders. The extra guarantee catches the one-bit
  COP2 mutation that escaped the frame proof. Each final candidate passed
  12 crates, 8,983 modules per kernel, 25 standard and 11 targeted edits.
  The separate window experiments have no such proof.
* The [three-phase sweep](tools/timing_candidate/read-order.md) isolates
  38 SP observations missed by all 16 variants at all three phases.
  Waiting leaves 67 misses outside the union, overlap leaves 121.
  The [third visit](tests/hw_probes/phase_holdout.md#results-after-the-freeze)
  is scored and historical. Its frozen phase left 130 of 2,544 words
  unresolved, including zero of 144 reserved sled words.
* [Width-based VI scheduling](tests/hw_probes/geometry_replay.md#horizontal-window-diagnostics)
  matched all eight interaction directions on each visit. Every
  interaction interval still missed. [DP and AI checks](tools/timing_candidate/README.md)
  now include partial command resumption and split versus batched service.
* Each [matched job set](tools/timing_candidate/matched-jobs.csv) retained
  168/168 default passes. Pipeline mode has 40 assertion failures and 40
  discovery differences. Changing order affected 59 pipeline logs. The
  lane proof changed none. These counts describe model compatibility.
* The [Count contrast](tests/hw_probes/drain_ip2.md) and
  [serialized SI probe](tests/hw_probes/advance.md) have model evidence
  only. No new console observations were collected this hour.

## Work order

| Elapsed | Priority | Deliverable and decision |
|---|---|---|
| 0–60 min | VI scheduling | Reconstruct both visits. Trace slot, line offset, source address, row and refresh separately. Test distributing requests over the active window while holding total bytes fixed. Keep the 24 one-step controls as a baseline. |
| 60–150 min | VI transfer | Separate H_START position from width at fixed X scale. Freeze predictions for a new window pair. Report signed gaps for wide, narrow and interaction by CPU bank and observer. Reject a direction-only improvement if intervals remain disjoint. |
| 150–225 min | SP visibility | Replay the 38 shared misses alongside nearby matches at gaps 19–22. Compare cycle number, prior result, pending writes and alignment. The preceding action and gap alone already fail within resets. Freeze one observable selector before any fresh scoring. Keep handler acceptance separate. |
| 225–300 min | Read ordering | Prepare a physical version of the paired Count probe. Audit delay slots and driver differences, pin both complete images and qualify each observer. Start with the 22/36 separated contrasts per observer. Preserve MI.VI and Count drift. Neither IP2 nor readback separated the models offline. |
| 300–345 min | SI progression | Qualify the serialized write-only probe separately. Compare base, last beat and end pointer at all four bases before and after ACK. The prior +56 control remains unexplained. Stop on unknown status, timeout, guard damage or nonce failure. |
| 345–420 min | Proof coverage | Use the [existing witnesses](tools/proof_mutation/pixel_witness.md) for 19 surviving RDP/VI edits. Start with field wrap and serration. State postconditions, rerun intact controls and measure newly rejected edits separately from the historical holdout. |
| 420–480 min | Integration | Verify all 336 job identities and triage changed logs. Re-run fresh independent kernels, 25 standard edits, the directed panel and image checks for any proposed release. Publish remaining discrepancies on main. |

Run independent CPU, device and proof work in parallel. Start long
audits as soon as their source is frozen. The coordinator owns the lab.
A new physical session needs authorization, exclusive lock, qualified
images, pre-run manifests, reset identity and echoed fresh nonces with
increasing sequences. Keep cold and warm evidence separate. If the lab
is unavailable, validate decoders with synthetic failures and publish
predictions only. Never retry the [spent SI attempt](docs/validation/hourly.md#guarded-si-control-stopped-before-reissue)
or issue overlapping transfers under that authorization. Keep ROMs and
private traces out of git.
