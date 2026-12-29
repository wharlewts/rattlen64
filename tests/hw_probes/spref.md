# Pre-loop RCP reference for SP visibility

## Frozen protocol

Freeze before the first runner execution. This experiment tests whether
a guest-visible measurement outside the resident sequence adds information
about the warm starting state. CPU delivery stays disabled. The outcome
is the early Cause.IP2 bit for a scheduled SP command. Handler entry
and interrupt acceptance remain outside scope. Timing is UNPINNED.

Use four unchanged resident schedules, repeat, swap, margin and tail.
For each schedule compare three read-only DPC_CLOCK loads (clock)
against three DPC_STATUS loads (status) at the same PCs and in the
same register bank. Both versions bracket those loads with four
CP0 Count reads. Preserve all seven raw words before the first dispatch.
The observer block runs once outside the measured loop. Its only
treatment differences are the three load offsets. This controls for
executing an observation sequence, including the three MMIO transactions.
Both arms could disturb the unobserved entry state.

### Predictions fixed before simulation

1. With overlap enabled, DPC_CLOCK advances modulo 2^24. The two
   successive deltas should be 17 and either 17 or 18. All three
   DPC_STATUS samples should be equal and idle. These predictions
   concern the model. A stationary clock, varying status, or a Count
   tuple outside the table rejects the corresponding model prediction.
2. Enumerate the six possible relative phases of a 3:2 RCP service
   cycle and a two-CPU-clock Count tick. Start at the first Count read,
   issue each LW one cycle later, align an issue at CPU residue 1
   to the next edge, allow 21 clocks of service and one load issue
   clock, then 2, 3 and 2 NOPs respectively. Count sees half the
   elapsed CPU cycles rounded down, with unknown initial half tick.
   DPC_CLOCK advances twice per three CPU cycles. The expected delta
   classes in the table use only the observer words. Return every
   fitting phase, including ties. Empty means unsupported.
3. At a given model phase, boot path, observer build and input token,
   changing only the three load addresses should preserve Count deltas,
   every resident output and every SW/MFC0 trace. Distinct reference
   deltas alone cannot demonstrate predictive value. Report any paired
   drift and stop interpretation of the affected comparison.
4. Use phases 0, 3 and 6 separately. Never choose one from the SP
   result. The existing queue rule predicts a new bit on SP19–22,
   old on SP16–17, new on SP24 and both MI mask controls. At SP18,
   it predicts new only when the store issue tick modulo 9 is 3.
   Score early assertion and acknowledgement separately, including
   every control and any model rule failures. The original physical
   triple at 2841.8, 2842.4 and 2842.5 remains unresolved under all
   three phases. Its historical legs lack these reference words.
5. Use the first two matched challenges as training for each schedule,
   telemetry variant and fixed model phase. On each remaining leg,
   group by schedule, telemetry variant and absolute trial. Compare
   two keys, Count deltas alone and Count plus both clock deltas.
   Vote only when all training labels agree. Report unseen and mixed
   keys as abstentions, never as matches. A useful reference must
   increase correct held predictions without increasing errors or
   abstentions. Require multiple distinct clock delta pairs with
   overlapping Count observations and at least one correct incremental
   prediction. An invariant or redundant reference does not advance.

| Relative phase | Count deltas | DPC_CLOCK deltas |
|---:|---|---|
| 0, 1 | 13, 13, 12 | 17, 17 |
| 2 | 12, 14, 13 | 17, 18 |
| 3 | 13, 13, 13 | 17, 17 |
| 4 | 12, 13, 13 | 17, 17 |
| 5 | 13, 13, 13 | 17, 18 |

A relative phase indexes CPU cycle residue and Count half tick by the
Chinese remainder theorem. These labels are not the runner's initial
tick values. Initial phase, absolute counter origins and hidden device
state are separate quantities. No fitted clock offset or absolute
counter lookup is permitted.

Model scope is warm I_boot, 8 MiB, no controllers, same-image primer,
50 million steps per leg, 120 host seconds, no new proof assumptions.
Use four fixed host challenges per cell (training 1–2, held 3–4), both
normal and silent builds. Inputs stay out of reported evidence.

### Follow-up frozen after the original 192 simulations

The first clock/status comparison produced matching resident words in
96/96 pairs but different Count windows in 50 pairs and different full
traces in 82. This fails the matched-observer gate even though the
clock reference advances. An earlier observer effect can occur when
the cold primer encodes different reference words in its telemetry,
which computes data-dependent CRCs before warm re-entry.

