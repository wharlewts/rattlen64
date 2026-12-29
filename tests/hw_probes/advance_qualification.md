# Offline qualification of the serialized SI images

The [serialized address study](advance.md) compares four 64-byte writes
at four different 64-byte aligned RDRAM addresses. The normal and silent
libdragon images have now passed **offline** build and model checks.
Neither was sent to a console. This work gives no authorization for a
physical run. The [spent SI attempt](busy.md) remains closed.

## Cross-compiler checks

The portable regression checks the linked kernel, gates, call and delay
slots on each builder. The Debian CI compiler produced a different
observer digest with the same checked layout. Physical packaging and
model qualification still require the exact payload and complete image
hashes below. Any other observer needs separate qualification.

## Frozen image identities

| Observer | Payload bytes | Complete image SHA-256 |
|---|---:|---|
| Normal | 9,776 | `4d49886313cfd3c6a25ac67eadde7c4003e12035d450d0bcd0418892113998e6` |
| Silent | 6,368 | `25103411c020aa8eb43d54764c95d6e98711fce8b179c45016093fa7365913fd` |

Both images contain the same [668 checked instructions](check_advance.py)
at 0x80000690, SHA-256
`578938824b3adae960c858bd9cf5a3c048acc9526de7e324f5664bb74dd1cc4e`.
[Packaging](advance_qualification_images.py) pins the two locally
provided libdragon stages, license, ELF envelope, full linked observer
payloads and complete images. It checks the initial driver transfer and
delay slot, 8 MiB gate, both nonzero challenge halves and the assembly
call including its output-pointer delay slot. Both observers send only
a final 74-record discovery block. The normal driver includes display
updates while the silent driver omits them. There are no checkpoints.

## Gates and limits

* Each WR64B writes an inert FE terminator followed by 63 zero bytes.
  SI reads the uncached source only after validation of the entire frame,
  adjacent guards, idle SI and MI and exact SI_DRAM_ADDR readback.
  There is no RD64B or controller request.
* The guest accepts masked SI status 1 until completion at 0x1000.
  Unknown combinations under mask 0x100b, missing MI.SI, changed
  source or guards, timeout, or a failed acknowledgement stop subsequent
  transfers. Status bits outside this mask are unobserved. After two
  initial status samples, completion has a 16,384-read bound. Failure
  starts a separate drain of at most 16,384 reads. An exhausted drain
  never acknowledges a still-busy engine.
* For each model leg, the host records a pre-run manifest and verifies
  the echoed challenge, warm primer, order, CRC, final block and exit.
  A fault stops the batch. The guest checks nonzero challenge halves.
  Freshness depends on the host, so a stale nonzero value could be
  detected only after execution. An accidental reset could repeat the
  serialized sequence. There is no single-use mailbox.
* The optional `windows` function exercises synthetic paired 24 KiB
  buffers. It requires identical bytes and zeroed 48-byte checkpoint
  headers. It cannot establish capture provenance. Physical qualification
  still requires a separately authorized session and independent checks
  of manifests, hardware identity, stage, reset, capture and frame.

## Warm model results

Each model leg used 8 MiB warm NTSC `I_boot`, a same-image primer, no
controller input, pipeline mode and phase zero. Each leg allows 50
million model instructions and the process has a 120-second limit.
The two [experimental binaries](../../tools/timing_candidate/README.md)
differ in CPU read ordering. The `overlap` label refers only to CPU
reads with pending writes. Every SI transfer is serialized in both
models. There are no new axioms. Timing remains UNPINNED.

Two independent batches each used both models and both observers.
All eight final blocks passed the controls and matched the
[previous stub model](../../docs/validation/advance-model.json)
word for word. Their common 74-word array has canonical JSON SHA-256
`8ae3a28faf715370d3b72004aecedf9d9b496ead4b00ff3585990dbf2eba02f7`.
Every early address equaled the base and both bracketing SI reads showed
busy. Each column below counts differences across four bases per leg.

| Prediction | Completion | Before ACK after source check | After ACK | After 16 NOPs |
|---|---:|---:|---:|---:|
| Base | 0 | 0 | 0 | 0 |
| Last beat, base + 56 | 4 | 4 | 4 | 4 |
| Exclusive end, base + 64 | 4 | 4 | 4 | 4 |

**Four transfers per observer remain unresolved against silicon.**
The previous single physical +56 readback remains unexplained.
Agreement between emulated observers cannot establish address progression
or the cause of SI bit 3.

## Reproduction without device access

Use a fresh private directory outside the checkout. Supply a verified
local libdragon reference and license. Runner identities are pinned in
[the qualification tool](advance_qualification.py).

```bash
cd tests/hw_probes
work=$(mktemp -d)
python3 -B advance_qualification.py build "$ROM" "$LICENSE" "$work/pair"
python3 -B advance_qualification.py verify-bundle "$work/pair"
python3 -B advance_qualification.py predict "$work/pair" "$work/legs" "$OVERLAP" "$WAIT_FIRST" > "$work/result.json"
python3 -B advance_qualification.py verify "$work/legs"
python3 -B advance_qualification.py check-summary "$work/result.json"
python3 -B advance_qualification_negative.py "$work/pair" "$OVERLAP" "$WAIT_FIRST"
python3 -B -m unittest test_advance test_advance_qualification
```

The reduced summary contains no challenge values, paths or images.
`check-summary` validates identities, horizons, the decoded words and
scores. It cannot authenticate a private replay. `verify` reconstructs
the result from private pre-run manifests and original logs. A change
from the historical word vector exits nonzero after reporting the
observations. Preserve original images and all private logs outside git.

The [negative checks](advance_qualification_negative.py) rejected 1,358
image and payload changes, including one changed bit in each of 668
instruction words per observer. Only unmodified images went to the
emulator. All eight malformed challenge fixtures per invocation left
every record at the sentinel and failed acceptance. Scripted MMIO tests
also cover faults at each of the four service positions, both sides of
the poll limits, mixed predictions and malformed packets.
