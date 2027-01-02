# Architecture experiments

Run `make architecture-check` from the repository root. The target builds a software guest, compares all trace rows with the stored observations, and checks generated finite AnTT equalities with both kernels. It also checks the draft inventory, negative controls and reference-review packet. It does not modify the console or award release credit.

## Architecture inventory

`requirements.psv` supplies domain, group, name, entry and observable in stable within-domain order. The table hash pins this order. `draft.json` is the canonical expansion and `draft.schema.json` describes its structure. Run `python3 -B tools/architecture/inventory.py` to check exact identity. The schema alone cannot catch ID reassignment. Review any updates by ID before changing the hash, preserve old versions and assign new IDs to splits. Nulls identify unfilled obligations. No external score is assigned.

For the CPU, [NEC U10504EJ7V0UMJ1](https://datasheets.chipdb.org/NEC/Vr-Series/Vr43xx/U10504EJ7V0UMJ1.pdf), seventh edition, SHA-256 b7c1900f1707a4b238ebd82af1669e9628e4df4875ceabfa012a9d95b4716b75, provides initial review leads. Section 5.4.7 on page 154 places PA bits 31 through 4 in LLAddr and leaves its reset value undefined. Pages 453 and 455 leave uncached LL and LLD undefined. Page 469 specifies MFC0 sign extension. Chapter 19 does not establish the exact LLAddr delay used here. Obtain human review and independent hardware observations before treating that delay as specified.

## Hazard projection

The guest is synthetic NTSC 4 MiB post-IPL3, no input, default EEPROM configuration, fixed one-count untimed steps. LUI selects KSEG0, LL at physical 0x2010 establishes 513, then LL or LLD at 0x2000 establishes 512. r11 holds the uncached boot PC for the separating LW or SW. Using r20 makes both effects visible. The load changes one to zero and the store changes zero to one while the cached byte stays zero. Case 0 reads immediately and again, cases 1–3 insert LW, SW and NOP, case 4 substitutes LLD. The second set starts at cycle 2^64−3 by injection. The first set makes no post-power-on edits. Each run takes five instructions. Captures start after two setup instructions.

Each guest row records case, injected wrap flag, relative step, clock, PC, r8, r10, exception, LLAddr, valid, issue clock, stale value, Count, Random, backing word, LL bit, MI mode, r9, r20, VI accumulator, VI half-line, AI FIFO depth, AI bytes consumed, next PC, r12, K0, cache fills, two line-valid flags and cached byte 3. Fresh builds in different paths can have different binary hashes. Verify observations and retain both hashes.

`phase/Lib.antt` uses native naturals. PhaseRel expresses clock = issue + age modulo 2^64. The proof covers any sequence of one-tick steps with a fixed issue stamp and shows both directions of the stale-read guard for bounded age. An arbitrarily long stall or replacement LL needs its own update rule. The age can become one again after a full counter period. Saturating it without proof would be unsound.

Supported is restricted to the projected post-LL entry. Rel is equality of that projection. The end lemmas cover all projected fields for both memory operations. The console connection is finite. `replay.py` validates the captured observations and generates equalities for entry, separator and final MFC0 of four concrete traces. The expected state uses fixed guest inputs. The other checks are executable diagnostics. This does not prove that N64::step preserves full state. Preserve the separate synthetic twin and the old uncached diagnostic as falsification evidence.

## Upstream video experiment

Use a clean recursive checkout of the pinned ParaLLEl-RDP revision in video.json, Ninja, a release build and software Mesa lavapipe. Run with private fresh directories. The panel needs approximately 11 GiB plus build and scratch space. The following commands assume SRC, BUILD, DRIVER and RUN have been set to the appropriate paths.

    cmake -S "$SRC" -B "$BUILD" -GNinja -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 '-DCMAKE_CXX_FLAGS=-include cstdint -include limits -include algorithm'
    cmake --build "$BUILD" -j12 --target vi-conformance rdp-conformance
    python3 -B tools/architecture/inventory.py --export "$RUN/inputs"
    python3 -B tools/architecture/compare_vi.py --source "$SRC" --build "$BUILD" --lavapipe "$DRIVER" --out "$RUN/panel"
    (cd tools/architecture/point && cargo-rattle build --release)
    python3 -B tools/architecture/point_check.py tools/architecture/point/target/release/vi_point "$RUN/panel"

The host Rattle point diagnostic accepts only a 14-register big-endian header, 4 MiB word-swapped RAM, full-width NTSC unit sampling and AA-off RGBA5551 or RGBA8888. Field layout and first and last sample exclusions follow the upstream Angrylion vi.c processing window. The prototype was developed after inspecting the first fields. It is a development comparison and shares assumptions with the oracle. It supplies no alpha, hidden-bit, general scaling, filtering, PAL, interlace, timing, silicon or integrated console guarantee. The diagnostic checks all RGB bytes independently against each upstream image and runs truncation, extension, invalid control and bit-flip controls. Retain empty fields, analytic outputs, raw dual matches and alpha differences separately.

See [progress and next checks](../../_bmad-output/architecture-proof/PROGRESS.md).

For an independent summary check run the following against a retained raw panel. The summary distinguishes nonempty black fields from images with actual color.

    python3 -B tools/architecture/verify_panel.py "$RUN/panel" _bmad-output/architecture-proof/evidence/panel.jsonl

For a fresh capture supply the new panel.jsonl instead. Binary and receipt hashes are specific to each build. Keep the old receipts intact.
