"""Equal-length blinded audio holdout using the next_tones signal format.

SDK 5.2 rcp.h lines 609–658. No per-trial candidate addresses appear
in this prediction table. Rows 14 and 15 are Boolean checks on submitted
pointers. The second must name a candidate. The third must be absent or
name the other candidate. This validates the programmed inputs. Only the
independent external audio capture can identify which samples played.

Score all six 512-frame marker/candidate pairs without consulting the
assembly or checker. Each trial begins with 1,280 zero frames. Marker,
A and B have periods of 64, 32 and 16 stereo frames respectively.
Timing remains UNPINNED. Freeze scores and uncertainty before decoding
the trial order. Retain ambiguous and missing markers in the report.
"""
from ai import BUSY, FULL, IRQ

GROUP = (2000, 2001, [10] + [16]*6)
CONTROL = (0x424C4431, 0, 0, 0, 0, 0, 0, BUSY, 0, 0)
TRIAL = (BUSY, 0, 0, BUSY, IRQ, BUSY | FULL, BUSY | FULL, 0,
         BUSY, 1, IRQ, 0, 0, 0, 1, 1)
EXPECTED = {(2000, i): word for i, word in enumerate(CONTROL)}
EXPECTED.update({(cid, i): word for cid in range(2001, 2007)
                 for i, word in enumerate(TRIAL)})
