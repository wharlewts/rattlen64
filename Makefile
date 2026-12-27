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

.PHONY: help doctor check prove status recheck smoke audit

help:
	@echo "Targets: doctor | check | prove | status | recheck | smoke | audit"

doctor:
	@rattle --version
	@antt --version
	@cargo-rattle --version
	@maraca --version || true

check:
	@for c in $(CRATES); do echo "=== check $$c ==="; (cd $$c && cargo-rattle check) || exit $$?; done

prove:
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
