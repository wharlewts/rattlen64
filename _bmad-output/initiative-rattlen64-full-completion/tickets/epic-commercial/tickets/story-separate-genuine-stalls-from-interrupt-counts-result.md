---
title: "Separate genuine stalls from interrupt counts"
ticket: 4
status: built
interactive: false
review: "none"
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# Separate genuine stalls from interrupt counts

**The commercial gate remains open.** This default-mode software panel
covers 42 titles. It includes all 31 historical failures, nine recoveries,
Super Mario 64 and Command & Conquer. The last title regressed.
A smaller interrupt count cannot promote a legacy failure.

## Verification & AC Proof

Use the [commands and field definitions](../../../../../tools/rom_runner/C1.md).
References in this table are relative to tools/rom_runner.

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E02-REQ-10 | stalls.py:84,96 | stalls --run, earlier control replay | The case tables retain the first stall or unresolved symptom. The PI comparison bounds the extra regression. |
| E02-REQ-11 | src/c1.rt:36, c1.py:24 | test_c1.py:32,41,108,135 | A Status write sets EXL without a vector. Confirmed count stays zero. Enabled IP0 and PI each vector once. Masked PI does not. |
| E02-REQ-12 | stalls.py:42,72 | Full subset and historical join | Four inactive, ten late and 17 IRQ labels retained with original input and log identities. |
| OKR-2 | stalls.py:72 | 42 matched pairs | Active, clean, strict, polls and sampled frames separately recorded. Library verdict NOT VERIFIED here. |
| INV-1 | stalls.py:49 | Before and after index listing | Local software only. No hardware or sibling edits. Parent owns integration pin checks. |
| INV-2 | src/c1.rt:71 | Isolated source-check | Release core unchanged. No assumption, proof or cache change. |
| INV-3 | checkpoint.py:9 | Fixed cases and prefix comparison | No missing controls. Reject falling counters with zero VIs and conflicting same-cycle endpoints. |
| INV-4 | stalls.py:31,108 | Digest recomputation and altered receipt | Changed source hash rejected. |
| INV-5 | test_stalls.py:36 | Disposable receipt removal | Missing control rejected. Intact receipt accepted. |

## Reading the cases

The headings preserve the prior classification. All 31 failure labels
repeat. For every title the private subset.json joins the previous log
hash, ROM, pad, configuration, both raw hashes, every window, confirmed
source counts, first transitions, first command and first sync.
The first 40 cases use [Wave 4](../../../../../docs/validation/wave4-commercial.csv)
and [Wave 5](../../../../../docs/validation/wave5-commercial.csv) log
identities. The inventory supplies the two other control inputs.

An inactive case fails at least one SP or VI threshold. The
[DK64 trace](../../../../../tools/boot_trace/README.md) finds the missing
cookie on a clean control too. Its causal role remains unresolved. Both
[BattleTanx list traces](../../../../../tools/list_trace/README.md) reach
a null link after the startup clear. The missing initialization remains
unexplained. [Namco](../../../../../tools/wait_trace/README.md) resumes
after the timer. SI and later PI activity disprove a permanent initial
wait. Its absent SP submission remains unresolved.

A repeat stamp records the first 300 successive PC and origin matches.
These witnesses stop making graphics progress despite continuing VI
interrupts. Other late labels have active SP but no actual command.
The observation cannot distinguish missing guest work from a device
failure without a matched earlier producer trace. A still image alone
does not trigger the stall test.

For the IRQ group, the threshold VI is the first sampled window above
one million legacy entries. Source columns count simultaneous enabled
lines independently. SI and AI clears are sampled falling edges.
Balanced edges do not prove that interrupt cadence is correct. Continued
syncs show progress at the sampling resolution. Where syncs stop, the
reported cycle is an inclusive upper bound on the last sync. Neither
pattern determines the missing hardware cause.

Passes include empty or identification requests. P1 counts complete
channel-zero button replies. Samples count distinct supplied VI indices
with such replies. CRCs count distinct nonzero framebuffer samples and
changes count transitions between successive nonzero samples.

