# Top-level theorem

This page says what "rattlen64 is proved" would mean. It then says how much of that is proved today:
one instruction step, for LW and SW, in the untimed mode, under the listed conditions.

The goal is a theorem about the model `N64::step` and a written reference. It is not a theorem about
silicon. The reference is checked against consoles by experiment, and an experiment is not a proof.

## Reference state

A reference state `r` has only what software can observe or what later instructions depend on.

| Part | Contents |
|---|---|
| `gpr` | 32 values below 2^64. Register 0 is always 0 |
| `pc`, `next_pc`, `slot` | The next instruction, the one after it, and whether the next one is a delay slot |
| `hi`, `lo`, `fpr`, `fcsr` | The other CPU registers |
| `cop0`, `tlb` | Privileged state |
| `ram` | A list of bytes. An absent byte reads as 0 |
| `dcache`, `icache` | Lines with `valid`, `dirty`, `tag` and data bytes |
| `dev` | RSP, RDP, MI, PI, SI, VI, AI and PIF state |

Caches are part of the reference. On an N64 a program can see a stale line, so memory cannot be described
by one coherent byte map.

## Relation to the model

`Rel m r` holds when the model state `m` and the reference state `r` agree:

- every architectural field of `r` equals the field of `m` with the same meaning
- `gpr` is compared for registers 1 to 31, and register 0 reads as 0 in both
- `ram` equals `m.bus.rdram`, and each cache line equals the model's line at the same index.

These model fields are bookkeeping. `Rel` ignores them: `cycles`, `decoded_valid`, `decoded_pc`,
`decoded_word`, the cache event counters, `written_mask`, `dma_log` and the interrupt counters.
A proof must still show that they cannot change an architectural result.

## Allowed outcomes

`Next r` is a set of pairs `(event, r')`, not one state. An outcome outside the set is an error.
The set has more than one member only where a named source of freedom allows it:

1. **Arbitration and refresh.** The time at which a bus request finishes, within a stated interval.
2. **Asynchronous inputs.** Controller data, and the phase between clock domains at power-on.
3. **Undefined results.** Cases the VR4300 manual leaves undefined, each listed by name.

A timed theorem needs a set. In [Window 59](../window59.md) the same test image, run again on the same
console, gave one, two and three busy polls. A model that predicts one number cannot be proved
equal to that. It can be proved to give a member of the set.

In the untimed mode the CPU instruction result has no such freedom. `Next r` then has one member for
each supported instruction. The untimed mode says nothing about when anything happens.

## The theorem

```
step_sound :
  (m : N64) (r : Reference) → Rel m r → Supported m →
  Σ (e, r') . (e, r') ∈ Next r × Rel (step m) r'

run_sound :
  (n : ℕ) (m : N64) (r : Reference) → Rel m r → (∀ k < n. Supported (step^k m)) →
  Σ trace . Trace n r trace × Rel (step^n m) (last trace)
```

`run_sound` follows from `step_sound` by induction on `n`. `Supported` lists the conditions under which
a step is covered. The project is finished when `Supported` holds for every state reachable from
power-on, with the timed mode on and with the real allowed intervals in `Next`.

Neither `step_sound` nor `run_sound` exists in AnTT yet. `Rel` and `Next` above are definitions on this page.
The next section is the part that is proved.

## What is proved

Thirty logical cases in 17 LW/SW `ensures` clauses on `N64::step` in [`crates/n64/src/lib.rt`](../../crates/n64/src/lib.rt) are cases of
`step_sound`, written with model fields in place of `r`. Their reference functions are in
[`crates/n64/specs/Lib.antt`](../../crates/n64/specs/Lib.antt): `effective`, `word_at`, `store_word`, `sign_word`,
`line_index`, `fetch_index` and `gpr_is`.

Each of the four data cases in the first table is proved for three ways to fetch the instruction. `pa` is the physical address, `line` is the resident line, and `rt` is the target or source register.

| Case | New register `rt` | Memory and cache | Not stated |
|---|---|---|---|
| LW, uncached | Sign-extended RDRAM word at `pa` | Whole cache and RDRAM unchanged | |
| SW, uncached | Unchanged | RDRAM is the old RDRAM with the low 32 bits of `rt` stored at `pa`. Whole cache unchanged | |
| LW, cached hit | Sign-extended word of `line` | Whole cache and RDRAM unchanged | |
| SW, cached hit | Unchanged | `line` gets the word and becomes dirty. Its tag, all other lines, the I-cache and RDRAM are unchanged | `written_mask`, event counters |

| Fetch | Instruction word | I-cache afterwards |
|---|---|---|
| KSEG1, uncached | RDRAM word at the physical `pc` | Unchanged |
| KSEG0, I-cache hit | Word of the resident line, even if RDRAM now holds something else | Unchanged |
| KSEG0, I-cache miss | RDRAM word at the physical `pc` | The line is valid, has the right tag and holds the 32 bytes that RDRAM had before the step. The other lines are unchanged |

With a KSEG0 fetch, "whole cache unchanged" means the whole D-cache. The table above gives the I-cache. The cache event
counters are not stated for a KSEG0 fetch.

### D-cache replacements

Each fetch path combines with six more data cases. LW and SW can each
replace a valid clean line, an invalid line or a valid dirty line. That
gives 18 replacements in addition to the 12 cases above. The virtual
index must be in the D-cache array. Each replacement installs a valid
16-byte line with tag `pa / 4096`, preserves other D-cache lines and
leaves the invalidation count unchanged.

