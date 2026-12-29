# Active and blank video during the same clean LW loop

The [mode field](https://n64.readthedocs.io/#video-interface) in bits
0–1 of VI_CTRL selects 16-bit scanout at 2 and blank at 0. The linked
normal harness configures 320 pixels per line with origin 0x00100000.
The [SDK register reference](https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm) describes VI status as readable and writable. Blank mode can also interrupt video sync.
This tests whether the measured interval depends on that mode. It does
not assume blank mode eliminates every VI memory transaction.

Use [six images](validation/critical-vi.csv). The target is 0x00200c40,
offset zero. Prime the target or toggle bit 13 or 20 as in the
[clean sweep](critical-page.md). Hold the measured instructions constant
within each pair. Before measuring, check the existing mode and selected
control bits, then write back the saved value or change just the mode.
Read back the request and restore the saved value after measuring.

## Controls before upload

Use only normal-profile images in the [warm protocol](count-restore-hardware.md).
One NTSC console, 8 MiB Expansion Pak, I_boot, no controller input, no
new axioms. Require pre-run manifests, reset verification, fresh nonce echo,
92 ordered records within three seconds, identical dual dumps and stale replay
rejection. Capture dimensions over TCP RTSP. Three passes in inventory
order rotated left by 0, 1 and 2 give 18 trials. Each visit measures
2,048 paired intervals after 32 warmups. Retain invalid attempts separately.

Require zero marker and data masks and the whole tally word at most
2,048. The low 12 bits hold the phase tally. High bits flag a failed
precondition or a readback mismatch. A failed precondition sets bit 31
and skips both writes. Require hot sums of 18,432. Each conflict must
exceed hot by 32,768 to 393,216. A failed control freezes that visit.

For each visit subtract blank from active. Report paired differences in
pass order and conservative bounds over every cross-pass combination.
Only a lower bound above +1,024 supports slower active measurements.
Only an upper bound below −1,024 supports faster ones. If the entire
interval lies inside ±1,024, label it inside the band. All other outcomes
remain unresolved. Require both visits to agree. Interpret these numbers
under the earlier paired Count assumptions. Timing remains UNPINNED.
No result here removes the prior padding failure or establishes a physical
arbitration rule.

Mask the saved control with 0x30f and require 0x20e. Keep the saved
register in HI. The blank image toggles bit 1 and the active image
writes the saved value. Readback checks the low nibble before warmup
and bits selected by 0x30f after measurement and after restore. The
diagnostic fields start at bits 12, 16 and 20. A failure of the entry
guard is a separate high-bit flag. This avoids depending on the values
of reserved bits.

The [normal and silent pipeline profiles](validation/critical-vi-pipeline.jsonl)
use the [single-bit software setup](critical-page.md), k ≤ 50 million
steps each for the warm primer and the probe. The silent harness skips
video initialization. It serves as a negative control and must flag bit
31. It cannot be used as another blank-mode measurement. The
[legacy replay](validation/critical-vi-default.jsonl) must also flag
the original Count marker error. Use the same local base images as the
page sweep.

```sh
s=tools/external_suites
python3 -B "$s/critical_vi.py" build "$K4" "$IMAGES"
python3 -B "$s/critical_vi.py" replay "$WARM" "$IMAGES" --diagnostic
python3 -B "$s/critical_vi.py" replay "$WARM" "$IMAGES" --pipeline --diagnostic
python3 -B "$s/critical_vi_score.py" reduce "$RUNS" >vi.csv
python3 -B "$s/critical_vi_score.py" score vi.csv
```

## Results

**Active mode was slower in the same-bank test on both visits.**
The [18 accepted warm trials](validation/critical-vi-observations.csv)
all passed the entry, mode readback, restoration, load and marker checks.
The following differences are active minus blank, in paired Count sums.
Each interval includes all cross-pass combinations for a single visit.

| Prime | Visit | Pass 1 | Pass 2 | Pass 3 | Bounds |
|---|---:|---:|---:|---:|---:|
| Hot | Both | 0 | 0 | 0 | 0 to 0 |
| Bit 13 | 2011 | 2,401 | 2,359 | 2,263 | 2,263 to 2,419 |
| Bit 13 | 2015 | 2,399 | 2,399 | 2,387 | 2,385 to 2,402 |
| Bit 20 | 2011 | 743 | 310 | 968 | 310 to 968 |
| Bit 20 | 2015 | 730 | 459 | −2,146 | −2,411 to 733 |

Under the consecutive-read assumptions, the bit-13 bounds correspond to
about 1.11–1.18 additional clocks per iteration. The timed model returns
103,592 for **both** modes and conflict addresses. It predicts zero
contrast. That discrepancy freezes any dependent accuracy claim.
Bit 20 remains unresolved. In particular the last blank visit measured
88,906. The other two were 86,039 and 86,036. Keep the outlier.

Of 21 physical attempts, three lost the RTSP source before the screen
check. They were excluded before scoring. The second blank bit-20 slot
needed two retries and the third blank hot slot needed one. The lab
recorded each attempt privately and issued a fresh nonce on every retry.
The temporary video publisher retried attaching to the capture device
after a disconnect. Every valid screen measured 720×480. Since the
failures all involved blank images, selection effects remain possible.

The next test should move the framebuffer to a different memory bank
while keeping the same VI mode, target and loop. Use the same initialized
pixel data at both origins. Cross both origins with both modes and keep
a readback and restoration check. This would separate sensitivity to
framebuffer placement from the mode change itself. A register readback
alone cannot establish when a particular scanline fetched pixels.
