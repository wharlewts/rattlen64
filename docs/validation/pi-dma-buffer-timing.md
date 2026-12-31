# PI DMA buffer timing

The pipeline now charges read-service time before sampling PI_STATUS and MI_INTR on aligned CPU word loads. The tested change adds 22 and 10 PClocks respectively. On the pinned Rasky ROM, the pipeline completes all 24,512 cases with guest `SUCCESS`. The legacy runner still completes PI DMA synchronously, and its timing comparison reaches the eight-error cutoff. The correction leaves the geometry fix below in place.

Hardware measurements on active and idle transfers support the two read costs. The idle panel observed median Count spans of 12 for PI_STATUS and 6 for MI_INTR, matching the typical spans of the corrected model. Physical read latencies also vary outside those medians. This timing correction covers the two measured word addresses, with broader peripheral service and event phase still provisional. [Console observations and held-out replay](pi-dma-short-observations.md)

The earlier geometry change accounts for destination alignment and 2 KiB RDRAM row boundaries when estimating buffer handoffs for cartridge-to-RDRAM DMA. The byte transfer already follows those boundaries. PI scheduling previously estimated the number of buffers from the DMA length alone, which could charge one handoff for a transfer the copy path processed in two blocks. Cartridge page setup and halfword strobe costs use the existing domain parameters. The 28-RCP-clock buffer cost remains an estimate. [Scheduling](../../crates/n64/src/ports.rt) · [Copy path](../../crates/rcp_dma/src/pi.rt)

The first block has a capacity of 128 bytes minus the destination's skew within its eight-byte word. The first row ends at its physical boundary. If that boundary occurs within the first eight bytes, the first buffer of the next row also loses the initial skew. An independent comparison of the closed-form count with the copy-loop recurrence matched 705,536 offset/size pairs, covering every even start within a row and dense short lengths plus larger boundary lengths up to 8 KiB. The smoke test checks a same-alignment row boundary control, a first-buffer alignment split, and equal timings for an aligned and offset RDRAM-to-cartridge transfer. The prior scheduling function failed only the new geometry check. [Smoke test](../../tools/ports_smoke/src/main.rt)

## Hardware-backed replay

The pinned Rasky ROM compared 24,512 offset/length cases with embedded console measurements. With the pipeline enabled, the previous runner reached the guest's eight-timing-error cutoff. The geometry candidate completed all 64 offset blocks with three remaining timing errors and zero reported payload or post-transfer register errors. All three measured 118 Count ticks for a length of three bytes. The physical ranges were 133–153 at RAM offset `0x7c2`, and 133–138 at `0x7d0` and `0x7d6`. The cutoff prevents calculating the older runner's total failures across the full sweep. [Normal-runner baseline](pi-dma-suite-baseline.json) · [Current replay receipt](emulator-issues-replay.json)

The legacy execution path completes PI DMA synchronously. The pipeline geometry change applies to the timed path, so the default mode still exhibits the previously observed timing failures. All eight port smoke checks passed. The default and pipeline platform suites each matched all 5,088 records across 55 groups, including PI and PI burst probes. The N64 crate and all ten dependencies passed `cargo-rattle prove` on the builder.

The IS-Viewer smoke test writes and reads the handshake word twice before sending text. Two reads distinguish a persistent debug register from a one-read cartridge latch. A disposable previous-core build failed the handshake test. The corrected core routes the four handshake bytes through the same IS-Viewer backing storage as the output window, and both modes can run the pinned ROM through the normal suite path. [Routing](../../crates/n64/src/mem.rt) · [Smoke test](../../tools/ports_smoke/src/main.rt)

The geometry candidate passed all 13 smoke tools and 5,088 paired probe assertions in each mode. `cargo-rattle prove` passed on the N64 crate and its 10 dependencies. Those proofs check the code against its current contracts. The hardware-golden fixture supplies the separate timing check.

## Startup experiment

Adding eight RCP clocks once per cartridge-to-RDRAM DMA produced `SUCCESS` on the pinned Rasky ROM. This experiment used the same buffer geometry and did not change the guest, oracle or tolerance. An independent timing fixture showed mixed results. Its separate [n64-systembench source revision](https://github.com/rasky/n64-systembench/tree/845635c68c759c92595edaf5369e76332ebb321d) measures PI DMA for an aligned buffer and different lengths. Both variants completed the PI slice using the same ROM, SHA-256 `b15373b08c23663e4e308c7475080996e84b5609363c07e518cb41467377ec2e`.

| Transfer bytes | Hardware RCP clocks | Buffer geometry | Geometry plus 8 |
| ---: | ---: | ---: | ---: |
| 8 | 193 | 203 | 209 |
| 128 | 1,591 | 1,581 | 1,590 |
| 1,024 | 12,168 | 12,190 | 12,196 |
| 65,536 | 777,807 | 778,142 | 778,149 |

The added startup cost worsens three of four independent cases, including the shortest one. The eight-clock startup addition stayed out. The subsequent console measurements isolated the read-service discrepancy and support the narrower correction above.

Use the [external-suite command](../../tools/external_suites/README.md#run-the-rasky-pi-dma-regression) to reproduce the pinned ROM results. The held-out PI slice can be rebuilt from the source revision above with `tools/external_suites/build_systembench.py` and run with `nemu64_runner sysbench_pi.z64 55000000 --pipeline`. Require the guest's completion summary for the sweep or `Benchmarks done` for the PI slice. A runner reaching its step budget does not by itself establish a guest result.
