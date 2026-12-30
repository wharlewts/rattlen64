# Execute 2-Hour Dual-DGX Sprint

/goal Execute the 2-hour dual-cluster (512-thread) sprint plan in `goals-2h.md`
on public `main` (`wharlewts/rattlen64`). Use BOTH DGX Kubernetes clusters
(256 threads on DGX-1 + 256 threads on DGX-2 = 512 threads total, running in
`rattlen64` namespace pods) and our reusable skills (`n64-emu-fuzz-fleet`,
`n64-silicon-tiebreak`, `rattlen64-certify-and-ship`):

1. Bring up the digest-pinned `rattlen64-builder` pod on DGX-1 (256 threads)
   alongside DGX-2 (256 threads) and mirror the 4-emulator fleet + Maraca 0.1.17.
2. Run Track A (DGX-1, 256 threads: triage the 9 failing external ROMs + Wave 2
   500-ROM 4-emulator differential fuzz swarm across COP0/TLB/Cache, RSP VU/DMA,
   RCP MMIO, and VR4300i 64-bit/traps) in parallel with Track B (DGX-2, ~200-240
   threads: close all 57 remaining strict dependency names in `vr4300`,
   `cop0_tlb`, `cache`, `pif`, and `rcp_dma` from 71.2% to 85.9%, plus promote
   `imm6.patch` onto `main`).
3. Backtrack all Wave 2 bug leads and unanimous expansion packs through our
   physical N64 console via SummerCart64 with full qualification controls,
   manifest, echoed nonces, and `audit_pair.py`. Fix ONLY hardware-confirmed
   bugs (never override silicon with emulator consensus; keep timing UNPINNED).
4. Re-certify `main` plus all 4 live timing-candidate trees (`overlap`,
   `overlap-lane`, `wait`, `wait-lane`) in parallel across all 512 threads with
   fresh clean-room dual-kernel `antt-core` (`new` + `proved`), 25/25 standard
   mutations, 13/13 directed timing mutations, and directed checks on newly
   added contracts.
5. Pass `make source-check`, `make evidence-check`, `make regression-images`,
   and full `make regression` (default & `--pipeline`), update `README.md`
   percentages and coverage SVG, commit, push `origin/main`, and publish the
   final readable report to `https://data.ai.abe.cx/pages/`.
