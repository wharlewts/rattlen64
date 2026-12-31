# Guest scheduler wait after PI

The 20-million-step [Wave 8 observation](../../docs/validation/wave8-discriminators.md)
ends during a deliberate delay. On the pinned Namco image the first SI
request occurs at step 23,439,416. The game thread has already resumed.
The late zero-SP result still fails C1. The trace establishes neither a
permanent hang nor what real hardware would do.

## Offline replay

Use a private, fresh directory outside Git for `WORK` and allow at least
5 GiB free for a run. The three jobs run concurrently. Set `FLEET` to the
local `full_317_swarm` folder beside `tas_full_library` and `ROMS` to the
private image directory. The tool hashes the archived classifier without
importing or executing it. It requires Python 3.11 or newer with NumPy.
Run from the repository root.

```sh
umask 077
python3 -B tools/wait_trace/stage.py "$WORK/build"
(cd "$WORK/build/tools/boot_trace" && cargo-rattle build --release)
export RUNNER="$WORK/build/tools/boot_trace/target/release/boot_trace"
python3 -B -m unittest discover -s tools/wait_trace -v
python3 -B tools/wait_trace/replay.py "$RUNNER" "$WORK/build" "$FLEET" "$ROMS" "$WORK/run" --run
python3 -B tools/wait_trace/replay.py "$RUNNER" "$WORK/build" "$FLEET" "$ROMS" "$WORK/run"
```

The disposable build extends [boot_trace](../boot_trace/README.md). It reuses
that package name, serialization, controller, frame and legacy exception
monitor. Keep the binaries separate. Check the compiler log against the
prepared tree and executable hashes. Rechecking a receipt alone cannot
establish build provenance. The version-specific checks in `timeline.py`
pin observed software events for this discriminator. A difference calls
for inspection before attributing a cause or updating the witness.

The runner takes `ROM RAW PAD MODE`. The two Namco runs use the empty pad.
Mode `pad` is neutral here. Mode `start` injects 0x10000000 when the
zero-based step is at least 4,000,000 and its remainder modulo 2,000,000
is less than 500,000. The Super Mario 64 control uses `pad` with its C1
VI-indexed input. All use default synthetic 8 MiB IPL3, CIC-6102, NTSC,
4 kbit EEPROM and controller 1. Each records a 20M checkpoint, then
continues to one billion cycles or 10,000 VIs. All three reach the cycle
limit. The checker expects that limit for this subset.

Compare the Namco runs through 20M after removing only the stimulus
records. Count armed Joybus reads separately from successful channel-0
button replies. At each poll record the actual pre-step VI index, validate the applied pad,
reconstruct the two PIF images, require
agreement and compare each four-byte button reply against the stimulus.
No poll earns no playback credit. An INFO response alone also earns none.
The `start_polls` counter includes non-button commands while START is high.
The `starts` field counts successful button replies carrying that bit.

## Private event format

Keep traces local. They contain guest values. Each record has five
big-endian u32s giving tag, one-based step, pre-step CPU PC, A and B.
LW and SW use physical addresses and guest-side values. A store is a
request after translation. It does not establish physical DRAM visibility.
Tags 11–13 cover steps 1–60,000,000 and 999,000,001–1,000,000,000.
Tags 20–24 form a snapshot after changes to MI interrupt or mask, COP0
Status or Cause, PI or SI totals or poll count, plus step 1 and every
five million steps. VI totals are sampled with those records.

| Tag | A | B |
|---|---|---|
| 11 | LW address | returned word |
| 12 | nonsequential next PC | return address |
| 13 | SW address | requested word |
| 20 | MI interrupt | MI mask |
| 21 | COP0 Status | Cause |
| 22 | EPC | next PC |
| 23 | PI DMA total | SI DMA total |
| 24 | VI total | poll total |
| 25 | PIF byte offset at first step or change | PIF byte shifted left eight bits OR bus byte |
| 26 | injected pad every 500,000 steps in pulse mode | zero |
| 27 | VI index before poll step | applied pad on channel 0 |

Tag 27 covers each counted poll, including status requests. The summary
hashes the sequence of indices as big-endian u32s. A retained MI snapshot
can precede an unobserved VI transition, so it cannot supply this index.
Both the last TAIL PC and the short STATE PC must match tag 22 at 20M.

## Reduced witness

1. At 5,192 the PI transfer completes. MI has 0x10 pending with mask zero.
   PI status reads 8 at 5,222. The first backward edge at 5,269 returns
   to 0x80000130. Successive loads advance from 0x400 to 0x404. The CPU
   reaches game entry 0x80000400 at 5,758,297.
2. The guest creates a one-slot queue at 0x800A7020 and sets a timer
   for 9,905,916 ticks. At 13,531,830 the count at queue offset 8 is zero.
   The scheduler links thread 0x800A2FA0 to that queue. The idle thread
   0x800A29F0 repeats PC 0x80004C00, reloading a null callback from
   0x800A71E8. The game thread waits on the message count.
3. VI 25 interrupts idle at 13,750,312 with EPC 0x80004C00, MI 8/63,
   Status 0x2000FF03 and Cause 0x400. The handler acknowledges VI and
   enqueues the retrace message. Thread 0x801110E8 receives it.
4. At 23,437,683 Cause.IP7 asserts with MI 0/63. The CPU vectors at the
   next step, Status 0xFF03, Cause 0x8000, EPC 0x8008B0E4. Writing Compare
   clears IP7 at 23,437,814. The handler posts a timer message, received
   at 23,438,299. The manager follows the timer's queue pointer and PC
   0x80089F90 increments the waiting queue count at 23,438,443. The
   scheduler dispatches 0x800A2FA0 at 23,439,072. The resumed thread
   observes count one and consumes it at 23,439,169.
5. The first SI transfer changes PIF RAM. The first counted poll at
   23,439,844 requests status. A button reply arrives at 23,457,684.
   The second PI transfer completes at 24,252,152. The first reply
   carrying START arrives at 24,259,150 in the pulse run. The traces
   therefore bound the earlier zero-poll finding to its measured interval.

The final Namco PC 0x800953C0 lies inside a halfword copy loop. Neither
changing frame samples nor a successful input read replaces the frozen
SP and RDP requirements. No model code or scoring rules change here.
