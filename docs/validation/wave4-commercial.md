# Wave 4 commercial rerun

The earlier 317-ROM sweep identified 40 non-clean cases. This run replayed those 40 cases on Wave 4 source digest `03e12905994bf8e5e6cbe19e044d79e50f4a2be8ffc87672d84db4bfa370ec9a`, using the recorded input stream for 11 TAS cases and neutral input for the 29 attract-mode cases. All 40 receipts verified. The other 277 cases retain their earlier classifications.

| Wave 4 outcome | Cases |
|---|---:|
| Running cleanly | 5 |
| Active with late stall | 9 |
| IRQ storm | 17 |
| Boot or CIC blocker | 9 |

The classification column preserves the earlier sweep's thresholds. Follow-up instrumented runs on the four selected IRQ-storm titles found that most entries counted as interrupts had no enabled MI source or CPU pending source. The earlier counter treated an EXL transition with a stale exception code as an interrupt. AI assertion and acknowledgement edges balanced on all four runs. Differential traces diverged at boot before the gameplay IRQs, so a hardware cause remains unresolved.

Among the eight CIC-6105 cases, seven reached more than 100 VIs and at least one SP task. Ocarina of Time, Majora's Mask, Perfect Dark, Banjo-Tooie, and Conker's Bad Fur Day met the clean-run criteria. Jet Force Gemini and Mickey's Speedway USA reached active SP and VI with a late stall. Donkey Kong 64 logged one SP task and zero VIs.

This is bounded software evidence. Each case starts from the runner's synthetic 8 MiB IPL3 handoff (`I_synthetic`), uses one fixed controller input stream, and has a horizon of one billion emulator cycles or 10,000 VIs, whichever comes first. No additional proof axioms or new hardware assumptions were introduced. The remaining 35 non-clean outcomes are unresolved. [Per-case ROM, controller and log hashes](wave4-commercial.csv)

The audited rerun used ai for 14 cases, DGX-1 for 13, and DGX-2 for 13. Each host used up to eight concurrent CPU workers. DGX shards ran in the dedicated builder pods. Wall times for the three compute shards were 237.66 s, 184.37 s, and 177.88 s respectively.
