# Console loader fixtures

Run the host tests from the repository root with `python3 -B -m unittest discover -s tools/console_loader -t .`.
Use Python 3.12 and put `rustc` on PATH for differential tests. These compile the Rust subset of the Rattle model.
AnTT verification remains pending.

ROM builds require the big-endian `mips-linux-gnu` GCC and binutils toolchain.
Set `LIBDRAGON_ROM` to a local reference .z64 containing the two-stage libdragon IPL3
and place `libdragon-LICENSE` beside it. The builder checks the license and boot bytes.
Use a fresh output directory for each build. The optional second argument selects
`a1` (default), `a2`, `a3` (also covers A4) or `a5`.

The lab-specific operator, device configuration and ROM images are excluded.
References to operator flags below describe the hardware experiment.
The host tests and simulator require no connected console.

## A1 transport fixture

From the repo root run `python3 -B tests/console_loader/build.py ../loader-builds/new-build`
with a fresh output directory. This invokes the existing libdragon reference checks.
The canonical CIC checksum area is 1 MiB **plus** the 4 KiB boot header, so the
padded file occupies 0x101000 bytes. The actual loader fits below 0x10000.

The boot stub requires the existing 8 MiB probe to pass before copying code
to high memory. HEL1 at STATUS contains magic, version 1, session, sequence
zero, nonce high and low, resident CRC, original COP0 Status, reset type,
then CRC over those nine words. The host must supply the three challenge
words (session and nonce halves) at DESC + 256 before reset. Require warm
reset and the independent resident CRC from build.json. AUX HELLO is a hint.

Only tools.console_loader.a1.empty_job descriptors are intended for this
fixture. RUN1 at BLACK_BOX uses the RES1 layout with a distinct magic and
CRC. It records intent before the call. It never establishes completion.
The payload replaces the first eight boot bytes, leaving the halt trampoline
intact. Any unexpected exception or readback failure halts. There is no
recovery, watchdog or general-purpose payload support at this gate.

Run `python3 -B tests/console_loader/simulate.py ../loader-builds/new-build`
on the same output directory. This checks a subset of MIPS instructions
with branch delays, starting at probe_main with synthetic arguments. It
assumes coherent aliases, immediate aligned PI transfers and idle PI,
and records each AUX store. It skips IPL3, common boot, caches, interrupts,
and USB delivery. The SC64 controller samples a pending bit, so the host
cannot assume every AUX store reaches USB. These checks provide no physical
A1 credit or formal verification.

The A1 host path in tools.console_loader.campaign requires an already
locked and staged cart, a new Journal, a guarded reset callback and a
deadline/stop guard. The operator wrapper owns the global reset counter.
Never call the synthetic Session recovery ladder on this path. Each RUN
is sent once. A missing AUX hint waits until the deadline and requires
all three nonce-bound records. Unexpected AUX stops the campaign.
Reopen the Journal after closing it and run campaign.audit to recheck
all 1,000 receipts independently of the in-memory job list. This checks
internal consistency only. Hardware provenance and preflight require
separate verification. Partial attempts must remain separate.

## A2 expected exceptions

Append `a2` to the build command and use the same simulator command.
The A2 build accepts the empty fixture and three exact class X instructions
with a zero word following each. The matching descriptor must request
AdEL, RI or TLBL respectively. The simulator injects those exceptions at
entry, selects the general or refill vector and models ERET. It tests
the linked recovery path, assuming the exception semantics, sign-extended
32-bit register values and synthetic HI, LO and FCSR. It cannot establish
that silicon takes those exceptions. It exercises a follow-up empty call
in memory. Physical class X jobs require warm resets before and after.

EXC1 is a separate 336-byte big-endian record at BLACK_BOX + 64.
Its first 36 bytes follow the empty FAULT result layout with magic EXC1.
A reserved zero word precedes 32 doubleword GPRs, HI and LO, then five
words for Cause, EPC, Status, BadVAddr and FCSR. The last word is CRC32
over bytes 0 through 331. Each allowed leaf starts with k0 cleared and
cannot modify it before faulting. The handler uses k0 as the save base
and records its known entry value. The fixtures preserve s0 through s7.
These assumptions preclude arbitrary payloads. One synchronous exception
is both first and last for the job. Archive EXC1 before staging another
job and require matching RUN1, RES1 and STA1. This fixture alone does
not implement the reset ladder or full cleanup.

The A2 operator option --a2-cause selects one fixture (4, 10 or 2).
Each invocation needs a fresh a2- directory name and two available
warm resets. Under the same locks, fault and follow each get a fresh
preflight, upload, challenge, reset and journal. The follow job is an
empty call on the reloaded resident. This only checks basic recovery.
If validation fails the pair stops for manual review. Inspect the last
reset and receipts before any further action. The simulator also runs
the host campaign against linked instructions for all six boots.

