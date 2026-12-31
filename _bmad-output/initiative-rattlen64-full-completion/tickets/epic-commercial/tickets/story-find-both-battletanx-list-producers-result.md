---
title: "Find both BattleTanx list producers"
ticket: 3
status: built
interactive: false
review: "none"
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# Both timer lists still have their startup values

The guest uses each timer list before the forward link points back to
the head. **Both titles still fail C1.** This diagnostic locates the
first writer, the missing self-link and the path to the fault. It does
not identify a hardware correction. No release code changed.

## Verification & AC Proof

See the [commands and paired trace](../../../../../tools/list_trace/README.md).
File references below are relative to `tools/list_trace`.

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E02-REQ-07 | witness.py:67,94 | verify.py --run | PC 0x8007102C clears each head. Neither link receives a later recorded write before insertion. |
| E02-REQ-08 | witness.py:32,111 | test_list_trace.py:41,49 and changed logs | Reject skipped LW, sequential PC at the vector, missing FAULT and altered ASID. |
| E02-REQ-09 | witness.py:129, verify.py:29 | verify.py --run | Both EPCs, producer order and two prior controls recorded below. |
| OKR-2 | verify.py:29 | Full horizon on four identities | Both targets inactive and unclean. Full 317 replay NOT VERIFIED. |
| INV-1 | cases.py:20,39 | Local software replay | Worker index listing unchanged. No sibling edits, external execution or hardware probes. |
| INV-2 | instrument.py:10 | Source regeneration and make source-check | Disposable observer only. No release crate or contract changes. |
| INV-3 | cases.py:20, verify.py:48 | Frozen manifest and output comparison | Four distinct cases in default mode. Scope stays subset. |
| INV-4 | verify.py:14,68 | Digest recomputation, test_list_trace.py:74,84 | Changed prepared code and changed receipt digest rejected. |
| INV-5 | verify.py:68 | Delete control in disposable receipt | CLI rejected the copy and accepted the intact receipt. |

## First writers and consumers

At step 5,192 the first PI request starts the 1 MiB transfer to
0x71000. ROM offsets 0xD6110 and 0xB6F00 contain pointers 0x803C7620
and 0x803B0550 respectively. The CPU reads them during IPL3 at steps
4,765,161 and 4,067,073. The data slots are 0x80146110 and 0x80126F00.
The boot loops issue 656,912 and 665,184 consecutive zero word stores
at four-step intervals. No later PI request overlaps either head or slot.
Store observations alone do not establish physical cache writeback.

| One-based model step or value | BattleTanx | Global Assault |
|---|---|---|
| Zero forward and back links | 8,354,346 / 8,354,350 | 8,393,220 / 8,393,224 |
| Read Count at step | 8,626,656 | 9,756,960 |
| Guest Count value | 8,626,654 | 9,756,958 |
| Timer ticks remaining to 23,437,500 | 14,810,846 | 13,680,542 |
| Load pointer, then zero link | 8,626,868 / 8,626,871 | 9,757,172 / 9,757,175 |
| First TLBL step and EPC | 8,626,878 / 0x80121854 | 9,757,182 / 0x801111D4 |
| PI / SI / VI / SP by vector | 4 / 0 / 0 / 0 | 5 / 0 / 0 / 0 |
| Status write after 176 steps | 0x80111E60 | 0x80105770 |
| PC at 20M and 1B | 0x80077AB4 | 0x8009EE84 |

Both guests compare Count with 23,437,500. The unsigned comparison
produces 1. BEQ compares 1 with zero, so the branch is untaken.
After the delay slot each guest falls through into the timed wait.
A separate timer record carries the
remaining ticks. The forward pointer differs from the sentinel address,
so the guest falls through and tries to read a word at zero plus 16.
Both vector to 0xFFFFFFFF80000000 with BadVAddr 0x10, Status 0x2000FF02,
Cause 8, EntryHi, ASID and Wired zero, MI pending 0 and mask 0x3F.
The private summary preserves both sets of all 32 entries per title.
Each matches [Wave 8](../../../../../docs/validation/wave8-discriminators.md)
with entries 0–30 at reset and only entry 31 global.

The second rising EXL with Cause 8 in each archive is a Status write.
The dispatched MTC0 sets EXL, EPC stays unchanged and the CPU advances
to PC + 4. Count one observed TLBL vector per target through 20M.
Future analysis of legacy exception totals must distinguish stale Cause.

## Boot controls