The panel has 38 active, 10 clean and 25 strict outcomes. Of 12 input
streams, nine supplied at least one distinct VI sample in a successful
P1 reply. Chameleon Twist and Indiana Jones had 39 and six Joybus passes
but no P1 replies. DK64 had no passes. These three runs cannot establish
input playback. The other 30 titles use neutral attract input.

The 17 historical IRQ cases produced 43,526,246 legacy transitions and
3,243,129 confirmed interrupts. In each first rejected transition the
CPU continued at PC + 4 with no enabled source. Only Nightmare Creatures
exceeded one million confirmed entries. It had 1,162,968 SI assertions,
the same number of clears, and 1,162,965 controller replies. Repeated
SI activity explains much of that count. Its missing graphics submission
remains unresolved. All six MI edge pairs balanced in each IRQ case.
Eleven cases still produced syncs in an interval ending after cycle
980,000,000. Four stopped earlier and two never issued an RDP command.

Ruling: Retain the archived DP sync count for classification - the
historical field named rdp_cmds counted syncs - substituting executed
commands could change labels and conceal the regression. Record both.

### Boot/CIC Blocker · 4 historical labels

| Case | VI / SP | Syncs / commands | Passes / P1 / samples | Legacy / confirmed | CRCs / changes | Current witness |
|---|---:|---:|---:|---:|---:|---|
| battletanx_global_assault_usa | 0 / 0 | 0 / 0 | 0 / 0 / 0 | 21 / 4 | 0 / 0 | Null link at timer insertion |
| battletanx_usa | 0 / 0 | 0 / 0 | 0 / 0 / 0 | 19 / 3 | 0 / 0 | Null link at timer insertion |
| donkey_kong_64 | 0 / 1 | 0 / 0 | 0 / 0 / 0 | 0 / 0 | 0 / 0 | No VI after IPL3 |
| namco_museum_64_usa | 3181 / 0 | 0 / 0 | 4747 / 3554 / 0 | 32076 / 12447 | 2 / 1 | No SP after timer wake |

### Active w/ Late Stall · 10 historical labels

| Case | VI / SP | Syncs / commands | Passes / P1 / samples | Legacy / confirmed | CRCs / changes | Current witness |
|---|---:|---:|---:|---:|---:|---|
| chameleon_twist | 3180 / 15 | 0 / 0 | 39 / 0 / 0 | 6918 / 3326 | 1 / 0 | 300 repeats at 129,367,911 |
| donald_duck_goin_quackers_usa_en_fr_de_es_it | 3153 / 6013 | 0 / 0 | 69698 / 34845 / 0 | 385390 / 152533 | 4 / 3 | No command by horizon |
| donald_duck_quack_attack_europe_en_fr_de_es_it | 3152 / 7200 | 0 / 0 | 67922 / 33957 / 0 | 377817 / 149544 | 4 / 3 | No command by horizon |
| fifa_soccer_64_usa_en_fr_de | 3156 / 4 | 4 / 70 | 3156 / 3072 / 0 | 39542 / 8507 | 1 / 0 | 300 repeats at 118,431,111 |
| jet_force_gemini | 3177 / 1049 | 492 / 173667 | 506 / 498 / 494 | 31930 / 9179 | 3 / 2 | 300 repeats at 450,597,351 |
| mickey_s_speedway_usa_usa | 3177 / 454 | 139 / 183611 | 391 / 146 / 0 | 23858 / 7608 | 2 / 2 | 300 repeats at 344,666,631 |
| rat_attack_usa_en_fr_de_es_it_nl | 3169 / 3140 | 0 / 0 | 7 / 5 / 0 | 85443 / 9444 | 1 / 0 | No command by horizon |
| rayman_2_the_great_escape_usa_en_fr_de_es_it | 3153 / 6229 | 0 / 0 | 80027 / 40010 / 0 | 444120 / 175051 | 2 / 1 | No command by horizon |
| resident_evil_2 | 3072 / 3278 | 2422 / 366128 | 1444 / 1441 / 1441 | 42627 / 9439 | 13 / 15 | 300 repeats at 587,409,408 |
| yoshi_s_story | 3174 / 495 | 248 / 14822 | 524 / 251 / 248 | 22977 / 5084 | 3 / 3 | 300 repeats at 196,551,111 |

