# SI address retention across warm entry

The [SDK 5.2 register header](https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm)
lines 823–852 describes the low 24 bits of SI_DRAM_ADDR as readable
and writable. The PIF DMA command ports are write-only. Never infer
retention from those ports. Readback of a marker immediately and after
warm entry are separate hypotheses.

| Profile | IDs | Action after entry | Last SI_DRAM_ADDR |
|---|---|---|---|
| next_marker | 1510–1512 | No probe DMA | 0x00275480 |
| next_markdma | 1520–1522 | Channel 0 INFO using two serialized 64-byte transfers | 0x0027a9c0 |

Both profiles read SI_STATUS and SI_DRAM_ADDR at instructions two and
three of probe_main. This follows the physical boot stages and shared
boot code. A second sample follows recorder setup and precedes the first
SI write. Each idle wait stops after 16,384 status polls. On timeout
the kernel returns immediately, leaving the unfinished records poisoned.

The INFO pair uses uncached physical addresses 0x00270000 and 0x00270100
and checks two destination guards. The probe sends no controller READ
or accessory command. The model assumes a neutral controller on channel
0 without an accessory. The idle profile repeats the status checks and
acknowledgements without issuing PIF commands.

Both profiles test local readback with 0x00271040 and 0x0027b280, then
acknowledge SI and write the final marker. They check it immediately
and again after a status sample and 16 NOPs. None of these marker writes
issues a DMA.

## Predictions and acquisition

The warm model primes the same image. It predicts its own final address
at both entry reads. A different physical predecessor can leave another
address. The retention hypothesis predicts the predecessor's marker,
independent of the current profile. Loss or rewriting of the address
could instead produce zero or another value. The test cannot separate
the hardware reset from activity in the earlier boot stages.

1. Use the [physical guide](README.md#physical-builds-and-offline-comparison)
   with discovery mode, an 8 MiB warm configuration and a fixed controller
   and accessory state. Preserve every capture and its acquisition order.
2. Run a consecutive block for each profile. For a crossed block, follow
   a confirmed idle marker with the DMA profile, then the idle profile.
   Repeat this pair three times normally and three times silently.
   Use separate block labels per profile and predecessor configuration.
3. Pass the private chronological inventory to the comparison tool.
   The CSV header is block,group,bundle,capture. Each block contains
   three normal and three silent captures. Include all intervening
   profiles. Start a fresh inventory after any unrecorded reset.

    python3 -B tests/hw_probes/marker_study.py "$INVENTORY"

The first row after an unknown predecessor is unprimed. If either local
readback control or either final marker fails, that run cannot establish
a marker for the next run. Keep drift separate. The tool exits nonzero for
drift or disagreement with the original model even when a conditional
comparison matches. Capture order is an operator assumption. Distinct
nonces cannot certify uninterrupted adjacency.

## Decode the observations

For 1510 and 1520, indices 1 and 3 contain SI_STATUS masked with 0x100b.
Indices 2 and 5 encode the entry addresses by XOR with the current
profile's marker on warm entry. Apply the same XOR again to recover each
address. On cold entry the addresses are raw and the synthetic prediction
is zero. Keep cold comparisons separate from this warm study.

For 1511 and 1521, index 0 records status after the first acknowledgement.
Indices 2, 4, 6 and 8 sample status before and after each subsequent
acknowledgement. Each status word in this case is followed by MI_INTR
masked with 2. Case 1521 also carries the INFO response at index 11.
For 1512 and 1522, indices 0 and 3 are raw local controls, and 8 and 11
are the final raw marker. The other fields are status and MI pairs.

A matching crossed address is evidence for that register alone. It cannot
establish why SI_STATUS bit 3 was set or prove that the entire SI state
survived. A zero on both reads with correct local readbacks leaves an
intervening reset or loader write unresolved.
