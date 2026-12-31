# Hardware documentation and compatibility intake

These records turn emulator release notes, compatibility entries, and N64brew documentation into test hypotheses. An upstream fix or a documented hypothesis identifies a stimulus and an expected observation to check. A physical capture or a fixture with traceable hardware expectations is required before changing a hardware oracle.

## Source revisions

| Source | Pinned evidence |
| --- | --- |
| ares v148 | Release notes and tag commit `0aafd85789215e84e1e43415c07d4c88461b7899`. [Release](https://ares-emu.net/news/ares-v148-released) · [Commit](https://github.com/ares-emulator/ares/commit/0aafd85789215e84e1e43415c07d4c88461b7899) |
| ares v147 | Release notes and tag commit `f533120df6506390635a99ad58495834a69036e0`. [Release](https://ares-emu.net/news/ares-v147-released) · [Commit](https://github.com/ares-emulator/ares/commit/f533120df6506390635a99ad58495834a69036e0) |
| ares v130 | Release notes and tag commit `86db200a2353de8d7cf9d926ec0f39a7604894f4`. [Release](https://ares-emu.net/news/ares-v130-released) · [Commit](https://github.com/ares-emulator/ares/commit/86db200a2353de8d7cf9d926ec0f39a7604894f4) |
| ares compatibility | Live pages consulted December 30, 2026. Their rows may change. Preserve the named version, title, region, and limitation along with any replay receipt. [Cartridge](https://ares-emu.net/compatibility/nintendo-nintendo-64) · [64DD](https://ares-emu.net/compatibility/nintendo-nintendo-64dd) |
| N64brew interfaces | Pinned MediaWiki revisions 5761, 5791, 5924, 5753, 5942, and 5635. [PI](https://n64brew.dev/w/index.php?oldid=5761) · [VI](https://n64brew.dev/w/index.php?oldid=5791) · [AI](https://n64brew.dev/w/index.php?oldid=5924) · [MI](https://n64brew.dev/w/index.php?oldid=5753) · [Joybus](https://n64brew.dev/w/index.php?oldid=5942) · [Controller Pak](https://n64brew.dev/w/index.php?oldid=5635) |

## Cases to stage

| ID and priority | Lead | Reproducer and acceptance |
| --- | --- | --- |
| SRC-01 P1 | EEPROM write-in-progress and response bytes. ares v148 adds timing and status handling. The Joybus documentation describes background write completion. RattleN64 currently copies the payload directly into backing storage in the command handler. [ares v148](https://ares-emu.net/news/ares-v148-released) · [Joybus](https://n64brew.dev/w/index.php?oldid=5942) · [Model handler](../../crates/pif/src/eeprom.rt) · [EEPROM write state](https://github.com/ares-emulator/ares/commit/48b8c8a3ffe8cef8943c2a6a1988d5cb1a3233a3) · [Timing adjustment](https://github.com/ares-emulator/ares/commit/b35a639e33f1feee9203ad8415ada58fd8f88350) | On channel 4, identify the device, write a distinct pattern, issue INFO and a competing WRITE at several bounded gaps, and read after busy clears. Preserve response bytes and timestamps for both 4 Kbit and 16 Kbit variants. Use separate device profiles with 4 Kbit alias and 16 Kbit disjoint-block controls. Check backup media before any physical write and use a scratch EEPROM or an authorized blank emulation profile. |
| SRC-02 P1 | VI interrupt behavior during blank scanout. The VI documentation describes IRQ suppression for TYPE 0. The existing issue inventory leaves the external report open as an oracle question. [VI](https://n64brew.dev/w/index.php?oldid=5791) · [Issue triage](emulator-issue-triage-wave2.md) | Hold VSYNC and VI_INTR constant while comparing active and blank TYPE, clear the interrupt before each arm, and record current half-line, MI pending and CPU Cause.IP2 over a bounded field. Preserve any change to the video stream by using independent cartridge telemetry. Existing `next_vi` passes the readback and blank/active checks it exercises. Run the explicit IRQ contrast before accepting an IRQ rule. |
| SRC-03 P1 | Field parity and VI_INTR low-bit behavior. ares v148 preserves SERRATE when video processing is disabled. N64brew distinguishes the parity of the total-half-line register from the SERRATE setting for interrupt matching. These are related leads with different controls. [ares v148](https://ares-emu.net/news/ares-v148-released) · [VI](https://n64brew.dev/w/index.php?oldid=5791) | First toggle the guest SERRATE bit with both observer variants and compare readback independently of output processing. Then sweep even/odd VI_V_TOTAL and even/odd VI_INTR using the same nonblank mode, recording interrupt half-line and field bit over several fields. Use the resulting exact field sequence as the regression oracle. |
| SRC-04 P1 | AI terminal sample and IRQ edge. ares v148 corrects audio artifacts at DMA end. N64brew documents the DMA queue and IRQ behavior. RattleN64 has existing descriptor and carryover observations. [ares v148](https://ares-emu.net/news/ares-v148-released) · [AI](https://n64brew.dev/w/index.php?oldid=5924) · [Carryover results](../../tests/hw_probes/aicarry.md) · [AI end fix](https://github.com/ares-emulator/ares/commit/ae41a4356732803a0ee72280a0a7edab431d1a79) | Feed distinct nonmusical diagnostic sample markers in one buffer, then in two chained buffers. Record AI_LEN, BUSY/FULL and MI.AI at startup, handoff and drain, and identify the terminal sample directly if a qualified audio capture is available. Keep the existing `next_ai` queue pass separate from the unverified terminal sample. |
| SRC-05 P1 | Controller accessory insertion and information latch. ares v147 changes accessory detection; N64brew describes access immediately after a Pak is inserted and before INFO. [ares v147](https://ares-emu.net/news/ares-v147-released) · [Joybus](https://n64brew.dev/w/index.php?oldid=5942) · [Accessory detection](https://github.com/ares-emulator/ares/commit/93073f2700a95396999b6a4e60d98a931759154b) | Issue PAK READ with a known absent Pak, attach a scratch Pak using a controlled fixture, repeat before and after INFO, and record the status byte, response length and data. Exercise a stable already-inserted control and run through SI DMA. The fresh `next_si` pass uses a controller with no Pak. |
| SRC-06 P1 | Joybus response-length and error flag clearing. ares v147 broadens nonstandard accessory lengths and changes RX flag handling. [ares v147](https://ares-emu.net/news/ares-v147-released) · [Length change](https://github.com/ares-emulator/ares/commit/eed44e00127909c8107d38e57c83f253cde5d6d0) · [RX flags](https://github.com/ares-emulator/ares/commit/810c508489bad93e45d6f207057f4f12ef1d5cec) | Send a short receive window, an oversized window prefilled with a sentinel, and then an ordinary valid packet using the same RAM. Verify each resulting flag and which buffer bytes were touched, with a no-device channel as a control. Pin console responses before updating parser behavior. |
| SRC-07 P2 | MI repeat enable and one-write consumption. ares v147 adds repeat-mode support. N64brew documents write repetition and mode consumption. [ares v147](https://ares-emu.net/news/ares-v147-released) · [MI](https://n64brew.dev/w/index.php?oldid=5753) · [MI repeat mode](https://github.com/ares-emulator/ares/commit/797c7987870748fcccfbe48a822d2a64b326e415) · [Byte and halfword writes](https://github.com/ares-emulator/ares/commit/f39ca5e3a77de73588e599469c9f7a090f40c06b) | The existing `next_repeat` pair already exercises repeat behavior. A follow-up should compare remaining uncached write widths and starts near an RDRAM row edge, with equal-size ordinary writes as controls. Verify complete before/after row bytes and that the following store is ordinary. Keep read-in-repeat experiments separate pending a recovery plan. |
| SRC-08 P2 | DP_START retargeting during active DMA. ares v130 notes a corresponding correction. RattleN64 already has redirect and retirement experiments. [ares v130](https://ares-emu.net/news/ares-v130-released) · [Existing redirect study](../../tests/hw_probes/dpredirect.md) | Submit two distinguishable command lists and write the second START while CURRENT remains inside the first. Include a post-retirement START control. Compare START, CURRENT, END, SyncFull and the command stream consumed. Keep this connected to the existing study instead of creating an independent duplicate issue. |
| SRC-09 P2 | RDP span test-mode access. ares v147 notes corrected read and write behavior. [ares v147](https://ares-emu.net/news/ares-v147-released) · [RDP span accesses](https://github.com/ares-emulator/ares/commit/d03915bde9caee10aa8c61d0286971f7e3e99218) | Start with a synthetic span-RAM read/write sequence with distinct initial and target words. Bound the test, preserve original mode and command state, and repeat with test mode disabled. A release note is enough to select the target, while the precise expected access and visibility need pinned hardware observations before promotion. |
| SRC-10 P2 | PI first-buffer partial writes near 128-byte and 2 KiB boundaries. N64brew describes a model of the interactions and cites Rasky's hardware fixture. [PI](https://n64brew.dev/w/index.php?oldid=5761) · [PI timing evidence](pi-dma-buffer-timing.md) | Existing `next_pi` and the pinned Rasky suite cover related data and timing. Extend the fixture by varying destination low three bits, requested length near the boundary, and cartridge page phase independently. Use untouched-byte sentinels plus post-transfer PI address readback. Separate data mismatches from service latency. |
| SRC-11 P2 | VR4300 reverse-endian access modes. ares v148 expands support. RattleN64 has existing reverse-endian address handling under COP0 conditions. [ares v148](https://ares-emu.net/news/ares-v148-released) · [Model memory path](../../crates/n64/src/mem.rt) · [Reverse-endian implementation](https://github.com/ares-emulator/ares/commit/c42bb2626d1185dcc3ca4e51fc5f121b6c320e58) | Start with a known byte sequence, compare byte/halfword/word lanes in a user-mode RE window and a kernel-mode control, then cover aligned and merge access paths separately. Verify register results, fault addresses for alignment errors, and before/after bytes using a signed hardware fixture or physical probe. |
| SRC-12 P3 | Third-party Controller Pak bank selection. N64brew describes vendor bank selection and notes uncertainty for nonexistent banks. [Controller Pak](https://n64brew.dev/w/index.php?oldid=5635) | Use a banked accessory with confirmed capacity. Write distinct patterns into the same offset in two valid banks, switch back, and read both. Include a stock Pak hardware control. Reserve the behavior of nonexistent selections for a separate measurement rather than inferring aliasing. |
| SRC-13 P3 | 64DD game and accessory checkpoints. The indexed compatibility matrix lists F-Zero X Expansion Kit as completable in v148 and records an accessory limitation for Mario Artist Communication Kit under v130. [64DD compatibility](https://ares-emu.net/compatibility/nintendo-nintendo-64dd) | Use authorized local cartridge and disk images with recorded digests, matching region and media state. First verify the guest-observable insertion/seek/read sequence, then a F-Zero expansion menu and one disk-backed operation. Track accessory support separately. A completable label is descriptive evidence from ares and does not establish a RattleN64 result. |

## Baseline replay

The release notes and wiki had no standalone ROMs for these exact new cases. Six existing probe groups were replayed as adjacent baselines in both default and pipeline modes. The runner SHA-256 was `d7d2b7a2d8003cfea704cd63da7b48f54fbc0dfb783e9ab3851c07afb7b7b89e` from the verified PI MMIO follow-up. Both modes matched the recorded expected answers. [PI replay receipt](emulator-issues-replay.json) · [Probe catalog](../../tests/hw_probes/README.md)

| Group | Default | Pipeline |
| --- | ---: | ---: |
| `next_vi` | 28/28 | 28/28 |
| `next_ai` | 11/11 | 11/11 |
| `next_si` | 61/61 | 61/61 |
| `next_pi` | 37/37 | 37/37 |
| `next_repeat` | 121/121 | 121/121 |
| `next_silicon2` | 72/72 | 72/72 |
| **Total assertions per mode** | **330/330** | **330/330** |

Rebuild the project runner and regression images, then run this targeted subset. The runner verifies its image controls and verdicts. Keep mode-specific raw logs and the runner hash when reproducing the baseline.

```sh
set -e
(cd tools/nemu64_runner && cargo-rattle build --release)
make regression-images
runner=tools/nemu64_runner/target/release/nemu64_runner
for group in next_vi next_ai next_si next_pi next_repeat next_silicon2; do
  python3 -B tests/hw_probes/run.py --runner "$runner" --group "$group"
  python3 -B tests/hw_probes/run.py --runner "$runner" --group "$group" --pipeline
done
```

Stage SRC-01 through SRC-06 first as directed captures with paired controls. SRC-07, SRC-08 and SRC-10 extend existing probes. SRC-09, SRC-11, SRC-12, and SRC-13 expand the scope and should carry their own prerequisites and measurements. Keep the release/source revision, exact input, expected source, runner hash, mode, and completion state for each case. A compatibility label, matching adjacent replay, or missing hardware fixture does not count as an exact test pass.

## SaveTest-N64 cartridge diagnostic

The separate Unlicense homebrew [SaveTest-N64](https://github.com/meeq/SaveTest-N64/tree/74235925e30d21f89e68151f554bdb577cdbcf37) provides a useful starting point for SRC-01. Its EEPROM check identifies the device. Its SRAM probes write and compare scratch patterns, so this campaign ran it exclusively in fresh emulator processes with ephemeral save backing. A new command-level timing case is still required for EEPROM write-in-progress behavior.

Stage the pinned public diagnostic ROM outside the repository and run each emulator configuration independently. The diagnostic's IS-Viewer table is the result. Reaching the step budget alone does not establish that the test completed.

```sh
set -eu
stage=$(mktemp -d)
rev=74235925e30d21f89e68151f554bdb577cdbcf37
curl -fsSLo "$stage/savetest.z64" \
  "https://raw.githubusercontent.com/meeq/SaveTest-N64/$rev/savetest.z64"
printf '%s  %s\n' c09cb939ef802f788aaba0d09d3a8937e4989a9c9a165574d56f379c060c601a \
  "$stage/savetest.z64" | sha256sum -c -
(cd tools/nemu64_runner && cargo-rattle build --release)
runner=tools/nemu64_runner/target/release/nemu64_runner
for mode in default pipeline; do
  for capacity in 4 16; do
    args=()
    if [[ $mode == pipeline ]]; then args+=(--pipeline); fi
    if [[ $capacity == 16 ]]; then args+=(--eeprom-16k); fi
    log="$stage/$mode-$capacity.log"
    "$runner" "$stage/savetest.z64" 50000000 "${args[@]}" > "$log"
    expected16=NO
    if [[ "$capacity" == 16 ]]; then expected16=YES; fi
    test "$(grep -Ec '^EEPROM 4KBIT +[|] +YES$' "$log")" -eq 1
    test "$(grep -Ec "^EEPROM 16KBIT +[|] +${expected16}$" "$log")" -eq 1
    test "$(grep -Ec '^SRAM 256KBIT +[|] +YES$' "$log")" -eq 1
    test "$(grep -Ec '^(FlashRAM 1MBIT|SRAM (768KBIT|1MBIT) +\((Banked|Contiguous)\)) +[|] +NO$' "$log")" -eq 5
    sed -n '/Cartridge Save Type/,+9p' "$log"
  done
done
```

All four runs produced the full table with the same runner SHA-256 listed above. The guest reports 4 Kbit compatibility under either EEPROM configuration by design. The 16 Kbit result changes with the explicit option. All four runs report 256 Kbit SRAM and no FlashRAM, extended banked SRAM, or extended contiguous SRAM. This diagnostic identifies the storage visible to the guest. It does not verify save persistence or every operation on any of these storage types.

| Mode | Configured EEPROM | Reported 4 Kbit | Reported 16 Kbit | Raw stdout SHA-256 |
| --- | ---: | --- | --- | --- |
| Default | 4 Kbit | YES | NO | `13fd131c7fd790f2ad5a77bb09450b8d9a610bfa6a94d8eb6074b98e85571a1b` |
| Default | 16 Kbit | YES | YES | `c102ea125107f048ce0375837b1adf1363609efd5041e2fbe29b6997ed9748b3` |
| Pipeline | 4 Kbit | YES | NO | `7e01868b4db907035433e7918d90f62b2d233dd24237d2fb726ad55165731d21` |
| Pipeline | 16 Kbit | YES | YES | `55c1a17e13bc46117122a6a8fe7f4c723c35cd4294531277ec31e2ec41ebb645` |

## SRC-01 command timing reproducer

The directed EEPROM ROM captured the busy-state discrepancy in both execution modes and both capacities. It also verified the expected block alias behavior. Hardware qualification remains open. [Reproducer and repair acceptance](../../tests/hw_probes/eeprom.md) · [Emulator replay](eeprom-timing-replay.json)
