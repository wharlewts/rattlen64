# Paired emulator probes

Build the Rattle runner on x86-64 Linux and install Python 3.10+ plus the big-endian GNU MIPS cross compiler and binutils. From the repository root run

```sh
(cd tools/nemu64_runner && cargo-rattle build --release)
make -C tests/hw_probes -j4 run
python3 -m unittest discover -s tests/hw_probes
```

Use `CROSS=mips-linux-gnu-` to resolve the cross tools via PATH. The Makefile shares each measured assembly object between two builds and checks selected emitted machine words. The normal build emits intermediate N64C checkpoints. The silent build only emits the final N64P block. These images use an emulator IPL3 stub. Do not flash them to a console.

| Group | Cases | Records per build |
|---|---|---:|
| next_tc | T01–07 Compare boundaries, Count writes, phase, COP2 lanes, cross-register transfers, alignment and reserved encodings | 56 |
| next_ch | T08–11 CTC1 exception, self-modifying code, software interrupt and Random/Wired | 33 |
| next_tm | T12–17 exception roundtrip, CACHE, loads and stores, branch likely, interlocks and RSP/DPC clocks | 44 |
| next_cf | T18–20 I-cache writeback, partial stores with MI Repeat, NaNs and underflow | 60 |
| next_rg | T21–23 branch slots, memory lanes and cache aliases | 22 |

Each invocation creates a fresh directory under `build/` with per-run JSON and raw logs. The runner uses a cold 8 MiB IPL3 boot, no controller inputs, 50 million steps per image and a 120-second host timeout. It checks a fresh nonce and sequence, record order, final block CRC, EMUX exit, the guest expectations, and the 24 T19 model predictions including byte lanes and guard words. A run fails on a mismatch between paired final records. The checker ignores provisional checkpoints.

Records are arrays of sequence, case ID, parameter index, failure flag, expected word, observed word, auxiliary word and detail word. T01–T20 use IDs 1001–1020. See each group's C driver for field packing. T01 reports a missed IP7 after 4,096 polls in auxiliary bit 31. T17 reports a timeout in detail bit 31 on its RSP record. A bounded poll timeout can be a valid observation even when the ROM completes.

T12 measures the warm exception path. Its arming routine clears all four cache lines of the diagnostic buffer through KSEG0. The handler uses the same alias so that uncached diagnostic reads cannot add RDRAM refresh delays inside the measurement. The Count phase check skips exactly one NOP before any alignment padding. Compare T12 results only across runs with the same diagnostic mapping. The other probe groups continue to use KSEG1.

Matching pairs establish repeatability for the emitted fields under these two logging configurations. The remaining 155 records are discovery data. Timing remains UNPINNED and hardware agreement is unresolved for all 20 cases.

## Platform regression pair

From the repository root, run `make regression` with the Rattle preview kit
and GNU MIPS tools on PATH. For just the image build, machine-word check
and host tests, run `make regression-images`. All images and run logs stay
under the ignored `tests/hw_probes/build/` directory. The GitHub workflow
runs the source check and image build. Running both timing modes needs
the local Rattle kit.

The kernel in [next_rg_asm.S](probes/next_rg_asm.S) uses a dedicated
scratch line at physical address `0x00245000`. The C driver collects
all observations before reporting. The checkpoint build sends intermediate
groups and the silent build sends only the final block. Each image must
match the host's expected words even if both images agree on a wrong answer.

| ID | Rows | What a failure isolates |
|---|---:|---|
| 1083 | 1 | Entry and result transport |
| 1021 | 4 | Taken and untaken branches, delay slots and branch-likely annulment |
| 1022 | 8 | Big-endian byte and halfword lanes, extension, word readback and partial writes |
| 1023 | 9 | Cached and uncached aliases, stale data, dirty writeback, invalidation and refill |

To reproduce a failure, keep the JSON and log for each image, check the
runner, image hash and timing flag, then look up the first failed ID and
zero-based row in [run.py](run.py). Checkpoint overhead and fresh nonces
can change the step count. The comparison excludes the nonce after checking
its echo. Every measured instruction is pinned by [check_rg.py](check_rg.py).
When extending a group, update both the assembly output offsets and the
independent host expectations. Review the disassembly before changing
the word list. The negative tests corrupt instructions and result records.

### Recorded model run

GNU MIPS GCC 12.2.0, default and experimental pipeline modes, cold
`I_boot`, 8 MiB, no controllers, `k` at most 50,000,000 steps per image.
Both pairs matched 22/22 records with zero unresolved rows. Runner SHA-256
`d598ec4d62b86ee596bc6230125b075f0a003b16cf2e7d1af9bdcb2c5686ed08`.

| Image | SHA-256 | Default steps | Pipeline steps |
|---|---|---:|---:|
| Checkpoints | `0a5fba53a988864f54ad674a6a3033f188ebb626292b90d914bb30c8d516e894` | 1,062,530 | 1,937,727 |
| Silent | `e58a5d9a534ab5ac02d49250ec31742a2c176e0299ae72ec7bd5cb8acd76209e` | 83,164 | 958,602 |

These are executable model observations with no proof axioms or hardware
assumptions. The emulator IPL3 stub and EMUX exit require the model.
**Do not flash either image.** A physical test needs a separate boot
wrapper and cartridge telemetry. Reuse the assembly kernel, verify the
linked words, record the reset class, Expansion Pak, commit, dirty diff
and image hash before each run, and require a fresh nonce and strictly
ordered records. Compare hardware and model results by ID and row.
