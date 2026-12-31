---
title: "Trace the first DK64 instruction"
ticket: 1
interactive: false
review: "none"
status: built
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# First RSP issue on the two CIC-6105 images

**Diagnostic built. DK64 recovery failed. C1 remains open.** Both images fetch
the same nonzero word. The [Wave 8 inference](../../../../../docs/validation/wave8-discriminators.md)
from a small zero window is superseded. This run compared software only.
It gives no independent evidence of what silicon should have executed.

## Reduced witness

At steps 5, 12, 13 and 15, the CPU wrote four words at IMEM offsets 0–12.
The live RSP view remained stale while halted. At step 5,386 CPU PC 0xA4000550
wrote SP_STATUS 0xAD. At unhalt and before first dispatch, each full 4096-byte
view had 12 nonzero bytes. Both titles and both views had SHA-256
`cf0a55ab6b1fec4a852fa66cc35de8f6921b5596f23d731f210cef3aba6dcf12`.
The RSP fetched **0x7C1C97C0 at PC 0**. The opcode 0x1F takes the default
dispatch arm in `crates/rsp/src/lib.rt`. The earlier sample starts at 0x120.

* The first unequal recorded event is the CPU edge after step 5,602.
  DK64 goes from 0x80000150 to 0x80000160. Banjo falls through to
  0x80000154. The RSP issued zero at 0x360 on both. This is a control-flow
  difference between images, with no attribution to a hardware defect.
* The RSP retirement records agree through step 7,217,976. SHA-256 over
  their shared tag-1 bytes is `fa83f9fb231604c765618c7624a8ed901c1451074aba80f458c24587458572e8`.
  All 1024 PC slots occurred. At 7,217,977 Banjo halts at 0x8BC and DK64
  retires zero there. DK64 halts at 7,234,786. Both banks at each halt hash
  to `17a5d231858e7b13f074fda1351017f59d947af56824ae5ac79250db26db7514`.
* Each CPU wrote 1,030 IMEM words. The final 1,024 writes began **after**
  halt at 7,237,905 and 7,221,096 respectively. On arrival at 0x80000400
  (7,240,978 and 7,224,169) the RSP retained its halt digest. The bus digest
  was `37ec3dc03bb353782f5eccda7030fc61b3bfa8610a912dea160e4f52f681c773`.
* Neither title retired any RSP MTC0 or submitted SP_WR_LEN 0xFE817000
  during 20M steps. The first missing producer in the proposed chain is the
  register write itself. The physical cookie stayed zero throughout. DK64
  read zero at 0x800009E8 and 0x80000A00 on steps 7,256,997 and 7,257,003.
  Its last nine PCs alternate between 0x80000A08 and 0x80000A04.
  Banjo also read zero at 0x8001DE88 on step 12,738,057. Further evidence
  must establish how the initial program is formed and how the reads are used.

## Verification & AC Proof

