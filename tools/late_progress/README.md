# What stops before 300 repeated VI samples?

In all six historical cases, **the first streak of 300 repeats starts
after the final SP launch**. The 300th repeat is a late symptom. Five guests keep
servicing VI interrupts. Resident Evil 2 stops clearing them. Only FIFA
continues to return controller button data after its stamp. None issues
another DP command through one billion cycles.

These are bounded software observations. Preserve all six C1 failures and
the original [commercial criteria](../rom_runner/C1.md). The experiment
does not establish silicon behavior, a release score or guest intent.

## Ordinary observations

The first four numerical columns are completed default steps. The base
is the first sample in the first streak of 301 identical PC and origin
pairs. Each stamp is 300 VIs later. The final two columns count confirmed
VI sources and successful P1 replies strictly after the stamp through END.

| Subject | Last SP | Last DP command and full sync | Base | Stamp | VI | P1 |
|---|---:|---:|---:|---:|---:|---:|
| Chameleon Twist | 34185435 | none | 35623911 | 129367911 | 2787 | 0 |
| FIFA Soccer 64 | 24068739 | 24069931 | 24687111 | 118431111 | 2822 | 2775 |
| Jet Force Gemini | 355919776 | 344855493 | 356853351 | 450597351 | 1759 | 0 |
| Mickey's Speedway USA | 204991877 | 204546550 | 250922631 | 344666631 | 2098 | 0 |
| Resident Evil 2 | 493206628 | 293188714 | 493665408 | 587409408 | 0 | 0 |
| Yoshi's Story | 100649531 | 100654362 | 102807111 | 196551111 | 2572 | 0 |

For five titles every complete interval after the stamp contains a
taken branch back to itself, observed from the resulting delay slot and
target. The corresponding VI assertion and clear counts differ by one
because a request was already pending at the stamp. The other 1320
intervals in Resident Evil 2 contain no such branch and no new VI edges.
All six show a halted RSP with BROKE set, DPC CURRENT equal to END and
FREEZE clear at each complete post-stamp VI. These samples argue against
an outstanding frozen command list. They cannot rule out an earlier
missing submission or missed completion.

Both controls spend time in self-branches too. Super Mario 64 enters one
in 2588 of 3182 complete VI intervals and reaches its last sync at
999597646. Mario Party 3 enters one in 2911 of 3086 intervals and
reaches its last sync at 987093237. Neither reaches 300 consecutive
matches. A self-branch alone cannot establish a graphics stall.

## What the guests do

### Chameleon Twist

Channel zero successfully answers one controller ID. Channels 1–3
return no device with controller mask 1. The other 38 passes are 20
EEPROM probes, 16 reads and two writes. There is no P1 button request
in those headers. PCs 800d5478 and 800d5480 clear the links of node
801bed98 at cycles 35000010 and 35000012. The first link points back
to the same node at 35000123. At cycle 35000130 the guest reads a link at offset
4 of node 801bed98. It uses the zero value as the address of a store at
PC 800dc134 on the next step. The guest clears both links again at
35301060 and 35301062. A second store at 800dbedc uses the same
zero link at cycle 35301179. After a final EEPROM write reply at
35303941, the guest follows the node's offset-zero link and faults on a
load from address 16 at 35304673. Each enters the refill vector. The
sequence resembles the [timer-list witness](../list_trace/README.md).
A common root cause is unproved. Trace the return site at 8007fa08 and
compare its link initialization to the first guest timer interrupt.

The first recorded event difference is SI DMA completion 7 at 25004904
in the 4 kbit run alone. The first changed VI sample follows at 25312071
(VI 61). The 16 kbit control still enters two code 11 vectors at
23440431 and 25593145 despite zero TLB refill transitions. The ordinary
run enters two code 11 vectors and the three refill vectors above.

The independent 16 kbit control stops controller traffic after one
controller ID and two EEPROM IDs. It reaches 1560 SP launches without a
single DP command. The disappearance of the repeat stamp cannot count as
a graphics recovery.

The first two SI requests in the default run occur at 23439009 and
23439437, only 428 steps apart. This meets the [SI comparison condition](si-plan.md).
The [disposable SI scheduler](../sp_progress/defer.py) shifts the second
request to 23445591 and the first Joybus pass to 23580590. The immediate
mode reproduces the ordinary 20M and 1B projections. The delayed mode
drops from 78 completed transfers to 12 with every SI assertion cleared
in both modes. It ends with six passes, no P1 replies and no SP launch
or DP command. Its first repeat stamp is 119993511. Applying this
schedule alone does not recover the guest.

### FIFA Soccer 64

