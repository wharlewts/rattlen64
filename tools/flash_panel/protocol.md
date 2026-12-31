# Paired software diagnostic

Freeze two cases before any new execution. WWF No Mercy USA Rev A
(NW4E) is the regression under investigation. Command & Conquer USA
(NCCE) is a positive replication control. The pinned ares and Cen64
catalogs assign 128 KiB Flash to both IDs, including region E in Cen64.
Gopher64 selects Flash for both. In ares the model is unknown for NW4
and MX29L1100 for NCC. The device tested here is a hypothesis.

Reuse the [isolated experiment](../save_experiment/README.md), its exact
source, existing binary, synthetic memory controls and all 317 validated
inputs. Pin the ordinary plan pair, receipt bytes through reconstruction,
and each result by stdout hash. Require C1repeat and every delivered
C1full row, rechecking any later arrivals. Require an exact match between
each ordinary projection and the corresponding pinned control.

After synthetic controls, run both cases at 20M and then 1B cycles.
Stop on early VI cap, diagnostic stderr, failure, timeout (7200 seconds),
file over 512 MiB, malformed or ambiguous trace, mismatched event prefix,
or C1 prefix failure. Use two concurrent processes, one per device.
The ordinary arm uses volatile SRAM. Select untimed Flash only by flag.
Keep ROM-specific synthetic IPL3, 8 MiB, CIC-6102, TV 1, 4 kbit EEPROM,
controller mask 1, empty pad and default functional execution fixed.
Require both full Command & Conquer traces to reproduce the prior hashes.

Compare ordered CPU and PI save transactions together. Preserve the
count and digest of identical events before the first differing response.
Require identical request fields, including cycle and PC, and either a
CPU read or an eight-byte DMA into RAM. Stop if requests differ first.
A short run with no difference must have identical C1 projections.
Require a difference in both long pairs. Record all telemetry independently,
including first commands, SP, VI, frame observations, polls, consumption,
stall and exception counts. A null result or worse behavior must be reported.
No score updates, timing conclusions, native hardware inference or model edits.

For the repeat, freeze local imports including the clean-room helper modules.
Check each UTC start at or after declaration and every preceding pair's
completion, with the synthetic run first. The two arms within a pair
may overlap. Accept a DMA response witness only for eight requested bytes,
an eight-byte aligned destination, exact address progression and a full
destination span inside 8 MiB RDRAM.
