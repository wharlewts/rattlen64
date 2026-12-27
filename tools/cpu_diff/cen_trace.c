// Independent test harness for n64dev/cen64 e0641c8. CPU core only.
// KSEG0 synthetic program. All external accesses are bounded below.
#include "common.h"
#include "vr4300/cpu.h"
#include "vr4300/segment.h"
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

static struct vr4300 cpu;
static uint32_t program[32];
static unsigned tick;

int __wrap_bus_read_word(const struct bus_controller *bus, uint32_t addr, uint32_t *out) {
  if (addr < 0xb00 || addr >= 0xb80 || addr % 4) {
    fprintf(stderr, "unexpected read %x\n", addr);
    exit(2);
  }
  *out = program[(addr - 0xb00) / 4];
  if (!(addr & 31)) printf("FETCH %u %08x\n", tick, addr);
  return 0;
}

int __wrap_bus_write_word(struct bus_controller *bus, uint32_t addr,
                          uint32_t data, uint32_t mask) {
  fprintf(stderr, "unexpected write %x\n", addr);
  exit(2);
}

int main(void) {
  for (unsigned i = 0; i < 32; i++)
    if (scanf("%x", &program[i]) != 1) return 2;
  if (vr4300_init(&cpu, NULL, false)) return 2;
  cpu.signals = 0;
  cpu.regs[VR4300_CP0_REGISTER_STATUS] = 0x34000000;
  cpu.regs[VR4300_CP0_REGISTER_CONFIG] = 0x7006e463;
  cpu.pipeline.icrf_latch.pc = UINT64_C(0xffffffff80000b00);
  cpu.pipeline.icrf_latch.common.pc = cpu.pipeline.icrf_latch.pc;
  cpu.pipeline.icrf_latch.segment = get_segment(cpu.pipeline.icrf_latch.pc, 0x34000000);
  cpu.pipeline.icrf_latch.pc += 4;
  cpu.pipeline.rfex_latch.iw_mask = UINT32_MAX;
  cpu.pipeline.rfex_latch.opcode = *vr4300_decode_instruction(0);
  for (tick = 1; tick <= 2000; tick++) {
    vr4300_cycle(&cpu);
    printf("EDGE %u %08x %08x %08x %08x %u\n", tick,
           (uint32_t)cpu.pipeline.rfex_latch.common.pc,
           (uint32_t)(cpu.regs[VR4300_CP0_REGISTER_COUNT] >> 1),
           (uint32_t)cpu.regs[9], (uint32_t)cpu.regs[10],
           cpu.pipeline.cycles_to_stall);
    if (cpu.regs[15] == 0x2718) return 0;
  }
  return 1;
}
