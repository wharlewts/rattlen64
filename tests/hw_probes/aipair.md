# Can a second LEN read separate an early sample from late DMA?

**Only for a sufficiently late first transfer.** With the service
delayed 30 clocks the second LEN still reported the original descriptor.
A delay of 29 let that read observe the transfer. Sampling the first
LEN nine clocks early gave the same guest values as delaying service by
nine clocks. These controls validate an experimental model distinction.
All ten physical differences from the [earlier images](aicarry.md)
remain unresolved.

## Guest and observer

The [plan](aipair-plan.md) fixes both guest variants and the timing
predictions. The [builder](aipair.py) modifies a private source copy
of [paused](probes/next_paused_asm.S). It checks the entire linked
kernel and every payload byte outside the designated edits. Keep the
original MI read as a separate control.

| Address | Original | Sham | Paired |
|---|---|---|---|
| 0x80000824 | STATUS | STATUS | STATUS |
| 0x80000828 | LEN | LEN | LEN |
| 0x8000082c | MI_INTR | LEN | LEN |
| 0x80000834 | Mask bit 2 | Mask bit 2 | Shift left 12 |

The paired word keeps STATUS mask 0xc0000001, the first LEN shifted
left three and the second shifted left twelve. LEN is a multiple of
eight in this panel, so the sham contributes zero. Neither modified
arm records MI for this sample. The 1,048,576-poll recovery bound,
later ACKs and other records are unchanged. These are synthetic
discovery guests using the local IPL3 stub.

All 48 baseline runs matched the passive observer byte for byte.
Across 288 paired versus sham trial comparisons, the trigger clock
changed 192 times. Across 288 paired versus original comparisons,
it changed 262 times. All common guest fields agreed. The primer
duration can change when the reporting code processes different
values. Use the same image for each timing intervention.

## One altered read or one delayed beat

The [diagnostic patch](../../tools/timing_candidate/ai-pair.patch)
runs only on the measured warm leg. It changes exactly one trial.
For an early sample, advance a copy of AI state to nine clocks before
the usual sample and deliver that LEN to the destination register.
Alternatively extend the first prefetch countdown after enable. Keep
the image, challenge, primer step count and prior trace prefix fixed.
The parser verifies the actual queue at the end of each step alongside
the separately latched register. Other trials and every other guest
word reproduced across all 192 interventions.

| Intervention | First LEN +8 | Second LEN +8 | Second LEN unchanged |
|---|---:|---:|---:|
| Sample first LEN nine clocks early | 32 | 0 | 32 |
| Delay by 9 | 32 | 0 | 32 |
| Delay by 29 | 32 | 0 | 32 |
| Delay by 30 | 32 | 32 | 0 |
| Delay by 31 | 32 | 32 | 0 |
| Delay by 40 | 32 | 32 | 0 |

All affected windows ended their reads at clocks 22, 45 and 67
after enable. The last LEN samples at 66. With a 30-clock extension,
the transfer occurs at 37 + 30 = 67. The guest still observes the old
LEN even though the queue advances by the end of that instruction.
The 32 ties exercise both read orders, both reporters, two challenges
and four targets, 2404, 2411, 2413 and 2416. These are matched controls.
A one-iteration hold can also give 256 twice. All 96 primed short-hold
paired windows began with 16 ready bytes and gave that result with no
additional delay. Always keep that control separate from the original
8,192-iteration hold.

## Verification

From this directory, rescore the [receipt](aipair-results.json)
and check the mutation and packing controls.

```sh
python3 -B aipair.py
python3 -B -m unittest test_aipair
```

The baseline array follows the order of `BASE` in the driver. Each row
retains primer and guest steps, stdout and trace digests, a digest of
the other 94 guest words, and all 18 windows. Window fields are trial,
trigger clock, slots, head, tail, ready bytes, countdown, DAC phase,
three relative load completions, two lengths and the guest word.
The original control has no second length. The edits array follows
`FAULTS`, keeping steps, both job digests, the lengths and the word.
The public scorer checks the observations. Rechecking private traces
needs the original toolchain and binaries.

Use the [AI window](../../tools/timing_candidate/ai-window.md)
warm builds with the diagnostic patch on top of `ai-window.patch`.
Its patched runner source SHA-256 is
`cc5e72f2f3e91f4efb3d4b43898fabc535e9324b258a635edba783ed2adb6264`.
Use `ai-{overlap,wait}-warm` in OBS and the corresponding
`raw-{overlap,wait}-warm` binaries from [offsets](aioff.md) in PLAIN.
Choose fresh private output directories under build.

```sh
python3 -B aipair.py --replay build/paired "$PLAIN" "$OBS" build/paired-jobs \
  --reduce build/paired build/paired-jobs
```

Scope is synthetic warm NTSC I_boot, 8 MiB, no controllers, 50 million
steps per leg, 120 seconds per invocation. Image and runner hashes are
in the receipt. No cold results pooled, physical runs or proof axioms.
All timing is UNPINNED.