### A3 and A4

Build with gate `a3`. This variant accepts the empty job and one class X
fixture, `1000ffff 00000000` (branch to self, nop). Before entering the loop
it checks that Status is 0x34000000 and publishes a 40-byte HNG1 record at
the black box base. After magic come JOB1 bytes 4..23, RUNN, case zero,
Status and the usual big-endian CRC32. The remaining bytes of the 2 KiB
region may include stale data. Compare them verbatim across warm reset.

The operator's `--a3` mode stages once under both locks. The PC waits for
the deadline, records unchanged HEL1 and prior result bytes and reopens the
unsealed journal. The planned recovery uses a new manifest, preflight,
config and info readback, challenge and pulse on that same staged image.
Compare the entire box after HEL1 before submitting the empty follow-up.
The linked simulation uses a mock clock and copies SDRAM between machine
instances. Only the physical test can establish retention on the unit.

### A5 resident overwrite

Build with the `a5` argument. The class X fixture is exactly
`03e00008 af000000`. Its return delay slot zeros one reserved word inside
the CRC-covered resident through an uncached address supplied by the
dispatcher. The empty follow-up accepts only a zero delay slot.
Before any result write the resident recomputes its CRC. A mismatch
publishes BAD1 with the job identity, baseline CRC, measured CRC and
current marker word, then spins. The host independently predicts the
changed CRC by substituting four zero bytes at the linked marker.
The `--a5` operator uses the A3 deadline and A4 retention checks.
This fixture covers corruption of resident data while the detector and
return path remain intact.

### A6 TLB component (offline only)

Run `python3 -B tests/console_loader/test_tlb.py ../loader-builds/tlb-new`
with rustc and MIPS binutils on PATH. The output directory must be new.
The component executes from a synthetic direct map with CP0 transfers
modeled as immediate. It compares the 512-byte readback with an independent
pattern and the executable Rust subset of the Rattle model. No TLB lookup,
upper EntryHi bits, hazard timing or physical validation is implied.

For resident integration call clean_tlb and then inspect_tlb with an
uncached receipt pointer in a0. Reject any nonzero v0 before dispatch.
The negative control calls dirty_tlb instead of clean_tlb. All three
routines clobber temporary registers. Inspect advances a0 by 512 and
restores the CP0 staging registers, so snapshot those registers separately
before inspection. Keep interrupts disabled throughout.

### A6 COP0 and primary cache components (offline only)

Run `python3 -B tests/console_loader/test_core.py ../loader-builds/core-new`
with the same prerequisites. Execute the assembly in KSEG1 and keep a0
uncached. Each inspection advances a0 by the receipt size and returns a
difference in v0. Any nonzero difference blocks dispatch.

* Quiesce interrupt sources first. clean_cp0 uses boot.S values and adds
  Compare zero to clear IP7. Count wrapping through zero can assert IP7
  again. inspect_cp0 captures nine low words in Status, Cause, Compare,
  WatchLo, WatchHi, EntryHi, PageMask, Wired, TagLo order. Only IP bits
  participate for Cause. Capture before TLBR or cache tag reads.
* Reserve 0x80200000 through 0x80207fff during dirty_cache. It stores
  each D line's cached address at its start and fills I from a separate
  region. clean_cache writes back and invalidates D and invalidates I.
  Check the stored words through KSEG1 before reusing the payload area.
  inspect_cache emits 512 D/I TagLo pairs (4096 bytes), conservatively
  requiring both state bits clear, then restores TagLo to zero.

The simulation models immediate transfers, synthetic tags and one pending
word per dirty line. It checks skipped cleanup, writeback, clean receipts,
and injected differences. It omits timing, CP0 write masks, Count progression,
cache conflicts, instruction fetch effects and upper register bits.

### A6 COP1, COP2 and link components (offline only)

Run `python3 -B tests/console_loader/test_cop.py ../loader-builds/cop-new`
with the same prerequisites. Start with Status 0x34000000 and aligned
uncached a0. Inspection advances a0 by the receipt length. Require v0 zero
and validate the raw receipt independently.

* dirty_cop writes distinct negative integers as 64-bit FPR patterns,
  FCSR rounding mode 1 and COP2 latch -33. clean_cop zeros all three.
  inspect_cop stores f0..f31, the 64-bit latch via register 9, FCSR and
  a zero alignment word (272 bytes). Each routine temporarily enables CU2.
* For the link control, reserve a separate cached word in a1. Call dirty_link,
  optionally clean_link, then inspect_link without disturbing t0 or a1.
  Record LL value, SC success and final word (12 bytes). Require success
  and changed data for the skipped control. Run before final cache cleanup.
  clean_link uses ra as EPC and can also run alone before dispatch.

