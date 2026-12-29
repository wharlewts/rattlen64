# Command source changes across a 4 KiB XBUS wrap

The [second device overlay](dp_device_boundaries.md) selects the source
for both sync commands at **pair admission**. A selector write immediately
before that edge changes both. Immediately afterward, the write affects
only future admissions. The selected source never changed an already
queued interrupt in these tests.

At physical 0x1ff8 the RDRAM list begins PipeSync, SyncFull and the XBUS
list begins SyncFull, PipeSync in DMEM at offsets 0xff8 and zero. This
distinguishes the two sources across the wrap. In either case CURRENT
reaches 0x2008 after the first pair. With an RDRAM submission, switching
to XBUS after edge 26 produced the first interrupt at edge 69. Switching
after edge 27 left the first interrupt at 111. Switching back before
the first admission left the original pair intact.

## Measurements

The [scheduled interventions](dp_source-plan.md) covered 58 cases.
The entire [witness](dp_source/src/main.rt) trace agreed with the
[independent schedule](dp_source.py) over 41,098 samples and 770
retired commands. Zero unresolved model differences. This includes
MMIO, MI, both register mirrors, queue contents, age, divider, counters,
and pending IRQ. Retired command types discriminate these policies.

| Source sampling policy | Cases with different commands / 58 | Commands different / 770 |
|---|---:|---:|
| At pair admission | 0 | 0 |
| At initial submission | 38 | 118 |
| First edge of batch transfer | 22 | 40 |
| Completion of each individual word | 12 | 12 |
| At retirement | 40 | 530 |

Both source directions shared the same transfer schedule. The short
list admitted pairs at 27 and 31 and its tail at 33. FREEZE delayed
those events by seven edges. In the 29-command list, the last pair
waited until 115 and the final word until 155. The comparison uses
identical sync command widths and costs on both buses. A switch between
command classes warrants a separate test.

The domain is NTSC 4 MiB `I_synthetic` with halted RSP, no controller,
empty ROM SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`,
no guest steps and no new axioms. Observe edges zero through 360 or
1368 according to list length. The exercise concerns the model only.
All timing is UNPINNED. Hardware behavior, simultaneous RSP writes,
source memory changes and 24-bit list wrap remain open.

## Replay

From `tools/timing_candidate` run `python3 -B dp_source.py` and
`python3 -B -m unittest test_dp_source`. The [receipt](dp_source.json)
retains the source and trace digests, CURRENT changes and retirement
events by case. Even case IDs begin in RDRAM and odd IDs in DMEM. Each
ID pair follows one schedule in plan order. The public scorer regenerates
every expected field and checks the complete trace digest.

To recreate the receipt from the repository root, use the corrected
23/42 tree at the end of the [second overlay procedure](dp_device_boundaries.md).

```sh
p=tools/timing_candidate
(cd "$p/dp_source" && cargo-rattle run) > "$TRACE"
python3 -B "$p/dp_source.py" --build "$TRACE" | cmp - "$p/dp_source.json"
```
