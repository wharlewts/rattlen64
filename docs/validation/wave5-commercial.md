# Wave 5 commercial follow-up

The 35 non-clean Wave 4 cases were replayed from the same synthetic 8 MiB
IPL3 handoff, with the same local ROM and input hashes and the same one
billion cycle or 10,000 VI limits. All 35 replay receipts verified, and all 35 logs matched the Wave 4 hashes. Under
the original setup, nine cases remained below the active SP and VI
threshold, nine reached a late stall, and 17 retained the IRQ-storm
classification.

## Cartridge and boot configurations

The nine blockers were each tried for 250 million cycles using the
baseline, 4 MiB RDRAM, 16 kbit EEPROM, Controller Pak, and NTSC pipeline
configurations. Each trial changed one configuration axis. The 45
trial receipts verified. At this horizon, only the 16 kbit EEPROM
configuration for Mario Party 3 reached active graphics.

The full-length confirmation used the same ROM and input stream as the
baseline. The 4 kbit configuration recorded 3,086 VIs and zero SP tasks.
With the existing 16 kbit EEPROM implementation selected, the same run
recorded 3,086 VIs and 6,826 SP tasks and met the clean-run criteria.
The headless runner exposes the cartridge choice via `--eeprom-16k`. A native runner check reached 1,258 SP tasks with that flag at 250 million steps, versus zero without it.
Selection is explicit because the existing harness lacks authoritative
save-device metadata for every ROM revision.

The PAL handoff sets the IPL3 TV type for the four European blockers.
All four reached SP and VI activity in full-length trials. Bust-A-Move
3 DX, F1 World Grand Prix II, and T.G. Rally 2 met the clean-run
criteria. Donald Duck: Quack Attack reached active graphics with a
late stall. The runner option `--pal-handoff` selects this TV type. A native runner check verified SP and VI activity for each of the four PAL images at 250 million steps.
The software trial measured boot recovery under the guest's video
configuration. Full PAL clock equivalence remains outside its scope.

Combining these configurations with the earlier results gives
**313/317 (98.7%)** with active SP and VI and **286/317 (90.2%)** clean,
one title short of the active target of 314. Cases outside this rerun
carry forward their Wave 4 classifications.
[Per-case identities and telemetry](wave5-commercial.csv)

## Remaining blockers

| Title | VI | SP tasks | Late code window |
| --- | ---: | ---: | --- |
| BattleTanx | 0 | 0 | Two-PC unconditional loop |
| BattleTanx: Global Assault | 0 | 0 | Two-PC unconditional loop |
| Donkey Kong 64 | 0 | 1 | Two-PC register-comparison loop |
| Namco Museum 64 | 3,181 | 0 | Six-PC load and loop-counter window |

The four remaining titles also stayed below the active threshold when
tested with a Rumble Pak, no EEPROM, and the two supported pipeline
timing setups. All 16 bounded trial receipts verified.

The 48-step diagnostic windows started at the prior final PC after up
to 60 million steps with neutral input. They identify where the model
stalled and leave the earlier cause open. The software trials provide
no basis for adding a FlashRAM stub or adjusting a game-specific boot
path. The physical console was unused.