### IRQ Storm · 17 historical labels

| Case | VI / SP | Syncs / commands | Passes / P1 / samples | Legacy / confirmed | CRCs / changes | Current witness |
|---|---:|---:|---:|---:|---:|---|
| 1080_snowboarding_japan_usa_en_ja | 3167 / 5977 | 676 / 944400 | 1707 / 1559 / 0 | 2636799 / 27743 | 45 / 44 | Syncs in late window |
| body_harvest_usa | 3177 / 3173 | 2 / 52 | 472141 / 471915 / 0 | 1919789 / 481510 | 1 / 0 | Last sync by 25,937,031 |
| doom_64 | 3181 / 2942 | 812 / 2076783 | 820 / 813 / 813 | 3022455 / 10931 | 24 / 28 | Syncs in late window |
| gt64_championship_edition_usa | 3180 / 3176 | 0 / 0 | 782568 / 782567 / 0 | 1604478 / 791076 | 1 / 0 | No command by horizon |
| indiana_jones_and_the_infernal_machine | 3182 / 3194 | 16 / 304 | 6 / 0 / 0 | 5203849 / 12465 | 1 / 0 | Last sync by 24,374,631 |
| lode_runner_3_d_usa | 3179 / 5086 | 2925 / 2316667 | 3001 / 2982 / 0 | 4040883 / 14787 | 4 / 3 | Syncs in late window |
| nascar_2000_usa | 3181 / 872 | 69 / 55809 | 604752 / 604748 / 0 | 1233599 / 609709 | 9 / 9 | Last sync by 212,170,625 |
| nfl_blitz_2000_usa | 3182 / 4131 | 1128 / 1306737 | 3009 / 3007 / 0 | 1517223 / 13105 | 26 / 25 | Syncs in late window |
| nfl_blitz_2001_usa | 3181 / 4183 | 1059 / 1523154 | 2946 / 2944 / 0 | 1450512 / 13046 | 29 / 28 | Syncs in late window |
| nfl_blitz_special_edition_usa | 3181 / 4167 | 1059 / 1520719 | 2949 / 2947 / 0 | 1450048 / 13038 | 29 / 28 | Syncs in late window |
| nfl_blitz_usa | 3182 / 5828 | 995 / 1957420 | 2973 / 2970 / 0 | 1401829 / 15931 | 43 / 42 | Syncs in late window |
| nhl_99_usa | 3098 / 7048 | 4081 / 1669474 | 3099 / 3096 / 0 | 1844226 / 18807 | 3 / 2 | Syncs in late window |
| nightmare_creatures_usa | 3180 / 3178 | 0 / 0 | 1162966 / 1162965 / 0 | 2353220 / 1170245 | 1 / 0 | No command by horizon |
| quake_64_usa | 3181 / 3124 | 1499 / 888080 | 791 / 784 / 0 | 4361983 / 9906 | 1 / 0 | Syncs in late window |
| quake_ii_usa | 3143 / 3489 | 1681 / 2136420 | 771 / 764 / 0 | 3072504 / 10506 | 28 / 31 | Syncs in late window |
| star_wars_episode_i_battle_for_naboo_usa | 3182 / 3194 | 16 / 334 | 6 / 0 / 0 | 5192896 / 12467 | 1 / 0 | Last sync by 24,374,631 |
| supercross_2000_usa | 3052 / 6637 | 3674 / 5485452 | 3053 / 3038 / 0 | 1219953 / 17857 | 3 / 3 | Syncs in late window |

### Running Cleanly · 11 historical labels

