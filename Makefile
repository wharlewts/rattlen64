# Standalone RattleN64 check, prove, and smoke Makefile
SHELL := /bin/bash

CRATES := \
	crates/bits \
	crates/bus \
	crates/cop0_tlb \
	crates/cache \
	crates/rcp_dma \
	crates/rsp \
	crates/rdp \
	crates/pif \
	crates/vi_ai \
	crates/vr4300 \
	crates/n64 \
	crates/history

SMOKE_TOOLS := \
	tools/cpu_smoke \
	tools/interlocks_smoke \
	tools/pipeline_smoke \
	tools/ports_smoke \
	tools/cycle_smoke \
	tools/tlb_smoke \
	tools/cop0_hazards_smoke \
	tools/coherence_smoke \
	tools/rsp_smoke \
	tools/rdp_smoke \
	tools/pif_smoke \
	tools/vi_ai_smoke \
	tools/history_smoke

.PHONY: help doctor check proof-preflight prove status recheck smoke audit runner-tests pipeline-test

help:
	@echo "Targets: doctor | architecture-check | check | proof-preflight | prove | status | recheck | smoke | audit | runner-tests | pipeline-test | regression-images | regression | source-check | evidence-check | completion-tests | completion-regression"

doctor:
	@rattle --version
	@antt --version
	@cargo-rattle --version
	@maraca --version || true

check:
	@for c in $(CRATES); do echo "=== check $$c ==="; (cd $$c && cargo-rattle check) || exit $$?; done

proof-preflight:
	python3 -B tools/verify_cleanroom/invariant_preflight.py

prove: proof-preflight
	@for c in $(CRATES); do echo "=== prove $$c ==="; (cd $$c && cargo-rattle prove) || exit $$?; done

status:
	@for c in $(CRATES); do echo "=== status $$c ==="; (cd $$c && cargo-rattle status) || exit $$?; done

smoke:
	@set -e; for t in $(SMOKE_TOOLS); do \
		echo "=== smoke $$t ==="; \
		output=$$(cd "$$t" && cargo-rattle run) || { echo "$$output"; exit 1; }; \
		printf '%s\n' "$$output"; \
		grep -Eq '(^|[ _])ALL([ _]).*PASSED$$' <<< "$$output" || exit 1; \
		if grep -q 'FAIL' <<< "$$output"; then exit 1; fi; \
	done

recheck:
	@FRESH=$$(mktemp -d /tmp/antt-fresh-XXXXXX); \
	echo "Fresh clean-room prove in $$FRESH"; \
	rc=0; \
	for c in $(CRATES); do (cd $$c && ANTT_CACHE_DIR="$$FRESH" cargo-rattle prove --no-cache) || rc=$$?; done; \
	rm -rf "$$FRESH"; exit $$rc

audit:
	python3 tools/verify_cleanroom/audit_proofs.py --crates-root crates

# Host-side regression checks. Use a freshly built runner for the
# capture checks so an absent executable cannot turn them into skips.
runner-tests:
	python3 -m unittest discover -s tools/verify_cleanroom
	python3 -m unittest discover -s tools/external_suites
	python3 -m unittest discover -s tools/cpu_diff
	python3 -m unittest discover -s tools/diff_fuzz
	python3 -m unittest discover -s tools/nemu64_runner
	python3 -m unittest discover -s tests/hw_probes
	cd tools/rom_runner && cargo-rattle build --release
	test -x tools/rom_runner/target/release/rom_runner
	ROM_RUNNER="$(CURDIR)/tools/rom_runner/target/release/rom_runner" python3 tools/rom_runner/test_capture.py