The two grouped step clauses for cached instruction fetch are
`step_fetch_hit_data_replacements` and `step_fetch_miss_data_replacements`.
Each handles both opcodes and shares the no-writeback argument across
clean and invalid victims. The instruction hit preserves the I-cache.
The instruction miss installs the full 32 bytes from entry memory
before any dirty victim can overwrite them. The fill counter increases
by two on a double miss and by one on the other replacements, modulo 2^64.

| Old indexed line | Effect before refill in the model |
|---|---|
| Valid, clean, tag mismatch | RDRAM and writeback metadata unchanged |
| Invalid, any stale tag and dirty flag | RDRAM and writeback metadata unchanged |
| Valid, dirty, tag mismatch | Write the victim bytes that fit, preserve the rest of RDRAM and its length, record the writeback address and increment the writeback counter modulo 2^64 |

For a dirty line the writeback base is
`(victim.tag % 1048576) * 4096 + (index % 256) * 16`.
The instruction word comes from the pre-step memory. The replacement line
comes from the memory **after** writeback. These can overlap for synthetic
states. The model reads zero for bytes outside installed memory.

* LW places the sign-extended word in a nonzero destination. The new line
  stays clean with a zero written mask. A load to register zero still fills.
* SW replaces the addressed four bytes with the low 32 bits of the source
  in big-endian order. The remaining bytes keep their refill values. The
  dirty bit is set and the four written-mask bits select the stored bytes.

These statements concern the final state. The order in which the system bus
returns a critical doubleword remains a [timing question](../r4300i-review.md).
The step contracts leave final MI mode unspecified.

All thirty also state that other registers are unchanged, `pc` becomes the old `next_pc`, `next_pc` advances
by 4 modulo 2^64, and the next instruction is not in a delay slot. `hi`, `lo`, the FPU registers, `fcsr` and the LL bit are unchanged. An older clause states that register 0 is 0.
The TLB, the RSP, `Status` and `Config` are unchanged.
No clause states the final value of any other COP0 register or of the other devices. Those are open parts of `Rel`.

### Conditions

| Condition | Reason |
|---|---|
| `pipeline_timing` is off | Timed steps are not covered |
| `Status` bits 4 and 3 (KSU) are 0 | Kernel mode |
| Not (`IE` = 1 and `EXL` = `ERL` = 0) | Interrupts cannot be taken. Pending ones are not covered |
| The RSP is halted | A running RSP can write shared state in the same step |
| `pc` is aligned, in KSEG1 or KSEG0, below physical `0x03F0_0000` | TLB-mapped code is not covered |
| The effective address is aligned and below physical `0x03F0_0000` | Exceptions, MMIO and cartridge access are not covered |
| The data is in KSEG1 (uncached cases) or KSEG0 (cached cases) | TLB-mapped and XKPHYS addresses are not covered |
| KSEG0 fetch: `Config.K0` is not 2 | The fetch goes through the I-cache |
| Uncached SW: all four bytes are inside installed RDRAM, and MI Repeat is off | |
| Cached data: `Config.K0` is not 2, MI Repeat is off, and the indexed line exists | Hits require a valid matching tag. Replacements require an invalid entry or a nonmatching tag. MI Repeat remains open |

The conditions can be met. [`tools/lw_sw_witness`](../../tools/lw_sw_witness/src/main.rt) builds one
or more concrete states for each original case, checks the conditions and compares the result with literal values. That is a test of
sixteen states. Additional synthetic checks cover a [clean LW miss](../../tools/lw_sw_witness/clean-miss.md), [SW allocation at all four aligned offsets](../../tools/lw_sw_witness/clean-store.md),
[invalid lines](../../tools/lw_sw_witness/invalid.md), [dirty LW](../../tools/lw_sw_witness/dirty-load.md)
and [dirty SW](../../tools/lw_sw_witness/dirty-store.md).

[Cached fetch with a replacement](../../tools/lw_sw_witness/cached.md)
adds 24 synthetic one-step states. Eight load into register zero.
A dirty victim can overlap the fetched instruction. Four synthetic high-tag
LW/SW cases plus two loads to register zero also overlap the refill.
These exercise the read order without assuming those tags arise at boot.

### Checks

The [current audit](../validation/console-audit.json) identifies the console source by digest.
Both kernels checked 8,965 modules in the current release audit. See the [30-case replay and control results](../../tools/proof_mutation/release.md).
The earlier replay below covers the original twelve cases only.

The crates of commit `e8f461c` were rebuilt with an empty proof cache. Both `antt-core` kernels accept all 8,896 modules
([report](lw-sw-replay.json)). The proof fails for each of 25 deliberate bugs in LW, SW and instruction fetch, and each bug gives
a wrong result on at least one state that meets the conditions ([list](../../tools/proof_mutation/README.md)). The bugs were run on
`88ccf7a` and `8a05297`. The later commits change no executable code in these paths.

### What the proof rests on

- The Rattle compiler, the standard library contracts and the two proof kernels.
- The axioms `Prim.Axiom.ac` and `Prim.Axiom.lem`. The work adds no axiom and no `requires`.
- The reference functions being a correct reading of the MIPS III manual. A person must check them.
  They are short for that reason.
- No console was used for this result.

## Next cases, in order

1. Extend the [MI Repeat overlay](../../tools/lw_sw_witness/repeat-lw.md)
   beyond dirty LW with an uncached fetch. That case specifies writeback,
   refill and final MI mode. SW and cached instruction fetch are still open.
   The 30 cases above refer to the unmodified release.
2. The unstated fields in the table above, so that each case gives all of `Rel`.
3. `Reference`, `Rel` and `Next` as AnTT definitions, with these thirty cases as lemmas.
4. The other loads and stores, then ALU and branch instructions, then exceptions.
5. Two or more steps in a row, so that a short program is covered and not only one instruction.
6. The timed mode, with intervals for bus completion measured on consoles.
