# Active and blank video during the same clean LW loop

The [mode field](https://n64.readthedocs.io/#video-interface) in bits
0–1 of VI_CTRL selects 16-bit scanout at 2 and blank at 0. The linked
normal harness configures 320 pixels per line with origin 0x00100000.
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