The simulation assumes immediate transfers, sign extension of the dirty
32-bit patterns, raw FR=1 storage, a single latch, and a same-address
reservation cleared by ERET. It injects a broken ERET and individual
register changes. It omits hazards, cache behavior and asynchronous events.

### A6 CPU component (offline only)

Run `python3 -B tests/console_loader/test_cpu.py ../loader-builds/cpu-new`.
Reserve 280 uncached bytes at 0xa0720000. The first 272 bytes record
GPRs 0..31, HI and LO as big-endian doublewords. The last eight save
the caller PC. Enter with CU1 and FR set and interrupts off. Call
skip_cpu for the dirty control, dirty_cpu for dirty then clean, or
clean_cpu after saving the continuation manually at 0xa0720110.
All GPRs including sp are expendable. Save k0 temporarily in f0 to
capture the receipt base register too. Exit with f0 zero, a0 pointing
to the continuation slot and v0 the OR of the receipt words.

The zero baseline applies at inspect_cpu entry. Dispatch must separately
account for registers used after inspection to check the receipt and enter
the payload. Simulation assumes immediate transfers and direct memory,
with branch delays and no timing, exceptions or cache model. It checks
four bit positions in each writable register including HI and LO.

### A6 payload RAM component (offline only)

Run `python3 -B tests/console_loader/test_ram.py ../loader-builds/ram-new`.
After cache writeback and invalidation, before copying the payload, pass
the trusted profile extent in bytes in a1 and an uncached receipt pointer
in a0. The extent starts at 0xa0000400 and must cover all payload storage
including stack and BSS. The maximum is 0x3ffc00 bytes. Empty, unaligned
and oversized extents return -1 without touching memory.

dirty_ram writes complemented KSEG1 addresses. clean_ram writes addresses.
inspect_ram scans each word and advances a0 by 12 bytes after recording
length, exclusive end and the OR of all XOR differences. Require zero v0
and validate the receipt against the independently declared extent.
Simulation assumes immediate direct memory with branch delays, no timing,
cache effects or DMA. It tests three extents including the full area,
skipped cleanup and dropped stores on the smaller two extents.

### A6 DPC status component

Run `python3 -B tests/console_loader/test_dp.py NEW_PRIVATE_DIRECTORY`.
Keep SP halted throughout. Both dirty and clean poll DPC_STATUS before writing.
Any nonzero return vetoes dispatch, including the timeout path which leaves
status untouched. Always call inspect_dp after clean_dp to verify the write.
The dirty control selects XBUS without submitting commands. The receipt is
one raw big-endian word. CBUF_READY and reserved bits are unconstrained.
This checks status only. Counter clear strobes are issued but neither counter
values nor internal RDP state are certified. Simulation assumes synchronous
MMIO, no concurrent submitter and externally controlled busy-bit release.
The 65536 poll limit is UNPINNED.

### A6 MI, PI, SI, AI and VI component

Run `python3 -B tests/console_loader/test_io.py PRIVATE_NEW_DIRECTORY`.
Keep IE off, SP halted with IRQ cleared and DP idle. Execute from RDRAM.
Do no PI transfers or cart accesses between dirtying and verified restoration.
Both dirty_io and clean_io veto writes on idle timeout via nonzero v0.
inspect_io stores 60 bytes to uncached a0 and advances it. Require zero v0
and clean_io_valid before dispatch. PI error or SI error is a veto.
DOM1 assumes header 80371240. DOM2 settings and VI line 1023 are UNPINNED.
Keep VI blank for this profile. AI control is written, only status is checked.
The physical dirty routine exercises MI masks, both PI domains and VI INTR.
SI and AI pending and busy states are synthetic only. No DMA is initiated.
The model assumes immediate acknowledgements and no new interrupt sources,
and omits bus timing, video scanout, audio playback and DMA data movement.

Run `python3 -B tests/console_loader/test_sp.py PRIVATE_NEW_DIR` for the A6
SP component. The CPU requests halt and requires HALT with DMA_BUSY,
DMA_FULL and IO_FULL clear before writes to either bank. Cleanup releases
the semaphore without reading it (a read would acquire it). Inspection
requires the same idle condition and writes 16 bytes at uncached a0
(status, PC, DMEM word OR, IMEM word OR). A nonzero v0 vetoes dispatch
even if a0 has not advanced. Keep SP halted through DP cleanup. Run this
cleanup again after collecting the vector program output to erase both
banks and clear BROKE and PC. The synthetic test assumes immediate halt,
scripted DMA flags and independent word-addressable banks. It models no
RSP execution, actual transfers, interrupts or bus timing.

### A6 RSP vector images

Run `python3 -B tests/console_loader/test_vector.py NEW_PRIVATE_DIRECTORY`.
The test compiles temporary Rust subsets of bits, rsp and loader_protocol,
omitting Rattle headers and the RSP ghost import and constructor postcondition.
This checks functional behavior only. Each IMEM image starts at zero with
a 64-step limit and ends in BREAK. No DMA, MMIO, stalls or timing are modeled.