Namco writes both links back to 0x80112320 at steps 6,224,434 and
6,224,435. Super Mario 64 does so at 0x803670F0 at 5,861,082 and
5,861,089. The 20M checkpoints show VI / SP of 45 / 0 and 46 / 37.
Both targets remain at 0 / 0. All use ROM-specific synthetic 8 MiB
IPL3, CIC-6102, NTSC, controller 1 and 4 kbit EEPROM. Default mode
advances one modeled cycle per step. Every case reaches one billion
cycles before 10,000 VIs. No legacy stall flag is set.

| Case | VI / SP | DP sync / commands | Polls / supplied-index polls | Legacy exception 0 | Distinct CRCs | Active / clean / strict |
|---|---|---|---|---|---|---|
| BattleTanx | 0 / 0 | 0 / 0 | 0 / 0 | 19 | 0 | no / no / no |
| Global Assault | 0 / 0 | 0 / 0 | 0 / 0 | 21 | 0 | no / no / no |
| Namco Museum 64 | 3,181 / 0 | 0 / 0 | 4,747 / 0 | 32,076 | 2 | no / no / no |
| Super Mario 64 | 3,182 / 6,005 | 969 / 1,110,845 | 1,291 / 1,291 | 68,873 | 4 | yes / yes / yes |

C1 retains the archived DP sync field for scoring. Only Mario supplies
input, with 14,593 samples. No playback claim follows from polls alone.
The control outcomes match the neutral and recorded-input runs of 2.2.

## Reproduction and provenance

Freeze 2026-12-31 13:43:13 UTC, isolated candidate tree
`8dcb7cd21863049a2b80d412508bcb42007604e0` with staged prerequisites.
The full candidate hash covers sorted indexed paths, each followed by
NUL and its binary SHA-256. Diff hashes use
`git diff --cached --binary --full-index`, restricted to
`-- tools/list_trace` for the story. Both exclude this result.

