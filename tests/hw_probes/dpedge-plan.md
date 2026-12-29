# Frozen DP service discriminator

Before the first model run, compare the two parameter choices (startup,
service) = (23,42) and (23,47) in RCP clocks. Use overlap and wait-first
read orders, normal and silent transports and three deterministic offline
challenges shared across every arm. Warm I_boot, NTSC 8 MiB, same-image
primer, no controller input, 50 million model steps per leg, 120 seconds
per invocation. No physical sessions, proof assumptions or timing pins.

Keep [the terminal schedule](terminal.md), change only the PipeSync count
in the measured instructions and preserve guard words and idle recovery.
The short list runs CLEAR then SET. Its partner adds eight commands and
runs SET then CLEAR. Each length includes the final SyncFull.

At the 1,024-iteration observation predict the following for both read
orders, both latch settings and both observers.

* At 76 commands CURRENT equals END for service 42, short for 47.
  MI.DP is low for both.
* At 84 commands CURRENT remains short for both, including 42. MI.DP low.
* Repeat as a separate odd-tail control at 75 and 83 commands. Predict
  the same crossing pattern as at 76 and 84 respectively. Score odd
  lists independently even if the hardware model fetches in pairs.

Require valid ordered readbacks and active brackets, correct FLUSH
latches, final idle, MI.DP raised by the held read, successful ACK,
guards and fresh SyncFull recovery. Report every deviation from each
prediction. Compare normal and silent words on identical inputs.
No choice of variant from observed outcomes. This is a model
discriminator and does not establish a physical latency.
