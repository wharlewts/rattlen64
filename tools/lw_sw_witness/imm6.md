# Uncached immediate instructions through N64::step

The [optional overlay](imm6.patch) adds one postcondition covering
ADDIU, ANDI, ORI, XORI, LUI and DADDIU to the hit-accounting model.
It passed the development prover. The [builder](imm6_build.py) checks
the original tree, patch and resulting tree hashes. The candidate
digest is `2b080f8c391def7591905109d055d2e841a76336ad0c648030c664da8b758be2`.
All 22 earlier step clauses and all 84 existing N64 definitions remain
in place. Only contracts, proof imports, proofs and specifications
change. The overlay is separate from the release.

## Conditions and guarantees

The new clause concerns one untimed model transition. The RSP is
halted, Status bits 4–3 select kernel mode and its low three bits are
anything except 1, suppressing interrupt entry. Fetch is an aligned
KSEG1 word with physical end at or below `0x03f00000`. The fetched
word comes from the model's `word_at` function. The theorem assumes
the source register's architectural value and no specific initial
MI Repeat setting or stale CPU exception code.

For opcode `op`, the lower condition reads “if op differs from 9,
then op exceeds 11.” The upper condition reads “if op differs from
25, then op is below 16.” Together they admit exactly 9, 12, 13, 14,
15 and 25. Each has its own result equation. The word operation ADDIU
wraps to 32 bits before sign extension. DADDIU wraps to 64 bits.
LUI sign extends the shifted 32-bit result. Logical immediates use
zero extension. The spec describes model behavior even for unusual
ADDIU sources and LUI encodings. The [guest tests](immediate.md)
use sign-extended word sources for ADDIU and zero source for LUI.

When the destination is nonzero, that register receives the result.
All other positive register indices retain their previous values.
The existing first clause fixes register zero. PC takes the previous
next PC, and next PC advances by four modulo 2^64. The delay flag and
CPU exception code clear. Cache, RDRAM, MI_MODE, TLB, RSP, Status,
Config, HI, LO, FPR, FCSR and LL bit are unchanged.

Other device state, the CPU's COP0 shadow, other COP0 registers,
timers, cached fetches, exceptions and composition of steps remain
outside this statement. No new axioms or silicon claims. Domain is
the model state satisfying the premises. The statement has no ROM
or controller input restriction. Synthetic fixture scope and exact
zero ROM digest are recorded [separately](immediate.md).

## Independent replay and directed fault checks

The [independent audit](imm6-audit.json) replays the full 12-crate
candidate tree (`2b080f8c391def7591905109d055d2e841a76336ad0c648030c664da8b758be2`)
with both `antt-core` kernels (`new` and `proved`, **8,967 modules
checked** per kernel), 0 hygiene violations, 791 proved functions and
all **25/25 standard mutations rejected**.

Separately, the [register-8 projection panel](imm6_projection.py)
specializes each of the six opcodes into its own wrapper and injects a
low-bit flip on register 8. In the [recorded check](imm6_projection.json),
the unmodified baseline proved with 248/248 matching witness rows, while
the fault build altered all 124 register-8 rows and was explicitly
refused at all six opcode targets (`addiu`, `andi`, `daddiu`, `lui`,
`ori`, `xori`) with zero resource limits.

## Reproduction

Use `python3 -B -m unittest test_imm6_scope test_imm6_projection` in
this directory to audit definitions, opcode membership, executable text,
directed fault records and all 65,536 immediate values at four arithmetic
boundaries. For a fresh development proof choose a new private directory.

```sh
python3 -B imm6_build.py "$PRIVATE"
(cd "$PRIVATE/crates/n64" &&
  ANTT_CACHE_DIR="$PWD/fresh" cargo-rattle prove --no-unfold --no-cache)
```
