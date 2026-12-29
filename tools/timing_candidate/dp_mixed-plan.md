# Frozen mixed-command source test

Keep the [source panel](dp_source-plan.md) synthetic assumptions and
clock settings. At 0x1ff8 supply P,F on one bus and C,F on the other,
where P is PipeSync, C is SetFillColor and F is SyncFull. Repeat with
two earlier PipeSync commands on both buses. Test both orientations.
RDRAM C uses 0x11223344, XBUS C uses 0x55667788. No ACK. Trace edge
zero through 300. No rendering, guest instructions, hardware or new
axioms. Timing stays UNPINNED.

Compare two hypotheses. **Fresh** restarts a transfer on a source
change that changes command class. **Shared** carries partial progress
into the new class. In either case retain all admitted commands.
Startup ends at edge 23. Paired P,F takes four available edges. C
needs a two-edge issue slot after all earlier work retires. Shared
credit of one or three edges leaves only one C edge, two edges leave
both. A lone F after C takes two edges. Each queued sync then costs
42 edges. A prefix pair enters at 27 and retires at 69 and 111.

Freeze the following first target completions before running. For C
the event is the color write. For P it is admission of both target
words. Switches take effect after the indicated edge. Dash means
unchanged source. Repeat each row with opposite bus placement.

| Row | Prefix | Initial | Switch | Shared | Fresh |
|---:|---:|---|---|---|---|
| 0 | 0 | P | – | P27 | P27 |
| 1 | 0 | C | – | C25 | C25 |
| 2–6 | 0 | P | 23,24,25,26,27 | C25,C25,C27,C27,P27 | C25,C26,C27,C28,P27 |
| 7–9 | 0 | C | 23,24,25 | P27,P27,C25 | P27,P28,C25 |
| 10–11 | 0 | P,C | Rewrite same selector at 24 | P27,C25 | P27,C25 |
| 12–13 | 2 | P,C | – | P31,C113 | P31,C113 |
| 14–18 | 2 | P | 27,28,29,30,31 | C113,C112,C113,C112,P31 | C113,C113,C113,C113,P31 |
| 19–23 | 2 | C | 28,110,111,112,113 | P32,P114,P115,P115,C113 | P32,P114,P115,P116,C113 |

Score both predictions independently. Surface mismatches and differences
between policies, including differences visible only on the early CURRENT
sample. The comparison cannot choose the hardware policy.
