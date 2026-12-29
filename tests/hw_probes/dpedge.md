# DP list length as a service discriminator

All 192 [initial predictions](dpedge-plan.md) held. At 1,024 cumulative
loop iterations the two service models disagree about whether the hardware
address register should already be at END on a 76-command list. The odd
control at 75 commands has the same separation. The predictions here
are model results only. All eight images lack physical measurements.
Timing remains UNPINNED.

| Length including SyncFull | 42 at 1024 | 47 at 1024 | 42 at 1280 | 47 at 1280 |
|---|---:|---:|---:|---:|
| 76 | 76 | 74 then 70 | 76 | 76 |
| 84 | 76 | 70 | 84 | 82 |
| 75 | 75 | 74 then 70 | 75 | 75 |
| 83 | 76 | 70 | 83 | 83 |

Columns show CURRENT as a count of eight-byte commands from 0x002e0000.
A repeated count is listed once. The first trial for each short length
recorded 74 on service 47, followed by 70 on the second. After
[reversing FLUSH](dpedge-reverse-plan.md) the ordering remained 74 then
70 for every matching input. It follows the trial position in this
schedule. The experiment does not identify which incoming state causes
that variation. MI.DP was low at both samples in the table and high by
2048 in all trials. An exact address with no interrupt indicates
different progress through the modeled fetch and retirement paths.

## Controls

The [generator and checker](check_dpedge.py) use the complete
[terminal kernel](check_terminal.py) and its recovery and guards. A
single changed immediate sets the PipeSync count. The reverse variant
changes two more immediates in the FLUSH selection. For loop counter
values 4,3,2,1, unsigned comparison of counter minus 2 against 2 selects
SET in the middle trials. Comparing counter minus 4 against unsigned
−2 selects SET in the outside trials. All instruction addresses remain
fixed. The payload pair check permits only the kernel change and the
28 predicted latch bits in the synchronous reference words.

Each order ran 48 warm jobs with the same three deterministic model
challenges across both length panels, both observers, both read orders
and both service choices. See the [initial](dpedge-results.json) and
[reversed](dpedge-reverse.json) receipts. In each receipt the image
SHA-256 order is even normal, even silent, odd normal, odd silent.
Runner SHA-256 order is service 42 overlap, 42 wait-first, 47 overlap,
47 wait-first. Each key is service, read order, base length, silence,
challenge ordinal. The [scope](dpedge-plan.md) applies to both orders.
There were zero recovery failures and no normal/silent word differences.
The 192 reversed predictions at 1024 and all additional 1280 and 2048
checks passed. Across 48 paired jobs only the 28 expected latch bits
per job changed. Measured steps did change, from −243 to +475 relative
to the initial order. Primer step changes ranged from −425 to +275.
Equal register observations do not imply identical
execution histories.

## Reproduce offline

In this directory run `make dpedge-images` for standalone linked-word
checks. Do not use the emulator stub images on a console. Run
`python3 -B -m unittest test_dpedge` to rescore both archived orders
and test corruption handling. To regenerate the private matched pairs
with a licensed packaging reference, supply two new directories and
the four warm binaries in the order specified above.

```sh
python3 -B dpedge.py --build "$ONE" "$REFERENCE" "$LICENSE"
python3 -B dpedge.py --reverse --build "$TWO" "$REFERENCE" "$LICENSE"
python3 -B dpedge.py --model "$ONE" "$A" "$B" "$C" "$D" | cmp - dpedge-results.json
python3 -B dpedge.py --reverse --model "$TWO" "$A" "$B" "$C" "$D" | cmp - dpedge-reverse.json
python3 -B dpedge.py --pairs "$ONE" "$TWO"
```