Keep all assembly and the paired payload comparison. In a second set
of binaries only, pass zero instead of the seven raw metadata words
to the recorder on a cold boot. Record every raw sample on warm boot
as before. Keep signature and resident results intact in both. The
new C transport can change layout or timing relative to the original.
Only compare matched arms within a transport. Predict zero differences
between the two arms in Count windows, resident words, store residues
and measured trace hashes. Any drift rejects that control. A recovery
would support controlling the primer, without identifying a particular
CRC instruction as the cause. Repeat the frozen model phases and four
challenges as a targeted diagnostic, preserving the original scores.
Keep every physical claim unresolved.

## Model results and decision

**Keep this pair offline.** DPC_CLOCK advances, but adding it to the
Count key made no additional correct held predictions. The first
transport failed its observer control. The second passed, permitting
the prespecified diagnostic on the same four challenge ordinals.

| Transport | Pairs | Count windows differ (phase 0 / 3 / 6) | Trace hashes differ (0 / 3 / 6) | Eligible |
|---|---:|---|---|---:|
| [Original](spref-results.json) | 96 | 17 / 20 / 13 | 28 / 26 / 28 | 14 |
| [Cold metadata zeroed](spref-followup.json) | 96 | 0 / 0 / 0 | 0 / 0 / 0 | 96 |

All 384 measured legs returned valid references. Status stayed at
128. The two clock signatures were (17, 17) and (17, 18). Neither
transport showed paired changes in store residues or guest resident
words. No control or context failed. In each transport, the overlap
rule above matched all 23,040 modeled observations. Among 2,304
gap-18 samples per direction, ACK returned old 1,696 times and
assertion returned old 1,984 times. All SP17 samples returned old.
All SP19–22 samples returned new.

In the follow-up, one group sharing the same Count key split into
two clock signatures. Both classifiers scored 3,744 correct, zero
wrong, zero mixed and 864 unseen of 4,608 held clock-arm targets.
The overlap rule uses internal issue timing unavailable to these
classifiers. Its success on its own model cannot identify the physical
state. The [38 shared historical misses](sp_queue.md) remain unresolved,
including the three divergent bits on identical recorded model paths.
These data give no basis for assigning a new physical phase or tuning
a latency. A future independent reference would need to separate more
cases at matched Count and survive the observer check before a lab run.

## Reproduce

Use this directory for the commands below. Source baseline is
`4fcd348` plus this standalone panel. No default images, global
registrations or console access are required. Run the offline audit
without the private binaries or packaging inputs.

```sh
python3 -B -m unittest test_spref
python3 -B spref_model.py score
python3 -B spref_model.py score --followup
make -s -j4 spref-images
```

The build checks the linked words against all four resident kernels.
It also checks that paired payloads differ only in three bytes at the
load immediates (PCs `0x80000d24`, `0x80000d34`, `0x80000d48`).
The SW and early Cause reads stay at `0x80001788` and `0x8000188c`.
Even groups read clock, odd groups read status. Groups 0–7 use
the original transport, 8–15 the second one. The schedule starts
at case 3100, 3120, 3140 or 3160 respectively. Each signature at
base + 12 precedes the seven raw observer words interleaved as
Count, DP, Count, DP, Count, DP, Count. The remaining 120 words use
the original trial order. Decode the warm leg only.

To regenerate with a licensed packaging reference and the three
[queue runners built from 71740da](sp_queue.md#reproduce), choose a
new private output directory. The script checks boot and payload
hashes, in-memory case registration and paired images before replay.

```sh
python3 -B spref_model.py build "$BUNDLES" "$REFERENCE" "$LICENSE"
python3 -B spref_model.py model "$BUNDLES" "$P0" "$P3" "$P6" | cmp - spref-results.json
python3 -B spref_model.py model "$BUNDLES" "$P0" "$P3" "$P6" --followup | cmp - spref-followup.json
```

Each receipt indexes runner SHA-256s by 0, 3, 6 and image SHA-256s
by ascending group, normal then silent. Job keys give phase, schedule
index, silent flag, fixed challenge ordinal and status flag. The
`words` digest covers all observed big-endian words. The `trace`
digest covers compact JSON arrays of 120 sets of four snapshots in
[queue field order](sp_queue.md#panel-and-checks). The offline test
rebuilds the guest words, verifies both receipts, rechecks the frozen
rules and repeats the historical collision test. Rechecking individual
snapshot fields requires the private replay above.
