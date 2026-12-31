# PI DMA, COP1 and VNULL hardware follow-up

The goal is to isolate the remaining PI DMA timing differences, verify the VNULL accumulator oracle, and determine whether the CP1TIMINGNTSC fixture discrepancy can be assigned to COP1 execution or to the mixed loop around it.

All admitted hardware observations are warm IPL3 boots on one 8 MiB console, without controller input. The SummerCart64 build uses the verified libdragon CIC-6102 stages. Each capture verifies a new nonce, two matching cart readbacks, and a 720×480 video frame. The self, deliberate mismatch, and checkpoint canaries qualified before the wave. Thirty-six subsequent probe captures passed transport validation, with 39 distinct nonces across canaries and probes. [Capture register](precision-hardware-wave.json) The initial console screen was black. The first warm reset succeeded and this wave did not require a power restart.

| Objective | Acceptance | Evidence |
| --- | --- | --- |
| HW-PI-01 | Compare short-transfer busy and interrupt brackets at the three known failing offsets, with neighboring destinations, lengths 2 and 4, and both poll orders. Change scheduling only if the measurements distinguish a service error from observation cadence. | [PI timing baseline](pi-dma-buffer-timing.md) |
| HW-RSP-01 | Replay the relevant V073 seed and VNULL control, then independently verify all accumulator slices and destination state with nonzero inputs and a positive clearing control. | [Probe and scorer](../../tests/hw_probes/vnull.py) · [Silicon receipt](vnull-silicon-replay.json) |
| HW-CPU-01 | Rerun the pinned CP1 fixture and measure matched cached COP1 loops that differ by a VI MMIO load. Check zero/in-place operands separately from ordinary operands. | [Probe and scorer](../../tests/hw_probes/cop1_vi.py) · [Console and model counts](cop1-vi-console.json) |

One early COP1 attempt lost the USB video source. Its paired cart windows were present, but the session was incomplete and its observations were excluded. The capture device re-enumerated and the host restarted the video stream. No console restart was needed for that recovery.

Independent reviewers agreed that Count samples bound the device edges and that the model and hardware intervals must be compared before adjusting a fixed DMA delay. They also called for normal/silent agreement and a nonzero accumulator seed with a clearing control before changing a functional expectation.


## Result and next discriminator

- **VNULL.** Six warm captures and four model replays agreed on all 96 measured words. VNULL preserved the seeded accumulator in the matched upstream control and preserved all three full accumulator slices and a nonzero destination in the independent control. The new hardware-backed check runs in `make regression`. The upstream fixture remains unchanged. [VNULL results](../../tests/hw_probes/vnull.md)
- **COP1.** The original CP1TIMINGNTSC fixture is still 0/40 exact in both modes. The warm pipeline model matches 191 of 228 controlled observations exactly, including all 114 no-VI controls. The largest discrepancy in the remaining VI-read observations is two Count ticks. The next discriminator is the original loop's VI-dependent branch and field window with active scanout, since the isolated contrast deliberately holds those effects out. [COP1 results](../../tests/hw_probes/cop1-vi.md)
- **PI DMA.** The first warm probe brackets overlapped at the three target offsets. The separate one-shot warm probe measured PI_STATUS read brackets of 11–14 Count ticks and MI_INTR read brackets of 6–7. Idle controls independently support typical service times of 12 and 6 Count ticks. The pipeline now charges the tested nominal word-read costs and passes the 24,512-case hardware-golden sweep. Hardware reads still vary with phase, and the model does not represent the full latency distribution. [PI timing analysis](pi-dma-buffer-timing.md)

## Release checks and remaining scope

The pipeline PI DMA run completed all 24,512 cases with no timing, data or post-transfer register failures. The nominal delays apply to PI_STATUS and MI_INTR word reads. Idle controls also found latency in adjacent PI and MI registers, which need their own model coverage. Default mode uses the synchronous PI DMA path and still reaches the fixture's timing-error cutoff.

The new ports smoke check passed with the read-service correction and failed when only that correction was removed. The candidate also passed all 13 smoke tools, 5,088 pipeline platform checks, and the N64 crate proof with its dependencies. The VNULL target passed both observer images in both modes. All 605 hardware-probe Python tests and 236 external-suite Python tests passed.