| Case | VI / SP | Syncs / commands | Passes / P1 / samples | Legacy / confirmed | CRCs / changes | Current witness |
|---|---:|---:|---:|---:|---:|---|
| banjo_tooie_usa | 3160 / 3017 | 977 / 1201360 | 671 / 0 / 0 | 73185 / 14431 | 6 / 5 | Clean control |
| bust_a_move_3_dx_europe | 3180 / 6146 | 3073 / 887567 | 3097 / 3076 / 0 | 175891 / 15017 | 2 / 1 | Clean control |
| command_conquer_usa | 3180 / 2199 | 0 / 0 | 6 / 2 / 0 | 32358 / 8165 | 2 / 1 | New late stall, see PI comparison |
| conker_s_bad_fur_day_usa | 3173 / 2871 | 740 / 941190 | 1074 / 744 / 0 | 47606 / 13607 | 22 / 22 | Clean control |
| f_1_world_grand_prix_ii_europe_en_fr_de_es | 3181 / 5451 | 2663 / 1296981 | 3138 / 2665 / 0 | 70725 / 20630 | 3 / 2 | Clean control |
| legend_of_zelda_majora_s_mask | 3178 / 8795 | 2815 / 4021433 | 6659 / 3125 / 3125 | 113116 / 31041 | 5 / 6 | Clean control |
| legend_of_zelda_ocarina_of_time | 3169 / 3422 | 314 / 301394 | 16435 / 3127 / 3126 | 152242 / 51750 | 8 / 8 | Clean control |
| mario_party_3 | 3086 / 6826 | 3305 / 2258009 | 6472 / 2951 / 2944 | 95375 / 26289 | 19 / 20 | Clean control |
| perfect_dark | 3130 / 5391 | 1091 / 1360875 | 2411 / 2380 / 2380 | 79682 / 22415 | 25 / 24 | Clean control |
| super_mario_64 | 3182 / 6005 | 969 / 1110845 | 1291 / 969 / 969 | 68873 / 19565 | 45 / 47 | Clean control |
| tg_rally_2_europe | 3181 / 4449 | 2307 / 3220129 | 28488 / 3124 / 0 | 257383 / 88840 | 2 / 1 | Clean control |

### Enabled sources and acknowledgements for the IRQ labels