Use the [offline replay](../../../../../tools/list_trace/README.md#reproduction).
Compiler cargo-rattle 0.1.0-preview.3+5e4eded2ac55, Python 3.12.3,
NumPy 2.2.6. The worker used the pre-rendered BMad build instructions.
The initial archival check used
`disc_runner battletanx "$ROM" 20000000` for each pinned image.
The four runner logs and raw traces matched across four executions.
The [reference hashes](../../../../../tools/list_trace/reference.json)
also pin the original log and trace bytes for each case.

| Artifact | SHA-256 |
|---|---|
| Initial index listing | `391b2affc126b92bd19e207e5421dad73cb280f8d6788c5115aa920f28d93eec` |
| Review index listing | `bcc201e82cafaed273fd2322ada4aae95ea4ab7e018457aea83121a1a9a43003` |
| Full candidate | `0630227f94a787d5cce537b2ddcbd81bbda0eb6c0a715adf6a830fc1cc46cfc7` |
| Prerequisite diff | `624626f5de0551f83fc701a16f6dae8441d50ded08144279b23bc4900ac65613` |
| Full candidate diff | `9bba2309cc58dbad8485e3988cdded67a5b5adfcafb09bbcdc9d31c520ce9f2e` |
| Story diff | `52ce38d1cf681abc71a7ed5ab20235081248603bce84a157244736abbff89506` |
| classifier | `421740032f5ac2a12a2e56125f536a4b9c1b4536c07c4aa6c04d163429f4cb6f` |
| crates | `306be4642b5647d337148a570e97550b321fda499a0d029d019d7ff90cb25c7c` |
| generated | `6998c4054ccd7bd8a3c551f32c7cd7450b1511e7fc6a8577e0a342affdab65d7` |
| manifest | `9559f8270830163f9c3d959243a912a0384d58cab621ef4b2f63e1d1f7669fe2` |
| runner | `21590415af8c5a59081c1ccf4abf008818af09fb90879be180ec71407b4ec103` |
| assault ROM | `88268ce770ff39f2ca839848b842c87866df6c5ddaf775f180b2522c18ff6221` |
| control ROM | `17ce077343c6133f8c9f2d6d6d9a4ab62c8cd2aa57c40aea1f490b4c8bb21d91` |
| neutral ROM | `f62aa0a6de87c0d1a3a862bccea0c1be377112accf421e525c0b3752ae85eca9` |
| original ROM | `c5b7cf3523de025e3f18e2c8df2deb0eced5613e7c46cb8c6c5a4f22644ead3f` |
| Empty pad | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| Control pad | `bf0239129145d4173874b7c1d2b8a38d7a8b66a0a98cc84c81b6b16736846c06` |
| assault.log | `2b574531ad6fbc4d787eecf8c75b7ca06bad7007d0d321bce7a50a994b8606fa` |
| assault.raw | `006764a591030ec1e00f00bed93ed3d2dea2188b7e3e2b1bf4bf0b0099b70b56` |
| control.log | `b6393b3912d5b9ca8508c87a1a0d46ee3fb4ed860b0fee3aef6633351b6ae003` |
| control.raw | `f5973667486f12ddac1fc16e870958f933302d7010448e92985ee570580beb57` |
| neutral.log | `3377262519b018df395aca847cf9095ec3799859385b42d34085695083de352f` |
| neutral.raw | `140132c330218f80bd682234ca73703750300af58f0fdb88349bcd2c5306cefc` |
| original.log | `fec44de092f2d1c3ed54d2a9cd814aac76a4321cad9d14dd523cf0f0842bdffa` |
| original.raw | `fb2fb4917c0119d58e12587e8d55f036d591ee38c4d4b9f35d85d4d538771b89` |
| Archive runner | `d2256b8e3d18cb205658fb4d2de46ab5eea445e3fb487e8d3c59d3812ea79870` |
| Compiler log | `16dffc10894e773a27dcbcef0e21a8ae89cd56f6a8ca415df3ba5c46d163e6bc` |
| Precursor | `2265574e2b30202c4a49dfb0af46e585a442583377a2d94f0e3dae46c344ec97` |
| disc0 | `2df366d804af84fbe9aa9b4716a1d7c535f2576a2345588023975d8bfe82d29e` |
| disc1 | `21cbd7319e0d17dcfcceba6905c3564d5e3890363b97742fd9b24be853ec8968` |
| path-fixed/summary.json | `a21803d9b0ce10b9d073799723d652808547a309f07d97261f50b24391813297` |
| path-fixed.log | `4fe4980bb87efbe9091fe56515e2e4794d9808170b3c9cf4f45d2f39edb4fcc7` |
| red-path.log | `05ce6c161efe39d609eb0b8fac938583bfbb34d0c00f478550af8c478593f1d8` |
| green-path.log | `72c5a46a2fa21e88c5d90cffa71c6dfe362db7cc2f2f494f2b265ff76ceab3d3` |
| path-source.log | `3e8ad9a6ad8f95cb79b48a66ec0b20205d0b5b489a7a8fdd36a8a8e7de9c45e7` |
| boot-ok.log | `56bd5d968b27c0c8513929bfc0daa07b2e381ff4bc67b94081cee2b94b8e1cc9` |
| wait.log | `5c45e3032c96b5a20f6f3a49e7d60f44c36c210224fdf4f405e0ffa2e2474a47` |
| path-independent.log | `21292873911aeea86020937d6d4754d0258458f8ff093dbfe3f9730f9f205fe8` |
| path-challenge.log | `f90b9d069df977a5747988b2fed1b50ec9d0fe98c4e85e5c5ac7c91f33f4250d` |
| path-verify.log | `4fe4980bb87efbe9091fe56515e2e4794d9808170b3c9cf4f45d2f39edb4fcc7` |

**Runner identity.** The regression used two same-named executables.
With a bare runner name the original CLI hashed the local file and
executed the PATH copy. The test failed with the PATH marker.
The CLI now resolves the runner once before hashing or execution
(verify.py:80). The same test produced the local marker and verified
the logged SHA-256. The corrected CLI repeated the four cases with
byte-identical traces and logs.

**Passed.** Eight list tests, eleven wait tests and ten boot tests with
`python3 -B -m unittest discover -s tools/<suite> -v`. The first boot
attempt lacked BOOT_TRACE. Setting it to the verified 2.1 precursor
resolved the setup error. Isolated-index `make source-check` accepted
2,159 entries and passed five tests. A separate calculation verified
the release crates, prepared sources, runner, scripts, inputs and all
raw and log hashes. The CLI rejected altered copies with the control
removed, a zeroed source digest, the first title's FAULT lines removed
or the second title's ASID changed. The untouched receipt passed again.

**Failed gates.** Neither target reaches active SP and VI or clean
execution. No unresolved diagnostic test failures. **Blocked** pending
independent evidence for a correction to the ordering. **Skipped**
built-in review per workflow. **NOT VERIFIED** full 317, proofs,
mutations, certification, pipeline and physical behavior.

**Next dependency.** Recheck the receipt with the final command in
the reproduction section. For 2.4 distinguish true vectors from
sequential Status writes in the archived exception monitor. Before
changing the core, compare the guest Count read and timer initialization
order with an independent authorized record. Preserve both failing
traces as controls.
