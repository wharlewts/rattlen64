# Proof candidates and adversarial controls for Windows 35–46

The [review ledger](validation/window35-reviews.csv) gives the pinned
excerpt, question and independent disposition for each of 100 source
reviews. The target is [6eccff9](https://github.com/wharlewts/rattlen64/tree/6eccff94c1b37f515559ee6f6ebb6d7b349fdf51).
A disposition can retain a useful idea while correcting its formula,
example or scope. Raw responses are excluded. Each row proposes an
obligation or control. Formal status depends on the separate proof runs.

The dispatcher issued 100 jobs in 103 attempts across 12 workers.
Of the 99 structured replies, 98 arrived on the first attempt and job
049 succeeded on its second. Job 059 exhausted three attempts without
a reply. Its ledger entry is an independent manual assessment backed by
the PI block and copy checks below. No job remains pending.

| IDs | Subject | Jobs |
| --- | --- | ---: |
| 001–015 | Reusable AnTT mathematics | 15 |
| 016–035 | Integer and branch semantics | 20 |
| 036–047 | Bus equivalence | 12 |
| 048–059 | Cache and DMA | 12 |
| 060–071 | RSP vector arithmetic | 12 |
| 072–079 | COP0 exceptions | 8 |
| 080–087 | COP1 soft-float | 8 |
| 088–092 | RDP mathematics | 5 |
| 093–097 | Independent adversarial review | 5 |
| 098–100 | Machine composition | 3 |

## Replay the arithmetic controls

Use a Git checkout containing the pinned commit and a Rust compiler on
PATH or set RUSTC to its path.

```sh
python3 tools/review_controls/check.py
```

The script reads selected function bodies from the pinned Git tree,
omits Rattle contracts, and compiles the resulting Rust with overflow
checks enabled. It runs fourteen tests in a temporary directory. ADDIU uses
the original GPR accessors in a minimal CPU with an exception path that
fails the test. Other instructions and full CPU side effects are outside
this harness. The checks always exercise the historical revision, even
if the working tree has changed.

| Control | Finite domain and result |
| --- | --- |
| Fields | All low halfwords with upper halfwords 0, 1 and 65535, and all high halfwords with low halfword zero. The lower three fields reconstruct 16 bits. Word 65536 refutes a proposed 21-bit identity. |
| SP DMA | All 8192 low 13-bit inputs. Shifting by four instead of three still gives aligned lengths between 8 and 4096 but changes 8176 results. |
| Sign and ADDIU | Five source words times every immediate, with source GPR 1 and destination GPR 2. Check the entire 64-bit destination. Zero extension preserves every low word. |
| D-cache | Addresses 0 through 16383. Losing index bit 8 still passes the index bound and physical line reconstruction since physical bit 12 comes from the tag. Check the index itself. |
| I-cache | Addresses 0 through 32767 and four virtual page colors. Vary bits 12 and 13 in the index address only. Line reconstruction uses the physical tag for both. |
| PI DMA | Every 2 KiB row offset and six positive remaining sizes at block limit 128. Check only the proposed block length, before copy adjustments. |
| PI first copy | Even offsets in a 2 KiB row and remaining sizes 1 through 129 at block limit 128. A synthetic 128-byte ramp and sentinel RAM distinguish the returned write count, copied prefix and unchanged bytes. This isolates one copy without PI register transitions. |
| RDP | All 256 opcode bytes. A 20-word replacement for the 22-word triangle passes size and alignment checks yet changes four aliases. |
| Single precision | Both signs, every exponent and five boundary fractions. Check fields, sign operations and legacy signaling NaN classification. |
| Sticky shift | Six values, each shift in 0 through 65 or u32 maximum. Compare two shifts with division by a power of two and an odd result when a remainder is discarded. Cap the mathematical shift sum at 64. |
| RSP | Clamp each integer from −65536 through 65535 plus both i32 extremes. |
| Vector flags | A minimal RSP holds the low accumulator, flags and vector registers. Check the minimum VABS corner, VSUBC and VCL on 25 lane pairs, and VLT ties under four prior VCO masks. VCL is limited to low VCO set, high VCO clear and both VCE settings. |
| EPC | Three old EPCs, six PCs, both delay-slot states and both EXL states, including underflow. |
| KSEG | Three high words, all eight low-word regions and three offsets per region. |

The finite arithmetic checks use synthetic inputs (I_synthetic), zero
guest steps (k = 0), no ROM or controller, no boot state, no hardware
timing assumption and no added axioms. The harness exercises isolated
helpers only. All 100 reviews are accounted for separately from theorem
coverage. No model-versus-silicon question is resolved by these checks.