| Case | Threshold VI | IP2 / IP7 | Enabled SP / SI / AI / VI / PI / DP | SI rises / clears | AI rises / clears |
|---|---:|---:|---|---:|---:|
| 1080_snowboarding_japan_usa_en_ja | 1320 | 27742 / 1 | 5546 / 1904 / 3108 / 3160 / 13595 / 676 | 1904 / 1904 | 3115 / 3115 |
| body_harvest_usa | 1800 | 481397 / 113 | 3099 / 472368 / 2962 / 2970 / 3 / 2 | 472368 / 472368 | 3170 / 3170 |
| doom_64 | 900 | 10930 / 1 | 2554 / 830 / 1561 / 3180 / 2423 / 812 | 830 / 830 | 1562 / 1562 |
| gt64_championship_edition_usa | 2040 | 791075 / 1 | 2866 / 782570 / 2800 / 2837 / 9 / 0 | 782570 / 782570 | 3174 / 3174 |
| indiana_jones_and_the_infernal_machine | 660 | 12463 / 2 | 3177 / 12 / 6082 / 3179 / 6 / 16 | 12 / 12 | 6086 / 6086 |
| lode_runner_3_d_usa | 900 | 14786 / 1 | 4073 / 3023 / 2134 / 3176 / 1372 / 2924 | 3023 / 3023 | 2137 / 2137 |
| nascar_2000_usa | 2700 | 609708 / 1 | 731 / 604758 / 703 / 2857 / 593 / 69 | 604758 / 604758 | 788 / 788 |
| nfl_blitz_2000_usa | 2040 | 13104 / 1 | 3377 / 3011 / 2234 / 3181 / 550 / 1128 | 3011 / 3011 | 2236 / 2236 |
| nfl_blitz_2001_usa | 2160 | 13045 / 1 | 3427 / 2948 / 2235 / 3178 / 505 / 1057 | 2948 / 2948 | 2241 / 2241 |
| nfl_blitz_special_edition_usa | 2160 | 13037 / 1 | 3421 / 2951 / 2234 / 3178 / 510 / 1059 | 2951 / 2951 | 2241 / 2241 |
| nfl_blitz_usa | 2280 | 15930 / 1 | 5196 / 2977 / 3175 / 3182 / 772 / 994 | 2977 / 2977 | 3175 / 3175 |
| nhl_99_usa | 1860 | 16755 / 2055 | 3179 / 3105 / 2967 / 3097 / 539 / 4080 | 3105 / 3105 | 2967 / 2967 |
| nightmare_creatures_usa | 1440 | 1170244 / 1 | 2087 / 1162968 / 2604 / 2587 / 1 / 0 | 1162968 / 1162968 | 3178 / 3178 |
| quake_64_usa | 780 | 9905 / 1 | 1918 / 801 / 1561 / 3181 / 1244 / 1499 | 801 / 801 | 1561 / 1561 |
| quake_ii_usa | 900 | 10505 / 1 | 2806 / 781 / 1331 / 3143 / 1766 / 1681 | 781 / 781 | 1331 / 1331 |
| star_wars_episode_i_battle_for_naboo_usa | 660 | 12465 / 2 | 3178 / 12 / 6079 / 3174 / 9 / 16 | 12 / 12 | 6086 / 6086 |
| supercross_2000_usa | 1200 | 15830 / 2028 | 3673 / 3083 / 2963 / 3051 / 97 / 3673 | 3083 / 3083 | 2963 / 2963 |


## Command & Conquer regression