Four guest SB operations at 13181022, 13181025, 13181027 and 13181030
clear the cached bytes at 800f1634–37. Physical memory agrees by
13241511. Neither CPU-visible nor backing word changes again through
25M. The watch cannot distinguish same-value writes from no writes.

At 24093559 the LW at 800b8e90 returns zero to r24. MTC1 and CVT.S.W
bring that zero into the subsequent division. At 24093568 the DIV.S at
800b8eb4 divides F18 (46ac3e00, 22047) by F8 (zero). FCSR changes
from 01000804 to 01008824 with round-to-nearest and FS set. F0 becomes
positive infinity (7f800000). TRUNC.W.S at 800b8eb8 then raises code 15
at 24093569, EPC 800b8eb8, destination 80000180, FCSR 01020824. The
last observed sync predates this vector. The trace explains
the exception but leaves the missing nonzero denominator unresolved.
Trace the writer expected to initialize the word and compare guest
initialization order with an independent execution.

The separate input probe alternates 30 VIs of Start and neutral input
from VI index 335 onward. The last successful Start reply is at
999939075. The same 3072 P1 replies now have 3072 supplied samples.
The four SP launches, 70 commands, four syncs and 118431111 repeat
stamp are unchanged. This rules out recovery via this specific stimulus.
A controller reply does not prove the guest used the data.

### Jet Force Gemini

The last DP sync precedes the last SP launch by 11064283 steps. PI
completes at 356394449. A code 11 vector at 356431642 is followed by
guest exception returns, a successful controller ID and a P1 response
at 356435975. That order rules out permanent execution in the vector.
A guest call at 80066e98 follows at 356436414. The callee saves state
on the stack through 356436431, including the value fffffff7. No further
OP previews appear through 356449000. This only constrains the
selected instructions at KSEG0 PCs backed by the first 8 MiB. The dominant post-stamp self-branch is 80066f10.
The guest reaches a persistent loop while VI service continues.
The call's purpose and the reason graphics submissions stop remain open.
Compare the guest call arguments and the last PI completion with an
independent run. The code 11 observation alone cannot explain the gap.

### Mickey's Speedway USA

At 205023817 the guest attempts SH of 11 through a zero r16 at
8006efc8 in a branch delay slot. The CPU enters 80000000 with BadVAddr
zero, Cause 8000000c and EPC 8006efc4. This is an observed store fault.
The later code 10 EXL transition at 205149458 proceeds to PC + 4.
It cannot independently establish a reserved instruction vector. P1
replies continue until 212161686. No further SP launches occur after
the null store. Trace the caller's pointer argument and its producer
across the preceding cache operations.

### Resident Evil 2

An earlier write of 1 at 490855091 is followed by a clear from PC
8009f890 at 491092887. PC 8009ec38 sets the CPU-visible word at
801344f4 to 1 at 493041899. RDRAM agrees at 493042236. Neither
observed value changes again through 493356000.

VI 1451 samples enabled interrupts at 493352928. The CPU vectors on
the next step. The last observed IE clear is at 493353703. ERET at
493353895 returns with Status 2000ff00. At 493354902
the guest polls 801344f4 at PC 8009f66c. From 493354902 to 493665408
the monitor records 103503 LW previews separated by three steps. r2 is
1 on subsequent previews. This finite interval shows the repeated load.
By VI 1452 Status is 2000ff00 with IE clear and MI pending is 0d
(SP, AI and VI). That state persists at the remaining VI samples.
The last DP sync precedes this masked wait by over 200M steps.
Trace why the previous clear path is absent and whether it requires an
enabled interrupt. Investigate the missing graphics work separately from
this later wait.

### Yoshi's Story

The last P1 reply occurs at 100623368. A controller ID follows at
100625406. The sole channel 4 transaction in the ordinary run is a
successful INFO reply at 100661274. Its response header shows no
missing device. The [EEPROM implementation](../../crates/pif/src/eeprom.rt)
returns type byte 80 for 4 kbit and c0 for 16 kbit. Changing only
capacity leaves the sampled execution identical through VI 296.

The two bounded post-step PC sequences agree from 100661100 through
100661771. At 100661766, SH at 80089164 stores 8000 versus c000 to
800fa252. LHU at 80089178 reads that halfword at 100661769. The first
observed PC split is at 100661772. From 80089184 the 4 kbit case takes
80089198 while the 16 kbit case proceeds to 80089188. Both bounded
runs match their own longer traces through all common complete VIs.

