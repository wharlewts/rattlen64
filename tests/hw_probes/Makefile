# Freestanding emulator probes. Each pair shares its measured assembly object.
SHELL := /bin/bash

CROSS    ?= /usr/bin/mips-linux-gnu-
CC       := $(CROSS)gcc
OBJCOPY  := $(CROSS)objcopy
OBJDUMP  := $(CROSS)objdump
PYTHON   ?= python3

BUILD_DIR := build
IPL3_FILE ?= $(BUILD_DIR)/ipl3_stub.bin

# Exact VR4300i big-endian freestanding o32 flags with -mfix4300
ASFLAGS  := -march=vr4300 -mtune=vr4300 -mabi=32 -EB -mfix4300 -fno-pic -fno-pie -mno-abicalls -G 0 -nostdlib
CFLAGS   := $(ASFLAGS) -O2 -Wall -Wextra -Werror -ffreestanding -fno-builtin -fno-stack-protector
LDFLAGS  := -march=vr4300 -mabi=32 -EB -no-pie -nostdlib -Wl,--build-id=none -Wl,--no-warn-rwx-segments -Wl,-T,linker.ld

# Shared assembly objects (100% identical across normal & silent builds)
COMMON_ASM_OBJS := $(BUILD_DIR)/boot.o $(BUILD_DIR)/exc_handler.o
COMMON_C_OBJS   := $(BUILD_DIR)/n64p.o $(BUILD_DIR)/vi_screen.o
SILENT_C_OBJS   := $(BUILD_DIR)/n64p_silent.o $(BUILD_DIR)/vi_screen_silent.o

NEXT := next_paused next_zero next_maskall next_order next_latch next_siword next_conflict next_sibits next_blind next_repeat next_swap next_progress next_terminal next_earlyack next_sled next_post next_flush next_nested next_offsets next_markdma next_marker next_tones next_predict next_edges next_multi next_cross next_retained next_phase next_queue next_irq next_line next_fine next_fifo next_exc next_burst next_fill next_gap next_pi next_ai next_cpu next_regs next_ip next_tc next_ch next_tm next_cf next_rg next_fp next_sp next_vi next_edge next_join next_si next_alu64 next_fpext next_tlbext next_rspvu next_silicon next_silicon2
PROFILES := $(NEXT) $(addsuffix -silent,$(NEXT))

ROMS := $(addprefix $(BUILD_DIR)/,$(addsuffix .z64,$(PROFILES)))
DISS := $(addprefix $(BUILD_DIR)/,$(addsuffix .dis,$(PROFILES)))

.PHONY: all clean verify run
.PRECIOUS: $(BUILD_DIR)/%.bin $(BUILD_DIR)/%.elf
.SECONDARY:

all: $(ROMS) $(DISS)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

# ---------------------------------------------------------------------------
# Clean-room IPL3 stub (60 KiB copy, libdragon-compatible DMEM byte 10 reset)
# ---------------------------------------------------------------------------
$(BUILD_DIR)/ipl3_stub.elf: common/ipl3_stub.S | $(BUILD_DIR)
	$(CC) $(ASFLAGS) -no-pie -Wl,--build-id=none -Wl,-e,_ipl3_start -Wl,-Ttext=0xA4000040 -o $@ $<

$(BUILD_DIR)/ipl3_stub.bin: $(BUILD_DIR)/ipl3_stub.elf
	$(OBJCOPY) -O binary -j .text $< $@

# ---------------------------------------------------------------------------
# Common assembly & C objects
# ---------------------------------------------------------------------------
$(BUILD_DIR)/boot.o: common/boot.S | $(BUILD_DIR)
	$(CC) $(ASFLAGS) -c -o $@ $<

$(BUILD_DIR)/exc_handler.o: common/exc_handler.S | $(BUILD_DIR)
	$(CC) $(ASFLAGS) -c -o $@ $<

$(BUILD_DIR)/n64p.o: common/n64p.c common/probe_common.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) $(OBSERVE) -c -o $@ $<

$(BUILD_DIR)/vi_screen.o: common/vi_screen.c common/probe_common.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) -c -o $@ $<

$(BUILD_DIR)/n64p_silent.o: common/n64p.c common/probe_common.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) $(OBSERVE) -DSILENT_BUILD=1 -c -o $@ $<

$(BUILD_DIR)/vi_screen_silent.o: common/vi_screen.c common/probe_common.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) -DSILENT_BUILD=1 -c -o $@ $<

# ---------------------------------------------------------------------------
$(BUILD_DIR)/%.bin: $(BUILD_DIR)/%.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD_DIR)/%.dis: $(BUILD_DIR)/%.elf
	$(OBJDUMP) -d -M no-aliases $< > $@

$(BUILD_DIR)/%.z64: $(IPL3_FILE) $(BUILD_DIR)/%.bin mkz64.py
	$(PYTHON) mkz64.py --ipl3 $(IPL3_FILE) --payload $(BUILD_DIR)/$*.bin --output $@ --title "RN64 $*"