Use the [storage controls](../../../../../tools/rom_runner/C1.md#save-storage-discriminator)
on the authorized NCCE input. Its ROM SHA-256 is
`cd9113ba6ca54912c08378eef084e1bbb47f0609a8543702e1c07f89d053f908`.
The empty pad hashes to
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
Use TV 1, CIC-6102, 4 kbit EEPROM, controller mask 1 and no save file.

The prior fleet JSONL hashes to
`08f048c41c372371b73da542128bbfca36a53747c0b8a2448dfce4892e5c875e`.
Its executable provenance is unavailable. A reconstruction from
`b4d6bb16029bfeebc2dd09d305e8a5467e3f458c` matches 54/54 samples
on cycles, PC, VI, origin, CRC, SP, DP sync, PI, SI, passes, TLB refills
and legacy exception zero. This revision predates the ROM constructor.
Only the archived diagnostic uses its equivalent fixed 6102 constructor,
after checking seed 63. All candidate runs use ROM-specific boot.

| Observation | Reconstructed earlier build | Current build |
|---|---:|---:|
| VI at 20 million | 44 | 44 |
| Syncs at VI 60, cycle 24,999,591 | 0 | 0 |
| Commands at 38,144,733 | 0 | 0 |
| Commands at 38,144,734 | 1 | 0 |
| Syncs at 38,148,823 | 1 | 0 |
| SP / sync at VI 120, cycle 43,748,391 | 64 / 18 | 46 / 0 |
| PI / SI / passes at VI 120 | 227 / 130 / 125 | 581 / 11 / 6 |
| VI / SP / sync at one billion | 3180 / 5078 / 2874 | 3180 / 2199 / 0 |

Adding only crates/bus and crates/rcp_dma/src/pi.rt from
`0ea11900d974e7b85d47f2ac9fee664ef461a906` to that earlier tree
reproduces the failing VI 120 window. The same window fails at Wave 5
`3710477dd684c1dd5095a0c17cb6fb53e794e616`. The regression precedes
the current renderer. This also independently reproduces the ledger's
partial sweep lead without relying on that sweep's denominator.

At cycle 26,051,743, PC 0x8005D968, an eight-byte PI transfer starts
at cart 0x08000000 and RDRAM 0x000EBD80. The observed first word is
0xFFFFFFFF with default SRAM. Both isolated controls return zero.
By VI 120 the default run has 513 Domain 2 transfers and two P1 replies.
Both controls have one transfer and 121 P1 replies. They execute 2,876
commands and 18 syncs. The two controlled full runs agree on all observed
fields. They reproduce the earlier activity counts. Frame CRCs differ
from the old renderer in 12 of 54 samples.

The image identifies itself as NCC. Local Ares
`2c53377c1e103343ce8b3ee75d61353622aa00d9`,
mia/medium/nintendo-64.cpp line 457, selects 128 KiB Flash. Local Gopher64
`b8f9a70ad2183b376195e77ada582f18cca1844c`, src/ui/storage.rs line 144,
also selects Flash. These are independent software metadata observations.
They cannot certify the correct device response. The release bus currently
allocates a 32 KiB SRAM vector filled with FF unconditionally. EEPROM
selection alone cannot select a different PI device. Zero fill and empty
storage receive no scoring credit. The next investigation needs a matched
save-device transaction trace and independent adjudication before any
general repair. No model changes were made.
## Reproduction and provenance

Run the [offline commands](../../../../../tools/rom_runner/C1.md#offline-replay).
The worker used Python 3.12.3, cargo-rattle 0.1.0-preview.3+5e4eded2ac55
and the host build command `cargo-rattle build --release` from tools/rom_runner.
The pre-rendered BMad workflow was used after the offline renderer lacked
Jinja2. Built-in review and commits were disabled.

Candidate freeze at the isolated source check on 2026-12-31 14:09:13 UTC,
tree `0661d3cfb126691d91b3b4820310171f633f6973`. The full source hash
covers sorted indexed paths, NUL and binary SHA-256 of each file.
Diff hashes use `git diff --cached --binary --full-index`, restricted to
`-- tools/rom_runner` for the story. Both exclude this result. The paired
input verifier was loaded separately and is pinned below. The toolchain
and binary logs bind the local observations separately from this source
snapshot. No compiler assurance or release certification follows.

| Artifact | SHA-256 |
|---|---|
| Unchanged worker index listing | `9740a8ee1dcc9c1e5e19c546d697adfdcba4001c13e164550e86809e0173fd91` |
| Prerequisite diff | `1b87a015d569c762ec8443563a5e501d50b222e870e56cf872f50a634d0f297c` |
| Full candidate | `a126c9bc29e42921488e71b233c2a0448569828f89b7a7cbd748ff40fc6ddc66` |
| Full candidate diff | `2f3837fda49e2a0b16260060fa0c32f86d387323a4da5a67bdcdce35ab86d7df` |
| Story diff | `f6703f8ce5423915f051b3ad95f29566623e1f45a5adb15b3ffb8654c8c81532` |
| Crates | `c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372` |
| Input verifier | `9df8553f65e624e05b0f77a8c31d0bb9176be4809e66ffaaa40a1d8d332cbcda` |
| Manifest | `9559f8270830163f9c3d959243a912a0384d58cab621ef4b2f63e1d1f7669fe2` |
| Classifier | `421740032f5ac2a12a2e56125f536a4b9c1b4536c07c4aa6c04d163429f4cb6f` |
| Input identities | `c144284865c824bc2853382ec22f88e16edf2d7ebb0fb52ae13333f96c71afcd` |
| Wave 4 CSV | `7698564b4ecefcb8c8712294a630d90e83316afa2d126ed148134c316f0d2714` |
| Wave 5 CSV | `dacda5e5f08ccb890e035dc2ce2d49131d6bcf3cd132388cd9536e2675d8e633` |
| Toolchain log | `287e7508b519b87787166573e38233f10a3c8fb029fed2f9adf6a9e15b6368dd` |
| Build log | `02c8a507b47b659888a9a574a22be5a023a20f888870d9d0d3416d62bea5a46c` |
| C1 runner | `ff00c8f1852cf9b0f355e9f2d8535dc09d94277ffb4648e2da95f8fc1feb2d08` |
| Final parser | `7d3291dde627f84b3fed9f466facb0e65bc5914769c1c6092e9cff41256d9bf3` |
| Host tests | `e13a75d25eca06b60b3d30fe838b1d34416f65318dfd04dfdd70f21ccb75fc87` |
| Developmental observer | `d193e1e8e51aeb9950ab176d88269f5c4776c2ef430a072e22ba1dfe37cf02f6` |
| Developmental log inventory | `4e5b7111302210f3f0f805bb228f1604552aaec1796a38fb703de0d1bd9fdf90` |
| Final log inventory | `546a01949221f868cf69dfbb4b31bf3bf61456032adf34a1862fa761a789a7b7` |
| Command & Conquer current full log | `b7e11abfde12a379883175a1437439df18299eb8bf1fabf39c944cb2f4850eab` |
| Initial verified subset.json | `4936310209c67c395012dd6752af9d176de3244e0aae89cbff9875b21cf1a5ec` |

The two private inventories contain sorted lines of SHA-256, two spaces,
slug, dot, decimal budget and LF. Each covers 84 raw files. Their UTC
write intervals on 2026-12-31 were 13:49:59–14:02:59 and
14:02:09–14:14:20. The developmental run used eight workers. It treated
all Joybus passes as potential pad reads. Discard its sample counts.
The corrected observer used 12 workers. The 84 pairs agree on every
field outside the three controller reply and sample counters.

An initial parser test failed because the IP bitmap was read at bit zero
instead of bit eight. The corrected launcher completed both horizons.
It then rejected the source change when further parser and prefix checks
landed during the run. That guard worked as required. The execution-time
parser and launcher hashes were
`9b8815a008b26dfc5c3e30a25f0797d1b942503b6c594e35b08f18c7c3861b7f`
and `8464894dbb6ec7023a9fbd04a031da3a7f360285f5d6ea6b43c525f41a219869`.
The pre-review launcher hashes to
`3d70f0c904cd11a2d7077d6eae625a5d7c4304aa8347d3902f4c1f40368c997e`.
I checked the same binary, Rattle sources, unchanged core, input verifier
and all 317 inputs independently. I recomputed the subset from the
preserved raw files using the final parser and checked all 84 raw hashes.
The final verification CLI rejected a missing raw file, a changed source
digest and a removed control row on private copies. It accepted the
intact receipt. Use the printed subset hash for comparison.

Passed 28/28 runner tests, including the synthetic PI memory
discriminator on all three isolated variants, the exact VI repeat
boundary and malformed Joybus controls. The disposable source check
accepted 2,212 entries and passed 5/5 tests before this result.
Failed commercial outcomes stay visible above. Independent hardware
causes remain blocked. Hardware work and publication were skipped.
Full library replay, unrelated host suites, proof certification and
platform regression are NOT VERIFIED in this story. The next command is
the full sweep in story 2.5 with all newly non-clean cases compared to
their earlier controls.

The historical reconstruction and its two comparisons use the developmental
observer, excluding its disputed sample counters. The three current PI
diagnostics use the final observer with the isolated script edits. Compare
all three with the same C1 arguments. For the earlier transition, repeat
with limits 38144733, 38144734 and 38148823. The input verifier,
controller controls and classifier are unchanged.

| PI comparison | Binary SHA-256 | Log SHA-256 at 43,748,391 |
|---|---|---|
| Earlier build | `9e6734c42bfb01758e9f058931d76001fc439ea29bcf6279b5ac4a2a0ee50e66` | `70833e77649b68da66dce6c9d89c2eb66b9df3711fc578d5673198cc91cce2ea` |
| Earlier plus bus and PI | `fc861e86670fd8b253ee4fb8e3dbf7734b3bfb18874061bfdfcf9f79cc427928` | `87148029d62037669a0409b2e2c3427df5f205c38296ab642390137dd5d50cc6` |
| Wave 5 | `95bfc99fca882dfb043a43336ec4ff6b4451b5661b3e48f95abd4278463f1e3e` | `87148029d62037669a0409b2e2c3427df5f205c38296ab642390137dd5d50cc6` |
| Default PI trace | `a5c9d994056d514d27d17f93033b86a2714f5c77869e70b2619f2cea70e2931f` | `d6208e6a531c941934f7f642483b8b86fe079a513d6f97fc57ce2c46059c1032` |
| Zero-filled | `2cb7e938e8017de415a41c0fdd5d8efbcb24f032e775c4d54820976debfda6ba` | `8b3f48feaf6103669ff3653d2bfd5462867cba027d81197fb47e9a68364d773d` |
| Empty | `8fb1de6d262df88f91f05f7706a0cdd8bc029282e1fd7676f22367c16bc35027` | `8b3f48feaf6103669ff3653d2bfd5462867cba027d81197fb47e9a68364d773d` |

At one billion cycles the earlier build log hashes to
`4d2b0d8452a654bf3ca9864dd188c2a846437cff0d6e8b09051d27bbe16c30e4`.
The zero-filled and empty controls both hash to
`55b9b5ae92666afe7e749fb09f26023bcf727f676ff384d413b61a5c12075a4f`.

## Checkpoint review on 2026-12-31 at 14:20:14 UTC

The earlier prefix comparison allowed independently plausible windows
to disagree across the 20M boundary. Both entry points accepted three
impossible increments before repair. These included an extra sync with
unchanged command count, a P1 reply with no new poll, and another poll
without SI activity. Both now use
[checkpoint.py](../../../../../tools/rom_runner/checkpoint.py) to apply
the frozen window validator from the short END to the next observation
with the actual pad length. The script also preserves exact same-cycle,
source-count, first-event and common-prefix checks.

The review changed host verification only. The runner binary, c1.py
and core hashes above still match. After validating the 317 inputs,
I rechecked private copies of the 84 raw files and compared all 42
records with the original receipt. Every row matches. The earlier
receipt remains intact. Use the reviewed hash below with the current
launcher. The three disposable negative CLI checks failed as intended
and the intact receipt passed. The runner suite passed 29/29 tests.
The sweep suite passed 10/10 tests. Both used
`python3 -B -m unittest discover -s tools/<suite> -v` for rom_runner
and commercial_sweep respectively.

A separate read-only check verified stdout hashes and parsed telemetry
against the completed receipts from 55 short and full pairs in the
ongoing sweep. All 55 passed the new interval checks. The diagnostic
omits incomplete titles and supplies no score or final-plan credit.
The in-progress plan hashes to
`3c29b80c3cbff3e0298ce04f175282127fdfb7309c749f639d561dec37ef0ac9`.
The revised sweep verifier has a different source digest.

| Review artifact | SHA-256 |
|---|---|
| Review patch excluding result | `d46d17988fe29d85ac350677ef907c5630daa229f8a466a4f299196b688adce4` |
| Unchanged review index listing | `8e2947ce15348a2007c19eaac6a1de27e517f7e98d8c6444bebf15c5f2f56e28` |
| Shared checkpoint validator | `f664c1983c59d1bf838d6d07bf0e8a7502bbebf2bf17d1795a2d86cd1ba9abb0` |
| Reviewed launcher | `52adeeec8bf0e517111da72293537ec13bcb48e7ceeadf90d2b3e925cfd217ff` |
| Reviewed subset.json | `d1f29d6e7ec86c7f43a51a44b5d646c8769cfe2b973068f765291c803a8fc5ba` |
| Runner suite | `b9530f71f608260b92dad4a1ffd3751af79f49a50e0537885f72614ada4f2eaa` |
| Sweep suite | `be3e96271c5a6ba6f905fee6114e4127bf05c419918f3ea82bb421f349053784` |
