# DP timing panel development

Aim to separate the 11 tied parameter choices using a single paired
image. All warm model assumptions, horizon, repeated offline challenge
schedule and safety checks from [dpedge](dpedge-plan.md) remain. The
lengths are 76 then 84 commands, CLEAR, SET, SET, CLEAR. Preserve
the complete recovery and held loops.

Use two CURRENT reads near RCP ticks 1943 and 2075 after END. For
service 42 through 47 in order predict the following command counts
from the recurrence for both startup choices when applicable.
Use the warmed trials (second through fourth) only. Preserve the first
trial separately as a fill-sensitive observation.

| Service | First delayed read | Second delayed read |
|---:|---:|---:|
| 42 | 70 | 74 |
| 43 | 70 | 72 |
| 44 | 68 | 72 |
| 45 | 68 | 70 |
| 46 | 66 | 70 |
| 47 | 66 | 68 |

Start with ten neutral instructions after the END store, delaying
pre-control STATUS to target tick 23. If sampled at tick 23, expect
CMD_BUSY for startup 23 only. Use 922, 44 and 314 loops in the first
three delays for 1280 cumulative iterations. A different sample time
can change the STATUS prediction. Evaluate startup alignment on
development images at even and odd padding offsets around ten if
needed. Select the shortest neutral sequence that separates every
pair of candidate parameters across both read orders with no
observer drift. Report all development outcomes. If none separates
all, keep the unresolved equivalence classes. Do not fit parameters.

Use one challenge for development, reserving two more ordinals
for the selected configuration. These are model-only input repeats
and cannot establish silicon behavior. No physical session or new
axioms. Timing remains UNPINNED.
