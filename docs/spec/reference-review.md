# Untimed reference review packet

**Blocked pending human review and technical work.** This packet inventories source claims for [P2](../../_bmad-output/initiative-rattlen64-full-completion/release-ledger.md#p2--independent-specification).
It grants no proof, replay, reachability or release credit. The [top-level theorem](toplevel.md)
describes a goal. Some of its scope notes predate the current contracts.

## Generate and compare

Run from the repository root in a frozen software-only snapshot. Keep the generated inventory
with the reviewer's external record. A successful comparison checks byte-for-byte inventory
identity. It cannot validate a manual interpretation or count as a kernel replay.

```sh
work=$(mktemp -d)
python3 -B tools/reference_review/packet.py > "$work/review.json"
python3 -B tools/reference_review/packet.py --check "$work/review.json"
sha256sum "$work/review.json"
python3 -B -m unittest discover -s tools/reference_review
```

The [generator](../../tools/reference_review/packet.py) uses the clean-room console digest
and hashes the cited fixtures and review inputs. It pins the two annotated sources, checks
the exact step binding inventory, and locates definitions by name. The field classifications
are hand-mapped source annotations. If a pin changes, inspect the definitions and their
hypotheses, update the mapping and controls, and issue a fresh packet. Keep old records intact.
Tests challenge missing, duplicate, relabeled, stale and inflated rows, omitted inputs,
misreported coverage and corrupted twin observations.

## Reading the matrix

Each ID is `group.op.fetch.data`. The first element in `clause_path` is bound at
[N64::step](../../crates/n64/src/lib.rt#L625). Follow the path using `spec_lines` in
[Lib.antt](../../crates/n64/specs/Lib.antt). Each `fixture_sources` entry is relative
to [lw_sw_witness](../../tools/lw_sw_witness/). It identifies available exercises only.
The generator runs none of those programs.

| Group | Logical IDs | Step clauses | Interpretation |
|---|---:|---:|---|
| base | 30 | 17 | LW and SW × uncached fetch, stale-capable hit or miss × uncached data, hit, valid clean mismatch, invalid or valid dirty mismatch |
| repeat | 6 | 4 | Dirty replacement with MI Repeat armed, both opcodes and all three fetch paths |
| imm6 | 6 | 1 | KSEG1 fetch only, ADDIU, ANDI, ORI, XORI, LUI and DADDIU |

For all rows check untimed mode, halted RSP, kernel and interrupt conditions, aligned direct
fetch and physical limits. Check K0, line existence and tag predicates where applicable.
For memory operations check aligned effective address and the data aperture. Uncached SW
also requires four installed bytes. Invalid victims include stale dirty metadata. Verify
the hypotheses independently for every witness, including the actual fetched opcode.
The `entry_repeat` column distinguishes clear, armed and unrestricted entry. Hits and clean
or invalid replacements permit either setting. Keep the 44 required cache controls
listed in the packet separate from witness mutations and packet-integrity tests. The
[recorded checker](../../tools/verify_cleanroom/check_recorded.py#L153) uses a historical tree.

| Claim | Meaning under the clause hypotheses |
|---|---|
| preserved | Equality of the named architectural fields |
| transition | Specified result, including a potentially unchanged value. GPR zero is separately forced to zero. Cache rows refer to line contents |
| only_if_victim_base_below_0x03F00000 | Additional condition on the writeback base. The data-access bound alone is insufficient |
| transition_using_post_rdram | Repeat refill and nonzero LW destination use final RAM. Their values depend on the conditional RAM guarantee |
| unstated | No complete final-field guarantee in that step clause |

### Questions for the reviewer

1. Compare register selection and zero, 16-bit signed displacement, modulo arithmetic,
   big-endian word placement, LW sign extension and low-word SW with the manual. Check
   immediate opcode guards, word-width restrictions and zero destinations separately.
2. Check stale fetch and data hits, virtual indices, physical tags, code fill from entry
   RAM and data fill after writeback. Include same-address overlaps, truncated RAM and
   untouched bytes. Identify the separate platform basis for absent bytes, cache behavior
   and MI Repeat. Leave disputed observations open for silicon adjudication.
3. Review mode preservation on the 18 base hits, clean and invalid cases. It is unstated
   on the six uncached-data and six ordinary dirty cases. [Repeat](../../crates/n64/specs/Lib.antt#L1026)
   constrains memory and mode only below the aperture. [Boundary case 5](../../tools/lw_sw_witness/repeat_boundaries.md)
   exercises a higher victim address. That runtime check exceeds the clause.
4. Inspect final fields at the step boundary. Status, Config, TLB and the RSP have frames.
   [Timer work](../../crates/n64/src/lib.rt#L291) can update Random, Count, Cause, VI, AI,
   PI busy status and MI interrupts. Account for both device and bus register state,
   [COP2 readback](../../crates/n64/src/cop0_ops.rt#L199), power configuration, LL state
   and delayed effects. Classify CPU branch_pc, the internal COP0 array and exc_raised
   explicitly. Only imm6 states that exc_raised clears in these step clauses. The helper named [untimed_device_frame](../../crates/n64/specs/Lib.antt#L673)
   covers only TLB, RSP, Config and power configuration.
5. Check each ignored field for later observations. The original
   [fetch fixture](../../tools/lw_sw_witness/src/main.rt#L92) samples words. The
   [cached](../../tools/lw_sw_witness/cached.rt#L89) and [Repeat](../../tools/lw_sw_witness/repeat_paths.rt#L83)
   frame comparisons omit RSP delay slot, skid fields and private load history.
   Compare these checks with the [full state](../../crates/rsp/src/lib.rt#L52).
   No executable fixture alone establishes noninterference.

The independent Reference, Rel and Next definitions remain outstanding. Require a separate
input-state description and next-state rules derived from reviewed sources. Compute expected
post-writeback memory from entry bytes and the victim before computing refill. Keep the model
adapter separate and prohibit model helpers or observed output as an oracle.

## Synthetic counterexample to ignoring cycles

The [probe](../../tools/reference_review/src/main.rt) uses NTSC 4 MiB, a dummy 4096-byte
zero ROM (SHA-256 `ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`),
4 Kbit EEPROM and no input. Each injected pair differs only in cycle count
20 versus 21. After an uncached LW or SW the next instruction reads LLAddr via MFC0.
The [hazard](../../crates/n64/src/cop0_hazards.rt#L77) tests cycle equality even in untimed
mode. Stale LLAddr is 17, current LLAddr is 34 and the recorded hazard cycle is 20.

| Two-step program | Hazard valid | GPR 10 at initial cycle 20 | GPR 10 at initial cycle 21 |
|---|---|---:|---:|
| LW then MFC0 | false | 34 | 34 |
| LW then MFC0 | true | 17 | 34 |
| SW then MFC0 | false | 34 | 34 |
| SW then MFC0 | true | 17 | 34 |

The [raw observations](../../tools/reference_review/twins.txt) give store, valid, cycle,
entry check, first-step check, second-step check and GPR 10. These are selected checks.
MFC0 is outside the 30 cases. This shows a later observation can distinguish synthetic
states if the relation discards cycles unconditionally. It leaves guest reachability and
hardware behavior unresolved. Consider retaining relative hazard phase or proving an
appropriate invariant for reachable states.

```sh
(cd tools/reference_review && cargo-rattle build --release)
tools/reference_review/target/release/reference_review > "$work/twins.txt"
python3 -B tools/reference_review/packet.py --twins "$work/twins.txt"
```

The checker exits **1** for the recorded violation of cycle erasure and **2** for malformed
or unexpected observations. Its only purpose is to distinguish these outcomes. Preserve
the raw run and binary digest separately on each replay.

| Recorded software diagnostic | Identity |
|---|---|
| Console SHA-256 | `c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372` |
| Probe source SHA-256 | `0119e446d53f772fb00f49a1d0c329e612f61919195b8b6e307785f717a6a706` |
| Rattle.json SHA-256 | `0ba5f8323a63679f373fa82172a7e0ee331197df62b0eb832a34de426e07a6af` |
| Rattle preview.3 x86_64-linux revision | `5e4eded2ac5599c3f13a62d70219694c4853e85e` |
| cargo-rattle SHA-256 | `694aa997f0c80420e71549a0e141e453995bb6bd3992e6ead0ed767a7eadfc28` |
| rattle SHA-256 | `33525ba65db786494e1b135bd06d6937dfe7d22267247e68f6c09980a6676cc5` |
| Release binary SHA-256 | `5f5c987853d7ee7ce3403afee991efaddc02597b0fc5fde5a890a73c5fd0e496` |
| Stdout SHA-256 | `b04c0daad8025356c117e49a34714f69c1d9f7f3c9c2896706af78a842258870` |

## External human record

Copy this table to the independent review record. Only the human reviewer supplies entries.
Missing fields leave the review open. A manual interpretation decision alone cannot close P2.

| Required field | Reviewer entry |
|---|---|
| Reviewer identity and UTC | |
| Source revision, console digest and packet digest | |
| MIPS III manual edition, revision, sections and pages | |
| Platform sources and unresolved hardware questions | |
| Findings per reference function and affected IDs | |
| Covered state fields and open conditions per case | |
| All 30 base IDs, separate Repeat and imm6 results | |
| Witness identities, kernel replay receipts and 44 negative controls | |
| Noninterference findings and reachability assumptions | |
| Human decision, rationale and required changes | |
