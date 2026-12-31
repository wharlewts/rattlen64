# FlashRAM regression panel

Read the [frozen protocol](protocol.md) before replay. This Linux and
Python 3.11+ diagnostic starts an **existing, unproved** experimental
runner. It never builds or modifies the verified console. The controls,
raw logs and command arguments contain private paths or guest data.
Keep them outside the repository.

Use the [capacity review](../capacity_review/README.md) emulator root.
The private tree must contain inputs317.json, capacity-private/plan.json,
C1full, C1repeat and the existing flash-private directory with build2,
mx2.log and rom_runner.mx2. Choose a fresh output directory under a private
scratch parent. Preserve unsuccessful attempts separately. The commands
below print the declaration and final receipt SHA-256 hashes. Retain each
independently before passing it to the next step.

```sh
umask 077
python3 -B -m unittest discover -s tools/flash_panel
python3 -B -m tools.flash_panel declare "$EMULATORS" "$PRIVATE" "$OUT"
python3 -B -m tools.flash_panel launch "$EMULATORS" "$PRIVATE" "$OUT" --freeze "$FREEZE"
python3 -B -m tools.flash_panel verify "$EMULATORS" "$PRIVATE" "$OUT" --freeze "$FREEZE" --receipt "$RECEIPT"
```

Only launch executes the emulator. The declaration binds absolute argument
lists, input identities, source tree and tool hashes, build log and binary,
protocol, plans and available control matches. It is specific to the local
paths and UTC time. Verification independently projects and parses each
raw log, checks recorded arguments and hashes, reruns control comparisons,
and rebuilds the private receipt. A matching receipt checks consistency.
It cannot prove the compiler produced this executable or establish that a
recorded command actually ran. The runner records CPU accesses and the first
two words of DMA destinations. A first difference refers only to these
observations. Device timing and persistence remain outside the experiment.

## Observations on 2026-12-31 UTC

An initial declaration failed JSON round-trip before launch. The second
attempt stopped while reading historical fields after the WWF short pair.
Both attempts remain separate. Regression tests now exercise both failures.
The completed panel froze at 16:21:43 UTC. The synthetic control started
at 16:21:53 and the last runner finished at 16:27:33. The ordinary repeat
supplied all four control logs. The primary sweep supplied both short logs
and the long Command & Conquer log at declaration.

Neither game reached a save transaction by 20M cycles. Both pairs had
identical short C1 projections. In WWF the first identical D2 command at
cycle 53,144,927 preceded a word read at 53,145,145 from 0x08000000.
SRAM returned FFFFFFFF and Flash returned 008C008C. After E1 the first
eight-byte transfer at 53,146,489 returned all ones or 11118001 00C2001E
respectively. Flash reached its first graphics command at 104,011,052
and first sync at 104,029,791. The ordinary run reached neither.
The prior clean WWF record had 4,171 SP tasks and 1,240 syncs.
Flash did not reproduce those counts.

Command & Conquer also had exactly one matching save transaction before
the same differing read at 26,050,476. Both long traces matched the prior
[experiment receipt](../save_experiment/receipt.json) byte hashes.

| 1B run | VI | SP tasks | Commands | Syncs | Distinct CRCs | CRC changes | Polls | P1 reads | Exception zero |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| WWF SRAM | 3181 | 2904 | 0 | 0 | 1 | 0 | 3 | 1 | 133997 |
| WWF Flash | 3181 | 4281 | 1108983 | 1341 | 23 | 23 | 2687 | 1343 | 173007 |
| C&C SRAM | 3180 | 2199 | 0 | 0 | 2 | 1 | 6 | 2 | 32358 |
| C&C Flash | 3180 | 5020 | 4167419 | 2820 | 11 | 11 | 3075 | 3071 | 98062 |

All four runs reached active SP+VI and had zero stall markers. Both
ordinary runs met the late-stall classifier condition of zero syncs.
Both Flash runs met the clean and strict activity thresholds in isolation.
Exception-zero counts rose in both. Empty streams supplied zero samples.
This supports sensitivity to the save interface. It cannot identify
WWF's actual chip, prove correct graphics or show which individual
device behavior enabled progress. No result changes the library score.

The declaration SHA-256 is
`091d1c661b9a60c6a45cc45971a3aebebdea117703531948977616cabc669da0`.
The private receipt SHA-256 is
`a867b7c8889134e595caba6cc34dd140dd000da3eda41030fcec70bd07d094f5`.
The frozen candidate source SHA-256 is
`18ad5058088fff9ce71dafd06da44f2c3e47d119be9c827cfc16cb214cf29169`.
The executable SHA-256 is
`6bb2e5654bbba3b9aab06e6b20d4b97175e1807602e82e3fda18014c458b6139`.
The WWF ROM SHA-256 is
`fc561fce443010b114cc8ea41226772b7b2a2d33055be163fad91ac9c3b096cb`.
The Command & Conquer ROM SHA-256 is
`cd9113ba6ca54912c08378eef084e1bbb47f0609a8543702e1c07f89d053f908`.
Both pad streams have SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.

## Repeat with stricter checks

The repeat froze on 2026-12-31 at 16:33:55 UTC. It also pins the two
clean-room imports and checks run intervals against the declaration,
synthetic control and preceding pairs. It rejects incomplete eight-byte
DMA witnesses, including transfers shortened by destination misalignment.
Both first differences were CPU reads.

The synthetic run began at 16:34:06 UTC. The last arm finished at 16:39:33.
All eight raw hashes, projections, trace summaries, first differences and
telemetry records matched the preceding panel. At 16:40:45 UTC a recheck
included the newly available primary WWF billion-cycle receipt. All eight
ordinary comparisons matched, including both long WWF controls with SHA-256
`03582bf06750a2160cce2b5d48677dc25363169f5208d268ecaa2f0457280d10`.

The repeat declaration SHA-256 is
`8c66b26dc4cf9dc58263980150d87ccc561312597bcee474dcdbe7f0a0d65d37`.
The repeat receipt SHA-256 is
`dbf7a06eb8023f4114e72e0e213b0dfa11497fafb34b11684faf63ae3946294b`.
Use this version of the tools to verify the repeat. The original
declaration binds the earlier tool hashes.
