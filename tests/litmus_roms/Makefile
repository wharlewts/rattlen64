# Reproducible build for rattlen64 C01-C10 VR4300i Silicon & Coherence Litmus ROM.
# Requires mips-linux-gnu-gcc (or another MIPS III big-endian cross-compiler via CROSS=).
SHELL := /bin/bash

CROSS    ?= mips-linux-gnu-
CC       := $(CROSS)gcc
OBJCOPY  := $(CROSS)objcopy
OBJDUMP  := $(CROSS)objdump
PYTHON   ?= python3

BUILD_DIR := build
ROM_NAME  := rattlen64_litmus_c01_c10.z64
IPL3_FILE ?= $(BUILD_DIR)/ipl3_stub.bin

# VR4300i big-endian freestanding o32 with -mfix4300
ASFLAGS  := -march=vr4300 -mtune=vr4300 -mabi=32 -EB -mfix4300 -fno-pic -fno-pie -mno-abicalls -G 0 -nostdlib
CFLAGS   := -march=vr4300 -mtune=vr4300 -mabi=32 -EB -mfix4300 -fno-pic -fno-pie -mno-abicalls -G 0 \
            -O2 -Wall -Wextra -Werror -ffreestanding -fno-builtin -fno-stack-protector \
            -nostdlib
LDFLAGS  := -march=vr4300 -mabi=32 -EB -no-pie -nostdlib -Wl,--build-id=none -Wl,-T,linker.ld

OBJS     := $(BUILD_DIR)/boot.o $(BUILD_DIR)/litmus_tests.o $(BUILD_DIR)/litmus_main.o

.PHONY: all clean disasm verify

all: $(BUILD_DIR)/$(ROM_NAME) $(BUILD_DIR)/litmus.dis

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BUILD_DIR)/ipl3_stub.elf: ipl3_stub.S | $(BUILD_DIR)
	$(CC) $(ASFLAGS) -no-pie -Wl,--build-id=none -Wl,-e,_ipl3_start -Wl,-Ttext=0xA4000040 -o $@ $<

$(BUILD_DIR)/ipl3_stub.bin: $(BUILD_DIR)/ipl3_stub.elf
	$(OBJCOPY) -O binary -j .text $< $@

$(BUILD_DIR)/boot.o: boot.S | $(BUILD_DIR)
	$(CC) $(ASFLAGS) -c -o $@ $<

$(BUILD_DIR)/litmus_tests.o: litmus_tests.S | $(BUILD_DIR)
	$(CC) $(ASFLAGS) -c -o $@ $<

$(BUILD_DIR)/litmus_main.o: litmus_main.c | $(BUILD_DIR)
	$(CC) $(CFLAGS) -c -o $@ $<

$(BUILD_DIR)/litmus.elf: $(OBJS) linker.ld
	$(CC) $(LDFLAGS) -o $@ $(OBJS)

$(BUILD_DIR)/litmus.bin: $(BUILD_DIR)/litmus.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD_DIR)/litmus.dis: $(BUILD_DIR)/litmus.elf
	$(OBJDUMP) -d -M no-aliases $< > $@

$(BUILD_DIR)/$(ROM_NAME): $(IPL3_FILE) $(BUILD_DIR)/litmus.bin mkz64.py
	$(PYTHON) mkz64.py --ipl3 $(IPL3_FILE) --payload $(BUILD_DIR)/litmus.bin --output $@

verify: all
	@echo "=== Checking emitted VR4300i instructions in $(BUILD_DIR)/litmus.dis ==="
	@grep -E '\b(cache|tlbwi|ll|sc|eret|syscall|ctc1|cfc1|mul\.s|add\.s|div\.s)\b' $(BUILD_DIR)/litmus.dis | head -n 60

clean:
	rm -rf $(BUILD_DIR)
