# Window 26 · Integration results

The three-slot RSP operand history fixed nine additional warm task
schedules per repetition. The [RSP report](window24.md) records the
individual lane values, schedule controls and RTL disagreements.
The integrated experimental pipeline reproduced all 741 records from
nine warm physical runs, with no difference in any raw result word.
This covers the 19 linked tasks, three repetitions each. The default
emulator and prior pipeline matched 2 and 10 tasks respectively. The
external image totals stayed flat.

## Release comparison

The baseline was f43a54b. The integrated emulator source was 2a6a39f.
Check [the inventory](validation/external.csv) for individual hashes,
budgets, reference hashes and modes. The cold NTSC 8 MiB I_boot runs
used no controller input, IPL3 or post-IPL3 entry according to the
runner, and UNPINNED timing. The [live probes](window22.md#replay)
have their own warm reset and entry assumptions. Physical cold triples
are outstanding across all three live investigations.

| Scope | Baseline | RSP candidate | Changed |
|---|---:|---:|---:|
| Default, strict external inventory | 235/249 | 235/249 | 0 IDs |
| Pipeline, strict external inventory | 237/249 | 237/249 | 0 IDs |
| Pipeline quick checks | 6,395/6,395 | 6,395/6,395 | 0 failures |
| Matrix transcripts including the quick run | 16 | 16 | 0 bytes differ |
| Additional transcripts | 14 | 14 | 0 bytes differ |
| Paired final records | 772 | 772 | 0 records differ |
| Systembench | 69 | 69 | 0 records differ |

These groups overlap. The paired comparison covers T01–T20 and six
control records within 193 records per combination of timing and
logging mode. Fresh nonces changed 16 step counts by −344 to +291.
Replaying the baseline nonces gave identical transcripts and step
counts for all 16. All 10 litmus checks, 13 VI fields, 10 display
controls, three size exclusions and two NOR/XOR controls retained
their outcomes. Exclusions and the NOR error remain separate.

| Runner SHA-256 | Baseline | Candidate |
|---|---|---|
| nemu | d38152bd181585999d64a44089446b030939fef94c9d660c2c014ee92765519d | 3347717b674b83f67beb5e18f93c5013a17860074a7f08e1a96d3664bbe1e04e |
| rom | f59e34744ca44df275cfb293a362a1c025b96cc5be7bef80ee3b4de9840e9cff | f0b49dd9a7a85719adda52c863e01bdb1b96afb7f075bd45ca544795b93a4c87 |

### Failure identities

The [historical comparison](pipeline-validation.md) retained 2 of the
original 1,485 failure occurrences, with 1,483 cleared and none added.
All 150 extra occurrences in the earlier experiment remain absent.
The two standalone COP0 failures are SoftwareInterrupt1 (enabled,
hazard) and SoftwareInterrupt12 (enable and disable after one nop).
Keep the 4,742-case baseline separate from the 4,746-case linked Base.
Combining Base and COP0 hazards passed all 4,751 checks. Repeated labels
are counted by multiplicity within an image. The original triangle
guest still fails 11 color cases. The RGBA, clipped and ordered variants
each fail one. Both sample controls pass.

The following 12 images still fail in both timing modes. Default also
fails RSPCP2VACC and RSPCP2VSAC. Counts in this table are pipeline
observations.

| Images | Open result | Next discriminating test |
|---|---|---|
| CP1TIMINGNTSC, CPUTIMINGNTSC | 40 and 42 exact comparisons | Hold instruction count fixed while changing issue spacing and VI phase |
| InterruptVI, VIScrollingBGDMA16BPP320X240, VIScrollingBGDMA32BPP320X240 | 14, 76,800 and 76,766 pixels | Preserve field parity, origin and interrupt delivery at capture |
| CoverageTest, RDRAMTest | 469 and 138 pixels | Reproduce reference generation and separate absent memory from a zero write |
| RSPCP2V073, RSPCP2VEXTN, RSPCP2VEXTQ, RSPCP2VEXTT | 4/8 each | Trace first divergent operand lane using the original guest schedules |
| RSPXBUSRDP | 816 pixels | Compare XBUS command visibility before first DP draw |

See the [graphics and memory evidence](window25.md),
[Count controls](window22.md) and [COP2 controls](window23.md).
No timing constants were fitted to guest results.

## Cartridge path

The 140 warm attempts included 42 timer runs, 66 COP2 controls, six
T05 runs, nine RSP runs and 17 qualification or recovery attempts.
The intentional failure was detected and the other 139 transports
passed. Discovery data can still disagree with the emulator. The
[staging checker](../tools/external_suites/sc64_stage.py) verified
140 distinct nonces, the three cleared offsets and direct boot
configuration from local stage records. It complements the live
dual readbacks and the independent telemetry decoder.

The physical cart reported v2.20.2. The [deployer upload](https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/sw/deployer/src/main.rs#L459-L465)
resets state. The [controller reset](https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/sw/controller/src/cfg.c#L516-L527)
clears the write permission. Enable it after upload and verify before
reset. The [configuration getter](https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/sw/controller/src/cfg.c#L323-L325)
returns the [bit 2 mask](https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/sw/controller/src/fpga.h#L103),
so enabled reads as 4. The same expression remains in the
[reviewed upstream revision](https://github.com/Polprzewodnikowy/SummerCart64/blob/a1e7996d2cbece686820a5c785029c68514f17b0/sw/controller/src/cfg.c#L326-L328).

The [PI decoder](https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/fw/rtl/n64/n64_pi.sv#L233-L255)
maps the direct ROM window into cart SDRAM. The 24 KiB output area
starts at cart offset 0x03000000, and the nonce is at 0x03f00fc0.
Both end before the optional shadow range at 0x03fe0000.
[Dump](https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/sw/deployer/src/sc64/mod.rs#L477-L487)
reads cartridge memory. The guest must export the observations.
[Bootloader reset handling](https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/sw/bootloader/src/main.c#L20-L37)
also explains why bootloader ROM mode can report cold on a warm reset.
Direct entry bypasses this code. These source checks do not establish
a cartridge cause for the varying CPU results.

## Proof and regression gates

Both builds passed the [clean-room audit](../tools/verify_cleanroom/README.md)
for 765 functions in 12 console crates, with all 20 deliberate
mutations rejected. Separate fresh builds replayed 8,594 baseline
and 8,592 candidate modules per kernel with antt-core. Only the RSP
theorem cache changed in count, from 227 to 225. Both inventories
accounted for every input and skipped zero statement-only files.
The candidate crate tree digest reported by replay_core.py was
`d05218c94bd1324f2982faf5db238f3a86af0e7555c194b175eba410543d5378`.
The runs allowed Prim.Axiom.ac and Prim.Axiom.lem, native char, nat
and string extensions, and 500 million steps per task. These checks
apply to existing contracts. Hardware timing remains experimental.

Smoke and host suites passed. Each build tested 36,833,856 generated
vectors with zero mismatches over masks 0 through 63. Both builds
also replayed all 36 diagnostic layouts under both emulator modes
and both reset paths with unchanged output digests. On the warm
console, 42 of 42 timer attempts disagreed with both emulators over
the full record set. The COP2 matrix disagreed in 60 of 66 default
and 54 of 66 pipeline comparisons. No timing or COP2 experiment
entered the console crates.

Use the [external test instructions](../tools/external_suites/README.md)
with a locally supplied strict inventory. For the two independent
proof passes, use a fresh directory and run from the checkout root.

```sh
work=$(mktemp -d)
export ANTT_CACHE_DIR="$work/antt"
python3 tools/verify_cleanroom/audit_proofs.py --crates-root crates --output "$work/audit.json"
python3 tools/verify_cleanroom/replay_core.py --out "$work/replay" -j 12
make runner-tests
make smoke
```

## Review queue

All [100 source reviews](window19-recommendations.md) received individual
dispositions after 108 attempts. Eight timeouts recovered on retry.
The RSP results above supersede the earlier software predictions for
the measured schedules. A separate [mask validator](../tools/diff_fuzz/check_masks.py)
now checks completeness, seed derivation and per-opcode counts. It
passed both 64-report directories. The host checks cannot replace the
independent guest and hardware tests.