Both runs enter the same three code 11 vectors. The first changed
event in the per-VI observer is an additional INFO in the 16 kbit run
at 100664631. An EEPROM block read follows at 100666149. The first different complete VI observation is
297. The sync total first exceeds 248 at VI 890, with sync number 249
at 285953619. Changing EEPROM capacity shifts graphics production by
more than a repeat interval. Stopping at the original stamp could miss
this result.

| Yoshi configuration | VI | SP | Syncs | Commands | P1 | Samples | Unique CRCs | Changes | Stamp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Ordinary 4 kbit | 3174 | 495 | 248 | 14822 | 251 | 248 | 3 | 3 | 196551111 |
| Separate 16 kbit | 3174 | 5123 | 1823 | 1348520 | 3123 | 3108 | 36 | 37 | none |

Hardware configuration needs independent corroboration before changing
any launch policy. Keep this observation separate from C1 scoring.

## Reproduce and check

Use the [frozen design](plan.md), [SI condition](si-plan.md) and
[capacity test](eeprom-plan.md). Run from the project root with Python
3.11+, cargo-rattle and a private scratch directory outside Git. Keep
all binaries, traces, synthetic pads and dumps there. Set PANEL to the
reviewed 42-title [C1 subset](../rom_runner/C1.md), FLEET to its input
archive, ROMS to the verified image directory and IDENTITIES to the
317-row input inventory. Require the original local classifier and
manifest. The host checks their identities without executing fleet code.

```sh
umask 077
export TMPDIR="$WORK"
python3 -B tools/late_progress/stage.py "$WORK/late"
python3 -B tools/late_progress/focus.py "$WORK/focus"
python3 -B tools/sp_progress/defer.py "$WORK/delay"
for build in late focus delay
do
  (cd "$WORK/$build/tools/rom_runner" && cargo-rattle build --release) || exit 1
done
export LATE_RUNNER="$WORK/late/tools/rom_runner/target/release/rom_runner"
export FOCUS_RUNNER="$WORK/focus/tools/rom_runner/target/release/rom_runner"
SI="$WORK/delay/tools/rom_runner/target/release/rom_runner"
python3 -B -m tools.late_progress.run "$LATE_RUNNER" "$FLEET" "$ROMS" "$IDENTITIES" "$PANEL" "$WORK/logs" --workers 2
export PANEL LATE_LOGS="$WORK/logs"
python3 -B -m tools.late_progress.report "$PANEL" "$WORK/logs"
python3 -B -m tools.late_progress.supplement "$WORK/extra" "$WORK/logs" "$PANEL" \
  --runner "$LATE_RUNNER" --focus "$FOCUS_RUNNER" --si "$SI" \
  --fleet "$FLEET" --roms "$ROMS" --identities "$IDENTITIES"
python3 -B -m tools.late_progress.supplement "$WORK/extra" "$WORK/logs" "$PANEL"
export LATE_EXTRA="$WORK/extra"
python3 -B -m unittest discover -s tools/late_progress -v
```

The commands use separate 20M and 1B invocations of
`--c1 ROM PAD CYCLES TV EEPROM`. The limit also stops at 10,000 VIs.
Use the ordinary recorded controller mask 1, ROM-specific synthetic
8 MiB IPL3 and TV 1. Mario Party 3 uses 16 kbit and the others use
4 kbit. The original VI-indexed streams include empty pads for FIFA
and Mickey. Recompute both hashes per title from IDENTITIES. The
[ordinary hashes](reference.json) bind every diagnostic line. Removing
only the new records must reproduce the archived C1 bytes. Compare
all complete VI records through 20M and every event through that cycle.
The 20M END between VIs is an extra sample.

LAST records the latest producer cycles. CPU records the guest state,
self-branches and VI counters. DEV includes RSP, DPC, MI, SI and activity
totals. DMA records the first 128 SI completions. PACKET records dispatched
Joybus headers after processing. A flagged TX advances past both
masked lengths and consumes a channel without emitting a record. TRAP records rising EXL with nonzero
exception code. Filter to actual vector destinations because writing
Status can raise EXL with a stale code. This misses nested exceptions.

The capacity comparison checks all VI observations and timestamped
PACKET, TRAP, DMA, EDGE and TICK records before the first channel 4
transaction. It reports the first changed event and VI separately.
DMA recording stops after 128 transfers. Counts of rising EXL with
TLB codes can differ from confirmed vector entries. The report records
vectors as cycle, code, pre-step PC and BadVAddr, which may be stale
for exceptions that do not update it.