# The default is the unmodified 6,395-case image. Keep raw logs even
# when the selected group reports guest failures.
GROUP ?= quick
pipeline-test:
	@test -n "$(SYSTEMTEST_ROMS)" || { echo 'Set SYSTEMTEST_ROMS to the directory of pinned images.' >&2; exit 2; }
	cd tools/nemu64_runner && cargo-rattle build --release
	@set -e; report=$$(mktemp -d)/matrix; echo "Saving evidence to $$report"; \
	python3 tools/external_suites/systemtest_matrix.py --group "$(GROUP)" \
		--roms "$(SYSTEMTEST_ROMS)" --out "$$report" \
		--runner tools/nemu64_runner/target/release/nemu64_runner

.PHONY: regression regression-images source-check
source-check:
	python3 -B tools/source_policy/check.py
	python3 -B -m unittest discover -s tools/source_policy

PLATFORM_GROUPS := paused zero maskall order latch siword conflict sibits blind repeat swap progress terminal earlyack sled post flush nested offsets markdma marker tones predict edges multi cross retained phase queue irq line fine fifo exc burst fill gap pi ai cpu regs ip rg fp sp vi edge join si alu64 fpext tlbext rspvu silicon silicon2
regression-images:
	$(MAKE) -C tests/hw_probes vibank-images vimid-images vidark-images viwidth-images viscale-images viiso-images align-images $(foreach g,observer $(PLATFORM_GROUPS),$(foreach ext,dis z64,build/next_$(g).$(ext) build/next_$(g)-silent.$(ext)))
	$(MAKE) -C tests/hw_probes wave4-discovery-images
	@for name in observer $(PLATFORM_GROUPS); do python3 -B tests/hw_probes/check_$$name.py || exit 1; done
	python3 -B tests/hw_probes/negative_controls.py
	python3 -B -m unittest discover -s tests/hw_probes

regression: regression-images
	cd tools/nemu64_runner && cargo-rattle build --release
	python3 -B tests/hw_probes/run.py --platform --runner tools/nemu64_runner/target/release/nemu64_runner
	python3 -B tests/hw_probes/run.py --platform --runner tools/nemu64_runner/target/release/nemu64_runner --pipeline
	$(MAKE) -C tests/hw_probes -f Makefile -f Makefile.vnull vnull-regression RUNNER="$(CURDIR)/tools/nemu64_runner/target/release/nemu64_runner"

# Offline consistency only. Independent proof replay is a separate release gate.
.PHONY: evidence-check
evidence-check: completion-tests
	cd tools/verify_cleanroom && python3 -B -m unittest test_dashboard
	python3 -B tools/verify_cleanroom/check_recorded.py
	python3 -B tools/timing_candidate/check_evidence.py
	python3 -B -m unittest discover -s tools/proof_mutation
	python3 -B -m unittest discover -s tools/lw_sw_witness
	python3 -B -m unittest discover -s tools/timing_candidate
	cd tools/timing_candidate/slot_trace && python3 -B -m unittest test_slot_trace

# Validate the checker in CI. Only a frozen release run needs the private bundle.
.PHONY: completion-tests completion-check completion-regression
completion-tests:
	python3 -B -m unittest discover -s tools/completion

completion-check: source-check evidence-check
	python3 -B tools/completion/check.py

# Additional offline host suites. See docs/completion-regression.md for opt-ins.
completion-regression:
	python3 -IBS tools/completion_regression/run.py

# Scoped development evidence only. Keep all release gates independent.
.PHONY: architecture-check
architecture-check:
	@set -eu; run=$$(mktemp -d); echo "Architecture evidence $$run"; \
	python3 -B tools/reference_review/packet.py > "$$run/review.json"; \
	python3 -B tools/reference_review/packet.py --check "$$run/review.json"; \
	python3 -B -m unittest discover -s tools/reference_review; \
	python3 -B -m unittest discover -s tools/architecture; \
	(cd tools/architecture && cargo-rattle build --release); \
	tools/architecture/target/release/architecture_probe > "$$run/guest.txt"; \
	cmp "$$run/guest.txt" _bmad-output/architecture-proof/evidence/guest.txt; \
	python3 -B tools/architecture/replay.py "$$run/guest.txt" "$$run/phase"
