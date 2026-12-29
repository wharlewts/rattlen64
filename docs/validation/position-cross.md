# Separate VI boot and reporting changes

## Protocol before scoring

The [packaged position study](position-transfer.md) changed boot stages,
payload layout and reporting together. The −228 miss occurred twice on
the 240-pixel, silent, bank 2 cell of MB116. It was absent in the two
stub batches. To test the two changes separately, cross the original
and packaged payloads with each boot path. Keep complete payload bytes,
including the linked address layout, unchanged across boot paths.
Treat boot stages and their required load envelope as one factor.
Treat observer code, payload length and link layout as another.

Use the same 18 runner hashes, spans, modes, observers, CPU banks, warm
same-image primer, three fresh model challenges per leg type and
controls as in the packaged study. Scope is NTSC 8 MiB warm I_boot,
no input, k ≤ 50 million steps per primer and measured leg. No new
axioms. The two added corners require 864 offline legs. Failed controls
block interpretation. Preserve the existing 120 signed predictions and
24 unscored cells. Keep all 144 unresolved for silicon. Timing is UNPINNED.

For MB116 first inspect whether the miss follows the packaged boot,
the observer payload, both changes separately or only their combination.
Record any other misses in full. Report every cell's interval in each
corner. For each fixed payload, subtract the stub interval from the
packaged-boot interval. For each boot, subtract the plain payload
interval from the observer interval. Finally subtract the plain
payload's boot difference from the observer payload's boot difference.
For interval subtraction use [a,b] − [c,d] = [a−d,b−c]. Include both
existing batches in each available corner by taking the outer bounds.
Count differences excluding zero. These bounds describe the observed
inputs, without assuming statistical independence or extrapolating
to arbitrary inputs. No phase selection, retuning or physical transport.
