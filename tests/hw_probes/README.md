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

Each invocation creates a fresh directory under `build/` with per-run JSON and raw logs. The runner uses a cold 8 MiB IPL3 boot, no controller inputs, 50 million steps per image and a 120-second host timeout. It checks a fresh nonce and sequence, record order, final block CRC, EMUX exit, 14 guest expectations, and the 24 T19 model predictions including byte lanes and guard words. A run fails on a mismatch between paired final records. The checker ignores provisional checkpoints.

Records are arrays of sequence, case ID, parameter index, failure flag, expected word, observed word, auxiliary word and detail word. T01–T20 use IDs 1001–1020. See each group's C driver for field packing. T01 reports a missed IP7 after 4,096 polls in auxiliary bit 31. T17 reports a timeout in detail bit 31 on its RSP record. A bounded poll timeout can be a valid observation even when the ROM completes.

T12 measures the warm exception path. Its arming routine clears all four cache lines of the diagnostic buffer through KSEG0. The handler uses the same alias so that uncached diagnostic reads cannot add RDRAM refresh delays inside the measurement. The Count phase check skips exactly one NOP before any alignment padding. Compare T12 results only across runs with the same diagnostic mapping. The other probe groups continue to use KSEG1.

Matching pairs establish repeatability for the emitted fields under these two logging configurations. The remaining 155 records are discovery data. Timing remains UNPINNED and hardware agreement is unresolved for all 20 cases.
