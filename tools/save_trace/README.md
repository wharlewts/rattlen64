# Domain 2 software trace

Use only authorized local C1 files. This tool leaves the model and runner
in place and instruments a disposable source copy. The copy has no proof
or scoring credit. Keep all raw logs private. They include guest instruction
words and register contents.

## Reproduction

Run from the repository root. Set PRIVATE to an existing private scratch
directory. BASELINE is the ordinary frozen C1 binary. Use the [same input
roots and identity file](../commercial_inputs/README.md). The run validates
all 317 identities before selecting one diagnostic case.

```sh
umask 077
python3 -B tools/save_trace/stage.py "$PRIVATE/trace"
(cd "$PRIVATE/trace/tools/rom_runner" && cargo-rattle build --release)
TRACE="$PRIVATE/trace/tools/rom_runner/target/release/rom_runner"
SAVE_TRACE_RUNNER="$TRACE" python3 -B -m unittest discover -s tools/save_trace -v
python3 -B -m tools.save_trace.run "$FLEET" "$ROMS" "$IDENTITIES" "$BASELINE" "$TRACE" "$PRIVATE/capture"
python3 -B -m tools.save_trace.check "$PRIVATE/capture"
```

Both runners receive `--c1 ROM PAD CYCLES 1 4` with 20,000,000 cycles
first and 43,748,391 second. The guest starts from ROM-specific synthetic
8 MiB IPL3, CIC-6102 seed 63, controller mask 1 and neutral input.
No save file is loaded. The comparator requires byte-identical C1 output
after removing only the diagnostic records. Compare raw SHA-256 digests
to the trusted capture separately. A well-formed log alone cannot establish
that every observed value is genuine.

## Trace format

A doubleword store can start two PI transfers in one step. The observer
checks the wrapping PI counter delta before selecting any domain. A delta
above one emits AMBIGUOUS_PI and discards that step’s records. Reject the
whole run even if only one transfer falls in the observed range.

All fields are unsigned decimal. Cycles use the post-step count. PCs use
the instruction address before the step. The instrumented region is PI
Domain 2 address 2, physical 0x08000000 through 0x0FFFFFFF.

* `SAVE` gives cycle, PC, access (0 read, 1 write, 2 instruction fetch),
  physical address, byte width, value, PI status and Domain 2 PGS.
  The hooks record the bus operations in the CPU access paths. A 64-bit
  access can produce two word records and a partial store can use bytes.
* `DMA` gives cycle, PC, direction (1 cart to RDRAM), initial cart and DRAM
  addresses, requested length register value, PGS, pre-step PI status,
  final cart and DRAM addresses and two physical RDRAM words sampled at
  the starting DRAM address after the step. A sample is not proof that
  both words were written. Check direction, length, alignment and deltas.
* `USE` covers the first such DMA and the following 100,000 CPU steps.
  Fields are cycle, PC, dispatched instruction word, translated data
  address (all ones if absent), pre-execution rs and rt, post-step rt
  and rd, resulting PC and next PC. An undispatched step has zero word
  and operands. Inspect control flow and actual register consumers before
  assigning any branch to the DMA response. The window is bounded.

## Frozen observation on 2026-12-31 at 14:18:29 UTC

Command & Conquer USA, NCCE, made no observed save transactions by 20M.
The two 20M outputs matched byte for byte, including the earlier C1 panel
control. At 43,748,391 cycles the complete ordinary output matched the
diagnostic after removing SAVE, DMA and USE. The two TICK rows (VI 60
and 120) and both EDGE rows also match the separate billion-cycle C1
panel prefix. The diagnostic did not run to a billion cycles.

| Cycle | Observation |
|---:|---|
| 26,050,266 and 26,050,684 | CPU writes D2000000 to 08010000 from PC 8005C188. Each following word read at 08000000 returns FFFFFFFF. |
| 26,051,113 | Same write site issues E1000000, the ID command in both software references. |
| 26,051,743 | PC 8005D968 starts cart-to-RDRAM DMA. PGS 15, status 0, length register 7. Cart 08000000 advances to 08000008. DRAM 000EBD80 advances to 000EBD88. Both words are FFFFFFFF. |
| 26,052,578–26,052,581 | The CPU copies both words to physical 000C9EA8 and 000C9EAC. |
| 26,052,592–26,052,593 | The second copy loads into GPR 3. The equality branch at 80057384 compares it with zero and falls through. |
| 26,052,597 | PC 80057394 compares the same register with 00C2001E and falls through. Further comparisons use 00C20001 and 00C20000. The guest stores 0x80 at 000EBE00. |
| 26,053,020–26,930,959 | 512 F0000000 commands alternate with 512 cart-to-RDRAM transfers of 128 bytes each. Four passes each read cart offsets 0 to 3F80 in steps of 0x80. |
| 26,955,888 and 26,956,090 | CPU writes 4B000000 and 78000000 to 08010000. |
| 26,956,300–43,748,208 | PC 8005BFBC reads FFFFFFFF at 08000000 73,739 times with no intervening Domain 2 transfer or command. |