Paths under `tools/boot_trace/` unless qualified. Run the [build and replay commands](../../../../../tools/boot_trace/README.md#local-replay).

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E02-REQ-01 | prepare.py:17, observe.rt:14 | receipt.py --run, synthetic DMA | 1,042 DK64 and 1,045 Banjo snapshots. 4,096 bytes per bank at writes, MMIO including PI DMA, unhalt and first fetch. Synthetic SP DMA exercised both directions. |
| E02-REQ-02 | boot_records.py:41, test_boot_trace.py:89 | Synthetic MTC0 and NOP pair, C1 replay | 7,229,400 and 7,212,591 retirements, 28,239 and 28,175 nonzero. Positive control requests 0xFE817000, reads back 0xFE800FF8 and writes 0xAD170014. Replacing one instruction with NOP removes both request and cookie. |
| E02-REQ-03 | boot_records.py:128, receipt.py:125 | Full C1 pair and repeat | Byte-identical traces and logs. See first divergence and outcomes. |
| OKR-2 | receipt.py:125 | 1B steps per title | Failed recovery. Only Banjo active and clean. 315 other cases unrun. |
| INV-1 | prepare.py:60 | Local replay and pin comparison | Only sources sent to the approved isolated builder. Main index and sibling pins unchanged. No device access. |
| INV-2 | prepare.py:60 | git diff -- crates, tree_digest | Release crates unchanged. Disposable observer has no verification claim. |
| INV-3 | receipt.py:41 | 317 unique manifest IDs and pinned classifier check | Two distinct default software cases only. Isolated classify_game agreed with both classifications. |
| INV-4 | receipt.py:157 | Recompute hashes and replace source SHA-256 in a disposable summary | Valid receipt accepted. Stale source rejected with exit 1. |
| INV-5 | receipt.py:193 | Remove DK64 row from a disposable summary | Exit 1. Original retained. The gate stays open. |

## Matched controls and outcomes

Synthetic 8 MiB IPL3 via `PowerOn::ipl3_8mb_for_rom`, default mode, NTSC,
seed 0x91, 4 kbit EEPROM, controller mask 1. Both 20M neutral traces match
the same prefixes in the full runs. DK64 ended that window with 0 VIs and
1 SP task. Banjo reached 24 and 1. Both full runs reached 1B cycles before
10,000 VIs. The counts use the historical EXL classifier, including stale
causes. These are not verified interrupt counts.

| Image | PC | VI | SP | DP sync | Commands | Polls / polls with supplied input | Unique frame CRCs | Legacy Exc0 | Stall flag | Active / clean / strict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| DK64 | 80000A08 | 0 | 1 | 0 | 0 | 0 / 0 | 0 | 0 | false | no / no / no |
| Banjo-Tooie | 800136A4 | 3160 | 3017 | 977 | 1201360 | 671 / 0 | 4 | 73185 | false | yes / yes / yes |

DK64 supplied 96,410 VI-indexed records and consumed none. Banjo used the
empty pad stream. No playback credit. Banjo sampled CRCs 06561635, A940A4B3,
E6CD688B and FE22E3F4. The stall flag alone missed DK64's zero-VI loop.

### Review corrections

The archived Wave 4 runner `src/main.rt:72–81` reports `dp_sync_count`
as `rdp_cmds`. The original executable named by the pinned 317-case script
reported one for the synthetic SetFillColor plus SyncFull pair. The new
runner independently recorded one full sync and two executed commands.
The C1 predicates continue to use syncs. The raw command column comes
from `rdp.commands_executed`.

Before repair the checker accepted a missing final BREAK, nonneutral
short-run counts and duplicate or impossible frame samples. It now checks
the same-step CPU halt request before allowing an omitted RSP issue,
requires complete retirement for an ongoing task, verifies the neutral
control, and checks periodic and final frame timestamps. The old runner
failed the new two-counter check. All corrected controls passed.

## Provenance

2026-12-31 UTC. First matched run 12:42:18–12:45:16, repeat 12:43:28–12:46:39.
Python 3.12.3, cargo rattle 0.1.0-preview.3+5e4eded2ac55, release build.
The [commands and private file format](../../../../../tools/boot_trace/README.md)
use the pinned manifest and classifier hashes in `receipt.py:16`.
SHA-256 values below identify local artifacts. The source diff uses
`git diff --cached --binary --full-index` for tool and validation paths only.
The complete candidate contains 2,125 files at Git tree
`26bff1643d97c27c861a2ea77615d55a99976dca`, excluding this result.
Feed each sorted Git path, a NUL byte and the binary SHA-256 of its file
to SHA-256. The prepared digest applies the same algorithm to build inputs.

```sh
python3 -B tools/boot_trace/prepare.py "$WORK/build"
(cd "$WORK/build/tools/boot_trace" && cargo-rattle build --release)
export BOOT_TRACE="$WORK/build/tools/boot_trace/target/release/boot_trace"
python3 -B -m unittest discover -s tools/boot_trace -v
python3 -B tools/boot_trace/receipt.py "$BOOT_TRACE" "$WORK/build" "$FLEET" "$ROMS" "$WORK/pair" --run
PYTHONPATH=tools/boot_trace python3 -B -c 'from test_boot_trace import fixture; import sys; sys.stdout.buffer.write(fixture(True))' > "$WORK/synthetic"
"$FLEET/../tas_full_playthrough/bin/rattlen64-tas-runner" --rom "$WORK/synthetic" --inputs "$FLEET/empty.pad" --max-cycles 20000 --max-vis 10000 --log "$WORK/original.log"
```

| Artifact | SHA-256 |
|---|---|
| Main index listing, git ls-files --stage | aaa98f2f2b71b6822c133f44880c9993d4bc98558e5da1ee831bf29b295a9d5a |
| Full candidate | 0b502307d4533d798cbe84d2980eba86e07c91e08bdd77bc8d00e035716ed925 |
| Original TAS executable | c6e546f5aecb0de5dc90619d3a17666fa3fa929b2d0afbe8126cb74d849b412a |
| Archived Wave 4 runner source | e398bcad91e7dc374abe4ca1b87ed84cd919c760a9646956030781f9e9b3cd8e |
| Synthetic two-command input | 5012385ed817ef1b0b170c76cd1f4655869851b78f6f9b6789505c61c4ebd810 |
| Original runner control log | 915440842de819b944073e9f04df2c0f79e4d2d6c1e6b35d13aeeaf4b26c9935 |
| Release crates | 1c08085853e1add7e1e6c35656b979d41cf30932fa3458acdc1b1c6ea5c6e989 |
| Source diff | ea8fcb14acb49285ffe308a79ee849c8d46842acca13dfdc834492ef1bb1dda3 |
| Prepared build inputs | f291e8184080cc9af4a3b2753134b443070f88d226146af9a74828ba5a4cbadd |
| Trace binary | 2265574e2b30202c4a49dfb0af46e585a442583377a2d94f0e3dae46c344ec97 |
| Sanitized build log | f5ed73cf5b5dbb01b791a7a80458363006a6fe89846adfb4dbb8ad66c5e75aa2 |
| Summary | 10509d3b6b7f74862eb2abd0d30a1389040b8c7072e2763aa34bea2c2347ccd3 |
| DK64 ROM | b6347d9f1f75d38a88d829b4f80b1acf0d93344170a5fbe9546c484dae416ce3 |
| DK64 pad | 289046854f50caafbef61d56481934e708900e47b6395cc11bcd5d4f8b5083c7 |
| DK64 raw trace | 46ba9ad4759d8f3ddec4ba7a09262608763aad850f004b97d85b6f36ffc29b36 |
| DK64 neutral log | 7289d6d48d73e53b9f14344eee1a10376923b5c317e2b55f0230722862e78d92 |
| DK64 full log | abba172cd21242fd5f54000488417ecd145664a0c274a7b5d4384e40b137b163 |
| Banjo ROM | 9ec37fba6890362eba86fb855697a9cff1519275531b172083a1a6a045483583 |
| Banjo pad and neutral control | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| Banjo raw trace | 11d2db473531f06cd9ad7c110583ed75bf7c926bbc3e436a14ed60e9a2edc674 |
| Banjo neutral log | 6a9aa6c9fa1c385ca674b54a9f42018a091b1c56fe8fe345aa4ae8142db95598 |
| Banjo full log | a43628aa6b5082e6717fa684d7d1cc40664bb681360c72dca61d73b8c63b3b0d |

**Checks.** Ten diagnostic tests passed. `make runner-tests` passed 914 tests
before the local cargo-rattle invocation failed (make exit 2). A separate
approved build of the unchanged rom_runner (SHA-256
`5a7a18f5203d68f91540ab76e1e822282fd39a59024beb42738bceb45962a4ec`)
passed 13/13 in `ROM_RUNNER="$RUNNER" python3 -B tools/rom_runner/test_capture.py`.
Isolated-index `make source-check` passed with zero rejected and 5/5 tests.
Full workspace proof, regression and certification
suites NOT VERIFIED. No recovery or hardware conclusion.

**Next command.** Recheck with
`python3 -B tools/boot_trace/receipt.py "$BOOT_TRACE" "$WORK/build" "$FLEET" "$ROMS" "$WORK/pair"`.
Compare the first three write sources with an independent authorized record
of the pre-IPL3 handoff before changing the model. For the next commercial
story, add PI completion and wait events to the disposable observer.