Seed DMEM 0x300..0x30f with FF before dirty. Before inspection poison
0..575 with FF. Preserve those 576 bytes after inspection before cleaning
the SP banks again. They contain all 32 vector registers, three accumulator
slices and a vector with the previous divider high half in lane zero.
VRCP of zero establishes high 0x7fff. Inspection changes divider state and
restores the baseline given a clean input. Internal divider input and pending
mode and VCO/VCC/VCE are checked directly in simulation only. Dirty inspection
is destructive, so run dirty again before testing positive cleanup.

### A6 CPU launcher for vector images

Run `python3 -B tests/console_loader/test_launch.py NEW_PRIVATE_DIRECTORY`.
Call clean_sp first. Pass a trusted uncached resident image in a1 and its
byte length in a2 (dirty 168, clean 156, inspect 172). Never use a payload
pointer or caller-supplied length. Each call overwrites DMEM bytes 0..783
with FF and checks them, verifies the IMEM copy, starts at PC zero and waits
up to 65536 polls (UNPINNED) for HALT and BROKE with the PC following BREAK.
Only inspection advances uncached a0 by 576 bytes on complete capture.
v0 = 0 indicates success, 2 indicates complete but dirty inspection, and
1 indicates launcher failure (discard any partial capture and cursor).
Both nonzero outcomes veto normal dispatch. After timeout SP may still run.
After successful capture run clean_sp again before final SP inspection.

The CPU simulation checks each launch independently with scripted status
and PC and replays DMEM output from the Rust subset vector test. It assumes
immediate coherent word accesses and does not establish hardware PC behavior,
bus ordering, actual completion latency or cross-launch state retention.

### A6 known-answer canary

Run `python3 -B tests/console_loader/test_canary.py NEW_PRIVATE_DIRECTORY`
with rustc and the MIPS binutils on PATH. Call loader_canary with clean
FR=1, CU1=1, zero FCSR and a0 pointing to 20 aligned uncached bytes.
It records MULTU high and low, byte 5 loaded back unsigned, ADD.S of
1.5 and -0.5, and FCSR. v0 is the mismatch union and a0 advances 20.
Keep the raw receipt and re-clean before dispatch (HI/LO, FPRs, GPRs).
The offline model assumes immediate transfers, ordinary big-endian RAM
and the exact answer for this single ADD.S. It checks receipt handling
and instruction selection only. No timing, interlock or exception model.
Session scheduling and invalidation since the last good canary remain
integration work.

### Full profile receipt (A6, offline)

Run `python3 -B tests/console_loader/test_profile.py NEW_DIRECTORY` with
rustc and the component toolchains on PATH. The test builds each component
and combines its simulated observations. These combinations test decoding
only. They do not model interactions between cleanup routines.

The 5868-byte big-endian body starts on an eight-byte boundary. Offsets are
CPU 0, COP 272, CP0 544, TLB 580, link 1092, cache 1104, SP 5200,
vectors 5216, DP 5792, IO 5796 and RAM 5856. Copy only the first 272
bytes of CPU scratch, excluding the continuation. The canary is separate.
`clean_failures` takes the body and independently trusted RAM extent.
Bits 0 through 11 correspond to the rows of design §7 in order, with
separate FPU and COP2 bits. Zero is required for dispatch. Wrong length
returns all 32 bits set. A mask of 0xfff alone cannot validate a negative
control. Check actual dirty values and completion of each inspection too.

Use `skipped_valid` for the negative control. Establish clean IO and DP
first. Immediately before dirty_sp, clear SP (including BROKE after any
vector launches). Require SIG0 and HALT alone, PC 0xffc and all-ones bank
ORs. Capture the vector evidence separately before overwriting SP memory.
Perform dirty_cp0 after dirty_tlb and read CP0 before TLBR. Restore CU1
before any further COP1 use. The cache check assumes D state 3 and I state
2 with TagLo physical page bits above bit 7, ignoring bits 5..0.
These are model expectations awaiting physical comparison. The RAM XOR
union and SP bank ORs cannot establish that every dirty write landed.
Completion and cursor checks remain necessary even with valid bytes.

The profile test also inverts each of 1467 words individually in the
skipped record and rejects all mixed profiles except the complete dirty
one as negative controls.

For the A6 writeback control call clean_cache, poison_writeback,
dirty_cache, clean_cache and inspect_writeback in that order. Require
zero v0 from both writeback helpers. For the skipped control inspect
tags before the second clean_cache, then still drain and verify before
reusing memory. Both helpers scan the first word of every D line via
KSEG1. test_core.py injects stale words, dropped poison stores and lost
writebacks at indices 0, 255 and 511. No other cached access may intervene.
