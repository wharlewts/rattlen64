# Which AI read sees eight bytes?

**At 15 intervening NOPs the first load still saw the descriptor.
At 16 it was gone.** All 96 initial warm model runs agreed.
The [single-trial intervention](#changing-only-one-warm-trial) below
shows why the result at 15 depends on trigger alignment. Swapping STATUS and
LEN swapped which register reported the active descriptor. The second
load always reported idle or zero length. This is an offline result for
two experimental models. There is no physical timing calibration.

The [initial plan](aioff-plan.md) froze the offsets and controls before
replay. Each initial guest uses a [handwritten kernel](probes/next_aioff_asm.S).
It clears a guarded silent region and issues a single eight-byte transfer
at a time. Each initial trigger store is in the same JR delay slot at 0x800007f4.
The jump selects 0–23 resident NOPs ending at the same first load at
0x80000854. Each setup and read uses aligned MMIO. No assertion is made
about audio output or command propagation time on a console.

| Profile bit in next_aioff0–7 | Clear | Set |
|---|---|---|
| 0 | STATUS then LEN | LEN then STATUS |
| 1 | Enable first, then submit | Submit disabled, then enable |
| 2 | 64 hold iterations | 8,192 hold iterations |

These are standalone discovery guests with a clean-room IPL3 stub.
Use only for the warm pipeline model. The primer publishes its completion
word and zero placeholders for all other observations. This keeps the
primer CRC independent of measured register values. Each measured
guest has 124 records. Case 3480 contains completion 0x41494f31, empty
entry status, IRQ after initial ACK and empty exit status. Cases
3481–3504 are indexed by the number of NOPs. Each has five packed
snapshots as in [paused](paused.py), with status mask 0xc0000001,
LEN shifted left three and MI.AI masked to bit 2.

1. Check empty status, zero LEN and IRQ clear before setup.
2. Check immediately after the first write. With DMA disabled, expect
   BUSY, LEN eight and MI.AI. With only CONTROL written, expect zero.
3. Repeat that check after the hold. Then ACK MI.AI.
4. Perform the trigger, the selected pad and the paired reads. MI_INTR
   comes last. Only a new submission should signal a start.
5. Require bounded idle, disable DMA, acknowledge and recheck zero.
   A 1,048,576-poll timeout replaces the signature with the failed
   wait ordinal. Abort without writing CONTROL on that path.

## First and second read timing

The [host observer](../../tools/timing_candidate/ai-offset.patch) traces
every instruction from the jump through MI_INTR and marker clear.
All 96 instrumented runs matched the plain stdout byte for byte,
including primer and measured step counts. All 2,304 windows had the
predicted queue and IRQ state. No controls failed. The before-trigger
descriptor and the 37 clocks remaining at the trigger were checked
directly. Independent device advancement from that state matched
every observed step. Each NOP cost one CPU clock. AI register loads
ended 22 or 23 clocks after their start. MI_INTR took 15 or 16.

The boundary distinguishes two instants. In both
[overlap](../../tools/timing_candidate/tandem.patch) and
[wait-first](../../tools/timing_candidate/drain.patch), MMIO service
precedes register sampling. [N64::step](../../crates/n64/src/lib.rt)
ticks timers after executing the instruction. In 144 windows the first
read ended exactly 37 clocks after the trigger. The register still
reported BUSY or eight bytes. The queue was empty at the end of that
same instruction. Treating the post-step queue as the read result
therefore misses 144/2,304. Sampling one clock earlier accounts for
all 2,304. This explanation was checked after the first pilot.

| First load ends at | First register still active | Post-step queue still active |
|---|---:|---:|
| +36 | 96/96 | 96/96 |
| +37 | 144/144 | 0/144 |
| +38 | 0/48 | 0/48 |

There were 1,152 paired windows per comparison. Hold duration,
submission versus enable, read order and observer each changed zero
read durations and zero normalized old/new outcomes. Switching the
lane model changed 672 durations but zero old/new outcomes. The
[public reduction](aioff-results.json) retains each register value,
the trigger cycle modulo three, read completion offsets, post-step
occupancy and digest references. For every window the clocks are
relative to the end of the trigger step. Matched repetitions are
controls, not independent timing measurements.

## Exact-image historical comparison

The [six repeat runs per profile](../../docs/validation/architecture-repeat.json)
used the **older** zero and paused discovery images. We checked their
ROM hashes against the [job ledger](../../tools/timing_candidate/matched-jobs.csv)
and reconstructed the [previous AI comparison](../../tools/timing_candidate/ai-window.md).
Keep these original predictions separate from the offset experiment.
The columns below use the old model's LEN completion offset minus
one clock and the hardware LEN values in acquisition order.

| Original case | Overlap sample | Wait-first sample | Hardware bytes | Other mismatches |
|---|---:|---:|---|---:|
| 2259.1 | +44 | +43 | 0, 8, 8, 8, 8, 8 | 1 |
| 2404.3 | +44 | +44 | 0, 0, 0, 0, 0, 8 | 3 |

For these twelve observations, any deterministic rule using only
those modeled offsets must disagree at least six times for overlap
and twice for wait-first. Within an offset bin it can choose only
one outcome. The two guest contexts are distinct. A rule using other
inputs need not obey this bound. The hardware clock of a read is
unknown. All ten observed LEN differences in the original repeat
comparison remain open, including the four outside these anchors.
No physical sample exists for the sixteen new images. Timing stays
UNPINNED with no additional proof axioms.

## Changing the phase on every trial

The [second plan](aioff-phase-plan.md) adds eight words, moving the
trigger to 0x80000814 and the first load to 0x80000874. A branch
executes 0, 1 or 2 extra NOPs before each trigger. Its displacement
is the only varying byte in the payload across a phase triple.
Profiles 8–15, 16–23 and 24–31 correspond to these three delays.
Their low three bits retain the initial assignments. Three new
challenges, ordinals 4–6, produced [288 warm jobs](aioff-phase-results.json).
All three trigger residues occurred. There were 288 first loads
ending at +23, a duration absent from the first study.

On wait-first, all 1,152 triples advanced in order through the three
residues modulo three. On overlap, only 96/1,152 did. This rejects
the stronger prediction that one NOP more on every trial always
advances a given later trigger by one clock modulo three. The added
NOP also changes earlier trials. In one overlap example the targeted
trigger cycles were 11406987, 11407002 and 11407147 even though the
branch delays were 0, 1 and 2. All 96 triples with differing old/new
outcomes were at offset 15. No other offset split.

## Changing only one warm trial

The [third plan](aioff-target-plan.md) isolates the single ambiguous
offset. Profiles 32–35, 36–39 and 40–43 vary the pre-trigger delay
by 0, 1 and 2 NOPs respectively, always with the short hold. The
low two bits retain the initial trigger and order assignments. The
guest passes its reset type into the assembly. Only warm trial 15
(case 3496) reaches the variable branch at 0x800007fc. Its delay
slot at 0x80000800 executes for all three arms. The trigger is at
0x80000834 and the first read at 0x80000894. No pre-trigger delay
is introduced on earlier measured trials or in the primer.

All 48 [matched triples](aioff-target-results.json) had equal primer
lengths. Recorded traces of the first fifteen windows and the target
setup through the varying branch delay slot were identical within
each triple. Every trigger advanced by exactly one and two CPU clocks
from the zero-NOP case. The check covers sampled registers and timing.
It does not compare every console state field or trace the full primer.

| Model and first sample | No extra NOP | One NOP | Two NOPs | Triples |
|---|---|---|---|---:|
| Overlap | +38 empty | +37 active | +37 active | 24 |
| Wait-first | +37 active | +37 active | +38 empty | 24 |

Here empty means the first register returned BUSY clear or LEN zero.
Active means BUSY set or LEN eight. A later trigger can still see the
older value. In one overlap triple the first two triggers occurred
at CPU clocks 11407012 and 11407013. Both first loads finished at
11407050. The first sampled the descriptor 37 clocks after the trigger
and the second sampled it after 36. The descriptor had moved by the
time of the former sample only. This follows the experimental three-to-two
clock alignment rule. It does not establish a silicon phase.

Among 384 later trial comparisons, 72 differed in read timing, and
none differed in normalized old/new output. Across all three panels
528/528 plain and instrumented stdout pairs matched. All 12,672
first-read observations agree with the pre-final-tick rule. A check
based only on queue state after the instruction misses 600. The
[initial archive](aioff-results.json) uses 96 jobs, the second 288
and the third 144. All new images remain offline. None of the
twelve historical measurements above were rescored as successes.

## Reproduction

Use the exact ROM SHA-256 lists in the reductions, indexed by profile
number within each panel, then normal/silent. Scope is warm I_boot, NTSC, 8 MiB, no
controllers, 50 million steps per primer and measured leg. HOST holds
the plain runners raw-{overlap,wait}-warm. MON holds the same builds
with the observer patch under aiobs-{overlap,wait}-warm. Build from
48c856f with the crates portion of tandem.patch, drain.patch only for
wait-first, lane.patch, and the host warm-entry.patch. Use a fresh
private JOBS directory outside the repository. Fixed challenges
are model-only and must never be reused for hardware. All commands
below run from tests/hw_probes.

```sh
make -j4 aioff-images aioff-phase-images aioff-target-images
python3 -B -m unittest test_aioff
python3 -B aioff.py
python3 -B aioff.py --phase
python3 -B aioff.py --target
python3 -B aioff.py --build build "$HOST" "$MON" "$JOBS" --replay > "$RESULT"
python3 -B aioff.py --build build "$HOST" "$MON" "$JOBS" | cmp - "$RESULT"
```

For each follow-up add `--phase` or `--target` to both private commands
and use a distinct fresh JOBS directory and RESULT file. The first two
commands check the 156, 164 and 172 linked instructions per image,
rejection of altered words and archive integrity. The score command
checks the scope, timing, packed words and original visit. Rechecking
instrumented traces requires the private replay. Keep all images,
challenge manifests and logs outside version control.
