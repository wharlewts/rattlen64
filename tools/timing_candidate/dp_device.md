# DP device consistency at RCP clock resolution

The [retirement candidate](dp-retirement.patch) separates command fetch
from SyncFull retirement. This test asks whether that queue follows its
own rules when interrupted or given mixed commands. **Timing is UNPINNED.**
The [extra patch](dp_device.patch) is an optional experiment.

## Domain

`I_synthetic`, empty ROM (SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`),
NTSC 4 MiB, no controller input, no guest steps, no proof axioms.
The [witness](dp_device/src/main.rt) calls `tick_rcp` with CPU cycles
held at zero so each call emits one RCP edge. RSP stays halted. Writes
take effect directly after the designated edge, before sampling.
There is no CPU issue delay, posted write, reset history or hardware
measurement. Each list has 42 times its initial word count plus 150
edges, at most 3,426. Include the initial state at edge zero.

The [oracle](dp_device.py) uses absolute event times. For each sync-only
list, startup lasts 23 active edges. Fetch uses two edges per word in
groups of two, with room reserved for the entire group and an odd
one-word tail. The first retirement follows first arrival by 42 edges.
Later retirements are 42 edges apart. A 26-word queue delays later
groups until enough words retire. The ten lists of lengths 1, 2, 3,
25, 26, 27, 28, 51, 70 and 78 have the same arrival and retirement
times as `dp_fit.timeline(2, 26, 23, 42, length)`. An initial oracle
draft omitted the first service interval. Correcting it to match that
definition required no parameter search.

Compare all eight DP MMIO registers, their bus and RSP mirrors, MI
interrupt bits, command and sync counts, queue contents and age,
divider, pending IRQ, rectangle count and fill color at every edge.
DPC_CLOCK starts 16 edges before wrap. MI.VI starts pending to detect
overbroad DP acknowledgement. Reported first differences are triples
of edge, expected value and observed value.

## Assumptions beyond the original fit

* FREEZE pauses work while DPC_CLOCK continues. Test a seven-edge pause
  during startup, during the first transfer and during drain.
* A non-sync command takes one two-edge issue slot after previous syncs
  retire. Its slot cannot advance the next sync transfer. Check SetFillColor
  before and between syncs. A truncated two-word texture rectangle must
  wait at CURRENT until an END extension supplies the missing word.
* A duplicate START before END leaves the first address latched. An
  identical END without a fresh START is inert during startup or drain.
  With a fresh START, that same END redirects CURRENT and already fetched
  work retires in order. An accepted END clears END_VALID. Test both
  an extension and a redirect during drain.
* Compare PipeSync alone, SyncFull twice with early and late MI_MODE
  acknowledgements, FLUSH, XBUS across the 4 KiB DMEM wrap and an explicit
  clock clear. SyncFull clears GCLK and raw busy counters even if remaining
  work keeps the busy flags asserted. This is a model assumption.

## Findings

Nine of 26 original cases diverged from these assumptions. The
[original](dp_device-results.json) disagreed on 2,014 fields in 1,062
of 18,416 samples. Of those, 655 samples differed on a DP MMIO register
or MI interrupt bits. The remaining 407 had only internal discrepancies.
The [experimental overlay](dp_device-overlay.json) matched all 18,416
samples on the same panel. Zero unresolved rows relative to this event
oracle after the patch. These were development cases, not held-out data.

| Condition | Original observation | Divergent samples |
|---|---|---:|
| Pause at startup or first transfer | Resume starts a new startup interval | 111 + 111 |
| SetFillColor first or between syncs | SyncFull arrives two or one edges early | 88 + 44 |
| Partial rectangle then END extension | Old divider credit advances the next sync | 54 |
| Extend END during drain | END_VALID stays high | 153 |
| Duplicate END at startup | Initial 11 edges of startup are discarded | 111 |
| Duplicate END or redirect during drain | END_VALID stays high | 195 + 195 |

The first prediction of the patched trace differed at one internal
field. The oracle included the last startup edge in the partial
rectangle divider even though CMD_BUSY had already asserted. At
edge 58 (35 + 23), startup ends and the divider resets to zero.
Correcting this boundary changed the scored count for the original by
one sample. The runner, event schedule and parameters stayed fixed.

The patch preserves the divider and command state on resume, clears
the issue divider on non-sync attempts, ignores duplicate active END
writes without a pending START, and consumes END_VALID when the queue
is occupied. A fixed transfer price for multiword non-sync commands,
changes to command bytes during DMA, combined command-counter clears
with resume, replacement while frozen, rendering and timing on physical
hardware are outside this panel.

## Offline reproduction

Run `python3 -B -m unittest test_dp_device` from this directory. The tests
reconstruct the pure schedules by reserving slots, challenge the scorer
with malformed and wrong rows, and check the patched trace digest
against all expected rows generated independently of the runner.

For execution use the overlap lane on `48c856f` in an isolated checkout.
Copy this test directory and its sibling `dp_device*` files from the
current tree into `tools/timing_candidate`. Apply the following patches
from the repository root. Redirect stdout to private files.

```sh
p=tools/timing_candidate
git apply "$p/tandem.patch"
git apply "$p/lane.patch"
git apply "$p/dp-retirement.patch"
(cd "$p/dp_device" && cargo-rattle run) > "$BASE_TRACE"
python3 -B "$p/dp_device.py" "$BASE_TRACE" | cmp - "$p/dp_device-results.json"
git apply "$p/dp_device.patch"
(cd "$p/dp_device" && cargo-rattle run) > "$TEST_TRACE"
python3 -B "$p/dp_device.py" "$TEST_TRACE" | cmp - "$p/dp_device-overlay.json"
```

Console tree digests by `tools/verify_cleanroom/replay_core.py` are
`0d781704054e9fa5ad7b71893659ba02a701fefa8ad96926c2a26bd59256c343`
before and
`92e72702fc0c9c8d7ac7e35ce2ef837901f2b9be62e2f76502ce7607aec9ec2f`
after the extra patch.
