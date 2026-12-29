# Tandem handoff review

The incoming eight patches targeted `ad65102`. The public console had
since gained MI, AI, RDP and VI contracts. The [combined candidate](../../tools/timing_candidate/README.md)
has its own test and proof results. The earlier certificate does not
cover this combination.

## Independent capture audit

The separate console series had 13 complete warm 8 MiB I_boot captures
and one excluded RDRAM attempt with no current committed block or
checkpoint. The 14 manifests had distinct nonces. For the 13 accepted
runs the local checks covered ROM and payload hashes, pre-stage
manifests, seals, capture hashes, both telemetry reads, checksums, echoed
nonce and increasing sequence. All reported 720×480 and no controller
input. This is one finite panel per entry. No proof axioms apply.
All 1,033 records are discovery measurements, with no claim of full
model agreement. No cold boot or reason for the missing block follows.

| Panel | Captures × records | Image SHA-256 in normal then silent order |
|---|---:|---|
| IP2 and DPC | 6 × 100 | `79d1efd31ad26c2f6a18733a7a244815648fceea5b819320e9b2abb100ac5960` and `7b92861f8399092402ae412bc922f437d5e4377a9b121695546e5e9a5c82d849` |
| COP2 and RCP | 6 × 59 | `55ccb8090fe42d71b2fd18e256a666ae97c7062d19b26230cf8bc89d70ca58ae` and `59db3b9ef9ccfd7c0ea92041164b944552566578d6db0d0d4f49bda4242e868e` |
| RDRAM and VI | 1 × 79 | `ec307b7ecaa6bea81011dee8f82fc72dedf0ac4c77e14ff20ff29b7a2d399c18` |

## Corrections that affect implementation

* For cases 2720–2723 the live refresh bit and recorded flag both
  follow 1, 1, 0, 0. The emitted addresses alternate x13 and x20.
  Holding the addresses fixed gives 100,376 − 100,368 = **8** and
  86,033 − 86,021 = **12** accumulated Count units. The much larger
  difference compares address patterns. This single run cannot set
  the refresh penalty.
* Of 594 IP2 transitions, 51 AI controls failed outside bit 10 and
  78 were boundary samples. The other 465 matched the old/new rule.
  At 2513.0, 2513.1 and 2516.3 the same DPC parity accompanied
  different levels. Parity alone cannot resolve those positions.
* The COP2 panel has six outputs across five sequences, including
  DMTC2, DMFC2 and LWC2. It does not test all transfer widths or
  establish the absence of a latch. The claimed clear transition
  matches concern one bit. Full-word equality needs its own check.
