# Serialized SI write address study

This standalone offline diagnostic follows the [stopped SI control](../../docs/validation/hourly.md#guarded-si-control-stopped-before-reissue).
One control returned its programmed base plus 56. The trial following it
never ran. This study issues only serialized WR64B transfers. It has
no hardware capture procedure or shared regression registration.

## Predictions registered for future observations

The four sources are 64-byte aligned and disjoint. The second tests carry
into the next 64 KiB region and the third ends at a 2 KiB boundary.
Every entry in this table is a full SI_DRAM_ADDR word in hex.

| Case | Programmed base | Last 8-byte beat | Exclusive end |
|---|---|---|---|
| 2831 | 002b0100 | 002b0138 | 002b0140 |
| 2832 | 002dffc0 | 002dfff8 | 002e0000 |
| 2833 | 003107c0 | 003107f8 | 00310800 |
| 2834 | 00284040 | 00284078 | 00284080 |

Each column predicts the same value at all four completion samples
of a given transfer. The **last beat** column is the primary prediction
from the single prior observation. The **base** column is the original
model prediction. The **end** column tests a full 64-byte advance.
Report mismatches per phase across the four cases. A match requires
all 16 observations to agree and every control to pass. Mixed results
remain open. Early addresses are exploratory and excluded from scoring.
The guest never tests completion addresses against any prediction.

## Conditions and record layout

Use the local emulator only. The intended domain is warm 8 MiB
`I_boot`, NTSC, same-image primer, pipeline timing on, no controller
requests. Each leg is bounded by 50 million instructions, with 120 host
seconds per process. Keep cold emulation separate. No proof axioms apply.
All four transfers per image remain unresolved against silicon.
The diagnostic has no power to establish actual DMA beat timing or
the cause of SI_STATUS bit 3. Timing is UNPINNED.

The assembly reads SI_STATUS masked with 0x100b and MI_INTR with 2.
All address reads preserve all 32 bits. It verifies the source before and
after service via uncached loads. Each source contains FE and 63 zero bytes,
including a zero PIF control byte. There are no PIF reads, Joybus requests
or accessory commands. Failure blocks every subsequent transfer. The
separate exit path polls up to 16,384 times and acknowledges only if idle.
An exhausted bound gives no guarantee of recovery.

* 2830 contains success tag 0x41445631, entry SI and MI. The tag is
  stored only after the last control passes. Unreached fields retain
  0xdeadbeef. Both entry statuses must be clear.
* 2831–2834 use the layout below. The two early SI reads and up to
  16,384 additional polls must show zero or more busy samples (1)
  followed by completion (0x1000). Early pairs (1,1), (1,4096) and
  (4096,4096) identify busy, boundary and complete brackets. A busy
  bracket alone cannot assign a particular internal beat to the load.
* 2835 contains the readback of an explicit final address-only write
  of 0x00275480, then clear SI and MI. It issues no DMA.

| Indices | Meaning |
|---|---|
| 0–2 | Idle SI, MI and exact programmed base before issue |
| 3–5 | SI, early address, SI immediately after WR64B |
| 6–8 | Completed SI 0x1000, MI 2 and first address |
| 9–11 | Lower guard 0x1357, upper guard 0x2468, zero frame and guard difference |
| 12 | Address after source check, before ACK |
| 13–15 | Clear SI, MI and address after ACK |
| 16 | Address after 16 extra NOPs |

The 74 N64P discovery records use the auxiliary word as the observation
and zero detail. The CLI checks CRC, nonce, reset, sequence, complete schema
and bounded exit. It keeps both outputs and exits nonzero for invalid
controls. Control failures suppress scoring. The emitted-word checker
covers all 668 kernel words including every branch and delay slot.
The host tests exercise logical MMIO scripts and simulated timeouts.

## Local commands

From `tests/hw_probes` with the MIPS cross toolchain and a warm
emulator runner at `$RUNNER`, use Bash.

```bash
work=$(mktemp -d)
make BUILD_DIR="$work/images" "$work/images"/next_advance{,-silent}.{dis,z64}
python3 -B check_advance.py "$work/images"
python3 -B -m unittest test_advance
python3 -B advance.py --runner "$RUNNER" --images "$work/images" --out "$work/warm"
```

For a runner without the warm primer, use `--cold` and a separate output
directory. The CLI saves image and runner SHA-256 values in pre-run JSON,
then stores the original logs and the decoded `results.json`.

## Recorded model result

The [two warm model legs](../../docs/validation/advance-model.json)
used the repaired candidate with the uncached LW frame annotations,
one 8 MiB I_boot session per observer and no controller input. The
50 million step bound applies to each leg. All four addresses per
observer remained at the starting value for every completion sample.
Both images passed the controls. There are four unresolved transfers
per image against silicon. This offline result cannot explain the
[56-byte displacement](busy.md) in the earlier physical control.
Neither image was uploaded to the console.
