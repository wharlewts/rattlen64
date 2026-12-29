# Exchange STATUS and LEN without adding an instruction

The [dual-LEN guest](aipair.md) could not tell a first LEN sampled
nine clocks early from a beat serviced nine clocks late. Exchange
the first two loads, leaving the second LEN, packing and control
flow untouched. Freeze the predictions below before execution.

Use an 8,192-iteration disabled wait. Test both load orders with
256-byte priming as before, then change the prime constant to eight
bytes. At the second position the register is sampled one clock
before the load ends. Predict it samples at +44, so adding seven
clocks ties the first beat with that sample. Adding eight ties it
with instruction end. Adding nine puts it beyond that instruction.

* At 2404 the only descriptor has eight bytes. In the original order,
  an early LEN and a delay by eight or nine should all give the same
  pair. In reversed order, STATUS should read idle under early LEN
  and BUSY with either of those delays.
* At 2411 with a 256-byte head and 16-byte tail, no descriptor
  retires and STATUS should stay FULL in both orders. With an
  eight-byte head, the same transfer promotes a 16-byte tail and
  makes LEN increase. STATUS should distinguish promotion even when
  the delayed second read in the original order sees the old LEN.
* At 2416 with two eight-byte descriptors, promotion leaves LEN
  equal to eight. Both LEN values should stay identical while
  reversed STATUS separates FULL from BUSY. Repeat with 256-byte
  priming as a negative control.

Replay each arm with one early first LEN and first-beat delays of
7, 8 and 9 only on each designated trial, keeping all other words,
primer and trace prefix fixed against its own unmodified guest.
Compare the same-image model outputs before attributing any
difference to the read order. Check passive and plain controls
on both reporters and read orders, both timing policies and
challenges 33 and 34. Keep guest timing comparisons distinct from
architectural values.

Scope is synthetic warm I_boot NTSC, 8 MiB, no controllers, 50
million steps per leg, 120 seconds per run. No console or cold
observations or proof assumptions. The ten historical mismatches
stay unresolved. Timing UNPINNED.