The 74,258 CPU events comprise 517 writes and 73,741 reads, all words.
The 513 DMA records also match the earlier default SRAM control on
cycle, PC, initial addresses, first word and final cart address.
At VI 120 the guest recorded 46 SP tasks, two successful P1 reads,
no supplied samples, no RDP commands and no syncs. The execution window
ends before the erase sequence. Repeated reads alone do not identify
the exact status bit or native completion time.

Ares `2c53377c1e103343ce8b3ee75d61353622aa00d9`
(`mia/medium/nintendo-64.cpp`, `ares/n64/cartridge/flash.cpp`) and
Gopher64 `b8f9a70ad2183b376195e77ada582f18cca1844c`
(`src/ui/storage.rs`, `src/device/cart/sram.rs`) both map NCC to Flash.
Their MX29L1100 ID response for this burst is 11118001 00C2001E.
Zero would take the earlier branch. The observed ID, array reads and
erase sequence justify testing a separate generic volatile device on
synthetic transactions first. Include status transitions and polling.
The references disagree on D2 repetition, stale status, busy intervals
and reprogramming. Keep those outcomes separate pending silicon
adjudication. No device behavior, release score or proof is changed.

### SHA-256 receipts

Python 3.12.3 and cargo-rattle 0.1.0-preview.3+5e4eded2ac55.
The staged prerequisite is based on `0091d7af6ed1d68b3e07af519871b87e374ed70a`.
Source closure hashes cover each file selected by stage.py, sorted by
relative path, with UTF-8 path, NUL and binary SHA-256 for each entry.
The console-only hashes use `tree_digest` from replay_core.py.
Use the commands above and the [C1 identity pins](../commercial_inputs/__init__.py).
The witness checks apply only to this historical capture.

| Item | SHA-256 |
|---|---|
| Input inventory | `c144284865c824bc2853382ec22f88e16edf2d7ebb0fb52ae13333f96c71afcd` |
| ROM | `cd9113ba6ca54912c08378eef084e1bbb47f0609a8543702e1c07f89d053f908` |
| Empty pad | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| Prerequisite git diff --cached --binary --full-index -- crates tools/rom_runner | `c442b8f538c58ffe00dba2a2d59400568152ba2579a015e1ac9ba411d5a371b5` |
| Ordinary console | `c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372` |
| Diagnostic console | `3d5f375513c7e81757af7e55077f1628a534ef48d781d50d9a3df16b3b4c0eaf` |
| Ordinary source closure | `195e96f50d47ed5e859af0c5d7f8deeec68b06fa6394e84de2ac1c7a51b4221f` |
| Diagnostic source closure | `abaf84ab90d0334ed10de43efe24b2053563e1c826a043f573698c485c3885a8` |
| Ordinary executable | `ff00c8f1852cf9b0f355e9f2d8535dc09d94277ffb4648e2da95f8fc1feb2d08` |
| Diagnostic executable | `d955d854b933309c0206209faffead95a7b2f01431aafba156f51e6924ac706e` |
| Both 20M logs | `111cb57434b5f1ce87ad843d3ab0a883ae576599a58b61d140c7cbe034fc9b49` |
| Ordinary VI 120 | `b26c648e6b3b1a2e12570b8ac681eddd6110cb1d55705db131c573889898f9b1` |
| Diagnostic VI 120 | `3b4f24ec0f144b5858bcafa059a747eae26fdc174d35ee3d0b95f468fc210517` |
| Earlier C1 billion-cycle panel log | `b7e11abfde12a379883175a1437439df18299eb8bf1fabf39c944cb2f4850eab` |
| Earlier default SRAM control VI 120 | `d6208e6a531c941934f7f642483b8b86fe079a513d6f97fc57ce2c46059c1032` |