The bounded focus build accepts additional decimal arguments
`BEGIN END WATCH` from [the case list](supplement.py). WATCH is a
physical word offset. It compares post-step CPU-visible and physical
memory. For instruction previews Config.K0 equal to 2 selects the
physical RDRAM word. Other values use KSEG0 I-cache visibility.
Both paths apply the CPU reverse-endian word selection before fetch.
OP covers primary opcodes 32 through 63, LDL, LDR, JAL, JR, JALR,
REGIMM link branches and ERET. COP1 previews are separate. Ordinary
branches and register operations can execute without either record.
An interrupt can preempt a preview. POST adds the resulting PC, status,
cause and selected registers for intervals up to 10000 steps. The
[supplemental hashes](supplement.json) bind the additional logs.
Do not infer hardware behavior from a hash match.

## Provenance

The reviewed replay ran 2026-12-31 15:23:31–15:49:32 UTC.
Disposable runners were built
with cargo-rattle 0.1.0-preview.3+5e4eded2ac55. Private batches launched
the runners with the arguments listed in the public reproduction
scripts. The two report commands independently rechecked those outputs. The [reviewed C1
panel](../../_bmad-output/initiative-rattlen64-full-completion/tickets/epic-commercial/tickets/story-separate-genuine-stalls-from-interrupt-counts-result.md)
identifies the private subset.json with the per-title configurations,
ROM, pad and ordinary log hashes. All digests below use SHA-256.

| Input | Digest |
|---|---|
| 317 identities | `c144284865c824bc2853382ec22f88e16edf2d7ebb0fb52ae13333f96c71afcd` |
| Reviewed subset | `d1f29d6e7ec86c7f43a51a44b5d646c8769cfe2b973068f765291c803a8fc5ba` |
| Console source | `c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372` |
| Staged ordinary and focus crates | `e3a2697abc4ae83c0d2242d5deebf0d6c48eb46eae1aee2b0122f285ff9508be` |
| Staged SI experiment crates | `3c6d571bdde02112c7b9bc55adc452e9e23b01d3ed135f9e77154a3f57101a54` |
| Ordinary diagnostic c1.rt | `851120e0877efb6d524c987d1f58ccc3341f02cd4a9c7c70d8dc11113e67c572` |
| Focus diagnostic c1.rt | `812f086b918bd04ea7122dd282c7882417c552711a15cac9a92c20d176b1f52f` |
| SI experiment c1.rt | `705abefcad9ec9a80dc5b0c286eec621d0c171c68234573385b2c4ea0cd4d852` |
| Ordinary diagnostic executable | `55e1019e09a453d3d7638b98e2e00eacd45dae5ace99f664044c6b3f9b3d7137` |
| Focus executable | `cce2991587bd0e99dabd0295eefbeff22633d382f96bbc7c5cefc85f862e650f` |
| SI experiment executable | `a2921179f0134c12a801e9c93b883782e9daf00ba249bdbbc643d8a9d96322fd` |
| Start pulse stream | `bbfe8f71821e987a674eb05e603168311adf2165db9008b12033f933b43e6f3b` |

The staged ordinary and focus crate trees omit the host test
`bits/tests/diff_softfloat.py`. A recursive comparison excluding target
directories found no other crate difference. The separate SI build
changes the disposable scheduler. None of the instrumentation was
proved. Keep release proof, platform regression and full-library
verification separate.

## Verification

On 2026-12-31 at 16:00 UTC all 19 tests passed with both observer
executables and the private logs. Synthetic code exercises taken and
untaken branches, delay-slot faults, cached stores, packet handling,
command versus sync, and infinity versus finite conversion. The old
observers missed channel 4 INFO following flagged TX and omitted LDL,
LDR, JALR and four REGIMM links. The new tests reproduced both omissions
before correction. The rebuilt observers passed those tests and all 36
fresh logs retained their original digests.

A subsequent synthetic test exposed a stale cached jump preview when
the CPU executed a replacement load with Config.K0 set to 2. The
corrected focus runner repeated all ten affected logs from 15:56:36
through 16:00:16 UTC with identical bytes. The 26 unaffected logs were
reused after hash verification. The updated supplemental report adds
capacity event differences, distinct framebuffer CRC counts and vector
observations. The ordinary report is unchanged.

Corrupt
diagnostics, panel membership, ordinary output and the subset receipt
were rejected. The ordinary verifier checked 16 logs including exact C1
projection. The supplement verifier checked 20 logs with 10 bounded
focus runs and five paired sensitivity runs. SHA-256 of the JSON stdout
from each report command was as follows.

| Report | SHA-256 |
|---|---|
| Ordinary | `8ff393c2d2c151787ff046814035fae6d0f8d7520213c23fc5343e96b6882469` |
| Supplement | `736a9b1ab8fb8e7d72c2d596b893e73c8dea99725f5af86c73a1aba36f4e0e77` |