verify: all
	@for name in rg paused zero maskall order latch siword conflict sibits blind repeat swap progress terminal earlyack sled post flush nested offsets markdma marker tones predict edges multi cross retained phase queue irq line fine fifo exc burst fill gap pi ai cpu regs ip fp sp vi edge join si alu64 fpext tlbext rspvu silicon silicon2; do $(PYTHON) check_$$name.py || exit 1; done
	@set -e; for check in next_tc:40865800:e8890000:c8890000 next_ch:44c9f800:48084800 next_tm:518d0002:00031140 next_cf:b10a0000:b50a0000:a90a0000:b90a0000:46001186:46201186; do \
		IFS=: read -ra fields <<< "$$check"; \
		for word in "$${fields[@]:1}"; do \
			grep -Eq "^[0-9a-f]+:[[:space:]]+$$word[[:space:]]" "$(BUILD_DIR)/$${fields[0]}.dis" || \
				{ echo "Missing $$word in $${fields[0]}"; exit 1; }; \
		done; \
	done

RUNNER ?= ../../tools/nemu64_runner/target/release/nemu64_runner
run: verify
	$(PYTHON) run.py --runner "$(RUNNER)"

clean:
	rm -rf $(BUILD_DIR)

$(BUILD_DIR)/next_edges_asm.o $(BUILD_DIR)/next_predict_asm.o: probes/ip2_edges.inc
$(BUILD_DIR)/next_edges_main.o $(BUILD_DIR)/next_edges_silent_main.o \
$(BUILD_DIR)/next_predict_main.o $(BUILD_DIR)/next_predict_silent_main.o: probes/ip2_edges.h

$(BUILD_DIR)/next_post_asm.o $(BUILD_DIR)/next_sled_asm.o: probes/ip2_post.inc
$(BUILD_DIR)/next_post_main.o $(BUILD_DIR)/next_post_silent_main.o \
$(BUILD_DIR)/next_sled_main.o $(BUILD_DIR)/next_sled_silent_main.o: probes/ip2_post.h

$(BUILD_DIR)/next_marker_asm.o $(BUILD_DIR)/next_markdma_asm.o: probes/si_markers.inc
$(BUILD_DIR)/next_marker_main.o $(BUILD_DIR)/next_marker_silent_main.o \
$(BUILD_DIR)/next_markdma_main.o $(BUILD_DIR)/next_markdma_silent_main.o: probes/si_markers.h

$(BUILD_DIR)/next_rspvu_asm.o: probes/next_rspvu_ucode.inc

$(BUILD_DIR)/next_vi_field_timing_geometry_asm.o: probes/next_vi_field_timing_asm.S
$(BUILD_DIR)/next_vi_field_timing_geometry_main.o \
$(BUILD_DIR)/next_vi_field_timing_geometry_silent_main.o: probes/next_vi_field_timing_main.c

$(BUILD_DIR)/next_%_asm.o: probes/next_%_asm.S | $(BUILD_DIR)
	$(CC) $(ASFLAGS) -c -o $@ $<

$(BUILD_DIR)/next_%_main.o: probes/next_%_main.c common/probe_common.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) -c -o $@ $<

$(BUILD_DIR)/next_%_silent_main.o: probes/next_%_main.c common/probe_common.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) -DSILENT_BUILD=1 -c -o $@ $<

$(BUILD_DIR)/next_%.elf: $(COMMON_ASM_OBJS) $(BUILD_DIR)/next_%_asm.o $(COMMON_C_OBJS) $(BUILD_DIR)/next_%_main.o linker.ld
	$(CC) $(LDFLAGS) -o $@ $(filter %.o,$^)

$(BUILD_DIR)/next_%-silent.elf: $(COMMON_ASM_OBJS) $(BUILD_DIR)/next_%_asm.o $(SILENT_C_OBJS) $(BUILD_DIR)/next_%_silent_main.o linker.ld
	$(CC) $(LDFLAGS) -o $@ $(filter %.o,$^)

include Makefile.vibank
include Makefile.vidark
include Makefile.viwidth
include Makefile.align
include Makefile.viiso
include Makefile.spref
include Makefile.aioff

include Makefile.dpedge
include Makefile.dpprime
include Makefile.dpgrid
include Makefile.dpclear
include Makefile.dpredirect

# The historical tie-breaker observations include unresolved silicon mismatches.
# Build the observer pairs separately so the platform assertions stay fail-fast.
WAVE4 := next_tiebreak3 next_tiebreak4 next_tiebreak5 next_tiebreak6 next_tiebreak7 next_tiebreak8 next_timing_cal
WAVE4_PAIRS := $(WAVE4) $(addsuffix -silent,$(WAVE4))

.PHONY: wave4-discovery-images
wave4-discovery-images:
	$(MAKE) BUILD_DIR=$(BUILD_DIR)/wave4-discovery OBSERVE=-DN64P_OBSERVE=1 \
		$(addprefix $(BUILD_DIR)/wave4-discovery/,$(addsuffix .z64,$(WAVE4_PAIRS))) \
		$(addprefix $(BUILD_DIR)/wave4-discovery/,$(addsuffix .dis,$(WAVE4_PAIRS)))
	$(PYTHON) wave4_discovery.py $(BUILD_DIR)/wave4-discovery
