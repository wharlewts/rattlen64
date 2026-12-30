# Paired platform probes

Build the Rattle runner on x86-64 Linux and install Python 3.10+ plus the big-endian GNU MIPS cross compiler and binutils. From the repository root run

```sh
(cd tools/nemu64_runner && cargo-rattle build --release)
make -C tests/hw_probes -j4 run
python3 -m unittest discover -s tests/hw_probes
```

Use `CROSS=mips-linux-gnu-` to resolve the cross tools via PATH. The Makefile shares each measured assembly object between two builds and checks selected emitted machine words. The normal build emits intermediate N64C checkpoints. The silent build only emits the final N64P block. These images use an emulator IPL3 stub. Do not flash them to a console.

The four legacy groups run alongside the [platform regression](#platform-regression-pair).

| Group | Cases | Records per build |
|---|---|---:|
| next_tc | T01–07 Compare boundaries, Count writes, phase, COP2 lanes, cross-register transfers, alignment and reserved encodings | 56 |
| next_ch | T08–11 CTC1 exception, self-modifying code, software interrupt and Random/Wired | 33 |
| next_tm | T12–17 exception roundtrip, CACHE, loads and stores, branch likely, interlocks and RSP/DPC clocks | 44 |
| next_cf | T18–20 I-cache writeback, partial stores with MI Repeat, NaNs and underflow | 60 |

Each invocation creates a fresh directory under `build/` with per-run JSON and raw logs. The runner uses a cold 8 MiB IPL3 boot, no controller inputs, 50 million steps per image and a 120-second host timeout. It checks a fresh nonce and sequence, record order, final block CRC, EMUX exit, the guest expectations, and the 24 T19 model predictions including byte lanes and guard words. A run fails on a mismatch between paired final records. The four legacy groups ignore provisional checkpoints.

Records are arrays of sequence, case ID, parameter index, failure flag, expected word, observed word, auxiliary word and detail word. T01–T20 use IDs 1001–1020. See each group's C driver for field packing. T01 reports a missed IP7 after 4,096 polls in auxiliary bit 31. T17 reports a timeout in detail bit 31 on its RSP record. A bounded poll timeout can be a valid observation even when the ROM completes.

T12 measures the warm exception path. Its arming routine clears all four cache lines of the diagnostic buffer through KSEG0. The handler uses the same alias so that uncached diagnostic reads cannot add RDRAM refresh delays inside the measurement. The Count phase check skips exactly one NOP before any alignment padding. Compare T12 results only across runs with the same diagnostic mapping. The other probe groups continue to use KSEG1.

Matching pairs establish repeatability for the emitted fields under these two logging configurations. The remaining 155 records are discovery data. Timing remains UNPINNED and hardware agreement is unresolved for all 20 cases.

## Offline timing experiments

Start with the question you want to test. Each linked report gives the
image and runner identities, inputs, state assumptions and limits.
An observation in these experiments describes an emulator build. It
cannot calibrate a console clock.

| Question | Experiment | Important control |
|---|---|---|
| Does instruction fetch hide part of a DP transfer? | [Odd and even lists](dpedge.md) and [selective prefill](dpprime.md) | Compare the first list with the warmed lists. Reverse FLUSH order. |
| Which timings can the guest distinguish? | [DP grid](dpgrid.md) | Read pad 12 before using the independent pad 8 order check. Retain conflicting reads. |
| Does a status write cancel pending work? | [Counter clears](dpclear.md) and [redirects](dpredirect.md) | Compare duplicate END with a new START. Acknowledge the first interrupt before looking for a second. |
| When is a new command source observed? | [DMEM wrap](../../tools/timing_candidate/dp_source.md) and [mixed commands](../../tools/timing_candidate/dp_mixed.md) | These call the device directly. Compare source selection with divider progress separately. |
| Could an adjacent audio sample explain a +8 length? | [Offsets](aioff.md), [carryover](aicarry.md), [poll shifts](aipoll.md), [service contention](aiservice.md), [phase drift](aidrift.md), [paired reads](aipair.md) and [swapped reads](aiinter.md) | Keep STATUS and MI fixed and check unrelated controls. |
| Does the CPU instruction position affect SP interrupts? | [Row reads](spram.md) and [dispatch](sp_dispatch.md) | Keep instruction count fixed while moving a delay across observer stores. |
| Can a guest distinguish the SP read orders at phase six? | [Matched primers](sp_flip.md), [branch skips](sp_skip.md), [video interference](sp_reference.md) and [brief blanking](sp_blank.md) | Keep the branch delay slot and the observer addresses fixed. Report unknown clock signatures separately. |
| Which loads inherit a refresh stall? | [Service](vi_service.md), [guest delay](vi_delay.md), [other windows](vi_transfer.md) and [row transitions](vi_boundary.md) | Separate continuous schedules from synthetic changes of phase. |

From this directory, build and check the emitted words in a private
temporary directory. These targets do not upload or reset a device.

```sh
out=$(mktemp -d)
make -j4 BUILD_DIR="$out" dpedge-images dpprime-images dpgrid-images \
    dpclear-images dpredirect-images spram-images aioff-images
make -j4 -f Makefile -f Makefile.vitransfer BUILD_DIR="$out" \
    videlay-images vitransfer-images
```

A successful build checks the assembly and layout. Use the linked
scorers for the archived results. For a fresh replay, follow each
experiment's manifest procedure. A changed executable, image, input
challenge or reset domain needs its own record. Report unresolved
hardware differences separately from guest expectation failures.

## Platform regression pair

Run `make regression` from the root with the Rattle preview kit, Python 3.10+
and GNU big-endian MIPS tools. `make regression-images` builds all 88 regression images and four VI diagnostics,
checks the linked instructions in both variants and runs host tests without
the Rattle kit. GitHub Actions runs the latter and the source policy check.
The [negative controls](negative_controls.py) flip one bit in the first
checked instruction in each linked image and require the instruction
checker to reject it. Each of the 44 regression profiles also gets one
altered final observation with a valid CRC. Each VI diagnostic gets a
corrupt data guard. All changes are in memory and no modified image
runs on hardware. These synthetic decoder checks are separate from
proof mutations and hardware observations.

Images and raw logs remain in the ignored `build/` directory.

| Group | IDs after preflight | Records | Observations |
|---|---|---:|---|
| next_rg | 1021–1023 | 22 | Branch delay slots and annulment, big-endian lanes, stale aliases, writeback and refill |
| next_fp | 1024–1029 | 39 | COP1 result bits, conversions, signed zero, comparisons, rounding and exception flags, software interrupts |
| next_sp | 1030–1039 | 42 | SP semaphore, two-way strided DMA, RSP execution and BREAK, MI masks, DP SyncFull |
| next_vi | 1040–1049 | 28 | VI blank and active readback with two origins, cache visibility, register restoration, DP freeze |
| next_edge | 1050–1055 | 121 | Single and double cancellation on both sides of an empirical cutoff and MUL at the normal boundary, all four rounding modes |
| next_join | 1060–1079 | 121 | SP DMA against clean and dirty cache lines, neighbor data, eviction, byte lanes and trigger PCs in both halves of RDRAM |
| next_si | 1090–1099 | 61 | SI DMA, INFO and READ replies, guards and interrupt acknowledgement with a synthetic neutral controller on channel 0, no Pak |
| next_ip | 1100–1107 | 105 | Cause.IP2 before and after masking SP with eight instruction gaps |
| next_regs | 1130–1139 | 75 | Set, clear and preserve SP signal bits independently while halted |
| next_cpu | 1140–1149 | 45 | Wired, Random, Index, PageMask, PErr, tags, Count/Compare, LL/SC and LLD/SCD |
| next_pi | 1150–1159 | 37 | Read 16 synthetic cartridge bytes into both memory regions, check guards and acknowledge the PI interrupt |
| next_ai | 1160–1161 | 11 | Audio address and length double buffering, busy and full bits, drain and interrupt acknowledgement |
| next_fill | 1170–1179 | 123 | RGBA16 and RGBA32 writes, scissor and guard words, DP interrupt, RDRAM and XBUS sources |
| next_gap | 1180–1187 | 65 | NOP and integer slots, two store offsets, first and repeated IP2 samples |
| next_exc | 1201–1210 | 123 | SP delivery, IE, IM2 and MI gates, ordinary and delay-slot AdEL and SYSCALL, TLB refill and matched invalid |
| next_burst | 1230–1239 | 121 | Odd PI lengths, destination offsets and transfers across a 2 KiB boundary |
| next_fifo | 1250–1252 | 16 | Submit 64 bytes while AI already holds 256 and 1,024 bytes, inspect length class and two acknowledgements |
| next_line | 1261–1264 | 23 | VI matches at half-lines 80 and 160, latch and CURRENT acknowledgement |
| next_irq | 1281–1285 | 123 | PI, DP, AI and two VI interrupts, delivery controls, handler entry and ERET |
| next_fine | 1300–1312 | 79 | Gaps 4–16 at two store offsets, invalidation followed by two repeats |
| next_queue | 1321–1327 | 115 | One, two and three audio submissions with varied lengths and post-drain sampling |
| next_phase | 1340–1345 | 61 | Selectively invalidate lines around a fixed store and sample, vary pre-store NOPs |
| next_cross | 1400–1405 | 121 | Cross pre-store work and invalidated instruction lines |
| next_edges | 1410–1415 | 121 | Change the MI mask or SP source and repeat unchanged commands |
| next_predict | 1420–1425 | 97 | Reserve a store placement, gaps and a pending DP source |
| next_offsets | 1430–1454 | 101 | Move the first instruction line boundary while controlling the gap |
| next_retained | 1501–1505 | 69 | Sample SI at entry, repeat INFO and READ, acknowledge with zero and eight |
| next_marker | 1511–1512 | 30 | Check a warm SI address marker without a PIF transfer |
| next_markdma | 1521–1522 | 36 | Repeat after serialized controller identification |
| next_multi | 1601–1605 | 123 | Two pending MI sources, partial acknowledgement, reassertion and ERET |
| next_tones | 1611–1614 | 74 | Equal-length audio signals with independently recorded output |
| next_nested | 1701–1710 | 124 | Compare exception vectors, EPC and BD before and during EXL |
| next_flush | 1751–1753 | 73 | Bracket DP flush with busy samples and recovery controls |
| next_post | 1800–1829 | 121 | Straight-line sweep of SP and MI store delays |
| next_sled | 1840–1869 | 121 | Test the frozen thresholds at fixed instruction addresses |
| next_conflict | 1900–1911 | 117 | Simultaneous set and clear commands on MI masks and SP sources |
| next_sibits | 1951–1956 | 119 | Read back low SI address bits immediately and after SYNC |
| next_blind | 2001–2006 | 106 | Shuffled equal-length audio buffers with a separate decoding key |
| next_siword | 2051–2056 | 119 | Check SI address alignment on additional word patterns |
| next_latch | 2101–2106 | 106 | Change the pending audio address separately from the length |
| next_order | 2150–2179 | 121 | Compare IP2 after device reads, arithmetic stalls and cache misses |
| next_maskall | 2201–2212 | 128 | Sweep 4,096 mask commands from each of 64 initial states |
| next_zero | 2251–2280 | 124 | Submit short and masked-zero audio lengths at three queue depths |
| next_paused | 2401–2418 | 112 | Repeat short audio submissions while disabled, then enable playback |
| next_alu64 | 4000–4009 | 127 | 64-bit shifts, 32-bit non-canonical shifts, 64/32-bit multiply/divide, unaligned loads/stores, overflow traps |
| next_fpext | 4100–4109 | 119 | COP1 subnormal flush/traps, explicit rounding conversions, 64-bit CVT.L bounds, all 16 C.cond codes, SQRT/ABS/NEG, enabled FPU traps |
| next_tlbext | 4200–4209 | 111 | Variable PageMask sizes, Global/ASID matching, TLB Modified/Invalid/Refill stores, TLBP/TLBR masking, register and immediate traps |
| next_rspvu | 4300–4309 | 126 | RSP Vector Unit multiply/accumulate, saturation, add/sub/carry, comparisons/VCL/VCH/VCR, RCP/RSQ reciprocal tables, vector loads/stores and shuffles |
| next_silicon | 4400–4413 (excl. 4402) | 101 | Physical-N64-confirmed SC/SCD with LLBit=0, CPU/RSP branch-in-delay-slot, RSP read-only COP0 and undef SPECIAL, SI PIF ROM lockout, PI_RD_LEN alignment, COP1 BC1*/O\|I traps/FS=1 cancellation, Config EP mask, KX=0 TLBL Refill, *AL $ra and LWL/LWR/LDL/LDR BadVAddr |
| next_silicon2 | 4500–4511 | 72 | Wave 2 physical-N64-confirmed RSP BREAK with BROKE=1 & SINGLE_STEP delay slots, TLB large PageMask low PFN masking, OOB Index/Wired TLBWI/TLBWR, invalid COP0 sub-ops in User/Sup (CpU), uncached SP DMEM SWL/SWR/SDL/SDR, Cart ROM LL/SC/SCD, DPC_STATUS CLR+SET conflicts, unaligned PI_RD_LEN, AI_STATUS/VI_CTRL masks, MI_MODE conflicts, unaligned CACHE/ERL/K0=2/User CACHE & DMFC0 |

The [active VI timing study](vibank.md) uses separate diagnostic builds.
Its Count differences are outside the fixed regression totals.

Each pair shares a handwritten assembly kernel. Normal builds emit checkpoints
after the measurements. Silent builds emit only the final N64P block.
The host checks every guest prediction and observation against its own table,
including expected zeroes. It checks each checkpoint against the corresponding
prefix of the final records and rejects unexpected checkpoints on silent builds.
Use the first failing ID and zero-based index to find the assertion in
the matching Python module. Run one pair with

```sh
python3 -B tests/hw_probes/run.py --group next_ip \
  --runner tools/nemu64_runner/target/release/nemu64_runner --pipeline
```

For an optional differential check against the installed Mupen64Plus 2.6
pure interpreter, see the [Mupen64Plus comparison](m64_compare.md).

### Manual sources

* [NEC VR4300 manual](https://datasheets.chipdb.org/NEC/Vr-Series/Vr43xx/U10504EJ7V0UMJ1.pdf)
  sections 5.4 and 6.3 and chapter 16 supply the CPU expectations. [cpu.py](cpu.py)
  lists the printed pages for each case. Setting Wired to 31 fixes the
  Random range to one value without relying on the decrement phase.
* Nintendo Online Manuals 5.2, [rcp.h revision 1.21](https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm)
  lines 198–264 define the SP commands and read fields. Lines 433–480 define
  interrupt sources and mask commands. They do not establish a clock count
  for the CPU to observe a mask change.
* The same header, lines 609–658, defines AI buffering and the interrupt
  transition. The test queues two aligned 256-byte silent buffers, clears any
  initial interrupt, waits at most 131,072 status reads and checks MI.AI and
  its acknowledgement. It does not assert playback frequency or first IRQ timing.
* PI uses lines 682–775 and the SDK entries for
  [osPiStartDma](https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/n64man/os/osPiStartDma.htm)
  and [osPiRawStartDma](https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/n64man/os/osPiRawStartDma.htm).
  The checker validates the actual source bytes before execution. It allows
  completion before the first poll. Poll limits bound the experiment.
* [edge.py](edge.py) describes the empirical floating-point predictions.
  These include observed behavior outside the manual's arithmetic rules.

* For the exception and IRQ probes use NEC sections 6.3.2, 6.3.5–7,
  6.4.2, 6.4.7–8, 6.4.10 and 6.4.18. The IRQ probes check the handler EPC
  against a 129-NOP window. Negative controls disable one gate at a time.
* The SDK 5.2 header lines 337–361, 419, 448–451 and 520–544 describe DP
  commands, MI interrupt and VI registers. The SDK entries for
  `gDPSetScissor`, `gDPSetFillColor`, `gDPFillRectangle` and `gDPFullSync`
  inform [the independent pixel predictions](fill.py). Inspect uncached
  memory after completion. Video captures check the transport.
* Treat PI misalignment, the AI third write and early IP2 samples as
  discovery cases. The default model predictions are versioned with the
  source. A polling bound is a timeout and establishes no hardware latency.

### Physical builds and offline comparison

**Never flash the images under `tests/hw_probes/build/`.** The physical
builder requires a local, licensed libdragon reference and verifies both
boot stages, the ELF payload, CIC checksum and measured words. It creates
a new directory outside the checkout. The SI build requires discovery
mode. Record the controller and accessory state for physical comparisons. The following commands do not operate a device.

```sh
python3 -B tests/hw_probes/physical.py --discovery next_ip \
  "$LIBDRAGON_ROM" "$LIBDRAGON_LICENSE" "$BUNDLE"
python3 -B tests/hw_probes/run.py --images "$BUNDLE" --group next_ip \
  --discovery --warm --runner "$WARM_RUNNER"
```

Build the experimental warm runner in a separate checkout using the
[primer patch](../../tools/external_suites/warm-entry.patch). It runs the
same image once before re-entry. NMI timing and retained state remain
UNPINNED. Omit `--warm` with a cold runner. Add `--pipeline` to repeat
in the other model mode.

The default physical build stops on the first failed guest assertion.
Discovery records every observed word in aux and the model prediction
in detail. The host validates the prediction separately. A successful
transport can carry a hardware disagreement.

After a qualified lab session, pass three normal and three silent capture
directories from the same reset class, each containing the pre-run manifest,
staging report, run report, both 24 KiB cart reads and screen capture.

```sh
python3 -B tests/hw_probes/audit_pair.py "$BUNDLE" next_ip warm \
  "$N1" "$N2" "$N3" "$S1" "$S2" "$S3"
```

The audit rejects duplicate nonces, missing evidence, mixed reset classes,
different image identities and repeat drift. Stable differences are printed
by case and cause a nonzero exit. Preserve the first failing observation
before making a model change. See the [model inventory](../../docs/validation/platform-model.csv)
for image hashes, step counts and SHA-256 of concatenated big-endian output words.

For a drifting pair, add `--diagnose-drift` to the audit command. It
checks every capture, prints the individual results and varying rows,
and still exits nonzero. See the [follow-up campaign](../../docs/validation/platform-followup.md)
for the hardware results and the [warm console report](../../docs/validation/platform-regression.md) for the IP2 gap sweep and archived digests.


### Reproduce the controller state comparison

In an isolated warm runner checkout, apply the [warm entry patch](../../tools/external_suites/warm-entry.patch)
then [si-fixture.patch](si-fixture.patch) from the repository root. Build
the runner and supply the physical discovery pair for `next_si`.

```sh
python3 -B tests/hw_probes/si_study.py "$FIXTURE_RUNNER" "$SI_BUNDLE"
```

The 16 runs vary channel 0 accessory presence and retained SI status bit
3 independently across both modes and both builds. The runner applies
the initial state after the primer. The decoder checks the original
guest prediction separately from the conditional host prediction.
Matching an initial condition leaves its origin open.

### Score a warm campaign

Use [campaign.py](campaign.py) on a private CSV with columns
`block,group,bundle,capture` in reset order. Use one label per six runs.
Each group starts with `next_`. Bundle and capture are paths to the
physical package and the individual run directory. The reducer checks
nonce uniqueness across blocks, verifies the private captures and returns
a nonzero exit when there are differences. A valid JSON report can carry
a failing comparison. Keep the actual reset order even for a reversed pair.
Private paths and raw data stay out of Git.

```sh
python3 -B tests/hw_probes/campaign.py "$CSV" > "$REPORT"
python3 -B tests/hw_probes/ip2_predictions.py "$REPORT" --csv
python3 -B tests/hw_probes/post_study.py "$TRAINING_REPORT" --freeze > "$PREDICTIONS"
python3 -B tests/hw_probes/post_study.py "$REPORT" --frozen "$PREDICTIONS"
```

To isolate nonce effects, [matched_inputs.py](matched_inputs.py) first
audits the same inventory and then runs each image with its recorded
nonce in both warm model modes. Use only current discovery images and
their original captures. Exclude superseded predictions and the separate
VI diagnostic format. The private nonce stays out of the report. A
nonzero exit with complete CSV rows means there were measured differences.
This is offline only. Never use an archived nonce on the console.

```sh
python3 -B tests/hw_probes/matched_inputs.py "$WARM_RUNNER" "$CSV" > "$PAIRED"
```

Freeze the straight-line predictions before acquiring any sled captures.
The [IP2 hypotheses](../../docs/validation/ip2-predictions.md),
[offsets](../../docs/validation/ip2-offset-predictions.md) and
[source thresholds](../../docs/validation/ip2-post-predictions.md) state
which runs count as holdouts. See the [SI protocol](si_markers.md)
for predecessor requirements and the [DP protocol](flush.md) for recovery
checks. Use `nested_controls.py "$RUNNER"` only with a local emulator.
Deliberately damaged images must stay off the console.

The [audio classifier](tone_capture.py) takes a stereo 48 kHz, signed
16-bit PCM WAV file. It sees no register values or submission order.
Record both channels throughout each reset. Reject a missing burst,
weak signal or channel disagreement. Passing the 74 telemetry checks
alone cannot identify which buffer played.

The strict window classifier rejected all six initial recordings.
[Audio band analysis](audio_bands.py) is a separate discriminator
calibrated on those recordings. It locates a 500 Hz marker within 12 ms
of each expected start, compares the 1 and 2 kHz components over short
windows, requires more than a twofold energy advantage and checks both
channels. Its input is the WAV and the trial count alone. For independent
validation, record the inferred frequencies for six shuffled trials before
opening the submission table. Reject any missing or ambiguous trial and
preserve unsuccessful recordings separately. Calibration data cannot
serve as an independent validation set.

### Reading the first failure

A regression can stop on its first wrong word. The host reports that
word only after checking the block length, CRC, nonce, sequence, IDs,
expected values and any checkpoints due before the failing record.
The last record must have its failure flag set. A short block with no
mismatch remains incomplete. A failed observation always fails the
run. Discovery mode still requires all records.
